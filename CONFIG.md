# Configuração do kit

> **Arquivo do humano.** Mude o valor em **negrito** e salve. O Claude lê este arquivo no início de toda execução do kit, e este valor vale mais do que qualquer número escrito nos guias.
> Formato: `chave`: **valor**, seguido do que a chave faz. Não renomeie as chaves.
> Você não precisa editar à mão: ao criar um agente, o Claude pergunta se você quer configurar (perguntas uma por uma, com explicação), usar o padrão de fábrica (tabela no `guias/00-configuracao.md`) ou manter o que já está salvo, e grava aqui. Para refazer, peça "revisar configuração".
> O que muda aqui afeta os **próximos** agentes e dreamings. Agentes já criados não mudam sozinhos: peça "aplique o CONFIG no agente X".

## Estado
- `configuracao.feita`: **2026-11-27**: `nao` = ainda não configurado (qualquer modo do kit começa pela configuração). Uma data = configurado por você; `<data> (padrão)` = você escolheu o padrão de fábrica. Com data, só a criação de agente oferece mudar.

## Modelos
- `modelo.leitura`: **claude-haiku-5-5**: quem faz as leituras pesadas (mineração, dreaming, projeto grande). Opções: um ID de modelo ou `sonnet`, `opus`, `haiku`.
- `esforco.leitura`: **medium**: esforço do leitor. Opções: `low`, `medium`, `high`.
- `modelo.julgamento`: **sessao**: quem consolida, decide o que vira regra e escreve o agente. `sessao` = o modelo da sessão principal.
- `modelo.agente_padrao`: **inherit**: modelo sugerido para os agentes criados (a entrevista pode mudar). `inherit` = usa o da sessão.
- `esforco.agente_padrao`: **high**: esforço sugerido para os agentes criados.

## Mineração do histórico
- `mineracao.sessoes`: **100**: quantas sessões mais recentes ler na criação de um agente.
- `mineracao.por_lote`: **20**: sessões por arquivo de digest (= por leitor em paralelo). Menos = mais leitores, mais rápido, mais caro.
- `mineracao.corte_mensagem`: **700**: caracteres máximos por mensagem sua no digest.
- `mineracao.minimo_paralelo`: **5**: abaixo disso, o Claude lê o digest sozinho, sem leitores em paralelo.
- `mineracao.reter_historico_dias`: **3650**: valor recomendado para `cleanupPeriodDays` no `settings.json` da pasta de configuração (`~/.claude/` ou `$CLAUDE_CONFIG_DIR`). Nunca 0 (0 desliga a gravação das sessões).

## Sugestão de agentes
- `sugestao.escopo`: **projeto**: onde procurar padrões. `projeto` = só o projeto atual; `todos` = todos os seus projetos.
- `sugestao.sessoes`: **100**: quantas sessões recentes ler (se houver menos, usa as que existem).
- `sugestao.minimo_sessoes`: **3**: em quantas sessões diferentes algo precisa aparecer para contar como padrão. Também é o mínimo de sessões para fazer a análise.
- `sugestao.nota_minima`: **17**: nota mínima (de 25) para virar sugestão de agente.
- `sugestao.max`: **5**: máximo de agentes sugeridos de uma vez.

## Entrevista
- `entrevista.perguntas_por_rodada`: **4**: máximo de perguntas por rodada.
- `entrevista.modo`: **ate_eu_parar**: `ate_eu_parar` = segue com as opcionais até você dizer chega; `so_obrigatorias` = para quando as obrigatórias forem confirmadas.

## Memória
- `memoria.escopo_padrao`: **user**: `user` = fora do repo, a mesma em todas as worktrees (recomendado); `project` = dentro do repo, versionada com o projeto.
- `memoria.quando_gravar`: **na_hora**: `na_hora` = grava no momento em que aprende algo; `fim_da_tarefa` = grava tudo junto no final (mais barato, mais arriscado).
- `memoria.limite_memory_md`: **150**: linhas máximas do `MEMORY.md` (o Claude Code carrega até 200).
- `memoria.nunca_esquecer_max`: **15**: itens máximos na seção "Nunca esquecer".
- `memoria.promover_apos`: **2**: quantas ocorrências de um erro/reclamação para subir para o "Nunca esquecer".
- `memoria.diario`: **sim**: cada sessão grava uma nota em `diario/`.
- `memoria.git`: **sim**: versionar a memória com git (escopo `user`: repo próprio em `~/.claude/agent-memory`; `project`: o git do projeto).
- `memoria.commit_automatico`: **sim**: commit da memória ao fim de cada execução do agente.
- `memoria.commit_em_branch_teste`: **nao**: só para escopo `project`. `nao` = em branch `teste/*` a memória fica sem commit (a branch de teste costuma ser apagada, e a memória iria junto); `sim` = commita também ali.

## Dreaming (consolidação)
- `dreaming.sugerir_apos_dias`: **7**: o agente sugere dreaming se a última consolidação for mais antiga que isso. `0` = só quando você pedir (a linha de sugestão sai do prompt do agente).
- `dreaming.sugerir_apos_diarios`: **10**: ou se houver esse número de notas novas em `diario/`.
- `dreaming.max_sessoes`: **30**: teto de sessões lidas por dreaming.
- `dreaming.aplicar_sozinho`: **mesclar, contadores, mover_diarios, estado_atual**: o que o dreaming aplica sem pedir. O resto (regras novas, substituições, podas de regra) sempre pede aprovação.

## Autonomia padrão (ponto de partida da entrevista)
- `autonomia.moeda`: **USD**: moeda dos tetos abaixo (ex.: `USD`, `BRL`).
- `autonomia.teto_por_acao`: **0**: gasto máximo por ação sem perguntar.
- `autonomia.teto_por_dia`: **0**: gasto máximo por dia sem perguntar.
- `autonomia.tentativas_erro`: **3**: tentativas sem progresso antes de parar e reportar.
- `autonomia.guarda`: **sim**: instalar o hook que bloqueia comandos destrutivos.
- `autonomia.guarda_sessao`: **perguntar**: as proibições do projeto (🔴) valem também para a sessão principal e para os outros agentes? `perguntar` = o kit pergunta quando o agente tiver 🔴; `sim` = liga sem perguntar (edita o `.claude/settings.json` do projeto); `nao` = só o agente é travado.
- `autonomia.push_e_pr`: **avisa**: `pergunta` ou `avisa` (faz e avisa).

## Git
- `git.identidade_faltando`: **perguntar**: o que fazer quando o git do projeto (ou o da memória) não tem nome e e-mail, sem os quais nenhum commit funciona. `perguntar` = o kit pede nome e e-mail e configura **só naquele repositório**; `avisar` = só mostra o comando para você rodar.
- `git.versionar_gerados`: **commitar**: o que fazer com os arquivos criados (agente, hooks, memória `project`). `perguntar` = o kit pergunta antes de commitar; `commitar` = commita e avisa; `nao` = deixa sem commit e lembra você no resumo.

## Quadro no GitHub (reports do agente)
- `quadro.usar`: **perguntar**: o agente reporta num quadro do GitHub Projects (privado, na sua conta) o que precisa de você, o que está fazendo, o que vai fazer e o que já fez, e vocês conversam nos comentários de cada card (você comenta; ele marca 👀 e responde). `perguntar` = o kit pergunta em **toda** criação de agente (mesmo com a configuração salva ou o padrão); `sim` = cria sempre; `nao` = nunca.
- `quadro.nome`: **projeto**: título do Project e nome do repositório privado que guarda os cards (`<nome>-quadro`). `projeto` = slug da pasta do repositório (um quadro por projeto, dividido pelos agentes dele); ou um nome fixo.
- `quadro.vigia`: **perguntar**: o vigia de 5 em 5 minutos (cron / Agendador do Windows, sem Claude) que move para `Aguardando agente` o card em que você comentou. `perguntar` = pergunta junto com o quadro; `sim`; `nao` (o agente move ao começar cada sessão).
- `quadro.arquivar_dias`: **14**: card em `Feito` há mais que isso é arquivado pela faxina.

## Modo teste
- `teste.palavras`: **testar, teste, só ver, experimenta, rascunho, POC, prova de conceito**: palavras suas que avisam o agente de que é só um teste (não vira regra).
- `teste.local`: **branch**: onde testar. `branch` (teste/<tema>), `worktree` ou `pasta` (sandbox/).

## Agentes gerados
- `agente.prefixo`: **projeto**: prefixo do nome. `projeto` = slug da pasta do repositório.
- `agente.local`: **projeto**: `projeto` = `.claude/agents/`; `usuario` = `~/.claude/agents/` (todos os projetos; os hooks vão para `~/.claude/hooks/`).
- `agente.prompt_max_linhas`: **150**: tamanho máximo do prompt do agente. O resto vai para a memória.
- `agente.idioma`: **pt-BR**: idioma do prompt, da memória e dos resumos.
