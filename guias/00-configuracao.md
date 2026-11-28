# 00 · Configuração guiada (primeira etapa)

Antes de qualquer outra coisa, o usuário decide como o kit vai trabalhar. Muita gente não sabe o que é "esforço", "escopo de memória" ou "dreaming", então **você explica cada item em linguagem simples, sugere um valor e pergunta uma coisa por vez**. As respostas são gravadas no `CONFIG.md`.

## Como perguntar
- **Uma pergunta por chamada** da ferramenta de perguntas (sem a ferramenta: uma pergunta em texto por vez, opções numeradas). Nunca agrupe.
- O texto da pergunta já traz a explicação (2–3 frases, sem jargão; se usar um termo técnico, explique). O usuário pode estar vendo só a caixa da pergunta.
- Opção recomendada primeiro, com "(Recomendado)" e o porquê em uma frase. O valor atual do `CONFIG.md` aparece marcado como "(atual)".
- Use o projeto quando ajudar: "este projeto chama APIs pagas, então…".
- Diga em que ponto está: "Pergunta 3 de 11" (essenciais: 11; "ajustar tudo": conte as essenciais mais as avançadas do Passo 3 e use esse total).
- Se o usuário responder "tanto faz" ou "não sei": aplique a recomendada e siga.
- Grave cada resposta no `CONFIG.md` **na hora**, trocando só o valor em negrito da chave (exceto no modo "só para este agente": aí vai para a ficha).

## Passo 1: primeira pergunta
Quando esta fase roda: no modo **criar**, sempre (é só esta pergunta para quem já configurou), exceto quando a criação vem encadeada do modo sugerir (guia 10); em "revisar configuração", sempre; nos outros modos (diagnosticar, manutenção, sugerir, dreaming), só se `configuracao.feita` = `nao`.

Antes de qualquer outra pergunta, uma única escolha. O texto da pergunta explica: "Posso usar uma configuração padrão pronta (Sonnet 5.5 para as leituras, 100 conversas antigas, memória compartilhada entre worktrees, faxina semanal, até US$ 10 por ação sem perguntar) ou você mesmo decide cada item, em 11 perguntas rápidas com explicação."

Opções, nesta ordem (se `configuracao.feita` já tem data: a opção 3 vem primeiro e só ela leva "(Recomendado)"; tire o rótulo da opção 1 e comece o texto da pergunta por "Você já tem uma configuração salva (resumo acima)."):
1. **Configurar eu mesmo (Recomendado)**: o agente fica do seu jeito. São 11 perguntas, uma por vez. → Passo 2.
2. **Usar o padrão**: mais rápido, bom para criar um agente agora e ajustar depois. → Passo 1b.
3. **Usar minha configuração salva**: só aparece se `configuracao.feita` no `CONFIG.md` for diferente de `nao` (uma data, com ou sem "(padrão)"). Antes da pergunta, mostre um resumo de 6 linhas do que está salvo. → não grava nada, não repete o resumo e não pergunta do `cleanupPeriodDays`: vá direto ao fim do Passo 4 ("para onde ir").
4. **Ajustar tudo, incluindo as avançadas**: todas as chaves, cerca de 40 perguntas. → Passo 2 e depois Passo 3.

Se o usuário disser em texto livre "só para este agente": a base é a configuração salva (na primeira vez, aplique antes o padrão de fábrica, Passo 1b). Pergunte em texto "o que você quer diferente neste agente?" (dê 4 ou 5 exemplos: onde fica a memória, modelo, tetos de gasto, agente de projeto ou global), ache as chaves correspondentes e pergunte só essas, uma por vez. Depois vá ao fim do Passo 4. As respostas valem só agora: anote-as na ficha, seção "Configuração desta execução"; elas têm precedência sobre o `CONFIG.md` até o fim desta criação, e o `CONFIG.md` não muda.

## Passo 1b: aplicar o padrão
1. Grave no `CONFIG.md` os valores da tabela "Padrão de fábrica" abaixo, trocando só o valor em negrito de cada chave.
2. Grave `configuracao.feita`: **<data de hoje> (padrão)**.
3. Mostre em 5 linhas o que ficou valendo e diga: "Para mudar depois, peça 'revisar configuração do criar-agente' ou edite o CONFIG.md."
4. Vá para o Passo 4 (só a parte do `cleanupPeriodDays` e "para onde ir").

## Padrão de fábrica
Valores usados quando o usuário escolhe "Usar o padrão". Esta tabela não muda quando o `CONFIG.md` muda: é a referência fixa. Quem escolhe o padrão quer rapidez, por isso a entrevista do agente fica só nas perguntas obrigatórias. Para mudar o padrão de fábrica, edite aqui.

| Chave | Padrão |
|---|---|
| `modelo.leitura` | claude-sonnet-5-5 |
| `esforco.leitura` | medium |
| `modelo.julgamento` | sessao |
| `modelo.agente_padrao` | inherit |
| `esforco.agente_padrao` | high |
| `mineracao.sessoes` | 100 |
| `mineracao.por_lote` | 20 |
| `mineracao.corte_mensagem` | 700 |
| `mineracao.minimo_paralelo` | 5 |
| `mineracao.reter_historico_dias` | 3650 |
| `sugestao.escopo` | projeto |
| `sugestao.sessoes` | 100 |
| `sugestao.minimo_sessoes` | 3 |
| `sugestao.nota_minima` | 17 |
| `sugestao.max` | 5 |
| `entrevista.perguntas_por_rodada` | 4 |
| `entrevista.modo` | so_obrigatorias |
| `memoria.escopo_padrao` | user |
| `memoria.quando_gravar` | na_hora |
| `memoria.limite_memory_md` | 150 |
| `memoria.nunca_esquecer_max` | 15 |
| `memoria.promover_apos` | 2 |
| `memoria.diario` | sim |
| `memoria.git` | sim |
| `memoria.commit_automatico` | sim |
| `memoria.commit_em_branch_teste` | nao |
| `dreaming.sugerir_apos_dias` | 7 |
| `dreaming.sugerir_apos_diarios` | 10 |
| `dreaming.max_sessoes` | 30 |
| `dreaming.aplicar_sozinho` | mesclar, contadores, mover_diarios, estado_atual |
| `autonomia.moeda` | USD |
| `autonomia.teto_por_acao` | 10 |
| `autonomia.teto_por_dia` | 30 |
| `autonomia.tentativas_erro` | 3 |
| `autonomia.guarda` | sim |
| `autonomia.guarda_sessao` | perguntar |
| `autonomia.push_e_pr` | pergunta |
| `git.identidade_faltando` | perguntar |
| `git.versionar_gerados` | perguntar |
| `teste.palavras` | testar, teste, só ver, experimenta, rascunho, POC, prova de conceito |
| `teste.local` | branch |
| `agente.prefixo` | projeto |
| `agente.local` | projeto |
| `agente.prompt_max_linhas` | 150 |
| `agente.idioma` | pt-BR |

## Passo 2: essenciais (nesta ordem)

1. **Modelo das leituras pesadas** (`modelo.leitura` + `esforco.leitura`)
   Explique: "Para criar o agente, eu leio muitas conversas antigas e arquivos. Esse trabalho braçal pode rodar num modelo mais barato e rápido, e eu fico só com as decisões. Esforço é o quanto o modelo pensa antes de responder: mais esforço = melhor e mais caro."
   Opções (grave o ID entre parênteses): Sonnet 5.5, esforço médio (`claude-sonnet-5-5` + `medium`) (Recomendado: bom e barato para leitura) · Sonnet 5.5, esforço alto (`claude-sonnet-5-5` + `high`) · Haiku 5.5, esforço médio (`claude-haiku-5-5` + `medium`) (mais barato, pode deixar passar detalhes) · Opus 5.5, esforço médio (`claude-opus-5-5` + `medium`) (mais caro).

2. **Quantas conversas antigas ler** (`mineracao.sessoes`)
   Explique: "É nas conversas passadas que estão suas reclamações, regras e mudanças de ideia. Mais conversas = agente mais completo, mas leva mais tempo e custa mais."
   Opções: 100 (Recomendado) · 50 · 30 (projeto novo ou orçamento curto) · 200.

3. **Onde guardar a memória dos agentes** (`memoria.escopo_padrao`)
   Explique: "A memória é o que o agente aprende e não pode esquecer. Fora do projeto, ela é a mesma em todas as cópias de trabalho (worktrees) e não se perde. Dentro do projeto, vai junto no git e outras pessoas podem usar, mas cada worktree fica com uma cópia diferente."
   Opções: Fora do projeto, só minha (`user`) (Recomendado) · Dentro do projeto, compartilhada pelo git (`project`). Se escolher `project`, avise: com `memoria.commit_automatico` = `sim`, o agente commita a memória sozinho na branch em que estiver (inclusive a `main`; nunca numa `teste/*`). Se não quiser isso, mude `memoria.commit_automatico` para `nao`.

4. **Quando o agente anota o que aprendeu** (`memoria.quando_gravar`)
   Explique: "Na hora: assim que você corrige algo, ele anota. Gasta um pouco mais, mas não perde nada se a sessão cair. No fim: anota tudo junto no final, mais barato, mas uma sessão interrompida perde o aprendizado."
   Opções: Na hora (`na_hora`) (Recomendado) · No fim da tarefa (`fim_da_tarefa`).

5. **Moeda e gasto por ação sem perguntar** (`autonomia.moeda` + `autonomia.teto_por_acao`)
   Explique: "Alguns agentes usam coisas pagas (APIs, nuvem, outros modelos). Até este valor por ação ele decide sozinho; acima, ele te pergunta antes."
   Opções: US$ 10 (Recomendado) · US$ 1 · US$ 50 · Nunca gastar sem perguntar (0). A moeda fica como está no `CONFIG.md` (`autonomia.moeda`); se o usuário responder em outra moeda (ex.: "50 reais"), grave o número e a moeda dele. Se a resposta for 0: grave também `autonomia.teto_por_dia` = 0 e pule a pergunta 6.

6. **Gasto máximo por dia sem perguntar** (`autonomia.teto_por_dia`)
   Explique: "Proteção contra muitas ações pequenas que somadas viram uma conta grande. Ao chegar neste total no dia, ele passa a perguntar."
   Opções: 3× o valor por ação (Recomendado; mostre o número) · igual ao valor por ação · 10× o valor por ação.

7. **Publicar fora do computador** (`autonomia.push_e_pr`)
   Explique: "Enviar código para o GitHub (push) ou abrir um pedido de revisão (PR) sai da sua máquina e outras pessoas podem ver. Ele pode perguntar antes, ou fazer e te avisar."
   Opções: Perguntar antes (`pergunta`) (Recomendado) · Fazer e avisar (`avisa`).

8. **Onde fazer testes** (`teste.local`)
   Explique: "Quando você disser 'só quero testar', o agente faz o teste separado, sem mexer no projeto principal e sem criar regra nova. Branch é um ramo do git, fácil de jogar fora. Worktree é uma cópia separada da pasta. Pasta sandbox é um diretório de rascunho."
   Opções: Branch `teste/<tema>` (`branch`) (Recomendado) · Worktree (`worktree`) · Pasta `sandbox/` (`pasta`).

9. **Faxina da memória (dreaming)** (`dreaming.sugerir_apos_dias`)
   Explique: "Com o tempo a memória acumula repetições e regras velhas. O dreaming é uma faxina: relê as conversas recentes, junta o repetido, aposenta o que mudou e destaca os erros que voltaram. O agente te avisa quando estiver na hora."
   Opções: Toda semana (7) (Recomendado) · A cada 2 semanas (14) · Todo mês (30) · Só quando eu pedir (0).

10. **Tamanho da entrevista do agente** (`entrevista.modo`)
    Explique: "Depois desta configuração, faço perguntas sobre o agente em si. Posso parar quando o básico estiver confirmado, ou seguir com detalhes até você dizer chega."
    Opções: Até eu dizer chega (`ate_eu_parar`) (Recomendado: agente mais afinado) · Só o essencial (`so_obrigatorias`).

11. **Guardar os arquivos do agente no git** (`git.versionar_gerados`)
    Explique: "No fim eu crio alguns arquivos no projeto (o agente e as travas dele). Guardar no git (commit) é o que faz o agente existir nas outras cópias do projeto e permite desfazer. O commit fica só no seu computador; não envio nada para fora."
    Opções: Perguntar na hora (Recomendado) (`perguntar`) · Commitar e me avisar (`commitar`) · Não commitar, eu faço (`nao`).

## Passo 3: avançadas (só se escolheu "Ajustar tudo")
Uma por vez, mesmo formato, para as demais chaves do `CONFIG.md`: `modelo.julgamento`, `modelo.agente_padrao`, `esforco.agente_padrao`, `mineracao.por_lote`, `mineracao.corte_mensagem`, `mineracao.minimo_paralelo`, `mineracao.reter_historico_dias`, `sugestao.escopo`, `sugestao.sessoes`, `sugestao.minimo_sessoes`, `sugestao.nota_minima`, `sugestao.max`, `entrevista.perguntas_por_rodada`, `memoria.limite_memory_md`, `memoria.nunca_esquecer_max`, `memoria.promover_apos`, `memoria.diario`, `memoria.git`, `memoria.commit_automatico`, `memoria.commit_em_branch_teste`, `git.identidade_faltando`, `dreaming.sugerir_apos_diarios`, `dreaming.max_sessoes`, `dreaming.aplicar_sozinho`, `autonomia.tentativas_erro`, `autonomia.guarda`, `autonomia.guarda_sessao`, `teste.palavras`, `agente.prefixo`, `agente.local`, `agente.prompt_max_linhas`, `agente.idioma`. Explique cada uma com base na descrição que está ao lado dela no `CONFIG.md`. Chave de número ou de lista: ofereça o valor atual e duas alternativas razoáveis (metade e dobro, ou a lista sem/com um item); o usuário pode digitar outro. Em qualquer pergunta, se o valor atual não estiver entre as opções, acrescente-o como opção "(atual)". A opção recomendada das avançadas é o valor atual do `CONFIG.md` (marque "(atual, Recomendado)"), exceto quando o projeto pedir outra coisa e você disser por quê.

## Passo 4: fechar
- Grave `configuracao.feita`: **<data de hoje>** (não grave se a escolha foi "só para este agente" ou "usar minha configuração salva").
- Mostre um resumo de 5–8 linhas do que ficou decidido e diga que dá para mudar depois pedindo "revisar configuração" ou editando o `CONFIG.md`.
- Se `cleanupPeriodDays` não está no `settings.json` da pasta de configuração **desta sessão** (`${CLAUDE_CONFIG_DIR:-~/.claude}/settings.json`; confira com `echo $CLAUDE_CONFIG_DIR`), pergunte (uma pergunta) se pode adicionar `"cleanupPeriodDays": <mineracao.reter_historico_dias>`. Explique: "O Claude Code apaga conversas com mais de 30 dias. Isso faz ele guardar por mais tempo, e o histórico é o que deixa os agentes bons."
- **Quadro no GitHub** (`quadro.usar`): no modo **criar**, se `quadro.usar` = `perguntar`, faça esta pergunta **toda vez**, qualquer que tenha sido o caminho acima (inclusive "usar o padrão" e "usar minha configuração salva"), e anote a resposta na ficha (vale para este agente; o `CONFIG.md` não muda). Explique: "Posso criar um quadro no GitHub Projects (privado, na sua conta) com as colunas Precisa de você · Aguardando agente · A fazer · Fazendo · Feito. O agente põe ali o que precisa de você e o andamento do trabalho. Você conversa com ele nos comentários de cada card, no PC ou no app do celular: comenta, o card vai para Aguardando agente, ele marca 👀 e responde embaixo; se a resposta ainda depende de você, o card volta para Precisa de você, até resolver. Cria um repositório privado só para guardar os cards (sem código). Precisa do `gh` logado." Opções: Sim, criar o quadro (Recomendado) · Não, só o resumo no terminal. Com `sim`/`nao` no `CONFIG.md`, não pergunte: aplique.
  Se a resposta for sim e `quadro.vigia` = `perguntar`, pergunte também (anote na ficha): "Quer que um vigia rode de 5 em 5 minutos (sem gastar Claude, só o `gh`) para mover o card para Aguardando agente assim que você comentar? Sem ele, o card só muda de coluna quando o agente começar a próxima sessão." Opções: Sim (Recomendado) · Não.
- **Para onde ir**: pedido "revisar configuração" → pare aqui. Senão, sincronize o `kit-analista` (SKILL.md, passo 2) e volte ao que foi pedido: no modo criar, fase 1; nos outros modos, o guia do modo (08, 09, 10 ou 06).
