# 06 · Dreaming (consolidação periódica do projeto)

Na sessão, cada agente grava memória de forma local e incremental. Com o tempo isso acumula duplicatas, contradições e coisas obsoletas, e um agente, focado na própria tarefa, não enxerga o que os outros mudaram. O dreaming é o "cérebro" do projeto: de tempos em tempos olha tudo de cima (todos os agentes, o mural, o código, as conversas), limpa, e leva a cada agente o que mudou no corpo e o afeta.

**É um dreaming por projeto, não por agente.** "Rode o dreaming do agente X" roda o do projeto do agente X.

**Qual `<projeto>` e qual `<escopo>`** (quando o pedido não diz): `<projeto>` é o prefixo dos agentes do projeto, o mesmo de `<projeto>-comum/`; por padrão, o nome da pasta da checkout principal (1ª linha de `git worktree list`) em minúsculas, com `-` no lugar do que não é letra nem número. `<escopo>` é o `memory:` do frontmatter desses agentes (`.claude/agents/<projeto>-*.md`). Confira que `<projeto>-comum/` existe na pasta da memória desse escopo (guia 05). Agentes com escopos diferentes: um dreaming por escopo. Sem pasta comum (projeto sem agente do kit): não há o que consolidar; diga isso e pare. Com `configuracao.feita` = `nao`, não faça as perguntas de configuração: use o padrão de fábrica e avise em uma linha.

Versão oficial via API: Dreams do Claude Managed Agents (https://platform.claude.com/docs/pt-BR/managed-agents/dreams). Aqui fazemos o equivalente local, com arquivos.

## Quando roda
- **Sozinho, quando vence** (padrão). O hook `SessionStart` do projeto (`memoria.py gatilho`, guia 07 passo 4c) confere a cada sessão aberta no projeto e, se venceu, dispara o dreaming em segundo plano, sem ninguém na frente (`claude -p`). Não depende de horário: se o computador estava desligado, roda na próxima vez que o Claude Code for aberto no projeto. Projeto parado não roda (e não gasta).
- **Quando o usuário pedir** ("rode o dreaming do projeto", "consolide a memória"), a qualquer momento.

**Vence** contando desde a última consolidação (`dreaming.json` da pasta comum):
- nunca antes de `dreaming.min_dias` dias;
- com `dreaming.max_diarios` diários novos, somando todos os agentes do projeto;
- ou aos `dreaming.max_dias` dias, desde que haja pelo menos `dreaming.min_diarios` diários novos.
`dreaming.max_dias` = 0 desliga o automático. Uma tentativa automática por dia, no máximo; se falhar, fica registrado e aparece no status.

## Status (como saber o que aconteceu)
- `python3 <kit>/scripts/memoria.py status <projeto> <escopo>`: última consolidação, diários novos, quando vence, se a última tentativa automática falhou.
- Todo agente mostra essa linha ao começar (`memoria.py novidades`) e avisa no resumo final se há pendências ou falha.
- `<pasta comum>/dreaming.log`: início, saída e fim de cada execução automática.
- `<pasta comum>/pendencias.md`: o que espera decisão do usuário. Com quadro (guia 07, 4b), cada pendência também vira card em `Precisa de você`.
- `git log` do repositório da memória: um commit por dreaming, `dreaming <projeto> <data>: +N ~M -K`.

## Entradas
> Os passos mecânicos são subcomandos de `memoria.py` (o do kit, `<kit>/scripts/memoria.py`, ou a cópia em `.claude/hooks/`): `snapshot`, `codigo`, `minerar`, `arquivar-diarios`, `consolidado`, todos com `<projeto> <escopo>`. No modo automático são os **únicos** comandos de shell liberados; o resto é ler e editar arquivos.
1. A **pasta comum** do projeto (`<projeto>-comum/`: `mural.md`, `regras.md`, `pendencias.md`) e a memória de **cada agente** do projeto (guia 05; sem `arquivo/`).
2. Os `diario/` de todos os agentes (o que está lá ainda não foi consolidado) e os `tarefas/` abertos.
3. **O código**: `memoria.py codigo <projeto> <escopo>` (o `git log --stat` da checkout principal desde a última consolidação). É o que pega regra de negócio que mudou sem ninguém falar dela numa conversa.
4. As sessões do projeto desde a última consolidação: `memoria.py minerar <projeto> <escopo>` (roda o `minerar_sessoes.py` com os valores do CONFIG, pega worktrees e clones, e põe os digests em `<pasta comum>/.rascunho/mineracao/`). Sem sessão nova com mensagens, o script avisa e sai: consolide com o resto.

## Passos
1. **Snapshot** (ponto de restauração): `memoria.py snapshot <projeto> <escopo>` (commita cada agente e a pasta comum, um por um, e diz se algum falhou). Se algum falhou, resolva antes de mexer. Exceções: (a) `memoria.git` = `nao`: o snapshot é uma cópia das pastas na pasta de rascunho da sessão, e o passo 6 termina sem commit; (b) escopo `project` em HEAD destacado, ou em branch de teste (`teste/*`, `test/*`, `sandbox/*`) com `memoria.commit_em_branch_teste` = `nao`: o commit é recusado de propósito; peça ao usuário para voltar à branch de trabalho (no modo automático: registre em `dreaming.log` e pare).
2. **Minerar** as sessões novas (`memoria.py minerar …`) e ver o código (`memoria.py codigo …`).
3. **Analisar** (abaixo de `mineracao.minimo_paralelo` sessões, leia você mesmo; senão, em paralelo): o `kit-analista` (`modelo.leitura`), um por digest, com o prompt do guia 02, acrescentando:
   > "Compare com a memória em <pastas dos agentes e pasta comum>. Arquivos alterados no período: <lista do git log --stat>. Aponte: (a) o que é novo, (b) o que contradiz a memória e qual é mais recente, (c) erros que se repetiram apesar de já estarem em erros-conhecidos.md, (d) itens da memória que nunca foram relevantes nessas sessões, (e) itens da memória que citam arquivo alterado no período e podem estar velhos, (f) para cada linha do mural, quais agentes ela afeta, (g) tipo de tarefa em que o mesmo agente errou ou foi corrigido pelo dono `memoria.promover_apos`+ vezes (nestas sessões ou somando as ocorrências de erros-conhecidos.md): qual tarefa, o que deu errado em cada vez, e os passos que deram certo no fim, (h) quais arquivos de `procedimentos/` cada sessão abriu."
4. **Propor** (você, orquestrador, em `modelo.julgamento`), em 6 grupos:
   - **Distribuir**: cada linha do mural vira entrada na memória dos agentes que ela afeta (com a data e o agente de origem). O que vale para todos vai para `regras.md` da pasta comum. Linha distribuída sai do `mural.md` para `arquivo/mural.md`.
   - **Mesclar**: duplicatas viram uma entrada. A mesma regra em três agentes vira uma só na pasta comum.
   - **Substituir**: regra antiga → `arquivo/`, nova entra com data. Inclui o que o código desmentiu (item e do passo 3): confira no código antes de propor.
   - **Promover**: erro/regra que se repetiu sobe para o "Nunca esquecer" do `MEMORY.md` do agente; erro que se repetiu **mesmo já registrado** precisa de entrada reescrita, mais explícita.
   - **Podar**: itens sem uso e sem valor provável → `arquivo/`. Diários já consolidados → `arquivo/diario/` (`memoria.py arquivar-diarios <projeto> <escopo>` move todos de uma vez; rode depois de ter lido todos). Arquivos de `tarefas/` de tarefa encerrada → `arquivo/tarefas/`.
   - **Procedimento** (seção "Procedimentos", abaixo): tarefa em que o agente errou ou foi corrigido `memoria.promover_apos`+ vezes (item g) ganha proposta de passo a passo; procedimento sem uso ou desmentido pelo código ganha proposta de arquivar.
5. **Aprovar**:
   - Aplica direto (🟢): o que estiver em `dreaming.aplicar_sozinho` (padrão: mesclar duplicatas, incrementar contadores, mover diários consolidados, atualizar "Estado atual" e `regras_do_dono`), **distribuir o mural** (é só levar o aviso de um agente aos outros, com a origem) e a data da consolidação.
   - `regras_do_dono`: regra, correção, preferência ou mudança de ideia que o **dono disse com as palavras dele** numa sessão (mensagem do usuário no digest, não dedução sua) entra na memória do agente da área (`regras.md`/`preferencias.md`; vale para todos → `regras.md` comum) com `- [data | usuário] "<palavras dele>"`. Se substitui uma regra antiga, mesmo só em parte ("continua centavos, mas agora com a classe Dinheiro"), as duas viram uma regra só, a antiga vai para `arquivo/` com a data da troca: nunca ficam duas regras vigentes sobre o mesmo assunto. Já registrada igual: nada a fazer. Se contradiz o texto do prompt do agente (seção "Regras do negócio"), a memória vale (o prompt já diz isso): não proponha editar o prompt por causa disso. Nunca mexe em autonomia, dinheiro ou proibições 🔴 (essas continuam 🟠). Avise no relatório e no mural (`memoria.py mural`) o que aprendeu, uma linha por regra, com "para desfazer, peça 'desfaça a regra X'".
   - Nota do dono no quadro local (👎 com comentário, guia 05): o quadro já gravou como regra na memória do agente; no dreaming ela é regra do dono como as outras.
   - Pede aprovação (🟠), numa pergunta só com a lista: regras que **você deduziu** sem o dono dizer, substituições que o dono não pediu, poda de regras, **criar, mudar ou arquivar procedimento** (mostre o procedimento inteiro, não só o título), qualquer mudança de autonomia (essa última é sempre **proposta para o humano editar** o arquivo do agente).
6. **Aplicar e registrar**: cada `MEMORY.md` dentro do limite e com "Última consolidação: <data>"; por último, **depois de toda edição** (inclusive a linha de pendências no `MEMORY.md`: o que for escrito depois fica fora do commit), `memoria.py consolidado <projeto> <escopo> "+N ~M -K"` (N = itens novos, M = alterados/mesclados/distribuídos, K = movidos para `arquivo/`): grava a data em `dreaming.json` (é o que o gatilho e o status leem; sem isso o automático conta como falha), apaga os digests e faz o commit `dreaming <projeto> <data>: +N ~M -K` das pastas dos agentes e da comum. Não edite o `dreaming.json` à mão. Agente `usuario`: minere todos os projetos onde ele trabalhou (`--repo A --repo B`, a lista está em `projetos/` da memória). O dreaming não edita o `.md` do agente: regra e preferência nova vivem na memória, que vale mais do que a seção "Regras do negócio" do prompt. Só proponha editar o `.md` quando mudar autonomia, ferramentas ou o que o agente faz.
7. **Relatório curto** ao usuário: o que mudou por agente, o que foi distribuído do mural, o que precisa de decisão dele. O que o agente aprende mora na memória dele: não sugira copiar regras para o `CLAUDE.md` nem para o prompt do agente (o prompt já manda valer a memória). (Os digests já foram apagados pelo `consolidado`.)

## Procedimentos (a tarefa em que o agente errou vira passo a passo)
Uma nota em `erros-conhecidos.md` diz o que deu errado; um procedimento diz **como fazer a tarefa inteira do jeito certo**, e o revisor cobra. O agente não escreve o próprio procedimento (quem errou não confere a própria regra): o dreaming propõe, o dono aprova.
- **Quando propor**: item (g) do passo 3. Um erro só, ou erro que a nota já resolveu (não se repetiu depois de registrado), não vira procedimento. Tarefa que já tem procedimento e o erro voltou: proponha **reescrever** o procedimento, não criar outro.
- **O que propor** (o arquivo inteiro, no formato do guia 05): `Quando usar` (o tipo de tarefa, em uma linha que o agente reconheça ao receber o pedido), os passos tirados do que **deu certo** nas sessões (não do que você acha que daria), e **uma** `Checagem` de sim ou não que um revisor consegue conferir sem ter visto o trabalho (guia 03, "Tirar a nuance"). Sem evidência dos passos nas sessões: não proponha.
- **Aprovado**: grave `procedimentos/<slug>.md` na memória do agente e uma linha no "Mapa" do `MEMORY.md` dele. Não copie a checagem para `checagens.md`: o revisor lê direto do procedimento, e arquivar o arquivo tira a checagem junto. A nota do erro em `erros-conhecidos.md` ganha "→ procedimentos/<slug>.md".
- **Uso** (🟢, é contador): a cada consolidação, em cada procedimento, atualize `- Consolidações sem uso: n` (zera se alguma sessão do período abriu o arquivo, item h; senão soma 1).
- **Arquivar** (🟠): com 3 consolidações sem uso, ou quando o código que os passos citam mudou (item e) e os passos não valem mais, proponha mover para `arquivo/procedimentos/` (ou reescrever, se a tarefa continua existindo).
- O dono pode pedir a qualquer hora ("crie um procedimento para X", "desfaça o procedimento Y"): é o mesmo formato, já aprovado.

## Modo automático (sem ninguém na frente)
É o mesmo roteiro, com estas diferenças:
- **Não pergunte nada.** Aplique só o 🟢 do passo 5.
- **Não sincronize o `kit-analista`** (SKILL.md, passo 2): a sessão automática não pode escrever em `agents/`. Use o que existir; se não existir, leia você mesmo os digests.
- Cada item 🟠 vira uma linha em `<pasta comum>/pendencias.md`: `- [AAAA-MM-DD] <o que proponho> · por quê: <evidência> · afeta: <agentes>`. Não aplique. Procedimento proposto: o texto inteiro vai para `<pasta comum>/.propostas/<agente>-<slug>.md` (fora da memória do agente, então ainda não vale) e a linha da pendência aponta para ele. Se o projeto tem quadro (`.claude/quadro.py`), crie também um card em `Precisa de você` para o conjunto (um card por dreaming, com a lista).
- O relatório do passo 7 é a sua resposta final: ela vai para o `dreaming.log`.
- Falhou no meio? Não rode o `consolidado`; escreva a causa na resposta. O snapshot do passo 1 permite voltar (`git -C <repo da memória> log`).

**Resolver pendências**: quando o usuário abrir uma sessão e pedir ("resolva as pendências do dreaming"), ou responder no card do quadro, faça a pergunta do passo 5 com a lista de `pendencias.md`, aplique o que for aprovado e tire as linhas resolvidas (aprovadas ou recusadas) do arquivo. Procedimento aprovado: mova de `.propostas/` para `procedimentos/` do agente; recusado: apague a proposta.

## Direcionamento
O usuário pode dar foco ("foque nos erros de deploy", "ignore o módulo legado"). Isso entra no prompt dos subagentes do passo 3, como as `instructions` do dream oficial: orienta o que ler com atenção e o que descartar.

## Custo
Proporcional ao número de sessões e de agentes. O teto é `dreaming.max_sessoes`. As sessões do projeto são mineradas uma vez para todos os agentes, não uma vez por agente. O automático gasta sem o usuário pedir: é o que `dreaming.min_dias`, `dreaming.max_dias` e os dois limites de diários controlam.
