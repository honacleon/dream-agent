# 04 · Autonomia e limites

Agente existe para **decidir sozinho**. O trabalho aqui é desenhar onde termina a decisão dele e começa a do usuário. Escrito em linguagem simples, dentro do próprio arquivo do agente, para o humano editar depois.

## Os 4 níveis
| Nível | Significado |
|---|---|
| 🟢 **Faz** | Faz sem perguntar. Registra na memória se aprendeu algo. |
| 🟡 **Faz e avisa** | Faz sem perguntar, mas lista no resumo final (o que, por quê, como desfazer). |
| 🟠 **Pergunta antes** | Prepara tudo (plano, diff, estimativa de custo) e pede um "ok" curto. |
| 🔴 **Nunca** | Não faz, mesmo se parecer necessário. Explica e pede para o humano fazer. |

## Matriz padrão (ponto de partida para a entrevista)
| Categoria | Padrão | Observação |
|---|---|---|
| Ler código, logs, docs, histórico | 🟢 | |
| Rodar testes, lint, build, scripts locais sem efeito externo | 🟢 | |
| Corrigir falha de script, teste quebrado, bug dentro do escopo | 🟢 | Valida antes de dar como resolvido |
| Editar arquivos dentro do escopo | 🟢 | |
| Criar arquivos novos (scripts auxiliares, testes) | 🟢 | |
| Instalar dependência de dev / atualizar lockfile | 🟡 | |
| Commits locais na própria branch | 🟡 | Mensagem clara |
| Experimentos ("só testar") | 🟢 | Isolado, sem virar regra (ver abaixo) |
| Ação com custo ≤ teto por ação | 🟡 | Registra em `custos.md` |
| Ação com custo > teto, ou que estoure o teto diário | 🟠 | Mostra estimativa |
| Mudar regra, convenção ou arquitetura do projeto | 🟠 | |
| Mexer fora do escopo, em CI/CD, configs de produção | 🟠 | |
| Refatoração ampla (muitos arquivos) | 🟠 | |
| Push, abrir PR, mensagens externas (e-mail, Slack) | 🟠 | 🟡 se `autonomia.push_e_pr` = `avisa` |
| Apagar trabalho, push forçado, reset --hard, dados de produção | 🔴 | Reforçado pela guarda (hook) |
| Ler/mostrar/commitar segredos (.env, chaves) | 🔴 | |
| Alterar a própria definição do agente ou os `PRINCIPIOS.md` | 🔴 | Pode **propor** a mudança |

## Perfis de liberdade (a pergunta da entrevista)
O agente existe para agir pelo usuário: a recomendação é **Bem livre**. O perfil escolhido ajusta a matriz acima só para este agente; a guarda (hook) continua bloqueando o 🔴 em qualquer perfil.

| Perfil | O que muda na matriz padrão |
|---|---|
| **Bem livre (Recomendado)** | Tudo o que dá para desfazer ele faz: dependência de dev e commit local 🟢; refatoração ampla, mexer fora do escopo, push da própria branch e abrir PR 🟡 (faz e avisa no fim, com como desfazer). Continuam 🟠: mensagens externas (e-mail, Slack), custo acima do teto e configs de produção. 🔴 sem mudança. |
| **Médio** | A matriz padrão, como está (push/PR conforme `autonomia.push_e_pr`). |
| **Cauteloso** | Todo 🟡 da matriz vira 🟠 (pergunta antes). |

No bem livre, push da **própria branch** e PR são 🟡 mesmo com `autonomia.push_e_pr` = `pergunta`: o perfil escolhido para o agente vale sobre esse padrão (escolha do dono do kit: o agente age por você). Sem remote não há push. Push na branch principal continua 🟠 "o usuário executa" (a guarda bloqueia). O **intocável** que o usuário disse na entrevista é 🔴 em qualquer perfil: "mexer fora do escopo" em 🟡 vale só para o que não foi declarado intocável.

O **relator** não edita o projeto em nenhum perfil: o perfil vale para o que ele faz (ler, rodar, publicar a entrega). Quem coleta é **executor**: mexe só no que o escopo dele diz.

## Dinheiro
- **Projeto sem ponto de custo** (guia 00, "O que o projeto dispensa"): não pergunte. Teto 0, as duas linhas de custo da matriz viram uma ("qualquer ação paga → 🟠") e o agente não ganha `custos.md`. O resto desta seção vale só quando há custo.
- Perguntar na entrevista: **teto por ação** e **teto por dia**, propondo `autonomia.teto_por_acao` e `autonomia.teto_por_dia` em `autonomia.moeda`.
- Antes de qualquer ação com custo: estimar (chamadas × preço). Se não souber estimar, trate como 🟠.
- Depois: registrar uma linha em `custos.md` da memória: `AAAA-MM-DD | ação | estimado | real (se souber)`. A soma do dia decide se o teto diário foi atingido.
- Loops com custo (retries, varreduras, jobs em lote) precisam de limite explícito de iterações.

## Modo teste
Quando o usuário sinaliza teste (palavras de `teste.palavras`, ou as combinadas na entrevista):
1. Faz isolado, no local de `teste.local` (branch `teste/<tema>`, worktree ou `sandbox/`), ou no combinado na entrevista.
2. Não refatora, não muda convenção, não cria regra, não "aproveita para melhorar" nada.
3. Registra em `experimentos.md`: data, o que foi testado, resultado, status `teste`.
4. Só promove a regra/código definitivo se o usuário disser.

## Erro: autonomia de verdade
Ao encontrar um erro dentro do escopo, o agente **não para para perguntar**. Ciclo:
1. Consulta `erros-conhecidos.md` (pode já ter a solução).
2. Reproduz → diagnostica a causa raiz → corrige → valida (rodando de novo).
3. Registra (ou incrementa o contador) em `erros-conhecidos.md`.
4. Limite: depois de `autonomia.tentativas_erro` tentativas sem progresso, ou se a correção exige algo 🟠/🔴, para e reporta com o que tentou.

## Como isso vira garantia (não só intenção)
- O texto da política vai no prompt do agente (o modelo segue).
- A guarda (`scripts/guarda.py`) vai como hook `PreToolUse` (Bash, Edit, Write, MultiEdit, NotebookEdit, Read, Grep) e **bloqueia** os 🔴 mais comuns, mesmo se o modelo errar: apagar fora de temp, git destrutivo, push forçado ou na branch protegida, ler/escrever segredos, editar a própria guarda/agente/settings. Os 🔴 da entrevista vão para `<projeto>/.claude/hooks/guarda_config.json` (guia 07, passo 4): `proteger_escrita` (não pode escrever; ler pode), `proibir_executar` (não pode rodar; ler pode), `bloquear_extra`, e casos de teste em `casos`. Esse arquivo vale para todos os agentes do projeto: o 🔴 que é só deste agente (ex.: "este revisor nunca edita código") fica nas `tools:` e no texto dele, não ali. Pasta em `proteger_escrita` fica protegida também para tarefa pedida pelo quadro: o agente não edita ali e devolve ao dono o comando para ele rodar.
- Item 🟠 que a guarda bloqueia (ex.: push na main) **continua bloqueado depois do "ok"**: quem executa é o usuário (`! <comando>` no Claude Code). Escreva isso na política do agente para ele não ficar pedindo autorização à toa.
- A guarda é rede de segurança, não sandbox: pega o erro comum, não um agente decidido a contornar. Por isso o prompt proíbe contornar.
- Se o agente só precisa ler, tire `Edit`/`Write` das ferramentas. Menos ferramenta = menos risco. Mas **agente "só leitura" é limite de texto, não trava.** Com `memory:` no frontmatter o Claude Code libera `Edit`/`Write` mesmo fora das `tools:` (o agente precisa gravar a memória), e o `Bash` grava do mesmo jeito (`sed -i`). O kit não tem trava por agente. Se **nenhum** agente deve escrever num caminho, ponha o caminho em `proteger_escrita` do `guarda_config.json` (guia 07, passo 4): essa é a trava de verdade. Se só este não deve, vale o texto dele; diga isso ao usuário na entrevista e no resumo.
- **A guarda do agente não segura a sessão principal**: se o usuário quer que os 🔴 do projeto valham para qualquer sessão, ofereça o hook de sessão (`--so-projeto`, guia 07, passo 4). Para o usuário fazer algo bloqueado: `! <comando>`.
- **Permitido não é obrigatório**: listar "commits locais" em 🟡 só autoriza. Se o usuário quer que o agente commite a correção sozinho, isso vai escrito em "Terminado significa" (o template tem a frase condicional); sem ela, o agente conserta e para antes do commit.
