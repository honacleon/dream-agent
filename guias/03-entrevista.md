# 03 · Entrevista

O usuário quer ser perguntado **até não aguentar mais**, mas cada pergunta tem que valer a pena. Regra de ouro: **pergunte para confirmar palpites com evidência, não para coletar do zero.**

## Como conduzir
- Use a ferramenta de perguntas (múltipla escolha; sem ela, pergunte em texto com opções numeradas). Até `entrevista.perguntas_por_rodada` perguntas por rodada.
- Em cada pergunta: opção recomendada primeiro, com o porquê ("visto em 3 sessões", "padrão do projeto").
- Em **toda** rodada, inclua uma saída: "Já está bom, pode criar com os palpites para o resto".
- Ordem: o que muda a natureza do agente primeiro (objetivo, autonomia, custo), detalhes depois.
- Pare quando o usuário pedir. Fora isso, siga `entrevista.modo`: `ate_eu_parar` continua com as importantes e opcionais; `so_obrigatorias` para quando as obrigatórias estiverem confirmadas.
- Anote cada resposta na ficha (`templates/ficha.md`) na hora.

## O que já foi decidido na fase 0
Modelos, quantidade de sessões, memória, tetos de gasto, push/PR, modo teste e dreaming já estão no `CONFIG.md`. **Não pergunte de novo do zero.** Nas perguntas 5, 6 e 8c abaixo (a 8c cobre a 10, a 12 e a 14), mostre o valor do CONFIG e pergunte só se **este agente** precisa de algo diferente ("Uso o padrão de US$ 10 por ação, ou este agente precisa de outro limite?"). Pode juntar essas confirmações numa pergunta só.

## Banco de perguntas

### Obrigatórias
1. **Objetivo**: qual problema este agente resolve? (Ofereça 2–3 formulações a partir do pedido e do histórico.)
2. **Gatilho**: quando ele deve ser acionado? Automaticamente (proativo) ou só quando chamado pelo nome?
3. **Entregável**: o que conta como "terminado"? (Teste passando, PR aberto, relatório, arquivo gerado, log limpo…)
4. **Escopo**: em quais pastas/arquivos ele pode mexer? Quais são intocáveis?
5. **Autonomia**: para cada categoria do `guias/04-autonomia.md`, verde/amarelo/laranja/vermelho. Proponha a matriz pronta e peça ajustes.
6. **Dinheiro**: teto por ação sem perguntar? Teto por dia? Confirme a moeda (`autonomia.moeda`) com o que o histórico mostrou (ex.: o usuário fala em R$). (Proponha `autonomia.teto_por_acao` e `autonomia.teto_por_dia` em `autonomia.moeda`.) Quais recursos têm custo neste projeto?
7. **Regras do histórico**: confirme as regras vigentes encontradas, uma pergunta por conflito ou dúvida. Agrupe as óbvias numa pergunta só ("Mantenho estas 6 regras?").
8. **Mudanças de regra**: "Em <data> você trocou X por Y. Y é o que vale hoje?"
8b. **Nome**: confirme o nome proposto (`<prefixo>-<funcao>`, prefixo da checkout principal).
8c. **Valores herdados do CONFIG** (modelo/esforço do agente, modo teste, escopo da memória): **uma** pergunta confirmando todos juntos, mesmo no modo `so_obrigatorias`. Ela **substitui** as perguntas 10, 12 e 14 abaixo (não repita).

### Importantes
9. **Validação**: como o agente prova que acertou? (comando de teste, checagem manual, métrica)
10. **Modo teste** (já coberta pela 8c; só detalhe se o usuário quiser mudar): confirme `teste.palavras` e `teste.local` ou ajuste para este agente.
11. **Quando chamar você**: que tipo de situação justifica interromper? E como avisar (só no final, resumo por tarefa…)?
12. **Escopo da memória** (já coberta pela 8c): proponha `memoria.escopo_padrao`. `user` = só você, sobrevive a worktrees; `project` = compartilhada via git.
13. **Ferramentas**: precisa de MCPs, skills ou outros agentes? Algum ele **não** deve usar?
14. **Modelo e esforço** (já coberta pela 8c): proponha `modelo.agente_padrao` e `esforco.agente_padrao`, ajustando ao tipo de tarefa. (Recomende pelo tipo de tarefa: análise pesada = opus/high; tarefas repetitivas = sonnet ou haiku.)

### Opcionais
15. Dreaming: com que frequência consolidar a memória (semanal, a cada N sessões, manual)?
16. Estilo de resposta do agente (curto, relatório, só diff…).
17. Isolamento: rodar sempre em worktree própria (`isolation: worktree`)?
18. Há tarefas recorrentes que ele deveria fazer sem ser pedido?
19. Algo que já deu muito errado com agentes antes e você quer garantir que não aconteça?

## Rodadas sugeridas
1. Objetivo + gatilho + entregável + escopo
2. Autonomia (matriz) + dinheiro
3. Regras/mudanças do histórico (quantas rodadas precisar)
4. Nome + valores herdados do CONFIG (8b e 8c: modo teste, memória, modelo)
5. Validação + quando chamar + ferramentas
6. Opcionais, enquanto o usuário quiser
