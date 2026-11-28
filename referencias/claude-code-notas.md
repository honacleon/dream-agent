# Notas da documentação oficial do Claude Code (nov/2026)

Resumo do que importa para criar agentes. Fontes: code.claude.com/docs/en/sub-agents, /memory, /worktrees, issues sobre `cleanupPeriodDays`.

## Subagentes
- Arquivo Markdown com frontmatter YAML. Só `name` e `description` são obrigatórios. Campos desconhecidos são ignorados em silêncio (erro de digitação não avisa).
- Locais (prioridade): managed > `--agents` (CLI) > `.claude/agents/` (projeto) > `~/.claude/agents/` (usuário) > plugin. Subpastas são varridas; a identidade vem só do `name`.
- Campos úteis: `tools`, `disallowedTools`, `model` (`sonnet`/`opus`/`haiku`/`fable`/ID/`inherit`), `permissionMode` (`default`, `acceptEdits`, `auto`, `dontAsk`, `bypassPermissions`, `plan`), `maxTurns`, `skills` (pré-carrega skills inteiras), `mcpServers`, `hooks`, `memory`, `background`, `effort`, `isolation: worktree`, `color`, `initialPrompt`, `omitClaudeMd`, `autoCompactWindow`.
- Se a sessão principal está em `bypassPermissions`, `acceptEdits` ou `auto`, esse modo prevalece sobre o `permissionMode` do agente.
- `description` decide a delegação automática. "use proactively" incentiva. Soma das descriptions de agentes custom acima de ~15k tokens gera aviso.
- Subagente pode chamar subagente até 3 níveis (`CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH`). Para impedir, tire `Agent` de `tools`.
- Usar como sessão principal: `claude --agent <nome>`.

## Memória do subagente (`memory:`)
| Escopo | Pasta | Observação |
|---|---|---|
| `user` | `~/.claude/agent-memory/<nome>/` | Fora do repo → compartilhada entre worktrees. **Padrão deste kit.** |
| `project` | `.claude/agent-memory/<nome>/` | Dentro da checkout, versionável; cada worktree tem a sua cópia. |
| `local` | `.claude/agent-memory-local/<nome>/` | Ignorada pelo git; só existe na worktree onde foi criada. |
- Primeiras 200 linhas ou 25 KB do `MEMORY.md` entram no prompt do agente. Read/Write/Edit são habilitados automaticamente.
- Não funciona se a auto memory estiver desligada (`autoMemoryEnabled: false` ou `CLAUDE_CODE_DISABLE_AUTO_MEMORY`).

## Auto memory (do Claude Code, não do agente)
- `~/.claude/projects/<projeto>/memory/`. O `<projeto>` vem do repositório git: **todas as worktrees compartilham**. Só local à máquina.
- Mesmo limite de 200 linhas/25 KB no `MEMORY.md`; arquivos de tópico são lidos sob demanda.

## CLAUDE.md
- Contexto, não garantia. Para bloquear algo de verdade: hook `PreToolUse`.
- Alvo: menos de 200 linhas por arquivo. `@caminho` importa arquivos (organiza, mas não economiza contexto). `.claude/rules/*.md` com `paths:` carregam só quando mexer nos arquivos que batem.
- `CLAUDE.local.md` ignorado pelo git só existe na worktree onde foi criado; para preferências pessoais entre worktrees, importe um arquivo da home.

## Histórico de sessões
- `~/.claude/projects/<cwd-codificado>/<sessão>.jsonl` (+ `<sessão>/subagents/` para subagentes). Cada worktree aberta como cwd gera a sua pasta.
- **Apagado após 30 dias** por padrão (`cleanupPeriodDays`). Para guardar mais: `"cleanupPeriodDays": 3650` em `~/.claude/settings.json`. `0` **desliga a gravação** (não use).
- Linhas úteis: `type` (`user`/`assistant`), `message.content`, `tool_result` com `is_error`, `timestamp`, `cwd`, `gitBranch`, `sessionId`.

## Worktrees
- `claude --worktree <nome>` cria em `.claude/worktrees/<nome>/` (coloque no `.gitignore`). `.worktreeinclude` copia arquivos ignorados (ex.: `.env`) para novas worktrees.
- Compartilhado com a checkout principal: `.git`, plugins de projeto, aprovações de permissão, e (se não houver cópia na worktree) `.claude/skills`, `.claude/agents`, `.claude/commands`.
- Em hooks, `$CLAUDE_PROJECT_DIR` aponta para onde a sessão começou; o `cwd` do JSON de entrada segue a worktree.
- `isolation: worktree` no agente: worktree temporária, removida se não houver mudanças.

## Hooks no frontmatter do agente
- Eventos: `PreToolUse`, `PostToolUse`, `Stop` (vira `SubagentStop`). Valem só enquanto o agente roda.
- Hooks de agente de projeto só rodam depois de aceitar o diálogo de confiança do workspace (`hasTrustDialogAccepted` em `~/.claude.json`, ou `$CLAUDE_CONFIG_DIR/.claude.json`). Sessão `-p` não conta como aceite.
- Todos os eventos de hook são aceitos no frontmatter; `Stop` vira `SubagentStop`. Os hooks do agente valem só enquanto ele roda.
- Com `CLAUDE_CONFIG_DIR` definida, **todo** caminho `~/.claude` (settings, agents, agent-memory, projects, hooks) passa a viver nessa pasta.
- Entrada do PreToolUse (stdin): `session_id`, `cwd`, `hook_event_name`, `tool_name`, `tool_input`, `tool_use_id`…; exit 2 bloqueia e o stderr volta ao modelo.
- Saída 2 no `PreToolUse` bloqueia a ferramenta; o stderr volta para o modelo.
