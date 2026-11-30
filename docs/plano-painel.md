# Plano do painel de gestão

O painel (`python3 scripts/quadro_local.py servir --global`) é o lugar onde o dono gere os agentes de todos os
projetos: vê o que cada um é, ajusta as regras deles, lê o status do dia, conversa pelos cards e, quando tem
pressa, abre um terminal para resolver na hora. O dono age como gestor: os agentes são a equipe.

## As telas

| Tela | Para quê | Estado |
|---|---|---|
| **Projetos** | Com "todos": cada projeto, os agentes dele e o que cada um faz (o `description` do arquivo do agente). Com um projeto: só ele. | Feita (fase 2) |
| **Agente** | Um agente por dentro: seções do arquivo (regras, princípios, autonomia…), arquivos de memória e últimas atividades. | Leitura feita (fase 2); edição na fase 3 |
| **Status** | O relatório do dia por projeto e agente: o que foi feito, quanto, o que faltou e por quê, bloqueios. Cada problema leva ao card dele. | Fase 4 |
| **Quadro** | Os cards: pedir tarefa, responder dúvida, aprovar plano. | Feita (fase 1) |

Filtro de projeto e de agente no topo, valendo para todas as telas.

## Fases

1. **Painel global** (#2): todos os projetos numa página, filtros, sessões do herdr.
2. **Projetos e agente, só leitura**: as duas telas acima; agentes achados em todas as cópias de trabalho do projeto.
3. **Editar o agente pelo painel**: mudar regra, permissão e memória na própria tela. Um botão "alinhar" deixa
   arquivo, guarda e git coerentes. A mudança vale para o agente no terminal e no painel.
4. **Status**: cada agente publica o relatório do dia num formato que o projeto define (ex.: coleta por segmento).
   A tela junta os relatórios e liga cada intercorrência ao card.
5. **Executar no terminal**: no card, além de "Enviar", um botão que abre uma worktree no herdr com o agente já
   trabalhando naquele card. Ao terminar, ele responde no card e abre o pull request.
6. **Acabamento**: projeto novo aparece sem religar; quadro do GitHub lido pelo painel; `CONFIG.md` sem conflito
   ao atualizar o kit; primeira versão publicada.

## Decisões em aberto (do dono)

- **Fase 3, permissões**: a permissão de um agente está em dois lugares, o texto da seção de autonomia e a
  guarda (`guarda.py`), que é quem bloqueia de verdade. Editar só o texto não libera nada. O "alinhar" precisa
  mudar os dois, e isso é o ponto mais sensível do painel.
- **Fase 3, git**: cada edição vira commit sozinha, ou fica pendente até o dono mandar?
- **Fase 4, de onde vem o status**: os agentes do BrandReputation reportam no quadro do GitHub, que o painel
  ainda não lê. Ou o painel passa a ler o quadro do GitHub, ou o projeto migra para o quadro local.
- **Fase 4, formato**: o que o relatório diário de cada projeto precisa trazer.
