# 00 · Configuração guiada

**Na primeira vez, o kit não pergunta nada de configuração**: aplica o padrão de fábrica e avisa em uma linha (Passo 1). As perguntas deste guia só aparecem quando o usuário pede ("revisar configuração", "quero configurar"). Quando aparecem, a regra é: **só pergunte o que o projeto torna necessário.** Antes de ler o projeto vão só as duas perguntas que mudam a leitura; o resto vem depois da leitura, e o que o projeto não tem (custo, remote, experimentos, git) recebe um valor seguro sem pergunta (seção "O que o projeto dispensa"). Muita gente não sabe o que é "esforço", "escopo de memória" ou "dreaming", então **você explica cada item em linguagem simples, sugere um valor e pergunta uma coisa por vez**. As respostas são gravadas no `CONFIG.local.md`.

**Onde a configuração mora.** As escolhas ficam em `${CLAUDE_CONFIG_DIR:-~/.claude}/criar-agente/CONFIG.local.md`, fora da pasta do kit, porque atualizar o kit troca a pasta dele. Exceção: instalação antiga que já tem um `CONFIG.local.md` na pasta do kit continua usando esse (leia e grave lá). Regra única: o `CONFIG.local.md` **sobrepõe** o `CONFIG.md` chave por chave: vale o que está no local, e a chave que faltar nele vale a do `CONFIG.md` (o padrão de fábrica). Toda leitura deste guia ("valor atual", `configuracao.feita`, configuração salva) segue essa regra. Toda gravação vai no `CONFIG.local.md`: se ele ainda não existe, crie a pasta e o arquivo copiando o `CONFIG.md` inteiro, troque o aviso do topo ("Padrão de fábrica do kit. Não edite este arquivo…") por "Suas escolhas. Este arquivo sobrepõe o `CONFIG.md` chave por chave; pode editar." e só então mude os valores. **Nunca altere o `CONFIG.md`.**

## Como perguntar
- **Uma pergunta por chamada** da ferramenta de perguntas (sem a ferramenta: uma pergunta em texto por vez, opções numeradas). Nunca agrupe.
- O texto da pergunta já traz a explicação (2–3 frases, sem jargão; se usar um termo técnico, explique). O usuário pode estar vendo só a caixa da pergunta.
- Opção recomendada primeiro, com "(Recomendado)" e o porquê em uma frase. O valor atual da configuração aparece marcado como "(atual)".
- Use o projeto quando ajudar: "este projeto chama APIs pagas, então…".
- Diga em que ponto está, contando só o que vai ser perguntado de fato: antes da leitura, "Pergunta 1 de 2 (antes de eu ler o projeto)"; depois, "Pergunta 3 de N", com N = essenciais que sobraram depois dos pulos ("ajustar tudo": some as avançadas do Passo 3).
- Se o usuário responder "tanto faz" ou "não sei": aplique a recomendada e siga.
- Grave cada resposta no `CONFIG.local.md` **na hora**, trocando só o valor em negrito da chave (exceto no modo "só para este agente": aí vai para a ficha).

## Passo 1: primeira vez
**Modos criar e manutenção com `configuracao.feita` = `nao`: não pergunte nada.** Aplique o padrão de fábrica (Passo 1b) e siga. O aviso é uma linha, sem ser pergunta: "Usei a configuração padrão: memória fora do projeto, faxina automática da memória, leituras no Sonnet, até US$ 10 por ação sem perguntar (só se o projeto tiver custo). Para mudar: 'revisar configuração do criar-agente'." Exceção: se o pedido já diz que o usuário quer configurar ("quero configurar antes", "configure comigo"), faça a escolha abaixo.

Dreaming, diagnosticar, sugerir e atualizar todos nunca passam por aqui: sem configuração feita, usam o padrão de fábrica sem gravar nada e avisam em uma linha (SKILL.md, passo 3).

**Com configuração salva, o modo criar não pergunta nada aqui.** Diga em uma linha: "Usando sua configuração de <data>. Para mudar: 'revisar configuração' ou 'só para este agente'." e vá para a fase 1. Depois da fase 2, aplique "O que o projeto dispensa" e siga para a entrevista (quadro e histórico entram nela: Passo 4 e guia 03). Criação encadeada do modo sugerir (guia 10): igual, sem a linha.

**A escolha** (só em "revisar configuração" ou quando o usuário pediu para configurar): antes de qualquer outra pergunta, uma única escolha. O texto da pergunta explica: "Posso usar uma configuração padrão pronta (Sonnet 5.5 para as leituras, 100 conversas antigas, memória compartilhada entre worktrees, faxina automática da memória a cada 1 a 5 dias, até US$ 10 por ação sem perguntar) ou você mesmo decide cada item: 2 perguntas agora e, depois que eu ler o projeto, só as que fizerem sentido para ele (no máximo mais 9)."

Opções, nesta ordem (em "revisar configuração" com `configuracao.feita` já com data: a opção 3 vem primeiro e só ela leva "(Recomendado)"; tire o rótulo da opção 1 e comece o texto da pergunta por "Você já tem uma configuração salva (resumo acima)."):
1. **Configurar eu mesmo (Recomendado)**: o agente fica do seu jeito. Até 11 perguntas de configuração, uma por vez (as que o projeto não precisa são puladas). → Passo 2.
2. **Usar o padrão**: mais rápido, bom para criar um agente agora e ajustar depois. → Passo 1b.
3. **Usar minha configuração salva**: só aparece se `configuracao.feita` na configuração for diferente de `nao` (uma data, com ou sem "(padrão)"). Antes da pergunta, mostre um resumo de 6 linhas do que está salvo. → não grava nada e não repete o resumo: vá direto ao fim do Passo 4 ("para onde ir").
4. **Ajustar tudo, incluindo as avançadas**: quase todas as chaves, cerca de 40 perguntas (as do quadro ficam de fora, ver Passo 3). → Passo 2 e depois Passo 3.

Se o usuário disser em texto livre "só para este agente": a base é a configuração salva (na primeira vez, aplique antes o padrão de fábrica, Passo 1b). Pergunte em texto "o que você quer diferente neste agente?" (dê 4 ou 5 exemplos: onde fica a memória, modelo, tetos de gasto, agente de projeto ou global), ache as chaves correspondentes e pergunte só essas, uma por vez. Depois vá ao fim do Passo 4. As respostas valem só agora: anote-as na ficha, seção "Configuração desta execução"; elas têm precedência sobre a configuração salva até o fim desta criação, e a configuração salva não muda.

## Passo 1b: aplicar o padrão
1. Grave no `CONFIG.local.md` os valores da tabela "Padrão de fábrica" abaixo, trocando só o valor em negrito de cada chave.
2. Grave `configuracao.feita`: **<data de hoje> (padrão)**.
3. Mostre em 5 linhas o que ficou valendo e diga: "Para mudar depois, peça 'revisar configuração do criar-agente' ou edite o CONFIG.local.md."
4. Vá para o Passo 4 (só "para onde ir"). Histórico e quadro, também do Passo 4, ficam para a entrevista.

## Padrão de fábrica
Valores usados na primeira vez (sem perguntar) e quando o usuário escolhe "Usar o padrão". Esta tabela não muda quando a sua configuração muda: é a referência fixa, e o `CONFIG.md` do kit traz estes mesmos valores. Quem usa o padrão quer rapidez na parte técnica e controle sobre o agente, por isso a entrevista do agente abre com o porquê e com quão específico você quer ser (Normal = até 16 perguntas, Muito, Pouco; guia 03: por que você está criando o agente e até 16 perguntas sobre ele; o técnico vira linha do resumo) e o quadro é a página HTML, sem pergunta. Para mudar o padrão de fábrica, edite aqui e no `CONFIG.md`.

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
| `entrevista.ensaio` | sim |
| `entrevista.critico` | sim |
| `revisao.revisor` | sim |
| `revisao.entregas_treino` | 5 |
| `entrevista.modo` | perguntar |
| `memoria.escopo_padrao` | user |
| `memoria.quando_gravar` | na_hora |
| `memoria.limite_memory_md` | 150 |
| `memoria.nunca_esquecer_max` | 15 |
| `memoria.promover_apos` | 2 |
| `memoria.diario` | sim |
| `memoria.git` | sim |
| `memoria.commit_automatico` | sim |
| `memoria.commit_em_branch_teste` | nao |
| `dreaming.min_dias` | 1 |
| `dreaming.max_dias` | 5 |
| `dreaming.min_diarios` | 3 |
| `dreaming.max_diarios` | 10 |
| `dreaming.max_sessoes` | 30 |
| `dreaming.aplicar_sozinho` | mesclar, contadores, mover_diarios, estado_atual, regras_do_dono |
| `autonomia.moeda` | USD |
| `autonomia.teto_por_acao` | 10 |
| `autonomia.teto_por_dia` | 30 |
| `quadro.usar` | html |
| `quadro.nome` | projeto |
| `quadro.vigia` | perguntar |
| `quadro.teto_pedido` | 5 |
| `quadro.arquivar_dias` | 14 |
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

Quando perguntar cada uma:
- **Modo criar**: pergunte a 1 e a 2 agora (são as únicas que mudam a leitura), sincronize o `kit-analista` (SKILL.md, passo 2), faça as fases 1 e 2 e só então pergunte da 3 à 11, pulando o que a seção "O que o projeto dispensa" mandar.
- **Manutenção** (primeira configuração fora do criar): faça a sondagem rápida daquela seção e pergunte da 1 à 11 em sequência, com os mesmos pulos.
- **"Revisar configuração"**: pergunte todas, sem pular (o usuário pediu para ver tudo).

1. **Modelo das leituras pesadas** (`modelo.leitura` + `esforco.leitura`)
   Explique: "Para criar o agente, eu leio muitas conversas antigas e arquivos. Esse trabalho braçal pode rodar num modelo mais barato e rápido, e eu fico só com as decisões. Esforço é o quanto o modelo pensa antes de responder: mais esforço = melhor e mais caro."
   Opções (grave o ID entre parênteses): Sonnet 5.5, esforço médio (`claude-sonnet-5-5` + `medium`) (Recomendado: bom e barato para leitura) · Sonnet 5.5, esforço alto (`claude-sonnet-5-5` + `high`) · Haiku 5.5, esforço médio (`claude-haiku-5-5` + `medium`) (mais barato, pode deixar passar detalhes) · Opus 5.5, esforço médio (`claude-opus-5-5` + `medium`) (mais caro).

2. **Quantas conversas antigas ler** (`mineracao.sessoes`)
   Explique: "É nas conversas passadas que estão suas reclamações, regras e mudanças de ideia. Mais conversas = agente mais completo, mas leva mais tempo e custa mais."
   Opções: 100 (Recomendado) · 50 · 30 (projeto novo ou orçamento curto) · 200.

3. **Onde guardar a memória dos agentes** (`memoria.escopo_padrao`)
   Explique: "A memória é o que o agente aprende e não pode esquecer. Fora do projeto, ela é a mesma em todas as cópias de trabalho (worktrees) e não se perde. Dentro do projeto, vai junto no git e outras pessoas podem usar, mas cada worktree fica com uma cópia diferente."
   Opções: Fora do projeto, só minha (`user`) (Recomendado) · Dentro do projeto, compartilhada pelo git (`project`). Se escolher `project`, avise: com `memoria.commit_automatico` = `sim`, o agente commita a memória sozinho na branch em que estiver (inclusive a `main`; nunca numa `teste/*`, `test/*` ou `sandbox/*`). Se não quiser isso, mude `memoria.commit_automatico` para `nao`.

4. **Quando o agente anota o que aprendeu** (`memoria.quando_gravar`)
   Explique: "Na hora: assim que você corrige algo, ele anota. Gasta um pouco mais, mas não perde nada se a sessão cair. No fim: anota tudo junto no final, mais barato, mas uma sessão interrompida perde o aprendizado."
   Opções: Na hora (`na_hora`) (Recomendado) · No fim da tarefa (`fim_da_tarefa`).

5. **Moeda e gasto por ação sem perguntar** (`autonomia.moeda` + `autonomia.teto_por_acao`)
   Explique: "Alguns agentes usam coisas pagas (APIs, nuvem, outros modelos). Até este valor por ação ele decide sozinho; acima, ele te pergunta antes."
   Opções: US$ 10 (Recomendado) · US$ 1 · US$ 50 · Nunca gastar sem perguntar (0). A moeda fica como está na configuração (`autonomia.moeda`); se o usuário responder em outra moeda (ex.: "50 reais"), grave o número e a moeda dele. Se a resposta for 0: grave também `autonomia.teto_por_dia` = 0 e pule a pergunta 6.

6. **Gasto máximo por dia sem perguntar** (`autonomia.teto_por_dia`)
   Explique: "Proteção contra muitas ações pequenas que somadas viram uma conta grande. Ao chegar neste total no dia, ele passa a perguntar."
   Opções: 3× o valor por ação (Recomendado; mostre o número) · igual ao valor por ação · 10× o valor por ação.

7. **Publicar fora do computador** (`autonomia.push_e_pr`)
   Explique: "Enviar código para o GitHub (push) ou abrir um pedido de revisão (PR) sai da sua máquina e outras pessoas podem ver. Ele pode perguntar antes, ou fazer e te avisar."
   Opções: Perguntar antes (`pergunta`) (Recomendado) · Fazer e avisar (`avisa`).

8. **Onde fazer testes** (`teste.local`)
   Explique: "Quando você disser 'só quero testar', o agente faz o teste separado, sem mexer no projeto principal e sem criar regra nova. Branch é um ramo do git, fácil de jogar fora. Worktree é uma cópia separada da pasta. Pasta sandbox é um diretório de rascunho."
   Opções: Branch `teste/<tema>` (`branch`) (Recomendado) · Worktree (`worktree`) · Pasta `sandbox/` (`pasta`).

9. **Faxina da memória (dreaming)** (`dreaming.min_dias`, `dreaming.max_dias`, `dreaming.min_diarios`, `dreaming.max_diarios`)
   Explique: "Com o tempo a memória acumula repetições e regras velhas, e um agente não fica sabendo do que o outro mudou. O dreaming é a faxina do projeto inteiro: relê as conversas e o código recentes, junta o repetido, aposenta o que mudou e leva a cada agente o que os outros avisaram. Ele roda sozinho, em segundo plano, quando você abre o Claude Code no projeto e já está na hora (se o computador estava desligado, roda na próxima vez). O que você mesmo disse (regra, correção, mudança de ideia) ele grava sozinho na memória do agente e avisa; o que ele só deduziu fica esperando o seu ok. Rodar gasta tokens, então dois números controlam a frequência: tempo e volume de notas dos agentes (cada execução de um agente gera uma nota)."
   Opções (grave os quatro números): Equilibrado: no mínimo 1 dia entre faxinas; roda aos 5 dias se houver 3 notas, ou antes se juntar 10 (`1 / 5 / 3 / 10`) (Recomendado) · Frequente, para muitos agentes ativos: `1 / 2 / 3 / 6` (memória mais em dia, gasta mais) · Econômico: `3 / 14 / 5 / 20` · Só quando eu pedir (`max_dias` = 0; os outros ficam como estão). O usuário pode digitar os próprios números.

10. **Tamanho da entrevista do agente** (`entrevista.modo`)
    Explique: "Depois desta configuração, faço perguntas sobre o agente em si. Posso parar quando o básico estiver confirmado, ou seguir com detalhes até você dizer chega."
    A pergunta "quão específico?" é feita em toda criação; aqui você só escolhe qual opção vem recomendada. Opções: Sem preferência (`perguntar`) (Recomendado: Normal vem recomendado) · Detalhado (`detalhado`: por que você está criando o agente e até 16 perguntas sobre ele; nada técnico) · Simples (`simples`: rápido, duas perguntas, o que ele faz e as regras do projeto, e um resumo do resto para você aprovar) · Só o essencial (`so_obrigatorias`: uma rodada por assunto obrigatório) · Até eu dizer chega (`ate_eu_parar`: agente mais afinado, muitas perguntas).

11. **Guardar os arquivos do agente no git** (`git.versionar_gerados`)
    Explique: "No fim eu crio alguns arquivos no projeto (o agente e as travas dele). Guardar no git (commit) é o que faz o agente existir nas outras cópias do projeto e permite desfazer. O commit fica só no seu computador; não envio nada para fora."
    Opções: Perguntar na hora (Recomendado) (`perguntar`) · Commitar e me avisar (`commitar`) · Não commitar, eu faço (`nao`).

## O que o projeto dispensa
Pergunta sobre algo que o projeto não tem é ruído. Levante quatro sinais, com evidência, e anote na ficha (linha "Aplicabilidade"):

- **git**: `git rev-parse --show-toplevel` funciona?
- **remote**: `git remote -v` lista algum?
- **custo**: há ponto de custo no retrato (guia 01, item 8) ou na seção CUSTOS da mineração (guia 02)?
- **experimentos**: a seção EXPERIMENTOS da mineração tem algum item, ou o usuário usa as palavras de `teste.palavras` no histórico?

Sondagem rápida (quando não houve fases 1 e 2): os dois comandos git, mais uma busca por SDKs e serviços pagos nos manifests e no `.env.example`. Experimentos ficam como "não".

| Sinal | Pergunta que some | Grava no `CONFIG.local.md` (só na primeira configuração) | Vale para o agente (ficha, em toda criação) |
|---|---|---|---|
| sem custo | 5 e 6; item 6 da entrevista | `autonomia.teto_por_acao` e `teto_por_dia` = 0 | teto 0 (mesmo que o CONFIG tenha outro valor), "Recursos com custo: nenhum", seção Dinheiro do agente em uma linha, sem `custos.md` |
| sem remote | 7 | `autonomia.push_e_pr` = `pergunta` | push/PR fica 🟠, sem confirmar na entrevista |
| sem experimentos | 8; modo teste sai da 8c da entrevista | `teste.local` = `branch` (com git) ou `pasta` (sem git) | `teste.local` do CONFIG (sem git: `pasta`); a seção "Modo teste" do agente continua existindo |
| sem git | 3 e 11 | `memoria.escopo_padrao` = `user`, `git.versionar_gerados` = `nao` | os mesmos |

Regras:
- **Na dúvida, pergunte.** Sinal ambíguo (ex.: chave de API no `.env.example` sem uso claro) não dispensa nada.
- Todo valor aplicado sem pergunta é o mais cauteloso: se o projeto ganhar custo ou remote depois, o agente pergunta em vez de agir.
- **Avise uma vez, sem ser pergunta**, na abertura da entrevista (ou no resumo do Passo 4): "Não encontrei serviços pagos nem remote neste projeto, então não perguntei sobre gasto nem push: gasto fica em 0 (ele sempre pergunta) e push pede sua confirmação. Se estiver errado, me diga." Se o usuário corrigir, faça a pergunta normalmente.

## Passo 3: avançadas (só se escolheu "Ajustar tudo")
Uma por vez, mesmo formato, para as demais chaves do `CONFIG.md`: `modelo.julgamento`, `modelo.agente_padrao`, `esforco.agente_padrao`, `mineracao.por_lote`, `mineracao.corte_mensagem`, `mineracao.minimo_paralelo`, `mineracao.reter_historico_dias`, `sugestao.escopo`, `sugestao.sessoes`, `sugestao.minimo_sessoes`, `sugestao.nota_minima`, `sugestao.max`, `entrevista.perguntas_por_rodada`, `entrevista.ensaio`, `entrevista.critico`, `memoria.limite_memory_md`, `memoria.nunca_esquecer_max`, `memoria.promover_apos`, `memoria.diario`, `memoria.git`, `memoria.commit_automatico`, `memoria.commit_em_branch_teste`, `git.identidade_faltando`, `dreaming.max_sessoes`, `dreaming.aplicar_sozinho`, `autonomia.tentativas_erro`, `autonomia.guarda`, `autonomia.guarda_sessao`, `teste.palavras`, `agente.prefixo`, `agente.local`, `agente.prompt_max_linhas`, `agente.idioma`. Ficam de fora as cinco do quadro (`quadro.usar`, `quadro.nome`, `quadro.vigia`, `quadro.teto_pedido`, `quadro.arquivar_dias`): só mudam editando o `CONFIG.local.md`. Explique cada uma com base na descrição que está ao lado dela no `CONFIG.md`. Chave de número ou de lista: ofereça o valor atual e duas alternativas razoáveis (metade e dobro, ou a lista sem/com um item); o usuário pode digitar outro. Em qualquer pergunta, se o valor atual não estiver entre as opções, acrescente-o como opção "(atual)". A opção recomendada das avançadas é o valor atual da configuração (marque "(atual, Recomendado)"), exceto quando o projeto pedir outra coisa e você disser por quê.

## Passo 4: fechar
- Grave `configuracao.feita`: **<data de hoje>** (não grave se a escolha foi "só para este agente" ou "usar minha configuração salva").
- Mostre um resumo de 5–8 linhas do que ficou decidido (incluindo o que foi aplicado sem pergunta e por quê) e diga que dá para mudar depois pedindo "revisar configuração" ou editando o `CONFIG.local.md`.
- Se `cleanupPeriodDays` não está no `settings.json` da pasta de configuração **desta sessão** (`${CLAUDE_CONFIG_DIR:-~/.claude}/settings.json`; confira com `echo $CLAUDE_CONFIG_DIR`), não pergunte aqui: vira uma linha para aprovar na entrevista (guia 03, "Como conduzir"), com o palpite de adicionar `"cleanupPeriodDays": <mineracao.reter_historico_dias>`. Explique na linha: "O Claude Code apaga conversas com mais de 30 dias. Isso faz ele guardar por mais tempo, e o histórico é o que deixa os agentes bons."
- **Onde acompanhar os agentes** (`quadro.usar`): no modo **criar**, se `quadro.usar` = `perguntar` **e o projeto ainda não tem quadro** (`<projeto>/.claude/quadro.json` não existe), ela é feita **uma vez**, na entrevista, qualquer que tenha sido o caminho acima e em qualquer modo da entrevista (guia 03, "Escolhas do dono" e 8d). Anote na ficha (vale para o projeto; a configuração não muda). Esta é a única fonte da pergunta: a 8d da entrevista (guia 03) remete a ela. Se o projeto já tem quadro, o agente novo herda: não pergunte. Explique: "Depois de criados, os agentes trabalham e você acompanha como um gerente: o que precisa de você, o que cada um está fazendo, o que vem a seguir e o que já ficou pronto. Onde você quer ver isso?" Opções, nesta ordem, da mais simples para a mais completa. Só uma leva "(Recomendado)", e essa sobe para o primeiro lugar: o **Quadro no GitHub** se `gh auth status` passa e o usuário já falou em acompanhar pelo celular; em qualquer outro caso, a **página HTML**.
  - **Uma página no meu computador (HTML)**: abre no navegador e se atualiza sozinha. Só leitura: para pedir algo você fala com o agente no Claude Code, como hoje. Sem conta, sem login.
  - **Página com pedidos (local)**: a mesma página, ligada por um comando no terminal, onde você também **pede tarefas, responde dúvidas e aprova o plano** do agente. Com ela ligada, um pedido seu faz o agente trabalhar sozinho numa cópia separada do projeto (nada chega à branch principal sem você). Gasta modelo a cada pedido: **ofereça só se o comando `claude` existe no terminal**, e pergunte em seguida o teto: "Quanto, no máximo, um pedido pode gastar sem você dizer outro valor?" Opções: US$ 5 (Recomendado) · US$ 2 · US$ 10 · outro valor. Anote na ficha como `quadro.teto_pedido`.
  - **Quadro no GitHub**: quadro privado na sua conta, com as mesmas colunas. Você comenta no card e o agente responde ali quando rodar. Cria um repositório privado só para guardar os cards (sem código). **Pule esta opção se `gh auth status` falhar** (guia 00, "O que o projeto dispensa": não ofereça o que o projeto não tem).
  - **Não, só o resumo no terminal.**
  Com `html`, `local`, `github` ou `nao` na configuração, não pergunte: aplique (no `local`, o teto é o `quadro.teto_pedido` da configuração).
  Se a resposta for GitHub e `quadro.vigia` = `perguntar`, pergunte também (anote na ficha): "Quer que um vigia rode de 5 em 5 minutos (sem gastar Claude, só o `gh`) para mover o card para Aguardando agente assim que você comentar? Sem ele, o card só muda de coluna quando o agente começar a próxima sessão." Opções: Sim (Recomendado) · Não.
- **Para onde ir**: pedido "revisar configuração" → pare aqui. Senão, sincronize o `kit-analista` (SKILL.md, passo 2) e volte ao que foi pedido: no modo criar, fase 1 se o projeto ainda não foi lido (caminho "usar o padrão"), senão fase 3; na manutenção, o guia 09.
