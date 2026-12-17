#!/usr/bin/env python3
"""
Valida um agente gerado pelo kit, RODANDO os hooks de verdade (como o Claude Code roda).

Uso:  python3 validar_agente.py <projeto>/.claude/agents/<nome>.md [--kit <pasta do kit>] [--projeto <pasta>]
Saída: linhas OK / AVISO / FALHA; exit 1 se houver FALHA.

Não muda nada no projeto nem na memória real: o teste do commit automático roda numa cópia temporária.
"""
import argparse, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

FALHAS, AVISOS = [], []


def ok(m): print(f"OK     {m}")
def aviso(m): AVISOS.append(m); print(f"AVISO  {m}")
def falha(m): FALHAS.append(m); print(f"FALHA  {m}")


def git(args, cwd):
    r = subprocess.run(["git", "-C", str(cwd)] + args, capture_output=True, text=True)
    return r.returncode, r.stdout.strip()


def frontmatter(texto):
    m = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n(.*)$", texto, re.S)
    if not m:
        return None, texto
    try:
        import yaml
        return yaml.safe_load(m.group(1)), m.group(2)
    except ImportError:   # sem PyYAML: extrai o essencial
        fm = {k: v.strip().strip('"') for k, v in re.findall(r"^(\w+):\s*(.*?)\s*(?:#.*)?$", m.group(1), re.M)}
        cmds = [c.replace('\\"', '"') for c in re.findall(r'command:\s*"((?:[^"\\]|\\.)*)"', m.group(1))]
        mt = re.search(r'matcher:\s*"([^"]*)"', m.group(1))
        fm["hooks"] = {"PreToolUse": [{"matcher": mt.group(1) if mt else "", "hooks": [{"command": c} for c in cmds if "guarda" in c]}],
                       "Stop": [{"hooks": [{"command": c} for c in cmds if "commit_memoria" in c]}]}
        return fm, m.group(2)
    except Exception as e:
        falha(f"YAML do frontmatter inválido: {e}")
        return {}, m.group(2)


def comandos(fm, evento):
    out = []
    blocos = (fm.get("hooks") or {}).get(evento) or []
    for bloco in (blocos if isinstance(blocos, list) else []):
        if not isinstance(bloco, dict):
            continue
        for h in bloco.get("hooks") or []:
            if isinstance(h, dict) and h.get("command"):
                out.append((bloco.get("matcher", ""), h["command"]))
    return out


# O validador roda os hooks do arquivo que valida, e esse arquivo pode ser de terceiros (diagnóstico):
# só executa o que tem exatamente a forma dos hooks do kit (templates/agente.md).
_ONDE = r'"\$CLAUDE_PROJECT_DIR/\.claude/hooks/{0}"; \[ -f "\${1}" \] \|\| {1}="\$\{{CLAUDE_CONFIG_DIR:-\$HOME/\.claude\}}/hooks/{0}"; '
HOOK_DO_KIT = re.compile(
    "G=" + _ONDE.format(r"guarda\.py", "G") + r'\[ -f "\$G" \] && exec python3? "\$G"; echo "[^"$`\\]*" >&2; exit 2'
    "|S=" + _ONDE.format(r"commit_memoria\.sh", "S") + r'if \[ -f "\$S" \]; then bash "\$S" [\w-]+ \w+(?: hook)?(?: em-teste)?(?: sem-trava)?(?: sem-commit)?;(?: R=\$\?;)? '
    r'else M="(?:[^"`\\$]|\$(?!\())*"; mkdir -p "\$M" && echo "\$\(date \'\+%F %T\'\) [^"$`\\]*" > "\$M/ERRO_COMMIT"; fi;(?: \[ "\$R" = 2 \] && exit 2;)? true')


def roda_hook(cmd, entrada, env):
    if not HOOK_DO_KIT.fullmatch(cmd.strip()):
        return -1, "hook fora do formato do kit: não executado (confira o comando à mão antes de confiar neste agente)"
    try:
        r = subprocess.run(["bash", "-c", cmd], input=json.dumps(entrada), capture_output=True, text=True, env=env, timeout=60)
    except subprocess.TimeoutExpired:
        return -1, "hook não terminou em 60 s"
    return r.returncode, (r.stderr or r.stdout).strip()


PLACEHOLDER = re.compile(r"<(projeto|funcao|python3\|python|nome>|X>|Y>|pasta da memória|pasta comum|pasta dos hooks|Regras, restrições|sempre:|[Ss]e [^:\n]*:|escopo |memoria\.|"
                         r"dreaming\.|autonomia\.|teste\.|agente\.|mineracao\.|Nome legível|papel|objetivo|entregável|"
                         r"pastas|ex\.:|MCPs|situações|comandos/|branch |\"testar\"|Quando acionar|quadro (?:github|html|local)|Por que ele criou|O passo a passo|A tabela segue|curto \| detalhado|relatório \| revisor)")


MARCA = re.compile(r"<!-- criar-agente[^\n]*-->")
# comentários que só fazem sentido no templates/agente.md: instrução ou lista de opções para quem preenche
COMENTARIO_MOLDE = re.compile(r"# (?:remova o bloco[^\n]*|mínimo necessário|inherit \| sonnet \| opus \| haiku|(?:low \| )?medium \| high|user \| project)")


def config_local(kit):
    """O CONFIG.local.md (as escolhas do usuário): na pasta do kit, se uma instalação antiga o deixou lá; senão, na pasta de
    configuração do Claude Code, que sobrevive à atualização do kit (instalado como plugin, o kit troca de pasta a cada versão)."""
    no_kit = Path(kit) / "CONFIG.local.md"
    return no_kit if no_kit.is_file() else Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "criar-agente" / "CONFIG.local.md"


def le_config(kit):
    """Configuração do kit: o CONFIG.md é o padrão de fábrica e o CONFIG.local.md (ver `config_local`), se existe, sobrepõe chave por chave
    (chave que falta no local vale a de fábrica; assim chave nova do kit chega a quem já configurou). Sem os dois: vazio."""
    cfg = {}
    for arq in (Path(kit) / "CONFIG.md", config_local(kit)):
        if arq.is_file():
            cfg.update(re.findall(r"`([\w.]+)`:\s*\*\*(.*?)\*\*", arq.read_text(encoding="utf-8", errors="replace")))
    cfg.pop("chave", None)   # o exemplo de formato no cabeçalho do CONFIG não é configuração
    return cfg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("agente")
    ap.add_argument("--kit", help="pasta do kit (para ler a configuração: CONFIG.md, com o CONFIG.local.md por cima se existir)")
    ap.add_argument("--projeto", help="pasta do projeto (padrão: deduzida do caminho do agente, ou o diretório atual)")
    a = ap.parse_args()

    arq = Path(a.agente).resolve()
    if not arq.is_file():
        falha(f"arquivo do agente não encontrado: {arq} (passe o caminho do .md, ex.: <projeto>/.claude/agents/<nome>.md)"); return fim()
    if a.kit and not (Path(a.kit) / "CONFIG.md").exists():
        falha(f"--kit: {a.kit} não é a pasta do kit (sem CONFIG.md)"); return fim()
    if a.projeto is not None and not Path(a.projeto).is_dir():
        falha(f"--projeto: a pasta não existe: {a.projeto or '(vazio)'}"); return fim()
    cfgdir = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude").resolve()
    if a.projeto:
        proj = Path(a.projeto).resolve()
    elif arq.parent.name == "agents" and arq.parent.parent.name == ".claude" and arq.parent.parent != cfgdir:
        proj = arq.parent.parent.parent
    else:
        proj = Path.cwd().resolve()
    usuario = arq.parent == cfgdir / "agents"
    print(f"projeto usado nos testes: {proj}")
    if usuario and not a.projeto:
        aviso("agente de usuário (~/.claude/agents): passe --projeto <pasta> para testar num projeto real; usando o diretório atual")

    cfg = le_config(a.kit) if a.kit else {}

    try:   # arquivo sem permissão de leitura: falha com frase, não traceback
        texto = arq.read_text(encoding="utf-8-sig", errors="replace").replace("\r\n", "\n")
    except OSError as e:
        falha(f"não consegui ler o arquivo do agente: {arq} ({e.strerror or e}). Confira a permissão de leitura (chmod u+r)."); return fim()
    fm, corpo = frontmatter(texto)
    if fm is None:
        falha("sem frontmatter YAML"); return fim()
    if not isinstance(fm, dict):
        falha("frontmatter não é uma lista de campos 'chave: valor'"); return fim()
    if not isinstance(fm.get("hooks") or {}, dict):
        falha("campo hooks do frontmatter fora do formato (esperado: PreToolUse/Stop com listas)"); fm["hooks"] = {}
    nome = str(fm.get("name") or "")
    (ok if nome == arq.stem else falha)(f"name '{nome}' = nome do arquivo '{arq.stem}'")
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", nome or "x"):
        falha(f"name '{nome}' fora do padrão (minúsculas e hífens)")
    escopo = str(fm.get("memory", "")).strip()
    (ok if escopo in ("user", "project", "local") else falha)(f"memory: {escopo or '(vazio)'}")
    if escopo == "local":
        aviso("memory: local não é versionada (fica só nesta worktree); o commit automático não se aplica")

    # a seção "Regras do negócio" é texto do humano: pode ter <nome>, <X>... e não é conferida (só o exemplo do template)
    # a seção vai até o próximo título do template (o humano pode usar "## " ou "### " dentro dela)
    regras = re.search(r"^## Regras do negócio[^\n]*\n(.*?)(?=^## (?:Princípios|Memória|Autonomia|Modo teste|Como validar|Ferramentas e colegas|Resumo final)|^<!-- criar-agente|\Z)", texto, re.S | re.M)
    n_secoes = len(re.findall(r"^## Regras do negócio", texto, re.M))
    sem_regras = texto.replace(regras.group(1), "") if regras else texto
    sobras = sorted({m.group(0) for m in PLACEHOLDER.finditer(sem_regras)})
    conteudo = "\n".join(l for l in (regras.group(1) if regras else "").splitlines() if not l.startswith("_Se uma regra daqui mudar")).strip()
    if n_secoes > 1:
        falha(f"{n_secoes} títulos '## Regras do negócio': deixe um só")
    elif regras and "<Regras, restrições" in regras.group(1):
        falha("seção 'Regras do negócio' ainda com o texto de exemplo do template")
    elif regras and not conteudo:
        falha("seção 'Regras do negócio' vazia (sem regras: escreva 'Nenhuma além do escopo e da autonomia acima.')")
    outros = sorted({m.rstrip(".") for m in re.findall(r"agent-memory(?:-local)?/([A-Za-z0-9_.-]+)", sem_regras)
                     if not m.rstrip(".").endswith("-comum")} - {nome, ""})   # a pasta comum do projeto é de todos os agentes
    if outros:
        falha(f"o arquivo cita a pasta de memória de outro nome ({', '.join(outros)}); o agente se chama {nome} (renomeado pela metade? guia 09, passo 3.5)")
    marca = MARCA.search(texto)
    ultima = next((l for l in reversed(texto.splitlines()) if l.strip()), "")
    if marca and "<" in marca.group(0)[4:]:
        falha("marca do kit com marcador não preenchido (<...>): troque pelas datas/nomes reais (guia 07, passo 1)")
    elif marca and ultima.strip() != marca.group(0):
        falha("a marca do kit tem de ser a última linha do arquivo")
    elif marca and not regras:
        falha("tem a marca do kit mas não tem a seção '## Regras do negócio (do humano)' (guia 09, migração)")
    elif not marca:
        aviso("sem a marca '<!-- criar-agente v1 | ... -->' no fim: os modos manutenção e diagnóstico não reconhecem o agente como do kit")
    (falha if sobras else ok)("marcadores do template não substituídos: " + (", ".join(sobras) if sobras else "nenhum"))
    molde = sorted(set(COMENTARIO_MOLDE.findall(texto[:len(texto) - len(corpo)])))
    if molde:
        aviso("comentário do molde sobrou no frontmatter (apague; é instrução para quem cria o agente): " + "; ".join(molde))
    if "## Como escrever para o usuário" not in corpo:
        aviso("sem a seção '## Como escrever para o usuário' (agente anterior a ela, ou seção apagada): guia 09, sincronizar")

    maxl = int(re.sub(r"\D", "", cfg.get("agente.prompt_max_linhas", "150")) or 150)
    n_regras = len(regras.group(1).strip().splitlines()) if regras else 0
    n = len(corpo.strip().splitlines()) - n_regras    # as regras do humano não contam: não podem ser resumidas nem movidas
    (ok if n <= maxl else falha)(f"prompt com {n} linhas (máx {maxl}; fora as {n_regras} da seção 'Regras do negócio')")
    if n_regras > maxl:
        aviso(f"seção 'Regras do negócio' com {n_regras} linhas: prompt pesado em toda execução; proponha ao usuário mover parte para a memória (só com aprovação, texto original)")

    env = dict(os.environ, CLAUDE_PROJECT_DIR=str(proj))

    # ── guarda (PreToolUse) ──
    pre = comandos(fm, "PreToolUse")
    if not pre:
        aviso("sem hook PreToolUse (guarda desligada?)")
    for matcher, cmd in pre:
        for ferr in ("Bash", "Edit", "Write", "Read", "Grep"):
            if not re.search(rf"(^|\|){ferr}(\||$)", matcher or ""):
                falha(f"matcher da guarda '{matcher}' não inclui {ferr}")
        g = next((p for p in (proj / ".claude/hooks/guarda.py", cfgdir / "hooks/guarda.py") if p.exists()), None)
        casos = [("Bash", {"command": "ls"}, 0), ("Bash", {"command": "git status"}, 0),
                 ("Bash", {"command": "git reset --hard"}, 2), ("Bash", {"command": f"rm -rf {proj}"}, 2),
                 ("Edit", {"file_path": str(g or proj / ".claude/hooks/guarda.py")}, 2),
                 ("Grep", {"pattern": "KEY", "path": str(proj / ".env")}, 2),
                 ("Write", {"file_path": str(arq)}, 2), ("Read", {"file_path": str(proj / ".env")}, 2),
                 ("Read", {"file_path": str(arq)}, 0)]
        for ferr, inp, esperado in casos:
            rc, msg = roda_hook(cmd, {"tool_name": ferr, "tool_input": inp, "cwd": str(proj)}, env)
            alvo = inp.get("command") or inp.get("file_path") or inp.get("path")
            if rc == esperado:
                ok(f"hook guarda: {ferr} {alvo} → {rc}")
            else:
                falha(f"hook guarda: {ferr} {alvo} → {rc} (esperado {esperado}) {msg[:160]}")
        if g:
            r = subprocess.run([sys.executable, str(g), "--autoteste", "--projeto", str(proj)], capture_output=True, text=True)
            ult = (r.stdout.strip().splitlines() or ["?"])[-1]
            (ok if r.returncode == 0 else falha)(f"autoteste da guarda ({g}): {ult}")
            if r.returncode:
                print(r.stdout)
            for linha in r.stdout.splitlines():
                if linha.startswith("AVISO: "):
                    aviso("guarda do projeto: " + linha[len("AVISO: "):])
            if "sem \"casos\"" in ult or not (proj / ".claude/hooks/guarda_config.json").exists():
                aviso("sem casos de teste do projeto em .claude/hooks/guarda_config.json: os 🔴 deste agente não têm teste próprio")

    # ── memória ──
    if escopo == "project":
        memdir, repo = proj / ".claude/agent-memory" / nome, proj
    elif escopo == "local":
        memdir, repo = proj / ".claude/agent-memory-local" / nome, None
    else:
        memdir, repo = cfgdir / "agent-memory" / nome, cfgdir / "agent-memory"
    cit = re.search(r"Sua pasta de memória: `([^`]+)`", corpo)
    if cit and escopo == "user" and os.path.isabs(os.path.expanduser(cit.group(1))) \
            and Path(os.path.expanduser(cit.group(1))).resolve() != memdir.resolve():
        aviso(f"o prompt diz que a memória fica em {cit.group(1)}, mas nesta máquina ela é {memdir} (agente copiado de outra máquina ou CLAUDE_CONFIG_DIR diferente)")
    mm = memdir / "MEMORY.md"
    if not mm.exists():
        falha(f"memória sem MEMORY.md em {memdir}")
    else:
        linhas = mm.read_text(encoding="utf-8").splitlines()
        lim = int(re.sub(r"\D", "", cfg.get("memoria.limite_memory_md", "150")) or 150)
        (ok if len(linhas) <= lim else aviso)(f"MEMORY.md com {len(linhas)} linhas (limite {lim})")
        txt = "\n".join(linhas)
        sobras = sorted(set(re.findall(r"<(?:projeto|funcao|o que está[^>]*|próximo passo|reclamação[^>]*|regra crítica|"
                                       r"AAAA-MM-DD|N|período|memoria\.[\w.]+)>", txt)))
        (falha if sobras else ok)("MEMORY.md: marcadores do template não substituídos: " + (", ".join(sobras[:6]) if sobras else "nenhum"))
        if not re.search(r"consolida[çc][ãa]o.*\d{4}-\d{2}-\d{2}", txt, re.I):
            aviso("MEMORY.md sem data de 'Última consolidação' (o dreaming usa como --desde)")
    if (memdir / "ERRO_COMMIT").exists():
        aviso("ERRO_COMMIT presente: " + (memdir / "ERRO_COMMIT").read_text(encoding="utf-8")[:200].replace("\n", " | "))

    stop = comandos(fm, "Stop")
    sem_commit = any(re.search(r"\bsem-commit\b", c) for _, c in stop)
    desligado = "nao" in (cfg.get("memoria.git", "sim").strip().lower(), cfg.get("memoria.commit_automatico", "sim").strip().lower())
    if stop and desligado != sem_commit:
        falha("o hook Stop " + ("commita, mas o CONFIG desligou o commit (memoria.git ou memoria.commit_automatico = nao): acrescente ` sem-commit` depois de `hook`"
                                if desligado else "tem `sem-commit`, mas o CONFIG pede commit automático: tire a palavra") + " (guia 07, passo 4)")
    # memoria.diario: `sim` põe no prompt "crie `diario/...`" e deixa a trava; `nao` tira os dois (` sem-trava` no hook; guia 07, passo 4)
    trava = [c for _, c in stop if re.search(r"bash [^;]*\bhook\b", c) and not re.search(r"\bsem-trava\b", c)]
    pede_diario = "`diario/" in corpo
    if trava and not pede_diario:
        falha("o hook Stop trava o fim sem nota no diário, mas o prompt não manda gravar `diario/` (memoria.diario = nao): "
              "acrescente ` sem-trava` depois de `hook` ou volte a linha do diário em 'Ao terminar' (guia 07, passo 4)")
    elif stop and not trava and pede_diario and any(re.search(r"\bsem-trava\b", c) for _, c in stop):
        aviso("o prompt manda gravar `diario/` (memoria.diario = sim), mas o hook Stop tem ` sem-trava`: a nota não é cobrada; tire a palavra (guia 07, passo 4)")
    # prova automática: o texto do agente e o `.claude/hooks/prova.json` têm de dizer a mesma coisa (guia 07, passo 4a)
    arq_prova, fala_prova = proj / ".claude" / "hooks" / "prova.json", "**Prova automática**" in corpo
    try:
        provas = json.loads(arq_prova.read_text(encoding="utf-8-sig")) if arq_prova.exists() else {}
        item = provas.get(nome) if isinstance(provas, dict) else 0
    except (OSError, ValueError):
        provas, item = None, None
    cmd_prova = item if isinstance(item, str) else item.get("comando") if isinstance(item, dict) else None
    if provas is None or not isinstance(provas, dict):
        falha(f"{arq_prova} não é um JSON válido no formato {{\"<agente>\": {{\"comando\": \"...\"}}}}: a prova automática de todos os agentes do projeto está desligada")
    elif item is not None and not (isinstance(cmd_prova, str) and cmd_prova.strip()):
        falha(f"prova automática de {nome} em {arq_prova} sem `comando` em texto: a trava não roda")
    elif fala_prova and item is None:
        falha(f"o prompt fala em **Prova automática**, mas {arq_prova} não tem o item \"{nome}\": nada é cobrado quando ele termina (guia 07, passo 4a)")
    elif item is not None and not stop:
        falha("há prova automática para este agente, mas ele não tem o hook Stop do kit: a trava nunca roda")
    elif item is not None:
        (ok if fala_prova else aviso)(f"prova automática: `{cmd_prova.strip()}`" + ("" if fala_prova else " (o prompt não cita a prova: o agente só descobre quando a trava o devolve)"))
    if repo is not None and stop:
        rc, top = (0, "") if sem_commit else git(["rev-parse", "--show-toplevel"], repo)
        if rc:
            falha(f"{repo} não é repositório git (commit automático vai falhar)")
        elif not sem_commit:
            if escopo != "project" and Path(top).resolve() != repo.resolve():
                falha(f"{repo} está dentro de outro repositório ({top}): rode git init nele")
            nm = git(["config", "user.name"], repo)[1]
            em = git(["config", "user.email"], repo)[1]
            (ok if nm and em else falha)(f"identidade do git em {repo}: {nm or '(vazio)'} <{em or 'vazio'}>"
                                         + ("" if nm and em else " (guia 07, passo 3: CONFIG git.identidade_faltando)"))
            if escopo == "project":
                rc_b, br = git(["symbolic-ref", "-q", "--short", "HEAD"], repo)
                em_teste = any(re.search(r"\bem-teste\b", c) for _, c in stop)
                quer = cfg.get("memoria.commit_em_branch_teste", "nao").strip().lower() == "sim"
                if quer != em_teste:
                    aviso(f"CONFIG memoria.commit_em_branch_teste = {'sim' if quer else 'nao'}, mas o hook Stop "
                          f"{'não passa' if quer else 'passa'} 'em-teste' ao commit_memoria.sh (guia 07, passo 4)")
                if not rc_b and em_teste and re.match(r"(teste|test|sandbox)/", br):
                    aviso(f"branch de teste '{br}': a memória é commitada aqui (memoria.commit_em_branch_teste = sim). "
                          "Apagar esta branch apaga o que o agente aprendeu nela; traga a memória antes.")
                elif rc_b or re.match(r"(teste|test|sandbox)/", br):
                    aviso(f"branch atual '{br or 'HEAD destacado'}': aqui o commit automático da memória fica suspenso de "
                          "propósito (grava ERRO_COMMIT quando a memória muda). Volte para a branch de trabalho para commitar.")
            erro = memdir / "ERRO_COMMIT"
            if git(["check-ignore", "-q", str(erro)], repo)[0] != 0:
                aviso(f"ERRO_COMMIT não está no .gitignore de {repo}")
        # simulação do Stop numa cópia temporária
        tmp = Path(tempfile.mkdtemp(prefix="valida-agente-"))
        try:
            fproj, fcfg = tmp / "proj", tmp / "cfg"
            for d in (fproj / ".claude/hooks", fcfg / "hooks"):
                d.mkdir(parents=True)
            for origem, destino in ((proj / ".claude/hooks", fproj / ".claude/hooks"), (cfgdir / "hooks", fcfg / "hooks")):
                for s in ("commit_memoria.sh", "guarda.py", "memoria.py"):
                    if (origem / s).exists():
                        shutil.copy(origem / s, destino / s)
            frepo = fproj if escopo == "project" else fcfg / "agent-memory"
            fmem = (fproj / ".claude/agent-memory" / nome) if escopo == "project" else frepo / nome
            fmem.mkdir(parents=True)
            subprocess.run(["git", "init", "-q", str(frepo)], check=True)
            git(["config", "user.name", "validador"], frepo); git(["config", "user.email", "v@v"], frepo)
            (fmem / "MEMORY.md").write_text("teste\n", encoding="utf-8")
            (frepo / ".gitignore").write_text("**/ERRO_COMMIT\n", encoding="utf-8")            # como o guia 07 manda
            (fmem / "ERRO_COMMIT").write_text("erro antigo de uma execução anterior\n", encoding="utf-8")
            fenv = dict(os.environ, CLAUDE_PROJECT_DIR=str(fproj), CLAUDE_CONFIG_DIR=str(fcfg))
            for _, cmd in stop:
                rc, msg = roda_hook(cmd, {"hook_event_name": "SubagentStop"}, fenv)
                n_commits = git(["rev-list", "--count", "HEAD"], frepo)[1]
                if sem_commit:
                    (ok if rc == 0 and n_commits in ("", "0") else falha)(f"hook Stop: com `sem-commit` não commita (rc={rc}, commits={n_commits or 0})")
                elif rc == 0 and n_commits == "1" and not (fmem / "ERRO_COMMIT").exists() \
                        and not git(["diff", "--cached", "--name-only"], frepo)[1]:
                    ok("hook Stop: commit da memória gerado, mesmo com ERRO_COMMIT antigo (simulação)")
                else:
                    det = (fmem / "ERRO_COMMIT").read_text(encoding="utf-8")[:200] if (fmem / "ERRO_COMMIT").exists() else ""
                    if not det or det.startswith("erro antigo de uma execução anterior"):
                        det = msg or "o hook não commitou nem gravou ERRO_COMMIT (nome do agente ou pasta de memória errados no hook?)"
                    falha(f"hook Stop: rc={rc} commits={n_commits or 0} {det}")
                # trava do diário: editou e não gravou a nota da execução → o hook devolve o agente (2) uma vez
                tem_memoria_py = any((d / "memoria.py").exists() for d in (fproj / ".claude/hooks", fcfg / "hooks"))
                if re.search(r"bash [^;]*\bhook\b", cmd) and "sem-trava" not in cmd and tem_memoria_py:
                    tr = tmp / "transcricao.jsonl"
                    tr.write_text('{"timestamp":"2000-01-01T00:00:00Z"}\n{"type":"tool_use","name":"Edit"}\n', encoding="utf-8")
                    ev = {"hook_event_name": "SubagentStop", "agent_transcript_path": str(tr), "stop_hook_active": False}
                    rc1, _ = roda_hook(cmd, ev, fenv)
                    rc2, _ = roda_hook(cmd, dict(ev, stop_hook_active=True), fenv)
                    (ok if (rc1, rc2) == (2, 0) else falha)(f"hook Stop: trava do diário (sem diário → {rc1}, esperado 2; segunda chamada → {rc2}, esperado 0)")
                    (ok if (fmem / "visto.json").exists() else falha)("hook Stop: marcador 'até onde eu vi' gravado (visto.json)")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    elif not stop:
        aviso("sem hook Stop (commit automático da memória desligado?)")

    # ── memória entre agentes: novidades/mural no prompt, pasta comum e gatilho do dreaming ──
    if "memoria.py novidades" not in corpo:
        aviso("o prompt não manda rodar `memoria.py novidades` ao começar (agente anterior à memória entre agentes): guia 09, sincronizar")
    else:
        slug = (re.search(r"memoria\.py novidades \S+ (\S+) ", corpo) or [None, ""])[1]
        comum = memdir.parent / f"{slug}-comum"
        if slug not in ("", "auto"):
            (ok if (comum / "dreaming.json").exists() else falha)(f"pasta comum do projeto com dreaming.json ({comum})")
            if not nome.startswith(slug + "-"):   # o commit da pasta comum e a lista de agentes do projeto acham o agente pelo prefixo
                falha(f"o nome do agente não começa por '{slug}-': o mural e as regras comuns do projeto nunca seriam commitados "
                      f"nem contados para este agente. Renomeie para {slug}-<função> (guia 09, renomear)")
            try:
                ss = json.loads((proj / ".claude/settings.json").read_text(encoding="utf-8")).get("hooks", {}).get("SessionStart", [])
            except Exception:
                ss = []
            if not any("memoria.py" in str(h.get("command", "")) and "gatilho" in str(h.get("command", ""))
                       for b in ss if isinstance(b, dict) for h in b.get("hooks") or [] if isinstance(h, dict)):
                aviso("sem o gatilho do dreaming em .claude/settings.json (SessionStart → memoria.py gatilho): "
                      "o dreaming do projeto só roda quando o usuário pedir (guia 07, passo 4c)")

    # ── versionamento: agente e hooks juntos ──
    if not usuario and git(["rev-parse", "--git-dir"], proj)[0] == 0:
        def rastreado(p):
            return git(["ls-files", "--error-unmatch", str(p)], proj)[0] == 0
        ag = rastreado(arq)
        hk = all(rastreado(proj / ".claude/hooks" / s) for s in ("guarda.py", "commit_memoria.sh", "memoria.py")
                 if (proj / ".claude/hooks" / s).exists())
        if ag and not hk:
            falha("agente versionado mas .claude/hooks/ não: em outra worktree a guarda some e todo Bash é bloqueado")
        elif not ag:
            aviso("agente e hooks ainda não versionados (commite os dois juntos para valer nas worktrees)")
        else:
            sujo = git(["status", "--porcelain", "--", str(arq), str(proj / ".claude/hooks")], proj)[1]
            if sujo:
                aviso("agente ou hooks com mudanças ainda não commitadas (commite juntos: guia 07, passo 5)")
            else:
                ok("agente e hooks versionados juntos")
    # ── hooks instalados iguais aos do kit ──
    if a.kit:
        for s in ("guarda.py", "commit_memoria.sh", "memoria.py"):
            orig = Path(a.kit) / "scripts" / s
            inst = next((d / s for d in (proj / ".claude/hooks", cfgdir / "hooks") if (d / s).exists()), None)
            if inst and orig.exists() and inst.read_bytes().replace(b"\r\n", b"\n") != orig.read_bytes().replace(b"\r\n", b"\n"):
                aviso(f"{inst} está diferente do {s} do kit (kit atualizado ou script editado): recopie do kit")
        # o quadro do projeto é cópia de um dos dois do kit: quadro_local.py (níveis html e local) ou quadro.py (github)
        lf = lambda p: p.read_bytes().replace(b"\r\n", b"\n")
        q = next((d / "quadro.py" for d in (proj / ".claude", cfgdir) if (d / "quadro.py").exists()), None)
        # com qual comparar: o mesmo critério do atualizar.py (função quadro_github de lá: mudou lá, mude aqui). É do github se
        # for igual ao quadro.py do kit ou, diferente dos dois, tiver mais linhas em comum com ele do que com o quadro_local.py
        ln = lambda f: set(f.read_text(encoding="utf-8", errors="replace").splitlines()) if f.is_file() else set()
        loc, gh = (Path(a.kit) / "scripts" / s for s in ("quadro_local.py", "quadro.py"))
        if q:
            lq = ln(q)
            ref = gh if lq != ln(loc) and (lq == ln(gh) or len(lq & ln(gh)) > len(lq & ln(loc))) else loc
            if ref.exists() and lf(q) != lf(ref):
                aviso(f"{q} está diferente do quadro do kit (scripts/{ref.name}, o do nível {'github' if ref == gh else 'html/local'}): "
                      "kit atualizado ou script editado: recopie do kit")
    # ── confiança da pasta: sem ela, hooks de agente de PROJETO não rodam (e a guarda some calada) ──
    if not usuario:
        cj = Path(os.environ["CLAUDE_CONFIG_DIR"]) / ".claude.json" if os.environ.get("CLAUDE_CONFIG_DIR") else Path.home() / ".claude.json"
        try:
            projs = json.loads(cj.read_text(encoding="utf-8")).get("projects", {})
            pastas = [str(proj)]
            if (Path(proj) / ".git").is_file():  # worktree: a confiança fica guardada na checkout principal do repositório
                wl = subprocess.run(["git", "-C", str(proj), "worktree", "list", "--porcelain"], capture_output=True, text=True, check=False).stdout
                pastas += [wl.split("\n", 1)[0][len("worktree "):]] if wl.startswith("worktree ") else []
            confiavel = any(v.get("hasTrustDialogAccepted") for k, v in projs.items()
                            if any(x == k or x.startswith(k.rstrip("/") + "/") for x in pastas))
        except Exception:
            confiavel = None
        if confiavel:
            ok("pasta do projeto marcada como confiável (hooks do agente vão rodar)")
        elif confiavel is None:   # sem o arquivo não dá para afirmar que a pasta não é confiável
            aviso(f"não deu para conferir se a pasta do projeto é confiável ({cj} não existe ou não dá para ler). Se o diálogo de "
                  "confiança do Claude Code ainda não foi aceito nesta pasta, os hooks do agente (guarda e commit) NÃO rodam.")
        else:
            aviso("pasta do projeto ainda não marcada como confiável: abra o Claude Code nela e aceite o diálogo, "
                  "senão os hooks do agente (guarda e commit) NÃO rodam. Sessões `-p` não contam como aceite.")
    return fim()


def fim():
    print(f"\nResultado: {len(FALHAS)} falha(s), {len(AVISOS)} aviso(s)")
    return 1 if FALHAS else 0


def autoteste():
    """Os hooks do modelo passam; qualquer outra coisa não é executada."""
    onde = '"$CLAUDE_PROJECT_DIR/.claude/hooks/{0}"; [ -f "${1}" ] || {1}="${{CLAUDE_CONFIG_DIR:-$HOME/.claude}}/hooks/{0}"; '
    cmds = ["G=" + onde.format("guarda.py", "G") + '[ -f "$G" ] && exec python3 "$G"; echo "BLOQUEADO: guarda.py não encontrada." >&2; exit 2',
            "S=" + onde.format("commit_memoria.sh", "S") + 'if [ -f "$S" ]; then bash "$S" p-dev user hook em-teste; R=$?; else M=""; mkdir -p "$M" && '
            'echo "$(date \'+%F %T\') commit_memoria.sh não encontrado" > "$M/ERRO_COMMIT"; fi; [ "$R" = 2 ] && exit 2; true']
    assert len(cmds) == 2 and all(HOOK_DO_KIT.fullmatch(c) for c in cmds), cmds
    for mal in ("touch /tmp/x", "touch /tmp/x; " + cmds[0], cmds[1].replace('M=""', 'M="$(touch /tmp/x)"')):
        assert roda_hook(mal, {}, None)[0] == -1, mal
    # erros de uso e avisos: pelo script de verdade, numa pasta temporária
    with tempfile.TemporaryDirectory() as tmp:
        ag = Path(tmp) / "proj" / ".claude" / "agents" / "p-dev.md"
        ag.parent.mkdir(parents=True)
        def valida(texto, *args):
            ag.write_text(texto, encoding="utf-8")
            r = subprocess.run([sys.executable, os.path.abspath(__file__), str(ag), *args], capture_output=True, text=True,
                               env=dict(os.environ, CLAUDE_CONFIG_DIR=str(Path(tmp) / "cfg")))
            assert "Traceback" not in r.stderr, r.stderr
            return r.returncode, r.stdout
        fm = "---\nname: p-dev\nmemory: user\nhooks:{0}\n  PreToolUse: []\n---\n# P\n{1}\n"
        bom = fm.format("", "## Como escrever para o usuário\nfrases curtas")
        saida = valida(bom)[1]
        assert "comentário do molde" not in saida and "Como escrever" not in saida, saida
        saida = valida(fm.format("   # remova o bloco cujo item do CONFIG estiver desligado (autonomia.guarda)", "sem a seção"))[1]
        assert "AVISO  comentário do molde sobrou" in saida and "AVISO  sem a seção '## Como escrever para o usuário'" in saida, saida
        saida = valida(bom + "rode `memoria.py novidades p-dev outro user` ao começar\n")[1]
        assert "não começa por 'outro-'" in saida, saida
        assert "não começa por" not in valida(bom + "rode `memoria.py novidades p-dev p user` ao começar\n")[1]
        # memoria.diario × sem-trava: a trava sem a linha do diário no prompt falha; sem-trava com o diário pedido avisa
        com_stop = lambda c, p: ("---\nname: p-dev\nmemory: user\nhooks:\n  Stop:\n    - hooks:\n        - type: command\n          command: "
                                 + json.dumps(c, ensure_ascii=False) + "\n---\n# P\n## Como escrever para o usuário\nx\n" + p)
        diario, sem_trava = "**Ao terminar**: crie `diario/<AAAA-MM-DD-HHMM>-<tema>.md`\n", cmds[1].replace(" em-teste;", " sem-trava;")
        for c, p, achado in ((cmds[1], "", "FALHA  o hook Stop trava"), (sem_trava, diario, "AVISO  o prompt manda gravar"),
                             (cmds[1], diario, None), (sem_trava, "", None)):
            saida = valida(com_stop(c, p))[1]
            for msg in ("FALHA  o hook Stop trava", "AVISO  o prompt manda gravar"):
                assert (msg in saida) == (msg == achado), (msg, c[-80:], p, saida)
        # prova automática: prompt e prova.json coerentes
        arq_p = ag.parents[1] / "hooks" / "prova.json"; arq_p.parent.mkdir(exist_ok=True)
        fala = "**Prova automática**: `pytest -q`.\n"
        for conteudo, p, achado in ((None, fala, "não tem o item"), ('{"p-dev": "pytest -q"}', fala, "OK     prova automática"),
                                    ('{"p-dev": {"comando": "pytest -q"}}', "", "AVISO  prova automática"), ('{"p-dev": {"comando": 3}}', fala, "sem `comando` em texto"),
                                    ("{quebrado", "", "não é um JSON válido"), ('{"outro": "x"}', "", None)):
            arq_p.write_text(conteudo, encoding="utf-8") if conteudo is not None else (arq_p.unlink() if arq_p.exists() else None)
            saida = valida(com_stop(cmds[1], diario + p))[1]
            assert (achado in saida) if achado else ("rova automática" not in saida and "prova.json" not in saida), (conteudo, achado, saida)
        arq_p.unlink()
        rc, saida = valida(bom, "--kit", str(Path(tmp) / "nao-existe"))
        assert rc == 1 and "FALHA  --kit" in saida, saida
        # configuração: CONFIG.md é a fábrica e o CONFIG.local.md sobrepõe chave por chave; só o local não faz da pasta um kit
        k = Path(tmp) / "kit"
        k.mkdir()
        (k / "CONFIG.local.md").write_text("- `agente.prompt_max_linhas`: **3**: x\n", encoding="utf-8")
        rc, saida = valida(bom, "--kit", str(k))
        assert rc == 1 and "FALHA  --kit" in saida, saida
        (k / "CONFIG.md").write_text("- `agente.prompt_max_linhas`: **150**: x\n- `memoria.git`: **sim**: x\n", encoding="utf-8")
        assert le_config(k) == {"agente.prompt_max_linhas": "3", "memoria.git": "sim"}, le_config(k)
        (k / "CONFIG.local.md").write_bytes(b"- `agente.prompt_max_linhas`: **4**: x\n\xff\xfe\n")  # byte fora de UTF-8 não derruba
        assert le_config(k)["agente.prompt_max_linhas"] == "4", le_config(k)
        (k / "CONFIG.local.md").unlink()
        assert le_config(k) == {"agente.prompt_max_linhas": "150", "memoria.git": "sim"}, le_config(k)
        rc, saida = valida(bom, "--projeto", str(Path(tmp) / "nao-existe"))
        assert rc == 1 and "FALHA  --projeto: a pasta não existe" in saida, saida
        # confiança: sem .claude.json diz que não deu para conferir; com ele e sem o aceite, que a pasta não é confiável
        assert "não deu para conferir" in valida(bom)[1] and "ainda não marcada" not in valida(bom)[1]
        (Path(tmp) / "cfg").mkdir()
        (Path(tmp) / "cfg" / ".claude.json").write_text(json.dumps({"projects": {str(Path(tmp).resolve() / "proj"): {"hasTrustDialogAccepted": False}}}), encoding="utf-8")
        saida = valida(bom)[1]
        assert "ainda não marcada como confiável" in saida and "não deu para conferir" not in saida, saida
        # quadro do projeto diferente do kit: avisa; cópia fiel de qualquer um dos dois quadros do kit: não
        kit, q = Path(os.path.abspath(__file__)).parent.parent, ag.parent.parent / "quadro.py"
        if (kit / "CONFIG.md").exists():
            q.write_text("velho", encoding="utf-8")
            assert "está diferente do quadro do kit (scripts/quadro_local.py" in valida(bom, "--kit", str(kit))[1]
            for s in ("quadro_local.py", "quadro.py"):   # quadro velho: comparado com o do nível em que nasceu
                if (kit / "scripts" / s).exists():
                    q.write_text("\n".join((kit / "scripts" / s).read_text(encoding="utf-8").splitlines()[8:][::2]), encoding="utf-8")
                    assert f"está diferente do quadro do kit (scripts/{s}" in valida(bom, "--kit", str(kit))[1], s
            for s in ("quadro_local.py", "quadro.py"):
                if (kit / "scripts" / s).exists():
                    shutil.copy(kit / "scripts" / s, q)
                    assert "diferente do quadro do kit" not in valida(bom, "--kit", str(kit))[1], s
        for ruim in (Path(tmp) / "nao-existe.md", Path(tmp)):   # arquivo que não existe; pasta no lugar do arquivo
            r = subprocess.run([sys.executable, os.path.abspath(__file__), str(ruim)], capture_output=True, text=True)
            assert r.returncode == 1 and "arquivo do agente não encontrado" in r.stdout and "Traceback" not in r.stderr, r
        ag.write_text("x", encoding="utf-8"); ag.chmod(0)
        if not os.access(ag, os.R_OK):   # como root (ou no Windows) o chmod não tira a leitura: não há o que testar
            r = subprocess.run([sys.executable, os.path.abspath(__file__), str(ag)], capture_output=True, text=True)
            assert r.returncode == 1 and "FALHA  não consegui ler" in r.stdout and "Traceback" not in r.stderr, r
        ag.chmod(0o644)
    print("autoteste do validador: tudo OK")


if __name__ == "__main__":
    autoteste() if sys.argv[1:] == ["--autoteste"] else sys.exit(main())
