"""Quadro do humano em arquivos locais: os mesmos comandos do quadro do GitHub (`quadro.py`), sem
depender de `gh`. Só stdlib. Na geração o kit copia este arquivo para `<projeto>/.claude/quadro.py`
quando o nível do quadro é `html` ou `local` (guia 07, 4b).

    python3 .claude/quadro.py criar        cria a pasta dos cards e a página (idempotente)
    python3 .claude/quadro.py ver          lista os cards: estado, última resposta do agente e cada
                                           comentário do humano ainda sem resposta (DONO PEDE)
    python3 .claude/quadro.py card <chave> <coluna> <agente> <hash|novo> <título> <você|-> <situação> <linha>
    python3 .claude/quadro.py pedidos      card com comentário do humano sem resposta vai para a
                                           coluna `Aguardando agente`
    python3 .claude/quadro.py comentar <chave> <texto>   comentário do humano (pelo terminal)
    python3 .claude/quadro.py nota <chave> bom|ruim [comentário]   (só o humano) nota numa entrega do agente: o agente
                                           lê ao começar (`memoria.py novidades`) e aprende (👎 regra, 👍 jeito a manter)
    python3 .claude/quadro.py faxina       arquiva os cards em `Feito` há mais de N dias
    python3 .claude/quadro.py status-modelo   mostra o formato do relatório do dia que o dono definiu para o projeto
    python3 .claude/quadro.py status <agente> <relatório>   publica o relatório do dia do agente (um por dia: o último
                                           vale). Chave de card entre colchetes, ex. `[coleta-1234]`, vira link
    python3 .claude/quadro.py servir [porta]   (só o humano) liga a página interativa em
                                           http://127.0.0.1:<porta> (padrão 8765): comentar e pedir tarefas
    python3 quadro_local.py servir --global [porta]   (só o humano) o painel de todos os projetos numa
                                           página só, com filtro de projeto e de agente no topo.
                                           Roda de qualquer pasta
    python3 .claude/quadro.py pedir <agente> <título> <pedido> [--modelo M] [--esforco E] [--teto US$] [--env] [--sem-plano]
                                           (só o humano) abre um pedido de tarefa pontual para um agente
    python3 .claude/quadro.py despachar    (só o humano) roda os pedidos e respostas pendentes, cada um
                                           na sua worktree, sem ninguém na frente
    python3 .claude/quadro.py agendar <agente> "<quando>" <título> <pedido> [--teto US$] [--perdido ao_ligar|proximo]
                                           (só o humano) tarefa que se repete. <quando>: "diario 08:00", "seg-sex 08:00",
                                           "seg,qua,sex 09:00" ou "a-cada 4h". Horário perdido (PC desligado): `ao_ligar`
                                           roda uma vez assim que der (vários perdidos = uma execução); `proximo` só roda
                                           com até 20 min de atraso. Conta só horários depois de agendar (o de hoje que
                                           já passou fica para amanhã). Liga o despacho no quadro.json se estiver desligado
    python3 .claude/quadro.py agenda       lista a agenda com a próxima execução de cada item
    python3 .claude/quadro.py desagendar <n>   tira o item <n> da agenda
    python3 .claude/quadro.py desligar <agente>   (só o humano) o agente para de rodar pela agenda e de receber pedido;
                                           os horários ficam guardados. `ligar <agente>` volta, a partir do próximo horário
    python3 .claude/quadro.py tique        (o agendador do sistema chama a cada 15 min e ao ligar) abre o pedido
                                           de cada item que chegou na hora e despacha. A agenda fica em
                                           `<pasta comum>/quadro/agenda.json`

Tarefa pontual (só com `"despacho": true` no quadro.json, nível `local`): cada pedido roda com
`claude -p --agent <agente>` numa worktree `<projeto>/.claude/worktrees/<chave>`, branch
`tarefa/<chave>`. A proteção não é uma lista de permissões: é a worktree (isola), o PR (única saída)
e a guarda do agente (bloqueia o proibido mesmo com tudo liberado). O agente não pergunta na
conversa: a resposta dele vai para o card, o humano responde no card e o despachante retoma a
mesma sessão. Uma execução por agente por vez.
    python3 .claude/quadro.py --autoteste

Configuração: `.claude/quadro.json` na raiz do projeto (procurado da pasta atual para cima):
`{"projeto": "<slug do projeto>", "memoria": "user" | "project", "arquivar_dias": 14}`.

Os cards ficam na pasta comum do projeto (guia 05), um arquivo por card:
`<pasta comum>/quadro/<chave>.json`. No escopo `user` isso é fora do repositório, então todas as
worktrees enxergam o mesmo quadro. Toda escrita regera `<pasta comum>/quadro/quadro.html`, uma
página só de leitura que se recarrega sozinha: abra no navegador e deixe aberta.

Colunas e laço iguais aos do quadro do GitHub: o agente põe em `Precisa de você` o que só o humano
resolve; o humano comenta; `pedidos` move o card para `Aguardando agente`; o agente responde com
`card` (que marca os comentários como lidos) e escolhe a coluna seguinte. Controle otimista: `card`
exige o hash que o `ver` mostrou (ou `novo`) e sai 4 sem escrever se o card mudou depois.
Saídas: 2 argumento recusado, 3 configuração não achada, 4 card mudou desde o `ver`.

Segurança do `servir`: a página comanda agentes, então qualquer site aberto no navegador é um
atacante em potencial. O servidor escuta só em 127.0.0.1; toda leitura e toda escrita exigem o
código secreto novo a cada vez que liga, só na memória (vai no endereço que o `servir` imprime); pedidos
com `Host` ou `Origin` que não sejam o próprio endereço são recusados; a página não carrega nada
de fora (Content-Security-Policy) e todo texto de card passa por escape.
"""

from __future__ import annotations  # anotações `X | None` não quebram no Python 3.9

import contextlib
import difflib
import functools
import hashlib
import html
import json
import os
import re
import secrets
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
import urllib.parse
from datetime import date, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

COLUNAS = ("Precisa de você", "Aguardando agente", "A fazer", "Fazendo", "Feito")
AGUARDANDO = "Aguardando agente"
CHAVE = re.compile(r"[a-z0-9-]{1,60}")
ARQ_MEMORIA = re.compile(r"[\w.-]+\.md")  # nome de arquivo de memória que o painel aceita editar
AGENTE = re.compile(r"[A-Za-z0-9_.-]{1,100}")
HASH = re.compile(r"[0-9a-f]{12}|novo")
MODELO = re.compile(r"[A-Za-z0-9_.\[\]-]{0,60}")
ESFORCOS = ("", "low", "medium", "high", "xhigh", "max")
LIMITE_EXECUCAO = 2 * 3600  # uma execução sem ninguém na frente é interrompida depois disso
TRAVA_VELHA = LIMITE_EXECUCAO + 600
# medido (QA 11): o relatório gravado em arquivo ficava preso numa branch por dia, e a cópia de trabalho nunca era apagada
AGENDA_ENTREGA = ("\n\n(Tarefa da agenda: a entrega é a sua resposta neste card. Não grave arquivo no projeto nem commite: "
                  "cada execução roda numa cópia de trabalho que a faxina apaga. O que precisa durar vai para a sua memória.)")
ROTINA = "Faça agora o seu trabalho de rotina, como está escrito na sua missão e nas suas regras, e entregue o resultado."
FERRAMENTAS = ("Bash", "Read", "Edit", "Write", "Grep", "Glob", "Agent")
USO = (
    "uso: quadro.py criar | ver | pedidos | faxina | servir [--global] [porta] | despachar | --autoteste | comentar <chave> <texto> | nota <chave> bom|ruim [comentário] | status-modelo | status <agente> <relatório> |"
    " pedir <agente> <título> <pedido> [--modelo M] [--esforco E] [--teto US$] [--env] [--sem-plano] |"
    ' agendar <agente> "<quando>" <título> <pedido> [--teto US$] [--perdido ao_ligar|proximo] | agenda | desagendar <n> | tique | ligar <agente> | desligar <agente> |'
    ' pergunta <chave do pedido> <pergunta> --opcao "<título>|<explicação>" (2 a 6) --recomendo <n> | responder <chave> <n|0> [comentário] |'
    " card <chave> <coluna> <agente> <hash|novo> <título> <você|-> <situação> <linha de hoje>"
)


class Recusa(Exception):
    def __init__(self, codigo: int, msg: str):
        super().__init__(msg)
        self.codigo = codigo


def _validar(args: list[str]) -> None:
    sub = args[0] if args else ""
    if sub == "servir" and args[1:2] == ["--global"]:
        args = [sub, *args[2:]]  # a porta é conferida do mesmo jeito
    if sub == "servir" and len(args) <= 2 and (len(args) == 1 or (args[1].isdigit() and 1024 <= int(args[1]) <= 65535)):
        return
    if sub == "servir":
        raise Recusa(2, "quadro: porta inválida. Use `servir [--global] [porta]` com um número de 1024 a 65535 (ex.: servir 8765)")
    if (sub == "despachar" and len(args) == 1) or (sub == "_executar" and len(args) == 2) or (sub == "pedir" and len(args) >= 4):
        return
    if (sub == "agendar" and len(args) >= 5) or (sub in ("agenda", "tique") and len(args) == 1) or (sub == "desagendar" and len(args) == 2 and args[1].isdigit()):
        return
    if (sub == "pergunta" and len(args) >= 9) or (sub == "responder" and len(args) in (3, 4) and args[2].isdigit()):
        return
    if sub in ("ligar", "desligar") and len(args) == 2:
        return
    if sub == "desagendar":
        raise Recusa(2, "quadro: desagendar precisa do número do item (veja com `agenda`)")
    if sub == "pergunta":
        raise Recusa(2, 'quadro: pergunta <pedido> "<pergunta>" --opcao "<título>|<explicação>" (de 2 a 6 vezes) --recomendo <n>')
    if sub == "_provar" and len(args) == 3:
        return
    if sub == "nota" and len(args) >= 3:  # comentário sem aspas também vale
        if not CHAVE.fullmatch(args[1]) or args[2] not in ("bom", "ruim") or len(" ".join(args[3:])) > 2000:
            raise Recusa(2, "quadro: nota <chave> bom|ruim [comentário até 2000 caracteres]")
        return
    if sub == "status" and len(args) == 3:
        if not AGENTE.fullmatch(args[1]) or not args[2].strip() or len(args[2]) > 20000:
            raise Recusa(2, "quadro: status <agente> <relatório de 1 a 20000 caracteres>")
        return
    if (sub, len(args)) not in (("ver", 1), ("faxina", 1), ("criar", 1), ("pedidos", 1), ("status-modelo", 1),
                                ("card", 9), ("comentar", 3)):  # fmt: skip
        raise Recusa(2, USO)
    if sub == "comentar":
        if not CHAVE.fullmatch(args[1]) or not args[2].strip() or len(args[2]) > 6000:
            raise Recusa(2, "quadro: comentar <chave> <texto de 1 a 6000 caracteres>")
        return
    if sub != "card":
        return
    chave, coluna, agente, esperado, titulo, voce, situacao, linha = args[1:]
    if not CHAVE.fullmatch(chave):
        raise Recusa(2, "quadro: chave só com a-z, 0-9 e '-', até 60")
    if coluna not in COLUNAS:
        raise Recusa(2, f"quadro: coluna é uma de {', '.join(COLUNAS)}")
    if coluna == AGUARDANDO:
        raise Recusa(2, f"quadro: `{AGUARDANDO}` é para onde o card vai sozinho quando o dono comenta; ao responder, escolha outra coluna")
    if not AGENTE.fullmatch(agente):
        raise Recusa(2, "quadro: agente é o nome do agente (letras, números, '-', '_', '.')")
    if not HASH.fullmatch(esperado):
        raise Recusa(2, "quadro: hash é o de 12 caracteres que o `ver` mostrou, ou `novo`")
    if not titulo or titulo.startswith("-") or "\n" in titulo or len(titulo) > 120:
        raise Recusa(2, "quadro: título de 1 a 120 caracteres, uma linha, sem '-' no início")
    if not situacao or situacao.startswith("-") or len(situacao) > 1500:
        raise Recusa(2, "quadro: situação de 1 a 1500 caracteres, sem '-' no início")
    if not linha.strip() or (linha.lstrip().startswith("-") and not re.match(r"- \S", linha.lstrip())) or len(linha) > 6000:
        raise Recusa(2, "quadro: linha de hoje de 1 a 6000 caracteres; pode começar por lista (`- item`), não por `-opção`")
    if voce != "-" and (not voce or voce.startswith("-") or "\n" in voce or len(voce) > 300):
        raise Recusa(2, "quadro: você é `-` ou de 1 a 300 caracteres, uma linha")


def _hash(card: dict) -> str:
    return hashlib.sha256(f"{card.get('voce', '-')}\n{card.get('situacao', '')}".encode()).hexdigest()[:12]


def _pedidos(card: dict) -> list[dict]:
    """Comentários do humano depois da última resposta de um agente."""
    pedidos: list[dict] = []
    if card.get("tipo") == "pergunta":  # dúvida se responde pela lista; a resposta vai para o pedido pai
        return pedidos
    for e in card.get("eventos", []):
        pedidos = [] if e["quem"] == "agente" else [*pedidos, e]
    return [e for e in pedidos if not e.get("terminal")]  # "abri no terminal" é aviso, não pedido: não devolve o card ao agente nem dispara execução


def _no_terminal(card: dict) -> bool:
    """O dono abriu este card no terminal e ainda não registrou o resultado."""
    aberto = False
    for e in card.get("eventos", []):
        aberto = True if e.get("terminal") else False if e.get("resolvido") else aberto
    return aberto


def _fala(p: dict) -> str:
    """Um comentário do dono como o agente lê."""
    return ("DONO AUTORIZA: " if p.get("autoriza") else "DONO RESOLVEU NO TERMINAL: " if p.get("resolvido") else "DONO PEDE: ") + p["texto"].strip()


def _git(cwd: Path, *args: str) -> tuple[int, str]:
    try:  # sem senha pedida no terminal e sem esperar para sempre: o despachante atende todos os projetos em série
        r = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=False, timeout=120,
                           stdin=subprocess.DEVNULL, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})  # fmt: skip
    except (OSError, subprocess.TimeoutExpired) as erro:
        return 127, f"git não rodou: {erro}"
    return r.returncode, (r.stdout if r.returncode == 0 else r.stderr or r.stdout).strip()


def _config() -> Path:
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")


def _confiavel(pasta: Path) -> bool | None:
    """A pasta (ou uma acima dela) passou pelo diálogo de confiança do Claude Code? Sem isso os hooks do agente NÃO rodam, calados:
    nem a guarda, nem o commit da memória (medido). None = não deu para saber (arquivo ausente ou ilegível): não acusa."""
    cj = Path(os.environ["CLAUDE_CONFIG_DIR"]) / ".claude.json" if os.environ.get("CLAUDE_CONFIG_DIR") else Path.home() / ".claude.json"
    try:
        projs = json.loads(cj.read_text(encoding="utf-8")).get("projects", {})
    except (OSError, ValueError, AttributeError):
        return None
    if not isinstance(projs, dict):
        return None
    alvos = [str(pasta.resolve())]
    if (pasta / ".git").is_file():  # worktree: o Claude Code guarda a confiança na checkout principal do repositório
        rc, lista = _git(pasta, "worktree", "list", "--porcelain")
        m = re.search(r"^worktree (.+)$", lista, re.M) if rc == 0 else None
        alvos += [m.group(1)] if m else []
    return any(isinstance(v, dict) and v.get("hasTrustDialogAccepted") and any(a == k or a.startswith(k.rstrip("/") + "/") for a in alvos)
               for k, v in projs.items())  # fmt: skip


SEM_CONFIANCA = ("a pasta `{pasta}` ainda não passou pelo diálogo de confiança do Claude Code. Sem isso a guarda do agente não roda e a "
                 "memória não é commitada, sem aviso nenhum. Abra o Claude Code nela uma vez (`cd {pasta} && claude`), aceite o diálogo e feche.")


def _pasta(inicio: Path | None = None) -> tuple[Path, dict, Path, Path]:
    """Pasta dos cards: sempre a da checkout principal, para a worktree de uma tarefa ver o mesmo quadro."""
    inicio = inicio or Path.cwd()
    for pasta in (inicio, *inicio.parents):
        arq = pasta / ".claude" / "quadro.json"
        if arq.is_file():
            try:
                conf = json.loads(arq.read_text(encoding="utf-8-sig"))
            except (OSError, ValueError) as erro:
                raise Recusa(3, f"quadro: {arq} não é um JSON válido ({erro}). Conserte o arquivo (guia 07, passo do quadro).") from None
            if not isinstance(conf, dict):
                raise Recusa(3, f"quadro: {arq} precisa ser um objeto JSON com `projeto` (guia 07, passo do quadro).")
            if conf.get("projeto"):
                # o nome vira pasta dentro da memória: com `../` o quadro gravaria fora dela (o arquivo vem do repositório, que pode ser de terceiros)
                if not isinstance(conf["projeto"], str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,59}", conf["projeto"]):
                    raise Recusa(3, f"quadro: `projeto` em {arq} só pode ter letras, números, `-`, `_` e `.` (até 60, sem começar por ponto).")
                break
    else:
        raise Recusa(3, "quadro: sem .claude/quadro.json com `projeto`. Quem cria é o kit: peça \"ligue o quadro neste projeto\" (guias/07-checklist.md, passo 4b)")
    rc, lista = _git(pasta, "worktree", "list", "--porcelain")
    m = re.search(r"^worktree (.+)$", lista, re.M) if rc == 0 else None
    raiz = Path(m.group(1)) if m else pasta  # a checkout principal, mesmo chamado de dentro de uma worktree
    if conf.get("memoria", "user") == "project":
        base = raiz / ".claude" / "agent-memory"
    else:
        base = _config() / "agent-memory"
    return base / f"{conf['projeto']}-comum" / "quadro", conf, raiz, pasta


def _gravar(arq: Path, texto: str, nl: str | None = None) -> None:
    """Escrita atômica: quem lê nunca pega o arquivo pela metade."""
    arq = arq.resolve() if arq.is_symlink() else arq  # agente que é link (dotfiles): grava no destino, o link fica
    arq.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=arq.parent, prefix=".tmp-")
    with os.fdopen(fd, "w", encoding="utf-8", newline=nl) as fh:
        fh.write(texto)
    if arq.exists():
        os.chmod(tmp, stat.S_IMODE(arq.stat().st_mode))  # o temporário nasce 0600: mantém a permissão que o arquivo tinha
    os.replace(tmp, arq)


DIAS = ("seg", "ter", "qua", "qui", "sex", "sab", "dom")
QUANDO_USO = 'quadro: quando é "diario HH:MM", "seg-sex HH:MM", dias com vírgula ("seg,qua,sex 09:00") ou "a-cada Nh" (N de 1 a 24)'


def _horarios(quando: str, dia: date) -> list[datetime] | None:
    """Os horários de `quando` num dia (hora local). None = `quando` inválido. `a-cada Nh` conta a partir da meia-noite."""
    q = unicodedata.normalize("NFKD", quando.lower()).encode("ascii", "ignore").decode().split()  # "diário", "sáb" valem
    if len(q) != 2:
        return None
    m = re.fullmatch(r"(\d{1,2})h", q[1]) if q[0] == "a-cada" else None
    if m:
        n = int(m.group(1))
        return [datetime(dia.year, dia.month, dia.day, h) for h in range(0, 24, n)] if 1 <= n <= 24 else None
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", q[1])
    if not m or int(m.group(1)) > 23 or int(m.group(2)) > 59:
        return None
    dias = DIAS if q[0] == "diario" else DIAS[:5] if q[0] == "seg-sex" else q[0].split(",")
    if not all(d in DIAS for d in dias):
        return None
    return [datetime(dia.year, dia.month, dia.day, int(m.group(1)), int(m.group(2)))] if DIAS[dia.weekday()] in dias else []


def ultimo_previsto(quando: str, agora: datetime) -> datetime | None:
    """O último horário de `quando` que já chegou (≤ agora). None = `quando` inválido."""
    for k in range(8):
        hs = _horarios(quando, (agora - timedelta(days=k)).date())
        if hs is None:
            return None
        if [t for t in hs if t <= agora]:
            return max(t for t in hs if t <= agora)
    return None


def _proximo(quando: str, agora: datetime) -> datetime | None:
    for k in range(8):
        hs = [t for t in _horarios(quando, (agora + timedelta(days=k)).date()) or [] if t > agora]
        if hs:
            return min(hs)
    return None


def _avaliavel(card: dict) -> bool:
    """Só leva nota do dono o card em que um agente entregou algo (recado do próprio quadro e dúvida não contam)."""
    return card.get("tipo") != "pergunta" and any(e["quem"] == "agente" and e.get("nome") != "quadro" for e in card.get("eventos", []))


NO_TERMINAL = "Abri este card no terminal e estou resolvendo por lá. Não refaça nem responda até eu registrar aqui o que foi feito."


def _abrir_terminal(cmd: str) -> bool:
    """Roda o comando numa aba nova do Windows Terminal (WSL). Onde não dá, devolve False e a página copia o comando."""
    wt, distro = shutil.which("wt.exe"), os.environ.get("WSL_DISTRO_NAME")
    if not wt or not distro or os.environ.get("QUADRO_SEM_TERMINAL"):
        return False
    fd, arq = tempfile.mkstemp(prefix="quadro-", suffix=".sh")  # por arquivo: `;` e aspas do comando não sobrevivem à linha do wt.exe
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(f'rm -f -- "$0"\n{cmd}\nexec bash -i\n')  # ao sair do claude, a aba fica num shell na pasta
    try:  # shell de login: é ele que põe o `claude` no PATH
        subprocess.Popen([wt, "-w", "0", "nt", "wsl.exe", "-d", distro, "--", "bash", "-li", arq],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)  # fmt: skip
    except OSError:
        os.unlink(arq)
        return False
    return True


def _card_ok(card: object, nome: str) -> bool:
    """Card é arquivo que agente também escreve: só vale o que tem a forma certa e a chave igual ao nome do arquivo
    (uma `chave` com `../` faria o quadro gravar fora da pasta)."""
    if not (isinstance(card, dict) and card.get("chave") == nome and bool(CHAVE.fullmatch(nome)) and card.get("coluna") in COLUNAS
            and isinstance(card.get("eventos", []), list) and all(isinstance(e, dict) and "quem" in e for e in card.get("eventos", []))):  # fmt: skip
        return False
    # campo de texto com outro tipo (null, número, lista) derrubava a tela de todos os projetos: vale como card ilegível
    texto = lambda d, campos: all(isinstance(d.get(k, ""), str) for k in campos)
    return (isinstance(card.get("titulo"), str) and isinstance(card.get("situacao"), str)
            and texto(card, ("voce", "agente", "atualizado", "desde", "tipo", "pai"))
            and all(texto(e, ("quem", "nome", "quando", "texto")) for e in card.get("eventos", [])))


_TRAVADO = threading.local()  # por linha de execução: o servidor atende vários pedidos com o mesmo Quadro


def _travado(metodo):
    @functools.wraps(metodo)
    def com_trava(self, *a, **k):
        with self._trava():
            return metodo(self, *a, **k)
    return com_trava


class Quadro:
    def __init__(self, inicio: Path | None = None, criar: bool = True) -> None:
        # `origem` = a checkout que tem o quadro.json: é dali que saem os agentes e a base das tarefas (projeto cujos agentes vivem só numa branch)
        self.pasta, conf, self.raiz, self.origem = _pasta(inicio)
        dias = conf.get("arquivar_dias", 14)
        if isinstance(dias, bool) or not isinstance(dias, int) or dias < 0:
            raise Recusa(3, "quadro: `arquivar_dias` no quadro.json precisa ser um número inteiro de dias (0 ou mais)")
        if conf.get("memoria", "user") not in ("user", "project", "local"):
            raise Recusa(3, "quadro: `memoria` no quadro.json é `user`, `project` ou `local`")
        if not isinstance(conf.get("despacho", False), bool):
            raise Recusa(3, "quadro: `despacho` no quadro.json precisa ser true ou false")
        self.titulo, self.dias = conf["projeto"], dias
        self.despacho = bool(conf.get("despacho"))
        try:  # teto de gasto de um pedido quando o dono não diz outro (0 = livre)
            self.teto = min(max(float(conf.get("teto_pedido") or 0), 0.0), 10000.0)
        except (TypeError, ValueError):
            self.teto = 0.0
        if criar:  # o painel global só olha: não cria pasta de quadro em projeto que não usa o quadro local
            self.pasta.mkdir(parents=True, exist_ok=True)

    def cards(self) -> list[dict]:
        saida = []
        for arq in self.pasta.glob("*.json"):
            try:
                card = json.loads(arq.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue  # arquivo de outro processo no meio da troca: aparece na próxima leitura
            if _card_ok(card, arq.stem):
                saida.append(card)
        return sorted(saida, key=lambda c: c.get("atualizado", ""), reverse=True)

    def _ler(self, chave: str) -> dict | None:
        arq = self.pasta / f"{chave}.json"
        if not CHAVE.fullmatch(str(chave)) or not arq.is_file():
            return None
        try:
            card = json.loads(arq.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        return card if _card_ok(card, chave) else None

    def quebrados(self) -> list[str]:
        """Cards cujo arquivo existe e não dá para ler: ficam fora do quadro, então o dono precisa saber."""
        bons = {c["chave"] for c in self.cards()}
        return sorted(f.stem for f in self.pasta.glob("*.json") if f.stem not in bons and f.stem != "agenda")

    def _inteiro(self, chave: str) -> None:
        if CHAVE.fullmatch(str(chave)) and (self.pasta / f"{chave}.json").is_file() and self._ler(chave) is None:
            raise Recusa(3, f"quadro: o arquivo do card [{chave}] existe mas está ilegível ({self.pasta / (chave + '.json')}). "
                            "Conserte ou apague o arquivo; nada foi escrito.")

    @contextlib.contextmanager
    def _trava(self):
        """Quem lê um card para mudar e gravar segura o quadro: sem isto, dois comentários ao mesmo tempo viram um só (medido).
        A pasta `.exec-+escrita.lock` vale entre processos (agente pela linha de comando, painel, despachante)."""
        local = _TRAVADO.__dict__.setdefault("n", {})
        if local.get(self.pasta):  # já é nosso (um método travado chamou outro)
            yield
            return
        # nome com `+`: nenhum agente pode se chamar assim, então não colide com a trava de execução dele (.exec-<agente>.lock)
        # shortcut: escrita parada por mais de 8 s (disco travado) perde a trava para outro processo; medido 0,2 a 2,8 s com
        # 1.500 cards. Se um quadro real chegar perto disso, renovar a data da trava durante a escrita.
        trava, fim = self.pasta / ".exec-+escrita.lock", time.monotonic() + 20
        self.pasta.mkdir(parents=True, exist_ok=True)  # primeiro pedido de um projeto pelo painel: a pasta dos cards ainda não existe
        while True:
            try:
                trava.mkdir()
                break
            except FileExistsError:
                try:
                    if time.time() - trava.stat().st_mtime > 8:  # quem segurava morreu no meio: nenhuma escrita leva isso, e quem espera (20 s) ainda consegue
                        trava.rmdir()
                        continue
                except OSError:
                    pass
                if time.monotonic() > fim:
                    raise Recusa(5, "quadro: outra escrita está em andamento há mais de 20 s. Tente de novo.") from None
                time.sleep(0.01)
        local[self.pasta] = True
        try:
            yield
        finally:
            local.pop(self.pasta, None)
            with contextlib.suppress(OSError):
                trava.rmdir()

    def _salvar(self, card: dict) -> None:
        if not CHAVE.fullmatch(str(card.get("chave"))):
            raise Recusa(2, "quadro: card com chave inválida")
        _gravar(self.pasta / f"{card['chave']}.json", json.dumps(card, ensure_ascii=False, indent=1))
        self.pagina()

    def pagina(self) -> Path:
        arq = self.pasta / "quadro.html"
        _gravar(arq, _html(self.titulo, self.cards()))
        return arq

    @_travado
    def card(self, chave: str, coluna: str, agente: str, esperado: str, titulo: str,
             voce: str, situacao: str, linha: str) -> None:  # fmt: skip
        self._inteiro(chave)
        atual = self._ler(chave)
        h = _hash(atual) if atual else "novo"
        if esperado != h:
            raise Recusa(4, f"quadro: o card [{chave}] mudou desde o `ver` (hash {h}, não "
                         f"{esperado}): rode `ver` de novo e refaça; nada escrito")  # fmt: skip
        agora = datetime.now().strftime("%Y-%m-%d %H:%M")
        card = atual or {"chave": chave, "tipo": "relato", "desde": agora, "eventos": []}
        for e in card["eventos"]:
            e["lido"] = True  # 👀: o humano vê que o agente leu
        card.update(coluna=coluna, agente=agente, titulo=titulo, voce=voce, situacao=situacao, atualizado=agora)
        card["eventos"].append({"quem": "agente", "nome": agente, "quando": agora, "texto": linha})
        self._salvar(card)
        print(f"card {'atualizado' if atual else 'criado'}: [{chave}] {titulo} [{coluna}]")

    @_travado
    def comentar(self, chave: str, texto: str, calado: bool = False, autoriza: bool = False) -> None:
        self._inteiro(chave)
        card = self._ler(chave)
        if not card:
            raise Recusa(2, f"quadro: não existe o card [{chave}]")
        if card.get("tipo") == "pergunta":
            raise Recusa(2, "quadro: dúvida se responde com `responder <chave> <n|0> [comentário]` (ou pela lista na página)")
        agora = datetime.now().strftime("%Y-%m-%d %H:%M")
        card["eventos"].append({"quem": "dono", "nome": "dono", "quando": agora, "texto": texto.strip(), "lido": False,
                                **({"autoriza": True} if autoriza else {"resolvido": True} if _no_terminal(card) else {})})  # fmt: skip
        card.update(coluna=AGUARDANDO, atualizado=agora)
        self._salvar(card)
        calado or print(f"comentário registrado em [{chave}]; o card foi para `{AGUARDANDO}`")

    @_travado
    def avaliar(self, chave: str, valor: str, comentario: str = "") -> str:
        """Nota do dono numa entrega: a nova troca a anterior e volta a não lida (o agente lê no `memoria.py novidades`).
        A fala do dono vai direto para a memória do agente: medido, o agente que só lê a nota segue naquela entrega e não grava."""
        self._inteiro(chave)
        card, comentario = self._ler(chave), comentario.strip()
        if valor not in ("bom", "ruim") or len(comentario) > 2000:
            raise Recusa(2, "quadro: a nota é `bom` ou `ruim`, com comentário opcional de até 2000 caracteres")
        if not card or not _avaliavel(card):
            raise Recusa(2, f"quadro: o card [{chave}] não existe ou ainda não tem resposta de agente para levar nota")
        card["nota"] = {"valor": valor, "comentario": comentario, "quando": datetime.now().strftime("%Y-%m-%d %H:%M"), "lida": False}
        self._salvar(card)
        mem = self.pasta.parent.parent / str(card.get("agente"))  # a memória do agente fica ao lado da pasta comum
        if AGENTE.fullmatch(str(card.get("agente"))) and mem.is_dir():
            fala, titulo = " ".join(comentario.split()), " ".join(str(card.get("titulo", "")).split())
            origem = f"- [{date.today()} | dono, nota {'👍' if valor == 'bom' else '👎'} em [{chave}]] "
            arq, linha = (("preferencias.md", f'{origem}entrega "{titulo}" aprovada' + (f': "{fala}"' if fala else ""))
                          if valor == "bom" else ("regras.md", f'{origem}"{fala}"') if fala
                          else ("erros-conhecidos.md", f'{origem}entrega "{titulo}" reprovada, sem comentário: descubra o que errou antes de repetir o jeito'))
            marca = f"nota 👍 em [{chave}]] ", f"nota 👎 em [{chave}]] "
            for velho in ("preferencias.md", "regras.md", "erros-conhecidos.md"):  # a nota nova troca a anterior também na memória
                f = mem / velho
                velho_t = f.read_bytes().decode("utf-8") if f.is_file() else ""  # bytes: o arquivo com CRLF continua com CRLF
                if any(m in velho_t for m in marca):
                    f.write_bytes("".join(x for x in velho_t.splitlines(True)
                                          if not (x.startswith("- [") and "| dono, " in x and any(m in x for m in marca))).encode("utf-8"))
            alvo = mem / arq
            antes = alvo.read_bytes().decode("utf-8") if alvo.is_file() else ""
            nl = "\r\n" if "\r\n" in antes else "\n"
            with alvo.open("a", encoding="utf-8", newline="") as fh:
                fh.write(("" if not antes or antes.endswith("\n") else nl) + linha + nl)
            return f"nota registrada em [{chave}] e gravada na memória do agente ({arq}): ele lê na próxima vez que começar"
        return (f"nota registrada no card [{chave}], mas NÃO foi para a memória: o agente `{card.get('agente')}` não tem pasta de memória "
                "(ele só vê a nota se ler o card)")

    @_travado
    def terminal(self, chave: str) -> str:
        """O comando que abre o card numa sessão do dono no terminal: ali valem as permissões dele, não as do agente."""
        card = self._ler(chave)
        if not card:
            raise Recusa(2, f"quadro: não existe o card [{chave}]")
        if card.get("tipo") == "pergunta":
            raise Recusa(2, "quadro: dúvida se responde pela lista; abra no terminal o pedido dela")
        wt = Path((card.get("execucao") or {}).get("worktree") or "")
        pasta = wt if wt.is_dir() and str(wt) != "." else self.origem
        script = ".claude/quadro.py" if (self.origem / ".claude" / "quadro.py").is_file() else os.path.abspath(__file__)
        py = "python3" if shutil.which("python3") or not shutil.which("python") else "python"
        registro = f"cd {shlex.quote(str(self.origem))} && {py} {script} comentar {chave} \"<o que foi feito>\""
        prompt = (f"Vou resolver com você o card [{chave}] do quadro: “{card.get('titulo', '')}” (agente {card.get('agente') or '-'}). "
                  f"Leia a conversa inteira em {self.pasta / (chave + '.json')} e me diga o que falta antes de mexer. "
                  f"Ao terminar, registre o que foi feito com:\n{registro}\n(o agente lê isso ao acordar e anota na memória dele).")
        # o card passa a dizer que o dono está nisso: o agente vê ao acordar e não atropela; quem olha o quadro vê em Fazendo
        if not (card["eventos"] and card["eventos"][-1].get("terminal")):
            agora = datetime.now().strftime("%Y-%m-%d %H:%M")
            card["eventos"].append({"quem": "dono", "nome": "dono", "quando": agora, "texto": NO_TERMINAL, "lido": False, "terminal": True})
            card.update(coluna="Fazendo", atualizado=agora)
            self._salvar(card)
        return f"cd {shlex.quote(str(pasta))} && claude {shlex.quote(prompt)}"

    # ── tarefa pontual ──
    def agentes(self) -> list[str]:
        return sorted(a.stem for a in (self.origem / ".claude" / "agents").glob("*.md"))

    @_travado
    def pedir(self, agente: str, titulo: str, texto: str, modelo: str = "", esforco: str = "",
              teto: float = 0.0, env: bool = False, plano: bool = True) -> str:  # fmt: skip
        if not self.despacho:
            raise Recusa(3, 'quadro: este projeto não tem tarefas pelo quadro (falta `"despacho": true` no quadro.json; nível `local`)')
        if agente not in self.agentes():
            raise Recusa(2, f"quadro: agente desconhecido; os deste projeto: {', '.join(self.agentes()) or 'nenhum'}")
        if agente in self.desligados():
            raise Recusa(2, f"quadro: {agente} está desligado. Ligue o agente (no painel, ou `quadro.py ligar {agente}`) e peça de novo.")
        if not AGENTE.fullmatch(agente):  # o despachante pularia o pedido para sempre, calado
            raise Recusa(2, "quadro: o nome deste agente tem caractere ou tamanho que o quadro não despacha (letras, números, `_`, `.`, `-`; até 100)")
        titulo, texto = " ".join(titulo.split()), texto.strip()
        if not 1 <= len(titulo) <= 120 or not 1 <= len(texto) <= 6000:
            raise Recusa(2, "quadro: título de 1 a 120 caracteres e pedido de 1 a 6000")
        if not MODELO.fullmatch(modelo) or esforco not in ESFORCOS or not 0 <= teto <= 10000:
            raise Recusa(2, f"quadro: modelo, esforço ({', '.join(ESFORCOS[1:])}) ou teto inválido")
        base = re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", titulo.lower()).encode("ascii", "ignore").decode()).strip("-")[:40] or "pedido"
        chave = f"{base}-{secrets.token_hex(2)}"
        while (self.pasta / f"{chave}.json").exists():
            chave = f"{base}-{secrets.token_hex(2)}"
        agora = datetime.now().strftime("%Y-%m-%d %H:%M")
        self._salvar({
            "chave": chave, "tipo": "pedido", "coluna": AGUARDANDO, "agente": agente, "titulo": titulo, "voce": "-",
            "situacao": "Na fila: o agente começa assim que estiver livre.", "desde": agora, "atualizado": agora,
            "ordem": datetime.now().timestamp(),  # `desde` só tem o minuto: isto desempata a fila
            "pedido": {"modelo": modelo, "esforco": esforco, "teto_usd": teto, "env": env, "plano_primeiro": plano},
            "execucao": {"estado": "fila", "custo_usd": 0.0, "execucoes": 0},
            "eventos": [{"quem": "dono", "nome": "dono", "quando": agora, "texto": texto, "lido": False}],
        })  # fmt: skip
        return chave

    # ── agenda: no horário, um pedido sem plano e uma passada do despachante (worktree, guarda, teto e trava de graça) ──
    def _agenda(self) -> list[dict]:
        arq = self.pasta / "agenda.json"
        try:
            itens = json.loads(arq.read_text(encoding="utf-8")) if arq.is_file() else []
        except ValueError:
            raise Recusa(3, f"quadro: {arq} não é um JSON válido. Conserte ou apague o arquivo; nada foi agendado nem rodado.") from None
        itens = itens if isinstance(itens, list) else []
        for n, it in enumerate(itens, 1):
            try:
                ok = (all(isinstance(it[k], str) for k in ("agente", "quando", "titulo", "pedido")) and _horarios(it["quando"], date.today()) is not None
                      and isinstance(it["teto_usd"], (int, float)) and it.get("perdido") in ("ao_ligar", "proximo")
                      and (it.get("ultima") is None or datetime.fromisoformat(it["ultima"]) is not None))
            except (TypeError, KeyError, ValueError):
                ok = False
            if not ok:
                raise Recusa(3, f"quadro: o item {n} de {arq} está com campo faltando ou de tipo errado. Conserte ou tire esse item "
                                f"(ou use `desagendar {n}` depois de consertar); nada foi agendado nem rodado.")
        return itens

    def _gravar_agenda(self, itens: list[dict]) -> None:
        _gravar(self.pasta / "agenda.json", json.dumps(itens, ensure_ascii=False, indent=1))

    @_travado
    def agendar(self, agente: str, quando: str, titulo: str, texto: str, teto: float, perdido: str = "ao_ligar",
                agora: datetime | None = None) -> int:
        if _horarios(quando, date.today()) is None:
            raise Recusa(2, QUANDO_USO)
        if perdido not in ("ao_ligar", "proximo"):
            raise Recusa(2, "quadro: --perdido é `ao_ligar` (roda assim que o PC ligar) ou `proximo` (espera o próximo horário)")
        if agente not in self.agentes():
            raise Recusa(2, f"quadro: agente desconhecido; os deste projeto: {', '.join(self.agentes()) or 'nenhum'}")
        titulo, texto = " ".join(titulo.split()), texto.strip()
        if not 1 <= len(titulo) <= 120 or not 1 <= len(texto) <= 5600 or not 0 < teto <= 10000:  # o tique soma o AGENDA_ENTREGA ao pedido
            raise Recusa(2, "quadro: título de 1 a 120 caracteres, pedido de 1 a 5600 e --teto maior que zero (sem ninguém na frente, sempre há teto)")
        if not self.despacho:  # a agenda roda pelo despacho: liga no quadro.json desta checkout
            arq = self.origem / ".claude" / "quadro.json"
            _gravar(arq, json.dumps({**json.loads(arq.read_text(encoding="utf-8-sig")), "despacho": True}, ensure_ascii=False, indent=1) + "\n")
            self.despacho = True
            print(f"liguei o despacho em {arq} (commite esse arquivo)")
        itens = self._agenda()
        itens.append({"agente": agente, "quando": quando, "titulo": titulo, "pedido": texto, "teto_usd": teto, "perdido": perdido,
                      # só conta horário daqui para frente: o de hoje que já passou antes de agendar não é "perdido"
                      "ultima": ultimo_previsto(quando, agora or datetime.now()).isoformat(timespec="minutes")})
        self._gravar_agenda(itens)
        return len(itens)

    def agenda(self, agora: datetime | None = None) -> list[str]:
        agora = agora or datetime.now()
        return [f"{n}. {it['agente']} · {it['quando']} · {it['titulo']} · teto US$ {it['teto_usd']:.2f} · "
                f"{'perdeu o horário: roda ao ligar' if it['perdido'] == 'ao_ligar' else 'perdeu o horário: espera o próximo'} · "
                f"próxima: {(_proximo(it['quando'], agora) or agora).strftime('%Y-%m-%d %H:%M')}"
                for n, it in enumerate(self._agenda(), 1)]  # fmt: skip

    @_travado
    def desagendar(self, n: int) -> dict:
        itens = self._agenda()
        if not 1 <= n <= len(itens):
            raise Recusa(2, f"quadro: não há o item {n} na agenda (veja os números com `agenda`)")
        item = itens.pop(n - 1)
        self._gravar_agenda(itens)
        return item

    # ── ligar e desligar: desligado, o agente não roda pela agenda nem recebe pedido, até o dono ligar de novo ──
    def desligados(self) -> list[str]:
        try:
            return [a for a in (self.pasta / "desligados.txt").read_text(encoding="utf-8").split() if AGENTE.fullmatch(a)]
        except OSError:
            return []

    @_travado
    def ligar(self, agente: str, ligado: bool, agora: datetime | None = None) -> None:
        if agente not in self.agentes():
            raise Recusa(2, f"quadro: agente desconhecido; os deste projeto: {', '.join(self.agentes()) or 'nenhum'}")
        _gravar(self.pasta / "desligados.txt", "\n".join(sorted((set(self.desligados()) - {agente}) | (set() if ligado else {agente}))) + "\n")
        if ligado:  # o horário que passou com o agente desligado não é "perdido": ele volta no próximo
            itens = self._agenda()
            for it in itens:
                if it["agente"] == agente:
                    it["ultima"] = ultimo_previsto(it["quando"], agora or datetime.now()).isoformat(timespec="minutes")
            self._gravar_agenda(itens)

    @_travado
    def excluir(self, agente: str) -> list[str]:
        """Tira o agente de todo lugar: horários, cards, relatórios, memória e o arquivo dele. Devolve o que foi tirado."""
        arq = self.origem / ".claude" / "agents" / f"{agente}.md"
        if not AGENTE.fullmatch(agente) or not arq.is_file():
            raise Recusa(2, f"quadro: agente desconhecido; os deste projeto: {', '.join(self.agentes()) or 'nenhum'}")
        if (self.pasta / f".exec-{agente}.lock").exists():
            raise Recusa(2, f"quadro: {agente} está numa tarefa agora. Espere terminar (ou desligue o agente) e exclua depois.")
        mem, feito = _memoria_de(arq, agente), []
        itens = self._agenda()
        if any(it["agente"] == agente for it in itens):
            feito.append(f"{sum(it['agente'] == agente for it in itens)} horário(s)")
            self._gravar_agenda([it for it in itens if it["agente"] != agente])
        cards = [c for c in self.cards() if c.get("agente") == agente]
        chaves = {c["chave"] for c in cards}
        cards += [c for c in self.cards() if c.get("pai") in chaves and c["chave"] not in chaves]  # as dúvidas dos pedidos dele
        for c in cards:
            (self.pasta / f"{c['chave']}.json").unlink(missing_ok=True)
        relatorios = [f for _, a, f in self.relatorios() if a == agente]
        for f in relatorios:
            f.unlink(missing_ok=True)
        feito += [f"{len(cards)} card(s)"] * bool(cards) + [f"{len(relatorios)} relatório(s)"] * bool(relatorios)
        _gravar(self.pasta / "desligados.txt", "\n".join(sorted(set(self.desligados()) - {agente})) + "\n")
        if mem and not mem.is_symlink():
            shutil.rmtree(mem)
            feito.append(f"memória ({mem})")
            if _git(mem.parent, "add", "-A", "--", mem.name)[0] == 0:  # fica no histórico do git da memória: dá para voltar atrás
                _git(mem.parent, "commit", "-m", f"painel: exclui o agente {agente}", "--", mem.name)
        arq.unlink()
        feito.append(f"arquivo do agente ({arq})")
        return feito

    def desagendar_de(self, agente: str, n: int, titulo: str) -> None:
        """O `desagendar` da tela: só tira se o item <n> ainda for o que o dono viu (a agenda pode ter mudado por outro lado)."""
        itens = self._agenda()
        if not 1 <= n <= len(itens) or itens[n - 1]["agente"] != agente or itens[n - 1]["titulo"] != titulo:
            raise Recusa(2, "quadro: a agenda mudou desde que a tela abriu. Atualize a página e tire o horário de novo.")
        self.desagendar(n)

    def tique(self, agora: datetime | None = None, espera: bool = False) -> list[str]:
        """O que o agendador do sistema chama a cada 15 min e ao ligar. Devolve as chaves dos pedidos abertos."""
        agora, chaves = agora or datetime.now(), []
        with self._trava():  # dois tiques ao mesmo tempo: o segundo espera e já acha `ultima` gravada
            itens, rodar, fora = self._agenda(), [], self.desligados()
            antes = json.dumps(itens)
            for it in itens:
                prev = ultimo_previsto(str(it.get("quando")), agora)
                if prev is None or (it.get("ultima") and prev <= datetime.fromisoformat(it["ultima"])):
                    continue
                it["ultima"] = prev.isoformat(timespec="minutes")  # vários horários perdidos = uma execução
                if it["agente"] not in fora and (it.get("perdido") == "ao_ligar" or agora - prev <= timedelta(minutes=20)):
                    rodar.append(it)
            if json.dumps(itens) != antes:
                self._gravar_agenda(itens)  # antes do despacho: se algo cair daqui em diante, não roda duas vezes
            for it in rodar:
                try:
                    chaves.append(self.pedir(it["agente"], it["titulo"], it["pedido"] + AGENDA_ENTREGA, teto=float(it["teto_usd"]), plano=False))
                except (Recusa, KeyError, TypeError, ValueError) as r:
                    print(f"agenda: não abri [{it.get('titulo')}]: {r}", file=sys.stderr)
        if itens and self.despacho:  # sempre que há agenda: pedido da agenda que esperou o agente ficar livre sai no tique seguinte
            self.despachar(espera)
        return chaves

    # ── dúvidas: uma por card, com opções explicadas e a recomendação do agente ──
    def _pega(self, chave: str, tipo: str) -> dict:
        card = self._ler(chave) if CHAVE.fullmatch(chave or "") else None
        if not card or card.get("tipo") != tipo:
            raise Recusa(2, f"quadro: não existe {'o pedido' if tipo == 'pedido' else 'a dúvida'} [{chave}]")
        return card

    def _abertas(self, pai: str) -> list[dict]:
        return [c for c in self.cards() if c.get("tipo") == "pergunta" and c.get("pai") == pai and c.get("resposta") is None]

    def pergunta(self, pai: str, texto: str, opcoes: list[str], recomendo: int) -> str:
        pedido, texto = self._pega(pai, "pedido"), texto.strip()
        ops = [{"titulo": " ".join(t.split()), "explicacao": x.strip()} for t, _, x in (o.partition("|") for o in opcoes)]
        if not 1 <= len(texto) <= 1500 or not 2 <= len(ops) <= 6 or not 1 <= recomendo <= len(ops):
            raise Recusa(2, "quadro: pergunta de 1 a 1500 caracteres, de 2 a 6 --opcao e --recomendo com o número de uma delas")
        if any(not 1 <= len(o["titulo"]) <= 120 or not 1 <= len(o["explicacao"]) <= 600 for o in ops):
            raise Recusa(2, 'quadro: cada --opcao é "<título até 120>|<explicação até 600, para quem não é desenvolvedor>"')
        n = 1
        while (self.pasta / f"{pai[:54]}-d{n}.json").exists() or (self.pasta / "arquivo" / f"{pai[:54]}-d{n}.json").exists():
            n += 1
        chave, agora = f"{pai[:54]}-d{n}", datetime.now().strftime("%Y-%m-%d %H:%M")
        self._salvar({
            "chave": chave, "tipo": "pergunta", "pai": pai, "coluna": COLUNAS[0], "agente": pedido["agente"],
            "titulo": texto.splitlines()[0][:120], "voce": "escolher uma opção", "situacao": f"Dúvida do pedido “{pedido['titulo']}”.",
            "desde": agora, "atualizado": agora, "opcoes": ops, "recomendada": recomendo, "resposta": None, "comentario": "",
            "eventos": [{"quem": "agente", "nome": pedido["agente"], "quando": agora, "texto": texto}],
        })  # fmt: skip
        return chave

    @_travado
    def responder(self, chave: str, n: int, comentario: str = "") -> None:
        card, comentario = self._pega(chave, "pergunta"), comentario.strip()
        if card.get("resposta") is not None:
            raise Recusa(2, f"quadro: a dúvida [{chave}] já foi respondida")
        if not 0 <= n <= len(card["opcoes"]) or len(comentario) > 6000 or (n == 0 and not comentario):
            raise Recusa(2, "quadro: escolha uma das opções pelo número, ou 0 com um comentário dizendo o que prefere")
        escolha = card["opcoes"][n - 1]["titulo"] if n else ""
        texto = "\n\n".join(x for x in (f"**{escolha}**" if escolha else "", comentario) if x)
        agora = datetime.now().strftime("%Y-%m-%d %H:%M")
        card["eventos"].append({"quem": "dono", "nome": "dono", "quando": agora, "texto": texto, "lido": True})
        card.update(resposta=n, comentario=comentario, coluna="Feito", voce="-", atualizado=agora,
                    situacao=f"Respondida: {escolha or comentario}"[:300])  # fmt: skip
        self._salvar(card)
        pai = self._ler(card["pai"])
        if not pai:
            return
        pai["eventos"].append({"quem": "dono", "nome": "dono", "quando": agora, "lido": False,
                               "texto": f"Resposta à dúvida “{card['eventos'][0]['texto']}”:\n\n{texto}"})  # fmt: skip
        # o pedido só volta para a fila quando a última dúvida aberta for respondida; rodando, o fim da execução decide
        faltam = len(self._abertas(pai["chave"]))
        if not faltam and (pai.get("execucao") or {}).get("estado") != "rodando":
            pai.update(coluna=AGUARDANDO, voce="-", situacao="Na fila: o agente retoma com as suas respostas.", atualizado=agora)
        elif faltam:
            pai["voce"] = re.sub(r"responder \d+ dúvidas? deste pedido \(cards? nesta coluna\)",
                                 f"responder {faltam} dúvida{'s' if faltam > 1 else ''} deste pedido (card{'s' if faltam > 1 else ''} nesta coluna)", pai.get("voce", "-"))
        self._salvar(pai)

    @_travado
    def aprovar(self, chave: str) -> None:
        card = self._pega(chave, "pedido")
        if not card["pedido"].get("plano_primeiro") or card["pedido"].get("plano_aprovado") or not card["execucao"].get("execucoes"):
            raise Recusa(2, f"quadro: o pedido [{chave}] não tem plano esperando aprovação")
        card["pedido"]["plano_aprovado"] = True
        card["voce"] = "-"
        self._salvar(card)
        self.comentar(chave, "Plano aprovado: pode implementar.", calado=True)

    def _nota(self, card: dict, texto: str, voce: str = "-") -> None:
        """Recado do próprio quadro no card (não do agente): o pedido nunca fica mudo."""
        agora = datetime.now().strftime("%Y-%m-%d %H:%M")
        card["eventos"].append({"quem": "agente", "nome": "quadro", "quando": agora, "texto": texto})
        card.update(coluna=COLUNAS[0], voce=voce, situacao=texto[:300], atualizado=agora)
        card.setdefault("execucao", {})["estado"] = "parado"
        self._salvar(card)

    def _preparar(self, card: dict) -> None:
        """Worktree da tarefa dentro do projeto: é ali que os hooks do agente (a guarda) valem."""
        chave, ex = card["chave"], card["execucao"]
        if _confiavel(self.origem) is False:
            raise Recusa(3, "Não comecei: " + SEM_CONFIANCA.format(pasta=self.origem) + " Depois comente aqui.")
        agente = self.origem / ".claude" / "agents" / f"{card['agente']}.md"
        if _git(self.origem, "ls-files", "--error-unmatch", str(agente))[0]:
            raise Recusa(3, f"O agente {card['agente']} não está commitado no git, então a cópia de trabalho da tarefa nasceria "
                            "sem ele e sem a guarda. Commite `.claude/agents/`, `.claude/hooks/` e `.claude/quadro.py` e comente aqui.")
        wt = self.raiz / ".claude" / "worktrees" / chave
        if not wt.is_dir():
            base, remotos = "HEAD", _git(self.raiz, "remote")[1].split()
            if self.origem != self.raiz:  # quadro numa worktree: a tarefa nasce do commit dela, não da branch padrão
                base = _git(self.origem, "rev-parse", "HEAD")[1].strip() or "HEAD"
            elif remotos:
                _git(self.raiz, "fetch", "-q", remotos[0])
                rc, ref = _git(self.raiz, "symbolic-ref", "-q", "--short", f"refs/remotes/{remotos[0]}/HEAD")
                base = ref if rc == 0 and ref else "HEAD"
            rc, erro = _git(self.raiz, "worktree", "add", "-q", str(wt), "-b", f"tarefa/{chave}", base)
            if rc:
                raise Recusa(3, f"Não consegui criar a cópia de trabalho da tarefa: {erro[:300]}")
            rc_c, comum = _git(self.raiz, "rev-parse", "--path-format=absolute", "--git-common-dir")
            excl = Path(comum) / "info" / "exclude" if rc_c == 0 and comum else None
            if excl and ".claude/worktrees/" not in (excl.read_text(encoding="utf-8", errors="replace") if excl.is_file() else ""):
                excl.parent.mkdir(parents=True, exist_ok=True)
                with excl.open("a", encoding="utf-8") as fh:  # ignorar local do git: não entra em commit nem aparece como arquivo novo
                    fh.write("\n# cópias de trabalho das tarefas do quadro (kit criar-agente)\n.claude/worktrees/\n")
            if not (wt / ".claude" / "agents" / f"{card['agente']}.md").is_file():  # commitado só aqui, e a base é a do remoto
                _git(self.raiz, "worktree", "remove", "--force", str(wt))
                _git(self.raiz, "branch", "-D", f"tarefa/{chave}")
                raise Recusa(3, f"O agente {card['agente']} existe aqui mas não em `{base}`, de onde a cópia de trabalho nasce: ela ficaria "
                                "sem ele e sem a guarda. Envie (push) o commit do agente e comente aqui.")
            if card["pedido"].get("env") and (self.origem / ".env").is_file():
                shutil.copy(self.origem / ".env", wt / ".env")  # só quando o dono ligou no card
            ex["base"] = base
        ex.update(worktree=str(wt), branch=f"tarefa/{chave}")

    def despachar(self, espera: bool = False) -> int:
        """Uma passada: cada pedido com resposta pendente do dono vira uma execução (uma por agente por vez)."""
        if os.environ.get("KIT_DESPACHO"):
            raise Recusa(2, "quadro: `despachar` é do humano; um agente despachado não despacha outros")
        iniciados = 0
        for c in sorted(self.cards(), key=lambda c: (c.get("desde", ""), c.get("ordem") or 0)):  # fila: o pedido mais antigo roda primeiro
            ex = c.get("execucao") or {}
            if ex.get("estado") == "rodando" and c.get("tipo") == "pedido" and AGENTE.fullmatch(str(c.get("agente"))) and _morta(self.pasta / f".exec-{c['agente']}.lock"):
                with self._trava():  # o processo que rodava o agente morreu (PC desligado, kill): solta o agente e devolve o pedido à fila
                    shutil.rmtree(self.pasta / f".exec-{c['agente']}.lock", ignore_errors=True)
                    c = self._ler(c["chave"]) or c
                    c["execucao"]["estado"] = "fila"
                    c.update(coluna=AGUARDANDO, situacao="A execução anterior parou no meio (PC desligado?); vai rodar de novo.",
                             atualizado=datetime.now().strftime("%Y-%m-%d %H:%M"))
                    self._salvar(c)
                ex = c["execucao"]
            if c.get("tipo") != "pedido" or c["coluna"] != AGUARDANDO or not _pedidos(c) or ex.get("estado") == "rodando":
                continue
            if not AGENTE.fullmatch(str(c.get("agente"))) or not isinstance(c.get("pedido"), dict) or c["agente"] in self.desligados():
                continue  # agente desligado: o pedido espera na fila até o dono ligar
            trava = self.pasta / f".exec-{c['agente']}.lock"
            if trava.exists() and datetime.now().timestamp() - trava.stat().st_mtime > TRAVA_VELHA:
                shutil.rmtree(trava, ignore_errors=True)
            try:
                trava.mkdir()
            except OSError:
                continue  # este agente já está numa tarefa: o pedido espera a vez
            try:
                self._preparar(c)
            except Exception as r:  # qualquer falha solta a trava: senão o agente fica parado até a trava envelhecer
                trava.rmdir()
                self._nota(c, str(r) if isinstance(r, Recusa) else f"Não consegui preparar a tarefa ({type(r).__name__}): {r}",
                           "resolver o que está escrito abaixo e comentar aqui")  # fmt: skip
                continue
            with self._trava():
                c = {**(self._ler(c["chave"]) or c), "execucao": c["execucao"]}  # o dono pode ter comentado enquanto a cópia era criada
                c["execucao"]["estado"] = "rodando"
                c.update(coluna="Fazendo", situacao="Trabalhando…", atualizado=datetime.now().strftime("%Y-%m-%d %H:%M"))
                self._salvar(c)
            iniciados += 1
            if espera:
                (trava / "pid").write_text(str(os.getpid()))
                self._executar(c["chave"])
            else:
                pr = subprocess.Popen([sys.executable, os.path.abspath(__file__), "_executar", c["chave"]], cwd=str(self.origem),
                                      stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)  # fmt: skip
                (trava / "pid").write_text(str(pr.pid))
        return iniciados

    def _executar(self, chave: str) -> None:
        """Roda o agente na worktree e leva a resposta para o card. Sempre solta a trava do agente."""
        c = self._ler(chave)
        ex, ped, pend, n0 = c["execucao"], c["pedido"], _pedidos(c), len(c["eventos"])
        falta_plano = bool(ped.get("plano_primeiro") and not ped.get("plano_aprovado"))
        duvida = f'{sys.executable} {os.path.abspath(__file__)} pergunta {chave} "<pergunta>" --opcao "<título>|<explicação>" --opcao "…" --recomendo <n>'
        trava, texto, erro, dados = self.pasta / f".exec-{c['agente']}.lock", "", "", {}
        try:
            falado = "\n\n".join(_fala(p) if p.get("autoriza") or p.get("resolvido") else p["texto"] for p in pend)
            for marca, regra in (("autoriza", AUTORIZADO), ("resolvido", RESOLVIDO)):
                if any(p.get(marca) for p in pend):
                    falado += "\n\n" + regra
            if ex.get("sessao"):
                prompt = f"O dono respondeu no card [{chave}]:\n\n{falado}\n\nContinue o trabalho a partir daí." + (
                    "\nLembrete: o código só começa depois que o dono aprovar o plano. Se ele ainda não aprovou acima, ajuste o plano "
                    "com o que ele disse e entregue o plano revisado, sem escrever código." if falta_plano else "")
            else:
                prompt = (
                    f"Você foi acionado pelo quadro do projeto, sem ninguém na frente: não há como perguntar na conversa. Card [{chave}].\n\n"
                    f"Pedido do dono:\n{falado}\n\n"
                    f"Você está numa cópia de trabalho isolada ({ex['worktree']}), na branch {ex['branch']}. Mexa à vontade aqui e faça "
                    "commits locais nessa branch; nada chega à branch principal sem o dono aprovar. Não troque de branch nem mexa fora desta pasta.\n"
                    + ("Nesta primeira execução NÃO escreva código: entregue o plano (passos, arquivos, riscos) na resposta final e abra as "
                       "dúvidas iniciais que só o dono resolve. Você começa depois que ele aprovar.\n" if ped.get("plano_primeiro") else "")
                    + f"Decisão que é do dono: abra UM card por dúvida com\n  {duvida}\n(2 a 6 opções; explique cada uma para quem não é "
                    "desenvolvedor e diga qual recomenda). Não deixe a dúvida só no texto da resposta. Adiante o que não depende dela; "
                    "as respostas chegam na próxima execução.\n"
                    "Sua resposta final é o que o dono lê no card: escreva para um gerente, não para um desenvolvedor. Diga o que fez, "
                    "o que testou, o que ficou de fora e o que precisa dele."
                )
            restante = ped.get("teto_usd", 0) - ex.get("custo_usd", 0)
            if ped.get("teto_usd") and restante < 0.01:
                erro = (f"O teto de US$ {ped['teto_usd']:.2f} deste pedido foi atingido (gasto: US$ {ex.get('custo_usd', 0):.2f}). "
                        "Para continuar, abra um pedido novo com teto maior.")
            elif not Path(ex["worktree"]).is_dir():
                erro = f"A cópia de trabalho desta tarefa ({ex['worktree']}) não existe mais. Abra um pedido novo."
            else:
                cmd = [os.environ.get("QUADRO_CLAUDE", "claude"), "-p", prompt, "--agent", c["agente"], "--permission-mode", "acceptEdits",
                       "--permission-prompts", "none", "--output-format", "json", "--allowedTools", *FERRAMENTAS]  # fmt: skip
                cmd += ["--model", ped["modelo"]] if ped.get("modelo") else []
                cmd += ["--effort", ped["esforco"]] if ped.get("esforco") else []
                cmd += ["--max-budget-usd", f"{restante:.2f}"] if ped.get("teto_usd") else []
                cmd += ["--resume", ex["sessao"]] if ex.get("sessao") else []
                r = subprocess.run(cmd, cwd=ex["worktree"], stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False,
                                   timeout=LIMITE_EXECUCAO, env=dict(os.environ, KIT_DESPACHO="1", KIT_DREAMING="1"))  # fmt: skip
                try:
                    dados = json.loads(r.stdout[r.stdout.index("{"):])
                    texto = str(dados.get("result") or "").strip()
                except ValueError:
                    erro = f"O Claude Code terminou sem resposta legível (código {r.returncode}): {(r.stderr or r.stdout).strip()[-400:]}"
                if dados.get("is_error") or (dados and not texto):
                    erro = f"A execução parou antes do fim ({dados.get('subtype') or 'erro'}): {texto or 'sem texto'}"[:1500]
                    if dados.get("subtype") == "error_max_budget_usd":
                        erro = (f"Parei porque o teto de gasto deste pedido (US$ {ped.get('teto_usd', 0):.2f}) acabou no meio do trabalho. "
                                "O que já foi feito está na cópia de trabalho. Para continuar, abra um pedido novo com teto maior.")
        except FileNotFoundError:
            erro = "O comando `claude` não foi encontrado no PATH de quem ligou o quadro."
        except subprocess.TimeoutExpired:
            erro = f"A execução passou de {LIMITE_EXECUCAO // 60} minutos e foi interrompida. O que já foi feito está na cópia de trabalho."
        except Exception as falha:  # nada pode deixar o card preso em "Fazendo"
            erro, dados = f"A execução falhou ({type(falha).__name__}): {falha}", {}
        finally:
            solta = contextlib.ExitStack()  # solta o agente só depois de gravar o fim: antes disso o despachante o acharia morto
            solta.callback(shutil.rmtree, trava, True)
        with solta, self._trava():
            c = self._ler(chave) or c  # o agente pode ter atualizado o próprio card durante a execução
            ex = c["execucao"]
            # medido: numa sessão retomada, `total_cost_usd` é o acumulado da sessão, não o desta execução
            if dados.get("session_id") and dados["session_id"] != ex.get("sessao"):
                ex["custo_base"] = ex.get("custo_usd", 0)  # sessão nova (a anterior não pôde ser retomada): o já gasto continua contando
            if dados:
                ex["custo_usd"] = round(ex.get("custo_base", 0) + float(dados.get("total_cost_usd") or 0), 4)
            ex.update(sessao=dados.get("session_id") or ex.get("sessao"), execucoes=ex.get("execucoes", 0) + 1)
            # o que o dono escreveu DURANTE a execução o agente não viu: fica depois da resposta dele, pendente para a próxima
            tarde = [e for e in c["eventos"][n0:] if e["quem"] == "dono"]
            c["eventos"] = [e for e in c["eventos"] if not any(e is t for t in tarde)]
            for e in c["eventos"]:
                e["lido"] = True
            if erro:
                self._nota(c, erro, "ler o problema abaixo e dizer como seguir")
                if tarde:
                    c["eventos"] += tarde
                    self._salvar(c)
                return
            agora = datetime.now().strftime("%Y-%m-%d %H:%M")
            c["eventos"].append({"quem": "agente", "nome": c["agente"], "quando": agora, "texto": texto[-6000:]})
            c["eventos"] += tarde
            ex["estado"] = "parado"
            abertas = len(self._abertas(chave))
            linha = next((l.strip(" #*-") for l in texto.splitlines() if l.strip(" #*-")), "Respondido.")[:300]
            if tarde and not abertas:
                c.update(coluna=AGUARDANDO, voce="-", situacao=linha)
            elif abertas or c["coluna"] in ("Fazendo", AGUARDANDO):  # o agente não escolheu a coluna: quem decide o próximo passo é o dono
                falta = [f"responder {abertas} dúvida{'s' if abertas > 1 else ''} deste pedido (card{'s' if abertas > 1 else ''} nesta coluna)"] if abertas else []
                falta += ["ler o plano e aprovar (ou pedir ajuste)"] if falta_plano else []
                c.update(coluna=COLUNAS[0], voce=" e ".join(falta) or "ler a resposta do agente e responder aqui", situacao=linha)
            c["atualizado"] = agora
            self._salvar(c)

    def modelo_status(self) -> str:
        arq = self.pasta / "status-modelo.md"
        return arq.read_text(encoding="utf-8") if arq.is_file() else MODELO_STATUS

    def status(self, agente: str, texto: str) -> None:
        """O relatório do dia de um agente. Um arquivo por agente por dia: publicar de novo no mesmo dia troca o anterior."""
        _gravar(self.pasta / "status" / f"{date.today().isoformat()}_{agente}.md", texto.strip() + "\n")
        print(f"status de {agente} publicado ({date.today().isoformat()})")

    def ultimo_status(self, agente: str) -> tuple[str, str] | None:
        """(dia, texto) do relatório mais recente do agente, ou nada se ele nunca reportou."""
        arqs = sorted((f for dia, a, f in self.relatorios() if a == agente), reverse=True)
        return (arqs[0].name[:10], arqs[0].read_text(encoding="utf-8", errors="replace")) if arqs else None

    def relatorios(self) -> list[tuple[str, str, Path]]:
        """(dia, agente, arquivo) de cada relatório. Nome fora do padrão ou data impossível fica de fora, sem derrubar a tela."""
        saida = []
        for f in (self.pasta / "status").glob("*.md"):
            m = re.fullmatch(r"(\d{4}-\d{2}-\d{2})_([A-Za-z0-9_.-]{1,40})\.md", f.name)
            try:
                saida += [(date.fromisoformat(m.group(1)).isoformat(), m.group(2), f)] if m else []
            except ValueError:
                pass
        return saida

    @_travado
    def pedidos(self) -> None:
        for c in self.cards():
            if _pedidos(c) and c["coluna"] != AGUARDANDO and not _no_terminal(c):  # com o dono no terminal, o card fica onde ele pôs
                antes, c["coluna"] = c["coluna"], AGUARDANDO
                self._salvar(c)
                print(f"aguardando agente: [{c['chave']}] {c['titulo']} (estava em {antes})")

    @_travado
    def faxina(self) -> None:
        limite = (date.today() - timedelta(days=self.dias)).isoformat()
        velhos = [c for c in self.cards() if c["coluna"] == "Feito" and c.get("atualizado", "")[:10] < limite]
        guardadas = 0
        for c in velhos:
            (self.pasta / "arquivo").mkdir(exist_ok=True)
            os.replace(self.pasta / f"{c['chave']}.json", self.pasta / "arquivo" / f"{c['chave']}.json")
            wt, ramo = self.raiz / ".claude" / "worktrees" / c["chave"], f"tarefa/{c['chave']}"
            if c.get("tipo") != "pedido" or not wt.is_dir():
                continue
            base = (c.get("execucao") or {}).get("base") or "HEAD"
            soltos = [x for x in _git(wt, "status", "--porcelain")[1].splitlines()
                      if x.strip() and not re.search(r"(__pycache__/|\.pyc$|\.pytest_cache/|node_modules/)", x)]  # cache não é trabalho
            sobra = soltos or _git(self.raiz, "rev-list", "--count", f"{base}..{ramo}")[1].strip() != "0"
            if sobra:  # commit ou arquivo da tarefa que o dono ainda não levou: fica, é trabalho dele
                guardadas += 1
                continue
            _git(self.raiz, "worktree", "remove", "--force", str(wt))  # conferido acima: só sobrou cache, que o git chama de arquivo solto
            _git(self.raiz, "branch", "-D", ramo)
        self.pagina()
        print(f"faxina: {len(velhos)} card(s) arquivado(s)" + (f"; {guardadas} cópia(s) de trabalho com trabalho não levado ficaram em .claude/worktrees" if guardadas else ""))

    def ver(self) -> None:
        if self.quebrados():
            print(f"ATENÇÃO: card(s) com arquivo ilegível, fora do quadro: {', '.join(self.quebrados())} (em {self.pasta}). Avise o dono.\n---")
        if not self.cards():
            print("(quadro vazio: nenhum card)")
        for c in self.cards():
            pedidos = _pedidos(c)
            datas = f"desde {c.get('desde', '-')[:10]} · atualizado {c.get('atualizado', '-')[:10]}"
            aviso = f" · DONO {'AUTORIZA' if any(p.get('autoriza') for p in pedidos) else 'PEDE'} ({len(pedidos)})" if pedidos else ""
            print(f"[{c['coluna']}] [{c['chave']}] {c['titulo']} · {c.get('agente') or '-'} · {datas}"
                  f" · hash {_hash(c)}{aviso}")  # fmt: skip
            if c.get("voce", "-") != "-":
                print(f"**Você:** {c['voce']}\n")
            print(f"**Situação:** {c['situacao']}")
            robos = [e for e in c["eventos"] if e["quem"] == "agente"]
            if robos:
                print("última resposta: " + " ".join(robos[-1]["texto"].split())[:300])
            for p in pedidos:
                print(_fala(p))
            for marca, regra in (("autoriza", AUTORIZADO), ("resolvido", RESOLVIDO)):
                if any(p.get(marca) for p in pedidos):
                    print(regra)
            if _no_terminal(c):
                print(ESPERE)
            print("---")


# vai junto de toda autorização: agente criado antes deste texto existir no template também recebe a regra
RESOLVIDO = ("(DONO RESOLVEU NO TERMINAL é um registro, não um pedido: o dono já fez isso numa sessão dele. Não refaça. Confira o que ele "
             "descreve, diga no card o que ficou de pé ou o que ainda falta, feche o card se nada faltar, e anote na sua memória o que o dono fez e por quê.)")
ESPERE = ("DONO NO TERMINAL: o dono abriu este card numa sessão dele e está resolvendo por lá. Não mexa neste assunto nem responda no card "
          "até aparecer o registro dele (DONO RESOLVEU NO TERMINAL).")
AUTORIZADO = ("(DONO AUTORIZA é a ordem do dono para o que está escrito: vale só neste card e só para isso, e libera o que o seu texto "
              "manda parar e pedir a ele. Não estenda a outra ação nem a outro card. A guarda continua valendo: se ela barrar, não contorne; "
              "escreva no card o comando exato para ele rodar. Ao terminar, diga no card o que rodou e o resultado, e anote na sua memória "
              "o que foi autorizado, quando e o que você fez.)")
GLOBAIS = "(globais)"
DOCA = 4  # orbes de projeto que cabem na barra; passando disso, o último vira "+N" e abre a busca
ICONES = {n: f'<svg viewBox="0 0 24 24" aria-hidden="true">{d}</svg>' for n, d in (
    ("status", '<path d="M4 19V10M10 19V5M16 19v-7M21 19H3"/>'),
    ("quadro", '<rect x="3.5" y="4" width="17" height="16" rx="2.5"/><path d="M9.5 4v16M15 4v9"/>'),
    ("agentes", '<circle cx="9" cy="8" r="3.2"/><path d="M3 19c.6-3.2 3-5 6-5s5.4 1.8 6 5M16 5.2a3 3 0 010 5.6M18 14.3c1.7.7 2.7 2.3 3 4.7"/>'))}
CORES = ("#e8c95a", "#e8836b", "#7fc8a0", "#6fa8e8", "#a58be8", "#e07ab0")  # uma por agente, na ordem do projeto; apagadas para conviver com o dourado
MODELO_STATUS = """## O que foi feito

## Números
Quanto, por frente de trabalho.

## O que faltou e por quê

## Precisa do dono
Uma linha por assunto, com a chave do card entre colchetes. Exemplo: [coleta-1234] falta a chave nova do serviço.
"""
MODELO_ALINHAR = "sonnet"  # manutenção curta e guiada: não precisa do modelo padrão (mais caro) de quem ligou o painel
TETO_ALINHAR = 2.0  # US$ por clique em "Alinhar": é manutenção curta; passou disso, algo está errado


def _raiz_de(pasta: Path, limite: Path) -> Path | None:
    """A raiz do projeto que contém `pasta`: a primeira pasta, subindo, com quadro ou agentes. Worktree vira a checkout principal."""
    for p in (pasta, *pasta.parents):
        if p == limite or p == p.parent:  # `limite` é a pasta do usuário: os agentes de lá são os globais, não um projeto
            return None
        if (p / ".claude" / "quadro.json").is_file() or any((p / ".claude" / "agents").glob("*.md")):
            if (p / ".git").is_file():
                rc, lista = _git(p, "worktree", "list", "--porcelain")
                m = re.search(r"^worktree (.+)$", lista, re.M) if rc == 0 else None
                return Path(m.group(1)) if m else p
            return p
    return None


def _checkouts(raiz: Path) -> list[Path]:
    """A pasta e todas as worktrees do mesmo repositório, sem repetir."""
    rc, lista = _git(raiz, "worktree", "list", "--porcelain")
    return list(dict.fromkeys([raiz, *(Path(x) for x in (re.findall(r"^worktree (.+)$", lista, re.M) if rc == 0 else []))]))


def _arquivos_agentes(raiz: Path) -> dict[str, Path]:
    """Agente → arquivo, olhando a checkout principal e todas as worktrees: há projeto em que os agentes vivem só numa branch.
    Vale o da principal; sem ele, o mexido por último."""
    tarefas = raiz / ".claude" / "worktrees"
    arquivos = [f for pasta in _checkouts(raiz) if tarefas not in pasta.parents
                for f in (pasta / ".claude" / "agents").glob("*.md") if f.is_file()]
    achados: dict[str, Path] = {}
    for f in sorted(arquivos, key=lambda f: (f.parents[2] != raiz, -f.stat().st_mtime)):
        achados.setdefault(f.stem, f)
    return dict(sorted(achados.items()))


def _cabecalho(texto: str) -> tuple[dict[str, str], str]:
    """O frontmatter de um agente (só as chaves de primeiro nível, de uma linha) e o corpo."""
    m = re.match(r"\ufeff?---\r?\n(.*?)\r?\n---[ \t]*\r?\n?(.*)", texto, re.S)
    if not m:
        return {}, texto
    cab = {}
    for linha in m.group(1).splitlines():
        par = re.match(r"([A-Za-z_][\w-]*):[ \t]*(.*)", linha)
        if par:
            v = par.group(2).strip()
            cab[par.group(1)] = v[1 : v.rfind(v[0])] if v[:1] in ("'", '"') and v.rfind(v[0]) > 0 else re.sub(r"\s+#.*$", "", v)
    return cab, m.group(2)


def _morta(trava: Path) -> bool:
    """A trava de execução ficou sem dono: sem pasta, sem processo vivo com o pid gravado, ou (sem pid) velha demais."""
    try:
        pid = int((trava / "pid").read_text())
    except (OSError, ValueError):
        return not trava.exists() or datetime.now().timestamp() - trava.stat().st_mtime > TRAVA_VELHA
    try:
        os.kill(pid, 0)
    except PermissionError:
        return False  # existe, de outro usuário
    except OSError:
        return True
    return False


def _secoes(texto: str) -> list[tuple[str, int, int]]:
    """As seções do arquivo de um agente: (título, primeira linha do corpo, linha seguinte ao fim), em linhas do arquivo inteiro.
    A primeira é o que vem entre o cabeçalho e o primeiro `## `."""
    linhas = texto.split("\n")
    linhas[0] = linhas[0].lstrip("\ufeff")
    ini = next((i + 1 for i in range(1, len(linhas)) if linhas[i].strip() == "---"), 0) if linhas[0].strip() == "---" else 0
    secoes, cerca = [["Apresentação", ini, len(linhas)]], False
    for i in range(ini, len(linhas)):
        cerca ^= linhas[i].lstrip().startswith("```")  # `## ` dentro de bloco de código é exemplo, não seção
        titulo = None if cerca else re.match(r"## +(.+?)[ \t]*$", linhas[i])
        if titulo:
            secoes[-1][2] = i
            secoes.append([titulo.group(1), i + 1, len(linhas)])
    return [(s[0], s[1], s[2]) for s in secoes]


def _alvo_edicao(painel: "Painel", projeto: str, agente: str, alvo: str):
    """O que o dono pode editar pelo painel: uma seção `## ` do agente (`s:<título>`) ou um arquivo da memória dele (`m:<nome>.md`).
    O caminho nunca vem da página: sai do que o painel descobriu. Devolve (arquivo, texto do trecho, arquivo inteiro, monta(novo))."""
    if alvo == "f:formato do relatório":  # do projeto, não de um agente
        f = painel.quadro(projeto).pasta / "status-modelo.md"
        inteiro = (f.read_text(encoding="utf-8") if f.is_file() else "") or MODELO_STATUS
        return f, inteiro, inteiro, lambda novo: novo.rstrip("\n") + "\n"
    arq = (painel.projetos.get(projeto) or {"arquivos": {}})["arquivos"].get(agente)
    if not arq:
        raise Recusa(2, "painel: agente desconhecido")
    tipo, _, nome = alvo.partition(":")
    if tipo == "m":
        mem = _memoria_de(arq, _cabecalho(_ler_texto(arq, 6000))[0].get("name") or agente)
        f = mem / nome if mem and re.fullmatch(r"[\w.-]+\.md", nome) else None
        if not f or not f.is_file() or f.is_symlink():
            raise Recusa(2, "painel: arquivo de memória desconhecido (apagado ou renomeado?): recarregue a página")
        inteiro = f.read_text(encoding="utf-8")
        return f, inteiro, inteiro, lambda novo: novo.rstrip("\n") + "\n"
    inteiro = arq.read_text(encoding="utf-8")
    linhas = inteiro.split("\n")
    nome, _, qual = nome.partition("\t")
    falta = int(qual) if qual.isdigit() else 1
    for titulo, a, b in _secoes(inteiro)[1:]:
        if tipo == "s" and titulo == nome:
            falta -= 1
            if falta:
                continue
            corpo = linhas[a:b]
            antes_v = next((i for i, x in enumerate(corpo) if x.strip()), 0)  # linhas em branco em volta ficam como estavam: abrir e gravar sem mexer não muda nada
            depois_v = next((i for i, x in enumerate(reversed(corpo)) if x.strip()), 0)
            return (arq, "\n".join(corpo).strip("\n"), inteiro,
                    lambda novo: "\n".join([*linhas[:a], *[""] * antes_v, *novo.strip("\n").split("\n"), *[""] * depois_v, *linhas[b:]]))
    raise Recusa(2, "painel: seção desconhecida")


def _onde(arq: Path) -> str:
    """Onde a edição vai parar, para o dono confirmar sabendo: repositório e branch, ou o aviso de que não há commit."""
    arq.parent.mkdir(parents=True, exist_ok=True)
    rc, raiz = _git(arq.parent, "rev-parse", "--show-toplevel")
    if rc != 0:
        return "pasta sem git: grava o arquivo, sem commit"
    if _git(arq.parent, "check-ignore", "-q", str(arq))[0] == 0:
        return f"{Path(raiz).name}: arquivo ignorado pelo git, grava sem commit"
    rc, branch = _git(arq.parent, "symbolic-ref", "-q", "--short", "HEAD")
    return f"commit em {Path(raiz).name}, {'branch ' + branch if rc == 0 else 'sem branch (HEAD solto)'}"


def _gravar_commit(arq: Path, antes: str, depois: str, mensagem: str) -> str:
    """Grava e commita só este arquivo. Se o commit falhar, o arquivo volta ao que era: nada fica pela metade."""
    onde = _onde(arq)
    # o commit leva o arquivo inteiro: com mudança sua ainda sem commit, ela entraria junto sem ter aparecido na prévia
    if onde.startswith("commit") and arq.is_file() and _git(arq.parent, "diff", "--quiet", "HEAD", "--", str(arq))[0] == 1:
        raise Recusa(5, f"painel: {arq.name} tem alterações sem commit. Faça o commit delas (ou descarte) e edite de novo.")
    nl = "\r\n" if arq.is_file() and b"\r\n" in arq.read_bytes() else None  # arquivo do Windows continua com o fim de linha dele
    _gravar(arq, depois, nl)
    if not onde.startswith("commit"):
        return f"gravado ({onde})"
    rc, saida = _git(arq.parent, "add", "--", str(arq))
    if rc == 0:
        rc, saida = _git(arq.parent, "commit", "-m", mensagem, "--", str(arq))
    if rc != 0:
        _gravar(arq, antes, nl)
        _git(arq.parent, "add", "--", str(arq))
        raise Recusa(5, f"painel: não consegui commitar, nada foi alterado: {saida[-300:]}")
    return f"gravado, {onde}"


def _provar_guarda(config: Path, proj: Path) -> tuple[int, str]:
    """O autoteste da guarda do projeto com um `guarda_config.json` candidato, numa pasta à parte: o projeto não é tocado."""
    with tempfile.TemporaryDirectory() as t:
        (Path(t) / ".claude" / "hooks").mkdir(parents=True)
        shutil.copy(config, Path(t) / ".claude" / "hooks" / "guarda_config.json")
        r = subprocess.run([sys.executable, str(proj / ".claude" / "hooks" / "guarda.py"), "--autoteste", "--projeto", t], capture_output=True, text=True,
                           timeout=300, check=False, stdin=subprocess.DEVNULL, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})  # fmt: skip
    return r.returncode, (r.stdout + r.stderr).strip()[-1500:]


def _aplicar_alinhamento(proj: Path, alvos: dict[str, Path], antes: dict[str, str], copia: Path, agente: str) -> tuple[bool, str]:
    """Leva para o projeto as cópias que o modelo mudou, roda o autoteste da guarda e commita. Falhou: tudo volta ao que era."""
    novos = {n: (copia / n).read_text(encoding="utf-8") for n in alvos if (copia / n).is_file()}
    mudou = [n for n in alvos if n in novos and novos[n] != antes[n]]
    if not mudou:
        return True, "Nenhum arquivo precisou mudar."
    if "guarda_config.json" in mudou:
        try:
            json.loads(novos["guarda_config.json"])
        except ValueError as erro:
            return False, f"O `guarda_config.json` proposto não é um JSON válido ({erro}). Nada foi alterado."
    versiona = _onde(alvos[mudou[0]]).startswith("commit")
    if versiona and any(_git(proj, "diff", "--quiet", "HEAD", "--", str(alvos[n]))[0] == 1 for n in mudou):
        return False, "Há alterações sem commit nesses arquivos. Faça o commit delas (ou descarte) e alinhe de novo. Nada foi alterado."

    def volta() -> None:
        for n in mudou:
            _gravar(alvos[n], antes[n])

    for n in mudou:
        _gravar(alvos[n], novos[n])
    r = subprocess.run([sys.executable, str(proj / ".claude" / "hooks" / "guarda.py"), "--autoteste", "--projeto", str(proj)], capture_output=True, text=True,
                       timeout=300, check=False, stdin=subprocess.DEVNULL, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})  # fmt: skip
    if r.returncode != 0:
        volta()
        return False, f"O autoteste da guarda falhou com a mudança proposta, então desfiz tudo:\n\n```\n{(r.stdout + r.stderr).strip()[-800:]}\n```"
    nomes = ", ".join(f"`{alvos[n].relative_to(proj)}`" for n in mudou)
    nomes += "".join(f"\n\n{x}" for x in r.stdout.splitlines() if x.startswith("AVISO: "))  # regra que pode deixar a guarda lenta
    if not versiona:
        return True, f"Aplicado e testado (a pasta não está no git, então não há commit): {nomes}."
    caminhos = [str(alvos[n]) for n in mudou]
    rc, saida = _git(proj, "add", "--", *caminhos)
    if rc == 0:
        rc, saida = _git(proj, "commit", "-m", f"chore(agentes): alinha a guarda e a marca de {agente} ao texto", "--", *caminhos)
    if rc != 0:
        volta()
        _git(proj, "add", "--", *caminhos)
        return False, f"Não consegui commitar, então desfiz tudo: {saida[-300:]}"
    return True, f"Aplicado, testado e commitado: {nomes}."


def _memoria_de(arquivo: Path, nome: str) -> Path | None:
    """A pasta de memória do agente, onde quer que o escopo a tenha posto (guia 05)."""
    if not AGENTE.fullmatch(nome) or not nome.strip("."):  # `name: ../../x` no agente apontaria para fora da memória
        return None
    checkout = arquivo.parents[2]
    for pasta in (_config() / "agent-memory" / nome, checkout / ".claude" / "agent-memory" / nome, checkout / ".claude" / "agent-memory-local" / nome):
        if pasta.is_dir():
            return pasta
    return None


def _herdr() -> list[dict]:
    """As sessões de agente abertas no herdr. Sem herdr, ou com ele desligado: lista vazia."""
    try:
        r = subprocess.run(["herdr", "agent", "list"], capture_output=True, text=True, timeout=3, check=False)
        return list(json.loads(r.stdout)["result"]["agents"]) if r.returncode == 0 else []
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired):
        return []


def _pastas_conhecidas() -> list[Path]:
    """Onde o Claude Code já trabalhou (o `cwd` da sessão mais recente de cada pasta de `projects/`) e onde o herdr tem sessão."""
    pastas = [Path(s["cwd"]) for s in _herdr() if s.get("cwd")]
    for d in (_config() / "projects").glob("*/"):
        sessoes = sorted(d.glob("*.jsonl"), key=lambda f: f.stat().st_mtime, reverse=True)
        for f in sessoes[:1]:
            try:
                with f.open(encoding="utf-8", errors="replace") as fh:
                    for _, linha in zip(range(40), fh):
                        m = re.search(r'"cwd":\s*("(?:[^"\\]|\\.)*")', linha)
                        if m:
                            pastas.append(Path(json.loads(m.group(1))))
                            break
            except (OSError, ValueError):
                continue
    # pasta temporária do sistema é teste descartável, não projeto do dono: sem isto, cada ensaio em /tmp vira um projeto no painel (medido)
    tmp = {Path(tempfile.gettempdir()).resolve(), Path("/tmp").resolve()}
    return [p for p in pastas if not tmp & {p.resolve(), *p.resolve().parents}]


class Painel:
    """Todos os projetos numa página só. Cada projeto continua dono dos seus cards; o painel só junta, filtra e encaminha."""

    titulo, despacho = "todos os projetos", True

    def __init__(self, pastas: list[Path] | None = None) -> None:
        # shortcut: os projetos são descobertos ao ligar; projeto novo só aparece religando o painel. Redescobrir de tempos em tempos se incomodar.
        self.pasta = _config() / "agent-memory" / "painel"
        self.pasta.mkdir(parents=True, exist_ok=True)
        self.projetos: dict[str, dict] = {}
        limite, vistas = Path.home(), set()
        for pasta in pastas if pastas is not None else _pastas_conhecidas():
            raiz = _raiz_de(pasta, limite) if pasta.is_dir() else None
            raiz = raiz.resolve() if raiz else None  # pasta que é link para outra: o mesmo projeto, não um segundo
            if not raiz or raiz in vistas:
                continue
            vistas.add(raiz)
            quadro, erro_quadro = None, ""  # projeto com agentes e sem quadro local: aparece nos filtros e nas sessões, sem cards
            for checkout in _checkouts(raiz):  # o quadro.json pode viver só numa branch, como os agentes
                try:
                    quadro = Quadro(checkout, criar=False)
                    break
                except (Recusa, OSError, ValueError) as erro:
                    if (checkout / ".claude" / "quadro.json").is_file():  # o arquivo existe e não abriu: isso o dono precisa saber
                        erro_quadro = str(erro)
                    continue
            nome = base = quadro.titulo if quadro else raiz.name
            n = 1
            while nome in self.projetos:
                n += 1
                nome = f"{base} ({n})"
            arquivos = _arquivos_agentes(raiz)
            self.projetos[nome] = {"raiz": raiz, "quadro": quadro, "agentes": list(arquivos), "arquivos": arquivos,
                                   "erro_quadro": "" if quadro else erro_quadro}
        globais = {f.stem: f for f in sorted((_config() / "agents").glob("*.md"))}
        if globais:  # os agentes da pasta do usuário valem em todo projeto: entram como um projeto à parte
            self.projetos[GLOBAIS] = {"raiz": _config(), "quadro": None, "agentes": list(globais), "arquivos": globais}

    def _arq_alinhar(self, projeto: str, agente: str) -> Path:
        return self.pasta / "alinhar" / (hashlib.sha256(f"{projeto}\n{agente}".encode()).hexdigest()[:16] + ".json")

    def alinhamento(self, projeto: str, agente: str) -> dict:
        arq = self._arq_alinhar(projeto, agente)
        try:
            dados = json.loads(arq.read_text(encoding="utf-8"))
            if dados.get("estado") == "rodando" and datetime.now().timestamp() - arq.stat().st_mtime > 2100:  # o painel foi desligado no meio
                return {**dados, "estado": "erro", "resposta": "O alinhamento foi interrompido antes de terminar. Confira o agente e alinhe de novo."}
            return dados
        except (OSError, ValueError):
            return {}

    def alinhar(self, projeto: str, agente: str) -> None:
        """Depois de o dono editar o agente: uma sessão sem ninguém na frente faz a manutenção do kit (guia 09) para a
        guarda e o git ficarem coerentes com o texto. É a única ação do painel que chama o modelo por conta própria."""
        arq = (self.projetos.get(projeto) or {"arquivos": {}})["arquivos"].get(agente)
        kit = Path(__file__).resolve().parent.parent
        if not arq or projeto == GLOBAIS:
            raise Recusa(2, "painel: alinhar vale para agente de projeto")
        if not (kit / "SKILL.md").is_file():
            raise Recusa(3, "painel: alinhar precisa do kit; ligue o painel pelo `scripts/quadro_local.py` da pasta do kit")
        if self.alinhamento(projeto, agente).get("estado") == "rodando":
            raise Recusa(2, "painel: este agente já está sendo alinhado")
        sujos = [f.name for f in (arq, arq.parents[1] / "hooks" / "guarda_config.json")
                 if f.is_file() and _onde(f).startswith("commit") and _git(f.parent, "diff", "--quiet", "HEAD", "--", str(f))[0] == 1]
        if sujos:  # o alinhamento commita só o que ele muda: a edição pendente ficaria de fora do commit, e o dono acharia que entrou
            raise Recusa(5, f"painel: {' e '.join(sujos)} tem alterações sem commit. Faça o commit delas (ou descarte) e alinhe de novo.")
        estado = self._arq_alinhar(projeto, agente)
        agora = lambda: datetime.now().strftime("%Y-%m-%d %H:%M")  # noqa: E731
        _gravar(estado, json.dumps({"estado": "rodando", "quando": agora()}))
        # o Claude Code recusa editar `.claude/` sem ninguém para aprovar, com qualquer permissão (medido): o modelo trabalha em
        # cópias numa pasta à parte e é o painel que leva para o lugar, testa e commita
        proj, copia = arq.parents[2], Path(tempfile.mkdtemp(prefix="alinhar-"))
        alvos = {n: a for n, a in (("guarda_config.json", proj / ".claude" / "hooks" / "guarda_config.json"), (arq.name, arq)) if a.is_file()}
        antes = {n: a.read_text(encoding="utf-8") for n, a in alvos.items()}
        for n, texto in antes.items():
            (copia / n).write_text(texto, encoding="utf-8")
        prompt = (
            f"Você foi acionado pelo painel do kit criar-agente, sem ninguém na frente: não há como perguntar.\n"
            f"Leia {kit}/SKILL.md e {kit}/guias/09-manutencao.md e faça a manutenção dos tipos 'Sincronizar' e 'Ajustar autonomia' "
            f"do agente `{agente}` (arquivo {arq}).\n"
            "O dono acabou de editar esse agente pelo painel: o texto atual do arquivo é a decisão dele. Não mude regra nem frase que ele escreveu.\n"
            f"Você NÃO consegue editar nada dentro de `.claude/` nesta execução: não tente. Trabalhe nas cópias em {copia}:\n"
            + ("  - `guarda_config.json`: a guarda do projeto, inclusive os `casos`, coerente com o texto do agente.\n" if "guarda_config.json" in alvos else "")
            + f"  - `{arq.name}`: só os hooks do frontmatter e a marca do kit (acrescente `| atualizado <data de hoje>`).\n"
            "Edite só essas cópias. Quando você terminar, o painel leva as que mudaram para o lugar, roda o autoteste da guarda e commita; "
            "se o teste falhar, ele desfaz tudo. Não commite nada, não copie arquivo para o projeto, nunca faça push.\n"
            + (f"Para provar a guarda com a sua cópia antes de terminar: `python3 {os.path.abspath(__file__)} _provar {copia / 'guarda_config.json'} {proj}`.\n"
               if "guarda_config.json" in alvos else "Este agente não tem guarda do projeto (`guarda_config.json`): não crie nada; diga isso e sugira o diagnóstico.\n")
            + "Sua resposta final é o que o dono lê no painel: escreva para um gestor. Diga o que você mudou nas cópias, o que provou e o que não deu."
        )
        cmd = [os.environ.get("QUADRO_CLAUDE", "claude"), "-p", prompt, "--model", MODELO_ALINHAR, "--permission-mode", "acceptEdits", "--output-format", "json",
               "--max-budget-usd", f"{TETO_ALINHAR:.2f}", "--add-dir", str(copia), "--allowedTools", "Bash", "Read", "Edit", "Write", "Grep", "Glob"]  # fmt: skip

        def roda() -> None:
            fim = {"estado": "erro", "resposta": "A execução não devolveu resposta.", "custo_usd": 0.0}
            try:
                r = subprocess.run(cmd, cwd=str(proj), capture_output=True, text=True, timeout=1800, check=False, stdin=subprocess.DEVNULL,
                                   env={**os.environ, "KIT_DESPACHO": "1", "PYTHONDONTWRITEBYTECODE": "1"})  # fmt: skip
                try:
                    dados = json.loads(r.stdout[r.stdout.index("{"):])
                except ValueError:
                    raise RuntimeError(f"o Claude Code terminou sem resposta legível (código {r.returncode}): {(r.stderr or r.stdout).strip()[-300:] or 'sem saída'}") from None
                fim = {"estado": "erro", "resposta": str(dados.get("result") or "").strip() or fim["resposta"],
                       "custo_usd": round(float(dados.get("total_cost_usd") or 0), 4)}  # fmt: skip
                if not dados.get("is_error"):  # "feito" é o painel que diz, depois de aplicar e testar: a palavra do modelo não basta
                    ok, nota = _aplicar_alinhamento(proj, alvos, antes, copia, agente)
                    fim.update(estado="feito" if ok else "erro", resposta=f"**{nota}**\n\n{fim['resposta']}")
            except Exception as erro:  # a thread nunca morre calada: o painel ficaria em "rodando" por 35 minutos
                fim["resposta"] = f"Não consegui rodar: {erro}"
            shutil.rmtree(copia, ignore_errors=True)
            _gravar(estado, json.dumps({**fim, "quando": agora()}, ensure_ascii=False))

        import threading

        threading.Thread(target=roda, daemon=True).start()

    def quadro(self, nome: str) -> Quadro:
        q = (self.projetos.get(nome) or {}).get("quadro")
        if not q:
            raise Recusa(2, f"quadro: o projeto [{nome}] não tem quadro local")
        return q

    def quadros(self) -> list[Quadro]:
        return [p["quadro"] for p in self.projetos.values() if p["quadro"]]

    def cards(self, projeto: str = "", agente: str = "") -> list[dict]:
        saida = [{**c, "projeto": nome, "cor": _cor(p, c.get("agente") or "-")} for nome, p in self.projetos.items() if p["quadro"] and projeto in ("", nome) for c in p["quadro"].cards()]
        return sorted((c for c in saida if agente in ("", c.get("agente"))), key=lambda c: c.get("atualizado", ""), reverse=True)

    def agentes(self) -> dict[str, list[str]]:
        """Projeto → agentes que podem receber pedido (só projeto com tarefas pelo quadro)."""
        return {nome: p["quadro"].agentes() for nome, p in sorted(self.projetos.items()) if p["quadro"] and p["quadro"].despacho and p["quadro"].agentes()}


CSS = """
:root{color-scheme:dark;--bg:#000;--gelo:rgba(214,232,255,.045);--gelo2:rgba(214,232,255,.085);--lin:rgba(214,232,255,.11);
--tx:#edf2f9;--mut:rgba(222,233,250,.52);--ac:#3d8bff;--ac2:#62a3ff;
--voce:#ff6b5e;--espera:#f5b44a;--fila:#8b97aa;--fazendo:#6aa6ff;--feito:#4fd69a}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--tx);font:14.5px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;-webkit-font-smoothing:antialiased}
header{position:sticky;top:0;z-index:2;display:flex;align-items:center;gap:12px;flex-wrap:wrap;padding:16px 28px;
background:rgba(0,0,0,.72);backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px);border-bottom:1px solid var(--lin)}
h1{font-size:16px;font-weight:600;margin:0;letter-spacing:-.01em}h1 small{font-weight:400;color:var(--mut);font-size:14px;margin-right:8px}
.estado{margin-left:auto;display:inline-flex;align-items:center;gap:8px;font-size:12.5px;color:var(--mut);
padding:5px 12px;border:1px solid var(--lin);border-radius:99px;background:var(--gelo)}
.estado::before{content:"";width:7px;height:7px;border-radius:50%;background:var(--fila)}
.estado.vivo::before{background:var(--feito);animation:pulso 2.4s infinite}.estado.caido{color:var(--voce)}
.estado.caido::before{background:var(--voce)}
@keyframes pulso{0%{box-shadow:0 0 0 0 rgba(79,214,154,.5)}100%{box-shadow:0 0 0 7px rgba(79,214,154,0)}}
@media (prefers-reduced-motion:reduce){.estado.vivo::before{animation:none}}
main{padding:20px 28px 40px}.antes{padding:20px 28px 0}.antes+main{padding-top:0}
.resumo{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:22px}
.resumo span{font-size:13px;padding:5px 12px;border-radius:99px;background:var(--gelo);border:1px solid var(--lin);color:var(--mut)}
.resumo b{color:var(--tx);font-weight:600;margin-right:5px}
.resumo .r-voce{border-color:color-mix(in srgb,var(--voce) 45%,transparent);color:var(--tx)}.resumo .r-voce b{color:var(--voce)}
.quadro{display:grid;grid-auto-flow:column;grid-auto-columns:minmax(270px,1fr);gap:18px;overflow-x:auto;align-items:start;padding-bottom:6px}
@media (max-width:720px){.quadro{grid-auto-flow:row;grid-auto-columns:auto;gap:26px}header{padding:14px 16px}main{padding:16px 16px 32px}}
.faixa{min-width:0}
.faixa h2{display:flex;align-items:center;gap:9px;font-size:11.5px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;
margin:0 2px 12px;padding-bottom:10px;color:var(--mut);border-bottom:1px solid var(--lin)}
.faixa h2::before{content:"";width:7px;height:7px;border-radius:50%;background:var(--cor)}
.faixa h2 span{margin-left:auto;font-weight:500;letter-spacing:0;color:var(--mut)}
.f-voce{--cor:var(--voce)}.f-espera{--cor:var(--espera)}.f-fila{--cor:var(--fila)}.f-fazendo{--cor:var(--fazendo)}.f-feito{--cor:var(--feito)}
.vazio{border:1px dashed var(--lin);border-radius:14px;color:var(--mut);font-size:13px;text-align:center;padding:22px 8px}
.card{background:linear-gradient(180deg,color-mix(in srgb,var(--cor) 7%,transparent),transparent 70%),var(--gelo);
border:1px solid color-mix(in srgb,var(--cor) 16%,var(--lin));border-radius:14px;padding:14px 16px;margin-bottom:12px;
backdrop-filter:blur(10px);-webkit-backdrop-filter:blur(10px);overflow-wrap:anywhere;transition:border-color .15s,background-color .15s}
.card:hover{border-color:color-mix(in srgb,var(--cor) 34%,var(--lin))}.card:last-child{margin-bottom:0}
.topo{display:flex;align-items:center;gap:8px;font-size:12.5px;color:var(--mut);margin-bottom:8px}
.topo time{margin-left:auto;white-space:nowrap}
.ag{display:inline-flex;align-items:center;gap:7px;font-weight:500;color:var(--mut);min-width:0}
svg.av{display:block;width:74%;height:74%}
.ag i{flex:none;display:grid;place-items:center;width:22px;height:22px;border-radius:50%;font-style:normal;font-size:9.5px;font-weight:650;
color:var(--tx);background:var(--gelo2);border:1px solid var(--lin)}
.card h3{font-size:15.5px;font-weight:600;line-height:1.35;margin:0 0 6px;letter-spacing:-.01em}
.voce{background:color-mix(in srgb,var(--voce) 9%,transparent);border:1px solid color-mix(in srgb,var(--voce) 22%,transparent);
border-radius:10px;padding:9px 11px;margin:10px 0;font-weight:500}
.voce span{display:block;font-size:10.5px;font-weight:650;letter-spacing:.08em;text-transform:uppercase;color:var(--voce);margin-bottom:3px}
.sit{margin:6px 0 0;white-space:pre-wrap;color:rgba(232,240,252,.82)}
.exec{margin-top:10px;font-size:12px;color:var(--mut)}.exec.rodando{color:var(--fazendo)}
.pend{display:inline-block;margin-top:10px;font-size:12.5px;color:var(--espera)}
.nt{margin-top:8px;font-size:12.5px;color:var(--mut);white-space:pre-wrap}.nt-f{display:flex;gap:6px;align-items:center;margin-top:10px}.nt-f input{flex:1;min-width:0;font:inherit;padding:7px 11px;border:1px solid var(--lin);border-radius:10px;background:rgba(0,0,0,.35);color:var(--tx)}
.nt-f input::placeholder{color:var(--mut)}.nt-f input:focus{outline:none;border-color:color-mix(in srgb,var(--ac) 70%,transparent);box-shadow:0 0 0 3px color-mix(in srgb,var(--ac) 20%,transparent)}
.liga{margin:14px 0;padding:12px 14px;border:1px solid var(--lin);border-radius:12px;background:var(--gelo);display:grid;gap:8px;font-size:13px}
.liga-t{display:flex;gap:12px;align-items:center;flex-wrap:wrap}.liga-t span{color:var(--mut);flex:1}.liga .estado{color:var(--feito)}.liga.fora .estado{color:var(--voce)}
.liga ol{margin:0;padding-left:20px;display:grid;gap:4px}.novo-h{display:grid;gap:8px;max-width:560px;margin-top:8px}.novo-h input,.novo-h textarea,.novo-h select{font:inherit}
.perigo{color:var(--voce)}.dias{display:flex;gap:10px;flex-wrap:wrap}.dias label{display:flex;gap:4px;align-items:center}
.agenda{margin-top:26px}.agenda h2{font-size:15px;font-weight:650;margin:0 0 8px}.agenda h2 small{font-weight:400;color:var(--mut);margin-left:8px;font-size:12px}
.agenda ol{margin:0;padding-left:20px;font-size:13px;display:grid;gap:4px}
details{margin-top:12px;border-top:1px solid var(--lin);padding-top:10px}
summary{cursor:pointer;font-size:12.5px;color:var(--mut);font-weight:500;list-style:none;display:flex;align-items:center;gap:6px}
summary::-webkit-details-marker{display:none}summary::before{content:"";flex:none;width:5px;height:5px;margin:0 3px 0 1px;border-right:1.5px solid;border-bottom:1.5px solid;transform:rotate(-45deg);transition:transform .15s}
details[open] summary::before{transform:rotate(45deg)}summary b{color:var(--tx);font-weight:600}summary:hover{color:var(--tx)}
.chat{display:grid;gap:9px;margin-top:12px}.msg{max-width:92%}.msg.dono{justify-self:end}
.quem{font-size:11.5px;color:var(--mut);margin:0 4px 3px}.msg.dono .quem{text-align:right}
.balao{background:var(--gelo);border:1px solid var(--lin);border-radius:4px 13px 13px 13px;padding:8px 11px;font-size:14px}
.msg.dono .balao{background:var(--gelo2);border-color:rgba(214,232,255,.16);border-radius:13px 4px 13px 13px}
form{display:flex;gap:8px;align-items:flex-end;margin-top:12px}
.novo{margin:0 0 22px;border:1px solid var(--lin);border-radius:14px;background:var(--gelo);padding:0 16px;max-width:720px}
.novo summary{padding:12px 0;font-size:13.5px;color:var(--tx)}.novo form{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin:0 0 16px;align-items:end}
.novo label{display:grid;gap:4px;font-size:12px;color:var(--mut);min-width:0}.novo .largo{grid-column:1/-1}.novo .marca{display:flex;align-items:center;gap:7px;grid-column:span 2}
.novo input:not([type=checkbox]),.novo select{width:100%;font:inherit;padding:7px 10px;border:1px solid var(--lin);border-radius:10px;background:rgba(0,0,0,.35);color:var(--tx)}
.novo input:focus,.novo select:focus{outline:none;border-color:color-mix(in srgb,var(--ac) 70%,transparent)}.novo textarea{min-height:90px}
.novo button{grid-column:1/-1;justify-self:start}@media (max-width:720px){.novo form{grid-template-columns:1fr 1fr}}
textarea{flex:1;min-width:0;min-height:36px;max-height:220px;resize:vertical;font:inherit;padding:7px 11px;border:1px solid var(--lin);
border-radius:10px;background:rgba(0,0,0,.35);color:var(--tx);transition:min-height .15s,border-color .15s}
textarea::placeholder{color:var(--mut)}
textarea:focus{min-height:76px;outline:none;border-color:color-mix(in srgb,var(--ac) 70%,transparent);box-shadow:0 0 0 3px color-mix(in srgb,var(--ac) 20%,transparent)}
button{flex:none;font:inherit;font-weight:600;padding:7px 15px;border:0;border-radius:10px;background:#2563eb;color:#fff;cursor:pointer;transition:background-color .15s}
button:hover{background:#1d4ed8}button:focus-visible,summary:focus-visible{outline:2px solid var(--ac2);outline-offset:2px}
.balao>:first-child{margin-top:0}.balao>:last-child{margin-bottom:0}
.balao p,.balao ul,.balao ol,.balao pre,.balao table,.balao blockquote{margin:0 0 8px}
.balao h4{font-size:14.5px;font-weight:650;margin:12px 0 5px}.balao ul,.balao ol{padding-left:20px}.balao li.r{margin-left:18px}.balao li.r2{margin-left:36px}.balao li.r3{margin-left:54px}
.balao code{font:12.5px ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;background:rgba(214,232,255,.09);padding:1px 5px;border-radius:5px}
.balao pre{overflow-x:auto;padding:10px 12px;border-radius:9px;background:rgba(0,0,0,.45);border:1px solid var(--lin)}.balao pre code{background:none;padding:0}
.balao table{display:block;overflow-x:auto;border-collapse:collapse;font-size:13px}.balao th,.balao td{border:1px solid var(--lin);padding:4px 8px;text-align:left}
.balao hr{border:0;border-top:1px solid var(--lin);margin:10px 0}.balao blockquote{border-left:2px solid var(--lin);padding-left:10px;color:var(--mut)}
.balao a{color:var(--ac2)}
.card[data-k]{cursor:pointer}
.abrir,.fechar{background:transparent;color:var(--mut);border:1px solid var(--lin);font-weight:500}
.abrir:hover,.fechar:hover{background:var(--gelo2);color:var(--tx)}.abrir{margin-top:12px;font-size:12.5px;padding:5px 11px}.abrir b{color:var(--tx)}
dialog{width:min(780px,calc(100vw - 24px));height:min(88vh,920px);max-height:none;padding:0;border:1px solid var(--lin);border-radius:16px;
background:#06080c;color:var(--tx);overflow:hidden}
dialog[open]{display:flex;flex-direction:column}dialog::backdrop{background:rgba(0,0,0,.62);backdrop-filter:blur(6px)}
.dh{display:flex;gap:12px;align-items:flex-start;padding:16px 18px;border-bottom:1px solid var(--lin)}.dh>div{flex:1;min-width:0}
.dh h2{font-size:16.5px;font-weight:600;margin:0 0 3px;letter-spacing:-.01em;overflow-wrap:anywhere}.dh .quem{margin:0}.dh .voce{margin:10px 0 0}
#dlg-c{flex:1;overflow-y:auto;margin:0;padding:18px;align-content:start;gap:13px}#dlg-c .msg{max-width:84%;min-width:0}
#dlg-f{margin:0;padding:12px 18px 16px;border-top:1px solid var(--lin)}
[hidden]{display:none!important}
.ops{display:grid;gap:8px;margin-top:12px}.op{display:flex;gap:10px;align-items:flex-start;padding:10px 12px;border:1px solid var(--lin);
border-radius:11px;background:var(--gelo)}label.op:has(input){cursor:pointer}
.op:has(input:checked),.op.esc{border-color:color-mix(in srgb,var(--ac) 55%,transparent);background:color-mix(in srgb,var(--ac) 9%,transparent)}
.op input{flex:none;margin:4px 0 0;accent-color:var(--ac)}.op span{min-width:0}.op b{font-weight:600}
.op small{display:block;color:var(--mut);font-size:13px;margin-top:2px}
.op em{font-style:normal;font-size:10.5px;font-weight:650;letter-spacing:.06em;text-transform:uppercase;color:var(--feito);margin-left:8px;white-space:nowrap}
#dlg-f{flex-wrap:wrap}#dlg-o{flex:0 0 100%;max-height:38vh;overflow-y:auto;overflow-wrap:anywhere;min-width:0}#dlg-o .ops{margin:0 0 4px}#dlg-p{margin-top:10px}
#dlg-a{background:transparent;color:var(--espera);border:1px solid color-mix(in srgb,var(--espera) 55%,transparent)}#dlg-x{flex:0 0 100%}
.msg.aut .balao{border-color:color-mix(in srgb,var(--espera) 60%,transparent)}.msg.aut .quem b{color:var(--espera);font-weight:600}
.pj{padding:1px 8px;border:1px solid var(--lin);border-radius:99px;font-size:11.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.proj{margin-bottom:28px}.proj h2,.agente h2{font-size:17px;font-weight:600;margin:0 0 12px;letter-spacing:-.01em}
.proj h2 small{display:block;font-weight:400;font-size:12px;color:var(--mut);margin-top:2px;overflow-wrap:anywhere}
.ags{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:12px}
.agc{display:block;text-align:left;font-weight:400;background:var(--gelo);border:1px solid var(--lin);border-radius:14px;padding:14px 16px;color:var(--tx)}
.agc:hover{background:var(--gelo2);border-color:color-mix(in srgb,var(--ac) 45%,var(--lin))}.agc b{display:block;font-size:15px;font-weight:600;margin-bottom:5px}
.agc span{display:-webkit-box;-webkit-line-clamp:4;-webkit-box-orient:vertical;overflow:hidden;color:var(--mut);font-size:13.5px}
.voltar{background:transparent;color:var(--mut);border:1px solid var(--lin);font-weight:500;font-size:12.5px;padding:5px 11px;margin-bottom:14px}
.voltar:hover{background:var(--gelo2);color:var(--tx)}.agente h2{font-size:20px;margin-bottom:6px}.desc{margin:0 0 12px;color:var(--mut);max-width:900px}
.fichas{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:22px}.fichas span{font-size:12.5px;padding:4px 11px;border-radius:99px;background:var(--gelo);border:1px solid var(--lin);overflow-wrap:anywhere}
.fichas b{color:var(--mut);font-weight:500;margin-right:6px}
.duas{display:grid;grid-template-columns:220px minmax(0,1fr);gap:24px;align-items:start}.duas nav{display:grid;gap:2px;position:sticky;top:76px}
.duas nav button{text-align:left;background:transparent;color:var(--mut);font-weight:500;font-size:13.5px;padding:7px 12px;border-radius:9px}
.duas nav button:hover{background:var(--gelo);color:var(--tx)}.duas nav button.ativa{background:var(--gelo2);color:var(--tx)}
.sec h3{font-size:15.5px;font-weight:600;margin:0 0 12px}.sec .balao{border-radius:13px;padding:14px 16px;max-width:900px}.sec details{margin:0 0 10px;border:0;padding:0}
.sec details .balao{margin-top:8px}.onde{font:12px ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;color:var(--mut);margin:0 0 12px;overflow-wrap:anywhere}
@media (max-width:720px){.duas{grid-template-columns:1fr}.duas nav{position:static;grid-auto-flow:column;overflow-x:auto}}
.editar{float:right;background:transparent;color:var(--mut);border:1px solid var(--lin);font-weight:500;font-size:12.5px;padding:4px 12px;margin:0 0 8px 12px}
.editar:hover{background:var(--gelo2);color:var(--tx)}.sec h3{display:inline-block}.sec>.balao,.sec>details,.sec>.onde,.sec>.vazio{clear:both}
.alinhar{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin:0 0 22px;padding:12px 14px;border:1px solid var(--lin);border-radius:12px;background:var(--gelo)}
.alinhar small{color:var(--mut);font-size:12.5px}.alinhar details{flex:0 0 100%;margin:0;border:0;padding:0}.alinhar .exec{margin:0;font-size:13.5px}
#ed form{flex:1;display:flex;flex-direction:column;gap:10px;margin:0;padding:14px 18px 16px;min-height:0;align-items:stretch}
#ed textarea{flex:1;max-height:none;resize:none;font:13px/1.5 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}#ed textarea:focus{min-height:36px}
#ed-d{flex:1;overflow:auto;margin:0;padding:12px;border:1px solid var(--lin);border-radius:10px;background:rgba(0,0,0,.45);font:12.5px/1.5 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;white-space:pre-wrap}
#ed-d .mais{color:var(--feito)}#ed-d .menos{color:var(--voce)}#ed-d .trecho{color:var(--mut)}
#ed-o{font-size:13px;color:var(--espera)}#ed .botoes{display:flex;gap:8px;justify-content:flex-end;flex-wrap:wrap}
.rel{background:var(--gelo);border:1px solid var(--lin);border-radius:14px;padding:14px 16px;margin:0 0 12px;max-width:980px;clear:both}
.rel h3{display:flex;align-items:center;gap:10px;font-size:15px;font-weight:600;margin:0 0 10px}.rel h3 span{font-size:12px;font-weight:500;color:var(--feito);padding:2px 9px;border:1px solid var(--lin);border-radius:99px}
.rel.velho h3 span{color:var(--espera)}.rel.velho h3:only-child{margin:0}.rel .balao{background:transparent;border:0;padding:0}
.elo{display:inline;background:transparent;color:var(--ac2);font-weight:500;padding:0;border-radius:4px;text-decoration:underline;text-underline-offset:2px}.elo:hover{background:transparent;color:var(--tx)}
.esperam{max-width:980px;clear:both}.esperam ul{margin:0;padding-left:18px}.esperam small{display:block;color:var(--mut);font-weight:400}
.pn{--bg:#05070b;--gelo:rgba(206,228,255,.05);--gelo2:rgba(206,228,255,.1);--lin:rgba(206,228,255,.12);--mut:rgba(214,228,248,.64);
display:grid;grid-template-columns:288px minmax(0,1fr);min-height:100vh;font-variant-numeric:tabular-nums;caret-color:var(--ac2);
background:radial-gradient(1100px 620px at 8% -12%,rgba(86,150,255,.13),transparent 62%),radial-gradient(900px 520px at 104% 4%,rgba(110,214,255,.06),transparent 58%),var(--bg) fixed}
.pn ::selection{background:rgba(98,163,255,.34);color:#fff}.pn *{scrollbar-width:thin;scrollbar-color:rgba(206,228,255,.2) transparent}
.pn button:focus-visible,.pn summary:focus-visible,.pn textarea:focus-visible,.pn select:focus-visible,.pn input:focus-visible{outline:2px solid var(--ac2);outline-offset:2px}
.pn aside{position:sticky;top:0;height:100vh;display:flex;flex-direction:column;border-right:1px solid var(--lin);background:rgba(206,228,255,.028);
backdrop-filter:blur(18px) saturate(1.25);-webkit-backdrop-filter:blur(18px) saturate(1.25)}
#lado{flex:1;overflow-y:auto;padding:20px 10px}.pe{padding:12px 20px;border-top:1px solid var(--lin)}
.pn .estado{margin:0;padding:0;border:0;background:none;font-size:12.5px}
.rot{font-size:12px;font-weight:600;color:var(--mut);padding:0 10px;margin:0 0 8px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.rot.seg{margin-top:26px;padding-top:20px;border-top:1px solid var(--lin);color:var(--tx);font-size:18px;font-weight:700;letter-spacing:-.01em}
.it{display:flex;align-items:center;gap:10px;width:100%;text-align:left;background:transparent;color:var(--mut);font-weight:450;font-size:13.5px;padding:7px 10px;
border:1px solid transparent;border-radius:9px;transition:background-color .16s cubic-bezier(.16,1,.3,1),color .16s cubic-bezier(.16,1,.3,1)}
.it:hover{background:var(--gelo);color:var(--tx)}.it.sel{background:transparent;color:var(--gl);font-weight:600}
/* Barra lateral: doca de orbes e cartão do projeto aberto, na cor dele.
   Anel de cor do cartão: ideia de
   From Uiverse.io by Cksunandh - https://uiverse.io/Cksunandh/loud-crab-37
   MIT License, Copyright (c) Cksunandh (Sunandh ck)
   Deslizante dos agentes:
   From Uiverse.io by Smit-Prajapati - https://uiverse.io/Smit-Prajapati/quick-panther-98
   MIT License, Copyright (c) Smit-Prajapati (Smit Prajapati)
   Adaptado: um só deslizante, que vai até o agente escolhido e pega a cor dele. */
@property --p{syntax:'<color>';inherits:true;initial-value:#6fa8e8}
@property --g{syntax:'<color>';inherits:true;initial-value:#6fa8e8}
@property --giro{syntax:'<angle>';inherits:false;initial-value:0deg}
.pn aside{--p:#6fa8e8;--g:#6fa8e8;--fraco:rgba(222,233,250,.58);overflow:hidden;transition:--p .7s ease,--g .5s ease}
.pn aside::before{content:"";position:absolute;inset:0;pointer-events:none;background:radial-gradient(90% 34% at 0 0,color-mix(in srgb,var(--p) 14%,transparent),transparent 70%)}
#lado{position:relative;padding:20px 14px;isolation:isolate}
#lado .rot{display:flex;align-items:center;gap:10px;margin:0 2px 10px;padding:0;font-size:10.5px;font-weight:650;letter-spacing:.14em;text-transform:uppercase;color:var(--fraco);opacity:1}
#lado .rot::after{content:"";flex:1;height:1px;background:var(--lin)}
#lado b{flex:none;min-width:20px;text-align:center;font-weight:650;font-size:11.5px;color:#0b0d12;background:var(--voce);border-radius:99px;padding:1px 6px;box-shadow:0 0 10px rgba(255,107,94,.5)}
.pjs{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:4px;margin-bottom:4px}
.prj{position:relative;display:flex;flex-direction:column;align-items:center;gap:6px;padding:10px 2px 8px;background:none;border:0;border-radius:12px;color:var(--mut);font-size:11px;font-weight:500;text-align:center;transition:all .25s}
.prj span{width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.prj b{position:absolute;top:4px;right:6px}
.prj i,.ln i{flex:none;display:grid;place-items:center;width:42px;height:42px;border-radius:50%;font-style:normal;font-size:16px;font-weight:700;color:var(--c);
background:color-mix(in srgb,var(--c) 16%,transparent);border:1px solid color-mix(in srgb,var(--c) 35%,transparent);transition:all .3s}
.prj:hover{background:none;color:var(--tx);transform:translateY(-3px)}.prj:hover i{box-shadow:0 0 18px -4px var(--c)}
.prj.sel{color:var(--c)}.prj.sel i{background:var(--c);color:#0b0d12;transform:scale(1.08);box-shadow:0 0 0 3px #05070b,0 0 0 4px var(--c),0 0 22px -2px var(--c)}
.prj.mais i{border-style:dashed;border-color:var(--fraco);color:var(--mut);background:none;font-size:13px}.prj.mais.ab i{border-style:solid;border-color:var(--tx);color:var(--tx)}
.gaveta{position:absolute;z-index:3;left:14px;right:14px;top:128px;padding:10px;border:1px solid rgba(214,232,255,.16);border-radius:16px;background:rgba(8,10,15,.97);box-shadow:0 24px 60px -10px #000}
.gaveta input{width:100%;font:inherit;color:var(--tx);padding:8px 12px;margin-bottom:8px;border:1px solid var(--lin);border-radius:10px;background:rgba(0,0,0,.4)}
.gaveta .rol{display:grid;gap:4px;max-height:min(330px,50vh);overflow-y:auto}
.ln{display:flex;align-items:center;gap:10px;width:100%;padding:6px 8px;background:none;border:0;border-radius:9px;color:var(--mut);font-size:13.5px;font-weight:500;text-align:left}
.ln:hover{background:var(--gelo2);color:var(--tx)}.ln span{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ln i{width:22px;height:22px;font-size:11px}.ln.sel{color:var(--c);font-weight:650}
.cartao{position:relative;--mx:-300px;--my:-300px;margin-top:16px;padding:18px 12px 10px;border-radius:20px;background:rgba(9,11,16,.85)}
.cartao::after{content:"";position:absolute;inset:0;padding:1px;border-radius:inherit;pointer-events:none;
background:radial-gradient(220px circle at var(--mx) var(--my),color-mix(in srgb,var(--p) 55%,transparent),transparent 70%),rgba(214,232,255,.1);
-webkit-mask:linear-gradient(#000 0 0) content-box exclude,linear-gradient(#000 0 0);mask:linear-gradient(#000 0 0) content-box exclude,linear-gradient(#000 0 0)}
/* o holofote segue o mouse, fraco: é luz de fundo, não pode competir com o texto */
.fundo{position:absolute;inset:0;border-radius:inherit;pointer-events:none;
background:radial-gradient(240px circle at var(--mx) var(--my),color-mix(in srgb,var(--p) 9%,transparent),transparent 70%),linear-gradient(180deg,color-mix(in srgb,var(--p) 10%,transparent),transparent 38%)}
.pcab{position:relative;display:flex;align-items:center;gap:12px;padding:0 6px 16px}.pcab>div:last-child{min-width:0}
#lado .rot.seg{display:block;margin:0;padding:0;border:0;font-size:17px;font-weight:750;letter-spacing:-.02em;line-height:1.15;text-transform:none;white-space:normal;overflow-wrap:anywhere;
color:color-mix(in srgb,var(--p) 55%,#fff)}#lado .rot.seg::after{content:none}
.pfic{display:flex;flex-wrap:wrap;gap:6px;margin-top:7px}.pfic i{font-style:normal;font-size:11px;color:var(--mut);padding:1px 8px;border:1px solid var(--lin);border-radius:99px;white-space:nowrap}
.orbe{position:relative;flex:none;display:grid;place-items:center;width:48px;height:48px;border-radius:50%;font-size:20px;font-weight:800;color:color-mix(in srgb,var(--p) 60%,#fff);
background:radial-gradient(circle at 30% 25%,color-mix(in srgb,var(--p) 34%,#0a0c11),#0a0c11 70%)}
.orbe::before{content:"";position:absolute;inset:-3px;border-radius:50%;padding:2px;animation:gira 5s linear infinite;
background:conic-gradient(from var(--giro),var(--p),transparent 35%,transparent 60%,color-mix(in srgb,var(--p) 60%,#fff));
-webkit-mask:linear-gradient(#000 0 0) content-box exclude,linear-gradient(#000 0 0);mask:linear-gradient(#000 0 0) content-box exclude,linear-gradient(#000 0 0)}
.orbe::after{content:"";position:absolute;inset:-8px;z-index:-1;border-radius:50%;background:var(--p);filter:blur(16px);opacity:.3}
@keyframes gira{to{--giro:360deg}}
.abas{position:relative;display:grid;grid-template-columns:repeat(3,1fr);padding:4px;margin-bottom:18px;border:1px solid var(--lin);border-radius:14px;background:rgba(0,0,0,.4)}
.pil{position:absolute;top:4px;bottom:4px;left:4px;width:calc((100% - 8px)/3);border-radius:10px;background:color-mix(in srgb,var(--p) 88%,#fff);box-shadow:0 6px 20px -6px var(--p);
transition:transform .45s cubic-bezier(.34,1.4,.64,1)}
#lado .tab{position:relative;flex-direction:column;gap:4px;padding:9px 4px;border:0;border-radius:10px;font-size:12px;font-weight:600;text-align:center;color:var(--mut);background:none;transition:color .3s}
#lado .tab span{flex:none}#lado .tab:hover{color:var(--tx)}#lado .tab.sel{color:#0b0d12;font-weight:700}#lado .tab b{position:absolute;top:3px;right:6px}
#lado svg{flex:none;width:16px;height:16px;stroke:currentColor;fill:none;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}
.lista{position:relative}.lista .nada{padding:6px 10px;color:var(--fraco);font-size:13px}
.gl{position:absolute;left:-6px;right:0;top:0;border-radius:10px;pointer-events:none;background:linear-gradient(90deg,color-mix(in srgb,var(--g) 18%,transparent),transparent 80%);
transition:transform .5s cubic-bezier(.37,1.95,.66,.56),height .3s,opacity .3s}
.gl::before{content:"";position:absolute;left:0;top:18%;bottom:18%;width:2px;border-radius:2px;background:var(--g);box-shadow:0 0 14px 2px var(--g)}
#lado .sub{position:relative;padding:6px 10px;border:0;border-radius:10px;font-size:13px;font-weight:450;background:none;transition:color .25s,transform .25s}
#lado .sub:hover{color:var(--tx);transform:translateX(2px)}#lado .sub.sel{color:var(--tx);font-weight:600}
#lado .sub i{display:grid;place-items:center;width:20px;height:20px;border:0;border-radius:6px;font-style:normal;font-size:10.5px;font-weight:700;background:color-mix(in srgb,var(--c) 16%,transparent);color:var(--c);transition:all .3s}
#lado .sub.sel i{background:var(--c);color:#0b0d12;box-shadow:0 0 12px -2px var(--c)}
.sub s{flex:none;width:6px;height:6px;border-radius:50%;background:var(--feito);box-shadow:0 0 8px var(--feito)}.sub s.n{background:transparent;box-shadow:none;border:1px solid var(--fraco)}
.it i{flex:none;width:7px;height:7px;border-radius:50%;border:1.5px solid rgba(206,228,255,.38)}.it i.q{border-color:var(--voce);background:var(--voce)}
.it span{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.it b{flex:none;min-width:20px;text-align:center;font-weight:600;font-size:11.5px;color:#0b0d12;background:var(--voce);border-radius:99px;padding:1px 6px}
.it.sub{padding:5px 10px 5px 30px;font-size:13px}
.col{min-width:0}.pn main{padding:34px 40px 56px;max-width:1560px}.pn .antes{padding:34px 40px 0}.pn .antes:not([hidden])+main{padding-top:20px}.pn .lproj{display:none}
.pg{font-size:22px;font-weight:650;letter-spacing:-.02em;margin:0 0 26px;text-wrap:balance}
.tit{font-size:14.5px;font-weight:600;margin:34px 0 12px}.pg+.proj .tit:first-of-type,.proj>.calmo+.tit{margin-top:26px}.calmo{color:var(--mut);margin:0}
.pn .card,.pn .rel,.pn .novo,.pn .alinhar,.pn .agc,.pn .sec>.balao,.pn .sec details>.balao{background:var(--gelo);border:1px solid var(--lin);border-radius:14px;
backdrop-filter:blur(14px) saturate(1.2);-webkit-backdrop-filter:blur(14px) saturate(1.2);box-shadow:inset 0 1px 0 rgba(255,255,255,.05),0 10px 30px -18px rgba(0,0,0,.8)}
.pn .card:hover,.pn .agc:hover{background:var(--gelo2);border-color:rgba(206,228,255,.24)}.pn .pj,.pn .resumo,.pn .proj>h2{display:none}
.pn .voce{background:none;border:0;padding:0;margin:8px 0;font-weight:500}.pn .voce span{display:inline;font-size:inherit;font-weight:600;letter-spacing:0;text-transform:none;margin:0}
.pn .voce span::after{content:": "}.pn .faixa h2{font-size:12.5px;letter-spacing:.01em;text-transform:none;color:var(--tx)}
.pn .proj{max-width:none;margin:0}.pn .proj>.editar{float:right;margin-top:-64px}
.esperam{list-style:none;margin:0;padding:0;display:grid;gap:10px;grid-template-columns:repeat(auto-fill,minmax(min(100%,440px),1fr))}
.esperam li{display:grid;gap:2px;padding:12px 16px;border:1px solid color-mix(in srgb,var(--voce) 34%,var(--lin));border-radius:12px;background:color-mix(in srgb,var(--voce) 7%,transparent)}
.esperam small{color:var(--mut);font-size:13px}.voce,.esperam>*,.esperam small{overflow-wrap:anywhere;min-width:0}.esperam .elo{overflow-wrap:anywhere;min-width:0;justify-self:start;text-align:left;font-weight:600;font-size:15px;color:var(--tx);text-decoration-color:rgba(206,228,255,.35)}
.filtros{display:flex;flex-wrap:wrap;gap:14px;margin:-8px 0 22px}
.filtros label{display:flex;align-items:center;gap:8px;font-size:12.5px;color:var(--fraco)}
.filtros select{font:inherit;padding:6px 10px;border:1px solid var(--lin);border-radius:10px;background:var(--gelo);color:var(--tx)}
.rels{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,440px),1fr));gap:14px;align-items:start;margin-bottom:14px}
.pn .rel{max-width:none;padding:18px 20px;margin:0}
.rel h3 i{display:grid;place-items:center;width:28px;height:28px;border-radius:8px;background:var(--gelo2);font-style:normal;font-size:13px;font-weight:700;color:var(--ac2)}
.pn .rel h3{font-size:17px;padding-bottom:12px;border-bottom:1px solid var(--lin)}.pn .rel h3 span{margin-left:auto}
.pn .rel .balao h4{font-size:11.5px;font-weight:650;text-transform:uppercase;letter-spacing:.07em;color:var(--mut);margin:16px 0 6px}
.pn .rel .balao ul{padding-left:18px}.pn .rel .balao li{margin-top:3px;margin-bottom:3px}.pn .rel .balao{background:none;border:0;padding:0;box-shadow:none}
.pn .rel h3{margin-bottom:12px}.pn .rel h3 span{border:0;padding:0;font-size:12.5px}.pn .rel .balao h4{margin-top:18px}
.pn .ags{grid-template-columns:minmax(0,1fr);gap:8px;max-width:980px}
.toast{position:fixed;left:50%;bottom:26px;transform:translateX(-50%);z-index:9;max-width:min(580px,92vw);padding:11px 18px;border-radius:12px;
background:#10141c;border:1px solid var(--lin);box-shadow:0 18px 50px -10px #000;font-size:13.5px;color:var(--tx)}.toast.ruim{border-color:var(--voce)}
dialog .toast{top:14px;bottom:auto}
#dlg-h{margin:0;padding:8px 18px;font-size:12.5px;color:var(--mut);border-top:1px solid var(--lin)}
.antigas{justify-self:center;font-size:12px;color:var(--mut);padding:4px 12px;border:1px dashed var(--lin);border-radius:99px}
.balao{overflow-wrap:anywhere}ol>li.b{list-style:disc}
body:has(#dlg) .card .sit{display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:14;overflow:hidden}
.quadro{grid-auto-columns:minmax(165px,1fr)}
.gaveta .rol{grid-template-columns:minmax(0,1fr)}.gaveta .nada{padding:10px;color:var(--fraco);font-size:13px}
@media (max-width:720px){#lado .lista,#lado .cartao>.rot{display:none}#lado .abas{margin-bottom:6px}#dlg-f textarea{flex:1 1 100%}}
.alerta{margin:0 0 24px;padding:14px 18px;border:1px solid color-mix(in srgb,var(--voce) 55%,transparent);border-radius:14px;background:color-mix(in srgb,var(--voce) 9%,transparent);max-width:980px;overflow-wrap:anywhere}
.alerta b{display:block;color:var(--voce);margin-bottom:4px}
.pn .ags{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,340px),1fr));gap:14px;max-width:none}
.pn .agc{display:flex;flex-direction:column;gap:10px;padding:18px 20px;min-height:100%}
.agc .agt{display:flex;align-items:center;gap:10px;overflow:visible}.agc .agt b{margin:0;font-size:16.5px;color:var(--tx)}
.agt i,.cab>i{display:grid;place-items:center;flex:none;width:30px;height:30px;border-radius:9px;background:var(--gelo2);font-style:normal;font-size:13.5px;font-weight:700;color:var(--ac2)}
/* Halo: anel fino e brilho baixo por trás, na cor do agente. Ideia do contorno:
   From Uiverse.io by Cksunandh - https://uiverse.io/Cksunandh/loud-crab-37
   MIT License, Copyright (c) Cksunandh (Sunandh ck)
   Adaptado: uma cor por card, menos brilho e menos expansão. */
/* o brilho fica atrás do card: cada grupo de cards isola a sua pilha, senão ele some atrás do fundo da página */
.pn .ags,.pn .rels,.pn .esperam,.pn .faixa,.pn .agora,.pn .agente,.pn .sec{isolation:isolate}
.pn .agc,.pn .rel,.pn .esperam li,.pn .card,.pn .tile,.pn section.topo,.pn .sec>.balao{position:relative;border-color:transparent;background:rgba(10,12,17,.86);backdrop-filter:none;-webkit-backdrop-filter:none;box-shadow:none}
.pn .agc:hover,.pn .card:hover{border-color:transparent;background:rgba(10,12,17,.86)}
.pn .agc::before,.pn .agc::after,.pn .rel::before,.pn .rel::after,.pn .esperam li::before,.pn .esperam li::after,.pn .card::before,.pn .card::after,.pn .tile::before,.pn .tile::after,.pn section.topo::before,.pn section.topo::after,.pn .sec>.balao::before,.pn .sec>.balao::after{content:"";position:absolute;border-radius:inherit;pointer-events:none;transition:opacity .3s}
.pn .agc::after,.pn .rel::after,.pn .esperam li::after,.pn .card::after,.pn .tile::after,.pn section.topo::after,.pn .sec>.balao::after{inset:-1px;padding:1px;opacity:.5;
background:radial-gradient(circle at 0 0,var(--c,var(--ac2)),transparent 55%),radial-gradient(circle at 100% 100%,color-mix(in srgb,var(--c,var(--ac2)) 60%,#000),transparent 55%),rgba(214,232,255,.08);
-webkit-mask:linear-gradient(#000 0 0) content-box exclude,linear-gradient(#000 0 0);mask:linear-gradient(#000 0 0) content-box exclude,linear-gradient(#000 0 0)}
.pn .agc::before,.pn .rel::before,.pn .esperam li::before,.pn .card::before,.pn .tile::before,.pn section.topo::before,.pn .sec>.balao::before{inset:-3px;z-index:-1;opacity:.13;filter:blur(14px);
background:radial-gradient(circle at 0 0,var(--c,var(--ac2)),transparent 60%),radial-gradient(circle at 100% 100%,var(--c,var(--ac2)),transparent 60%)}
.pn .agc:hover::after,.pn .rel:hover::after,.pn .esperam li:hover::after,.pn .card:hover::after,.pn .tile:hover::after,.pn section.topo:hover::after,.pn .sec>.balao:hover::after{opacity:.95}.pn .agc:hover::before,.pn .rel:hover::before,.pn .esperam li:hover::before,.pn .card:hover::before,.pn .tile:hover::before,.pn section.topo:hover::before,.pn .sec>.balao:hover::before{opacity:.3}
.pn .agc::before{animation:halo 4s ease-in-out alternate infinite}
.pn .agc .agt i,.pn .rel h3 i,.pn section.topo .cab>i{background:color-mix(in srgb,var(--c,var(--ac2)) 16%,transparent);color:var(--c,var(--ac2))}
.pn .card[style] .ag i{background:color-mix(in srgb,var(--c) 18%,transparent);color:var(--c);border-color:transparent}
@keyframes halo{to{filter:blur(18px);transform:scale(1.015)}}
@media (prefers-reduced-motion:reduce){.pn .agc::before{animation:none}}
.pn .agc .agd{-webkit-line-clamp:3;flex:1}.pn .agc small{color:var(--mut);font-size:12px;padding-top:10px;border-top:1px solid var(--lin)}
.cab{display:flex;gap:14px;align-items:flex-start;margin:0 0 18px}.cab>i{width:44px;height:44px;border-radius:12px;font-size:19px;margin-top:2px}
.cab h2{margin:0 0 6px}.cab .fichas{margin:0}
.pn section.topo{background:var(--gelo);border:1px solid var(--lin);border-radius:16px;padding:22px 24px;margin:0 0 18px;display:grid;grid-template-columns:minmax(0,1fr) auto;gap:18px 28px;align-items:start}
.pn section.topo .cab{margin:0}.pn section.topo h2{color:var(--tx)}.pn section.topo .desc{max-width:none;margin-bottom:14px}
.acoes{display:grid;gap:6px;justify-items:end;max-width:260px;text-align:right}.acoes small{color:var(--mut);font-size:12px}.acoes details{justify-self:stretch;text-align:left;margin:0;border:0;padding:0}
.pn #alinhar{background:var(--gelo2);color:var(--tx);border:1px solid var(--lin);font-weight:600;padding:9px 16px;border-radius:10px}.pn #alinhar:hover{border-color:var(--ac)}
@media (max-width:900px){.pn section.topo{grid-template-columns:minmax(0,1fr)}.acoes{justify-items:start;text-align:left;max-width:none}}
.agora{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,220px),1fr));gap:12px;margin:0 0 30px}
.tile{background:var(--gelo);border:1px solid var(--lin);border-radius:14px;padding:14px 16px;display:grid;gap:4px;align-content:start;min-width:0}
.tile small{font-size:11.5px;font-weight:650;text-transform:uppercase;letter-spacing:.07em;color:var(--mut)}.tile>b{font-size:17px;font-weight:650;color:var(--feito)}
.tile.velho>b{color:var(--espera)}.tile.pede{border-color:color-mix(in srgb,var(--voce) 40%,var(--lin));background:color-mix(in srgb,var(--voce) 7%,transparent)}.tile.pede>b{color:var(--voce)}
.tile ul{margin:4px 0 0;padding:0;list-style:none;display:grid;gap:3px;font-size:13px;color:var(--mut)}.tile li{overflow:hidden;text-overflow:ellipsis;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}
.tile .elo{text-align:left;font-size:13px}
.duas nav .grp{font-size:11px;font-weight:650;text-transform:uppercase;letter-spacing:.08em;color:var(--mut);margin:16px 12px 6px}.duas nav .grp:first-child{margin-top:0}
/* From Uiverse.io by Cksunandh - https://uiverse.io/Cksunandh/loud-crab-37
   MIT License, Copyright (c) Cksunandh (Sunandh ck)
   Adaptado e mais sutil: fundo que respira, borda fina nas quatro cores e brilho fraco, nos botões de ação do painel. */
.pn #alinhar,.pn .editar,.pn .voltar{position:relative;border-color:transparent!important;
background:linear-gradient(135deg,#1e1e24 10%,#050505 60%)!important;background-size:200% 200%!important;animation:m2-fundo 5s ease-in-out infinite}
.pn #alinhar::before,.pn #alinhar::after,.pn .editar::before,.pn .editar::after,.pn .voltar::after{
--size:2px;content:"";position:absolute;top:calc(var(--size)/-2);left:calc(var(--size)/-2);width:calc(100% + var(--size));height:calc(100% + var(--size));border-radius:inherit;pointer-events:none;
background:radial-gradient(circle at 0 0,hsl(27deg 93% 60%),transparent),radial-gradient(circle at 100% 0,#00a6ff,transparent),radial-gradient(circle at 0 100%,#ff0056,transparent),radial-gradient(circle at 100% 100%,#6500ff,transparent)}
.pn #alinhar::after,.pn .editar::after,.pn .voltar::after{z-index:-1;opacity:.55}
.pn #alinhar::before,.pn .editar::before{--size:6px;z-index:-2;opacity:.22;filter:blur(8px);animation:m2-brilho 3s ease-in-out alternate infinite}
.pn #alinhar:hover::after,.pn .editar:hover::after,.pn .voltar:hover::after{opacity:.9}
.pn #alinhar:hover::before,.pn .editar:hover::before{opacity:.4}
@keyframes m2-brilho{to{filter:blur(11px);transform:scale(1.04)}}
@keyframes m2-fundo{0%{background-position:0% 50%}50%{background-position:100% 50%}100%{background-position:0% 50%}}
@media (prefers-reduced-motion:reduce){.pn #alinhar,.pn .editar,.pn .voltar,.pn #alinhar::before,.pn .editar::before{animation:none}}
.pn .voltar{display:inline-flex;align-items:center;gap:8px;border-radius:9px;margin-bottom:20px}
.pn .voltar::before{content:"";width:6px;height:6px;border-left:1.5px solid;border-bottom:1.5px solid;transform:rotate(45deg)}
.pn .agente h2{font-size:22px;font-weight:650;letter-spacing:-.02em}.pn .desc{max-width:76ch;margin-bottom:16px}
.pn .fichas{gap:6px 22px;margin-bottom:24px}.pn .fichas span{padding:0;border:0;background:none;border-radius:0;font-size:13px}
.pn .alinhar{padding:12px 16px;margin-bottom:30px;width:fit-content;max-width:100%}.pn #alinhar{background:transparent;color:var(--tx);border:1px solid var(--lin);font-weight:500}.pn #alinhar:hover{background:var(--gelo2)}
.pn .duas{grid-template-columns:230px minmax(0,1fr);gap:32px}.pn .duas nav button{border-radius:9px}.pn .sec .balao{max-width:none;padding:22px 26px}
.pn .sec h3{font-size:16px;margin-bottom:14px}.pn .editar{border-radius:9px}.pn .sec details>.editar{float:none;display:block;margin:0 0 10px auto}
.pn dialog{background:rgba(8,12,18,.86);backdrop-filter:blur(26px) saturate(1.3);-webkit-backdrop-filter:blur(26px) saturate(1.3);box-shadow:0 30px 80px -20px rgba(0,0,0,.85),inset 0 1px 0 rgba(255,255,255,.06)}
.pn dialog[open]{animation:entra .22s cubic-bezier(.16,1,.3,1)}@keyframes entra{from{opacity:0;transform:translateY(8px) scale(.985)}}
@media (prefers-reduced-motion:reduce){.pn dialog[open]{animation:none}.it,.prj,.prj i,.pil,.gl,.pn aside{transition:none}.orbe::before{animation:none}}
@media (max-width:720px){.pn{grid-template-columns:minmax(0,1fr)}.pn aside{position:static;height:auto}.pn main,.pn .antes{padding-left:16px;padding-right:16px}.pn .proj>.editar{float:none;margin:0 0 16px}}
@media (max-width:720px){.pn .duas{grid-template-columns:minmax(0,1fr);gap:18px}.pn .duas nav{position:static;display:flex;flex-wrap:wrap;gap:4px}.pn .duas nav .grp{flex:0 0 100%;margin:10px 4px 2px}.pn section.topo .fichas span{overflow-wrap:anywhere}.pn aside{overflow:visible}.gaveta{position:static;margin:0 0 12px}}
.chave{margin-top:10px;font:11px ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;color:rgba(222,233,250,.55)}
"""

FAIXAS = dict(zip(COLUNAS, ("voce", "espera", "fila", "fazendo", "feito")))


def _quando(texto: str) -> str:
    """`2026-11-29 10:34` → `há 5 min`: o gerente quer saber há quanto tempo, não o horário."""
    try:
        d = datetime.strptime(texto, "%Y-%m-%d %H:%M")
    except (ValueError, TypeError):
        return texto or ""
    m = int((datetime.now() - d).total_seconds() // 60)
    if m < 1:
        return "agora"
    if m < 60:
        return f"há {m} min"
    if m < 60 * 24:
        return f"há {m // 60} h"
    return "ontem" if m < 60 * 48 else d.strftime("%d/%m")


def _md_linha(s: str) -> str:
    partes = html.escape(s).split("`")
    if len(partes) % 2 == 0:  # crase sem par: não é código
        partes = ["`".join(partes)]
    for i, t in enumerate(partes):
        if i % 2:
            partes[i] = f"<code>{t}</code>"
            continue
        t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
        t = re.sub(r"(?<![\w*])\*(?=\S)([^*]+?)(?<=\S)\*(?![\w*])", r"<i>\1</i>", t)
        partes[i] = re.sub(r"\[([^\]]+)\]\((https?://[^\s)]+)\)", r'<a href="\2" target="_blank" rel="noopener noreferrer">\1</a>', t)
    return "".join(partes)


def _md(texto: str) -> str:
    """Markdown mínimo das respostas dos agentes. Seguro: todo texto é escapado antes; as únicas tags que saem são as geradas aqui."""
    saida, par, lista, linhas, i = [], [], "", texto.replace("\r", "").split("\n"), 0

    def fecha() -> None:
        nonlocal lista
        if par:
            saida.append("<p>" + "<br>".join(par) + "</p>")
            par.clear()
        if lista:
            saida.append(f"</{lista}>")
            lista = ""

    while i < len(linhas):
        bruta = linhas[i]
        l, i = bruta.strip(), i + 1
        if l.startswith("```"):
            fecha()
            bloco = []
            while i < len(linhas) and not linhas[i].strip().startswith("```"):
                bloco.append(linhas[i])
                i += 1
            i += 1
            saida.append("<pre><code>" + html.escape("\n".join(bloco)) + "</code></pre>")
        elif m := re.match(r"#{1,6}\s+(.*)", l):
            fecha()
            saida.append(f"<h4>{_md_linha(m[1])}</h4>")
        elif re.fullmatch(r"-{3,}|\*{3,}|_{3,}", l):
            fecha()
            saida.append("<hr>")
        elif len(l) > 1 and l.startswith("|") and l.endswith("|"):
            fecha()
            i, corpo = i - 1, []
            while i < len(linhas) and linhas[i].strip().startswith("|"):
                celulas = [x.strip() for x in linhas[i].strip().strip("|").split("|")]
                i += 1
                if all(re.fullmatch(r":?-+:?", x) for x in celulas):
                    continue
                tag = "td" if corpo else "th"
                corpo.append("<tr>" + "".join(f"<{tag}>{_md_linha(x)}</{tag}>" for x in celulas) + "</tr>")
            saida.append("<table>" + "".join(corpo) + "</table>")
        elif m := re.match(r"([-*+]|(\d+)[.)])\s+(.*)", l):
            nivel = min((len(bruta) - len(bruta.lstrip())) // 2, 3)
            tipo, rec = "ol" if m[2] else "ul", nivel >= 1
            if par or not lista or (lista != tipo and not rec):
                fecha()
                saida.append(f"<{tipo}>")
                lista = tipo
            # value: a numeração do agente sobrevive a uma linha em branco no meio da lista
            fundo = f" r{nivel}" if nivel > 1 else ""  # 2º nível em diante recua mais
            classe = f' class="r b{fundo}"' if rec and lista == "ol" and not m[2] else f' class="r{fundo}"' if fundo else " class=r" if rec else ""
            saida.append(f'<li{classe}{f" value={int(m[2])}" if m[2] and lista == "ol" else ""}>{_md_linha(m[3])}</li>')
        elif l.startswith(">"):
            fecha()
            saida.append(f"<blockquote>{_md_linha(l.lstrip('> '))}</blockquote>")
        elif not l:
            fecha()
        else:
            if lista:
                fecha()
            par.append(_md_linha(l))
    fecha()
    return "".join(saida)


def _execucao(c: dict) -> str:
    """Uma linha discreta com o que o gerente quer saber de um pedido: está rodando? quanto custou? com que modelo?"""
    if c.get("tipo") != "pedido":
        return ""
    ex, ped = c.get("execucao") or {}, c.get("pedido") or {}
    partes = [{"rodando": "rodando agora", "fila": "na fila"}.get(ex.get("estado"), "parado")]
    partes += [x for x in (ped.get("modelo"), ped.get("esforco")) if x]
    partes.append(f"US$ {ex.get('custo_usd', 0):.2f}" + (f" de {ped['teto_usd']:.2f}" if ped.get("teto_usd") else ""))
    partes += [ex["branch"]] if ex.get("branch") else []
    classe = " rodando" if ex.get("estado") == "rodando" else ""
    return f'<div class="exec{classe}">{html.escape(" · ".join(partes))}</div>'


def _opcoes(c: dict, interativo: bool) -> str:
    """A lista de uma dúvida. Aberta e servida: seleção, com a recomendada já marcada. Respondida ou em arquivo: só leitura."""
    if c.get("tipo") != "pergunta":
        return ""
    e, resp, rec = html.escape, c.get("resposta"), c.get("recomendada")

    def item(n: int, titulo: str, explicacao: str) -> str:
        marca = ("<em>recomendada pelo agente</em>" if n == rec else "") + ("<em>sua escolha</em>" if n and n == resp else "")
        entrada = f'<input type="radio" name="op" value="{n}"{" checked" if n == rec else ""}>' if interativo and resp is None else ""
        return f'<label class="op{" esc" if n and n == resp else ""}">{entrada}<span><b>{e(titulo)}</b>{marca}<small>{_md_linha(explicacao)}</small></span></label>'

    itens = [item(i, o.get("titulo", ""), o.get("explicacao", "")) for i, o in enumerate(c.get("opcoes", []), 1)]
    if interativo and resp is None:
        itens.append(item(0, "Outra resposta", "Escreva no campo abaixo o que você prefere."))
    return f'<div class="ops">{"".join(itens)}</div>'


def _ler_texto(arq: Path, limite: int = 40000) -> str:
    try:
        texto = arq.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    return texto if len(texto) <= limite else texto[:limite] + "\n\n… (cortado: arquivo grande)"


def _visao_projetos(painel: "Painel", projeto: str = "", agente: str = "") -> str:
    """Cada projeto com os seus agentes e o que cada um faz, nas palavras do `description` do próprio arquivo do agente."""
    e, blocos = html.escape, []
    for nome, p in sorted(painel.projetos.items(), key=lambda par: (par[0] == GLOBAIS, par[0].lower())):
        if projeto not in ("", nome) or (agente and agente not in p["arquivos"]):
            continue
        itens = ""
        for a, arq in p["arquivos"].items():
            if agente not in ("", a):
                continue
            cab = _cabecalho(_ler_texto(arq, 6000))[0]
            ult = p["quadro"].ultimo_status(a) if p["quadro"] else None
            rel = f"relatório {ult[0][8:10]}/{ult[0][5:7]}" if ult else ("sem relatório" if p["quadro"] else "")
            meta = " · ".join(x for x in ("DESLIGADO" if p["quadro"] and a in p["quadro"].desligados() else "", cab.get("model", ""),
                                          f'memória {cab["memory"]}' if cab.get("memory") else "", rel) if x)
            itens += (f'<button type="button" class="agc" style="--c:{_cor(p, a)}" data-nav data-np="{e(nome)}" data-nv="agentes" data-na="{e(a)}">'
                      f'<span class="agt"><i>{_avatar(a)}</i><b>{e(a)}</b></span>'
                      f'<span class="agd">{e(cab.get("description", "") or "Sem descrição no arquivo do agente.")}</span>'
                      f'<small>{e(meta)}</small></button>')  # fmt: skip
        onde = "valem em todos os projetos" if nome == GLOBAIS else str(p["raiz"])
        blocos.append(f'<section class="proj"><h2>{e(nome)}<small>{e(onde)}</small></h2>'
                      f'<div class="ags">{itens or "<div class=vazio>Nenhum agente neste projeto</div>"}</div></section>')  # fmt: skip
    return "".join(blocos) or '<div class="vazio">Nenhum projeto com esse filtro</div>'


def _avatar(nome: str) -> str:
    """A carinha do agente: 81 combinações de cabeça, topo, olhos e boca tiradas do nome, então cada agente tem sempre a mesma."""
    h = hashlib.sha256(nome.encode()).digest()
    topo = ("M12 6V3M12 2.6v.01", "M7 6V3.5M17 6V3.5", "")[h[1] % 3]
    olhos = ("M9 12v.01M15 12v.01", "M8 12h2M14 12h2", "M9 11v2M15 11v2")[h[2] % 3]
    boca = ("M9 16q3 2 6 0", "M10 16.5h4", "M9 17q3-2 6 0")[h[3] % 3]
    return (f'<svg class="av" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true">'
            f'<rect x="3.5" y="6" width="17" height="14" rx="{(3, 5, 7)[h[0] % 3]}"/><path d="{topo}{olhos}{boca}"/></svg>')


def _cor(p: dict, agente: str) -> str:
    """A cor do agente: a posição dele no projeto; quem não é agente do projeto (nome antigo num card) ganha uma fixa pelo nome."""
    i = p["agentes"].index(agente) if agente in p["agentes"] else int(hashlib.sha256(agente.encode()).hexdigest()[:4], 16)
    return CORES[i % len(CORES)]


def _esperam(painel: "Painel", nome: str) -> int:
    q = painel.projetos[nome]["quadro"]
    return sum(1 for c in q.cards() if c.get("coluna") == COLUNAS[0]) if q else 0


def _ordem(painel: "Painel") -> list[str]:
    return sorted(painel.projetos, key=lambda nome: (nome == GLOBAIS, nome.lower()))


def _lado(painel: "Painel", projeto: str, visao: str, agente: str) -> str:
    """A barra lateral: em cima a doca de projetos; embaixo o cartão do projeto aberto, com as telas e os agentes dele."""
    e, nomes = html.escape, _ordem(painel)
    esp = {n: _esperam(painel, n) for n in nomes}

    def cor(n: str) -> str:  # a paleta dos agentes, começando do azul para não repetir a ordem deles
        return CORES[(nomes.index(n) + 3) % len(CORES)]

    def bola(n: int) -> str:
        return f"<b title=esperando-você>{n}</b>" if n else ""

    def orbe(n: str, classe: str) -> str:
        sel = n == projeto
        return (f'<button type="button" data-nav data-np="{e(n)}" class="{classe}{" sel" if sel else ""}"{" aria-current=true" if sel else ""} style="--c:{cor(n)}">'
                f'<i>{e(n.strip("(")[:1].upper())}</i><span>{e(n)}</span>{bola(esp[n])}</button>')  # fmt: skip

    doca = nomes
    if len(nomes) > DOCA:  # ficam os que mais esperam o dono, e o aberto sempre; na ordem da lista, para os orbes não pularem de lugar
        doca = sorted(nomes, key=lambda n: (-esp[n], nomes.index(n)))[: DOCA - 1]
        if projeto not in doca:
            doca[-1] = projeto
        doca.sort(key=nomes.index)
    mais = gaveta = ""
    if len(doca) < len(nomes):
        mais = (f'<button type="button" class="prj mais" data-mais aria-expanded="false"><i>+{len(nomes) - len(doca)}</i><span>todos</span>'
                f'{bola(sum(esp[n] for n in nomes if n not in doca))}</button>')  # fmt: skip
        gaveta = ('<div class="gaveta" hidden><input type="search" aria-label="Buscar projeto" placeholder="Buscar projeto…">'
                  f'<div class="rol">{"".join(orbe(n, "ln") for n in nomes)}<div class="nada" hidden>Nenhum projeto com esse nome</div></div></div>')  # fmt: skip
    p = painel.projetos[projeto]
    hoje = {a for dia, a, _ in p["quadro"].relatorios() if dia == date.today().isoformat()} if p["quadro"] else set()
    telas = ("status", "quadro", "agentes")
    abas = "".join(
        f'<button type="button" data-nav data-nv="{t}" class="it tab{" sel" if t == visao else ""}"{" aria-current=true" if t == visao and not agente else ""}>'
        f'{ICONES[t]}<span>{t.capitalize()}</span>{bola(esp[projeto]) if t == "quadro" else ""}</button>' for t in telas)  # fmt: skip
    agentes = "".join(
        f'<button type="button" data-nav data-nv="agentes" data-na="{e(a)}" class="it sub{" sel" if visao == "agentes" and a == agente else ""}"'
        f'{" aria-current=true" if visao == "agentes" and a == agente else ""} style="--c:{_cor(p, a)}"><i>{_avatar(a)}</i><span>{e(a)}</span>'
        + (f'<s{"" if a in hoje else " class=n"} title="{"relatou hoje" if a in hoje else "sem relatório hoje"}"></s>' if p["quadro"] else "") + "</button>"
        for a in p["agentes"])  # fmt: skip
    n, q = len(p["agentes"]), esp[projeto]
    return (
        f'<h2 class="rot">Projetos{f" · {len(nomes)}" if mais else ""}</h2><div class="pjs">{"".join(orbe(x, "prj") for x in doca)}{mais}</div>{gaveta}'
        f'<div class="cartao" data-cor="{cor(projeto)}"><div class="fundo"></div><div class="pcab"><div class="orbe">{e(projeto.strip("(")[:1].upper())}</div>'
        f'<div><h2 class="rot seg">{e(projeto)}</h2><div class="pfic"><i>{n} agente{"" if n == 1 else "s"}</i>'
        f'<i>{f"{q} esperando você" if q else "nada esperando"}</i></div></div></div>'
        f'<div class="abas" data-i="{telas.index(visao) if visao in telas else 0}"><div class="pil"></div>{abas}</div>'
        f'<h2 class="rot">Agentes</h2><div class="lista">{agentes or "<div class=nada>Nenhum agente</div>"}</div></div>'
    )

def _aviso_ruins(q: "Quadro | None") -> str:
    ruins = q.quebrados() if q else []
    if not ruins:
        return ""
    return (f'<div class="alerta"><b>{len(ruins)} card{"s" if len(ruins) > 1 else ""} com arquivo ilegível, fora do quadro.</b> '
            f'{html.escape(", ".join(ruins))}: conserte ou apague em {html.escape(str(q.pasta))}.</div>')


def _agenda_html(q: "Quadro") -> str:
    """A agenda do projeto, só para ver: muda-se pelo terminal (`agendar` / `desagendar`)."""
    try:
        itens = q.agenda()
    except Recusa as r:
        return f'<div class="alerta"><b>A agenda deste projeto não abriu.</b> {html.escape(str(r))}</div>'
    lista = "".join(f"<li>{html.escape(x.split('. ', 1)[1])}</li>" for x in itens)
    return ('<section class="agenda"><h2>Agenda<small>todos os agentes · para mudar, abra o agente (ou use `agendar` e `desagendar` no terminal)</small></h2>'
            + (f"<ol>{lista}</ol>" if lista else '<div class="vazio">Nada agendado</div>') + "</section>")


def _tela(painel: "Painel", f: dict[str, str]) -> dict:
    """O que a página do painel mostra para um endereço: a barra lateral, o miolo e o projeto que acabou valendo."""
    p, v, a = f.get("p", ""), f.get("v", "status"), f.get("a", "")
    sa = f.get("sa", "") if re.fullmatch(r"[A-Za-z0-9_.-]{1,40}", f.get("sa", "")) else ""  # os filtros da tela de Status: agente e dia
    sd = f.get("sd", "") if re.fullmatch(r"\d{4}-\d{2}-\d{2}", f.get("sd", "")) else ""
    if GLOBAIS not in painel.projetos and any((_config() / "agents").glob("*.md")):  # o primeiro agente global criado com o painel ligado
        painel.projetos[GLOBAIS] = {"raiz": _config(), "quadro": None, "agentes": [], "arquivos": {}}
    if not painel.projetos:
        return {"p": "", "lado": "", "miolo": '<div class="vazio">Nenhum projeto com agentes ou quadro foi encontrado. Crie um agente pelo kit no terminal e religue o painel.</div>'}
    if p not in painel.projetos:
        p = _ordem(painel)[0]  # o painel nunca fica sem projeto: abre no primeiro
    # antes de montar a tela: agente novo, renomeado ou apagado aparece já neste pedido
    arqs = {f.stem: f for f in sorted((_config() / "agents").glob("*.md"))} if p == GLOBAIS else _arquivos_agentes(painel.projetos[p]["raiz"])
    painel.projetos[p].update(arquivos=arqs, agentes=list(arqs))
    if v == "quadro":
        miolo = _colunas(painel.cards(p), True) + _agenda_html(painel.projetos[p]["quadro"]) if painel.projetos[p]["quadro"] else '<h1 class="pg">Quadro</h1><div class="vazio">Este projeto não usa o quadro local</div>'
    elif v == "agentes":
        miolo = _visao_agente(painel, p, a) if a in painel.projetos[p]["arquivos"] else '<h1 class="pg">Agentes</h1>' + _visao_projetos(painel, p)
    else:
        v, miolo = "status", '<h1 class="pg">Status</h1>' + _visao_status(painel, p, sa, sd)
    arqs = painel.projetos[p]["arquivos"]
    onde = next(iter(arqs.values())).parents[2] if arqs and p != GLOBAIS else None  # a pasta de onde os agentes rodam
    if painel.projetos[p].get("erro_quadro"):
        miolo = (f'<div class="alerta"><b>O quadro deste projeto não abriu.</b> {html.escape(painel.projetos[p]["erro_quadro"].rstrip(".") + ".")} '
                 "Conserte o arquivo e religue o painel.</div>") + miolo
    if v == "quadro":
        miolo = _aviso_ruins(painel.projetos[p]["quadro"]) + miolo
    if onde and _confiavel(onde) is False:
        miolo = f'<div class="alerta"><b>Guarda desligada neste projeto.</b> {_md_linha("A" + SEM_CONFIANCA.format(pasta=onde)[1:])}</div>' + miolo
    a = a if v == "agentes" and a in painel.projetos[p]["arquivos"] else ""
    sa, sd = (sa, sd) if v == "status" else ("", "")
    return {"p": p, "v": v, "a": a, "sa": sa, "sd": sd, "lado": _lado(painel, p, v, a), "miolo": miolo}


def _quebra_linhas(texto: str) -> str:
    """Relatório que chegou numa linha só (o agente passou o Markdown sem as quebras): devolve as quebras antes de título e de item."""
    if "\n" in texto.strip():
        return texto
    return re.sub(r"\s+(?=-\s)", "\n", re.sub(r"\s*(#{1,6}\s)", r"\n\n\1", texto)).strip()


def _visao_status(painel: "Painel", projeto: str = "", agente: str = "", dia: str = "") -> str:
    """O relatório de cada agente, por projeto, e o que está parado esperando o dono. Chave de card citada vira link para o card.
    Sem `dia`, vale o relatório mais recente de cada agente; com `dia`, o daquele dia (o histórico fica em `status/`, um arquivo por agente por dia)."""
    e, hoje, blocos, todos, dias_com = html.escape, date.today(), [], set(), set()
    for nome, p in sorted(painel.projetos.items(), key=lambda par: par[0].lower()):
        q = p["quadro"]
        if not q or projeto not in ("", nome):
            continue
        cards, rels = q.cards(), q.relatorios()
        chaves = {c.get("chave") for c in cards}
        dias_com |= {d for d, _, _ in rels}

        def liga(m: re.Match) -> str:
            return f'<button type="button" class="elo" data-card="{m.group(1)}" data-j="{e(nome)}">{m.group(1)}</button>' if m.group(1) in chaves else m.group(0)

        relatos, calados = "", []
        for a in sorted({*p["agentes"], *(a for _, a, _ in rels), *(c.get("agente") or "-" for c in cards)} - {"-", "dono"}):
            todos.add(a)
            if agente not in ("", a):
                continue
            arqs = sorted(f for d, quem, f in rels if quem == a and dia in ("", d))
            if not arqs:
                calados.append(a)
                continue
            feito = arqs[-1].name[:10]
            dias = (hoje - date.fromisoformat(feito)).days
            quando = "hoje" if dias == 0 else "ontem" if dias == 1 else f"há {dias} dias" if dias > 0 else "adiantado"
            texto = re.sub(r"\[([a-z0-9-]{1,60})\]", liga, _md(_quebra_linhas(arqs[-1].read_text(encoding="utf-8", errors="replace"))))  # fora da f-string: Python 3.10 não aceita `\` dentro dela
            relatos += (f'<article class="rel{"" if dias == 0 else " velho"}" style="--c:{_cor(p, a)}"><h3><i>{_avatar(a)}</i>{e(a)}'
                        f'<span title="{feito}">{quando} · {feito[8:10]}/{feito[5:7]}</span></h3>'
                        f'<div class="balao">{texto}</div></article>')  # fmt: skip
        sem = f"Sem relatório em {dia[8:10]}/{dia[5:7]}" if dia else "Sem relatório ainda"
        relatos = (f'<div class="rels">{relatos}</div>' if relatos else "") + (
            f'<p class="calmo">{sem}: {e(", ".join(calados))}</p>' if calados else "")
        pedem = "".join(
            f'<li style="--c:{_cor(p, c.get("agente") or "-")}"><button type="button" class="elo" data-card="{e(c["chave"])}" data-j="{e(nome)}">{e(c.get("titulo", ""))}</button>'
            f'<small>{e(c.get("agente", ""))} · {e(c.get("voce", "") if c.get("voce", "-") != "-" else c.get("situacao", ""))}</small></li>'
            for c in cards if c.get("coluna") == COLUNAS[0] and agente in ("", c.get("agente")))  # fmt: skip
        blocos.append(
            f'<section class="proj" data-p="{e(nome)}"><h2>{e(nome)}</h2>'
            '<button type="button" class="editar" data-ed="f:formato do relatório">Editar formato do relatório</button>'
            + (f'<h3 class="tit">Esperando você</h3><ul class="esperam">{pedem}</ul>' if pedem else '<p class="calmo">Nada esperando você neste projeto.</p>')
            + f'<h3 class="tit">Relatório de cada agente{f" em {dia[8:10]}/{dia[5:7]}/{dia[:4]}" if dia else ""}</h3>'
            + (relatos or '<div class="vazio">Nenhum agente neste projeto</div>') + "</section>")
    if not blocos and projeto in painel.projetos:
        return '<div class="vazio">Este projeto não usa o quadro local, então não há relatórios nem cards para mostrar. Os agentes dele estão na tela Agentes.</div>'

    def escolha(chave: str, rotulo: str, vazio: str, atual: str, itens: list) -> str:
        ops = "".join(f'<option value="{e(v)}"{" selected" if v == atual else ""}>{e(t)}</option>' for v, t in [("", vazio), *itens])
        return f'<label>{rotulo}<select data-f="{chave}">{ops}</select></label>'

    filtros = '<div class="filtros">' + escolha("sa", "Agente", "Todos", agente, [(a, a) for a in sorted(todos | ({agente} - {""}))]) + escolha(
        "sd", "Dia", "Mais recente", dia, [(d, f"{d[8:10]}/{d[5:7]}/{d[:4]}") for d in sorted(dias_com | ({dia} - {""}), reverse=True)]) + "</div>"
    return filtros + "".join(blocos) if blocos else '<div class="vazio">Nenhum projeto com quadro local nesse filtro</div>'


GRUPOS = (  # a tela do agente na ordem em que o dono procura: o que ele faz, o que você define, o que ele aprendeu, a mecânica do kit
    ("O que ele faz", ()),
    ("Você define", ("regras do negócio", "autonomia")),
    ("O que ele aprendeu", ("arquivos de memória", "últimas atividades")),
    ("Como o kit faz ele trabalhar", ("princípios", "memória", "quadro", "modo teste", "como validar", "ferramentas", "resumo final", "como escrever")),
)


def _grupo(titulo: str) -> int:
    t = titulo.lower()
    return next((i for i, (_, pref) in enumerate(GRUPOS) if any(t.startswith(p) for p in pref)), 0)


def _liga_html(q: "Quadro", agente: str, mem: Path | None) -> str:
    """Ligado ou desligado, os horários do agente (com a próxima vez), quando rodou por último, e os botões do dono."""
    e, agora, fora = html.escape, datetime.now(), agente in q.desligados()
    try:
        itens, erro = [(n, it) for n, it in enumerate(q._agenda(), 1) if it["agente"] == agente], ""
    except Recusa as r:
        itens, erro = [], str(r)
    try:
        rodou = str(json.loads((mem / "visto.json").read_text(encoding="utf-8")).get("quando") or "") if mem else ""
    except (OSError, ValueError, AttributeError):
        rodou = ""
    linhas = "".join(
        f'<li><b>{e(it["quando"])}</b> · {e(it["titulo"])} · teto US$ {it["teto_usd"]:.2f} · '
        + ("pausado" if fora else f'próxima: {(_proximo(it["quando"], agora) or agora).strftime("%d/%m %H:%M")}')
        + f' <button type="button" class="tirar" data-n="{n}" data-t="{e(it["titulo"])}">Tirar</button></li>' for n, it in itens)
    return (
        f'<section class="liga{" fora" if fora else ""}"><div class="liga-t"><b class="estado">{"Desligado" if fora else "Ligado"}</b>'
        f'<span>{"Não roda pela agenda nem recebe pedido até você ligar." if fora else (f"{len(itens)} horário(s) na agenda" if itens else "Sem horário: só roda quando chamado")}'
        f' · última execução: {e(rodou) if rodou else "sem registro"}</span>'
        f'<button type="button" id="liga" data-ligar="{"1" if fora else ""}">{"Ligar" if fora else "Desligar"}</button></div>'
        + (f'<div class="alerta">{e(erro)}</div>' if erro else "")
        + (f"<ol>{linhas}</ol>" if linhas else "")
        + '<details><summary>Novo horário</summary><div class="novo-h">'
        '<label>Quando <select name="dias"><option value="diario">todo dia</option><option value="seg-sex">de segunda a sexta</option>'
        '<option value="marcados">nos dias que eu marcar</option>'
        + "".join(f'<option value="a-cada {n}h">a cada {n} hora{"s" if n > 1 else ""}</option>' for n in (1, 2, 3, 4, 6, 8, 12)) + "</select></label>"
        '<div class="dias">' + "".join(f'<label><input type="checkbox" name="dia" value="{d}">{d}</label>' for d in DIAS) + "</div>"
        '<label>Hora <select name="hora">' + "".join(f'<option{" selected" if (h, m) == (8, 0) else ""}>{h:02d}:{m:02d}</option>' for h in range(24) for m in (0, 15, 30, 45))
        + "</select></label>"
        '<small>O agente faz o trabalho que já está escrito nele (a missão e as regras do arquivo dele).</small>'
        '<label>Teto por vez (US$) <input name="teto" type="number" min="0.1" step="0.1" value="1"></label>'
        '<label>Se o PC estava desligado na hora <select name="perdido"><option value="ao_ligar">roda ao ligar</option><option value="proximo">espera o próximo</option></select></label>'
        '<button type="button" id="agendar-novo">Agendar</button></div></details>'
        '<details><summary>Excluir o agente</summary><div class="novo-h"><small>Tira o agente de todo lugar: arquivo, memória, horários, cards e relatórios. '
        'O histórico de sessões do Claude fica. A memória ainda pode ser recuperada pelo git dela.</small>'
        '<button type="button" id="excluir" class="perigo">Excluir este agente</button></div></details></section>')


def _agora(painel: "Painel", projeto: str, agente: str, mem: Path | None) -> str:
    """Os quatro quadrinhos do topo: o que o dono quer saber antes de ler o agente (reportou? espera por mim? rodou? aprendeu?)."""
    e, q, hoje = html.escape, painel.projetos[projeto]["quadro"], date.today()

    def dia(iso: str) -> str:
        dias = (hoje - date.fromisoformat(iso)).days
        return ("hoje" if dias == 0 else "ontem" if dias == 1 else f"há {dias} dias") + f" · {iso[8:10]}/{iso[5:7]}"

    tiles = []
    ult = q.ultimo_status(agente) if q else None
    if ult:
        linhas = [re.sub(r"^[-*]\s+", "", x.strip()) for x in _quebra_linhas(ult[1]).split("\n") if x.strip() and not x.lstrip().startswith("#")]
        chaves = {c.get("chave") for c in q.cards()}
        liga = lambda m: (f'<button type="button" class="elo" data-card="{m.group(1)}" data-j="{e(projeto)}">{m.group(1)}</button>'  # noqa: E731
                          if m.group(1) in chaves else m.group(0))
        itens = "".join("<li>" + re.sub(r"\[([a-z0-9-]{1,60})\]", liga, _md_linha(x)) + "</li>" for x in linhas[:2])
        tiles.append(("Último relatório", dia(ult[0]), itens, "" if ult[0] == hoje.isoformat() else " velho"))
    elif q:
        tiles.append(("Último relatório", "nunca reportou", "", " velho"))
    pend = [c for c in q.cards() if c.get("agente") == agente and c.get("coluna") == COLUNAS[0]] if q else []
    if q:
        tiles.append(("Esperando você", f"{len(pend)} card(s)" if pend else "nada",
                      "".join(f'<li><button type="button" class="elo" data-card="{e(c["chave"])}" data-j="{e(projeto)}">{e(c.get("titulo", ""))}</button></li>' for c in pend[:3]),
                      " pede" if pend else ""))  # fmt: skip
    diario = sorted((mem / "diario").glob("*.md"), reverse=True) if mem else []
    if diario:
        m = re.match(r"(\d{4}-\d{2}-\d{2})(?:-(\d{2})(\d{2}))?-?(.*)", diario[0].stem)
        try:
            date.fromisoformat(m[1]) if m else None
        except ValueError:
            m = None  # data impossível no nome do arquivo: mostra o nome como está, sem derrubar a tela
        feito = datetime.fromtimestamp(diario[0].stat().st_mtime)
        hora = feito.strftime("%H:%M") if m and feito.strftime("%Y-%m-%d") == m[1] else f"{m[2]}:{m[3]}" if m and m[2] else ""
        quando = (dia(m[1]) + (f" · {hora}" if hora else "")) if m else diario[0].stem
        tiles.append(("Última atividade", quando, f"<li>{e((m[4] if m else '').replace('-', ' ') or diario[0].stem)}</li>", ""))
    if mem:
        conta = {n: sum(1 for x in _ler_texto(mem / n).splitlines() if x.lstrip().startswith("- ")) for n in ("regras.md", "erros-conhecidos.md")}
        tiles.append(("Memória", f"{conta['regras.md']} regra(s)", f"<li>{conta['erros-conhecidos.md']} erro(s) conhecido(s)</li>", ""))
    return '<div class="agora">' + "".join(
        f'<div class="tile{cl}"><small>{e(t)}</small><b>{e(v)}</b>{f"<ul>{li}</ul>" if li else ""}</div>' for t, v, li, cl in tiles) + "</div>"


def _visao_agente(painel: "Painel", projeto: str, agente: str) -> str:
    """Um agente por dentro, na ordem da jornada do dono: quem é e o que está acontecendo agora; depois o que ele define, o que o agente aprendeu e, por último, a mecânica do kit."""
    e, arq = html.escape, painel.projetos[projeto]["arquivos"][agente]
    inteiro = _ler_texto(arq)
    cab, linhas = _cabecalho(inteiro)[0], inteiro.split("\n")
    marca = re.search(r"<!--\s*criar-agente[^>]*-->\s*$", _ler_texto(arq, 10**7))  # a marca fica no fim: o texto da tela pode vir cortado

    def editar(alvo: str) -> str:
        return f'<button type="button" class="editar" data-ed="{e(alvo)}">Editar</button>'

    paineis, vistos = [], {}
    for i, (titulo, ini, fim) in enumerate(_secoes(inteiro)):
        texto = "\n".join(x for x in linhas[ini:fim] if i or not x.startswith("# ")).strip()  # o `# Nome` do topo já está no cabeçalho da tela
        vistos[titulo] = vistos.get(titulo, 0) + (1 if i else 0)  # o topo (i == 0) se chama "Apresentação" mas não é seção `##`: não conta
        if texto:
            alvo = f"s:{titulo}" + (f"\t{vistos[titulo]}" if vistos[titulo] > 1 else "")  # título repetido: a 2ª em diante leva o número
            paineis.append((titulo, (editar(alvo) if i else "") + f'<div class="balao">{_md(texto)}</div>'))
    mem = _memoria_de(arq, cab.get("name") or agente)
    if mem:
        arquivos = "".join(f'<details><summary>{e(f.name)}</summary>{editar(f"m:{f.name}") if ARQ_MEMORIA.fullmatch(f.name) else ""}<div class="balao">{_md(_ler_texto(f))}</div></details>' for f in sorted(mem.glob("*.md")) if not f.is_symlink())
        paineis.append(("Arquivos de memória", f'<p class="onde">{e(str(mem))}</p>' + (arquivos or '<div class="vazio">Pasta de memória vazia</div>')))
        diario = sorted((mem / "diario").glob("*.md"), reverse=True)[:10]
        paineis.append(("Últimas atividades", "".join(
            f'<details{" open" if i == 0 else ""}><summary>{e(f.stem)}</summary><div class="balao">{_md(_ler_texto(f))}</div></details>'
            for i, f in enumerate(diario)) or '<div class="vazio">Nenhuma nota no diário ainda</div>'))  # fmt: skip
    else:
        paineis.append(("Arquivos de memória", '<div class="vazio">Este agente não tem pasta de memória</div>'))
    paineis.sort(key=lambda par: _grupo(par[0]))  # estável: dentro do grupo, a ordem do arquivo
    al = painel.alinhamento(projeto, agente)
    acoes = "" if projeto == GLOBAIS else (
        '<div class="acoes">' + ('<span class="exec rodando">Alinhando agora…</span>' if al.get("estado") == "rodando" else
                                 '<button type="button" id="alinhar">Alinhar guarda e git</button>')  # fmt: skip
        + '<small>Depois de editar: o kit ajusta a guarda ao texto, testa e commita (usa o Sonnet, até US$ 2).</small>'
        + (f'<details><summary>Último alinhamento · {e(al.get("quando", ""))} · {"deu erro" if al["estado"] == "erro" else "feito"} · US$ {al.get("custo_usd", 0):.2f}</summary>'
           f'<div class="balao">{_md(al.get("resposta", ""))}</div></details>' if al.get("estado") in ("feito", "erro") else "") + "</div>")  # fmt: skip
    fichas = [("modelo", cab.get("model")), ("ferramentas", cab.get("tools")), ("memória", cab.get("memory")),
              ("padrão do kit", "sim" if marca else "não"), ("arquivo", str(arq))]  # fmt: skip
    nav, grupo = "", None
    for i, (titulo, _) in enumerate(paineis):
        g = _grupo(titulo)
        if g != grupo:
            nav, grupo = nav + f'<h4 class="grp">{e(GRUPOS[g][0])}</h4>', g
        nav += f'<button type="button" data-sec="{i}"{" class=ativa" if i == 0 else ""}>{e(titulo)}</button>'
    return (
        f'<div class="agente" data-p="{e(projeto)}" data-a="{e(agente)}" style="--c:{_cor(painel.projetos[projeto], agente)}"><button type="button" class="voltar" data-nav data-nv="agentes">Agentes</button>'
        f'<section class="topo"><div class="cab"><i>{_avatar(agente)}</i><div><h2>{e(cab.get("name") or agente)}</h2>'
        f'<p class="desc">{e(cab.get("description", ""))}</p>'
        '<div class="fichas">' + "".join(f"<span><b>{e(k)}</b>{e(v)}</span>" for k, v in fichas if v) + "</div></div></div>" + acoes + "</section>"
        + (_liga_html(painel.projetos[projeto]["quadro"], agente, mem) if painel.projetos[projeto]["quadro"] else "")
        + _agora(painel, projeto, agente, mem)
        + f'<div class="duas"><nav aria-label="Seções do agente">{nav}</nav><div>'
        + "".join(f'<section class="sec"{"" if i == 0 else " hidden"}><h3>{e(titulo)}</h3>{conteudo}</section>' for i, (titulo, conteudo) in enumerate(paineis))
        + "</div></div></div>"
    )


def _colunas(cards: list[dict], interativo: bool = False) -> str:
    """O miolo da página. Todo texto de card passa por escape: vem de agentes e pode trazer HTML."""
    e = html.escape
    faixas, contagem = [], {}
    for nome in COLUNAS:
        blocos = []
        for c in (c for c in cards if c.get("coluna") == nome):
            pend, agente, chave = _pedidos(c), c.get("agente") or "-", e(c.get("chave", ""))
            sigla = _avatar(agente) if agente != "-" else "-"
            matiz = int(hashlib.sha256(agente.encode()).hexdigest()[:4], 16) % 360
            conversa = "".join(
                f'<div class="msg {"dono" if ev["quem"] == "dono" else "agente"}{" aut" if ev.get("autoriza") or ev.get("terminal") or ev.get("resolvido") else ""}"><div class="quem">'
                f'{"você" if ev["quem"] == "dono" else e(ev.get("nome", ""))} · <span title="{e(ev.get("quando", ""))}">{e(_quando(ev.get("quando", "")))}</span>'
                f'{" · lido" if ev["quem"] == "dono" and ev.get("lido") else ""}{" · <b>autorização</b>" if ev.get("autoriza") else " · <b>no terminal</b>" if ev.get("terminal") else " · <b>resolvido no terminal</b>" if ev.get("resolvido") else ""}</div><div class="balao">{_md(ev.get("texto", ""))}</div></div>'
                for ev in c.get("eventos", [])[-100:]
            )
            if len(c.get("eventos", [])) > 100:
                conversa = f'<div class="antigas">{len(c["eventos"]) - 100} mensagens mais antigas não aparecem aqui (estão no arquivo do card)</div>' + conversa
            nt = c["nota"] if isinstance(c.get("nota"), dict) and c["nota"].get("valor") in ("bom", "ruim") else {}  # card é arquivo: forma errada não aparece
            nota = (f'<div class="nt">Sua nota: {"👍" if nt.get("valor") == "bom" else "👎"}'
                    f'{" · " + e(str(nt.get("comentario"))) if nt.get("comentario") else ""}</div>') if nt else ""
            if interativo and _avaliavel(c):  # a nota vai no diálogo, junto da conversa
                conversa += (f'{nota}<div class="nt-f"><input maxlength="2000" aria-label="Comentário da nota (opcional)" placeholder="Nota da entrega: comentário (opcional)…">'
                             '<button type="button" data-nota="bom" title="Ficou bom: o agente guarda o jeito">👍</button>'
                             '<button type="button" data-nota="ruim" title="Ficou ruim: o agente grava como correção">👎</button></div>')
            aberto, n = " open" if nome in COLUNAS[:2] else "", len(c.get("eventos", []))
            dados = f' data-k="{chave}" data-t="{e(c.get("titulo", ""))}" data-s="{e(agente)} · {e(nome)}"' if interativo else ""
            if interativo and c.get("projeto"):
                dados += f' data-j="{e(c["projeto"])}"'
            ped, ex, ops = c.get("pedido") or {}, c.get("execucao") or {}, _opcoes(c, interativo)
            if ops and interativo:
                dados += f' data-q="{"a" if c.get("resposta") is None else "r"}"'
            if interativo and c.get("tipo") not in ("pedido", "pergunta"):
                dados += ' data-r="1"'
            if interativo and ped.get("plano_primeiro") and not ped.get("plano_aprovado") and ex.get("execucoes") and ex.get("estado") == "parado":
                dados += ' data-p="1"'
            cor = f' style="--c:{c["cor"]}"' if c.get("cor") else ""  # fora da f-string do card: Python 3.10 não aceita a mesma aspa aninhada
            blocos.append(
                f'<article class="card"{dados}{cor}><div class="topo"><span class="ag" style="--h:{matiz}"><i>{sigla}</i>{e(agente)}</span>'
                + (f'<span class="pj">{e(c["projeto"])}</span>' if c.get("projeto") else "") +
                f'<time title="{e(c.get("atualizado", ""))}">{e(_quando(c.get("atualizado", "")))}</time></div>'
                f'<h3>{e(c.get("titulo", ""))}</h3>'
                + (f'<div class="voce"><span>Precisa de você</span>{e(c["voce"])}</div>' if c.get("voce", "-") != "-" and nome == COLUNAS[0] else "")
                + f'<p class="sit">{_md_linha(c.get("situacao", ""))}</p>'
                + _execucao(c)
                + nota
                + (f'<div class="pend">{len(pend)} comentário{"s" if len(pend) > 1 else ""} seu{"s" if len(pend) > 1 else ""} esperando o agente</div>' if pend else "")
                # servido: a conversa abre num diálogo (o JS copia o .conv); arquivo: fica no próprio card
                + (f'<button class="abrir" type="button">{"Responder" if ops and c.get("resposta") is None else f"Abrir conversa <b>{n}</b>"}</button>'
                   f'<template class="conv">{conversa}</template><template class="opc">{ops}</template>' if interativo else  # template: inerte, ninguém mexe
                   f'<details{aberto}><summary>Conversa <b>{n}</b></summary><div class="chat">{conversa}</div>{ops}</details>')
                + f'<div class="chave">{chave}</div></article>'
            )
        contagem[nome] = len(blocos)
        faixas.append(f'<section class="faixa f-{FAIXAS[nome]}"><h2>{e(nome)}<span>{len(blocos)}</span></h2>'
                      f'{"".join(blocos) or "<div class=vazio>Nada aqui</div>"}</section>')
    resumo = (f'<span class="{"r-voce" if contagem[COLUNAS[0]] else ""}"><b>{contagem[COLUNAS[0]]}</b>precisa{"m" if contagem[COLUNAS[0]] != 1 else ""} de você</span>'
              f'<span><b>{contagem[AGUARDANDO]}</b>aguardando agente</span><span><b>{contagem["A fazer"]}</b>a fazer</span><span><b>{contagem["Fazendo"]}</b>em andamento</span>'
              f'<span><b>{contagem["Feito"]}</b>feito{"s" if contagem["Feito"] != 1 else ""}</span>')
    return f'<div class="resumo">{resumo}</div><div class="quadro">{"".join(faixas)}</div>'


JS = """
const t = new URLSearchParams(location.search).get('t'), main = document.querySelector('main'), aviso = document.getElementById('aviso');
const dlg = document.getElementById('dlg'), dc = document.getElementById('dlg-c'), df = document.getElementById('dlg-f');
const dp = document.getElementById('dlg-p'), da = document.getElementById('dlg-a');
const envia = (rota, corpo) => fetch(rota, {method: 'POST', headers: {'Content-Type': 'application/json', 'X-Quadro-Token': t}, body: JSON.stringify(corpo)})
  .catch(() => new Response('', {status: 503}));  // servidor fora do ar: vira uma resposta que o `falhou` explica
const RELIGADO = 'O painel foi religado e este endereço não vale mais. Abra o endereço novo que o terminal mostrou.';
const toast = Object.assign(document.createElement('div'), {className: 'toast', hidden: true});
toast.setAttribute('role', 'status');
let avisoAte = 0, toastT = 0, ocupado = false;
function avisar(texto, ruim) {  // fica 6 s; o diálogo aberto cobre a página, então o aviso entra nele
  aviso.textContent = texto; aviso.className = 'estado ' + (ruim ? 'caido' : 'vivo'); avisoAte = Date.now() + 6000;
  (document.querySelector('dialog[open]') || document.body).append(toast);
  toast.textContent = texto; toast.className = 'toast' + (ruim ? ' ruim' : ''); toast.hidden = false;
  clearTimeout(toastT); toastT = setTimeout(() => { toast.hidden = true; }, 6000);
}
const falhou = async r => avisar(r.status === 403 ? RELIGADO : r.status === 503 ? 'O servidor do painel está desligado: nada foi enviado.'
  : 'Não deu: ' + ((await r.text()) || 'erro ' + r.status).replace(/^(quadro|painel): /, '').slice(0, 220), true);
async function uma(f) {  // clique duplo não manda duas vezes
  if (ocupado) return;
  ocupado = true;
  try { await f(); } finally { ocupado = false; }
}
let aberto = null, proj = null;
const lado = document.getElementById('lado'), antes = document.querySelector('.antes'), P = new URLSearchParams(location.search);
const novo = document.getElementById('novo'), np = novo && novo.elements.projeto, mapa = np ? JSON.parse(np.dataset.ag) : {};
const enche = () => novo.elements.agente.replaceChildren(...(mapa[np.value] || []).map(a => new Option(a)));  // painel: os agentes do pedido são os do projeto
// painel: projeto (p), tela (v) e agente aberto (a) ficam no endereço: recarregar abre no mesmo lugar
const est = {p: P.get('p') || '', v: lado ? P.get('v') || 'status' : 'quadro', a: P.get('a') || '', sa: P.get('sa') || '', sd: P.get('sd') || ''};
const consulta = () => lado ? Object.entries(est).map(([k, x]) => x ? '&' + k + '=' + encodeURIComponent(x) : '').join('') : '';
const endereco = () => '?t=' + encodeURIComponent(t) + consulta();
const mostra = empurra => atualizar(empurra);
addEventListener('popstate', () => {
  if (!lado) return;
  const q = new URLSearchParams(location.search), era = {...est};
  est.p = q.get('p') || ''; est.v = q.get('v') || 'status'; est.a = q.get('a') || ''; est.sa = q.get('sa') || ''; est.sd = q.get('sd') || '';
  atualizar().then(ok => { if (!ok) { Object.assign(est, era); history.pushState(null, '', endereco()); } });
});
document.addEventListener('click', ev => {  // toda navegação do painel: projeto, tela e agente
  const b = ev.target.closest('button[data-nav]');
  if (!b) return;
  const d = b.dataset, era = {...est};
  if ('np' in d) { est.p = d.np; gav.ab = false; }
  if ('nv' in d) est.v = d.nv;
  est.a = d.na || ''; est.sa = est.sd = '';  // trocar de projeto ou de tela zera os filtros do Status
  scrollTo(0, 0); mostra(true).then(ok => { if (!ok) Object.assign(est, era); });
});
function pintar(rolar) {  // o diálogo mostra o card aberto; a cada atualização só troca o que mudou e não mexe no que está sendo escrito
  const c = aberto && main.querySelector('article[data-k="' + CSS.escape(aberto) + '"]' + (proj ? '[data-j="' + CSS.escape(proj) + '"]' : ''));
  if (!c) { if (dlg.open) dlg.close(); return; }
  document.getElementById('dlg-t').textContent = c.dataset.t;
  document.getElementById('dlg-s').textContent = c.dataset.s;
  const v = c.querySelector('.voce'), dv = document.getElementById('dlg-v'), h = c.querySelector('.conv').innerHTML;
  const hv = v ? v.outerHTML : '';
  if (dv._h !== hv) dv.innerHTML = dv._h = hv;  // compara com o que veio do servidor, não com o DOM vivo (extensões mexem nele)
  const q = c.dataset.q, o = q === 'a' ? c.querySelector('.opc').innerHTML : '', dz = document.getElementById('dlg-o');
  if (dz._h !== o) dz.innerHTML = dz._h = o;  // sem mudança no servidor, a escolha já feita na lista fica como está
  df.hidden = q === 'r'; dp.hidden = !c.dataset.p;
  df.querySelector('textarea').placeholder = q ? 'Comentário (opcional)…' : 'Responder ao agente…';
  df.querySelector('button').textContent = q ? 'Responder' : 'Enviar';
  da.hidden = !!q;
  document.getElementById('dlg-x').hidden = !!q;  // dúvida se responde pela lista
  document.getElementById('dlg-h').hidden = !c.dataset.r;
  if (dc._h === h) return;
  const topo = dc.scrollTop, fim = dc.scrollHeight - topo - dc.clientHeight < 60;
  dc.innerHTML = dc._h = h;
  dc.scrollTop = rolar || fim ? dc.scrollHeight : topo;
}
const gl = Object.assign(document.createElement('div'), {className: 'gl'});
const gav = {ab: false, q: ''};  // a gaveta de projetos e a busca sobrevivem ao redesenho da barra
let pilAnt = null;
function gaveta() {
  const g = lado.querySelector('.gaveta'), m = lado.querySelector('[data-mais]');
  if (!g) return;
  g.hidden = !gav.ab; m.classList.toggle('ab', gav.ab); m.setAttribute('aria-expanded', gav.ab);
  const c = g.querySelector('input');
  if (c.value !== gav.q) c.value = gav.q;
  let achou = 0;
  g.querySelectorAll('.ln').forEach(b => { b.hidden = !b.dataset.np.toLowerCase().includes(gav.q.toLowerCase()); achou += !b.hidden; });
  g.querySelector('.nada').hidden = achou > 0;
}
function deslizar() {  // depois de redesenhar a barra: a cor do projeto, a pílula e o deslizante saem do lugar antigo e vão ao novo
  const cartao = lado && lado.querySelector('.cartao');
  if (!cartao) return;
  lado.parentElement.style.setProperty('--p', cartao.dataset.cor);
  const seg = cartao.querySelector('.abas'), pil = seg.querySelector('.pil'), i = +seg.dataset.i;
  pil.style.transition = 'none'; pil.style.transform = `translateX(${(pilAnt ?? i) * 100}%)`; void pil.offsetWidth;
  pil.style.transition = ''; pil.style.transform = `translateX(${i * 100}%)`; pilAnt = i;
  const lista = cartao.querySelector('.lista'), s = lista.querySelector('.sub.sel');
  lista.prepend(gl); void gl.offsetWidth;
  gl.style.opacity = s ? 1 : 0;
  if (s) {
    gl.style.height = s.offsetHeight + 'px'; gl.style.transform = `translateY(${s.offsetTop}px)`;
    lado.parentElement.style.setProperty('--g', s.style.getPropertyValue('--c'));
  }
  gaveta();
}
if (lado) {
  lado.addEventListener('click', ev => {
    if (!ev.target.closest('[data-mais]')) return;
    gav.ab = !gav.ab; gav.q = ''; gaveta();
    if (gav.ab) lado.querySelector('.gaveta input').focus();
  });
  lado.addEventListener('input', ev => { gav.q = ev.target.value; gaveta(); });
  lado.addEventListener('keydown', ev => { if (ev.key === 'Escape' && gav.ab) { gav.ab = false; gaveta(); lado.querySelector('[data-mais]').focus(); } });
  document.addEventListener('click', ev => { if (gav.ab && !ev.target.closest('.gaveta,[data-mais]')) { gav.ab = false; gaveta(); } });
  lado.addEventListener('mousemove', ev => {
    const c = lado.querySelector('.cartao'), r = c && c.getBoundingClientRect();
    if (c) { c.style.setProperty('--mx', ev.clientX - r.left + 'px'); c.style.setProperty('--my', ev.clientY - r.top + 'px'); }
  });
}
addEventListener('resize', deslizar);
async function atualizar(empurra) {
  try {
    const r = await fetch((lado ? '/tela' : '/cards') + '?t=' + encodeURIComponent(t) + consulta());
    if (!r.ok) throw new Error(r.status);
    let h = await r.text();
    if (lado) {
      const j = JSON.parse(h);
      h = j.miolo; est.p = j.p; est.v = j.v; est.a = j.a; est.sa = j.sa; est.sd = j.sd;
      if (location.search !== endereco()) history[empurra === true ? 'pushState' : 'replaceState'](null, '', endereco());
      if (lado._h !== j.lado) { lado.innerHTML = lado._h = j.lado; deslizar(); }
      if (antes) {  // o formulário de pedido só no quadro de um projeto que aceita tarefas
        antes.hidden = est.v !== 'quadro' || !(est.p in mapa);
        if (!antes.hidden && (np.value !== est.p || !novo.elements.agente.options.length)) { np.value = est.p; enche(); }
      }
    }
    if (main._h !== h) {  // sem mudança, não redesenha; com mudança, a tela do agente volta como estava: mesma seção, mesmos blocos abertos
      const ag = main.querySelector('.agente'), sec = ag && ag.querySelector('nav button.ativa'), ab = {};
      const campos = {};  // o horário que o dono está digitando não some quando a tela se atualiza
      if (ag) ag.querySelectorAll('.sec details, .liga details').forEach(d => { ab[d.querySelector('summary').textContent] = d.open; });
      if (ag) ag.querySelectorAll('.liga [name]').forEach(c => { campos[c.name + (c.type === 'checkbox' ? c.value : '')] = c.type === 'checkbox' ? c.checked : c.value; });
      main.innerHTML = main._h = h;
      const novoAg = main.querySelector('.agente');
      if (ag && novoAg && novoAg.dataset.a === ag.dataset.a && novoAg.dataset.p === ag.dataset.p) {
        const b = sec && [...novoAg.querySelectorAll('nav button[data-sec]')].find(x => x.textContent === sec.textContent);
        if (b) {
          novoAg.querySelectorAll('nav button').forEach(x => x.classList.toggle('ativa', x === b));
          novoAg.querySelectorAll('.sec').forEach((x, i) => { x.hidden = i !== +b.dataset.sec; });
        }
        novoAg.querySelectorAll('.sec details, .liga details').forEach(d => { const k = d.querySelector('summary').textContent; if (k in ab) d.open = ab[k]; });
        novoAg.querySelectorAll('.liga [name]').forEach(c => { const k = c.name + (c.type === 'checkbox' ? c.value : ''); if (k in campos) c[c.type === 'checkbox' ? 'checked' : 'value'] = campos[k]; });
      }
    }
    pintar();
    if (Date.now() > avisoAte) { aviso.textContent = 'Ao vivo'; aviso.className = 'estado vivo'; }
    return true;
  } catch (e) {
    aviso.textContent = e.message === '403' ? RELIGADO : 'Servidor desligado: religue no terminal (quadro.py servir); os dados podem estar velhos'; aviso.className = 'estado caido';
    return false;
  }
}
main.addEventListener('change', ev => {  // filtros do Status: agente e dia
  const f = ev.target.closest('select[data-f]');
  if (f) { est[f.dataset.f] = f.value; mostra(true); }
});
main.addEventListener('click', ev => {
  const sec = ev.target.closest('button[data-sec]'), bed = ev.target.closest('button[data-ed]');
  if (bed) return abreEdicao(bed.closest('[data-p]').dataset, bed.dataset.ed);
  const elo = ev.target.closest('button[data-card]');
  if (elo) {  // do status direto para a conversa do card, no quadro do projeto dele
    est.p = elo.dataset.j; est.v = 'quadro'; est.a = ''; aberto = elo.dataset.card; proj = elo.dataset.j;
    return mostra(true).then(() => { if (main.querySelector('article[data-k="' + CSS.escape(aberto) + '"]')) { dc._h = null; dlg.showModal(); pintar(true); } });
  }
  const liga = ev.target.closest('.liga');
  if (liga && ['liga', 'agendar-novo', 'excluir'].includes(ev.target.id) || liga && ev.target.classList.contains('tirar')) {
    const d = ev.target.closest('.agente').dataset, alvo = ev.target, campo = n => liga.querySelector('[name=' + n + ']').value;
    uma(async () => {
      let r;
      if (alvo.id === 'liga') r = await envia('/ligar', {projeto: d.p, agente: d.a, ligado: !!alvo.dataset.ligar});
      else if (alvo.id === 'agendar-novo') {
        const dias = campo('dias'), marcados = [...liga.querySelectorAll('[name=dia]:checked')].map(c => c.value).join(',');
        if (dias === 'marcados' && !marcados) { avisar('Marque ao menos um dia.'); return; }
        const quando = dias.startsWith('a-cada') ? dias : (dias === 'marcados' ? marcados : dias) + ' ' + campo('hora');
        r = await envia('/agendar', {projeto: d.p, agente: d.a, quando, teto: Number(campo('teto')), perdido: campo('perdido')});
        if (r.ok) alvo.closest('details').open = false;
      }
      else if (alvo.id === 'excluir') {
        const nome = prompt('Excluir tira o agente, a memória, os horários e os cards dele. Para confirmar, digite o nome do agente: ' + d.a);
        if (nome === null) return;
        r = await envia('/excluir', {projeto: d.p, agente: d.a, confirma: nome});
        if (r.ok) { est.a = ''; }
      } else {
        if (!confirm('Tirar este horário da agenda?')) return;
        r = await envia('/desagendar', {projeto: d.p, agente: d.a, n: Number(alvo.dataset.n), titulo: alvo.dataset.t});
      }
      await (r.ok ? atualizar() : falhou(r));
    });
    return;
  }
  if (ev.target.id === 'alinhar') {
    const d = ev.target.closest('.agente').dataset;
    uma(async () => {
      if (!confirm('Alinhar o agente ' + d.a + '? O kit ajusta a guarda ao texto atual, testa e commita. Isso usa o Sonnet (até US$ 2).')) return;
      const r = await envia('/alinhar', {projeto: d.p, agente: d.a});
      await (r.ok ? atualizar() : falhou(r));
    });
    return;
  }
  if (sec) {
    const area = sec.closest('.duas');
    area.querySelectorAll('nav button').forEach(b => b.classList.toggle('ativa', b === sec));
    area.querySelectorAll('.sec').forEach((s, i) => { s.hidden = i !== +sec.dataset.sec; });
    return;
  }
  const c = ev.target.closest('article[data-k]');
  if (!c || String(getSelection())) return;  // selecionar texto do card não abre o diálogo
  aberto = c.dataset.k; proj = c.dataset.j || null; dc._h = null; dlg.showModal(); pintar(true); df.querySelector('textarea').focus();
});
dlg.addEventListener('click', ev => { if (ev.target === dlg || ev.target.closest('.fechar')) dlg.close(); });
dlg.addEventListener('close', () => { aberto = proj = null; });
dlg.addEventListener('click', ev => {  // nota do dono na entrega: 👍 / 👎 com comentário opcional
  const b = ev.target.closest('button[data-nota]');
  if (!b || !aberto) return;
  const i = b.parentElement.querySelector('input');
  uma(async () => {
    const r = await envia('/nota', {projeto: proj, chave: aberto, valor: b.dataset.nota, comentario: i.value});
    if (r.ok) { i.value = ''; const m = await r.text(); avisar(m.charAt(0).toUpperCase() + m.slice(1) + '.', m.includes('NÃO')); await atualizar(); } else await falhou(r);
  });
});
df.addEventListener('submit', async ev => {
  ev.preventDefault();
  const a = df.querySelector('textarea'), op = df.querySelector('#dlg-o input:checked'), lista = df.querySelector('#dlg-o input');
  if (!aberto) return;
  if (lista && !op) return avisar('Escolha uma das opções antes de responder.', true);
  if (lista && op.value === '0' && !a.value.trim()) { a.focus(); return avisar('Para "outra resposta", escreva a sua resposta no campo.', true); }
  if (!lista && !a.value.trim()) { a.focus(); return; }
  uma(async () => {
    const r = lista ? await envia('/responder', {projeto: proj, chave: aberto, opcao: +op.value, comentario: a.value}) : await envia('/comentar', {projeto: proj, chave: aberto, texto: a.value});
    if (r.ok) { a.value = ''; await atualizar(); dc.scrollTop = dc.scrollHeight; } else await falhou(r);
  });
});
da.addEventListener('click', async () => {  // o mesmo comentário, marcado como ordem do dono
  const a = df.querySelector('textarea'), txt = a.value.trim();
  if (!aberto || !txt) { a.focus(); return; }
  uma(async () => {
    if (!confirm('Autorizar o agente a fazer isto, só neste card?\\n\\n' + txt.slice(0, 400))) return;
    const r = await envia('/comentar', {projeto: proj, chave: aberto, texto: a.value, autoriza: true});
    if (r.ok) { a.value = ''; await atualizar(); dc.scrollTop = dc.scrollHeight; } else await falhou(r);
  });
});
document.getElementById('dlg-x').addEventListener('click', async ev => {
  const b = ev.currentTarget, r = await envia('/terminal', {projeto: proj, chave: aberto});
  if (!r.ok) return falhou(r);
  const j = await r.json();  // o aviso da página fica atrás do diálogo: a confirmação vai no próprio botão
  if (j.aberto) b.textContent = 'Aberto numa aba nova do terminal';
  else try { await navigator.clipboard.writeText(j.cmd); b.textContent = 'Não consegui abrir o terminal: comando copiado, cole nele'; }
  catch (e) { prompt('Copie e cole no terminal:', j.cmd); }
  setTimeout(() => { b.textContent = 'Abrir no terminal'; }, 6000);
  atualizar();
});
dp.addEventListener('click', () => uma(async () => { const r = await envia('/aprovar', {projeto: proj, chave: aberto}); if (r.ok) await atualizar(); else await falhou(r); }));
df.addEventListener('keydown', ev => { if (ev.key === 'Enter' && (ev.ctrlKey || ev.metaKey)) df.requestSubmit(); });
if (novo) novo.addEventListener('submit', async ev => {
  ev.preventDefault();
  const d = Object.fromEntries(new FormData(novo));
  d.plano = novo.plano.checked; d.env = novo.env.checked; d.teto = d.teto === '' ? null : parseFloat(d.teto) || 0;
  uma(async () => {
    const r = await envia('/pedir', d);
    if (r.ok) {  // tudo volta ao padrão: "acesso ao .env" marcado não pode sobrar para o pedido seguinte
      const pj = np ? np.value : null;
      novo.reset();
      if (np) { np.value = pj; enche(); }
      novo.closest('details').open = false; avisar('Pedido criado: acompanhe no card.'); await atualizar();
    }
    else await falhou(r);
  });
});
const ed = document.getElementById('ed');
let edicao = null;  // {projeto, agente, alvo, base}: o que está aberto para editar
const etapa = previa => {  // 1: escrever; 2: ver o que muda e confirmar
  ed.querySelector('textarea').hidden = previa; document.getElementById('ed-d').hidden = !previa; document.getElementById('ed-o').hidden = !previa;
  document.getElementById('ed-ver').hidden = previa; document.getElementById('ed-voltar').hidden = !previa; document.getElementById('ed-ok').hidden = !previa;
};
const edFalhou = async r => { const o = document.getElementById('ed-o'); o.hidden = false; o.textContent = 'Não deu: ' + (await r.text()).replace(/^(quadro|painel): /, '').slice(0, 300); };
async function abreEdicao(d, alvo) {
  const r = await envia('/editar', {projeto: d.p, agente: d.a, alvo});
  if (!r.ok) return falhou(r);
  const j = await r.json();
  edicao = {projeto: d.p, agente: d.a, alvo, base: j.base};
  document.getElementById('ed-t').textContent = (d.a || d.p) + ' · ' + alvo.slice(2).split('\\t')[0];
  ed.querySelector('textarea').value = j.texto; etapa(false); ed.showModal(); ed.querySelector('textarea').focus();
}
if (ed) {
  ed.addEventListener('click', ev => { if (ev.target === ed || ev.target.closest('.fechar:not(#ed-voltar)')) ed.close(); });
  document.getElementById('ed-voltar').addEventListener('click', () => etapa(false));
  document.getElementById('ed-ver').addEventListener('click', async () => {
    const r = await envia('/previa', {...edicao, texto: ed.querySelector('textarea').value});
    if (!r.ok) return edFalhou(r);
    const j = await r.json();
    document.getElementById('ed-d').innerHTML = j.diff || 'Nada muda.'; etapa(true);
    document.getElementById('ed-o').textContent = j.onde; document.getElementById('ed-ok').hidden = !j.diff;
  });
  document.getElementById('ed-ok').addEventListener('click', () => uma(async () => {
    const r = await envia('/gravar', {...edicao, texto: ed.querySelector('textarea').value});
    if (!r.ok) return edFalhou(r);
    const dito = (await r.text()).slice(0, 160);
    ed.close(); avisar(dito); await atualizar();
  }));
}
mostra();
setInterval(atualizar, 2000);
"""


def _novo(agentes: list[str] | dict[str, list[str]]) -> str:
    """Uma lista: os agentes deste projeto. Um dicionário projeto → agentes (painel): escolhe-se o projeto primeiro."""
    e = html.escape
    projeto = (f'<label class="largo lproj">Projeto<select name="projeto" required data-ag="{e(json.dumps(agentes, ensure_ascii=False))}">'
               + "".join(f"<option>{e(p)}</option>" for p in agentes) + "</select></label>") if isinstance(agentes, dict) else ""  # fmt: skip
    return (
        '<details class="novo"><summary>Novo pedido</summary><form id="novo">' + projeto +
        '<label>Agente<select name="agente" required>' + "".join(f"<option>{e(a)}</option>" for a in ([] if projeto else agentes)) + "</select></label>"
        '<label>Modelo<select name="modelo"><option value="">o do agente</option><option value="claude-opus-5-5">Opus 5.5</option>'
        '<option value="claude-sonnet-5-5">Sonnet 5.5</option><option value="claude-haiku-5-5">Haiku 5.5</option></select></label>'
        '<label>Esforço<select name="esforco"><option value="">o do agente</option>'
        + "".join(f"<option>{x}</option>" for x in ESFORCOS[1:]) + "</select></label>"
        '<label>Teto US$ (vazio = o do projeto; 0 = livre)<input name="teto" type="number" min="0" step="0.01" placeholder="o do projeto"></label>'
        '<label class="largo">Título<input name="titulo" maxlength="120" required placeholder="Ex.: Tela de preços"></label>'
        '<label class="largo">O que você quer<textarea name="texto" maxlength="6000" required placeholder="Descreva bem: o que é, para quem, o que conta como pronto."></textarea></label>'
        '<label class="marca"><input type="checkbox" name="plano" checked>Plano antes do código</label>'
        '<label class="marca"><input type="checkbox" name="env">Dar acesso ao .env</label>'
        "<button>Enviar pedido</button></form></details>"
    )


def _html(titulo: str, cards: list[dict], interativo: bool = False, nonce: str = "", agentes: list[str] | dict[str, list[str]] | None = None,
          painel: bool = False) -> str:  # fmt: skip
    """Página inteira. Como arquivo: só leitura, recarrega sozinha. Servida: ao vivo, com formulário de comentário.
    Painel: só a casca (barra lateral e miolo vazios); o conteúdo chega por `/tela`."""
    e = html.escape
    topo = ('<span class="estado vivo" id="aviso">Ao vivo</span>' if interativo else
            f'<span class="estado">Só leitura · atualiza a cada 5 s · {datetime.now():%H:%M:%S}</span>')
    antes = f'<div class="antes"{" hidden" if painel else ""}>{_novo(agentes)}</div>' if interativo and agentes else ""
    corpo = (f'<body class="pn"><aside><nav id="lado" aria-label="Projetos e telas"></nav><div class="pe">{topo}</div></aside><div class="col">{antes}<main></main></div>'
             if painel else
             f'<body><header><h1><small>Quadro</small>{e(titulo)}</h1>{topo}</header>{antes}<main>{_colunas(cards, interativo)}</main>')  # fmt: skip
    return (
        '<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        + ("" if interativo else '<meta http-equiv="refresh" content="5">')
        + f'<title>{"Painel" if painel else "Quadro"} {e(titulo)}</title><style>{CSS}</style></head>{corpo}'
        + ('<dialog id="dlg" aria-labelledby="dlg-t"><div class="dh"><div><h2 id="dlg-t"></h2><div class="quem" id="dlg-s"></div><div id="dlg-v"></div>'
           '<button id="dlg-p" type="button" hidden>Aprovar plano</button></div>'
           '<button class="fechar" type="button" aria-label="Fechar">Fechar</button></div><div class="chat" id="dlg-c"></div>'
           '<p id="dlg-h" hidden>Este card foi aberto pelo agente. O que você escrever aqui ele lê na próxima vez que acordar; nada roda na hora.</p>'
           '<form id="dlg-f"><div id="dlg-o"></div><textarea rows="1" maxlength="6000" aria-label="Mensagem para o agente" placeholder="Responder ao agente…"></textarea>'
           '<button title="Ctrl+Enter">Enviar</button>'
           '<button id="dlg-a" type="button" title="Envia como ordem sua: o agente pode fazer o que está escrito, só neste card">Autorizar</button>'
           '<button id="dlg-x" class="abrir" type="button" title="Abre este card numa sessão sua do Claude Code, numa aba nova do terminal, e avisa o agente que você está resolvendo">Abrir no terminal</button>'
           '</form></dialog>' if interativo else "")
        + ('<dialog id="ed" aria-labelledby="ed-t"><div class="dh"><div><h2 id="ed-t"></h2><div class="quem">Você escreve, vê o que muda e confirma; só então grava e commita.</div></div>'
           '<button class="fechar" type="button" aria-label="Fechar">Fechar</button></div><form method="dialog">'
           '<textarea aria-label="Texto do trecho"></textarea><pre id="ed-d" hidden></pre><div id="ed-o" hidden></div><div class="botoes">'
           '<button type="button" class="fechar" id="ed-voltar" hidden>Voltar a editar</button><button type="button" id="ed-ver">Ver o que muda</button>'
           '<button type="button" id="ed-ok" hidden>Confirmar e gravar</button></div></form></dialog>' if painel else "")
        + (f'<script nonce="{nonce}">{JS}</script>' if interativo else "") + "</body></html>"
    )


def _servidor(quadro: "Quadro | Painel", porta: int) -> ThreadingHTTPServer:
    """Serve um quadro (um projeto) ou o painel (todos): no painel, toda escrita diz de que projeto é o card."""
    # A chave vive só na memória deste processo e muda a cada vez que o quadro liga: em arquivo, um agente a leria e agiria como o dono.
    token, painel = secrets.token_hex(16), quadro if isinstance(quadro, Painel) else None  # só letras e números: `_` ou `-` no fim somem quando o terminal vira o endereço em link
    (quadro.pasta / ".token").unlink(missing_ok=True)  # sobra das versões que guardavam a chave em disco

    class Pedido(BaseHTTPRequestHandler):
        def log_message(self, *a):  # silencioso: o terminal do humano não vira log de acesso
            pass

        def _responde(self, codigo: int, corpo: str = "", tipo: str = "text/plain", extra: dict | None = None) -> None:
            dados = corpo.encode()
            self.send_response(codigo)
            for k, v in {"Content-Type": f"{tipo}; charset=utf-8", "Content-Length": str(len(dados)), "Cache-Control": "no-store",
                         "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", **(extra or {})}.items():
                self.send_header(k, v)
            with contextlib.suppress(BrokenPipeError, ConnectionResetError):  # aba fechada ou recarregada no meio da resposta
                self.end_headers()
                self.wfile.write(dados)

        def _permitido(self, token_recebido: str) -> bool:
            aqui = {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}
            origem = self.headers.get("Origin")
            if self.headers.get("Host") not in aqui or (origem and origem.split("://", 1)[-1] not in aqui):
                return False  # outro site, ou um nome apontado para 127.0.0.1 (DNS rebinding)
            return secrets.compare_digest(token_recebido or "", token)

        def send_error(self, code, message=None, explain=None):
            if code == 501:  # método sem do_X (DELETE, PUT...): resposta em português, não o texto padrão em inglês
                return self._responde(501, "o painel só aceita GET e POST")
            super().send_error(code, message, explain)

        timeout = 30  # cliente que anuncia um corpo e não envia não prende a thread

        def do_GET(self):
            try:
                self._get()
            except Exception as erro:  # sem isto a conexão cai e o dono só vê "erro de rede"
                self._responde(500, f"erro interno: {type(erro).__name__}: {erro}")

        def _get(self):
            caminho, _, consulta = self.path.partition("?")
            recebido = next((p[2:] for p in consulta.split("&") if p.startswith("t=")), "")
            if not self._permitido(recebido):
                return self._responde(403, "recusado: use o endereço completo que o `quadro.py servir` imprimiu")
            f = {k: v[0] for k, v in urllib.parse.parse_qs(consulta).items() if k in ("p", "a", "v", "sa", "sd")} if painel else {}
            if painel and caminho == "/tela":
                return self._responde(200, json.dumps(_tela(painel, f), ensure_ascii=False), "application/json")
            cards = painel.cards(f.get("p", ""), f.get("a", "")) if painel else quadro.cards()
            if caminho == "/cards":
                return self._responde(200, ("" if painel else _aviso_ruins(quadro)) + _colunas(cards, True), "text/html")
            if caminho == "/":
                nonce = secrets.token_urlsafe(12)
                csp = f"default-src 'none'; style-src 'unsafe-inline'; script-src 'nonce-{nonce}'; connect-src 'self'; base-uri 'none'; form-action 'none'"
                agentes = quadro.agentes() if quadro.despacho else None
                pag = _html(quadro.titulo, [] if painel else cards, True, nonce, agentes, bool(painel))
                return self._responde(200, pag, "text/html", {"Content-Security-Policy": csp})
            self._responde(404, "não existe")

        def do_POST(self):
            if not self._permitido(self.headers.get("X-Quadro-Token", "")):
                return self._responde(403, "recusado")
            if self.path not in ("/alinhar", "/editar", "/previa", "/gravar", "/pedir", "/responder", "/aprovar", "/terminal", "/comentar", "/nota",
                                     "/ligar", "/agendar", "/desagendar", "/excluir"):
                return self._responde(404, "não existe")
            try:
                tamanho = int(self.headers.get("Content-Length", "0"))
                if tamanho > 200000:
                    return self._responde(413, "texto grande demais: o limite é de 200 KB por envio (cerca de 200 mil letras)")
                if tamanho <= 0:
                    raise ValueError
                dados = json.loads(self.rfile.read(tamanho))
                if painel and self.path == "/alinhar":
                    painel.alinhar(str(dados.get("projeto", "")), str(dados.get("agente", "")))
                    return self._responde(200, "ok")
                if painel and self.path in ("/editar", "/previa", "/gravar"):
                    ag, onde = str(dados.get("agente", "")), str(dados.get("alvo", ""))
                    arq, trecho, inteiro, monta = _alvo_edicao(painel, str(dados.get("projeto", "")), ag, onde)
                    base = hashlib.sha256(inteiro.encode()).hexdigest()[:16]
                    if self.path == "/editar":
                        return self._responde(200, json.dumps({"texto": trecho, "base": base}), "application/json")
                    if dados.get("base") != base:
                        return self._responde(409, "o arquivo mudou desde que você abriu: feche, abra de novo e refaça a edição")
                    if not str(dados.get("texto", "")).strip():
                        return self._responde(400, "o texto ficou vazio: deixe ao menos uma linha (para apagar a seção ou o arquivo, edite pelo terminal)")
                    novo = monta(str(dados.get("texto", "")))
                    if self.path == "/gravar":
                        if novo == inteiro:
                            return self._responde(400, "nada muda")
                        qual = onde[2:].replace("\t", " (") + (")" if "\t" in onde else "")  # seção de título repetido: "Regras (2)"
                        return self._responde(200, _gravar_commit(arq, inteiro, novo, f"painel: {ag or dados.get('projeto')}: edita {qual}"))
                    diff = "".join(
                        f'<span class="{"mais" if x[:1] == "+" else "menos" if x[:1] == "-" else "trecho" if x[:1] == "@" else ""}">{html.escape(x)}</span>\n'
                        for x in list(difflib.unified_diff(inteiro.split("\n"), novo.split("\n"), lineterm="", n=2))[2:])
                    return self._responde(200, json.dumps({"diff": diff, "onde": _onde(arq), "base": base}), "application/json")
                alvo = painel.quadro(str(dados.get("projeto") or "")) if painel else quadro
                if self.path == "/pedir":
                    alvo.pedir(str(dados.get("agente", "")), str(dados.get("titulo", "")), str(dados.get("texto", "")),
                                 str(dados.get("modelo", "")), str(dados.get("esforco", "")), alvo.teto if dados.get("teto") is None else float(dados["teto"]),
                                 dados.get("env") is True, dados.get("plano") is not False)  # fmt: skip
                    return self._responde(200, "ok")
                if self.path in ("/ligar", "/agendar", "/desagendar", "/excluir"):
                    ag = str(dados.get("agente", ""))
                    if self.path == "/ligar":
                        alvo.ligar(ag, dados.get("ligado") is True)
                    elif self.path == "/agendar":
                        quando = str(dados.get("quando", ""))
                        alvo.agendar(ag, quando, str(dados.get("titulo") or "Rotina"), str(dados.get("texto") or ROTINA),
                                     float(dados.get("teto") or 0), str(dados.get("perdido", "ao_ligar")))
                    elif self.path == "/desagendar":
                        alvo.desagendar_de(ag, int(dados.get("n", 0)), str(dados.get("titulo", "")))
                    else:
                        if dados.get("confirma") != ag:
                            raise Recusa(2, "painel: para excluir, digite o nome do agente exatamente como aparece")
                        feito = alvo.excluir(ag)
                        for pr in (painel.projetos.values() if painel else ()):  # o painel descobre os agentes ao ligar: tira este da lista
                            if pr.get("quadro") is alvo:
                                pr["arquivos"].pop(ag, None)
                                pr["agentes"] = list(pr["arquivos"])
                        return self._responde(200, "excluído: " + ", ".join(feito))
                    return self._responde(200, "ok")
                if self.path == "/responder":
                    alvo.responder(str(dados.get("chave", "")), int(dados.get("opcao", -1)), str(dados.get("comentario", "")))
                    return self._responde(200, "ok")
                if self.path == "/aprovar":
                    alvo.aprovar(str(dados.get("chave", "")))
                    return self._responde(200, "ok")
                if self.path == "/nota":
                    return self._responde(200, alvo.avaliar(str(dados.get("chave", "")), str(dados.get("valor", "")),
                                                            c if isinstance(c := dados.get("comentario") or "", str) else ""))
                if self.path == "/terminal":
                    cmd = alvo.terminal(str(dados.get("chave", "")))
                    return self._responde(200, json.dumps({"cmd": cmd, "aberto": _abrir_terminal(cmd)}), "application/json")
                if self.path != "/comentar":
                    return self._responde(404, "não existe")
                _validar(["comentar", str(dados.get("chave", "")), str(dados.get("texto", ""))])
                alvo.comentar(dados["chave"], dados["texto"], calado=True, autoriza=dados.get("autoriza") is True)
            except Recusa as r:
                return self._responde(400, str(r))
            except UnicodeDecodeError:
                return self._responde(400, "o arquivo não está em UTF-8: converta antes de editar pelo painel")
            except TimeoutError:
                return self._responde(408, "o corpo do pedido não chegou")
            except FileNotFoundError:
                return self._responde(400, "o arquivo não existe mais (apagado ou renomeado): recarregue a página")
            except (ValueError, TypeError, AttributeError):
                return self._responde(400, "pedido inválido")
            except Exception as erro:
                return self._responde(500, f"erro interno: {type(erro).__name__}: {erro}")
            self._responde(200, "ok")

    srv = ThreadingHTTPServer(("127.0.0.1", porta), Pedido)
    srv.token = token
    return srv


def _autoteste() -> int:
    os.environ["QUADRO_SEM_TERMINAL"] = "1"  # o teste não abre aba no terminal de ninguém
    globals()["_herdr"] = lambda: []  # o teste não lê as sessões reais do herdr da máquina
    for ruim in (["card"], ["card", "A", "Feito", "rev", "novo", "t", "-", "s", "l"],
                 ["card", "a", "Feito", "rev", "abc", "t", "-", "s", "l"],
                 ["card", "a", "Feito", "rev", "novo", "t\nt", "-", "s", "l"],
                 ["card", "a", "Feito", "rev", "novo", "t", "-", "s", "--body-file=x"],
                 ["pedidos", "x"], ["comentar", "a", " "], ["nota", "a", "otimo"], ["nota", "a"], ["nota", "A", "bom"], ["nota", "a", "bom", "x" * 2001]):  # fmt: skip
        try:
            _validar(ruim)
        except Recusa as r:
            assert r.codigo == 2
        else:
            raise AssertionError(ruim)
    m = _md("## Plano\n1. **um** `a<b`\n\n2. dois\n  - sub\n\n| a | b |\n|---|---|\n| 1 | *2* |\n```\n<x>\n```\n[ok](https://e.x/?a=1&b=2) [mau](javascript:alert(1)) <script>")
    assert "<h4>Plano</h4>" in m and "<b>um</b> <code>a&lt;b</code>" in m and '<li value=2>dois</li><li class="r b">sub</li></ol>' in m
    assert "<th>a</th>" in m and "<td><i>2</i></td>" in m and "<pre><code>&lt;x&gt;</code></pre>" in m
    assert 'href="https://e.x/?a=1&amp;b=2"' in m and "javascript" not in m.split("<a ")[1].split("</a>")[0] and m.count("<a ") == 1 and "<script>" not in m
    # agenda: o último horário previsto (14/12/2026 é segunda)
    seg = datetime(2026, 12, 14, 10, 0)
    assert ultimo_previsto("diario 08:00", seg) == datetime(2026, 12, 14, 8) and ultimo_previsto("diário 11:00", seg) == datetime(2026, 12, 13, 11)
    assert ultimo_previsto("seg-sex 08:00", datetime(2026, 12, 13, 20)) == datetime(2026, 12, 11, 8)  # domingo: a última foi sexta
    assert ultimo_previsto("seg-sex 11:00", seg) == datetime(2026, 12, 11, 11) and _proximo("seg-sex 08:00", datetime(2026, 12, 12, 9)) == datetime(2026, 12, 14, 8)
    assert ultimo_previsto("ter,qui 09:00", seg) == datetime(2026, 12, 10, 9) and ultimo_previsto("seg,qua,sáb 09:00", seg) == datetime(2026, 12, 14, 9)
    assert ultimo_previsto("a-cada 4h", seg) == datetime(2026, 12, 14, 8) and ultimo_previsto("a-cada 1h", datetime(2026, 12, 14, 0, 0)) == datetime(2026, 12, 14, 0)
    assert _proximo("a-cada 5h", datetime(2026, 12, 14, 21)) == datetime(2026, 12, 15, 0)
    for ruim in ("toda hora", "diario", "diario 24:00", "diario 8h", "a-cada 0h", "a-cada 25h", "ter,xyz 10:00", "seg-sex 08:60", ""):
        assert ultimo_previsto(ruim, seg) is None, ruim
    antes, cwd = dict(os.environ), Path.cwd()
    with tempfile.TemporaryDirectory(prefix="quadro-autoteste-") as tmp:
        try:
            proj = Path(tmp) / "proj"
            (proj / ".claude").mkdir(parents=True)
            (proj / ".claude" / "quadro.json").write_text('{"projeto": "p", "arquivar_dias": 14}', encoding="utf-8")
            (proj / "sub").mkdir()
            os.environ["CLAUDE_CONFIG_DIR"] = str(Path(tmp) / "cfg")
            os.chdir(proj / "sub")  # a configuração é achada da pasta atual para cima
            q = Quadro()
            assert q.pasta == Path(tmp) / "cfg" / "agent-memory" / "p-comum" / "quadro"
            q.card("api", "Fazendo", "p-dev", "novo", "Tela <b>nova</b>", "-", "começando", "abri a tarefa")
            c = q._ler("api")
            try:
                q.card("api", "Feito", "p-dev", "novo", "t", "-", "s", "l")  # hash velho: recusa sem escrever
            except Recusa as r:
                assert r.codigo == 4
            else:
                raise AssertionError("hash velho aceito")
            q.comentar("api", "troca a cor <script>alert(1)</script>")
            c = q._ler("api")
            assert c["coluna"] == AGUARDANDO and len(_pedidos(c)) == 1
            pagina = (q.pasta / "quadro.html").read_text(encoding="utf-8")
            assert "<script>" not in pagina and "&lt;script&gt;" in pagina and "Tela &lt;b&gt;nova" in pagina
            q.card("api", "Feito", "p-dev", _hash(c), "Tela nova", "-", "pronto", "troquei a cor")
            c = q._ler("api")
            assert _pedidos(c) == [] and all(e.get("lido", True) for e in c["eventos"])
            # nota do dono: grava, a nova troca a anterior e volta a não lida; valor errado e card sem resposta de agente recusam
            assert "NÃO foi para a memória" in q.avaliar("api", "bom")  # agente sem pasta de memória: diz que não gravou lá
            c = q._ler("api")
            c["nota"]["lida"] = True
            q._salvar(c)
            q.avaliar("api", "ruim", "  faltou o <b>teste</b> ")
            nt = q._ler("api")["nota"]
            assert nt["valor"] == "ruim" and nt["comentario"] == "faltou o <b>teste</b>" and nt["lida"] is False
            assert "Sua nota: 👎 · faltou o &lt;b&gt;teste" in (q.pasta / "quadro.html").read_text(encoding="utf-8")
            mem = q.pasta.parent.parent / "p-dev"  # memória do agente existe: a nota vai direto para ela
            mem.mkdir(exist_ok=True)
            (mem / "regras.md").write_text("# Regras vigentes", encoding="utf-8")
            q.avaliar("api", "ruim", "sempre com\nteste")
            assert (mem / "regras.md").read_text(encoding="utf-8").endswith('nota 👎 em [api]] "sempre com teste"\n')
            q.avaliar("api", "bom", "gostei")  # mudou de ideia: a regra do 👎 sai da memória, fica só o 👍
            assert (mem / "regras.md").read_text(encoding="utf-8") == "# Regras vigentes\n"
            assert 'nota 👍 em [api]] entrega "Tela nova" aprovada: "gostei"' in (mem / "preferencias.md").read_text(encoding="utf-8")
            q.avaliar("api", "ruim")
            assert "[api]" not in (mem / "preferencias.md").read_text(encoding="utf-8")
            assert "reprovada, sem comentário" in (mem / "erros-conhecidos.md").read_text(encoding="utf-8")
            (mem / "regras.md").write_bytes(b"# Regras\r\n- a\r\n")  # CRLF continua CRLF ao gravar e ao trocar a nota
            assert "gravada na memória" in q.avaliar("api", "ruim", "com crlf") and q.avaliar("api", "ruim", "de novo")
            assert (mem / "regras.md").read_bytes().decode("utf-8").replace("\r\n", "").count("\n") == 0 and b"de novo\"\r\n" in (mem / "regras.md").read_bytes()
            q.avaliar("api", "ruim", "  faltou o <b>teste</b> ")
            q._salvar({"chave": "so-dono", "coluna": "A fazer", "titulo": "t", "situacao": "s", "eventos": [{"quem": "dono", "nome": "dono", "quando": "", "texto": "x"}]})
            for ruim in (("api", "otimo"), ("api", "bom", "x" * 2001), ("so-dono", "bom"), ("nao-tem", "bom")):
                try:
                    q.avaliar(*ruim)
                except Recusa as r:
                    assert r.codigo == 2
                else:
                    raise AssertionError(ruim)
            assert q._ler("api")["nota"]["valor"] == "ruim"
            (q.pasta / "so-dono.json").unlink()
            # servidor: sem código, com Host de outro nome e com Origin de outro site → recusado; com tudo certo → grava
            import threading, urllib.error, urllib.request
            srv = _servidor(q, 0)
            porta, tk = srv.server_port, srv.token
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            def pede(caminho, cab=None, corpo=None):
                req = urllib.request.Request(f"http://127.0.0.1:{porta}{caminho}", data=corpo, headers=cab or {})
                try:
                    with urllib.request.urlopen(req, timeout=5) as r:
                        return r.status, r.read().decode(), r.headers
                except urllib.error.HTTPError as err:
                    return err.code, "", err.headers
            corpo = json.dumps({"chave": "api", "texto": "pelo navegador"}).encode()
            assert pede("/")[0] == 403 and pede("/?t=errado")[0] == 403 and pede("/cards")[0] == 403
            assert pede(f"/?t={tk}", {"Host": f"site-do-mal.com:{porta}"})[0] == 403
            assert pede("/comentar", {"X-Quadro-Token": tk, "Origin": "https://site-do-mal.com"}, corpo)[0] == 403
            assert pede("/comentar", {"Origin": f"http://127.0.0.1:{porta}"}, corpo)[0] == 403  # sem código
            assert len(_pedidos(q._ler("api"))) == 0
            st, pag, cab = pede(f"/?t={tk}")
            assert st == 200 and "<form" in pag and '<dialog id="dlg"' in pag and '<template class="conv">' in pag and "nonce-" in cab["Content-Security-Policy"] and "http-equiv" not in pag
            assert pede("/comentar", {"X-Quadro-Token": tk, "Origin": f"http://127.0.0.1:{porta}"}, corpo)[0] == 200
            assert pede("/comentar", {"X-Quadro-Token": tk}, b'{"chave": "../x", "texto": "y"}')[0] == 400
            c = q._ler("api")
            assert c["coluna"] == AGUARDANDO and _pedidos(c)[0]["texto"] == "pelo navegador"
            assert "pelo navegador" in pede(f"/cards?t={tk}")[1]
            # autorização: o mesmo comentário, marcado; só `true` marca; o agente vê DONO AUTORIZA e a regra junto
            ok = {"X-Quadro-Token": tk, "Origin": f"http://127.0.0.1:{porta}"}
            assert pede("/comentar", ok, json.dumps({"chave": "api", "texto": "não marca", "autoriza": "sim"}).encode())[0] == 200
            assert "autoriza" not in _pedidos(q._ler("api"))[-1]
            assert pede("/comentar", ok, json.dumps({"chave": "api", "texto": "pode gastar 2000 créditos", "autoriza": True}).encode())[0] == 200
            assert _pedidos(q._ler("api"))[-1]["autoriza"] is True and "<b>autorização</b>" in pede(f"/cards?t={tk}")[1]
            # nota pela página: o mesmo código e a mesma origem; valor errado recusa
            assert pede("/nota", {"Origin": f"http://127.0.0.1:{porta}"}, b'{"chave": "api", "valor": "bom"}')[0] == 403
            assert pede("/nota", ok, b'{"chave": "api", "valor": "otimo"}')[0] == 400
            assert pede("/nota", ok, json.dumps({"chave": "api", "valor": "bom", "comentario": "assim"}).encode())[0] == 200
            assert q._ler("api")["nota"]["valor"] == "bom" and 'data-nota="ruim"' in pede(f"/cards?t={tk}")[1]
            rq = urllib.request.Request(f"http://127.0.0.1:{porta}/cards?t={tk}", method="DELETE")
            try:
                urllib.request.urlopen(rq, timeout=5)
            except urllib.error.HTTPError as err:
                assert err.code == 501 and "só aceita GET e POST" in err.read().decode()
            import contextlib, io
            with contextlib.redirect_stdout(io.StringIO()) as visto:
                q.ver()
            assert "DONO AUTORIZA: pode gastar 2000 créditos" in visto.getvalue() and AUTORIZADO in visto.getvalue() and "DONO PEDE: não marca" in visto.getvalue()
            st, cmd, _ = pede("/terminal", ok, b'{"chave": "api"}')
            assert st == 200 and json.loads(cmd)["aberto"] is False
            cmd, ct = json.loads(cmd)["cmd"], q._ler("api")
            assert ct["coluna"] == "Fazendo" and ct["eventos"][-1]["texto"] == NO_TERMINAL and "<b>no terminal</b>" in pede(f"/cards?t={tk}")[1]
            pede("/terminal", ok, b'{"chave": "api"}')  # clicar de novo não repete o aviso
            assert sum(1 for ev in q._ler("api")["eventos"] if ev.get("terminal")) == 1
            # o aviso não é pedido: `pedidos` (que o agente roda ao acordar) não tira o card de Fazendo; o agente lê que deve esperar
            pend_antes = len(_pedidos(q._ler("api")))
            with contextlib.redirect_stdout(io.StringIO()) as visto:
                q.pedidos()
                q.ver()
            assert q._ler("api")["coluna"] == "Fazendo" and ESPERE in visto.getvalue() and NO_TERMINAL not in visto.getvalue()
            # o registro do dono chega como registro, com a regra junto, e devolve o card ao agente
            q.comentar("api", "Resolvido no terminal: refiz as 4 buscas", calado=True)
            ct = q._ler("api")
            assert ct["eventos"][-1].get("resolvido") and ct["coluna"] == AGUARDANDO and len(_pedidos(ct)) == pend_antes + 1 and not _no_terminal(ct)
            with contextlib.redirect_stdout(io.StringIO()) as visto:
                q.ver()
            assert "DONO RESOLVEU NO TERMINAL: Resolvido no terminal: refiz as 4 buscas" in visto.getvalue() and RESOLVIDO in visto.getvalue() and ESPERE not in visto.getvalue()
            q.comentar("api", "comentário comum depois", calado=True)
            assert "resolvido" not in q._ler("api")["eventos"][-1] and "<b>resolvido no terminal</b>" in pede(f"/cards?t={tk}")[1]
            assert st == 200 and cmd.startswith(f"cd {shlex.quote(str(q.origem))} && claude ") and "api.json" in cmd and shlex.split(cmd)[3] == "claude"
            assert pede("/terminal", ok, b'{"chave": "nao-existe"}')[0] == 400 and pede("/terminal", {"X-Quadro-Token": "x"}, b'{"chave": "api"}')[0] == 403
            srv.shutdown()
            assert "<form" not in (q.pasta / "quadro.html").read_text(encoding="utf-8")  # o arquivo continua só leitura
            c.update(atualizado="2000-01-01 00:00", coluna="Feito")
            q._salvar(c)
            # despachante: projeto git com agente commitado e um `claude` de mentira que grava o que recebeu
            (proj / ".claude" / "quadro.json").write_text('{"projeto": "p", "despacho": true}', encoding="utf-8")
            (proj / ".claude" / "agents").mkdir()
            (proj / ".claude" / "agents" / "p-dev.md").write_text("---\nname: p-dev\n---\n", encoding="utf-8")
            (proj / ".env").write_text("SEGREDO=1\n", encoding="utf-8")
            (proj / ".gitignore").write_text(".env\n.claude/worktrees/\n", encoding="utf-8")
            for cmd in (["init", "-q"], ["config", "user.email", "t@t"], ["config", "user.name", "t"], ["add", "-A"], ["commit", "-q", "-m", "i"]):
                _git(proj, *cmd)
            falso = Path(tmp) / "claude-falso"
            falso.write_text("#!/usr/bin/env python3\nimport json, os, subprocess, sys\nopen(os.environ['FALSO_LOG'], 'a').write(json.dumps(sys.argv[1:]) + chr(10))\n"
                             "t = os.environ['FALSO_LOG'] + '.tarde'\nif os.path.exists(t):\n"  # o dono comenta com a execução em curso
                             "    subprocess.run([sys.executable, os.environ['FALSO_QUADRO'], 'comentar', open(t).read(), 'chegou no meio'], env={k: v for k, v in os.environ.items() if k != 'KIT_DESPACHO'})\n    os.remove(t)\n"
                             "n = len(open(os.environ['FALSO_LOG']).readlines())\nprint('aviso qualquer antes do json')\n"
                             "print(json.dumps({'session_id': 's-1', 'total_cost_usd': 0.25 * n, 'result': '## Plano\\n1. fazer', 'is_error': False}))\n", encoding="utf-8")
            falso.chmod(0o755)
            os.environ.update(QUADRO_CLAUDE=str(falso), FALSO_LOG=str(Path(tmp) / "falso.log"), FALSO_QUADRO=os.path.abspath(__file__))
            os.chdir(proj)
            q = Quadro()
            try:
                q.pedir("outro", "t", "x")
            except Recusa as r:
                assert r.codigo == 2
            else:
                raise AssertionError("agente desconhecido aceito")
            k = q.pedir("p-dev", "Tela de preços", "quero uma tela", "claude-haiku-5-5", "low", 0.4, False, True)
            assert k.startswith("tela-de-precos-")  # acento vira letra, não some
            assert q.despachar(espera=True) == 1
            c = q._ler(k)
            wt = proj / ".claude" / "worktrees" / k
            assert c["coluna"] == COLUNAS[0] and c["situacao"] == "Plano" and c["execucao"]["sessao"] == "s-1"
            assert c["execucao"]["custo_usd"] == 0.25 and c["execucao"]["estado"] == "parado" and _pedidos(c) == []
            assert wt.is_dir() and not (wt / ".env").exists() and _git(wt, "rev-parse", "--abbrev-ref", "HEAD")[1] == f"tarefa/{k}"
            assert not (q.pasta / ".exec-p-dev.lock").exists() and q.despachar(espera=True) == 0  # nada pendente: não roda de novo
            q.comentar(k, "aprovado", calado=True, autoriza=True)
            # o processo que rodava o agente morreu (PC desligado): card em "rodando", trava com pid morto → o despachante solta e roda
            c = q._ler(k)
            c["execucao"]["estado"] = "rodando"
            q._salvar(c)
            lk = q.pasta / ".exec-p-dev.lock"
            lk.mkdir()
            morto = subprocess.Popen([sys.executable, "-c", ""])
            morto.wait()
            (lk / "pid").write_text(str(morto.pid))
            assert _morta(lk) and not _morta(q.pasta) is None
            (lk / "pid").write_text(str(os.getpid()))
            assert not _morta(lk) and q.despachar(espera=True) == 0  # vivo: espera
            (lk / "pid").write_text(str(morto.pid))
            assert q.despachar(espera=True) == 1
            vezes = [json.loads(l) for l in (Path(tmp) / "falso.log").read_text(encoding="utf-8").splitlines()]
            assert "--resume" not in vezes[0] and "NÃO escreva código" in vezes[0][1] and vezes[0][vezes[0].index("--max-budget-usd") + 1] == "0.40"
            assert vezes[1][vezes[1].index("--resume") + 1] == "s-1" and "DONO AUTORIZA: aprovado" in vezes[1][1] and AUTORIZADO in vezes[1][1] and vezes[1][vezes[1].index("--max-budget-usd") + 1] == "0.15"
            assert q._ler(k)["execucao"]["custo_usd"] == 0.5
            q.comentar(k, "mais uma coisa", calado=True)
            assert q.despachar(espera=True) == 1 and len((Path(tmp) / "falso.log").read_text(encoding="utf-8").splitlines()) == 2  # teto esgotado: não chama o claude
            assert "teto" in q._ler(k)["situacao"] and q._ler(k)["coluna"] == COLUNAS[0]
            k2 = q.pedir("p-dev", "Com env", "x", env=True, plano=False)
            (q.pasta / ".exec-p-dev.lock").mkdir()
            assert q.despachar(espera=True) == 0 and q._ler(k2)["coluna"] == AGUARDANDO  # agente ocupado: espera a vez
            (q.pasta / ".exec-p-dev.lock").rmdir()
            assert q.despachar(espera=True) == 1 and (proj / ".claude" / "worktrees" / k2 / ".env").is_file()
            # dúvidas: uma por card; o pedido só volta para a fila na última resposta; a resposta chega no prompt
            log = lambda: [json.loads(l) for l in (Path(tmp) / "falso.log").read_text(encoding="utf-8").splitlines()]
            d1 = q.pergunta(k2, "Qual banco?\nDetalhe.", ["SQLite|arquivo local, simples", "Postgres | servidor, **robusto**"], 1)
            d2 = q.pergunta(k2, "Com cache?", ["Sim|mais rápido", "Não|mais simples"], 2)
            assert (d1, d2) == (f"{k2}-d1", f"{k2}-d2") and q._ler(d1)["coluna"] == COLUNAS[0] and q._ler(d1)["titulo"] == "Qual banco?"
            for ruim in (lambda: q.pergunta("nao-existe", "x", ["a|b", "c|d"], 1), lambda: q.pergunta(k2, "x", ["a|b"], 1),
                         lambda: q.pergunta(k2, "x", ["a|b", "c"], 1), lambda: q.pergunta(k2, "x", ["a|b", "c|d"], 3),
                         lambda: q.responder(d1, 0), lambda: q.responder(d1, 3), lambda: q.responder("../x", 1),
                         lambda: q.comentar(d1, "texto livre"), lambda: q.aprovar(k2)):  # fmt: skip
                try:
                    ruim()
                except Recusa as r:
                    assert r.codigo == 2
                else:
                    raise AssertionError("entrada ruim aceita")
            pag = _colunas(q.cards(), True)
            assert 'data-q="a"' in pag and 'name="op" value="1" checked' in pag and "<b>robusto</b>" in pag and 'value="0"' in pag
            q.responder(d1, 2, "prefiro o mais robusto")
            assert q._ler(d1)["coluna"] == "Feito" and q._ler(k2)["coluna"] != AGUARDANDO and q.despachar(espera=True) == 0
            try:
                q.responder(d1, 1)
            except Recusa as r:
                assert r.codigo == 2
            else:
                raise AssertionError("dúvida respondida duas vezes")
            q.responder(d2, 0, "decida você")
            assert q._ler(k2)["coluna"] == AGUARDANDO and _pedidos(q._ler(d2)) == []
            (Path(tmp) / "falso.log.tarde").write_text(k2, encoding="utf-8")
            assert q.despachar(espera=True) == 1
            assert "Postgres" in log()[-1][1] and "prefiro o mais robusto" in log()[-1][1] and "decida você" in log()[-1][1]
            c = q._ler(k2)  # o comentário feito durante a execução não se perde: fica pendente e o pedido volta para a fila
            assert c["coluna"] == AGUARDANDO and [p["texto"] for p in _pedidos(c)] == ["chegou no meio"]
            assert q.despachar(espera=True) == 1 and "chegou no meio" in log()[-1][1] and _pedidos(q._ler(k2)) == []
            assert "pergunta " + k2 in log()[2][1] and "--recomendo" in log()[2][1]  # o agente recebe o comando da dúvida no primeiro prompt
            pag = _colunas(q.cards(), True)
            assert 'data-q="r"' in pag and "sua escolha" in pag and 'type="radio"' not in pag
            assert 'data-p="1"' in pag and "Lembrete" in log()[1][1]
            q.aprovar(k)
            assert q._ler(k)["voce"] == "-"  # aprovado, o card não pede mais "ler o plano e aprovar"
            assert ".claude/worktrees/" in (Path(_git(q.raiz, "rev-parse", "--path-format=absolute", "--git-common-dir")[1]) / "info" / "exclude").read_text(encoding="utf-8")
            try:
                q.terminal(d1)
                raise AssertionError("abriu dúvida no terminal")
            except Recusa as r:
                assert r.codigo == 2
            assert q._ler(k)["pedido"]["plano_aprovado"] and q._ler(k)["coluna"] == AGUARDANDO and 'data-p="1"' not in _colunas(q.cards(), True)
            q.despachar(espera=True)  # teto esgotado: volta para o dono sem chamar o claude
            # agenda: `agendar` liga o despacho; o tique abre pedido sem plano, com teto, e despacha; nunca roda duas vezes o mesmo horário
            (proj / ".claude" / "quadro.json").write_text('{"projeto": "p"}', encoding="utf-8")
            q = Quadro()
            for ruim in (lambda: q.agendar("p-dev", "toda hora", "t", "x", 1.0), lambda: q.agendar("p-dev", "diario 08:00", "t", "x", 0),
                         lambda: q.agendar("p-dev", "diario 08:00", "t", "x", 1.0, "nunca"), lambda: q.agendar("outro", "diario 08:00", "t", "x", 1.0),
                         lambda: q.desagendar(1)):  # fmt: skip
                try:
                    ruim()
                except Recusa as r:
                    assert r.codigo == 2
                else:
                    raise AssertionError("agenda aceitou entrada ruim")
            assert principal(["agendar", "p-dev", "diario 25:00", "t", "x"]) == 2 and principal(["agendar", "p-dev", "diario 08:00", "t", "x", "--teto"]) == 2
            assert _secoes("\ufeff---\nname: x\n---\ntopo\n## A\nb") == _secoes("---\nname: x\n---\ntopo\n## A\nb")[:2] == [("Apresentação", 3, 4), ("A", 5, 6)]  # BOM não vira apresentação
            (q.pasta / "agenda.json").write_text('[{"agente": "p-dev", "quando": "diario 08:00", "titulo": "t", "pedido": "x", "teto_usd": "abc", "perdido": "ao_ligar"}]', encoding="utf-8")
            for f in (q.agenda, q.tique):
                try:
                    f()
                except Recusa as r:
                    assert r.codigo == 3 and "item 1" in str(r)
                else:
                    raise AssertionError("agenda.json com tipo errado aceito")
            assert "não abriu" in _agenda_html(q)
            (q.pasta / "agenda.json").unlink()
            assert "Nada agendado" in _agenda_html(q)
            cedo = datetime(2026, 12, 14, 7, 0)  # agendado antes das 08:00 de segunda
            tarde = datetime(2026, 12, 13, 16, 0)  # agendado às 16:00, depois do horário de hoje: hoje não roda
            assert q.agendar("p-dev", "diario 09:00", "Tarde", "x", 0.5, agora=tarde) == 1
            assert q.tique(tarde + timedelta(minutes=5), espera=True) == [] and q._agenda()[0]["ultima"] == "2026-12-13T09:00"
            q.desagendar(1)
            assert q.agendar("p-dev", "diario 08:00", "Resumo", "faça o resumo", 0.5, agora=cedo) == 1 and q.despacho
            assert json.loads((proj / ".claude" / "quadro.json").read_text(encoding="utf-8"))["despacho"] is True
            assert q.agendar("p-dev", "diario 08:00", "Atrasado", "x", 0.5, "proximo", cedo) == 2 and q.agendar("p-dev", "a-cada 1h", "Pontual", "y", 0.5, "proximo", cedo) == 3
            n0 = len(log())
            ks = q.tique(seg, espera=True)  # 2 h depois das 08:00: o `ao_ligar` roda, o `proximo` não; o das 10:00 roda
            assert [q._ler(x)["titulo"] for x in ks] == ["Resumo", "Pontual"] and len(log()) == n0 + 2
            assert "NÃO escreva código" not in log()[-2][1] and log()[-2][log()[-2].index("--max-budget-usd") + 1] == "0.50" and q._ler(ks[0])["coluna"] == COLUNAS[0]
            assert [it["ultima"] for it in q._agenda()] == ["2026-12-14T08:00", "2026-12-14T08:00", "2026-12-14T10:00"]
            assert q.tique(seg, espera=True) == [] and q.tique(seg + timedelta(minutes=15), espera=True) == [] and len(log()) == n0 + 2  # não roda duas vezes
            assert [q._ler(x)["titulo"] for x in q.tique(datetime(2026, 12, 14, 11, 20), espera=True)] == ["Pontual"]  # 20 min de atraso: ainda roda
            assert q.tique(datetime(2026, 12, 14, 13, 30), espera=True) == [] and q._agenda()[2]["ultima"] == "2026-12-14T13:00"  # 30 min: só marca
            assert [q._ler(x)["titulo"] for x in q.tique(datetime(2026, 12, 17, 9, 30), espera=True)] == ["Resumo"]  # 3 dias desligado: uma execução
            assert "Nada agendado" not in (ag_h := _agenda_html(q)) and "Atrasado" in ag_h and "próxima:" in ag_h and "<ol>" in ag_h
            with contextlib.redirect_stderr(io.StringIO()) as visto:
                assert principal(["desagendar", "x"]) == 2 and "precisa do número" in visto.getvalue() and "uso:" not in visto.getvalue()
            q.desagendar(3)
            assert [q._ler(x)["titulo"] for x in q.tique(datetime(2026, 12, 18, 8, 5), espera=True)] == ["Resumo", "Atrasado"]
            ks = []
            fios = [threading.Thread(target=lambda: ks.extend(q.tique(datetime(2026, 12, 19, 8, 1), espera=True))) for _ in range(2)]
            for f in fios:
                f.start()
            for f in fios:
                f.join()
            assert sorted(q._ler(x)["titulo"] for x in ks) == ["Atrasado", "Resumo"]  # dois tiques ao mesmo tempo: cada horário uma vez só
            assert len(q.agenda(seg)) == 2 and "próxima: 2026-12-14 08:00" not in q.agenda(seg)[0] and "próxima: 2026-12-15 08:00" in q.agenda(seg)[0]
            assert q.quebrados() == [] and "agenda" not in [c["chave"] for c in q.cards()]
            # ligar e desligar: desligado não roda pela agenda, não recebe pedido e não é despachado; religado, volta no próximo horário
            fila = q.pedir("p-dev", "Na fila", "x", plano=False)
            q.ligar("p-dev", False)
            n0 = len(log())
            assert q.desligados() == ["p-dev"] and q.quebrados() == [] and q.tique(datetime(2026, 12, 20, 8, 1), espera=True) == []
            assert q._agenda()[0]["ultima"] == "2026-12-20T08:00" and len(log()) == n0 and q._ler(fila)["coluna"] == AGUARDANDO  # o pedido espera na fila
            for ruim in (lambda: q.pedir("p-dev", "t", "x"), lambda: q.ligar("nao-existe", False), lambda: q.desagendar_de("p-dev", 1, "outro título"),
                         lambda: q.excluir("nao-existe")):  # fmt: skip
                try:
                    ruim()
                except Recusa:
                    continue
                raise AssertionError("ligar/desligar aceitou entrada ruim")
            lh = _liga_html(q, "p-dev", None)
            assert "Desligado" in lh and "pausado" in lh and 'data-ligar="1"' in lh and "próxima:" not in lh and "sem registro" in lh
            q.ligar("p-dev", True, agora=datetime(2026, 12, 22, 9, 30))  # 2 dias desligado: o horário perdido não roda ao religar
            assert q.desligados() == [] and q._agenda()[0]["ultima"] == "2026-12-22T08:00"
            assert q.tique(datetime(2026, 12, 22, 9, 35), espera=True) == [] and len(log()) == n0 + 1  # só o pedido que esperava na fila saiu
            assert [q._ler(x)["titulo"] for x in q.tique(datetime(2026, 12, 23, 8, 1), espera=True)] == ["Resumo", "Atrasado"]
            lh = _liga_html(q, "p-dev", None)
            assert "Ligado" in lh and "próxima:" in lh and 'data-ligar=""' in lh and 'data-t="Resumo"' in lh
            os.environ["KIT_DESPACHO"] = "1"
            with contextlib.redirect_stderr(io.StringIO()):
                assert principal(["desligar", "p-dev"]) == 2 and q.desligados() == []  # agente despachado não liga nem desliga ninguém
            os.environ.pop("KIT_DESPACHO")
            # excluir: o agente sai de todo lugar (arquivo, memória, horários, cards, relatórios); os outros ficam
            (proj / ".claude" / "agents" / "p-tmp.md").write_text("---\nname: p-tmp\n---\n", encoding="utf-8")
            mem_tmp = _config() / "agent-memory" / "p-tmp"
            (mem_tmp / "diario").mkdir(parents=True)
            (mem_tmp / "regras.md").write_text("- r\n", encoding="utf-8")
            q.agendar("p-tmp", "diario 07:00", "Some", "x", 0.5)
            q.ligar("p-tmp", False)
            (q.pasta / "status").mkdir(exist_ok=True)
            (q.pasta / "status" / "2026-12-01_p-tmp.md").write_text("r", encoding="utf-8")
            q._salvar({**q._ler(fila), "chave": "do-tmp", "agente": "p-tmp"})
            (q.pasta / ".exec-p-tmp.lock").mkdir()
            try:
                q.excluir("p-tmp")
                raise AssertionError("excluiu agente no meio de uma tarefa")
            except Recusa as r:
                assert "numa tarefa agora" in str(r) and mem_tmp.is_dir()
            (q.pasta / ".exec-p-tmp.lock").rmdir()
            antes_ag, antes_cards = len(q._agenda()), len(q.cards())
            feito = q.excluir("p-tmp")
            assert not mem_tmp.exists() and not (proj / ".claude" / "agents" / "p-tmp.md").exists() and q._ler("do-tmp") is None
            assert len(q._agenda()) == antes_ag - 1 and len(q.cards()) == antes_cards - 1 and q.desligados() == [] and q.ultimo_status("p-tmp") is None
            assert "p-dev" in q.agentes() and any("memória" in x for x in feito) and any("1 horário" in x for x in feito)
            os.environ["KIT_DESPACHO"] = "1"
            assert principal(["comentar", k, "eu mesmo aprovo"]) == 2 and principal(["responder", d1, "1"]) == 2
            try:
                q.despachar()
            except Recusa as r:
                assert r.codigo == 2
            else:
                raise AssertionError("agente despachado conseguiu despachar")
            assert "<header>" in _html("p", q.cards()) and 'id="lado"' not in _html("p", q.cards(), True, "n", q.agentes())
            pag = _html("p", q.cards(), True, "n", q.agentes())
            assert 'id="novo"' in pag and "<option>p-dev</option>" in pag and "US$ 0.50 de 0.40" in pag
            # painel: três projetos (um achado de uma subpasta, um só com agentes, um com card de mesma chave)
            so_ag, b = Path(tmp) / "so-agentes", Path(tmp) / "b"
            (so_ag / ".claude" / "agents").mkdir(parents=True)
            (so_ag / ".claude" / "agents" / "x.md").write_text("x", encoding="utf-8")
            (b / ".claude").mkdir(parents=True)
            (b / ".claude" / "quadro.json").write_text('{"projeto": "b", "memoria": "project"}', encoding="utf-8")
            Quadro(b).card("api", "A fazer", "b-dev", "novo", "Do b", "-", "s", "l")
            so_wt = Path(tmp) / "so-wt"  # quadro.json só numa worktree: o painel acha o quadro mesmo assim
            so_wt.mkdir()
            for cmd in (["init", "-q"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "i"], ["worktree", "add", "-q", str(Path(tmp) / "so-wt-b"), "-b", "b"]):
                assert _git(so_wt, *cmd)[0] == 0
            (Path(tmp) / "so-wt-b" / ".claude").mkdir()
            (Path(tmp) / "so-wt-b" / ".claude" / "quadro.json").write_text('{"projeto": "w", "memoria": "project"}', encoding="utf-8")
            pw = Painel([Path(tmp) / "so-wt-b"]).projetos["w"]
            assert pw["quadro"] is not None and pw["raiz"] == so_wt.resolve()
            wtb = Path(tmp) / "so-wt-b"  # nível local numa worktree: agentes e base da tarefa vêm dela, não da principal
            (wtb / ".claude" / "quadro.json").write_text('{"projeto": "w", "memoria": "project", "despacho": true}', encoding="utf-8")
            (wtb / ".claude" / "agents").mkdir()
            (wtb / ".claude" / "agents" / "w-dev.md").write_text("x", encoding="utf-8")
            assert _git(wtb, "add", "-A")[0] == 0 and _git(wtb, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "a")[0] == 0
            qw = Quadro(wtb)
            assert qw.agentes() == ["w-dev"] and qw.raiz == so_wt.resolve() and qw.origem == wtb
            cw = qw._ler(qw.pedir("w-dev", "Tarefa", "faça", plano=False))
            cw.setdefault("execucao", {})
            qw._preparar(cw)
            assert (so_wt / ".claude" / "worktrees" / cw["chave"] / ".claude" / "agents" / "w-dev.md").is_file()
            assert cw["execucao"]["base"] == _git(wtb, "rev-parse", "HEAD")[1].strip()
            (Path(tmp) / "link-b").symlink_to(b)  # pasta que é link para um projeto: um projeto só
            assert list(Painel([b, Path(tmp) / "link-b"]).projetos) == ["b"]
            pn = Painel([proj / "sub", so_ag, b, proj, Path(tmp) / "nao-existe"])
            assert sorted(pn.projetos) == ["b", "p", "so-agentes"] and pn.projetos["so-agentes"]["quadro"] is None
            ag = so_ag / ".claude" / "agents" / "x.md"
            ag.write_text('---\nname: x\ndescription: "Cuida de <b>X</b>: coleta."\nmodel: sonnet   # barato\nmemory: project\n---\n# X\nOi.\n## Regras\n- uma\n## Autonomia\nnão faz push\n```\n## exemplo\n```\n', encoding="utf-8")
            assert _cabecalho(ag.read_text(encoding="utf-8"))[0] == {"name": "x", "description": "Cuida de <b>X</b>: coleta.", "model": "sonnet", "memory": "project"}
            (so_ag / ".claude" / "agent-memory" / "x" / "diario").mkdir(parents=True)
            (so_ag / ".claude" / "agent-memory" / "x" / "regras.md").write_text("- regra aprendida", encoding="utf-8")
            (so_ag / ".claude" / "agent-memory" / "x" / "diario" / "2026-01-02-0900-coleta.md").write_text("coletei 10", encoding="utf-8")
            vp, va = _visao_projetos(pn), _visao_agente(pn, "so-agentes", "x")
            assert "Cuida de &lt;b&gt;X&lt;/b&gt;: coleta." in vp and 'data-np="so-agentes" data-nv="agentes" data-na="x"' in vp and "<b>X</b>" not in vp
            assert "x.md" not in _visao_projetos(pn, "b") and "so-agentes" not in _visao_projetos(pn, agente="p-dev")
            assert 'data-ed="s:Autonomia"' in va and 'data-ed="m:regras.md"' in va and 'data-ed="s:Apresentação"' not in va
            arq_x, trecho, inteiro, monta = _alvo_edicao(pn, "so-agentes", "x", "s:Autonomia")
            assert trecho.startswith("não faz push") and monta(trecho) == inteiro  # reescrever igual não muda um byte
            assert "## Regras\n- uma\n## Autonomia\npode fazer push\n" in monta("pode fazer push") and monta("pode fazer push").startswith("---\nname: x")
            for ruim in ("s:Nao existe", "m:../x.md", "m:nada.md", "x:y", "s:Apresentação"):
                try:
                    _alvo_edicao(pn, "so-agentes", "x", ruim)
                except Recusa as r:
                    assert r.codigo == 2
                else:
                    raise AssertionError(ruim)
            assert all(x in va for x in (">Regras<", ">Autonomia<", "não faz push", "regra aprendida", "coletei 10", "2026-01-02-0900-coleta", "<b>modelo</b>sonnet")) and va.count("data-sec=") == 5 and ">exemplo<" not in va
            assert {c["projeto"] for c in pn.cards()} == {"b", "p"} and [c["titulo"] for c in pn.cards("b")] == ["Do b"]
            assert [c["projeto"] for c in pn.cards(agente="b-dev")] == ["b"] and not pn.cards("so-agentes")
            assert "b" not in pn.agentes() and "p-dev" in pn.agentes()["p"]  # pedido só em projeto com despacho
            assert _raiz_de(Path(tmp), Path(tmp)) is None and 'data-j="b"' in _colunas(pn.cards("b"), True)
            import http.client
            import threading
            import time

            srv = _servidor(pn, 0)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            try:
                def pede(metodo: str, rota: str, corpo: dict | None = None, chave: str = "") -> tuple[int, str]:
                    lig = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=5)
                    lig.request(metodo, rota, json.dumps(corpo) if corpo else None, {"X-Quadro-Token": chave, "Content-Type": "application/json"})
                    r = lig.getresponse()
                    return r.status, r.read().decode()

                tk = srv.token
                assert pede("GET", "/cards?t=errado")[0] == 403 and pede("POST", "/comentar", {"projeto": "b", "chave": "api", "texto": "oi"})[0] == 403
                so_b = pede("GET", f"/cards?t={tk}&p=b")[1]
                assert "Do b" in so_b and "Tela" not in so_b
                casca = pede("GET", f"/?t={tk}")[1]
                assert 'id="lado"' in casca and 'class="pn"' in casca and "<header>" not in casca and 'id="ed"' in casca
                tela = lambda **q: json.loads(pede("GET", f"/tela?t={tk}&" + urllib.parse.urlencode(q))[1])  # noqa: E731
                t2 = tela()
                assert t2["p"] == "b" and 'data-np="p"' in t2["lado"] and 'class="rot seg">b<' in t2["lado"] and 'Sem relatório ainda' in t2["miolo"]  # já abre num projeto
                assert "Esperando você" not in t2["miolo"] and "Nada esperando você" in t2["miolo"] and '<b title=esperando-você>' in tela(p="p")["lado"] and 'class="prj sel"' in tela(p="p")["lado"]
                assert 'class="quadro"' in tela(p="p", v="quadro")["miolo"] and "não usa o quadro local" in tela(p="so-agentes", v="quadro")["miolo"]
                ta = tela(p="so-agentes", v="agentes", a="x")
                # muitos projetos: a doca mostra DOCA - 1, o aberto sempre entra, e o resto fica na gaveta com busca
                muitos = type("P", (), {"projetos": {f"p{i}": {"quadro": None, "agentes": [], "arquivos": {}} for i in range(7)}})()
                lm = _lado(muitos, "p6", "status", "")
                assert len(re.findall(r'class="prj[ "]', lm)) == DOCA and 'data-np="p6" class="prj sel"' in lm and "<i>+4</i>" in lm and lm.count('class="ln') == 7 and "Projetos · 7" in lm
                assert 'data-mais' not in tela(p="p")["lado"]  # poucos projetos: todos na doca, sem gaveta
                assert 'class="agente"' in ta["miolo"] and 'data-na="x" class="it sub sel"' in ta["lado"] and f'class="agc" style="--c:{CORES[0]}"' in tela(p="so-agentes", v="agentes")["miolo"]
                assert tela(p="nao-existe")["p"] == "b" and pede("GET", "/tela")[0] == 403
                assert tela(p="b", sa="b-dev", sd="2020-01-01")["sa"] == "b-dev" and tela(p="b", sd="2020-01-01")["sd"] == "2020-01-01"
                fm = {"projeto": "b", "alvo": "f:formato do relatório"}
                assert pede("POST", "/gravar", {**fm, "base": json.loads(pede("POST", "/editar", fm, tk)[1])["base"], "texto": "## Por segmento"}, tk)[0] == 200
                assert Quadro(b).modelo_status() == "## Por segmento\n"
                assert pede("POST", "/comentar", {"projeto": "b", "chave": "api", "texto": "só no b"}, tk)[0] == 200
                assert Quadro(b)._ler("api")["coluna"] == AGUARDANDO and "só no b" not in json.dumps(q._ler("api"), ensure_ascii=False)
                assert pede("POST", "/comentar", {"chave": "api", "texto": "sem projeto"}, tk)[0] == 400
                assert pede("POST", "/comentar", {"projeto": "so-agentes", "chave": "api", "texto": "x"}, tk)[0] == 400
                # edição: abre, vê o que muda, grava. Em pasta sem git só grava; em repositório, commita só aquele arquivo
                ed = {"projeto": "so-agentes", "agente": "x", "alvo": "s:Autonomia"}
                assert pede("POST", "/editar", ed)[0] == 403 and pede("POST", "/editar", {**ed, "alvo": "m:../../x.md"}, tk)[0] == 400
                aberto = json.loads(pede("POST", "/editar", ed, tk)[1])
                assert aberto["texto"].startswith("não faz push")
                pv = json.loads(pede("POST", "/previa", {**ed, "base": aberto["base"], "texto": "pode fazer <push>"}, tk)[1])
                assert 'class="menos">-não faz push' in pv["diff"] and "+pode fazer &lt;push&gt;" in pv["diff"] and "sem git" in pv["onde"]
                assert pede("POST", "/gravar", {**ed, "base": "velha", "texto": "x"}, tk)[0] == 409 and "não faz push" in ag.read_text(encoding="utf-8")
                assert pede("POST", "/gravar", {**ed, "base": aberto["base"], "texto": aberto["texto"]}, tk)[0] == 400
                assert pede("POST", "/gravar", {**ed, "base": aberto["base"], "texto": "pode fazer push"}, tk)[0] == 200
                assert "## Autonomia\npode fazer push\n" in ag.read_text(encoding="utf-8") and "## Regras\n- uma" in ag.read_text(encoding="utf-8")
                os.environ.update(GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
                _git(so_ag, "init", "-q")
                (so_ag / "outro.txt").write_text("não é do painel", encoding="utf-8")
                mem_r = {**ed, "alvo": "m:regras.md"}
                base_r = json.loads(pede("POST", "/editar", mem_r, tk)[1])["base"]
                assert pede("POST", "/gravar", {**mem_r, "base": base_r, "texto": "  \n"}, tk)[0] == 400  # texto vazio faria a seção sumir da tela
                r_ok = pede("POST", "/gravar", {**mem_r, "base": base_r, "texto": "- regra nova"}, tk)
                assert r_ok[0] == 200 and "commit em so-agentes" in r_ok[1], r_ok
                assert _git(so_ag, "log", "--format=%s", "--name-only")[1].split() == ["painel:", "x:", "edita", "regras.md", ".claude/agent-memory/x/regras.md"]
                assert "outro.txt" in _git(so_ag, "status", "--short")[1]  # o resto da pasta fica como estava
                # seções de mesmo título: cada Editar abre a sua; abrir e gravar sem mexer não muda o arquivo
                dup = so_ag / ".claude" / "agents" / "dup.md"
                dup.write_text("---\nname: dup\n---\nTopo.\n\n## Regras\n- um\n## Regras\n\n- dois\n\n## Fim\n- três\n", encoding="utf-8")
                pd = Painel([so_ag])
                assert 'data-ed="s:Regras"' in _visao_agente(pd, "so-agentes", "dup") and 'data-ed="s:Regras\t2"' in _visao_agente(pd, "so-agentes", "dup")
                for alvo_d, esperado in (("s:Regras", "- um"), ("s:Regras\t2", "- dois"), ("s:Fim", "- três")):
                    _, trecho_d, inteiro_d, monta_d = _alvo_edicao(pd, "so-agentes", "dup", alvo_d)
                    assert trecho_d == esperado and monta_d(trecho_d) == inteiro_d, (alvo_d, trecho_d)
                assert "- DOIS" in _alvo_edicao(pd, "so-agentes", "dup", "s:Regras\t2")[3]("- DOIS") and "- um" in _alvo_edicao(pd, "so-agentes", "dup", "s:Regras\t2")[3]("- DOIS")
                # `## Apresentação` no corpo tem o nome do topo, mas é a 1ª seção com esse título: o Editar dela abre
                dup.write_text("---\nname: dup\n---\nTopo.\n\n## Apresentação\n- corpo\n", encoding="utf-8")
                pd = Painel([so_ag])
                assert 'data-ed="s:Apresentação"' in _visao_agente(pd, "so-agentes", "dup") and _alvo_edicao(pd, "so-agentes", "dup", "s:Apresentação")[1] == "- corpo"
                # diário com data impossível no nome não derruba a tela do agente
                mem_d = _memoria_de(dup, "dup")
                if mem_d:
                    (mem_d / "diario").mkdir(parents=True, exist_ok=True)
                    (mem_d / "diario" / "2026-13-45-x.md").write_text("nota", encoding="utf-8")
                    assert "2026-13-45-x" in _visao_agente(Painel([so_ag]), "so-agentes", "dup")
                    shutil.rmtree(mem_d)
                dup.unlink()
                # quadro.json que existe e não abre: o painel avisa o motivo
                qj = so_ag / ".claude" / "quadro.json"
                qj.write_text("{quebrado", encoding="utf-8")
                pq = Painel([so_ag])
                nome_q = next(n for n in pq.projetos if n != GLOBAIS)
                assert pq.projetos[nome_q]["quadro"] is None and "não abriu" in _tela(pq, {"p": nome_q})["miolo"] and "JSON válido" in _tela(pq, {"p": nome_q})["miolo"]
                qj.unlink()
                assert "não abriu" not in _tela(Painel([so_ag]), {"p": "so-agentes"})["miolo"]
                t_inv = _tela(pn, {"p": "so-agentes", "v": "lixo", "a": "nao-existe"})
                assert t_inv["v"] == "status" and t_inv["a"] == "" and _tela(pn, {"p": "so-agentes", "v": "agentes", "a": "x"})["a"] == "x"
                lig = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=5)
                lig.request("POST", "/comentar", "x" * 200001, {"X-Quadro-Token": tk, "Content-Type": "application/json"})
                r413 = lig.getresponse()
                assert r413.status == 413 and "200 mil" in r413.read().decode()
                # confiança da pasta: sem ela os hooks não rodam; o painel avisa e o despacho recusa. Sem o arquivo, não acusa
                # sessão do Claude Code numa pasta temporária não vira projeto do painel; fora dela, vira
                for n_s, onde_s in enumerate((so_ag, Path("/srv/projeto-do-dono"))):  # fora de /tmp mesmo com HOME temporário
                    sess = Path(os.environ["CLAUDE_CONFIG_DIR"]) / "projects" / f"s{n_s}" / "s.jsonl"
                    sess.parent.mkdir(parents=True, exist_ok=True)
                    sess.write_text(json.dumps({"cwd": str(onde_s)}) + "\n", encoding="utf-8")
                achadas = _pastas_conhecidas()
                assert so_ag not in achadas and Path("/srv/projeto-do-dono") in achadas, achadas
                cj = Path(os.environ["CLAUDE_CONFIG_DIR"]) / ".claude.json"
                assert _confiavel(so_ag) is None and "Guarda desligada" not in tela(p="so-agentes", v="agentes")["miolo"]
                cj.parent.mkdir(parents=True, exist_ok=True)
                cj.write_text(json.dumps({"projects": {str(so_ag.resolve().parent): {"hasTrustDialogAccepted": False}}}), encoding="utf-8")
                assert _confiavel(so_ag) is False and "Guarda desligada" in tela(p="so-agentes", v="agentes")["miolo"]
                try:
                    Quadro._preparar(type("Q", (), {"origem": so_ag})(), {"chave": "k", "execucao": {}, "agente": "x"})
                    raise AssertionError("despachou em pasta sem confiança")
                except Recusa as r:
                    assert r.codigo == 3 and "diálogo de confiança" in str(r)
                cj.write_text('{"projects": [1]}', encoding="utf-8")
                assert _confiavel(so_ag) is None  # formato inesperado: não deu para saber, e não quebra o despacho
                cj.write_text(json.dumps({"projects": {str(so_ag.resolve().parent): {"hasTrustDialogAccepted": True}}}), encoding="utf-8")
                assert _confiavel(so_ag) is True and "Guarda desligada" not in tela(p="so-agentes", v="agentes")["miolo"]  # confiar na pasta de cima vale
                cj.unlink()
                # agentes globais: novo e apagado aparecem sem religar o painel
                ag_g = Path(os.environ["CLAUDE_CONFIG_DIR"]) / "agents"
                ag_g.mkdir(parents=True, exist_ok=True)
                (ag_g / "glob-a.md").write_text("---\nname: glob-a\n---\n# G\n", encoding="utf-8")
                pg = Painel([so_ag])
                (ag_g / "glob-b.md").write_text("---\nname: glob-b\n---\n# G\n", encoding="utf-8")
                (ag_g / "glob-a.md").unlink()
                _tela(pg, {"p": GLOBAIS, "v": "agentes"})
                assert pg.projetos[GLOBAIS]["agentes"] == ["glob-b"], pg.projetos[GLOBAIS]["agentes"]
                (ag_g / "glob-b.md").unlink()
                del pg.projetos[GLOBAIS]  # painel ligado sem nenhum global: o primeiro criado depois entra sozinho
                (ag_g / "glob-c.md").write_text("---\nname: glob-c\n---\n# G\n", encoding="utf-8")
                assert GLOBAIS in _tela(pg, {"p": "so-agentes"})["lado"] and _tela(pg, {"p": GLOBAIS, "v": "agentes"})["p"] == GLOBAIS
                assert pg.projetos[GLOBAIS]["agentes"] == ["glob-c"]
                (ag_g / "glob-c.md").unlink()
                # agente apagado com a página ainda aberta: recusa em português, não erro interno
                some = so_ag / ".claude" / "agents" / "some.md"
                some.write_text("---\nname: some\n---\n# S\n\n## Autonomia\nx\n", encoding="utf-8")
                tela(p="so-agentes", v="agentes")
                some.unlink()
                r_some = pede("POST", "/editar", {"projeto": "so-agentes", "agente": "some", "alvo": "s:Autonomia"}, tk)
                assert r_some[0] == 400 and "não existe mais" in r_some[1], r_some
                tela(p="so-agentes", v="agentes")
                # alinhar: roda a manutenção do kit na pasta do agente, com teto, e guarda a resposta para a tela
                assert pede("POST", "/alinhar", {"projeto": GLOBAIS, "agente": "x"}, tk)[0] == 400 and 'id="alinhar"' in _visao_agente(pn, "so-agentes", "x")
                if (Path(__file__).resolve().parent.parent / "SKILL.md").is_file():  # copiado para um projeto, o quadro não tem o kit ao lado
                    antes_log = len((Path(tmp) / "falso.log").read_text(encoding="utf-8").splitlines())
                    assert pede("POST", "/alinhar", {"projeto": "so-agentes", "agente": "x"}, tk)[0] == 200
                    for _ in range(100):
                        if pn.alinhamento("so-agentes", "x").get("estado") != "rodando":
                            break
                        time.sleep(0.1)
                    feito, chamada = pn.alinhamento("so-agentes", "x"), json.loads((Path(tmp) / "falso.log").read_text(encoding="utf-8").splitlines()[antes_log])
                    assert feito["estado"] == "feito" and "Plano" in feito["resposta"] and feito["custo_usd"] > 0, feito
                    assert chamada[chamada.index("--max-budget-usd") + 1] == "2.00" and "09-manutencao.md" in chamada[1] and "--agent" not in chamada
                    assert chamada[chamada.index("--model") + 1] == MODELO_ALINHAR and "--add-dir" in chamada and "Nenhum arquivo precisou mudar" in feito["resposta"]
                    assert not Path(chamada[chamada.index("--add-dir") + 1]).exists()  # a pasta das cópias some no fim
                    # aplicar: a cópia que mudou vai para o lugar, o autoteste da guarda roda e só então há commit; teste falhou, tudo volta
                    ganchos, cp = so_ag / ".claude" / "hooks", Path(tmp) / "copias"
                    ganchos.mkdir(parents=True, exist_ok=True)
                    cp.mkdir()
                    shutil.copy(Path(__file__).resolve().parent / "guarda.py", ganchos / "guarda.py")
                    (ganchos / "guarda_config.json").write_text('{"casos": []}\n', encoding="utf-8")
                    _git(so_ag, "add", "--", ".claude/hooks")
                    _git(so_ag, "commit", "-q", "-m", "guarda")
                    alvos_t = {"guarda_config.json": ganchos / "guarda_config.json"}
                    antes_t = {"guarda_config.json": '{"casos": []}\n'}
                    (cp / "guarda_config.json").write_text('{"casos": [["Bash", "ls", 0]]}\n', encoding="utf-8")
                    assert _provar_guarda(cp / "guarda_config.json", so_ag)[0] == 0
                    ok_t, nota_t = _aplicar_alinhamento(so_ag, alvos_t, antes_t, cp, "x")
                    assert ok_t and "commitado" in nota_t and "alinha a guarda" in _git(so_ag, "log", "-1", "--format=%s")[1], nota_t
                    antes_t = {"guarda_config.json": (ganchos / "guarda_config.json").read_text(encoding="utf-8")}
                    (cp / "guarda_config.json").write_text('{"casos": [["Bash", "ls", 2]]}\n', encoding="utf-8")  # caso que a guarda não cumpre
                    assert _provar_guarda(cp / "guarda_config.json", so_ag)[0] != 0
                    ok_t, nota_t = _aplicar_alinhamento(so_ag, alvos_t, antes_t, cp, "x")
                    assert not ok_t and "desfiz" in nota_t and (ganchos / "guarda_config.json").read_text(encoding="utf-8") == antes_t["guarda_config.json"], nota_t
                    assert "alinha a guarda" in _git(so_ag, "log", "-1", "--format=%s")[1] and _git(so_ag, "status", "--short", "--", ".claude/hooks")[1] == ""
                    (cp / "guarda_config.json").write_text("{quebrado", encoding="utf-8")
                    assert _aplicar_alinhamento(so_ag, alvos_t, antes_t, cp, "x")[0] is False
                    assert "Último alinhamento" in _visao_agente(pn, "so-agentes", "x")
            finally:
                srv.shutdown()
            assert _validar(["servir", "--global", "9000"]) is None and _validar(["status", "p-dev", "x"]) is None
            for ruim in (["status", "p dev", "x"], ["status", "p-dev", " "], ["status", "p-dev"], ["status-modelo", "x"]):
                try:
                    _validar(ruim)
                except Recusa as r:
                    assert r.codigo == 2
                else:
                    raise AssertionError(ruim)
            # status: o relatório do dia, o atrasado, quem nunca reportou, e a chave de card virando link
            assert "Precisa do dono" in q.modelo_status() and q.ultimo_status("p-dev") is None
            (q.pasta / "status").mkdir(exist_ok=True)
            (q.pasta / "status" / "2020-01-01_p-dev.md").write_text("velho", encoding="utf-8")
            vs = _visao_status(pn, "p")
            assert "há " in vs and "velho" in vs and 'data-ed="f:formato do relatório"' in vs
            assert principal(["status", "p-dev", "## Coleta\nbancos: 10 <b>ok</b>\nfalhou [api] e [nao-existe]"]) == 0
            assert q.ultimo_status("p-dev")[0] == date.today().isoformat() and principal(["status-modelo"]) == 0
            # arquivo que agente escreve não derruba a tela nem faz o quadro gravar fora da pasta
            for nome in ("zzzzzzzzzz_p-dev.md", "9999-99-99_p-dev.md", "2999-01-01_x_p-dev.md"):
                (q.pasta / "status" / nome).write_text("x", encoding="utf-8")
            assert q.ultimo_status("p-dev")[0] == date.today().isoformat() and q.ultimo_status("x_p-dev")[0] == "2999-01-01"
            n_cards = len(q.cards())
            (q.pasta / "forjado.json").write_text(json.dumps({"chave": "../../fora", "coluna": "Feito", "eventos": []}), encoding="utf-8")
            (q.pasta / "sem-coluna.json").write_text('{"chave": "sem-coluna"}', encoding="utf-8")
            assert len(q.cards()) == n_cards and q._ler("forjado") is None and q._ler("../x") is None
            for nome in ("forjado.json", "sem-coluna.json"):
                (q.pasta / nome).unlink()
            vs = _visao_status(pn)
            assert re.search(r'<article class="rel" style="--c:#[0-9a-f]{6}">', vs)  # cada relatório na cor do agente
            assert ">hoje · " in vs and 'data-card="api" data-j="p"' in vs and "[nao-existe]" in vs and "&lt;b&gt;ok" in vs
            assert "Sem relatório ainda: b-dev" in _visao_status(pn, "b") and 'class="rel' not in _visao_status(pn, "p", "outro") and "so-agentes" not in vs
            # filtros: agente e dia. O dia antigo traz o relatório daquele dia; dia sem relatório diz quem faltou
            antigo = _visao_status(pn, "p", "p-dev", "2020-01-01")
            assert "velho</" in antigo.replace("<p>", "").replace("\n", "") or ">velho" in antigo, antigo[:400]
            assert '<option value="2020-01-01" selected>01/01/2020</option>' in antigo and '<option value="p-dev" selected>' in antigo and "em 01/01/2020" in antigo
            assert "Sem relatório em 02/01: p-dev" in _visao_status(pn, "p", "p-dev", "2020-01-02") and ">hoje · " in _visao_status(pn, "p", "p-dev")
            tf = _tela(pn, {"p": "p", "sa": "p-dev", "sd": "2020-01-01"})
            assert (tf["sa"], tf["sd"]) == ("p-dev", "2020-01-01") and "em 01/01/2020" in tf["miolo"]
            tf = _tela(pn, {"p": "p", "sa": "<x>", "sd": "ontem"})
            assert (tf["sa"], tf["sd"]) == ("", "") and _tela(pn, {"p": "p", "v": "quadro", "sa": "p-dev"})["sa"] == ""
            assert _avatar("p-dev") == _avatar("p-dev") != _avatar("b-dev") and _avatar("p-dev").startswith("<svg")
            assert _quebra_linhas("## Ontem - a: 10 - b ## Hoje - c") == "## Ontem\n- a: 10\n- b\n\n## Hoje\n- c" and _quebra_linhas("## A\n- x - y") == "## A\n- x - y"
            alvo_f = _alvo_edicao(pn, "p", "", "f:formato do relatório")
            assert alvo_f[1] == MODELO_STATUS and alvo_f[2] == MODELO_STATUS and alvo_f[3]("## Coleta por segmento") == "## Coleta por segmento\n"
            # quadro.json ruim: recusa com mensagem, sem traceback; nome de projeto não pode sair da pasta da memória
            for n_ruim, ruim in enumerate(('{quebrado', '[1]', '{"projeto": "../../fora"}', '{"projeto": "ok", "arquivar_dias": "abc"}', '{"projeto": "ok", "memoria": "xx"}')):
                pr = Path(tmp) / f"ruim{n_ruim}"
                (pr / ".claude").mkdir(parents=True)
                (pr / ".claude" / "quadro.json").write_text(ruim, encoding="utf-8")
                try:
                    Quadro(pr, criar=False)
                    raise AssertionError(f"aceitou quadro.json ruim: {ruim}")
                except Recusa as r:
                    assert r.codigo == 3, ruim
            with contextlib.redirect_stdout(io.StringIO()) as visto:
                assert principal(["--help"]) == 0 and principal(["pergunta", "x"]) == 2
            assert "quadro.py" in visto.getvalue()
            # fila: dois pedidos no mesmo minuto rodam na ordem em que foram criados (o `desde` só guarda o minuto)
            orig_exec, rodou, era_despacho = Quadro._executar, [], os.environ.pop("KIT_DESPACHO", None)
            def _falso(self, ch):  # termina na hora: estado parado e pendências lidas
                rodou.append(ch)
                c = self._ler(ch)
                c["execucao"]["estado"] = "parado"
                for e in c["eventos"]:
                    e["lido"] = True
                self._salvar(c)
            Quadro._executar = _falso
            try:
                f1 = q.pedir("p-dev", "Fila um", "x", plano=False)
                f2 = q.pedir("p-dev", "Fila dois", "x", plano=False)
                q.despachar(espera=True)
                shutil.rmtree(q.pasta / ".exec-p-dev.lock", ignore_errors=True)
                q.despachar(espera=True)
                assert [x for x in rodou if x in (f1, f2)] == [f1, f2], rodou
            finally:
                Quadro._executar = orig_exec
                shutil.rmtree(q.pasta / ".exec-p-dev.lock", ignore_errors=True)
                if era_despacho is not None:
                    os.environ["KIT_DESPACHO"] = era_despacho
            _validar(["card", "a", "Feito", "rev", "novo", "t", "-", "s", "- item a\n- item b"])  # linha de hoje pode começar por lista
            try:
                _validar(["card", "a", "Feito", "rev", "novo", "t", "-", "s", "-opcao"])
                raise AssertionError("aceitou linha que parece opção")
            except Recusa:
                pass
            # "Precisa de você" antigo não aparece em card que saiu dessa coluna
            resp = {"chave": "resp", "coluna": AGUARDANDO, "titulo": "t", "voce": "decidir algo", "eventos": []}
            assert "decidir algo" not in _colunas([resp], True) and "decidir algo" in _colunas([{**resp, "coluna": COLUNAS[0]}], True)
            for linha_ruim in ("- ", "-", "-opcao", "  - ", "  -x", "   "):
                try:
                    _validar(["card", "a", "Feito", "rev", "novo", "t", "-", "s", linha_ruim])
                    raise AssertionError(f"aceitou linha de hoje {linha_ruim!r}")
                except Recusa:
                    pass
            ml = _md("- a\n  - b\n    - c\n      - d")
            assert "<li>a</li><li class=r>b</li>" in ml and '<li class="r r2">c</li><li class="r r3">d</li>' in ml, ml
            try:
                _validar(["card", "a", AGUARDANDO, "rev", "novo", "t", "-", "s", "linha"])
                raise AssertionError("agente escolheu a coluna do dono")
            except Recusa:
                pass
            # card com arquivo ilegível: fica fora do quadro, o `ver` e o painel avisam, e `card`/`comentar` recusam sem sobrescrever
            (q.pasta / "ruim.json").write_text("{quebr", encoding="utf-8")
            (q.pasta / "lista.json").write_text("[1]", encoding="utf-8")
            assert q.quebrados() == ["lista", "ruim"] and q._ler("ruim") is None
            # campo de texto com tipo errado: card ilegível, não tela derrubada
            bom = {"chave": "tipo", "coluna": "Feito", "titulo": "t", "situacao": "s", "eventos": [{"quem": "dono", "texto": "x"}]}
            assert _card_ok(bom, "tipo")
            for campo, valor in (("titulo", None), ("titulo", 5), ("situacao", None), ("agente", 5), ("atualizado", None), ("voce", [])):
                assert not _card_ok({**bom, campo: valor}, "tipo"), campo
            assert not _card_ok({**bom, "eventos": [{"quem": "dono", "texto": None}]}, "tipo") and not _card_ok({k: v for k, v in bom.items() if k != "titulo"}, "tipo")
            # a trava funciona antes de existir a pasta dos cards (primeiro pedido de um projeto pelo painel)
            import copy
            q_novo = copy.copy(q)
            q_novo.pasta = q.pasta / "ainda-nao-existe"
            with q_novo._trava():
                assert q_novo.pasta.is_dir()
            shutil.rmtree(q_novo.pasta)
            # 30 comentários ao mesmo tempo no mesmo card: nenhum se perde
            q.card("junto", "Fazendo", "p-dev", "novo", "t", "-", "s", "linha")
            linhas = [threading.Thread(target=q.comentar, args=("junto", f"c{i}"), kwargs={"calado": True}) for i in range(30)]
            [t.start() for t in linhas]
            [t.join() for t in linhas]
            assert len([e for e in q._ler("junto")["eventos"] if e["quem"] == "dono"]) == 30 and not (q.pasta / ".exec-+escrita.lock").exists()
            with contextlib.redirect_stdout(io.StringIO()) as visto:
                q.ver()
            assert "arquivo ilegível" in visto.getvalue() and "lista, ruim" in visto.getvalue()
            assert "lista, ruim" in _aviso_ruins(q) and _aviso_ruins(None) == ""
            for tenta in (lambda: q.card("lista", "Feito", "p-dev", "novo", "t", "-", "s", "l"), lambda: q.comentar("ruim", "oi", calado=True)):
                try:
                    tenta()
                    raise AssertionError("mexeu em card ilegível")
                except Recusa as r:
                    assert r.codigo == 3
            assert (q.pasta / "lista.json").read_text(encoding="utf-8") == "[1]"
            for nome_r in ("ruim", "lista"):
                (q.pasta / f"{nome_r}.json").unlink()
            assert q.quebrados() == []
            longo = {"chave": "longo", "coluna": "Feito", "titulo": "t", "eventos": [{"quem": "agente", "nome": "a", "quando": "2026-01-01 10:00", "texto": f"m{i}"} for i in range(105)]}
            assert "5 mensagens mais antigas" in _colunas([longo], True) and ">m5<" in _colunas([longo], True) and ">m4<" not in _colunas([longo], True)
            # faxina: cópia de trabalho de pedido arquivado sem nada novo é apagada; com commit da tarefa, fica
            raiz_f, head_f = q.raiz, _git(q.raiz, "rev-parse", "HEAD")[1].strip()
            for ch_f, commita in (("vazio-f", False), ("trabalho-f", True)):
                wt_f = raiz_f / ".claude" / "worktrees" / ch_f
                assert _git(raiz_f, "worktree", "add", "-q", str(wt_f), "-b", f"tarefa/{ch_f}", head_f)[0] == 0
                (wt_f / "__pycache__").mkdir()
                (wt_f / "__pycache__" / "a.pyc").write_text("x", encoding="utf-8")  # cache solto não segura a cópia
                if commita:
                    (wt_f / "relatorio.md").write_text("x", encoding="utf-8")
                    _git(wt_f, "add", "relatorio.md")
                    _git(wt_f, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "r")
                q._salvar({"chave": ch_f, "tipo": "pedido", "coluna": "Feito", "titulo": "t", "situacao": "s", "atualizado": "2020-01-01 10:00",
                           "execucao": {"base": head_f}, "eventos": [{"quem": "agente", "nome": "a", "quando": "", "texto": "x"}]})
            q.faxina()
            assert not (raiz_f / ".claude" / "worktrees" / "vazio-f").exists() and _git(raiz_f, "rev-parse", "-q", "--verify", "tarefa/vazio-f")[0] != 0
            assert (raiz_f / ".claude" / "worktrees" / "trabalho-f").is_dir() and (q.pasta / "arquivo" / "trabalho-f.json").exists()
            assert not (q.pasta / "api.json").exists() and (q.pasta / "arquivo" / "api.json").exists()
        finally:
            os.chdir(cwd)
            os.environ.clear()
            os.environ.update(antes)
    print("quadro local: autoteste ok")
    return 0


def principal(args: list[str]) -> int:
    if args == ["--autoteste"]:
        return _autoteste()
    if args and args[0] in ("--help", "-h"):
        print((__doc__ or USO).strip())
        return 0
    try:
        _validar(args)
        if args[0] == "_provar":  # usado pelo modelo durante o "Alinhar": prova a guarda com a cópia, sem tocar no projeto
            if not Path(args[1]).is_file() or not (Path(args[2]) / ".claude" / "hooks" / "guarda.py").is_file():
                raise Recusa(2, "quadro: _provar <guarda_config.json que existe> <pasta do projeto com .claude/hooks/guarda.py>")
            rc, saida = _provar_guarda(Path(args[1]), Path(args[2]))
            print(saida)
            return 1 if rc else 0
        geral = args[:2] == ["servir", "--global"]
        if geral and os.environ.get("KIT_DESPACHO"):
            raise Recusa(2, "quadro: `servir` é do humano")
        args = [args[0], *args[2:]] if geral else args
        quadro = Painel() if geral else Quadro()
        if args[0] == "card":
            quadro.card(*args[1:])
        elif args[0] in ("comentar", "responder", "nota") and os.environ.get("KIT_DESPACHO"):
            raise Recusa(2, f"quadro: `{args[0]}` é do humano")
        elif args[0] == "comentar":
            quadro.comentar(args[1], args[2])
        elif args[0] == "nota":
            print(quadro.avaliar(args[1], args[2], " ".join(args[3:])))
        elif args[0] == "responder":
            quadro.responder(args[1], int(args[2]), args[3] if len(args) > 3 else "")
            print(f"dúvida [{args[1]}] respondida")
        elif args[0] == "pergunta":
            resto = args[3:]
            ops = [resto[i + 1] for i, x in enumerate(resto[:-1]) if x == "--opcao"]
            rec = resto[resto.index("--recomendo") + 1] if "--recomendo" in resto[:-1] else ""
            chave = quadro.pergunta(args[1], args[2], ops, int(rec) if rec.isdigit() else 0)
            print(f"dúvida aberta: [{chave}]. O dono responde no quadro; a resposta chega na próxima execução deste pedido.")
        elif args[0] == "pedidos":
            quadro.pedidos()
        elif args[0] == "faxina":
            quadro.faxina()
        elif args[0] == "ver":
            quadro.ver()
        elif args[0] == "status-modelo":
            print(quadro.modelo_status())
        elif args[0] == "status":
            quadro.status(args[1], args[2])
        elif args[0] == "pedir":
            if os.environ.get("KIT_DESPACHO"):
                raise Recusa(2, "quadro: `pedir` é do humano")
            resto, op = args[4:], {"modelo": "", "esforco": "", "teto": str(quadro.teto)}
            i = 0
            while i < len(resto):  # cada opção conferida: nome errado ou valor faltando recusa, em vez de sumir
                nome = resto[i][2:]
                if resto[i] in ("--env", "--sem-plano"):
                    i += 1
                elif resto[i].startswith("--") and nome in op and i + 1 < len(resto) and not resto[i + 1].startswith("--"):
                    op[nome], i = resto[i + 1], i + 2
                else:
                    raise Recusa(2, f"quadro: opção de `pedir` desconhecida ou sem valor: {resto[i]} (aceitas: --modelo <m>, --esforco <e>, --teto <US$>, --env, --sem-plano)")
            try:
                teto = float(op["teto"])
            except ValueError:
                raise Recusa(2, "quadro: --teto é um número em dólares") from None
            chave = quadro.pedir(args[1], args[2], args[3], op["modelo"], op["esforco"], teto, "--env" in resto, "--sem-plano" not in resto)
            print(f"pedido aberto: [{chave}] para {args[1]}. Ele roda quando o quadro despachar (`servir` ligado, ou `despachar`).")
        elif args[0] in ("agendar", "desagendar", "tique") and os.environ.get("KIT_DESPACHO"):
            raise Recusa(2, f"quadro: `{args[0]}` é do humano")
        elif args[0] == "agendar":
            resto, op = args[5:], {"teto": str(quadro.teto or 1.0), "perdido": "ao_ligar"}
            if len(resto) % 2 or any(resto[i][2:] not in op or not resto[i].startswith("--") for i in range(0, len(resto), 2)):
                raise Recusa(2, "quadro: agendar <agente> \"<quando>\" <título> <pedido> [--teto US$] [--perdido ao_ligar|proximo]")
            op.update({resto[i][2:]: resto[i + 1] for i in range(0, len(resto), 2)})
            try:
                teto = float(op["teto"])
            except ValueError:
                raise Recusa(2, "quadro: --teto é um número em dólares") from None
            n = quadro.agendar(args[1], args[2], args[3], args[4], teto, op["perdido"])
            print(f"agendado (item {n}). Ele roda quando o agendador do sistema chamar `tique` (guia 07). Veja com `agenda`.")
        elif args[0] == "agenda":
            print("\n".join(quadro.agenda()) or "(agenda vazia)")
        elif args[0] == "desagendar":
            item = quadro.desagendar(int(args[1]))
            print(f"tirei da agenda: {item.get('agente')} · {item.get('quando')} · {item.get('titulo')}")
        elif args[0] in ("ligar", "desligar"):
            if os.environ.get("KIT_DESPACHO"):
                raise Recusa(2, "quadro: ligar e desligar agente é do humano")
            quadro.ligar(args[1], args[0] == "ligar")
            print(f"{args[1]}: ligado, volta a rodar no próximo horário da agenda" if args[0] == "ligar" else
                  f"{args[1]}: desligado. Não roda pela agenda nem recebe pedido até você ligar (`ligar {args[1]}`).")
        elif args[0] == "tique":
            chaves = quadro.tique()
            print(f"tique: {len(chaves)} pedido(s) da agenda aberto(s){': ' + ', '.join(chaves) if chaves else ''}")
        elif args[0] == "despachar":
            print(f"despachar: {quadro.despachar()} execução(ões) iniciada(s) em segundo plano")
        elif args[0] == "_executar":
            quadro._executar(args[1])
        elif args[0] == "servir":
            if os.environ.get("KIT_DESPACHO"):
                raise Recusa(2, "quadro: `servir` é do humano")
            if quadro.despacho:  # na hora: enquanto a página está ligada, pedido e resposta viram execução em até 2 s
                import threading
                import time

                def ronda():
                    while True:
                        try:
                            for q in quadro.quadros() if geral else [quadro]:
                                if q.despacho:
                                    q.despachar()
                        except Exception as erro:  # a ronda nunca derruba a página
                            print(f"despachante: {erro}", file=sys.stderr)
                        time.sleep(2)

                threading.Thread(target=ronda, daemon=True).start()
            try:
                srv = _servidor(quadro, int(args[1]) if len(args) > 1 else 8765)
            except OSError as erro:
                raise Recusa(5, f"quadro: não consegui abrir a porta ({erro}). Já há um painel ligado? Passe outra porta: servir [--global] <porta>") from erro
            print(f"{'painel de ' + str(len(quadro.projetos)) + ' projeto(s)' if geral else 'quadro'} ao vivo: http://127.0.0.1:{srv.server_port}/?t={srv.token}\n"
                  "Abra esse endereço completo no navegador (o código no fim é a chave: não compartilhe, e ela muda a cada vez que você liga). Ctrl+C desliga.", flush=True)
            try:
                srv.serve_forever()
            except KeyboardInterrupt:
                print("\nquadro desligado (a página em arquivo continua mostrando o status)")
        else:
            print(f"quadro: página em {quadro.pagina()} (abra no navegador e deixe aberta)")
    except Recusa as r:
        print(r, file=sys.stderr)
        return r.codigo
    except PermissionError as erro:  # pasta do quadro sem permissão de escrita: diz qual, sem traceback
        print(f"quadro: sem permissão para ler ou gravar {erro.filename}. Confira o dono e as permissões da pasta.", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
