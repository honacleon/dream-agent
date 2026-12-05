# Desenho: acompanhamento em três níveis e tarefas pelo quadro

Data: 2026-11-29 · Estado: aprovado pelo dono · Em construção (etapas no fim).

> **Registro histórico do desenho.** Este documento guarda o que foi planejado, não o que o kit faz hoje. O comportamento vigente é o do `scripts/quadro_local.py` (os comandos estão no cabeçalho dele), do `CONFIG.md` e dos guias 00 e 07. O que foi desenhado e não existe está marcado com "(não implementado)".

## Intenção
Depois de criar os agentes, o usuário deixa de ser o desenvolvedor e passa a ser o gerente do produto: vê os agentes trabalhando, lê os relatos, pede correções e tarefas novas, decide o que só ele pode decidir e aprova o que entra no projeto. Tudo configurado uma vez, nas perguntas iniciais.

## Os três níveis (a complexidade cresce com a interação)
| Nível | `quadro.usar` | O que faz | Para quê |
|---|---|---|---|
| HTML | `html` | Página que se atualiza sozinha. Só leitura. | Ver status e relatos |
| GitHub | `github` | O quadro de hoje (`scripts/quadro.py`): comentário no card, o agente responde quando roda | Tarefas agendadas; funciona no celular |
| Localhost | `local` | Página interativa: pedir tarefa, responder dúvida, receber entrega, pedir alteração, desfazer (entrega e desfazer: não implementados) | Tarefas pontuais, na hora |
`nao` = sem quadro. HTML e localhost são a **mesma página sobre os mesmos arquivos**; a diferença é o servidor estar ligado.

## Duas faixas de trabalho
| | Rotina | Pontual |
|---|---|---|
| Quem define | o usuário, uma vez | o usuário, a cada card |
| Modelo e esforço | fixos | escolhidos no card |
| Permissões | lista fixa | amplas, dentro de uma worktree |
| Disparo | relógio | o pedido no card |
| Entrega | registro no card | PR para aprovar |
| Dúvidas | não deveria ter; falha vira card | muitas; viram cards e o agente retoma |
**Esta versão constrói só a faixa pontual.** Rotina com horário fica para depois (o dono já resolve à mão em outro projeto).

## Objetivos
- Os agentes funcionam com o servidor desligado (o quadro nunca bloqueia o trabalho).
- Nada chega à branch principal sem aprovação do usuário (PR).
- Pedido com PC desligado ou servidor fechado não se perde: roda na próxima oportunidade.
- Um formato de card só, uma página só, a mesma interface de comandos que o agente já usa.

## Fora desta versão
Rotina agendada; formulário de dúvida no GitHub; acesso pelo celular ao quadro local; mais de um usuário.

## O que seria fracasso mesmo funcionando
- Virar um gerenciador de projetos (campos, filtros, configurações) em vez de um quadro de cinco colunas.
- Uma página local que qualquer site aberto no navegador consegue comandar.
- O usuário ter de escrever lista de permissões para pedir uma tarefa nova.

## Peças

### 1. Cards em arquivo
`<pasta comum>/quadro/<chave>.json`, um arquivo por card (duas sessões não se atropelam). Fica na pasta comum do projeto (guia 05): fora do repositório no escopo `user`, então a worktree da tarefa enxerga o mesmo quadro.
Campos: `chave`, `tipo` (`relato` | `pedido` | `pergunta`), `coluna`, `agente`, `titulo`, `voce`, `situacao`, `eventos[]` (quem, quando, texto), e conforme o tipo:
- `pedido`: `modelo`, `esforco`, `teto_usd`, `env` (sim/não), `plano_primeiro` (sim/não).
- `execucao`: `sessao`, `worktree`, `branch`, `pr`, `custo_usd`, `estado`.
- `pergunta`: `pai`, `opcoes[]` (título, explicação), `recomendada`, `resposta`, `comentario`.
- `entrega`: `resumo`, `arquivos[]`.
Colunas iguais às de hoje (`Precisa de você · Aguardando agente · A fazer · Fazendo · Feito`) mais `Desfeito`.

### 2. `scripts/quadro_local.py` (só stdlib)
Mesmos comandos do `quadro.py` do GitHub (`criar`, `ver`, `card`, `pedidos`, `faxina`, `--autoteste`), com o mesmo controle otimista por hash, mais: `pergunta`, `servir`, `despachar` e, depois deste desenho, `comentar`, `pedir`, `status` e `status-modelo`. `entrega` e `desfazer` não foram implementados: o script não aceita esses comandos. Na geração (guia 07, 4b) o kit copia para `<projeto>/.claude/quadro.py` o script do nível escolhido; o texto "Quadro" do template do agente não muda de comando. Toda escrita regera `<pasta comum>/quadro/quadro.html`.

### 3. A página
Um arquivo HTML com o JavaScript embutido. Aberta como arquivo: dados embutidos, recarrega a cada 5 s, sem formulários. Servida: busca os cards a cada 2 s e mostra os formulários (novo pedido, comentário, resposta de dúvida, aprovar plano, desfazer, parar).

### 4. O servidor (`quadro.py servir`)
`http.server` em `127.0.0.1`, porta configurável. O usuário liga quando quer o painel interativo. **Segurança obrigatória**: código secreto aleatório, novo a cada vez que o servidor liga e guardado só na memória dele, exigido em toda leitura e escrita; recusa de pedido com `Origin` ou `Host` diferente do próprio endereço. Ligado, o servidor também roda o despachante a cada 2 s.

### 5. O despachante (`quadro.py despachar`)
Para cada card em `Aguardando agente` com pedido ou resposta nova, uma execução por agente por vez:
1. Primeira vez: `git worktree add <projeto>/.claude/worktrees/<chave> -b tarefa/<chave>`. Com `env` ligado, copia o `.env` para a worktree (disponível para os programas que o agente roda; mostrar o conteúdo e commitar continuam bloqueados pela guarda).
2. Roda, com a worktree como pasta de trabalho:
   `claude -p "<pedido ou resposta>" --agent <agente> --model <modelo> --effort <esforco> --max-budget-usd <teto> --permission-mode acceptEdits --allowedTools Bash Read Edit Write Grep Glob Agent --permission-prompts none --output-format json` (da segunda vez em diante, `--resume <sessao>`).
3. Ao terminar: grava `sessao` e `custo_usd` no card. Se o agente não moveu o card, o despachante move para `Precisa de você` com o fim da resposta: nunca fica mudo.
Gatilhos: o servidor (na hora); o hook `SessionStart` que já existe para o dreaming (pendentes rodam ao abrir o Claude Code no projeto); o agendador do sistema (ritmo `agendado`: não implementado, não há chave `quadro.ritmo`). A mesma guarda contra recursão e a mesma trava do dreaming.

A proteção da tarefa pontual não é uma lista prévia: é a worktree (isola), o PR (única saída) e a guarda (piso: bloqueia o 🔴 mesmo com tudo liberado).

### 6. Dúvidas
O agente abre **uma dúvida por card**: `quadro.py pergunta <chave do pedido> "<pergunta>" --opcao "<título>|<explicação>" … --recomendo <n>`. Na página vira lista de seleção com campo de comentário. O agente segue no que não depende da resposta e pode ter várias dúvidas abertas; só para quando tudo o que resta depende do usuário. Respondidas as dúvidas, o pedido volta para `Aguardando agente` e o despachante retoma a mesma sessão com as respostas. Se a sessão não puder ser retomada, o `tarefas/<slug>.md` da memória guarda o plano e o ponto de parada.
Com `plano_primeiro` ligado (padrão), a primeira execução entrega só o plano e as dúvidas iniciais; o código começa depois do "aprovar plano".

### 7. Entrega (não implementado)
`quadro.py entrega <chave> "<resumo>"`: o agente já commitou e deu push na `tarefa/<chave>`; o script abre o PR (`gh pr create`) se houver remote e `gh`, lista os arquivos alterados (`git diff --name-status <base>...HEAD`), monta o link de cada um para o editor (`quadro.editor`: `vscode://file/…`; no WSL, `vscode://vscode-remote/wsl+<distro>/…`) e põe o card em `Precisa de você` com resumo, testes rodados, o que ficou de fora, custo e link do PR. Sem remote: entrega a branch e mostra o diff na página.
Comentário num card entregue = novo pedido em cima do que foi feito: mesma sessão, mesma worktree, mesmo PR.

### 8. Desfazer (não implementado)
`quadro.py desfazer <chave>` (a página pede confirmação: não tem volta): PR aberto → fecha e apaga a branch remota; apaga a branch local e remove a worktree; card vai para `Desfeito` com o registro mantido. PR já aceito → abre um PR de reversão em vez de apagar.

## Perguntas iniciais novas (guia 00, depois da leitura do projeto)
- **Onde acompanhar** (`quadro.usar`): `nao`, `html`, `github`, `local`, cada um explicado com o que dá para fazer. Pulos: sem `gh` logado, a opção GitHub não aparece; sem git, o máximo é `html` (tarefa pontual precisa de worktree).
- **Quando o agente atende um pedido** (`quadro.ritmo`, só no nível `local`): `na_hora`, `agendado` (a cada N minutos) ou `sessao` (ao abrir o Claude Code). (Não implementado: a chave não existe no `CONFIG.md`. O pedido roda com o servidor ligado ou com `quadro.py despachar`.)
- **Padrões do card** (`quadro.modelo_padrao`, `quadro.esforco_padrao`, `quadro.teto_usd_padrao`, `quadro.plano_primeiro`): uma pergunta só; o usuário muda em cada card. (Não implementado como chaves: do `CONFIG.md` só vem o teto, em `quadro.teto_pedido`; modelo, esforço e plano são escolhidos em cada pedido, na página ou com `--modelo`, `--esforco`, `--sem-plano`.)
- **Editor** (`quadro.editor`): pulada se o kit achar `code` ou `cursor` no PATH. (Não implementado: a chave não existe; era parte da entrega.)

## Ligação com a memória
Uma tarefa despachada é uma execução normal do agente: `novidades` ao começar, mural, arquivo de tarefa, diário. A trava do diário hoje lê `agent_transcript_path`, que só existe quando o agente roda como subagente; rodando com `--agent` o evento é `Stop` e o campo é `transcript_path`: o `memoria.py parar` precisa aceitar os dois. As pendências do dreaming automático passam a virar cards também no quadro local.

## Ordem de construção
1. Cards em arquivo, comandos iguais aos do GitHub, página só leitura (nível HTML completo).
2. Servidor com código secreto e comentários.
3. Despachante: pedido, worktree, retomada.
4. Dúvidas em card e plano primeiro.
5. Entrega com PR, arquivos e links; novo pedido em cima.
6. Desfazer.
7. Perguntas iniciais, guia 07, validador, template do agente.

## Decisões tomadas depois da revisão (minhas; o dono pode trocar)
- **Arquivos do agente fora do git**: o nível `local` exige agente, hooks e `quadro.py` commitados. Se não estiverem, o despachante não roda e abre um card "commite os arquivos do agente" (a worktree nasceria sem agente e sem guarda).
- **Escopo `project` da memória**: o quadro é sempre resolvido pela checkout principal (1ª linha de `git worktree list`), então a worktree da tarefa enxerga o mesmo quadro nos dois escopos.
- **Branch base**: a branch padrão do remoto, atualizada antes de criar a worktree; sem remote, a branch atual da checkout principal. É a base do diff e o alvo do PR.
- **Depois da entrega (com remote)**: o usuário aceita o PR no GitHub; o despachante vê o PR aceito, move o card para `Feito` e remove worktree e branch local.
- **Trava**: uma execução por agente por vez, com trava própria por agente (não é a do dreaming; dreaming e tarefas podem rodar juntos; não há limite de tentativas por dia).
- **Comandos que só o usuário chama**: `servir`, `despachar`, `desfazer` e `aceitar` (os dois últimos não implementados) entram no `guarda_config.json` como bloqueados para os agentes. `desfazer` descarta também o que estiver sem commit na worktree, depois de listar na confirmação.
- **Teto de gasto**: `teto_usd` é do card inteiro, somando as retomadas; o despachante passa o que resta em `--max-budget-usd`. Esgotou: card em `Precisa de você` perguntando se aumenta. (Depende de medir se `total_cost_usd` é por execução ou acumulado.) Tetos de serviço pago da política do agente continuam valendo: viram dúvida.
- **Nível por projeto**: o primeiro agente do projeto decide; os seguintes herdam sem pergunta. `sim` salvo de versões antigas vale como `github`. Agente `usuario` não usa o quadro local.
- **Pedido pontual e a política do agente**: pedir a tarefa autoriza push da `tarefa/<chave>` e abertura do PR, mesmo com `autonomia.push_e_pr` = `pergunta` (é a entrega). O 🔴 da guarda nunca é sobreposto.

## Decidido pelo dono em 2026-11-29
1. **Pedido fora da área dos especialistas**: ao escolher o nível `local`, o kit cria um agente generalista `<projeto>-dev`, que lê as regras comuns e o mural. Pedido dentro da área de um especialista vai para o especialista.
2. **Repositório remoto é exigido** para o nível `local`: o kit pede e ajuda a criar. Só se o usuário disser que não tem mesmo, a página ganha o botão "Aceitar", que faz o merge local na branch base (executado pelo servidor, por ordem do usuário, nunca pelo agente).

## Fica para quem construir
Aparência da página; nomes dos endpoints; formato exato do texto que o despachante passa ao agente; como a página mostra o diff quando não há remote.

## Estado
- Prontos: cards em arquivo, a página (nível `html`), o servidor (`servir`), o despachante, as dúvidas em card com aprovação do plano, e o painel de todos os projetos (`servir --global`).
- O nível `local` é oferecido nas perguntas iniciais (guia 00, passo 4; guia 07, passo 4b), com o teto de gasto por pedido.
- Não começados: entrega com PR e links, desfazer.
