# ai-memory (Fabio Akita): o que aproveitamos

Repositório: github.com/akitaonrails/ai-memory · Site: aimemory.sh

## O que é
Binário em Rust (MIT) que dá memória de longo prazo a agentes de código (Claude Code, Codex, Cursor, Gemini CLI…). Captura eventos por hooks (`SessionStart`, `UserPromptSubmit`, `PreToolUse`, `PostToolUse`, `PreCompact`, `Stop`, `SessionEnd`), compila um **wiki em Markdown versionado em git**, indexado por SQLite/FTS5, e entrega um resumo de "onde você parou" no início da próxima sessão, inclusive trocando de ferramenta (Claude → Codex).

## Ideias que este kit copiou
| Ideia do ai-memory | Como aparece aqui |
|---|---|
| Markdown é a fonte da verdade; índice é derivado | Memória = `.md` + `grep`. Sem índice (simples primeiro). |
| Wiki versionado em git | `~/.claude/agent-memory` é repo git; commit automático no `Stop` do agente. |
| Tipos de página: conceitos, decisões, pegadinhas (gotchas), regras, sessões | `projeto.md`, `decisoes.md`, `erros-conhecidos.md`, `regras.md`, `diario/` |
| `_rules/`: regras propostas para promoção ao `CLAUDE.md` | Regras gerais achadas no histórico viram **sugestão** para o `CLAUDE.md` do projeto. |
| "Compile, não recupere" (Karpathy LLM Wiki) | A mineração/dreaming compila conhecimento em páginas curtas em vez de reler transcrições. |
| Nada é apagado; versões substituídas ficam acessíveis | `arquivo/` + histórico git. |
| Bootstrap a partir de git log, README, docs, CLAUDE.md | Fase 1 (ler projeto) + fase 2 (minerar histórico). |
| Handoff "onde parei / o que falhou / o que está aberto" | "Estado atual" no `MEMORY.md` + `diario/`. |
| Identidade de projeto estável entre worktrees | Memória fora do repo, nome com prefixo do projeto; mineração junta todas as worktrees via `git worktree list`. |
| Dream opcional que reescreve notas frias sem apagar fontes | `guias/06-dreaming.md`. |
| Captura por hook, sem depender de o modelo lembrar | Trava do diário e marcador no hook `Stop` (`scripts/memoria.py`). |
| Bastão automático entre sessões (handoff no início) | `memoria.py novidades`: código, mural e pendências desde a última execução. |

## Quando instalar o ai-memory também
Este kit resolve memória **por agente** dentro do Claude Code. Se você alterna entre Claude Code, Codex e outros no mesmo projeto, ou quer captura automática de toda sessão (não só das do agente), o ai-memory complementa: os dois não conflitam (pastas diferentes).

## planning-with-files (github.com/OthmanAdi/planning-with-files): o que aproveitamos
Memória de trabalho de uma tarefa em três arquivos (plano, descobertas, progresso), relidos por hooks. Não tem longo prazo. Daqui veio o **arquivo de tarefa** (`tarefas/<slug>.md`, guia 05): plano em disco, atualizado a cada passo, relido antes de decisão grande e depois de compactação. Diferenças: fica na pasta de memória (fora do repositório, um por tarefa, sem colisão entre worktrees) e, no fim, o dreaming leva o que vale para a memória de longo prazo.
