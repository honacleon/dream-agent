#!/usr/bin/env python3
"""
Minera o histórico de sessões do Claude Code de UM projeto (checkout principal, worktrees
e outros clones do mesmo repositório), ou de todos os projetos (--todos), e gera digests
compactos em Markdown para análise.

Lê:   ~/.claude/projects/*/*.jsonl  (ou $CLAUDE_CONFIG_DIR/projects)
Gera: <saida>/digest-01.md, digest-02.md, ...  (um lote por subagente analista)
      <saida>/resumo.md                         (estatísticas e sinais mais fortes)
      <saida>/agente-<nome>.md                  (só com --agente: cada chamada do subagente e a reação do usuário)

Só extrai o que importa para aprender: mensagens do USUÁRIO, erros de ferramentas,
interrupções e sinais (reclamação, regra, mudança, teste). Texto do assistente é ignorado
de propósito (economia de tokens). Datas no fuso local. Mensagens repetidas por sessões
retomadas (--resume/fork) aparecem uma vez só. Resumos de compactação viram RESUMO (sem sinais).

Os digests contêm mensagens suas: passe --saida para a pasta de rascunho da sessão e apague
quando terminar.

Uso:
  python3 minerar_sessoes.py --saida <pasta>                 # projeto do diretório atual, últimas 100
  python3 minerar_sessoes.py --repo C:/proj --n 50 --lote 20 --saida <pasta>
  python3 minerar_sessoes.py --desde 2026-11-01 --saida <pasta>   # só sessões após o último dreaming
  python3 minerar_sessoes.py --agente loja-scripts --saida <pasta>  # + como o agente se saiu
  python3 minerar_sessoes.py --todos --saida <pasta>               # todos os projetos da máquina
Outras: --incluir <pasta> (sessões de uma pasta que já foi apagada), --sem-clones.
Saída: 0 = digests gerados | 1 = erro | 3 = com --desde, nenhuma sessão nova desde a data (nada a minerar).
"""
import argparse, json, os, re, subprocess, sys, tempfile
from datetime import datetime
from pathlib import Path

SINAIS = {
    "reclamacao": r"\b(de novo|outra vez|j[aá] (te )?(falei|disse|pedi)|quantas vezes|errad[oa]s?|n[aã]o era isso|parou de|quebrou|piorou|n[aã]o funciona|again|wrong|i told you|stop doing)\b",
    "regra": r"\b(sempre|nunca|jamais|regra|obrigat[oó]ri[oa]|proibid[oa]|n[aã]o (pode|quero|fa[cç]a|use|mexa|fica|deve)|tem (que|de)|precisa(m)? (ter|ser|usar|de)|deve(m)? (ser|ter|usar|ficar)|nada de|fica (no|na|em)|always|never|must|don'?t)\b",
    "mudanca": r"\b(mudei de ideia|a partir de agora|agora (vamos|quero|[eé])\b|n[aã]o (vale|usa|fazemos) mais|esquece\b|em vez de|ao inv[eé]s|substitu\w*|deprecad\w*|from now on|instead)",
    "teste": r"\b(s[oó] (quero )?test\w*|test(e|ar|ando|ei|a)\b|experiment\w*|s[oó] pra ver|prova de conceito|poc\b|rascunho|n[aã]o (precisa )?(vira|virar|ser) regra|just (try|test))",
    "preferencia": r"\b(prefiro|gosto (mais )?de|fica melhor|do jeito que|formato|estilo|i prefer|i like)\b",
    "acerto": r"\b(perfeito|exatamente|isso mesmo|[oó]timo|funcionou|show|top|valeu|great|perfect|exactly)\b",
    "custo": r"(\b(custo\w*|custa\w*|gast\w*|dinheiro|caro|barato|tokens|cr[eé]ditos?|d[oó]lar\w*|cost\w*|budget|billing)\b|r\$\s?\d|\$\s?\d)",
}
SINAIS_RE = {k: re.compile(v, re.I) for k, v in SINAIS.items()}
RUIDO = re.compile(r"^\s*<(command-|local-command|system-reminder|bash-|user-memory|task-notification|agent-message)|^Caveat:|^Another Claude session sent a message", re.I)
COMANDO = re.compile(r"<command-name>\s*/?([^<]*?)\s*</command-name>.*?<command-args>(.*?)</command-args>", re.S)
RECUSA = re.compile(r"doesn't want to (proceed|take this action)|tool use was rejected|user rejected", re.I)
RECUSA_FALA = re.compile(r"the user said:\s*(.+)$", re.I | re.S)
COMPACTACAO = re.compile(r"^\s*This session is being continued from a previous conversation", re.I)


def norm(p: str) -> str:
    p = str(p).replace("\\", "/").rstrip("/")
    return p.lower() if os.name == "nt" or re.match(r"^[a-zA-Z]:/", p) else p


def git(args, cwd, timeout=10):
    try:
        r = subprocess.run(["git", "-C", str(cwd)] + args, capture_output=True, text=True, timeout=timeout)
        return r.stdout if r.returncode == 0 else ""
    except Exception:
        return ""


def worktrees(repo):
    """(raizes, principal): checkout principal + worktrees (git worktree list)."""
    raizes, principal = {norm(Path(repo).resolve())}, Path(repo).resolve()
    primeira = True
    for line in git(["worktree", "list", "--porcelain"], repo).splitlines():
        if line.startswith("worktree "):
            p = line[9:].strip()
            if primeira:
                principal, primeira = Path(p), False
            raizes.add(norm(p))
    return raizes, principal


def norm_remote(u):
    u = u.strip().lower()
    u = re.sub(r"^(https?|ssh|git)://", "", u)
    u = re.sub(r"^[^@/]+@", "", u)
    if re.match(r"^[^/]+:[^/]", u):
        u = u.replace(":", "/", 1)
    return re.sub(r"\.git$", "", u.rstrip("/"))


def identidade(repo):
    """Remotes normalizados + commits-raiz: dois clones do mesmo projeto compartilham pelo menos um."""
    rem = {norm_remote(l.split()[1]) for l in git(["remote", "-v"], repo).splitlines() if len(l.split()) > 1}
    raiz = set(git(["rev-list", "--max-parents=0", "HEAD"], repo).split())
    return rem, raiz


def dentro(cwd: str, raizes) -> bool:
    c = norm(cwd)
    return any(c == r or c.startswith(r + "/") for r in raizes)


def primeiro_cwd(f: Path):
    try:
        with f.open(encoding="utf-8", errors="replace") as fh:
            for i, line in enumerate(fh):
                if i > 60:
                    break
                try:
                    d = json.loads(line)
                except Exception:
                    continue
                if isinstance(d, dict) and d.get("cwd"):
                    return d["cwd"]
    except Exception:
        pass
    return None


def local(ts):
    """ISO (UTC 'Z') → datetime no fuso local; None se inválido."""
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone()
    except Exception:
        return None


def textos(content):
    if isinstance(content, str):
        return [content]
    out = []
    if isinstance(content, list):
        for b in content:
            if isinstance(b, dict) and b.get("type") == "text":
                out.append(b["text"] if isinstance(b.get("text"), str) else "")
    return out


# Segredo colado numa sessão não pode chegar ao digest (daí iria para a memória e para o git).
SEGREDO = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY(?: BLOCK)?-----.*?(?:-----END [A-Z ]*PRIVATE KEY(?: BLOCK)?-----|$)"
    r"|\bAKIA[0-9A-Z]{16}\b|\bsk-[\w-]{20,}|\bgh[pousr]_\w{20,}|\bgithub_pat_\w{20,}|\bxox[abprs]-[\w-]{10,}"
    r"|\bhf_[A-Za-z0-9]{30,}|hooks\.slack\.com/services/T\w+/B\w+/\w{16,}|AccountKey=[A-Za-z0-9+/=]{40,}|\b(?:SK|AC)[0-9a-f]{32}\b"
    r"|\bAIza[\w-]{30,}|\beyJ[\w-]{10,}\.[\w-]{10,}\.[\w-]{5,}"
    # os mesmos formatos que o commit da memória barra: Google OAuth, Stripe, SendGrid, npm, GitLab, Basic e "Token <hex>"
    r"|\bya29\.[\w-]{20,}|\b[sr]k_live_[A-Za-z0-9]{10,}|\bSG\.[\w-]{16,}\.[\w-]{16,}|\bnpm_[A-Za-z0-9]{36}|\bglpat-[\w-]{20,}"
    r"|(?i:authorization\W{1,6}basic\s+)[A-Za-z0-9+/=]{16,}|(?i:\btoken\s+)[0-9a-fA-F]{40}"
    r"|(?i:\b(?:db_)?(?:pwd|pass)\s*[=:]\s*[\"']?)(?=[^\s\"',;]*[0-9])(?=[^\s\"',;]*[A-Za-z])[^\s\"',;$/]{6,}"
    # valor de qualquer formato (senha só de letras ou só de números também sai); ficam a contagem (`max_tokens=`), `tokenizer:` e variável (`$TOKEN`)
    r"|(?i:\b(?![\w.-]*tokens\b)(?!tokenizer)(?!secretari[ao])[\w.-]*(?:senha|password|passwd|token|secret|segredo|api[_-]?key|access[_-]?key)[\w.-]*[\"']?\s*[=:]\s*[\"']?(?:bearer\s+)?)(?!\$)[^\s\"',;]{4,}"
    # bot do Discord; "senha do banco: valor"; "the password is valor" (os que o commit da memória também barra)
    r"|\b[MNO][\w-]{23,25}\.[\w-]{6}\.[\w-]{27,}"
    r"|(?i:\b(?:senha|password|passwd)(?:\s+\w+){1,3}\s*[=:]\s*[\"']?)(?=[^\s\"',;]*[0-9])(?=[^\s\"',;]*[A-Za-z])[^\s\"',;]{6,}"
    r"|(?i:\b(?:senha|password|passwd)\s+(?:is|é|eh)\s+[\"']?)(?=\S*[0-9])(?=\S*[A-Za-z])[\w!@#%^&*+.-]{8,}"
    r"|(?i:\bbearer\s+)[\w.~+/-]{16,}=*"
    r"|(?<=://)[^\s/:@]+:[^\s/@]+(?=@)", re.S)


def corta(s: str, n: int) -> str:
    s = SEGREDO.sub("[segredo removido]", re.sub(r"\s+", " ", s)).strip()
    return s if len(s) <= n else s[: n - 1] + "…"


def processa(f: Path, max_chars: int):
    """Eventos: (tipo, ts, texto, tags, uuid)."""
    s = {"id": f.stem, "inicio": None, "fim": None, "branch": None, "cwd": None, "eventos": []}
    ferramentas = {}
    with f.open(encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                continue
            if not isinstance(d, dict):
                continue
            ts = d.get("timestamp") if isinstance(d.get("timestamp"), str) else None
            if ts:
                s["inicio"] = min(s["inicio"] or ts, ts)
                s["fim"] = max(s["fim"] or ts, ts)
            s["branch"] = s["branch"] or d.get("gitBranch")
            s["cwd"] = s["cwd"] or d.get("cwd")
            msg = d.get("message") if isinstance(d.get("message"), dict) else {}
            content = msg.get("content")
            if d.get("type") == "user" and isinstance(d.get("origin"), dict) and d["origin"].get("kind") == "peer":
                continue                                            # relatório de subagente, não fala do usuário
            br = d.get("gitBranch")
            uid = d.get("uuid")
            if d.get("type") == "assistant" and isinstance(content, list):
                for b in content:
                    if isinstance(b, dict) and b.get("type") == "tool_use":
                        inp = b.get("input") if isinstance(b.get("input"), dict) else {}
                        resumo = inp.get("command") or inp.get("file_path") or inp.get("pattern") or inp.get("subagent_type") or inp.get("description") or ""
                        ferramentas[b.get("id")] = f"{b.get('name')}: {corta(str(resumo), 120)}"
                continue
            if d.get("type") != "user" or d.get("isMeta") or d.get("isSidechain"):
                continue
            if isinstance(content, list):
                for b in content:
                    if isinstance(b, dict) and b.get("type") == "tool_result" and b.get("is_error"):
                        c = b.get("content")
                        c = " ".join(textos(c)) if not isinstance(c, str) else c
                        alvo = ferramentas.get(b.get('tool_use_id'), '?')
                        if RECUSA.search(c or ""):
                            fala = RECUSA_FALA.search(c)
                            if fala:   # recusa com comentário: o comentário é mensagem do usuário (com sinais)
                                t = fala.group(1)
                                tags = [k for k, rx in SINAIS_RE.items() if rx.search(t)]
                                s["eventos"].append(("RECUSOU", ts, f"[{alvo}] " + (f"{{{','.join(tags)}}} " if tags else "") + corta(t, max_chars), tags, uid, br))
                            else:
                                s["eventos"].append(("RECUSOU", ts, f"[{alvo}]", [], uid, br))
                            continue
                        s["eventos"].append(("ERRO", ts, f"[{alvo}] {corta(c, 300)}", [], uid, br))
            for t in textos(content):
                t = re.sub(r"<system-reminder>.*?</system-reminder>", "", t, flags=re.S)   # tira o lembrete, fica o texto do usuário
                cm = COMANDO.search(t)
                if cm:   # /comando args: os argumentos são o pedido do usuário
                    if not cm.group(2).strip():
                        continue
                    t = f"/{cm.group(1).strip()} {cm.group(2).strip()}"
                elif not t.strip() or RUIDO.search(t):
                    continue
                if "[Request interrupted by user" in t:
                    s["eventos"].append(("INTERROMPEU", ts, "", [], uid, br))
                    continue
                if d.get("isCompactSummary") or COMPACTACAO.search(t):
                    s["eventos"].append(("RESUMO", ts, corta(t, max_chars), [], uid, br))
                    continue
                tags = [k for k, rx in SINAIS_RE.items() if rx.search(t)]
                s["eventos"].append(("USUARIO", ts, (f"{{{','.join(tags)}}} " if tags else "") + corta(t, max_chars), tags, uid, br))
    return s


def md_sessao(s):
    ini, fim = local(s["inicio"]), local(s["fim"])
    periodo = (ini.strftime("%Y-%m-%d %H:%M") if ini else "?") + (" → " + fim.strftime("%Y-%m-%d %H:%M") if fim else "")
    sinais = ", ".join(f"{k}={v}" for k, v in s["contagem"].items() if v)
    linhas = [f"## Sessão {s['id'][:8]} — {periodo} — branch `{s['branch'] or '?'}`",
              f"cwd: `{s['cwd']}` | erros de ferramenta: {s['erros']} | recusas: {s['recusas']} | interrupções: {s['interrupcoes']} | sinais: {sinais or '-'}", ""]
    for tipo, ts, txt, *_ in s["eventos"]:
        dt = local(ts)
        quando = dt.strftime("%m-%d %H:%M") if dt else "?"
        linhas.append(f"- **{tipo}** {quando} {txt}".rstrip())
    return "\n".join(linhas) + "\n"


def usos_do_agente(f: Path, nome: str, max_chars: int, vistos=None):
    """Cada vez que a sessão chamou o subagente `nome`: o pedido, o resultado,
    se deu erro, e a PRIMEIRA mensagem do usuário depois (a reação dele)."""
    usos, pendentes, aguardando, fundo = [], {}, [], {}   # fundo: agentId → uso lançado em segundo plano
    vistos = {} if vistos is None else vistos   # tool_use id → uso (compartilhado entre os arquivos)
    with f.open(encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                continue
            if not isinstance(d, dict) or d.get("isSidechain"):
                continue
            content = d["message"].get("content") if isinstance(d.get("message"), dict) else None
            if d.get("type") == "assistant" and isinstance(content, list):
                for b in content:
                    if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") in ("Agent", "Task"):
                        if b.get("id") in vistos:                   # sessão retomada repete as linhas antigas:
                            pendentes[b.get("id")] = vistos[b.get("id")]   # reata o mesmo uso (a reação ou o relatório
                            continue                                # podem só existir no arquivo retomado), sem contar de novo
                        inp = b.get("input") if isinstance(b.get("input"), dict) else {}
                        if str(inp.get("subagent_type", "")).lower() == nome.lower():
                            u = {"sessao": f.stem[:8], "ts": d.get("timestamp"), "pedido": corta(str(inp.get("prompt") or inp.get("description") or ""), max_chars),
                                 "resultado": "", "erro": False, "recusada": False, "reacao": ""}
                            pendentes[b.get("id")] = u
                            vistos[b.get("id")] = u
                            usos.append(u)
                continue
            if d.get("type") != "user":
                continue
            # agente em segundo plano: o relatório final chega depois, numa mensagem do próprio agente
            org = d.get("origin") if isinstance(d.get("origin"), dict) else {}
            if fundo and org.get("kind") == "peer" and org.get("from") in fundo:
                u = fundo.pop(org["from"])
                corpo = str(org.get("body") or (content if isinstance(content, str) else " ".join(textos(content))))
                corpo = corpo.split("The report follows:", 1)[-1]
                u["resultado"] = corta(" ".join(corpo.split()), 400)
                aguardando.append(u)
                continue
            if fundo and isinstance(content, str) and "<task-notification>" in content:
                m = re.search(r"<task-id>([^<]+)</task-id>", content)
                if m and m.group(1).strip() in fundo:
                    u = fundo[m.group(1).strip()]
                    st = re.search(r"<status>([^<]+)</status>", content)
                    if st and st.group(1).strip().lower() in ("failed", "killed", "error"):
                        u["erro"] = True
                    r = re.search(r"<result>(.*?)</result>", content, re.S)
                    if r or st:
                        fundo.pop(m.group(1).strip())
                        u["resultado"] = corta(" ".join((r.group(1) if r else "(terminou com erro, sem relatório)" if u["erro"]
                                                         else "(terminou; o relatório não ficou gravado na sessão)").split()), 400)
                        aguardando.append(u)
                continue
            if d.get("isMeta"):
                continue
            if isinstance(content, list):
                for b in content:
                    if isinstance(b, dict) and b.get("type") == "tool_result" and b.get("tool_use_id") in pendentes:
                        u = pendentes.pop(b.get("tool_use_id"))
                        c = b.get("content")
                        u["erro"] = bool(b.get("is_error"))
                        txt = c if isinstance(c, str) else " ".join(textos(c))
                        if RECUSA.search(txt or ""):                # o usuário recusou a chamada: o agente nem rodou
                            fala = RECUSA_FALA.search(txt)
                            u["erro"], u["recusada"] = False, True
                            u["resultado"] = "(chamada recusada pelo usuário)"
                            u["reacao"] = corta(fala.group(1).strip(), max_chars) if fala else ""
                            continue
                        tur = d.get("toolUseResult") if isinstance(d.get("toolUseResult"), dict) else {}
                        aid = tur.get("agentId") if tur.get("isAsync") else None
                        if not aid and "Async agent launched" in (txt or ""):
                            ma = re.search(r"agentId:\s*([A-Za-z0-9_-]+)", txt)
                            aid = ma.group(1) if ma else None
                        if aid and not u["erro"]:
                            u["resultado"] = "(em segundo plano; a sessão terminou antes do relatório)"
                            fundo[aid] = u
                            continue
                        u["resultado"] = corta(txt, 400)
                        aguardando.append(u)
            for t in textos(content):
                if "[Request interrupted by user" in t or d.get("isCompactSummary") or COMPACTACAO.search(t):
                    continue                                        # não é a reação do usuário
                if t.strip() and not RUIDO.search(t) and aguardando:
                    for u in aguardando:
                        u["reacao"] = corta(t, max_chars)
                    aguardando = []
    return usos


def md_agente(nome, usos):
    erros = sum(u["erro"] for u in usos)
    sinais = {k: sum(1 for u in usos if rx.search(u["reacao"])) for k, rx in SINAIS_RE.items()}
    recusadas = sum(u.get("recusada", False) for u in usos)
    linhas = [f"# Usos do agente `{nome}` — {len(usos)} chamadas, {erros} com erro" + (f", {recusadas} recusadas por você antes de rodar" if recusadas else ""),
              "Reações do usuário logo depois do resultado: " + (", ".join(f"{k}={v}" for k, v in sinais.items() if v) or "nenhuma com sinal"), ""]
    for u in usos:
        tags = [k for k, rx in SINAIS_RE.items() if rx.search(u["reacao"])]
        quando = local(u["ts"])
        data = f"{quando:%Y-%m-%d %H:%M}" if quando else "(sem data)"
        rotulo = " — ERRO" if u["erro"] else " — RECUSADA" if u.get("recusada") else ""
        linhas += [f"## {data} — sessão {u['sessao']}{rotulo}",
                   f"- **PEDIDO** {u['pedido']}", f"- **RESULTADO** {u['resultado']}",
                   f"- **REAÇÃO** {('{' + ','.join(tags) + '} ') if tags else ''}{u['reacao'] or '(nenhuma)'}", ""]
    return "\n".join(linhas)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", action="append", help="repositório (repita para vários; padrão: diretório atual)")
    ap.add_argument("--n", type=int, default=100, help="quantas sessões mais recentes")
    ap.add_argument("--lote", type=int, default=20, help="sessões por arquivo digest")
    ap.add_argument("--desde", help="AAAA-MM-DD: só sessões modificadas a partir desta data")
    ap.add_argument("--max-chars", type=int, default=700, help="corte por mensagem do usuário")
    ap.add_argument("--saida", help="diretório de saída (padrão: pasta temporária nova)")
    ap.add_argument("--sem-clones", action="store_true", help="não procurar outros clones do mesmo repositório")
    ap.add_argument("--incluir", action="append", default=[], help="pasta extra cujas sessões entram (ex.: clone que já foi apagado)")
    ap.add_argument("--todos", action="store_true", help="ignora o projeto: lê as sessões de TODOS os projetos da máquina")
    ap.add_argument("--agente", help="nome de um subagente: gera também agente-<nome>.md com cada chamada dele e a sua reação")
    a = ap.parse_args()
    if a.n < 1 or a.lote < 1:
        sys.exit("--n e --lote precisam ser 1 ou mais.")
    if a.max_chars < 1:
        sys.exit("--max-chars precisa ser 1 ou mais.")
    def avisa(msg):
        print(f"AVISO: {msg}", file=sys.stderr)
    if a.saida and os.path.isdir(a.saida):   # sobras de uma execução anterior, mesmo que esta termine sem sessões
        for padrao in ("digest-*.md", "resumo.md") + ((f"agente-{re.sub(r'[^a-zA-Z0-9_-]+', '-', a.agente)}.md",) if a.agente else ()):
            for old in Path(a.saida).glob(padrao):
                old.unlink()
    if a.todos and (a.repo or a.incluir or a.sem_clones):
        avisa("--todos lê todos os projetos: --repo, --incluir e --sem-clones foram ignorados.")
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # Windows: evita quebrar no "→"
    except Exception:
        pass
    os.umask(0o077)                                                 # digests legíveis só por você

    raizes, repos, top = set(), [], ""
    for r in (a.repo or ["."]):
        if not os.path.isdir(r):
            if a.todos:
                continue
            sys.exit(f"--repo: pasta não existe: {r}")
        t = git(["rev-parse", "--show-toplevel"], r).strip()
        if not t and not a.todos:
            avisa(f"{os.path.abspath(r)} não é um repositório git: entram as sessões de TUDO o que está dentro dessa pasta "
                  "(se ela contém vários projetos, eles vêm misturados).")
        rr, principal = worktrees(Path(t or r))
        raizes |= rr; repos.append(principal); top = top or t
    repo = repos[0] if repos else Path.cwd()
    raizes |= {norm(os.path.abspath(x)) for x in a.incluir}

    base = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"   # definida mas vazia = não definida
    if not base.exists():
        sys.exit(f"Não achei {base}. Sem histórico local do Claude Code nesta máquina.")

    d = (a.desde or "").strip().strip("<>").lower()
    if not d or d in ("nunca", "never", "aaaa-mm-dd"):
        desde = 0
    else:
        try:
            desde = datetime.fromisoformat(d[:10]).astimezone().timestamp()   # meia-noite no fuso local, como as datas dos digests
        except ValueError:
            sys.exit(f"--desde inválido: {a.desde!r} (use AAAA-MM-DD, ou 'nunca')")
    def nada(msg):   # com --desde, "nada novo" não é erro: sai com 3 e diz que o corte foi a data
        if not desde:
            sys.exit(msg)
        print(f"Nenhuma sessão nova com mensagens desde {d[:10]} (--desde): nada a minerar.", file=sys.stderr)
        sys.exit(3)
    candidatos = []
    for f in base.glob("*/*.jsonl"):
        mt = f.stat().st_mtime
        if mt >= desde:
            candidatos.append((mt, f, primeiro_cwd(f)))

    # outros clones do mesmo repositório (mesmo remote ou mesmo commit-raiz)
    clones = set()
    if not a.todos and not a.sem_clones and top:
        rem0, raiz0 = set(), set()
        for r in repos:
            x, y = identidade(r); rem0 |= x; raiz0 |= y
        cache = {}
        for _, _, cwd in candidatos:
            if not cwd or dentro(cwd, raizes | clones) or not os.path.isdir(cwd):
                continue
            t = git(["rev-parse", "--show-toplevel"], cwd).strip()
            if not t or t in cache:
                continue
            rem, raiz = identidade(t)
            cache[t] = bool((rem0 & rem) or (raiz0 & raiz))
            if cache[t]:
                r2, _ = worktrees(t)
                clones |= r2
    todas = raizes | clones
    # sessões de pastas que não existem mais: não dá para saber se eram do projeto; lista para o usuário decidir
    ausentes = {}
    for _, _, cwd in candidatos:
        if not a.todos and cwd and not dentro(cwd, todas) and not os.path.isdir(cwd):
            ausentes[cwd] = ausentes.get(cwd, 0) + 1

    achados = sorted(((mt, f) for mt, f, cwd in candidatos if cwd and (a.todos or dentro(cwd, todas))), reverse=True)[: a.n]
    if not achados:
        nada(f"Nenhuma sessão encontrada para {'todos os projetos' if a.todos else sorted(todas)} em {base}.")

    # processa da mais antiga para a mais nova: a cópia original de uma mensagem fica na sessão de origem
    def com_mtime(mt, f):
        s = processa(f, a.max_chars); s["mtime"] = mt; return s
    sessoes = sorted((com_mtime(mt, f) for mt, f in achados), key=lambda s: (s["inicio"] or "", s["mtime"]))
    vistos = set()
    for s in sessoes:
        evs = [e for e in s["eventos"] if not e[4] or e[4] not in vistos]
        vistos.update(e[4] for e in s["eventos"] if e[4])
        if desde:   # sessão retomada copia mensagens antigas: com --desde, só entra o que é novo
            evs = [e for e in evs if e[1] and (local(e[1]) is None or local(e[1]).timestamp() >= desde)]
        s["branch"] = next((e[5] for e in evs if e[5]), s["branch"])
        s["eventos"] = evs
        tss = [e[1] for e in evs if e[1]]
        if tss:                       # período da sessão = só o que é dela (sem as mensagens herdadas)
            s["inicio"], s["fim"] = min(tss), max(tss)
        s["contagem"] = {k: sum(k in e[3] for e in evs) for k in SINAIS}
        s["erros"] = sum(e[0] == "ERRO" for e in evs)
        s["recusas"] = sum(e[0] == "RECUSOU" for e in evs)
        s["interrupcoes"] = sum(e[0] == "INTERROMPEU" for e in evs)
    sessoes = [s for s in sessoes if s["eventos"]]
    sessoes.sort(key=lambda s: s["fim"] or "", reverse=True)        # digest: mais recentes primeiro
    if not sessoes:
        nada("Sessões encontradas, mas nenhuma com mensagens do usuário.")

    nome = "todos-projetos" if a.todos else (re.sub(r"[^a-z0-9]+", "-", repo.name.lower()).strip("-") or "projeto")
    out = Path(a.saida) if a.saida else Path(tempfile.mkdtemp(prefix=f"criar-agente-{nome}-"))
    try:
        out.mkdir(parents=True, exist_ok=True)
    except OSError as e:                                        # /dev/null, arquivo no lugar da pasta, pasta sem permissão
        sys.exit(f"--saida: não deu para usar {out} como pasta de saída ({e.strerror or e}).")
    for padrao in ("digest-*.md", "resumo.md") + ((f"agente-{re.sub(r'[^a-zA-Z0-9_-]+', '-', a.agente)}.md",) if a.agente else ()):   # sobras de uma execução anterior na mesma pasta
        for old in out.glob(padrao):
            old.unlink()

    arquivos = []
    for i in range(0, len(sessoes), a.lote):
        p = out / f"digest-{i // a.lote + 1:02d}.md"
        bloco = sessoes[i: i + a.lote]
        cab = f"# Digest {i // a.lote + 1} — sessões {i + 1}..{i + len(bloco)} (mais recentes primeiro; datas no fuso local)\n\n"
        p.write_text(cab + "\n".join(md_sessao(s) for s in bloco), encoding="utf-8")
        arquivos.append(p)

    tot = {k: sum(s["contagem"][k] for s in sessoes) for k in SINAIS}
    datas = [d for s in sessoes for d in (local(s["inicio"]), local(s["fim"])) if d]
    ini, fim = (min(datas), max(datas)) if datas else (datetime.now(), datetime.now())
    resumo = [f"# Resumo da mineração — {nome if a.todos else repo.name}", "",
              f"- Raízes (principal + worktrees{' + --incluir' if a.incluir else ''}): {'TODOS os projetos' if a.todos else ', '.join(sorted(raizes))}",
              f"- Outros clones do mesmo repositório: {', '.join(sorted(clones)) or 'nenhum'}",
              f"- Sessões de pastas que não existem mais (fora da análise; se forem deste projeto, rode de novo com --incluir <pasta>): "
              + (", ".join(f"{k} ({v})" for k, v in sorted(ausentes.items(), key=lambda x: -x[1])[:10]) or "nenhuma"),
              f"- Sessões analisadas: {len(sessoes)} | período: {ini:%Y-%m-%d} → {fim:%Y-%m-%d}",
              f"- Erros de ferramenta: {sum(s['erros'] for s in sessoes)} | recusas: {sum(s['recusas'] for s in sessoes)} | interrupções do usuário: {sum(s['interrupcoes'] for s in sessoes)}",
              f"- Sinais: " + ", ".join(f"{k}={v}" for k, v in tot.items()),
              f"- Branches: " + ", ".join(sorted({s['branch'] or '?' for s in sessoes})), "",
              "## Lotes para análise", *[f"- {p}" for p in arquivos]]
    if a.todos:
        cwd_de = {f: cwd for _, f, cwd in candidatos}
        por_pasta = {}
        for _, f in achados:
            por_pasta[cwd_de.get(f) or "?"] = por_pasta.get(cwd_de.get(f) or "?", 0) + 1
        resumo[5:5] = ["- Sessões por pasta (as N mais recentes da máquina inteira): "
                       + ", ".join(f"{k} ({v})" for k, v in sorted(por_pasta.items(), key=lambda x: -x[1]))]
    if a.agente:
        ja = {}
        usos = [u for _, f in sorted(achados) for u in usos_do_agente(f, a.agente, a.max_chars, ja)]
        if desde:   # com --desde, só as chamadas feitas a partir da data
            usos = [u for u in usos if not local(u["ts"]) or local(u["ts"]).timestamp() >= desde]
        usos.sort(key=lambda u: u["ts"] or "", reverse=True)
        pa = out / f"agente-{re.sub(r'[^a-zA-Z0-9_-]+', '-', a.agente)}.md"
        pa.write_text(md_agente(a.agente, usos) + "\n", encoding="utf-8")
        resumo += ["", f"## Agente `{a.agente}`", f"- Chamadas encontradas: {len(usos)} | com erro: {sum(u['erro'] for u in usos)}", f"- {pa}"]
        if not usos:
            resumo += [f"- Nenhuma chamada a `{a.agente}` nestas sessões: confira o nome (é o `name` do agente), ou ele nunca foi chamado como subagente "
                       "(execuções com `claude --agent` aparecem só nos digests)."]
    resumo += ["", f"⚠️ Os digests{' e o arquivo do agente' if a.agente else ''} contêm mensagens suas. Apague `{out}` quando terminar."]
    if a.todos:   # linhas que só fazem sentido para um projeto
        resumo = [l for l in resumo if not l.startswith(("- Outros clones do mesmo", "- Sessões de pastas que não existem mais"))]
    (out / "resumo.md").write_text("\n".join(resumo) + "\n", encoding="utf-8")
    print("\n".join(resumo))


def autoteste():
    for s in ("use AKIAABCDEFGHIJKLMNOP aqui", "hf_" + "a1B2" * 9, "https://hooks.slack.com/services/T01AB/B02CD/" + "x9" * 10,
              "AccountKey=" + "Ab1+" * 12, "SK" + "0a1b" * 8, "senha=hunter2", "DB_PASSWORD: abc123", "sk-ant-api03-abcdefghijklmnopqrstuv",
              "ghp_abcdefghijklmnopqrstuvwxyz0123", "Authorization: Bearer abcdefghijklmnop1234", "postgres://u:s3nh4@host/db",
              '"api_key": "zzzz9999"', "-----BEGIN RSA PRIVATE KEY----- MIIE -----END RSA PRIVATE KEY-----"):
        assert "[segredo removido]" in corta(s, 700), s
    for s in ("sk_live_abcdef1234567890", "glpat-abcdefghij0123456789", "db_pass=Hunter2xx", "Authorization: Basic dXNlcjpzZW5oYTEyMzQ1Ng=="):
        assert "[segredo removido]" in corta(s, 700), s
    for s in ("M" + "a1B2" * 6 + ".abc123." + "x9Y8" * 7, "senha do banco: Abc12345xyz", "the password is Hunter2abc"):
        assert "[segredo removido]" in corta(s, 700), s
    for s in ("api_key=abcdefgh", "password: hunter", "password=12345678", "token=1234"):
        assert "[segredo removido]" in corta(s, 700), s
    for s in ("tokenizer: bert-base-uncased", "max_tokens=4096", "token = $TOKEN", "a senha é guardada no cofre",
              "cd $(pwd) && ls", "bypass=Hunter2xx", "npm_config_cache=/tmp/x", "pwd=/home/u/proj"):
        assert corta(s, 700) == s, s
    for s in ("o token expirou ontem", "veja a senha do cofre", "arquivo: quadro_local.py linha 20", "https://github.com/a/b"):
        assert corta(s, 700) == s, s
    sinais = lambda t: {k for k, rx in SINAIS_RE.items() if rx.search(t)}
    assert sinais("Sempre rode os testes antes do commit") == {"regra"}   # "testes" é a suíte do projeto, não experimento
    for s in ("isso foi só um teste", "vou testar uma ideia", "é uma POC", "só testes, não vira regra", "é um experimento"):
        assert "teste" in sinais(s), s
    assert "custo" not in sinais("meu token ghp_abcdefghijklmnopqrstuvwxyz0123")   # "token" no singular é credencial, não gasto
    for s in ("isso gasta muitos tokens", "quantos tokens isso usa?"):
        assert "custo" in sinais(s), s
    with tempfile.TemporaryDirectory() as tmp:
        eu = lambda *args: subprocess.run([sys.executable, os.path.abspath(__file__), "--repo", tmp, "--sem-clones", "--saida", tmp + "/out", *args],
                                          capture_output=True, text=True, env=dict(os.environ, CLAUDE_CONFIG_DIR=tmp))
        for n in ("0", "-5"):
            r = eu("--max-chars", n)
            assert r.returncode == 1 and "--max-chars" in r.stderr and "Traceback" not in r.stderr, r
        os.makedirs(tmp + "/projects/x")
        with open(tmp + "/projects/x/s.jsonl", "w", encoding="utf-8") as fh:
            fh.write(json.dumps({"type": "user", "cwd": tmp, "timestamp": "2026-01-01T10:00:00Z", "message": {"role": "user", "content": "oi"}}) + "\n")
        r = eu("--desde", "2999-01-01")
        assert r.returncode == 3 and "--desde" in r.stderr, r   # nada novo desde a data: avisa o motivo, não é erro
        assert eu("--desde", "nunca").returncode == 0
        r = eu("--saida", tmp + "/projects/x/s.jsonl")          # arquivo no lugar da pasta: mensagem curta, sem traceback
        assert r.returncode == 1 and "--saida" in r.stderr and "Traceback" not in r.stderr, r
        r = subprocess.run([sys.executable, os.path.abspath(__file__), "--repo", tmp, "--sem-clones", "--saida", tmp + "/out2"],
                           capture_output=True, text=True, env=dict(os.environ, CLAUDE_CONFIG_DIR="", HOME=tmp + "/casa", USERPROFILE=tmp + "/casa"))
        assert os.path.join(tmp, "casa", ".claude", "projects") in r.stderr, r   # CLAUDE_CONFIG_DIR vazio vale como não definido: procura em ~/.claude
    print("autoteste da mineração: tudo OK")


if __name__ == "__main__":
    autoteste() if sys.argv[1:] == ["--autoteste"] else main()
