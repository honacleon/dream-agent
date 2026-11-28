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
├── experimentos.md       # testes: status teste | promovido | descartado
├── custos.md             # livro-caixa de gastos (se o agente gasta)
├── projeto.md            # mapa do projeto: comandos, estrutura, pegadinhas
├── diario/               # 1 arquivo por sessão: AAAA-MM-DD-HHMM-<tema>.md (só acrescenta)
└── arquivo/              # tudo que foi substituído/obsoleto. Não é lido por padrão.
```
Comece só com os arquivos que tiverem conteúdo. Crie os outros quando precisar.

## Formato das entradas
Uma ideia por item, com data e origem. Origem = `usuário`, `histórico <id8>`, `código`, `agente`.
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

## MEMORY.md (o índice)
É o que o agente lê "de graça" em toda sessão. Precisa caber e ser denso:
1. **Estado atual** do trabalho (3–6 linhas): o que está em andamento, o que vem a seguir.
2. **Nunca esquecer** (≤ `memoria.nunca_esquecer_max` itens; entra o que ocorreu `memoria.promover_apos`+ vezes ou é crítico): as regras e erros mais críticos/repetidos, em uma linha cada.
3. **Mapa**: lista dos arquivos de tópico com uma linha dizendo quando ler cada um.
4. **Última consolidação** (dreaming): data.

## Protocolo de leitura (início de tarefa)
1. O `MEMORY.md` já está no contexto.
2. `grep -ril "<palavras da tarefa>" <memória>` (ignorando `arquivo/`) e leia só o que bater.
3. Se a tarefa toca em algo que já deu erro, leia a entrada em `erros-conhecidos.md` antes de agir.
4. `git log --oneline -15` para ver o que mudou desde a última vez.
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
| Gasto | `custos.md` |
| Fim da tarefa | `diario/<data-hora>-<tema>.md` (5–15 linhas: o que fez, o que aprendeu, o que ficou pendente) + atualizar "Estado atual" no `MEMORY.md` |

## Concorrência (várias worktrees/sessões ao mesmo tempo)
Duas sessões podem escrever na mesma memória simultaneamente. Proteções, da mais simples para a mais forte:
1. **Diário é só acréscimo**: cada sessão cria o **próprio** arquivo em `diario/`. Nunca há conflito ali.
2. **Edite, não sobrescreva**: para arquivos existentes, use sempre a ferramenta `Edit` (troca trecho exato), nunca `Write` no arquivo inteiro. Se outra sessão mudou o arquivo depois da sua leitura, o `Edit` falha: **releia e reaplique** a mudança sobre a versão nova. É o controle otimista por hash da palestra, nativo.
3. **Git da memória** (se `memoria.git` = `sim`; versionamento + auditoria + rollback): no escopo `user`, `~/.claude/agent-memory` vira um repositório git próprio; no `project`, a memória vai no git do projeto. Se `memoria.commit_automatico` = `sim`, o hook `Stop` roda `commit_memoria.sh <nome> <escopo>` no fim de cada execução: commita **só a pasta deste agente**, tenta de novo se outra sessão estiver commitando, não commita em branch `teste/*` (a menos que `memoria.commit_em_branch_teste` = `sim`) e **nunca falha calado**: qualquer falha (sem repo, sem identidade, merge em andamento, branch de teste) vira `<pasta da memória>/ERRO_COMMIT`, que o agente lê ao começar e reporta.

## Permissões (quem escreve o quê)
| O quê | Quem escreve |
|---|---|
| `.claude/agents/<agente>.md` (prompt + política de autonomia) | Só o humano. O agente pode propor mudanças. |
| `PRINCIPIOS.md` do kit, `CLAUDE.md` do projeto | Só o humano (o agente pode sugerir). |
| Arquivos de tópico, `MEMORY.md` | Agente (durante tarefa) e dreaming. |
| `diario/` | Agente, só acréscimo. |
| `arquivo/` | Agente e dreaming movem coisas para cá. Nada é apagado. |

## Higiene
- `MEMORY.md` passou de `memoria.limite_memory_md` linhas → mover detalhes para tópicos.
- Nada de segredos, tokens, senhas ou dados pessoais sensíveis na memória.
- Nada é deletado: obsoleto vai para `arquivo/` (e o git guarda o resto).
