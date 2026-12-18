# Kit "criar-agente"

Faz o Claude Code criar agentes sob medida para qualquer projeto, no estilo que a Lamis Mukta (Anthropic) mostrou: memória em Markdown, aprendizado a partir das sessões passadas, consolidação periódica (dreaming), e com regras de trabalho embutidas (não esquecer, não repetir erro, regra mais recente vale, teste não é regra, autonomia sem destruição).

## Como usar
**Instalar.** Precisa do Claude Code 2.1.275 ou mais novo, `git` e **Python 3.9 ou mais novo** (confira com `python3 --version`; no Windows, também o Git Bash). Dentro do Claude Code, digite:
```
/plugin install criar-agente --marketplace honacleon/dream-agent
```
Ou no terminal: `claude plugin install criar-agente --marketplace honacleon/dream-agent`. Se não sabe o que é isso, cole no Claude Code: "Instale o kit criar-agente rodando `claude plugin install criar-agente --marketplace honacleon/dream-agent` e me diga se deu certo."

**Pronto.** Abra o Claude Code no seu projeto e peça:
> crie um agente para revisar o código e apontar bugs

Ele **não pergunta nada de configuração**. Abre com "Por que você está criando este agente? Compartilhe o máximo de detalhes." e "Quão específico você gostaria de ser?": **Normal** (até 16 perguntas), **Muito** (até você dizer chega) ou **Pouco** (só o essencial). As perguntas são sobre o agente, sempre com uma sugestão pronta: para que serve, quando e como age, com que liberdade (a recomendada é **bem livre**: ele age por você e avisa no fim), as regras do seu projeto e como ele fala com você. Antes do resumo, duas escolhas que são sempre suas, uma pergunta para cada: o **modelo** do agente (Sonnet, Opus, Haiku ou o da sessão) e **onde acompanhar** (página só de leitura, painel com pedidos, quadro no GitHub ou nada). Antes de criar, um **crítico** de outro modelo do Claude ataca a ideia ("feito assim, ele entrega o que você quer?") e você decide o que muda. Se o trabalho tem um comando que diz se deu certo (os testes, por exemplo), ele vira **prova automática**: roda sozinha quando o agente diz que terminou, e se falhar ele continua trabalhando; depois de 3 falhas, para e te avisa. Logo no começo ele pergunta se o agente é **relator** (lê e escreve texto para você ou outro agente) ou **executor** (muda, roda ou coleta algo), e o tipo já traz o resto configurado. Todo agente tem uma lista de **checagens de sim ou não**; a cada entrega, um **revisor do modelo acima** do dele, sem ver o raciocínio de quem fez, confere a lista, e nas 5 primeiras entregas o agente pergunta o que melhorar: cada reclamação vira uma checagem nova. Memória, aprendizado e o resto técnico são automáticos e aparecem só no resumo; ele cria quando você aprova. Logo depois, um **ensaio**: o agente faz uma tarefa curta sem mudar nada (até US$ 0,50) e você corrige o que não gostar, direto na memória dele. Com pressa, peça "crie rápido um agente para…" e ele vai direto no Pouco. Para conferir a instalação, digite `/plugin` e veja `criar-agente` na aba Installed.

O padrão de fábrica: memória fora do projeto e que sobrevive a worktrees, faxina automática da memória a cada 1 a 5 dias, leituras no Sonnet 5.5, 100 conversas antigas, US$ 10 por ação sem perguntar se o projeto tiver custo, página HTML para acompanhar os agentes. Quem quiser decidir cada item pede "revisar configuração do criar-agente": são 2 perguntas antes de o kit ler o projeto (modelo e quantas conversas ler) e, depois da leitura, só as que fazem sentido para ele (projeto sem serviço pago não ouve pergunta de gasto, sem remote não ouve de push). As escolhas ficam em `${CLAUDE_CONFIG_DIR:-~/.claude}/criar-agente/CONFIG.local.md`, que sobrepõe o `CONFIG.md` (o padrão de fábrica) chave por chave e não se perde ao atualizar.

**Agente com horário.** Se ele deve trabalhar sozinho num horário ("todo dia às 8h", "de segunda a sexta", "a cada 4 horas"), diga isso na entrevista: o kit agenda com teto de gasto por vez e mostra a linha para você colar no agendador do sistema (ele nunca mexe no seu agendador). Se o PC estava desligado no horário, ele roda assim que ligar (ou espera o próximo, se você preferir). Precisa do quadro local e da pasta confiável; a resposta de cada vez fica num card do quadro. No painel, a página de cada agente mostra se ele está ligado, os horários, a próxima vez e a última execução, e tem os botões para ligar, desligar, agendar e excluir.

**Atualizar**: em `/plugin`, aba Installed, `criar-agente`, **Update now** (ou `claude plugin update criar-agente@criar-agente` no terminal). Depois peça ao Claude Code "atualize os agentes" para levar os scripts novos aos agentes que você já tem. O que mudou em cada versão está nas [releases](https://github.com/honacleon/dream-agent/releases).

O `kit-analista` é o agente que faz as leituras pesadas (sessões, projeto grande) num modelo mais barato (padrão: Sonnet 5.5, esforço médio), para não gastar o modelo principal nisso. A skill o copia para `~/.claude/agents/` na primeira execução e sincroniza modelo e esforço com a configuração sempre que roda.

<details><summary>Instalação manual (sem plugin: clonar e ligar a pasta como skill)</summary>

No Windows, use `python` onde este texto diz `python3` e escreva numa linha só os comandos que aqui ocupam várias (sem as `\`). O `gh` logado só é preciso se você escolher o quadro no GitHub.

Em dois passos. **1. Baixe** uma versão publicada, não a `main`:
```bash
git clone https://github.com/honacleon/dream-agent.git ~/Downloads/criar-agente
cd ~/Downloads/criar-agente && git checkout "$(git describe --tags --abbrev=0 2>/dev/null || echo main)"   # a última versão publicada; sem nenhuma ainda, a main
```
**2. Ligue a pasta como skill** e copie o `kit-analista` (sem este passo o Claude Code não enxerga o kit). Os comandos supõem o kit em `Downloads/criar-agente`; se pôs em outro lugar, troque o caminho.
```powershell
# Windows (PowerShell)
# junção (não precisa de admin): a skill aponta para esta pasta, então editar aqui já vale
New-Item -ItemType Directory -Force "$HOME\.claude\skills" | Out-Null
New-Item -ItemType Junction -Path "$HOME\.claude\skills\criar-agente" -Target "$HOME\Downloads\criar-agente"
New-Item -ItemType Directory -Force "$HOME\.claude\agents" | Out-Null
Copy-Item "$HOME\Downloads\criar-agente\templates\kit-analista.md" "$HOME\.claude\agents\"
```
```bash
# macOS / Linux / Git Bash
mkdir -p ~/.claude/skills && ln -sfn ~/Downloads/criar-agente ~/.claude/skills/criar-agente   # -sfn: refaz o link se ele já existir
mkdir -p ~/.claude/agents && cp ~/Downloads/criar-agente/templates/kit-analista.md ~/.claude/agents/
ls ~/.claude/skills/criar-agente/SKILL.md   # conferir: tem de mostrar o arquivo
```
No WSL, instale do lado em que você roda o `claude`: se é dentro do WSL, use lá o bloco do Linux.

> Use link/junção, não cópia: com cópia, o que você editar aqui não chega à skill instalada.

**Para atualizar depois**: `git fetch --tags` e `git checkout <versão>`; depois peça ao Claude Code "atualize os agentes" (ou rode `python3 ~/Downloads/criar-agente/scripts/atualizar.py`) para ver quais agentes da máquina ficaram para trás e levar os scripts novos até eles; o que mudou em cada versão está nas [releases](https://github.com/honacleon/dream-agent/releases). Atualizar não apaga as suas escolhas: elas ficam no `CONFIG.local.md`, em `${CLAUDE_CONFIG_DIR:-~/.claude}/criar-agente/CONFIG.local.md` (numa instalação antiga, na pasta do kit, fora do git), e o `CONFIG.md` que vem com o kit é só o padrão de fábrica. Se você editou o `CONFIG.md` numa versão antiga do kit, o git vai reclamar na atualização: copie-o antes para `CONFIG.local.md` (na mesma pasta), rode `git checkout CONFIG.md` e atualize.

</details>

Depois, em qualquer projeto, abra o Claude Code e peça:
> crie um agente para monitorar e corrigir os scripts de ingestão

> crie dois agentes: um que revisa PRs e outro que mantém os testes verdes

> rode o dreaming do projeto (ele também roda sozinho: ao abrir o Claude Code no projeto, se já passou o prazo, a faxina da memória começa em segundo plano)

O dreaming também olha as tarefas em que um agente errou mais de uma vez e propõe um **procedimento** (o passo a passo certo, com uma checagem de sim ou não). Só vale depois do seu ok; daí em diante o agente segue e o revisor cobra.

> que agentes eu deveria ter? (lê suas últimas 100 sessões e sugere, ou diz que não achou nada que valha)

> diagnostique o agente relatorios (funciona com agentes que você já tinha, feitos sem o kit)

> o agente meuprojeto-backtester continua usando pandas, faça a manutenção

Sem instalar também funciona: "leia `<caminho desta pasta>/SKILL.md` e crie um agente para X".

**Sem ninguém na frente** (`claude -p`): crie o agente numa sessão aberta (`claude`). Em `claude -p`, o Claude Code não deixa gravar em `.claude/` do projeto, mesmo com `--permission-mode acceptEdits`, regra de permissão explícita e a pasta marcada como confiável (testado no Claude Code 2.1.346). Por isso, num `claude -p` o kit faz a entrevista (se você não mandou as respostas no pedido, ele faz as primeiras perguntas e para; responda com `claude -p --continue "<respostas>"`) e, na hora de gravar, para e pede para você continuar na sessão aberta: `claude --continue` na pasta do projeto. Depois de criado, o agente roda em `-p` normalmente (quadro, agenda e dreaming gravam na memória, que fica fora de `.claude/agents/`).

Recomendado (uma vez por máquina), no `settings.json` da pasta de configuração do Claude Code (`~/.claude/`, ou `$CLAUDE_CONFIG_DIR` se você usa essa variável): `"cleanupPeriodDays": 3650` (valor de `mineracao.reter_historico_dias` na configuração). O padrão do Claude Code apaga o histórico de sessões com mais de 30 dias, e o histórico é a matéria-prima do kit.

## O que o kit não faz por você
Quase tudo é pergunta da configuração (`CONFIG.local.md`). Três coisas ficam com você, porque o Claude Code não deixa (ou não deveria deixar) um agente fazer:
- **Aceitar a confiança da pasta**: abra o Claude Code na pasta do projeto uma vez e aceite o aviso. Sem isso, as travas e o commit da memória do agente não rodam. O validador avisa se faltar.
- **Passar por cima de uma proibição**: quando a trava barrar algo que você quer mesmo fazer, digite `! <comando>` no prompt (o que você digita não passa pela trava), ou tire a regra de `.claude/hooks/guarda_config.json`.
- **Enviar para fora** (push e PR: mandar código ao GitHub e pedir a revisão dele): segue o que você respondeu em "publicar fora do computador"; push forçado e push direto em branch protegida (`main`, `master`, `production`, `prod`) o agente nunca faz.

O resto aparece como linha para você aprovar junto com a entrevista: nome e e-mail do git da memória quando faltarem (`git.identidade_faltando`) e o commit dos arquivos criados (`git.versionar_gerados`). Também viram linha, com o palpite, quando cabem: travar também a sessão principal (`autonomia.guarda_sessao`) e guardar o histórico por mais tempo (`cleanupPeriodDays`, acima). Commitar a memória em branch de teste (`memoria.commit_em_branch_teste`) só muda na configuração.

## O que tem aqui
| Arquivo | Para quê | Quem edita |
|---|---|---|
| `SKILL.md` | Roteiro que o Claude segue: os modos (criar, diagnosticar, manutenção, atualizar todos, sugerir, dreaming, configuração) e as 8 fases da criação (0 a 7) | humano |
| `PRINCIPIOS.md` | Regras inegociáveis, herdadas por todo agente (edite para as suas) | **humano** |
| `CONFIG.md` | Os botões no padrão de fábrica: modelos, nº de sessões, memória, dreaming, tetos de gasto, modo teste. As suas escolhas ficam no `CONFIG.local.md`, em `${CLAUDE_CONFIG_DIR:-~/.claude}/criar-agente/CONFIG.local.md`, que sobrepõe este chave por chave (o que faltar lá vale o daqui) | ninguém (você edita o `CONFIG.local.md`) |
| `guias/00..10` | Os guias. De 00 a 07, como criar: configuração, ler projeto, minerar, entrevistar, autonomia, memória, dreaming, checklist | humano |
| `guias/08-diagnosticar.md` | Raio-x de qualquer agente (15 itens) e tunagem para o padrão do kit, preservando as regras de negócio | humano |
| `guias/09-manutencao.md` | Ajustes em agentes do kit: achar a causa do erro e mexer no menor lugar possível | humano |
| `guias/10-sugerir.md` | Descobre agentes que valem a pena a partir do seu histórico (ou responde que nada vale) | humano |
| `templates/` | Modelo do agente, relatório de diagnóstico, do `MEMORY.md`, da ficha da entrevista e o `kit-analista` (leitor de volume) | humano |
| `scripts/minerar_sessoes.py` | Junta as últimas N sessões do projeto (inclusive das worktrees, as cópias de trabalho do git, e dos clones) em digests (resumos) enxutos. Com `--todos`: todos os projetos. Com `--agente <nome>`: cada chamada do agente e a sua reação logo depois | — |
| `scripts/atualizar.py` | Lista as pastas da máquina com agentes do kit (procura nas pastas onde o Claude Code já abriu sessão e, se você usa o `herdr`, nas sessões dele) e o que ficou para trás (scripts copiados, partes novas do texto). `--aplicar <pasta>` recopia os scripts, roda os autotestes e commita na branch da pasta (nunca na padrão) | — |
| `scripts/guarda.py` | Hook (comando que o Claude Code roda sozinho a cada ação) que bloqueia ações destrutivas (Bash, Edit, Write, MultiEdit, NotebookEdit, Read, Grep). Igual em todo projeto; as regras do projeto ficam em `.claude/hooks/guarda_config.json` | humano (o `guarda_config.json`) |
| `scripts/quadro_local.py` | Quadro em arquivos locais, com uma página que se atualiza sozinha (nível `html`: só leitura, sem conta nem login). Tem os comandos do quadro do GitHub e mais alguns (`comentar`, `status`, `servir`, `pedir`, `nota`, `agendar`, `agenda`, `desagendar`, `tique`).<br>**Nota numa entrega**: nos cards com resposta do agente, 👍 ou 👎 (com um comentário, se quiser) na página do `servir`, ou `quadro.py nota <chave> bom\|ruim [comentário]`. A nota vai na hora para a memória do agente, com as suas palavras: 👎 com comentário vira regra, 👎 sem comentário vira erro a descobrir, 👍 vira um jeito a manter. Mudou de ideia? Dê outra nota no mesmo card: a nova troca a anterior, também na memória. Só no quadro local; o quadro do GitHub não tem nota nesta versão.<br>`python3 <pasta do kit>/scripts/quadro_local.py servir --global [porta]` (`<pasta do kit>` = onde o kit está: no plugin, a pasta da versão mais nova em `ls -d ~/.claude/plugins/cache/criar-agente/criar-agente/*`; na instalação manual, `~/Downloads/criar-agente`) liga o **painel de todos os projetos** numa página só (abra o endereço completo que ele imprime; a porta padrão é 8765): projetos na barra lateral e, em cada um, as telas Status, Agentes e Quadro; os projetos vêm das mesmas pastas que o `atualizar.py` lista.<br>Ele mostra os agentes de cada projeto (o que fazem, regras, memória, últimas atividades; dá para **editar** ali mesmo as seções `##` do agente, os arquivos de memória e o formato do relatório, com prévia do que muda, confirmação e commit, e depois **alinhar** a guarda ao texto; a apresentação do topo e o cabeçalho (frontmatter) se mudam no arquivo), o **status** (o relatório do dia de cada agente, no formato que você define por projeto, com link para o card de cada pendência, filtro por agente e por dia: os relatórios antigos ficam guardados) e os cards de cada projeto que usa o quadro local | — |
| `scripts/quadro.py` | Quadro no GitHub Projects (nível `github`; a escolha do nível é perguntada uma vez por projeto): colunas Precisa de você · Aguardando agente · A fazer · Fazendo · Feito; cada card é uma issue de um repositório privado e vocês conversam nos comentários (você comenta, ele marca 👀 e responde; volta para Precisa de você até resolver). `pedidos` move o card que você comentou (vigia opcional de 5 em 5 min); `--autoteste` confere a lógica sem tocar no GitHub | — |
| `scripts/commit_memoria.sh` | Hook que commita a memória do agente e nunca falha calado | — |
| `scripts/memoria.py` | Memória entre agentes: mural do projeto, "o que mudou desde a minha última execução" (todos os commits, não só os últimos), trava que não deixa o agente terminar sem anotar, e o gatilho que roda o dreaming sozinho quando vence | — |
| `scripts/validar_agente.py` | Valida o agente gerado rodando os hooks de verdade | — |
| `referencias/` | Palestra da Lamis, docs da Anthropic, notas do Claude Code e do ai-memory | — |

## Onde ficam as coisas que o kit cria
- Agente: `<projeto>/.claude/agents/<projeto>-<funcao>.md`
- Memória do agente (o escopo diz onde ela mora): escopo `user` → `~/.claude/agent-memory/<projeto>-<funcao>/` (fora do repo → **a mesma em todas as worktrees**); escopo `project` → `<projeto>/.claude/agent-memory/<projeto>-<funcao>/` (no git do projeto, segue a branch). Versionada em git nos dois casos.
- Quadro (se escolhido): `<projeto>/.claude/quadro.py` e `<projeto>/.claude/quadro.json` (título do Project e repositório dos cards); o Project e o repositório `<projeto>-quadro` ficam na sua conta do GitHub, privados.
- Hooks: `<projeto>/.claude/hooks/guarda.py` (bloqueia o destrutivo; `--autoteste`) e `commit_memoria.sh` (commit da memória; falha vira `ERRO_COMMIT`). Versione junto com o agente.
- Validador: `python3 scripts/validar_agente.py <agente.md> --kit <kit>` roda os hooks de verdade e confere o resto.

> `~/.claude` = `$CLAUDE_CONFIG_DIR` quando essa variável estiver definida.

## Para mudar o comportamento de todos os agentes futuros
Números, modelos e liga/desliga: `CONFIG.local.md` (ou peça "revisar configuração"). Regras de comportamento: `PRINCIPIOS.md`. Estrutura do agente: `templates/agente.md`. Para mudar um agente que já existe, peça "ajuste o agente X: …" (modo manutenção: faz backup e confere que nenhuma regra sua se perdeu); editar o `.md` dele à mão também funciona.
