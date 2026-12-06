#!/usr/bin/env python3
"""
Atualiza os agentes do kit nesta máquina. Roda do kit; não é copiado para os projetos.

Uso:  python3 atualizar.py                     relatório: cada pasta com agentes do kit e o que ficou para trás
      python3 atualizar.py --aplicar <pasta>    recopia os scripts do kit nessa pasta, testa e commita
      python3 atualizar.py --autoteste

Não mexe no texto dos agentes: as partes novas do template entram pela manutenção do kit (guia 09,
"Sincronizar"), numa sessão do Claude Code na pasta. O relatório diz quais agentes precisam.
Nunca commita na branch padrão (main/master) nem por cima de mudança não commitada.
"""
from __future__ import annotations  # anotações `X | None` não quebram no Python 3.9

import argparse, contextlib, io, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT / "scripts"))
import quadro_local as ql  # noqa: E402  (descoberta de projetos e worktrees, a mesma do painel)

MARCA = "<!-- criar-agente v"
COPIAS = {  # script do kit → onde ele mora no projeto
    "guarda.py": ".claude/hooks/guarda.py",
    "memoria.py": ".claude/hooks/memoria.py",
    "commit_memoria.sh": ".claude/hooks/commit_memoria.sh",
    "quadro_local.py": ".claude/quadro.py",
}
PARTES = {  # trecho que todo agente do kit atual tem → o que falta, em palavras do dono
    "## Como escrever para o usuário": "seção 'Como escrever para o usuário'",
    "memoria.py novidades": "leitura da memória dos colegas ao começar",
}


def _igual(a: Path, b: Path) -> bool:
    return a.read_bytes().replace(b"\r\n", b"\n") == b.read_bytes().replace(b"\r\n", b"\n")


def pastas(candidatas: list[Path]) -> list[Path]:
    """Cada pasta (checkout ou worktree) com agente do kit, sem repetir: link para a mesma pasta conta uma vez.
    As cópias de trabalho das tarefas do quadro (<projeto>/.claude/worktrees/<tarefa>) ficam de fora: guardam uma cópia
    antiga dos agentes, somem com a tarefa e não são instalação a atualizar."""
    vistas, saida = set(), []
    for c in candidatas:
        raiz = ql._raiz_de(c, Path.home()) if c.is_dir() else None
        for p in ql._checkouts(raiz) if raiz else []:
            p = p.resolve()
            if p in vistas or not p.is_dir() or (p.parent.name == "worktrees" and p.parent.parent.name == ".claude"):
                continue
            vistas.add(p)
            if any(MARCA in f.read_text(encoding="utf-8", errors="replace") for f in (p / ".claude" / "agents").glob("*.md")):
                saida.append(p)
    return saida


def quadro_github(arq: Path, gh: Path, loc: Path) -> bool:
    """O quadro do projeto é o do nível github? É, se for igual ao `scripts/quadro.py` do kit ou, diferente dos dois, se tiver
    mais linhas em comum com ele do que com o `scripts/quadro_local.py`: um quadro velho continua do nível em que nasceu.
    (O validar_agente.py tem a mesma função: mudou aqui, mude lá.)"""
    linhas = lambda f: set(f.read_text(encoding="utf-8", errors="replace").splitlines()) if f.is_file() else set()
    a = linhas(arq)
    if not a or a == linhas(loc):
        return False
    return a == linhas(gh) or len(a & linhas(gh)) > len(a & linhas(loc))


def _fonte(p: Path, kit_nome: str, dest: str) -> Path:
    """O script do kit que mora em `dest`. O quadro tem dois: no nível github o projeto usa o `quadro.py`, não o local."""
    if dest.endswith("quadro.py") and quadro_github(p / dest, KIT / "scripts" / "quadro.py", KIT / "scripts" / "quadro_local.py"):
        return KIT / "scripts" / "quadro.py"
    return KIT / "scripts" / kit_nome


def situacao(p: Path) -> dict:
    agentes = {f.stem: f.read_text(encoding="utf-8", errors="replace") for f in sorted((p / ".claude" / "agents").glob("*.md"))}
    agentes = {n: t for n, t in agentes.items() if MARCA in t}
    velhos = [dest for s, dest in COPIAS.items() if (p / dest).is_file() and not _igual(p / dest, _fonte(p, s, dest))]
    texto = {n: [o for trecho, o in PARTES.items() if trecho not in t] for n, t in agentes.items()}
    rc, branch = ql._git(p, "symbolic-ref", "-q", "--short", "HEAD")
    rc_w, lista = ql._git(p, "worktree", "list", "--porcelain")
    m = re.search(r"^worktree (.+)$", lista, re.M) if rc_w == 0 else None
    principal = Path(m.group(1)).resolve() if m else p  # a checkout principal do repositório (a primeira da lista do git)
    return {"pasta": p, "principal": principal, "branch": branch.strip() if rc == 0 else "", "agentes": list(agentes), "velhos": velhos,
            "texto": {n: f for n, f in texto.items() if f}}


def relatorio(lista: list[dict]) -> str:
    linhas = []
    for s in lista:
        linhas.append(f"\n{s['pasta']}  (branch {s['branch'] or 'nenhuma'})  agentes: {', '.join(s['agentes'])}")
        if s["principal"] != s["pasta"]:  # os mesmos agentes, em outra branch do mesmo repositório: não são cópias soltas
            linhas.append(f"  worktree de {s['principal']}: atualize uma branch só e traga para as outras com merge")
        linhas.append("  scripts: " + (", ".join(Path(v).name for v in s["velhos"]) + " para trás" if s["velhos"] else "em dia"))
        for n, faltas in s["texto"].items():
            linhas.append(f"  texto de {n}: falta {'; '.join(faltas)}")
        if s["velhos"]:
            linhas.append(f"  → python3 {Path(__file__).resolve()} --aplicar {s['pasta']}")
        if s["texto"]:
            linhas.append('  → numa sessão nessa pasta: "sincronize os agentes deste projeto com o kit (guia 09)"')
    return "\n".join(linhas) if linhas else "Nenhuma pasta com agente do kit encontrada."


def aplicar(p: Path) -> int:
    s = situacao(p)
    if not s["agentes"]:
        print(f"{p}: nenhum agente do kit aqui")
        return 2
    if not s["velhos"]:
        print(f"{p}: scripts já em dia")
        return 0
    repo = ql._git(p, "rev-parse", "--is-inside-work-tree")[0] == 0
    if repo and s["branch"] in ("", "main", "master"):
        print(f"{p}: branch {s['branch'] or '(HEAD solto)'}: não commito aqui. Abra uma branch e rode de novo.")
        return 2
    sujos = [d for d in s["velhos"] if repo and ql._git(p, "status", "--porcelain", "--", d)[1].strip()]
    if sujos:
        print(f"{p}: {', '.join(sujos)} com mudança não commitada; commite ou descarte antes.")
        return 2
    guarda_antes = {d: (p / d).read_bytes() for d in s["velhos"]}
    for kit_nome, dest in COPIAS.items():
        if dest in s["velhos"]:
            shutil.copy2(_fonte(p, kit_nome, dest), p / dest)
    testes = [[sys.executable, str(p / d), "--autoteste"] + (["--projeto", str(p)] if d.endswith("guarda.py") else [])
              for d in s["velhos"] if d.endswith(".py")]
    for t in testes:
        r = subprocess.run(t, cwd=str(p), capture_output=True, text=True, timeout=600)
        if r.returncode:
            for d, conteudo in guarda_antes.items():  # teste falhou: volta tudo como estava
                (p / d).write_bytes(conteudo)
            print(f"{p}: autoteste de {Path(t[1]).name} falhou; nada mudou.\n{(r.stdout + r.stderr)[-1500:]}")
            return 1
    if repo:
        ql._git(p, "add", "--", *s["velhos"])
        rc, erro = ql._git(p, "commit", "-q", "-m", "chore(agentes): scripts do kit criar-agente atualizados", "--", *s["velhos"])
        if rc:
            print(f"{p}: copiei e testei, mas o commit falhou: {erro[:300]}")
            return 1
    print(f"{p}: {', '.join(Path(v).name for v in s['velhos'])} atualizados" + (f" e commitados na branch {s['branch']}" if repo else ""))
    if s["texto"]:
        print('Falta o texto dos agentes: numa sessão nessa pasta, "sincronize os agentes deste projeto com o kit (guia 09)".')
    return 0


def autoteste() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp).resolve()
        env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
        os.environ.update(env)
        proj = tmp / "proj"
        (proj / ".claude" / "agents").mkdir(parents=True)
        (proj / ".claude" / "hooks").mkdir()
        (proj / ".claude" / "agents" / "p-dev.md").write_text("---\nname: p-dev\n---\nmemoria.py novidades\n<!-- criar-agente v1 | x -->\n", encoding="utf-8")
        (proj / ".claude" / "agents" / "outro.md").write_text("sem marca", encoding="utf-8")
        (proj / ".claude" / "hooks" / "memoria.py").write_text("velho", encoding="utf-8")
        (proj / ".claude" / "hooks" / "guarda.py").write_text("velho", encoding="utf-8")
        shutil.copy2(KIT / "scripts" / "commit_memoria.sh", proj / ".claude" / "hooks" / "commit_memoria.sh")
        for cmd in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-q", "-m", "i"]):
            assert ql._git(proj, *cmd)[0] == 0, cmd
        (tmp / "link").symlink_to(proj)
        achadas = pastas([proj, tmp / "link", tmp / "nao-existe"])
        assert achadas == [proj], achadas
        tarefa = proj / ".claude" / "worktrees" / "t1"          # cópia de trabalho de uma tarefa do quadro: fica fora da lista
        assert ql._git(proj, "worktree", "add", "-q", "-b", "t1", str(tarefa))[0] == 0 and (tarefa / ".claude" / "agents" / "p-dev.md").is_file()
        assert pastas([proj]) == [proj], pastas([proj])
        assert ql._git(proj, "worktree", "remove", "--force", str(tarefa))[0] == 0 and ql._git(proj, "branch", "-D", "t1")[0] == 0
        s = situacao(proj)
        assert s["agentes"] == ["p-dev"] and s["velhos"] == [".claude/hooks/guarda.py", ".claude/hooks/memoria.py"], s
        assert s["texto"] == {"p-dev": [PARTES["## Como escrever para o usuário"]]}, s["texto"]
        assert s["principal"] == proj
        rel = relatorio([s])
        assert "memoria.py para trás" in rel and "--aplicar" in rel and "guia 09" in rel
        assert aplicar(proj) == 2 and (proj / ".claude" / "hooks" / "memoria.py").read_text() == "velho"  # main: recusa
        assert ql._git(proj, "checkout", "-q", "-b", "agentes")[0] == 0
        (proj / ".claude" / "hooks" / "memoria.py").write_text("mexido", encoding="utf-8")
        saida = io.StringIO()
        with contextlib.redirect_stdout(saida):
            assert aplicar(proj) == 2  # mudança não commitada: recusa
        assert "memoria.py com mudança" in saida.getvalue() and "guarda.py" not in saida.getvalue(), saida.getvalue()  # só o sujo
        assert ql._git(proj, "checkout", "-q", "--", ".")[0] == 0
        assert aplicar(proj) == 0 and _igual(proj / ".claude" / "hooks" / "memoria.py", KIT / "scripts" / "memoria.py")
        assert ql._git(proj, "status", "--porcelain")[1].strip() == "" and "scripts do kit" in ql._git(proj, "log", "-1", "--format=%s")[1]
        assert situacao(proj)["velhos"] == [] and aplicar(proj) == 0
        # quadro do nível github: é comparado com o `quadro.py` do kit, não com o local (senão o --aplicar o trocaria pelo local)
        shutil.copy2(KIT / "scripts" / "quadro.py", proj / ".claude" / "quadro.py")
        assert situacao(proj)["velhos"] == [] and _fonte(proj, "quadro_local.py", ".claude/quadro.py").name == "quadro.py"
        shutil.copy2(KIT / "scripts" / "quadro_local.py", proj / ".claude" / "quadro.py")
        assert situacao(proj)["velhos"] == [] and _fonte(proj, "quadro_local.py", ".claude/quadro.py").name == "quadro_local.py"
        # quadro velho (sem a frase do topo e com linhas a menos): continua do nível em que nasceu, nunca é trocado pelo outro
        q = proj / ".claude" / "quadro.py"
        velho = lambda nome: "\n".join((KIT / "scripts" / nome).read_text(encoding="utf-8").splitlines()[8:][::2]) + "\n# versão antiga\n"
        q.write_text(velho("quadro_local.py"), encoding="utf-8")
        assert situacao(proj)["velhos"] == [".claude/quadro.py"] and _fonte(proj, "quadro_local.py", ".claude/quadro.py").name == "quadro_local.py"
        q.write_text(velho("quadro.py"), encoding="utf-8")
        assert "GitHub Projects" not in q.read_text(encoding="utf-8")[:400]
        assert situacao(proj)["velhos"] == [".claude/quadro.py"] and _fonte(proj, "quadro_local.py", ".claude/quadro.py").name == "quadro.py"
        assert ql._git(proj, "add", "-A")[0] == 0 and ql._git(proj, "commit", "-q", "-m", "quadro github velho")[0] == 0
        with contextlib.redirect_stdout(io.StringIO()):
            assert aplicar(proj) == 0
        assert _igual(q, KIT / "scripts" / "quadro.py") and not _igual(q, KIT / "scripts" / "quadro_local.py")
        q.write_text("echo velho\n", encoding="utf-8")  # não se parece com nenhum dos dois: vale o do molde (local)
        assert _fonte(proj, "quadro_local.py", ".claude/quadro.py").name == "quadro_local.py"
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Atualiza os agentes do kit nesta máquina")
    ap.add_argument("--aplicar", metavar="PASTA", help="recopia os scripts do kit nessa pasta, testa e commita")
    ap.add_argument("--autoteste", action="store_true")
    a = ap.parse_args()
    if a.aplicar is not None and not a.aplicar.strip():
        ap.error("--aplicar precisa da pasta (ex.: --aplicar /caminho/do/projeto)")
    if a.aplicar and a.autoteste:
        ap.error("--aplicar e --autoteste não combinam: use um de cada vez")
    if a.autoteste:
        with contextlib.redirect_stdout(io.StringIO()):         # as mensagens do aplicar de dentro do teste não são para o dono
            autoteste()
        print("autoteste do atualizar: tudo OK")
        return 0
    if a.aplicar:
        return aplicar(Path(a.aplicar).resolve())
    print(relatorio([situacao(p) for p in pastas([*ql._pastas_conhecidas(), Path.cwd()])]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
