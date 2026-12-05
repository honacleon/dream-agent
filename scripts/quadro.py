"""Quadro do humano no GitHub Projects: o agente reporta o que está feito, fazendo e a fazer, e o
humano conversa com ele nos comentários de cada card. Só stdlib; fala com o `gh` (escopos `repo`
e `project`).

    python3 .claude/quadro.py criar        cria (ou confere) o repositório privado, o Project, as
                                           colunas, os campos e a visão de quadro (idempotente)
    python3 .claude/quadro.py ver          lista os cards: estado, última resposta do agente e cada
                                           comentário do humano ainda sem resposta (DONO PEDE)
    python3 .claude/quadro.py card <chave> <coluna> <agente> <hash|novo> <título> <você|-> <situação> <linha>
    python3 .claude/quadro.py pedidos      card com comentário do humano sem resposta vai para a
                                           coluna `Aguardando agente` (rode ao começar e, se quiser,
                                           de 5 em 5 minutos pelo cron / Agendador)
    python3 .claude/quadro.py faxina       arquiva (e fecha) os cards em `Feito` há mais de N dias
    python3 .claude/quadro.py --autoteste  confere a lógica sem tocar no GitHub

Configuração: `.claude/quadro.json` na raiz do projeto (procurado da pasta atual para cima):
`{"projeto": "<título do Project>", "repo": "<nome do repositório privado dos cards>",
"arquivar_dias": 14}`. Tudo fica na conta do login do `gh`, privado.

Cada card é uma issue do repositório privado (sem código; só hospeda os cards) dentro do Project.
Colunas: Precisa de você · Aguardando agente · A fazer · Fazendo · Feito. O laço: o agente põe em
`Precisa de você` o que só o humano resolve; o humano comenta no card; `pedidos` move o card para
`Aguardando agente`; o agente marca 👀 no comentário, responde em comentário assinado `🤖 <agente>`
(data e hora) e escolhe a coluna seguinte (`Precisa de você` de novo se ainda depende do humano).
O corpo da issue tem só o estado de agora:

    **Você:** <o que o humano faz>      (só se não for `-`)

    **Situação:** <estado de agora>

e cada `card` publica a `linha de hoje` como comentário. Controle otimista: `card` exige o hash do
corpo que o `ver` mostrou (ou `novo`) e sai 4 sem escrever se o humano editou o corpo depois.
Saídas: 2 argumento recusado (antes de tocar o `gh`), 3 configuração, Project ou campo não
achados, 4 card mudou desde o `ver`, o código do `gh` se ele falhar.
"""

from __future__ import annotations  # anotações `X | None` não quebram no Python 3.9

import hashlib
import json
import re
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

COLUNAS = ("Precisa de você", "Aguardando agente", "A fazer", "Fazendo", "Feito")
CORES = ("RED", "ORANGE", "GRAY", "YELLOW", "GREEN")
AGUARDANDO = "Aguardando agente"
CHAVE = re.compile(r"[a-z0-9-]{1,60}")
AGENTE = re.compile(r"[A-Za-z0-9_.-]{1,40}")
HASH = re.compile(r"[0-9a-f]{12}|novo")
ROBO = "🤖"
MARCA = "<!-- quadro v2 -->"
USO = (
    "uso: quadro.py criar | ver | pedidos | faxina | --autoteste | card <chave> <coluna> <agente>"
    " <hash|novo> <título> <você|-> <situação> <linha de hoje>"
)
ITENS = """query($n: Int!) { viewer { projectV2(number: $n) { items(first: 100) { nodes {
  id
  status: fieldValueByName(name: "Status") { ... on ProjectV2ItemFieldSingleSelectValue { name } }
  agente: fieldValueByName(name: "Agente") { ... on ProjectV2ItemFieldTextValue { text } }
  desde: fieldValueByName(name: "Desde") { ... on ProjectV2ItemFieldDateValue { date } }
  atualizado: fieldValueByName(name: "Atualizado") { ... on ProjectV2ItemFieldDateValue { date } }
  content { __typename
    ... on DraftIssue { id title body }
    ... on Issue { id number title body
      comments(last: 30) { nodes { databaseId body } } } } } } } } }"""


class Recusa(Exception):
    def __init__(self, codigo: int, msg: str):
        super().__init__(msg)
        self.codigo = codigo


def _validar(args: list[str]) -> None:
    sub = args[0] if args else ""
    if (sub, len(args)) not in (("ver", 1), ("faxina", 1), ("criar", 1), ("pedidos", 1),
                                ("card", 9)):  # fmt: skip
        raise Recusa(2, USO)
    if sub != "card":
        return
    chave, coluna, agente, esperado, titulo, voce, situacao, linha = args[1:]
    if not CHAVE.fullmatch(chave):
        raise Recusa(2, "quadro: chave só com a-z, 0-9 e '-', até 60")
    if coluna not in COLUNAS:
        raise Recusa(2, f"quadro: coluna é uma de {', '.join(COLUNAS)}")
    if not AGENTE.fullmatch(agente):
        raise Recusa(2, "quadro: agente é o nome do agente (letras, números, '-', '_', '.')")
    if not HASH.fullmatch(esperado):
        raise Recusa(2, "quadro: hash é o de 12 caracteres que o `ver` mostrou, ou `novo`")
    if not titulo or titulo.startswith("-") or "\n" in titulo or len(titulo) > 120:
        raise Recusa(2, "quadro: título de 1 a 120 caracteres, uma linha, sem '-' no início")
    if not situacao or situacao.startswith("-") or len(situacao) > 1500:
        raise Recusa(2, "quadro: situação de 1 a 1500 caracteres, sem '-' no início")
    if not linha or linha.startswith("-") or len(linha) > 6000:
        raise Recusa(2, "quadro: linha de hoje de 1 a 6000 caracteres, sem '-' no início")
    if voce != "-" and (not voce or voce.startswith("-") or "\n" in voce or len(voce) > 300):
        raise Recusa(2, "quadro: você é `-` ou de 1 a 300 caracteres, uma linha")


def _hash(corpo: str) -> str:
    return hashlib.sha256(corpo.encode()).hexdigest()[:12]


def _corpo(voce: str, situacao: str) -> str:
    return (f"**Você:** {voce}\n\n" if voce != "-" else "") + f"**Situação:** {situacao}\n\n{MARCA}"


def _pedidos(item: dict) -> list[dict]:
    """Comentários do humano (os que não começam com 🤖) depois do último de um agente."""
    pedidos: list[dict] = []
    for c in item["comentarios"]:
        pedidos = [] if c["body"].startswith(ROBO) else [*pedidos, c]
    return pedidos


def _config() -> dict:
    for pasta in (Path.cwd(), *Path.cwd().parents):
        arq = pasta / ".claude" / "quadro.json"
        if arq.is_file():
            try:   # arquivo vazio, cortado ou sem leitura: recusa com frase, como a versão local
                conf = json.loads(arq.read_text(encoding="utf-8-sig"))
            except (OSError, ValueError) as erro:
                raise Recusa(3, f"quadro: {arq} não é um JSON válido ({erro}). Conserte o arquivo (guia 07, passo do quadro).") from None
            if not isinstance(conf, dict):
                raise Recusa(3, f"quadro: {arq} precisa ser um objeto JSON com `projeto` e `repo` (guia 07, passo do quadro).")
            if conf.get("projeto") and conf.get("repo"):
                return conf
    raise Recusa(3, "quadro: sem .claude/quadro.json com `projeto` e `repo` (passo do quadro do kit)")


def _gh(*args: str) -> str:
    r = subprocess.run(["gh", *args], capture_output=True, text=True, check=False)
    if r.returncode != 0:
        sys.stderr.write(r.stderr)
        if "missing required scopes" in r.stderr:
            sys.stderr.write(
                "quadro: falta o escopo `project` no gh. Num terminal separado, rode\n"
                "  gh auth refresh -h github.com -s project\n"
                "aperte Enter, cole o código no navegador e espere `Authentication complete`"
                " (não aperte Ctrl+C).\n"
            )
        raise Recusa(r.returncode, f"quadro: o gh falhou em `{' '.join(args[:2])}`")
    return r.stdout


class Quadro:
    def __init__(self, criar: bool = False) -> None:
        conf = _config()
        dias = conf.get("arquivar_dias", 14)
        if isinstance(dias, bool) or not isinstance(dias, int) or dias < 0:
            raise Recusa(3, "quadro: `arquivar_dias` no quadro.json é um número inteiro de dias, zero ou mais")
        self.titulo, self.dias = conf["projeto"], dias
        self.repo = f"{_gh('api', 'user', '--jq', '.login').strip()}/{conf['repo']}"
        if criar and subprocess.run(["gh", "repo", "view", self.repo], capture_output=True,
                                    check=False).returncode != 0:  # fmt: skip
            _gh("repo", "create", self.repo, "--private", "--disable-wiki",
                "--description", "Cards do quadro do agente (sem código).")  # fmt: skip
        achado = self._achar()
        if not achado and criar:
            _gh("project", "create", "--owner", "@me", "--title", self.titulo, "--format", "json")
            achado = self._achar()
        if not achado:
            raise Recusa(3, f"quadro: não achei o Project `{self.titulo}` (rode `quadro.py criar`)")
        self.numero, self.id = str(achado["number"]), achado["id"]
        self.campos = self._campos()
        if criar:
            self._preparar()
            self.campos = self._campos()
        for nome in ("Status", "Agente", "Desde", "Atualizado"):
            if nome not in self.campos:
                raise Recusa(3, f"quadro: o Project não tem o campo `{nome}` (rode `criar`)")

    def _achar(self) -> dict | None:
        lista = json.loads(_gh("project", "list", "--owner", "@me", "--format", "json"))
        return next((p for p in lista.get("projects", []) if p.get("title") == self.titulo), None)

    def _sub(self, sub: str, *args: str) -> str:
        return _gh("project", sub, self.numero, "--owner", "@me", *args)

    def _campos(self) -> dict:
        return {c["name"]: c for c in json.loads(self._sub("field-list", "--format", "json"))["fields"]}

    def _preparar(self) -> None:
        """Colunas (mantém o id das que já existem), campos e a visão de quadro; idempotente."""
        status = self.campos["Status"]
        atuais = {o["name"]: o["id"] for o in status.get("options", [])}
        if list(atuais) != list(COLUNAS):
            opcoes = ",".join(
                "{" + (f'id:"{atuais[n]}",' if n in atuais else "")
                + f'name:"{n}",color:{c},description:""' + "}"
                for n, c in zip(COLUNAS, CORES)
            )
            _gh("api", "graphql", "-f", f'query=mutation{{updateProjectV2Field(input:{{fieldId:"'
                f'{status["id"]}",singleSelectOptions:[{opcoes}]}}){{clientMutationId}}}}')  # fmt: skip
        for nome, tipo in (("Agente", "TEXT"), ("Desde", "DATE"), ("Atualizado", "DATE")):
            if nome not in self.campos:
                self._sub("field-create", "--name", nome, "--data-type", tipo, "--format", "json")
        consulta = f'{{node(id:"{self.id}"){{... on ProjectV2{{views(first:5){{nodes{{id layout}}}}}}}}}}'
        visoes = json.loads(_gh("api", "graphql", "-f", f"query={consulta}"))
        for v in visoes["data"]["node"]["views"]["nodes"]:
            if v["layout"] != "BOARD_LAYOUT":
                _gh("api", "graphql", "-f", 'query=mutation{updateProjectV2View(input:{viewId:"'
                    + v["id"] + '",name:"Quadro",layout:BOARD_LAYOUT}){clientMutationId}}')  # fmt: skip

    def itens(self) -> list[dict]:
        dados = json.loads(_gh("api", "graphql", "-f", f"query={ITENS}", "-F", f"n={self.numero}"))
        saida = []
        for n in dados["data"]["viewer"]["projectV2"]["items"]["nodes"]:
            c = n.get("content") or {}
            saida.append({
                "id": n["id"], "title": c.get("title") or "",
                "status": (n.get("status") or {}).get("name"),
                "agente": (n.get("agente") or {}).get("text"),
                "desde": (n.get("desde") or {}).get("date"),
                "atualizado": (n.get("atualizado") or {}).get("date"),
                "tipo": c.get("__typename"), "numero": c.get("number"), "corpo": c.get("body") or "",
                "comentarios": (c.get("comments") or {}).get("nodes") or [],
            })  # fmt: skip
        return saida

    def _por(self, item: str, campo: str, *valor: str) -> None:
        _gh("project", "item-edit", "--id", item, "--project-id", self.id,
            "--field-id", self.campos[campo]["id"], *valor)  # fmt: skip

    def _opcao(self, nome: str) -> str:
        for o in self.campos["Status"].get("options", []):
            if o["name"] == nome:
                return o["id"]
        raise Recusa(3, f"quadro: a coluna `{nome}` não existe (rode `criar`)")

    def _comentar(self, numero: str, texto: str) -> None:
        _gh("issue", "comment", numero, "-R", self.repo, "--body", texto)

    def card(self, chave: str, coluna: str, agente: str, esperado: str, titulo: str,
             voce: str, situacao: str, linha: str) -> None:  # fmt: skip
        cheio = f"[{chave}] {titulo}"
        existe = [i for i in self.itens() if i["title"].startswith(f"[{chave}] ")]
        atual = _hash(existe[0]["corpo"]) if existe else "novo"
        if esperado != atual:
            raise Recusa(4, f"quadro: o card [{chave}] mudou desde o `ver` (hash {atual}, não "
                         f"{esperado}): rode `ver` de novo e refaça; nada escrito")  # fmt: skip
        agora = datetime.now()
        assinatura = f"{ROBO} **{agente}** · {agora:%d/%m %H:%M}"
        if existe and existe[0]["tipo"] == "Issue":
            item, numero = existe[0]["id"], str(existe[0]["numero"])
            for p in _pedidos(existe[0]):  # 👀: o humano vê que o agente leu
                _gh("api", "-X", "POST",
                    f"repos/{self.repo}/issues/comments/{p['databaseId']}/reactions",
                    "-f", "content=eyes")  # fmt: skip
            _gh("issue", "edit", numero, "-R", self.repo, "--title", cheio,
                "--body", _corpo(voce, situacao))  # fmt: skip
        else:
            url = _gh("issue", "create", "-R", self.repo, "--title", cheio,
                      "--body", _corpo(voce, situacao)).strip()  # fmt: skip
            numero = url.rstrip("/").rsplit("/", 1)[-1]
            item = json.loads(self._sub("item-add", "--url", url, "--format", "json"))["id"]
            self._por(item, "Desde", "--date", agora.date().isoformat())
        self._comentar(numero, f"{assinatura}\n\n{linha}")
        self._por(item, "Status", "--single-select-option-id", self._opcao(coluna))
        self._por(item, "Agente", "--text", agente)
        self._por(item, "Atualizado", "--date", agora.date().isoformat())
        print(f"card {'atualizado' if existe else 'criado'}: {cheio} [{coluna}]")

    def pedidos(self) -> None:
        for i in self.itens():
            if _pedidos(i) and i["status"] != AGUARDANDO:
                self._por(i["id"], "Status", "--single-select-option-id", self._opcao(AGUARDANDO))
                print(f"aguardando agente: {i['title']} (estava em {i['status']})")

    def faxina(self) -> None:
        limite = (date.today() - timedelta(days=self.dias)).isoformat()
        velhos = [i for i in self.itens()
                  if i["status"] == "Feito" and i["atualizado"] and i["atualizado"] < limite]  # fmt: skip
        for i in velhos:
            self._sub("item-archive", "--id", i["id"])
            if i["tipo"] == "Issue":
                _gh("issue", "close", str(i["numero"]), "-R", self.repo)
        print(f"faxina: {len(velhos)} card(s) arquivado(s)")

    def ver(self) -> None:
        if not self.itens():
            print("(quadro vazio: nenhum card)")
        for i in sorted(self.itens(), key=lambda i: i["atualizado"] or "", reverse=True):
            pedidos = _pedidos(i)
            datas = f"desde {i['desde'] or '-'} · atualizado {i['atualizado'] or '-'}"
            aviso = f" · DONO PEDE ({len(pedidos)})" if pedidos else ""
            print(f"[{i['status']}] {i['title']} · {i['agente'] or '-'} · {datas}"
                  f" · hash {_hash(i['corpo'])}{aviso}")  # fmt: skip
            print(i["corpo"].replace(MARCA, "").strip())
            robos = [c for c in i["comentarios"] if c["body"].startswith(ROBO)]
            if robos:
                print("última resposta: " + " ".join(robos[-1]["body"].split())[:300])
            for p in pedidos:
                print("DONO PEDE: " + p["body"].strip())
            print("---")


def _autoteste() -> int:
    assert _corpo("aprovar", "2 PRs abertos") == (
        f"**Você:** aprovar\n\n**Situação:** 2 PRs abertos\n\n{MARCA}"
    )
    assert _corpo("-", "x").startswith("**Situação:**")
    conversa = [{"databaseId": 1, "body": "🤖 **rev** · 27/11 10:00\n\nabri"},
                {"databaseId": 2, "body": "não entendi"}, {"databaseId": 3, "body": "explica"}]  # fmt: skip
    assert [p["databaseId"] for p in _pedidos({"comentarios": conversa})] == [2, 3]
    respondido = [*conversa, {"databaseId": 4, "body": "🤖 **rev** · 27/11 11:00\n\nok"}]
    assert _pedidos({"comentarios": respondido}) == []
    for ruim in (["card"], ["card", "A", "Feito", "rev", "novo", "t", "-", "s", "l"],
                 ["card", "a", "Feito", "rev", "abc", "t", "-", "s", "l"],
                 ["card", "a", "Feito", "rev", "novo", "t\nt", "-", "s", "l"],
                 ["card", "a", "Feito", "rev", "novo", "t", "-", "s", "--body-file=x"],
                 ["pedidos", "x"]):  # fmt: skip
        try:
            _validar(ruim)
        except Recusa as r:
            assert r.codigo == 2
        else:
            raise AssertionError(ruim)
    _validar(["card", "a", "Aguardando agente", "rev", "novo", "t", "-", "s", "várias\nlinhas"])
    # quadro.json vazio, cortado, lista ou null: recusa com código 3, sem traceback
    import os, tempfile
    aqui = Path.cwd()
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / ".claude").mkdir()
        os.chdir(tmp)
        try:
            for ruim in ("", "{", "[]", "null"):
                (Path(tmp) / ".claude" / "quadro.json").write_text(ruim, encoding="utf-8")
                try:
                    _config()
                except Recusa as r:
                    assert r.codigo == 3 and "quadro.json" in str(r), (ruim, r)
                else:
                    raise AssertionError(ruim)
        finally:
            os.chdir(aqui)
    print("quadro: autoteste ok")
    return 0


def principal(args: list[str]) -> int:
    if args == ["--autoteste"]:
        return _autoteste()
    try:
        if args in (["--help"], ["-h"]):   # pedir a ajuda não é erro: mesma mensagem de uso, código 0
            try:
                _validar([])
            except Recusa as r:
                print(r)
                return 0
        _validar(args)
        quadro = Quadro(criar=args[0] == "criar")
        if args[0] == "card":
            quadro.card(*args[1:])
        elif args[0] == "pedidos":
            quadro.pedidos()
        elif args[0] == "faxina":
            quadro.faxina()
        elif args[0] == "ver":
            quadro.ver()
        else:
            print(f"quadro: Project `{quadro.titulo}` e repositório `{quadro.repo}` prontos")
    except Recusa as r:
        print(r, file=sys.stderr)
        return r.codigo
    return 0


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
