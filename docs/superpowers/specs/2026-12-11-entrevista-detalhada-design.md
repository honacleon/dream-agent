# Entrevista detalhada do agente, técnica automática

## Intenção
O dono quer facilidade **e** controle total sobre o próprio agente: o tempo da conversa vai inteiro para descrever o agente (para que serve, quando e como age, com que liberdade, regras, jeito de falar); memória, faxina, aprendizado, modelo, quadro e commit são automáticos e aparecem só como linhas do resumo final. O agente existe para agir pelo dono: a permissão recomendada é sempre **bem livre**.

## Metas
- Até 16 perguntas, todas sobre o agente, em uma abertura livre e 4 rodadas.
- Abertura em texto livre: **"Por que você está criando este agente? Compartilhe o máximo de detalhes."** A resposta vira a missão do agente (palavras do usuário) e é a fonte dos palpites das rodadas seguintes.
- Toda pergunta traz o palpite do kit (do pedido, da dor, do projeto e do histórico); toda rodada tem a saída "já está bom, pode criar"; o que o pedido ou a dor já respondeu não é perguntado.
- Perguntas adaptadas ao tipo de agente (revisor não ouve "qual horário roda"; coletor não ouve "o que conta como bug").

## Não-metas
- Nenhuma pergunta técnica na criação (memória, modelo, modo teste, dreaming, isolamento, quadro, commit). Quem pedir "revisar configuração" continua escolhendo cada uma (guia 00).
- Nada escrito no `CLAUDE.md`.

## Anti-metas
- Agente raso (o modo de duas perguntas como padrão).
- Questionário burocrático que o leigo abandona.
- Permissão travada por padrão num agente feito para agir.

## Roteiro
0. **Abertura** (texto livre, sem opções): "Por que você está criando este agente? Compartilhe o máximo de detalhes." Se o pedido já contou o porquê com detalhe, não pergunte: repita em uma linha o que entendeu.
1. **Para que é** (palpites da dor, para confirmar): tipo (relatório, atualizações, tarefa repetitiva, avaliador, revisor, desenvolvedor, coletor, outro; mais de um); age, só reporta ou só coleta; objetivo em uma frase; o que conta como terminado.
2. **Quando e como**: quando age (quando chamado, sozinho ao ver algo, num horário); passo a passo de como trabalha (o kit propõe); onde pode mexer e o que é intocável; como prova que acertou.
3. **Liberdade**: nível de permissão — **bem livre** (Recomendado: faz sozinho tudo o que dá para desfazer e avisa no fim), médio, cauteloso; o que nunca faz (a guarda continua bloqueando o destrutivo); quando te chamar; dinheiro (só se o projeto tem custo).
4. **Regras e jeito**: regras do projeto (do histórico, para confirmar); formato da entrega e como fala com você; o que já deu errado e não pode se repetir; tarefas que faz sem ser pedido.
5. **Resumo para aprovar**: nome + linhas técnicas automáticas + "Posso criar assim? Mude o que quiser."

## Caminhos considerados
- **A (escolhido)**: entrevista detalhada como padrão de fábrica (`entrevista.modo` = `detalhado`), adaptada ao tipo; `simples` continua como opção ("rápido").
- B: manter `simples` e oferecer "quer detalhar?" — descartado: o leigo não detalha e o agente sai raso.
- C: questionário fixo igual para todos — descartado: perguntas sem sentido para o tipo.

## Onde muda (só texto)
`guias/03-entrevista.md` (modo `detalhado`, abertura, rodadas), `CONFIG.md` e `guias/00-configuracao.md` (padrão `detalhado`, opção no item da entrevista), `guias/04-autonomia.md` (perfil "bem livre" como recomendado), `guias/07-checklist.md`, `templates/agente.md` (missão com as palavras do usuário, passo a passo, como fala com você), `templates/ficha.md`, `SKILL.md`, `README.md`.

## Decidido pelo builder
- Nome da chave: `detalhado`.
- Mapeamento do "bem livre" na matriz de autonomia do guia 04 (reversível = 🟢, avisa no fim; irreversível/externo segue o que o guia já trava).

## Teste
Usuário leigo simulado em 3 tipos (revisor, relatório, desenvolvedor): número de perguntas (≤16), custo, validador sem falhas, agente com missão, passo a passo, permissões e jeito de falar preenchidos.
