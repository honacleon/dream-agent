# Configuração do kit

> **Padrão de fábrica do kit.** Não edite este arquivo: o kit nunca o altera, e atualizar o kit o substitui. As suas escolhas ficam no `CONFIG.local.md`, em `${CLAUDE_CONFIG_DIR:-~/.claude}/criar-agente/CONFIG.local.md` (mesmo formato; numa instalação antiga, ao lado deste). Regra: o `CONFIG.local.md` sobrepõe este arquivo chave por chave: vale o que está lá, e a chave que faltar lá vale a daqui. O Claude lê a configuração no início de toda execução do kit, e o valor dela vale mais do que qualquer número escrito nos guias.
> Formato: `chave`: **valor**, seguido do que a chave faz. Não renomeie as chaves.
> Você não precisa editar à mão: na primeira vez, o Claude grava o padrão de fábrica (tabela no `guias/00-configuracao.md`) no `CONFIG.local.md` sem perguntar e avisa em uma linha. Para decidir cada item (perguntas uma por uma, com explicação, só as que fazem sentido para o projeto), peça "revisar configuração".
> O que muda na configuração afeta os **próximos** agentes e dreamings. Agentes já criados não mudam sozinhos: peça "aplique o CONFIG no agente X".

## Estado
- `configuracao.feita`: **nao**: `nao` = ainda não configurado (criar e manutenção começam pela configuração; os outros modos usam este padrão de fábrica e avisam). Uma data = configurado por você; `<data> (padrão)` = você escolheu o padrão de fábrica. Com data, o kit não pergunta mais: para mudar, peça "revisar configuração" (ou "só para este agente" ao criar).

## Modelos
- `modelo.leitura`: **claude-sonnet-5-5**: quem faz as leituras pesadas (mineração, dreaming, projeto grande). Opções: um ID de modelo ou `sonnet`, `opus`, `haiku`.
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
- `entrevista.ensaio`: **sim**: depois de criar, o agente faz um ensaio curto (só lê e diz o que faria, sem mudar nada; até US$ 0,50) para você ver o jeito dele antes do primeiro trabalho de verdade e corrigir o que não gostar. `nao` = sem ensaio.
- `entrevista.critico`: **sim**: antes do resumo, um crítico de **outro modelo do Claude**, em contexto limpo, ataca a ideia do agente ("resolver isso assim dá o resultado que você quer?") e você decide o que muda. Custa centavos. `nao` = sem crítico. Não roda no "crie rápido".
- `revisao.revisor`: **sim**: quando o agente diz que terminou, um revisor do **modelo acima do dele** (Haiku → Sonnet → Opus → Fable; Fable é revisado por Fable), numa sessão separada que não vê o raciocínio dele, confere a entrega contra as checagens de sim ou não do agente. Algum "não": o agente volta e corrige; depois de 3 voltas, para e avisa. Custa uma chamada a mais por entrega, num modelo mais caro que o do agente; o teto de US$ 5 por revisão só segura um revisor que disparou. `nao` = sem revisor.
- `revisao.entregas_treino`: **5**: nas primeiras entregas o agente pergunta se ficou bom; cada reclamação vira uma checagem nova. Depois desse número de entregas seguidas sem reclamação, ele para de perguntar. `0` = sem treino.
- `entrevista.modo`: **perguntar**: `perguntar` = logo depois de "por que você está criando este agente?", o kit pergunta quão específico você quer ser: Normal (`detalhado`), Muito (`ate_eu_parar`) ou Pouco (`simples`); a pergunta é feita em toda criação, e um valor fixo só diz qual opção vem recomendada; `detalhado` = abre com "por que você está criando este agente?" e segue com até 16 perguntas sobre o agente (para que serve, quando e como age, com que liberdade, regras e jeito de falar); nada técnico vira pergunta, aparece só no resumo para você aprovar; `simples` = rápido: duas perguntas (o que o agente faz e as regras do projeto) e um resumo do resto para você aprovar antes de criar; `so_obrigatorias` = pergunta cada assunto obrigatório (autonomia, nome, memória, quadro…); `ate_eu_parar` = segue com perguntas sobre o agente até você dizer chega (nada técnico).

## Memória
- `memoria.escopo_padrao`: **user**: `user` = fora do repo, a mesma em todas as worktrees (recomendado); `project` = dentro do repo, versionada com o projeto.
- `memoria.quando_gravar`: **na_hora**: `na_hora` = grava no momento em que aprende algo; `fim_da_tarefa` = grava tudo junto no final (mais barato, mais arriscado).
- `memoria.limite_memory_md`: **150**: linhas máximas do `MEMORY.md` (o Claude Code carrega até 200).
- `memoria.nunca_esquecer_max`: **15**: itens máximos na seção "Nunca esquecer".
- `memoria.promover_apos`: **2**: quantas ocorrências de um erro/reclamação para subir para o "Nunca esquecer".
- `memoria.diario`: **sim**: cada sessão grava uma nota em `diario/`.
- `memoria.git`: **sim**: versionar a memória com git (escopo `user`: repo próprio em `~/.claude/agent-memory`; `project`: o git do projeto).
- `memoria.commit_automatico`: **sim**: commit da memória ao fim de cada execução do agente.
- `memoria.commit_em_branch_teste`: **nao**: só para escopo `project`. `nao` = em branch de teste (`teste/*`, `test/*`, `sandbox/*`) a memória fica sem commit (a branch de teste costuma ser apagada, e a memória iria junto); `sim` = commita também ali.

## Dreaming (consolidação)
> O dreaming é um por projeto e roda sozinho quando vence (ao abrir o Claude Code no projeto; computador desligado na hora = roda na próxima abertura). Vence assim: nunca antes de `min_dias`; com `max_diarios` diários novos; ou aos `max_dias` dias, se houver pelo menos `min_diarios`.
- `dreaming.min_dias`: **1**: intervalo mínimo entre dois dreamings do mesmo projeto. Protege o bolso em projeto com muitos agentes.
- `dreaming.max_dias`: **5**: passado esse tempo, roda (se houver o volume mínimo). `0` = nunca roda sozinho, só quando você pedir.
- `dreaming.min_diarios`: **3**: volume mínimo de notas novas (somando os agentes do projeto) para valer a pena rodar por tempo.
- `dreaming.max_diarios`: **10**: com esse volume, roda sem esperar os dias (respeitando o intervalo mínimo).
- `dreaming.max_sessoes`: **30**: teto de sessões lidas por dreaming.
- `dreaming.aplicar_sozinho`: **mesclar, contadores, mover_diarios, estado_atual, regras_do_dono**: o que o dreaming aplica sem pedir (além de distribuir os avisos do mural entre os agentes). `regras_do_dono` = regra, correção ou mudança de ideia que você mesmo disse numa sessão entra (ou substitui a antiga) na memória do agente da área, com as suas palavras, e o dreaming avisa o que aprendeu. O resto (regra que o dreaming deduziu sem você dizer, podas de regra) pede aprovação; rodando sozinho, fica em `pendencias.md` esperando você.

## Autonomia padrão (ponto de partida da entrevista)
- `autonomia.moeda`: **USD**: moeda dos tetos abaixo (ex.: `USD`, `BRL`).
- `autonomia.teto_por_acao`: **10**: gasto máximo por ação sem perguntar.
- `autonomia.teto_por_dia`: **30**: gasto máximo por dia sem perguntar.
- `autonomia.tentativas_erro`: **3**: tentativas sem progresso antes de parar e reportar.
- `autonomia.guarda`: **sim**: instalar o hook que bloqueia comandos destrutivos.
- `autonomia.guarda_sessao`: **perguntar**: as proibições do projeto (🔴) valem também para a sessão principal e para os outros agentes? `perguntar` = o kit pergunta quando o agente tiver 🔴; `sim` = liga sem perguntar (edita o `.claude/settings.json` do projeto); `nao` = só o agente é travado.
- `autonomia.push_e_pr`: **pergunta**: `pergunta` ou `avisa` (faz e avisa).

## Git
- `git.identidade_faltando`: **perguntar**: o que fazer quando o git do projeto (ou o da memória) não tem nome e e-mail, sem os quais nenhum commit funciona. `perguntar` = o kit pede nome e e-mail e configura **só naquele repositório**; `avisar` = só mostra o comando para você rodar.
- `git.versionar_gerados`: **perguntar**: o que fazer com os arquivos criados (agente, hooks, memória `project`). `perguntar` = o kit pergunta antes de commitar; `commitar` = commita e avisa; `nao` = deixa sem commit e lembra você no resumo.

## Quadro (acompanhar os agentes)
- `quadro.usar`: **html**: onde você acompanha os agentes (o que precisa de você, o que estão fazendo, o que vão fazer, o que já fizeram). `html` = uma página no seu computador, só de leitura, que se atualiza sozinha (o mais simples; sem conta nem login); `github` = um quadro do GitHub Projects, privado, na sua conta: você conversa com o agente nos comentários de cada card, também pelo celular (precisa do `gh` logado); `nao` = só o resumo no terminal; `perguntar` = o kit pergunta ao criar o primeiro agente de cada projeto (os outros agentes do projeto herdam). (`sim`, de versões antigas, vale como `github`. Um terceiro nível, `local`, com pedidos e respostas pela própria página, = a mesma página ligada por `quadro.py servir`: você pede tarefas, responde dúvidas e aprova planos por ela, e o agente trabalha sozinho numa cópia separada (precisa do comando `claude`; desenho em `docs/desenho-quadro-local.md`).)
- `quadro.nome`: **projeto**: título do Project e nome do repositório privado que guarda os cards (`<nome>-quadro`). `projeto` = slug da pasta do repositório (um quadro por projeto, dividido pelos agentes dele); ou um nome fixo.
- `quadro.vigia`: **perguntar**: o vigia de 5 em 5 minutos (cron / Agendador do Windows, sem Claude) que move para `Aguardando agente` o card em que você comentou. `perguntar` = pergunta junto com o quadro; `sim`; `nao` (o agente move ao começar cada sessão).
- `quadro.teto_pedido`: **5**: no nível `local`, o máximo em dólares que um pedido feito pela página pode gastar quando você não diz outro valor no próprio pedido. `0` = sem teto.
- `quadro.arquivar_dias`: **14**: card em `Feito` há mais que isso é arquivado pela faxina.

## Modo teste
- `teste.palavras`: **testar, teste, só ver, experimenta, rascunho, POC, prova de conceito**: palavras suas que avisam o agente de que é só um teste (não vira regra).
- `teste.local`: **branch**: onde testar. `branch` (teste/<tema>), `worktree` ou `pasta` (sandbox/).

## Agentes gerados
- `agente.prefixo`: **projeto**: prefixo do nome. `projeto` = slug da pasta do repositório.
- `agente.local`: **projeto**: `projeto` = `.claude/agents/`; `usuario` = `~/.claude/agents/` (todos os projetos; os hooks vão para `~/.claude/hooks/`).
- `agente.prompt_max_linhas`: **150**: tamanho máximo do prompt do agente. O resto vai para a memória.
- `agente.idioma`: **pt-BR**: idioma do prompt, da memória e dos resumos.
