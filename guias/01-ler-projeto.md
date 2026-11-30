# 01 · Ler o projeto

Objetivo: entender o projeto o suficiente para fazer palpites bons. Rápido e barato: leia índices, não o código inteiro.

## O que levantar
1. **Identidade**: `git rev-parse --show-toplevel`, `git worktree list`, `git remote -v`, branch atual. Nome curto do projeto (slug, minúsculas, hífens) → vai ser o prefixo do agente. Tire o slug da **checkout principal** (1ª linha de `git worktree list`), nunca da worktree atual: dentro de uma worktree o `--show-toplevel` dá o nome dela, e o agente ficaria com nome (e memória) diferente por worktree.
2. **Instruções existentes**: `CLAUDE.md`, `CLAUDE.local.md`, `AGENTS.md`, `.claude/rules/`, `README*`, `docs/`.
3. **Configuração do Claude Code**: `.claude/settings.json`, `.claude/settings.local.json`, `.claude/agents/`, `.claude/skills/`, `.mcp.json`. Anote agentes e skills que já existem para **não duplicar** e para o novo agente poder usá-los.
4. **Memórias que já existem**: `${CLAUDE_CONFIG_DIR:-~/.claude}/projects/<caminho-codificado>/memory/MEMORY.md` (auto memory do Claude Code; `<caminho-codificado>` = caminho absoluto da checkout com cada caractere que não é letra nem número trocado por `-`, ex.: `-home-ana-projetos-loja`), `.claude/agent-memory/` do projeto e `${CLAUDE_CONFIG_DIR:-~/.claude}/agent-memory/<projeto>-*/` (agentes anteriores deste kit).
5. **Stack e comandos**: manifests (`package.json`, `pyproject.toml`, `requirements*.txt`, `Cargo.toml`, `Makefile`, `docker-compose*`). Descubra como **rodar, testar, lintar, buildar**. O agente vai precisar disso para validar o próprio trabalho.
6. **Estrutura**: árvore de 2 níveis (ignorando `node_modules`, `.venv`, `dist`, etc.).
7. **Ritmo e evolução**: `git log --since="60 days ago" --pretty="%ad %s" --date=short | head -80`. Mostra no que o projeto está mexendo **agora**, o que foi abandonado e o vocabulário do dono.
8. **Pontos de custo**: chamadas a APIs pagas, cloud, LLMs, jobs pesados, scripts de deploy. Liste: isso vira pergunta de autonomia. Se não houver nenhum, escreva "nenhum": as perguntas de gasto somem (guia 00, "O que o projeto dispensa").

## Projeto grande
Se levantar os itens acima exigir ler muitos arquivos (docs extensas, muitos módulos), delegue a leitura ao `kit-analista` (modelo de `modelo.leitura` no CONFIG), em paralelo por pasta, pedindo de volta só os itens desta lista. Projeto pequeno: leia você mesmo.

## Saída
Um retrato de ~20 linhas (em memória de trabalho, não precisa salvar em arquivo):
```
Projeto: <slug> | raiz: <path> | worktrees: N
Stack: ...
Rodar / testar / lint: ...
Instruções existentes: ...
Agentes/skills existentes: ...
Foco recente (git log): ...
Pontos de custo/risco: ...
Aplicabilidade: git sim/não | remote sim/não | custo sim/não (onde) | experimentos: sai da fase 2
```

Se a pasta não for repositório git: funciona igual, mas avise que memória por worktree e mineração por worktree não se aplicam.
