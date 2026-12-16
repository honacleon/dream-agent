# 10 · Sugerir agentes a partir do histórico

O usuário não pede um agente específico: pede para você **descobrir** quais agentes valeriam a pena, olhando como ele realmente trabalha. A resposta pode ser "nenhum", e essa é uma resposta boa quando é verdade. Sugestão fraca custa a confiança do usuário no kit.

Antes de começar, leia a configuração (SKILL.md, passo 1). Com `configuracao.feita` = `nao`, este modo não faz as perguntas de configuração: usa o padrão de fábrica e avisa em uma linha.

## 1. Escopo (uma pergunta, se não foi dito)
"Olho só este projeto ou todos os seus projetos?" Opções: Este projeto (agentes de projeto conhecem o código) · Todos os projetos (acha padrões seus que se repetem em mais de um projeto; esses viram agentes de usuário, em `~/.claude/agents/`). A opção de `sugestao.escopo` vem primeiro, marcada "(Recomendado)"; o valor do CONFIG não dispensa a pergunta.

## 2. Minerar
```bash
python3 <kit>/scripts/minerar_sessoes.py --repo . --n <sugestao.sessoes> --lote <mineracao.por_lote> \
  --max-chars <mineracao.corte_mensagem> --saida <pasta de rascunho da sessão>/sugestao
# todos os projetos: troque "--repo ." por "--todos"
```
`<pasta de rascunho da sessão>`: ver SKILL.md, "Regras desta skill" (sempre fora do projeto). Os digests contêm mensagens do usuário: **apague a pasta em todo final deste guia** (sem sugestão, "Nenhum por enquanto", ou depois de criar os agentes escolhidos).

Com `--todos`, `--n` vale para a máquina inteira (as N sessões mais recentes de todos os projetos juntos): um projeto muito ativo pode ocupar quase todas. O resumo lista quantas sessões vieram de cada pasta; se um projeto dominar, diga isso ao usuário.

Se houver menos sessões que o pedido, siga com o que tem e diga quantas foram. Com menos de `sugestao.minimo_sessoes` sessões, pare: não dá para afirmar que algo se repete. Diga isso e quantas sessões existem; se o escopo era "este projeto", ofereça olhar todos os projetos.

Levante também o que **já existe**: `.claude/agents/`, `~/.claude/agents/`, `.claude/skills/`, `~/.claude/skills/`, `CLAUDE.md` (no escopo "todos": o `.claude/agents/` de cada pasta que aparece nas linhas `cwd:` dos digests). Uma sugestão que já existe vira "melhore o que você tem", não agente novo. Para cada agente existente parecido com um candidato, rode o minerador de novo com `--agente <nome>`: o digest normal não mostra chamadas a subagentes, e é o `agente-<nome>.md` que diz se ele é usado e se o usuário reclama dele.

## 3. Analisar (kit-analista, um por digest, em paralelo)
Com menos sessões que `mineracao.minimo_paralelo`, ou sem o `kit-analista` disponível, leia você mesmo (como no guia 02). O digest traz as mensagens do usuário e os erros de ferramenta; comandos que deram certo não aparecem.
```
Leia <digest>. São sessões reais de Claude Code, da mais recente para a mais antiga.
Procure TRABALHO que um agente autônomo poderia assumir. Para cada candidato, dê: nome provisório,
descrição em 1 frase, sessões (id 8 caracteres + data) e trechos que provam.

Procure:
1. REPETIÇÃO: o mesmo tipo de pedido em sessões diferentes (mesma tarefa, mesmos passos pedidos pelo usuário).
2. TRABALHO MAÇANTE: tarefas longas e mecânicas (renomear, migrar, conferir, formatar, atualizar muitos arquivos, relatórios).
3. TRABALHO ANALÍTICO: investigar dados, logs, resultados, comparar, auditar, revisar.
4. DIFICULDADE: onde o usuário ou o assistente sofreu: muitas tentativas, erros de ferramenta em sequência,
   interrupções, sessões longas no mesmo problema, "não funciona", "de novo".
5. RECLAMAÇÕES e ACERTOS: o que o usuário critica repetidamente e o que elogia (vira regra do agente sugerido).
6. JEITO DE ESCREVER: como o usuário costuma pedir essas tarefas (palavras, tom, idioma, frases recorrentes).
   Serve para a description do agente disparar quando ele pedir do jeito dele.

Não invente candidatos. Um pedido que apareceu uma vez só não é padrão: marque [1x].
Saída: lista de candidatos, ~80 linhas no máximo, mais uma seção "Jeito de escrever".
```

## 4. Julgar (você, em `modelo.julgamento`)
Junte os candidatos dos lotes (o mesmo trabalho em lotes diferentes vira um candidato só, com as sessões somadas) e dê nota de 1 a 5 em cada critério:

| Critério | Pergunta |
|---|---|
| Frequência | Em quantas sessões distintas aparece? Abaixo de `sugestao.minimo_sessoes` o candidato sai. No mínimo = 2; o dobro do mínimo = 3; o triplo = 4; o triplo **e** mais de 30% das sessões analisadas = 5 (a contagem absoluta manda; a porcentagem só serve para chegar ao 5) |
| Dor | Quanto custa hoje: tempo, retrabalho, erros, reclamações? |
| Autonomizável | Dá para um agente decidir sozinho com regras claras? Se cada caso exige o usuário decidir, **não** é agente |
| Atualidade | Ainda acontece? Padrão que só existe nas sessões antigas pode já estar resolvido |
| Segurança | 5 = só lê ou tudo é fácil de desfazer; 3 = escreve no projeto; 1 = mexe com dinheiro, produção ou algo irreversível. (Nota baixa não elimina sozinha; exige autonomia mais apertada) |

**Classifique honestamente** o que cada candidato deveria ser. Nem tudo é agente:

| Se… | Então sugira |
|---|---|
| Repetitivo, decisões dentro de regras claras, vários passos | **Agente** |
| Repetitivo, mas o usuário quer decidir cada passo | **Skill** (o usuário conduz) |
| É uma regra que o assistente esquece ("sempre use X") | **Regra na memória** (nunca no `CLAUDE.md`): no `regras.md` do agente que esquece, ou no `regras.md` da pasta comum do projeto se vale para todos (guia 05) |
| É algo que deve ser bloqueado ou rodar sempre, sem pensar | **Hook** |
| Já existe um agente que deveria fazer isso e falha | **Manutenção** desse agente (guia 09) |
| Aconteceu poucas vezes, ou já parou de acontecer | **Nada** |

Só entra como sugestão de agente quem tem frequência suficiente **e** soma de notas ≥ `sugestao.nota_minima` (de 25). No máximo `sugestao.max` sugestões. No escopo "todos": só vira **agente de usuário** o padrão que aparece em 2 ou mais projetos (linha `cwd:` de cada sessão); o que aparece num projeto só é sugerido como agente daquele projeto.

## 5. Responder
**Se houver sugestões**, para cada uma, da mais valiosa para a menos:
```
### 1. <nome-sugerido>: <o que faria, 1 frase>
Por quê: <padrão visto> em <N> sessões (<período>). Ex.: "<trecho seu>" (sessão abc12345, 12/nov)
Faria sozinho: <2–3 coisas> · Pediria sua aprovação: <1–2 coisas>
Ganho esperado: <tempo/erros/retrabalho que some>
Nota: frequência 5 · dor 4 · autonomizável 4 · atualidade 5 · segurança 2 = 20/25
```
Depois, numa seção curta, **o que não virou agente** e por quê (as regras para a memória, hooks, skills, manutenções sugeridas).

**Se não houver nada relevante**, diga com clareza: "Analisei <N> sessões (<período>) e não encontrei nada que valha um agente." Explique em 2–3 linhas o que viu (ex.: "tarefas variadas, nenhuma repetida em mais de 2 sessões"; "o que se repete já é coberto pelo agente X") e, se houver, as sugestões menores (regra na memória, hook). Não force uma sugestão.

## 6. Próximo passo
Sem sugestão de agente: não pergunte nada; apague a pasta dos digests e termine. Regras, hooks e manutenções ficam como recomendação no texto (regra de um agente → `regras.md` dele; regra de todos os agentes do projeto → `regras.md` da pasta comum; nunca o `CLAUDE.md`); só aplique se o usuário pedir.

Com sugestões: pergunte "Quer criar algum agora?" (multisseleção) com as sugestões como opções + "Nenhum por enquanto". A ferramenta de perguntas aceita até 4 opções: com mais de 3 sugestões, pergunte em texto, com a lista numerada.

Para os escolhidos, siga o modo **Criar**, sem minerar de novo e sem a fase 0 (a configuração já foi lida no começo deste modo; se `configuracao.feita` = `nao`, a fase 0 roda agora, guia 00):
1. Fase 1 (ler o projeto), uma vez: ainda não foi feita.
2. Fase 2 sem rodar o minerador, uma vez para todos os escolhidos: reanalise os **mesmos digests** com o prompt do guia 02, com `<FOCO>` = as sugestões escolhidas (o que se achou aqui são candidatos, não as regras, mudanças e reclamações que a ficha e a memória precisam).
3. Fases 3 a 7 para cada escolhido. O "jeito de escrever" alimenta a `description` do agente. Os digests ficam até a fase 3 do **último** escolhido (o guia 02 manda apagar ao fim da fase 3; aqui, só na do último).

Sugestão de **agente de usuário** (escopo "todos"): crie com `agente.local` = `usuario` só nesta execução (anote na ficha, "Configuração desta execução") e siga a seção "Agente `usuario` (global)" do guia 07.

No fim, apague a pasta dos digests.
