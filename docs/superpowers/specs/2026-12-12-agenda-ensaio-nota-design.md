# Agenda, ensaio e nota do dono — design

Pedido do dono (2026-12-12): o agente "age por mim", então precisa rodar sozinho no horário, inclusive
quando o PC estava desligado; precisa ser visto trabalhando antes do primeiro trabalho de verdade; e
precisa aprender também com uma nota 👍/👎 (com comentário opcional) em cada entrega.

Restrições: só stdlib, Python 3.9+; a guarda vale em toda execução sem ninguém na frente; o kit nunca
edita o crontab/Agendador do usuário (mostra o comando, como já faz com o vigia); nada vai para o
CLAUDE.md (aprendizado = memória do agente); toda execução real tem teto em US$.

## 1. Agenda (PR `feat/agenda`)

**Abordagens consideradas**
- (A, escolhida) Reusar o despacho do quadro local: no horário, a agenda abre um pedido no quadro
  (`pedir`, sem plano) e chama `despachar`. Ganha de graça worktree isolada, guarda, checagem de
  confiança da pasta, teto, resposta no card e trava de uma execução por agente.
- (B) `claude -p --agent` direto do cron: mais simples, mas sem worktree, sem card, sem trava,
  e o checklist já diz que agendador sem trava é perigoso.
- (C) Rotina na nuvem: roda com o PC desligado, mas a memória do agente (`~/.claude/agent-memory`)
  não está lá. Fica para depois.

**Como fica**
- Arquivo `<pasta comum>/quadro/agenda.json`: lista de `{agente, quando, titulo, pedido, teto_usd,
  perdido: "ao_ligar"|"proximo", ultima}`.
- `quando` aceita: `diario HH:MM`, `seg-sex HH:MM`, `<dias> HH:MM` (ex. `seg,qua,sex 09:00`),
  `a-cada Nh`.
- Comandos novos em `quadro_local.py`: `agendar <agente> "<quando>" <título> <pedido> [--teto US$]
  [--perdido ao_ligar|proximo]`, `agenda` (lista com a próxima execução), `desagendar <n>`,
  `tique` (o que o sistema chama).
- `tique`: para cada item, o último horário previsto ≤ agora. Se é depois de `ultima`:
  `perdido=ao_ligar` → roda uma vez (vários horários perdidos = uma execução); `perdido=proximo` →
  roda só se o atraso é ≤ 20 min, senão só marca `ultima`. Rodar = `pedir` + `despachar`.
  `ultima` é gravada antes do despacho (não roda duas vezes se o tique repetir).
- Exige `"despacho": true` no `quadro.json`; `agendar` liga sozinho se o nível é `html`/`local`
  (o despacho continua exigindo pasta confiável e agente commitado: a recusa vai para o card).
- Quem chama o `tique`: uma linha no agendador do sistema a cada 15 min e ao ligar/logar.
  Linux: `crontab` com `*/15 * * * *` e `@reboot`. Windows/WSL: Agendador com gatilho "ao fazer
  logon" + repetição de 15 min, chamando `wsl.exe` (mesmo molde do vigia, guia 07, 4.1). Como o
  tique é frequente, o horário perdido é pego no primeiro tique depois de ligar.
- Entrevista (guia 03, rodada 2): resposta "num horário" vira proposta de agenda (quando, teto por
  execução = `autonomia.teto_tarefa` ou US$ 1, `perdido` = `ao_ligar` recomendado) no resumo; o
  checklist (guia 07) cria com `agendar` e mostra a linha do agendador para o usuário colar.
- Autoteste: cálculo do último horário previsto (diário, dias da semana, a cada N h), as duas
  políticas de horário perdido, não rodar duas vezes, recusa de `quando` inválido.
- Teste real: agenda com horário 2 h atrás + `perdido=ao_ligar` → um tique roda uma vez; o segundo
  não roda; `perdido=proximo` não roda.

## 2. Ensaio (PR `feat/ensaio`)

- Guia 07, novo passo depois do resumo de criação: uma tarefa curta tirada da Missão, rodada com
  `claude -p --agent <nome> --max-budget-usd 0.50` em "Modo teste" (o agente não muda arquivo, não
  commita; ensaio = só ler e dizer o que faria e o que entregaria).
- Mostra ao usuário o resultado em até 10 linhas + "Está do jeito que você quer? O que mudaria?".
  Correção do usuário → `regras.md` do agente (mesmo caminho das regras do dono), nunca o prompt do
  agente nem o CLAUDE.md.
- Pula o ensaio: pasta não confiável (sem guarda), usuário disse "sem ensaio", ou modo `simples`
  com "crie rápido". `CONFIG.md`: `criacao.ensaio`: **sim** | nao.
- Teste real: criação + ensaio de um revisor; custo do ensaio ≤ US$ 0,50; nenhum arquivo do
  projeto mudou.

## 3. Nota do dono (PR `feat/nota`)

- Card do quadro local com resposta do agente ganha `nota: {valor: "bom"|"ruim", comentario, quando,
  lida}`. Comando `quadro.py nota <chave> bom|ruim [comentário]`; no painel (`servir`), dois botões
  👍/👎 e um campo de comentário opcional no card.
- `memoria.py novidades` lista as notas não lidas dos cards deste agente e marca como lidas:
  👎 = correção do dono (grave como regra, mesmo fluxo de `regras_do_dono`); 👍 = o que deu certo
  (grave em `preferencias.md` como jeito a manter). Comentário vai junto, com as palavras do dono.
- Quadro do GitHub: fora desta versão (dito no README).
- Autoteste: nota grava, recusa valor inválido, nota trocada substitui a anterior, `novidades`
  mostra uma vez só.
- Teste real: nota 👎 com comentário num card → próxima execução do agente grava a regra na
  memória dele e a segue.

## Fora (por enquanto)
Rotina na nuvem; nota no quadro do GitHub; item 5 (memória de outras ferramentas), que o dono quer
pensar depois.
