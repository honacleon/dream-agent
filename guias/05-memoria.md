# 05 · Memória

Baseado na palestra da Lamis Mukta (memória como sistema de arquivos Markdown + grep, versionamento, concorrência otimista, permissões, dreaming) e na doc oficial do Claude Code.

> `~/.claude` abaixo = `${CLAUDE_CONFIG_DIR:-~/.claude}` (ver SKILL.md, passo 5).

## Onde fica (e por que)
**Padrão: `memoria.escopo_padrao` do CONFIG (recomendado `user`), com nome prefixado pelo projeto.**
O Claude Code dá ao agente uma pasta persistente (`user`: `${CLAUDE_CONFIG_DIR:-~/.claude}/agent-memory/<nome-do-agente>/`; `project`: `.claude/agent-memory/<nome-do-agente>/` no repo) e injeta automaticamente as primeiras **200 linhas (ou 25 KB)** do `MEMORY.md` no prompt dele em toda execução.

Por que `user` e não `project`:
- `project` grava em `.claude/agent-memory/` **dentro da checkout**. Cada worktree tem a sua cópia e elas divergem. `local` é ignorado pelo git e só existe na worktree onde foi criado.
- `user` fica fora do repositório: **todas as worktrees, branches e sessões leem e escrevem no mesmo lugar**. Resolve o problema de perder memória entre worktrees.
- Como o escopo `user` é por nome de agente, o nome **sempre** leva o prefixo do projeto: `meuprojeto-backtester`, `outroprojeto-relatorios`. Renomear o agente = perder a memória (renomeie a pasta junto).

Use `project` só se a memória precisar ser compartilhada com outras pessoas via git (aí combine worktrees com commits frequentes).

> ⚠️ **Escopo `project` e branches**: a memória segue a branch. (1) Memória commitada numa branch e ainda não rastreada em outra **some do disco** ao trocar para a outra (`git switch` remove o arquivo rastreado). (2) Apagar uma branch de teste (`git branch -D`) apaga a memória aprendida nela. Antes de trocar ou apagar: traga a memória (o **usuário** roda `git checkout <branch> -- .claude/agent-memory/<nome>`; a guarda bloqueia esse comando para o agente) ou faça backup. No modo teste, prefira não commitar a memória na branch `teste/` (commite na branch de trabalho). Com `user` nada disso acontece.

> Requer auto memory ligada no Claude Code (é o padrão). Se `autoMemoryEnabled` estiver `false`, o campo `memory` não tem efeito.

## Estrutura
```
<pasta da memória>/   (user: ~/.claude/agent-memory/<projeto>-<agente>/ · project: .claude/agent-memory/<projeto>-<agente>/)
├── MEMORY.md             # índice + estado atual. ≤ `memoria.limite_memory_md` linhas. Carregado sempre.
├── regras.md             # regras vigentes, com data e origem
├── erros-conhecidos.md   # sintoma → causa → correção → ocorrências
├── decisoes.md           # decisões e o porquê (o "substitui X" fica aqui)
├── preferencias.md       # como o usuário quer as coisas feitas/entregues
├── checagens.md          # perguntas de sim ou não que dizem se a entrega está boa (o revisor de modelo acima confere; só o dono muda)
├── exemplo-bom.md        # (opcional) uma entrega que deu certo, dada pelo dono: régua do revisor
├── treino.json           # {"meta": 5, "seguidas": n, "formado": data}: entregas seguidas sem reclamação (gravado pelo hook)
├── procedimentos/        # 1 arquivo por tarefa em que o agente errou mais de uma vez: o passo a passo certo (o dreaming propõe, o dono aprova)
├── experimentos.md       # testes: status teste | promovido | descartado
├── custos.md             # livro-caixa de gastos (se o agente gasta)
├── projeto.md            # mapa do projeto: comandos, estrutura, pegadinhas
├── tarefas/              # 1 arquivo por tarefa longa em andamento (plano, passos, descobertas, erros)
├── visto.json            # marcador "até onde eu vi": último commit e última leitura do mural (gravado pelo hook)
├── diario/               # 1 arquivo por sessão: AAAA-MM-DD-HHMM-<tema>.md (só acrescenta)
└── arquivo/              # tudo que foi substituído/obsoleto. Não é lido por padrão.
```
Comece só com os arquivos que tiverem conteúdo. Crie os outros quando precisar.

## Pasta comum do projeto (a memória flui entre os agentes)
Cada agente tem a própria pasta, mas o projeto é um corpo: o que um muda afeta os outros. Ao lado das pastas dos agentes fica **uma pasta comum por projeto**, `<projeto>-comum/` (mesmo lugar e mesmo git da memória; fora do repositório no escopo `user`, então vale para todas as worktrees e branches):
```
<projeto>-comum/
├── mural.md        # avisos entre agentes, uma linha por mudança (só acréscimo)
├── regras.md       # o que vale para todos os agentes do projeto
├── pendencias.md   # o que o dreaming automático deixou esperando o ok do usuário
├── dreaming.json   # {"kit": "<pasta do kit>", "ultima": "AAAA-MM-DD"}: estado do dreaming do projeto
├── dreaming.log    # execuções automáticas
└── arquivo/        # mural já distribuído, regras substituídas
```
- **Mural**: quando um agente muda algo que afeta **fora da área dele** (interface, formato de dado, arquivo que outro agente usa, regra do projeto), registra na hora: `memoria.py mural <agente> <projeto> <escopo> "<arquivos>" "<o que mudou; por quê>"`. Formato da linha: `- [AAAA-MM-DD HH:MM | agente | arquivos] o que mudou; por quê`. Rotina dentro da própria área não vai para o mural (ruído).
- **Quem lê**: todo agente, ao começar, pelo `novidades` (abaixo): só as linhas novas dos outros.
- **Quem limpa**: o dreaming do projeto (guia 06) distribui cada linha para a memória dos agentes afetados, promove o que vale para todos a `regras.md` e arquiva a linha.
- Os agentes escrevem na pasta comum **só pelo mural**. `regras.md` e `pendencias.md` são do dreaming e do usuário. Para o `regras.md` há trava: a guarda do agente bloqueia a escrita nele fora do dreaming, e também mover ou apagar a pasta comum inteira.

## Marcador e `novidades` (não perder nada entre uma execução e outra)
O hook `Stop` grava em `visto.json` o commit em que o agente parou. Ao começar, o agente roda um comando só:
`memoria.py novidades <agente> <projeto> <escopo>` mostra (1) **todo** o código que mudou desde aquele commit, como resumo líquido por arquivo (`git diff --stat`, do mesmo tamanho com 5 ou 500 commits) mais os commits; (2) as linhas novas do mural; (3) pendências do dreaming; (4) a situação do dreaming; (5) `ERRO_COMMIT`, se houver; (6) o que o **dono disse** nas sessões do projeto desde a última execução e soa como regra, correção, preferência ou mudança de ideia (com a ordem de gravar na memória o que for da área do agente). O (6) é o que faz o agente aprender com a conversa que o dono teve com a sessão principal, sem depender de ela repassar nada nem de escrever no `CLAUDE.md`. Sem marcador (primeira execução, outro clone): os últimos 15 commits e as falas de hoje.
(7) **Notas do dono** (só quadro local): o 👍/👎 que ele deu numa entrega do agente (`quadro.py nota <chave> bom|ruim [comentário]` ou os botões no card do `servir`), uma vez só (o `novidades` marca como lidas). O próprio `nota` grava na memória do agente, com as palavras do dono: 👎 com comentário vira regra em `regras.md`, 👎 sem comentário vai para `erros-conhecidos.md`, 👍 vai para `preferencias.md`. O `novidades` só avisa o agente, que junta a regra nova com uma antiga do mesmo assunto.

## Arquivo de tarefa (não perder o fio em tarefa longa)
Tarefa com 3 ou mais passos ganha `tarefas/<slug>.md` **antes de começar**: objetivo, passos com status, descobertas, erros. O agente atualiza a cada passo concluído e relê antes de decisão grande e sempre que o contexto for compactado. Ao terminar, o que vale vai para os tópicos e o arquivo vai para `arquivo/tarefas/`. Fica na pasta de memória, não no repositório: duas worktrees trabalhando em tarefas diferentes não colidem.

## Trava do diário (gravar não depende de o agente lembrar)
O hook `Stop` confere: se o agente editou algum arquivo nesta execução e não gravou a nota em `diario/`, o Claude Code devolve o agente **uma vez** para gravar. Execução só de leitura passa direto. Desliga com `memoria.diario` = `nao` (o hook recebe `sem-trava`). Com `memoria.git` ou `memoria.commit_automatico` = `nao` o hook continua (recebe `sem-commit`): a trava e o marcador da seção acima valem, só o commit não acontece.

## Formato das entradas
Uma ideia por item, com data e origem. Origem = `usuário`, `histórico <id8>`, `código`, `agente`; a tunagem (guia 08) usa também `migrado` (veio da memória antiga) e `kit` (anotação do próprio kit).
```
- [2026-11-20 | usuário] Nunca usar pandas no módulo de ingestão; usar polars.
- [2026-10-12 → substituída em 2026-11-20] (vai para arquivo/regras.md)
```
Em `erros-conhecidos.md`:
```
## ModuleNotFoundError ao rodar pytest fora do venv  (ocorrências: 4, última: 2026-11-19)
- Causa: pytest global, não o do .venv
- Correção: sempre `uv run pytest`
```

Em `procedimentos/<slug>.md` (`Quando usar` e `Checagem` são lidos pelo `memoria.py`, como linha ou como título com o texto embaixo; sem o primeiro o arquivo não conta):
```
# Fechar o mês
- Quando usar: fechamento mensal das vendas
- Checagem: o total do relatório bate com a soma dos arquivos do mês?
- Origem: [2026-12-18 | dreaming, aprovado pelo dono] total errado em 3 fechamentos (sessões a1b2c3d4, e5f6a7b8)
- Consolidações sem uso: 0
## Passos
1. …
```
O agente vê a lista ao começar (`novidades`) e lê o arquivo quando a tarefa bate com o `Quando usar`. A `Checagem` entra na lista do revisor como "Se a tarefa era <quando usar>: <checagem>"; tarefa de outro tipo, o revisor responde "não se aplica". Como criar e arquivar: guia 06, "Procedimentos".

## MEMORY.md (o índice)
É o que o agente lê "de graça" em toda sessão. Precisa caber e ser denso:
1. **Estado atual** do trabalho (3–6 linhas): o que está em andamento, o que vem a seguir.
2. **Nunca esquecer** (≤ `memoria.nunca_esquecer_max` itens; entra o que ocorreu `memoria.promover_apos`+ vezes ou é crítico): as regras e erros mais críticos/repetidos, em uma linha cada.
3. **Mapa**: lista dos arquivos de tópico com uma linha dizendo quando ler cada um.
4. **Última consolidação** (dreaming): data. A data que vale para o projeto fica em `dreaming.json` da pasta comum.

## Protocolo de leitura (início de tarefa)
1. O `MEMORY.md` já está no contexto.
2. `grep -ril "<palavras da tarefa>" <memória>` (ignorando `arquivo/`) e leia só o que bater.
3. Se a tarefa toca em algo que já deu erro, leia a entrada em `erros-conhecidos.md` antes de agir. Se bate com o `Quando usar` de um procedimento, leia o procedimento inteiro e siga os passos.
4. `memoria.py novidades …` (acima) para ver o que mudou desde a última vez, no código e no mural. Busque também na pasta comum.
5. Memória vs. código recente em conflito → investiga; se continuar em dúvida, pergunta uma vez e corrige a memória.

## Protocolo de escrita
Com `memoria.quando_gravar` = `na_hora` (padrão), grave **no momento** em que acontecer. Com `fim_da_tarefa`, acumule e grave tudo antes do resumo final. Se `memoria.diario` = `nao`, pule o `diario/`.
| Evento | Onde |
|---|---|
| Usuário corrige / reclama / diz "sempre"/"nunca" | `regras.md` ou `preferencias.md` + linha no "Nunca esquecer" se for crítica ou repetida |
| Usuário muda uma regra | regra nova em `regras.md`; antiga movida para `arquivo/regras.md` com "substituída por… em…" |
| Erro resolvido | `erros-conhecidos.md` (novo ou incrementa ocorrências) |
| Decisão relevante | `decisoes.md` |
| Teste feito | `experimentos.md` |
| Mudança que afeta fora da área do agente | mural da pasta comum (`memoria.py mural …`) |
| Tarefa com 3+ passos | `tarefas/<slug>.md`, antes de começar |
| Gasto | `custos.md` |
| Fim da tarefa | `diario/<data-hora>-<tema>.md` (5–15 linhas: o que fez, o que aprendeu, o que ficou pendente) + atualizar "Estado atual" no `MEMORY.md` |

## Concorrência (várias worktrees/sessões ao mesmo tempo)
Duas sessões podem escrever na mesma memória simultaneamente. Proteções, da mais simples para a mais forte:
1. **Diário é só acréscimo**: cada sessão cria o **próprio** arquivo em `diario/`. Nunca há conflito ali.
2. **Edite, não sobrescreva**: para arquivos existentes, use sempre a ferramenta `Edit` (troca trecho exato), nunca `Write` no arquivo inteiro. Se outra sessão mudou o arquivo depois da sua leitura, o `Edit` falha: **releia e reaplique** a mudança sobre a versão nova. É o controle otimista por hash da palestra, nativo.
3. **Git da memória** (se `memoria.git` = `sim`; versionamento + auditoria + rollback): no escopo `user`, `~/.claude/agent-memory` vira um repositório git próprio; no `project`, a memória vai no git do projeto. Se `memoria.commit_automatico` = `sim`, o hook `Stop` roda `commit_memoria.sh <nome> <escopo>` no fim de cada execução: commita **a pasta deste agente** e, num commit separado (`auto: pasta comum <projeto>`), **a pasta comum do projeto dele** (mural, regras, cards e relatórios do quadro), com as mesmas travas; da pasta comum fica de fora o que é volátil ou não é dado (`quadro/quadro.html`, travas `quadro/.exec-*.lock/` e `.dreaming.lock`, `.rascunho/`, `quadro/.token`, temporários `.tmp-*` e a pasta `painel/`; o script os põe na lista de ignorados local do repositório, `.git/info/exclude`, sem mexer no seu `.gitignore`), e uma falha nela vai para o `ERRO_COMMIT` do agente, sem impedir o commit da memória dele. Tenta de novo se outra sessão estiver commitando, não commita em branch de teste (`teste/*`, `test/*` ou `sandbox/*`; a menos que `memoria.commit_em_branch_teste` = `sim`) e **nunca falha calado**: qualquer falha (sem repo, sem identidade, merge em andamento, branch de teste) vira `<pasta da memória>/ERRO_COMMIT`, que o agente lê ao começar e reporta.

## Permissões (quem escreve o quê)
| O quê | Quem escreve |
|---|---|
| `.claude/agents/<agente>.md` (prompt + política de autonomia) | Só o humano. O agente pode propor mudanças. |
| `PRINCIPIOS.md` do kit, `CLAUDE.md` do projeto | Só o humano (o agente pode sugerir). |
| Arquivos de tópico, `MEMORY.md` | Agente (durante tarefa) e dreaming. |
| `procedimentos/` | Dreaming, com o ok do dono. O agente só lê. |
| `diario/` | Agente, só acréscimo. |
| `arquivo/` | Agente e dreaming movem coisas para cá. Nada é apagado. |
| Pasta comum: `mural.md` | Qualquer agente do projeto, só acréscimo (pelo `memoria.py mural`). |
| Pasta comum: `regras.md`, `pendencias.md`, `dreaming.json` | Dreaming e humano. |

## Higiene
- `MEMORY.md` passou de `memoria.limite_memory_md` linhas → mover detalhes para tópicos.
- Nada de segredos, tokens, senhas ou dados pessoais sensíveis na memória.
- Nada é deletado: obsoleto vai para `arquivo/` (e o git guarda o resto).
