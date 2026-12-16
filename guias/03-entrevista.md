# 03 · Entrevista

O usuário quer ser perguntado **até não aguentar mais**, mas cada pergunta tem que valer a pena. Regra de ouro: **pergunte para confirmar palpites com evidência, não para coletar do zero.**

## Como conduzir
- Use a ferramenta de perguntas (múltipla escolha; sem ela, pergunte em texto com opções numeradas). Até `entrevista.perguntas_por_rodada` perguntas por rodada.
- Em cada pergunta: opção recomendada primeiro, com o porquê ("visto em 3 sessões", "padrão do projeto").
- Em **toda** rodada, inclua uma saída: "Já está bom, pode criar com os palpites para o resto". Logo acima dela, as linhas que só valem com aprovação, com o seu palpite: o commit dos arquivos do agente (`git.versionar_gerados` = `perguntar`), o autor dos commits da memória (se faltar identidade e `git.identidade_faltando` = `perguntar`; guia 07, passo 3), as proibições valendo também para a sessão principal (se o agente tem 🔴 e `autonomia.guarda_sessao` = `perguntar`; guia 07, passo 4; palpite: sim) e guardar o histórico por mais tempo (se `cleanupPeriodDays` falta no `settings.json` desta sessão; guia 00, Passo 4; palpite: sim). Assim, quem escolhe a saída aprova essas linhas também e a criação não para no fim esperando resposta.
- Ordem: o que muda a natureza do agente primeiro (objetivo, autonomia, custo se o projeto tiver), detalhes depois.
- Pare quando o usuário pedir. Fora isso, siga `entrevista.modo`: `perguntar` (o padrão de fábrica: a 2ª pergunta da abertura escolhe entre os três abaixo); `detalhado` (seção abaixo); `simples` (rápido: duas perguntas e um resumo; também quando o usuário pede "crie rápido"); `so_obrigatorias` para quando as obrigatórias estiverem confirmadas (rodadas sugeridas, no fim); `ate_eu_parar` (seção abaixo).
- Anote cada resposta na ficha (`templates/ficha.md`) na hora.

## Abertura (todos os modos): duas perguntas, uma de cada vez
1. **"Por que você está criando este agente? Compartilhe o máximo de detalhes."** Texto livre, sem a ferramenta de perguntas (ela obriga a ter opções). Espere a resposta antes da 2ª. Escreva exatamente esta frase, sem trocar palavras e sem nada depois dela: nem lista de dicas, nem exemplos de resposta, nem opções (dica direciona a resposta e tira o que ele diria com as palavras dele). O que você já leu do projeto pode vir **antes**, em até 3 linhas. Se o pedido já contou o porquê com detalhe (a dor, o que quer parar de fazer, o que espera), não pergunte: repita em uma linha o que entendeu. A resposta vai para a ficha ("Por que") e para a seção `## Missão` do agente **com as palavras do usuário**; é dela que saem os palpites das rodadas seguintes.
2. **"Quão específico você gostaria de ser nas configurações do agente?"** Múltipla escolha, com a ferramenta de perguntas (só se `entrevista.modo` = `perguntar`; com um modo fixo, siga-o sem perguntar). Opções, nesta ordem:
   - **Normal (Recomendado)**: até 16 perguntas sobre o agente → modo `detalhado`.
   - **Muito**: pergunto até você dizer chega ou acabarem as perguntas → modo `ate_eu_parar`.
   - **Pouco**: só o muito essencial → modo `simples`.
   Em todos, nada técnico vira pergunta (memória, aprendizado, modelo, quadro, commit, trava da sessão e histórico aparecem só no resumo). Pedido com "rápido" ("crie rápido…") = Pouco, sem perguntar. Grave a escolha na ficha; vale só para este agente.

## Modo `detalhado`
O agente é do usuário: **tudo sobre o que ele faz e como faz é perguntado; nada técnico é** (técnico = configuração do kit: memória, aprendizado, modelo e esforço, modo teste, dreaming, isolamento, quadro, commit dos arquivos do agente). Uma abertura livre e quatro rodadas, **no máximo 16 perguntas** contando a abertura (2 + 4 + 3 + 4 + 3). Em cada pergunta vai o seu palpite, tirado da abertura, do pedido, do projeto e do histórico; o usuário confirma ou corrige. Em toda rodada, a saída "Já está bom, pode criar com os palpites para o resto". O que o pedido ou a abertura já responderam não se pergunta: diga em uma linha o que entendeu e siga. Pergunta que não cabe no tipo do agente não se faz (a um revisor não se pergunta "em que horário roda"; a quem só coleta não se pergunta "o que pode editar", só o que é intocável).

0. **Abertura**: as duas perguntas da seção acima (contam nas 16).
1. **Para que é** (obrigatórias 1 e 3): tipo (relatório, atualizações, tarefa repetitiva, avaliador, revisor, desenvolvedor, coletor, outro; pode ser mais de um); se ele **age**, **só reporta** ou **só coleta**; o objetivo em uma frase; o que conta como terminado.
2. **Quando e como** (obrigatórias 2 e 4, importante 9): quando ele age (quando chamado, sozinho ao perceber algo, ou num horário; importante 18 se houver tarefa sem ser pedido); o **passo a passo** de como trabalha (proponha 3 a 7 passos; vira `## Como trabalha`); onde pode mexer (palpite do projeto) e o que é **intocável**, numa pergunta só; como ele prova que acertou entra no passo a passo como palpite (o usuário corrige se quiser), não como pergunta à parte. Resposta "num horário": o horário entra no palpite e vira **agenda** no resumo (abaixo).
3. **Liberdade** (obrigatórias 5 e 6, importante 11): o perfil de liberdade do guia 04 — **Bem livre (Recomendado)**; no palpite, descreva o perfil como a tabela do guia 04 diz (faz sozinho commit local; faz e avisa refatoração ampla, fora do escopo, push da própria branch e PR), nunca com a matriz padrão, justificado pela abertura ("você disse que quer parar de fazer X: ele faz X sozinho e te avisa no fim"), Médio, Cauteloso; o que ele **nunca** faz (as proibições da guarda já valem; pergunte as do projeto); quando deve te chamar; dinheiro, só se o projeto tem custo.
4. **Regras e jeito** (obrigatórias 7 e 8, opcionais 16 e 19): as regras e mudanças achadas no histórico, para confirmar ("Mantenho estas? Quer acrescentar alguma?"); o formato da entrega e como ele fala com você (curto ou detalhado, tabela, só o resultado…; vai para `## Como escrever para o usuário`); o que já deu errado com agentes e não pode se repetir.
5. **Resumo para aprovar**: o passo 3 do modo `simples` (nome, memória e aprendizado, modelo, quadro, relatório, commit: tudo como linha, nenhuma pergunta à parte), mais em uma linha cada: missão, tipo, age/reporta/coleta, perfil de liberdade. Termine com "Posso criar assim? Se quiser mudar algo, diga o quê."

## Modo `ate_eu_parar` (Muito)
As rodadas do `detalhado`, sem o teto de 16, e depois o que sobrou do banco **sobre o agente** (importantes 11 e 13; opcionais 16 a 19) e perguntas de aprofundamento tiradas das respostas: casos de exceção do passo a passo, exemplos de entrega boa e ruim, prioridades quando duas regras colidem, o que fazer quando faltar informação. Rodadas de até `entrevista.perguntas_por_rodada`, sempre com a saída "chega, pode criar". Termina quando o usuário diz chega ou quando não sobra pergunta que mude o agente; então, o resumo do `detalhado`. Técnico continua só no resumo (as perguntas 10, 12, 14 e 15 não são feitas).

## Modo `simples` (Pouco)
Para quem quer só o muito essencial: **a abertura, duas perguntas e um resumo**, nesta ordem. Nada mais vira pergunta. Pergunta que a abertura já respondeu não se faz.
1. **O que o agente faz**: uma pergunta que confirma juntos objetivo, quando ele age, o que conta como terminado e onde pode mexer (obrigatórias 1 a 4), com os seus palpites já escritos. Se o pedido já disse isso, não pergunte: diga em uma linha o que entendeu e siga.
2. **Regras do projeto**: liste as regras e mudanças achadas no histórico (obrigatórias 7 e 8) e pergunte "Mantenho estas? Quer acrescentar alguma regra?". Sem nada no histórico: "Tem alguma regra deste projeto que o agente precisa seguir?". Regra que o usuário já deu no pedido ou numa resposta não se pergunta de novo.
3. **Resumo para aprovar**: em até 12 linhas, o que vai valer, com os seus palpites para o resto: nome (8b), o que ele faz sozinho, o que pergunta antes e o que nunca faz (5, em linguagem simples, sem as cores), dinheiro (6, só se o projeto tem custo: os tetos do CONFIG), memória e modelo (8c), quadro (8d: o de `quadro.usar`; `perguntar` vira `html` neste modo), relatório do dia (8e, se houver rascunho), a **agenda** se ele age num horário (uma linha: quando, como `diario 08:00`, `seg-sex 08:00`, `seg,qua,sex 09:00` ou `a-cada 4h`; o que ele faz a cada vez; teto por execução de US$ 1; e "se o PC estiver desligado no horário: roda assim que ligar (Recomendado) ou espera o próximo"; grave na ficha, o checklist cria no passo 4d) e o commit dos arquivos do agente (`git.versionar_gerados`: com `perguntar`, a linha diz "faço o commit no seu computador, nada sai dele" e a aprovação do resumo vale para ele; com `nao`, diz que não commita), as linhas da trava da sessão e do histórico ("Como conduzir", acima; a aprovação do resumo vale para elas) e, se o git da memória não tem nome e e-mail (guia 07, passo 3) e `git.identidade_faltando` = `perguntar`, a linha "autor dos commits da memória: <nome> <e-mail> (só no repositório da memória)" com o palpite tirado do repositório do projeto (`git -C <projeto> config user.name` e `user.email`); sem palpite, peça nome e e-mail nessa linha. Nenhuma outra pergunta: o que for técnico vira linha do resumo, nunca pergunta à parte. Termine com "Posso criar assim? Se quiser mudar algo, diga o quê." Aprovação ("pode", "sim", "cria") = criar; correção = ajuste e mostre só o que mudou.

Se o usuário já disse "pode criar" antes do resumo, crie com os palpites (inclusive commit e autor, que estavam na rodada) e mostre o resumo no fim, dizendo como mudar ("ajuste o agente X: …"). O `cleanupPeriodDays` e a trava da sessão também já estavam na rodada como linhas: a aprovação vale para eles.

## O que já foi decidido na fase 0
Modelos, quantidade de sessões, memória, tetos de gasto, push/PR, modo teste e dreaming já estão na configuração (o `CONFIG.local.md` sobre o `CONFIG.md`, chave por chave). **Não pergunte de novo do zero.** Nas perguntas 5, 6 e 8c abaixo (a 8c cobre a 10, a 12 e a 14), mostre o valor do CONFIG e pergunte só se **este agente** precisa de algo diferente ("Uso o padrão de US$ 10 por ação, ou este agente precisa de outro limite?"). Pode juntar essas confirmações numa pergunta só.

**O que o projeto dispensa não vira pergunta** (guia 00, "O que o projeto dispensa"): sem ponto de custo, não há pergunta de dinheiro; sem experimentos no histórico, o modo teste não entra na confirmação; sem remote, push/PR não é confirmado. Abra a entrevista com o aviso de uma linha daquela seção e siga.

## Banco de perguntas

### Obrigatórias
1. **Objetivo**: qual problema este agente resolve? (Ofereça 2–3 formulações a partir do pedido e do histórico.)
2. **Gatilho**: quando ele deve ser acionado? Automaticamente (proativo) ou só quando chamado pelo nome?
3. **Entregável**: o que conta como "terminado"? (Teste passando, PR aberto, relatório, arquivo gerado, log limpo…)
4. **Escopo**: em quais pastas/arquivos ele pode mexer? Quais são intocáveis?
5. **Autonomia**: para cada categoria do `guias/04-autonomia.md`, verde/amarelo/laranja/vermelho. Proponha a matriz pronta e peça ajustes.
6. **Dinheiro** (só se o projeto tem ponto de custo; sem custo, não pergunte e ponha teto 0 na ficha): teto por ação sem perguntar? Teto por dia? Confirme a moeda (`autonomia.moeda`) com o que o histórico mostrou (ex.: o usuário fala em R$). (Proponha `autonomia.teto_por_acao` e `autonomia.teto_por_dia` em `autonomia.moeda`.) Quais recursos têm custo neste projeto?
7. **Regras do histórico**: confirme as regras vigentes encontradas, uma pergunta por conflito ou dúvida. Agrupe as óbvias numa pergunta só ("Mantenho estas 6 regras?").
8. **Mudanças de regra**: "Em <data> você trocou X por Y. Y é o que vale hoje?"
8b. **Nome**: confirme o nome proposto (`<prefixo>-<funcao>`, prefixo da checkout principal).
8c. **Valores herdados do CONFIG** (modelo/esforço do agente, escopo da memória e, só se o histórico tem experimentos, modo teste): **uma** pergunta confirmando todos juntos, mesmo no modo `so_obrigatorias`. Ela **substitui** as perguntas 10, 12 e 14 abaixo (não repita).
8d. **Quadro** (só se `quadro.usar` é `perguntar` e nenhuma checkout do projeto tem `.claude/quadro.json`; confira com `git worktree list`): é a pergunta "Onde acompanhar os agentes" do guia 00, Passo 4, com o texto, as opções e a ordem de lá (inclusive o teto por pedido e o vigia). **Se ela já foi respondida nesta execução (a ficha tem a resposta), não repita.** Pergunta **obrigatória** no primeiro agente do projeto, mesmo no modo `so_obrigatorias` (no `detalhado`, no `ate_eu_parar` e no `simples`, vira uma linha do resumo): sem ela o passo 4b do checklist fica sem resposta e o projeto nasce sem quadro.
8e. **Report** (só se a mineração achou perguntas que se repetem): mostre o rascunho do relatório (guia 02, passo 3) com as contagens ao lado ("você perguntou 'o que falta?' em 14 sessões"). Pergunte: "É isto que você quer ver no fim de cada ciclo?" Ajuste até ele aprovar. Uma pergunta só, mesmo no modo `so_obrigatorias`: é o que o agente vai entregar todo dia.

### Importantes
9. **Validação**: como o agente prova que acertou? (comando de teste, checagem manual, métrica)
10. **Modo teste** (já coberta pela 8c; só detalhe se o usuário quiser mudar): confirme `teste.palavras` e `teste.local` ou ajuste para este agente.
11. **Quando chamar você**: que tipo de situação justifica interromper? E como avisar (só no final, resumo por tarefa…)?
12. **Escopo da memória** (já coberta pela 8c): proponha `memoria.escopo_padrao`. `user` = só você, sobrevive a worktrees; `project` = compartilhada via git. Agentes do mesmo projeto com escopos diferentes ficam com pastas comuns separadas, e o mural e o dreaming de um não chegam ao outro. Os cards e relatórios do quadro ficam todos numa pasta comum só (a do escopo que estiver no `quadro.json`), então com escopos diferentes o quadro e o mural de um agente podem ficar em pastas comuns diferentes. Recomende o mesmo escopo para todos os agentes do projeto.
13. **Ferramentas**: precisa de MCPs, skills ou outros agentes? Algum ele **não** deve usar?
14. **Modelo e esforço** (já coberta pela 8c): proponha `modelo.agente_padrao` e `esforco.agente_padrao`, ajustando ao tipo de tarefa. (Recomende pelo tipo de tarefa: análise pesada = opus/high; tarefas repetitivas = sonnet ou haiku.)

### Opcionais
15. Dreaming: é um por projeto e segue `dreaming.*` do CONFIG (guia 06). Só pergunte se este é o primeiro agente do projeto e o usuário quiser outro ritmo para ele.
16. Estilo de resposta do agente (curto, relatório, só diff…).
17. Isolamento: rodar sempre em worktree própria (`isolation: worktree`)?
18. Há tarefas recorrentes que ele deveria fazer sem ser pedido?
19. Algo que já deu muito errado com agentes antes e você quer garantir que não aconteça?

## Rodadas sugeridas (modo `so_obrigatorias`; o `detalhado` e o `ate_eu_parar` têm as rodadas deles, acima)
1. Objetivo + gatilho + entregável + escopo
2. Autonomia (matriz) + dinheiro (se houver custo)
3. Regras/mudanças do histórico (quantas rodadas precisar)
4. Nome + valores herdados do CONFIG (8b e 8c: memória, modelo, modo teste se couber) + quadro (8d, se o projeto ainda não tem e a pergunta ainda não foi feita) + report (8e)
