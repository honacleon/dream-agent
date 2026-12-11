# Entrevista detalhada — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Tornar a entrevista detalhada sobre o agente o padrão de fábrica (abertura livre + 4 rodadas, até 16 perguntas), com toda a parte técnica automática no resumo e permissão "bem livre" recomendada.

**Architecture:** Só texto (guias, CONFIG, modelos, README). Nenhum script muda de comportamento; os autotestes e o validador garantem que nada quebrou, e o teste real com usuário leigo mede o resultado.

**Tech Stack:** Markdown dos guias; Python 3.9+ só nos autotestes existentes; `claude -p` Sonnet no teste real.

**Spec:** `docs/superpowers/specs/2026-12-11-entrevista-detalhada-design.md`

## Global Constraints
- Abertura, texto exato: "Por que você está criando este agente? Compartilhe o máximo de detalhes."
- Máximo de 16 perguntas contando a abertura; até `entrevista.perguntas_por_rodada` (4) por rodada; saída "Já está bom, pode criar com os palpites para o resto" em toda rodada.
- Nenhuma pergunta técnica na criação: memória, modelo/esforço, modo teste, dreaming, isolamento, quadro, commit viram linhas do resumo.
- Nada escrito no `CLAUDE.md`.
- `simples`, `so_obrigatorias`, `ate_eu_parar` continuam válidos; o padrão de fábrica passa a `detalhado`.
- Prompt do agente ≤ `agente.prompt_max_linhas` (150) fora "Regras do negócio" (o validador confere).

## Review Focus
1. Pedido que já conta o porquê com detalhe → a abertura não é feita (repete em uma linha); teste real "dev" leva o porquê no pedido.
2. Usuário leigo que responde "não sei, pode seguir" em toda rodada → o kit cria com os palpites sem travar; teste real "revisor".
3. Tipo que não age (relatório/coletor) → nenhuma pergunta sobre o que pode editar além de "intocável"; teste real "relatório".
4. Agente "bem livre" continua com 🔴 da guarda (apagar trabalho, push forçado, segredos) → conferir a matriz no agente gerado.
5. Prompt gerado mais longo (missão + passo a passo) → validador sem falha de tamanho nos 3 testes reais.

---

### Task 1: Modo `detalhado` na entrevista

**Files:**
- Modify: `guias/03-entrevista.md` (linha 10 "Como conduzir"; nova seção "## Modo `detalhado`" antes de "## Modo `simples`")

- [ ] **Step 1:** Em "Como conduzir", a lista de modos passa a: `detalhado` (padrão de fábrica, seção abaixo); `simples` (rápido: duas perguntas e resumo); `so_obrigatorias`; `ate_eu_parar`.
- [ ] **Step 2:** Escrever a seção `detalhado` com: abertura (texto exato, texto livre sem opções, não perguntar se o pedido já contou o porquê com detalhe, resposta vai para a ficha como "Por que" e para a missão do agente com as palavras do usuário); rodadas 1–4 do spec, cada pergunta citando o número do banco que ela cobre (1–4, 5, 6, 7–8, 9, 11, 13, 16, 18, 19) e o campo da ficha; regra "palpite tirado da dor e do projeto em toda pergunta"; regra "pule a pergunta que não cabe no tipo" com os exemplos revisor/coletor; liberdade com "bem livre (Recomendado)" justificado pela dor; resumo final = o passo 3 do modo `simples` (mesmo texto de linhas técnicas e commit).
- [ ] **Step 3:** Verificar: `grep -c "Compartilhe o máximo de detalhes" guias/03-entrevista.md` → 1.
- [ ] **Step 4:** Commit `feat(entrevista): modo detalhado com abertura livre`.

### Task 2: Padrão de fábrica e configuração

**Files:**
- Modify: `CONFIG.md:34`, `guias/00-configuracao.md:60` (tabela) e item 10 (`:138-142`), `guias/07-checklist.md:39` (4b), `SKILL.md` se citar `simples`.

- [ ] **Step 1:** `entrevista.modo` = **detalhado**, descrição de cada valor (detalhado = até 16 perguntas sobre o agente, técnica automática; simples = rápido).
- [ ] **Step 2:** Item 10 do guia 00: opções Detalhado (Recomendado) · Simples · Só o essencial · Até eu dizer chega.
- [ ] **Step 3:** Checklist 4b: `detalhado` trata o quadro como o `simples` (vira `html` sem pergunta).
- [ ] **Step 4:** `for s in memoria validar_agente guarda quadro_local minerar_sessoes atualizar quadro; do python3 scripts/$s.py --autoteste | tail -1; done` → todos OK.
- [ ] **Step 5:** Commit `feat(config): entrevista detalhada como padrão`.

### Task 3: Perfis de liberdade

**Files:**
- Modify: `guias/04-autonomia.md` (nova seção "## Perfis de liberdade" depois da matriz)

- [ ] **Step 1:** Três perfis sobre a matriz padrão. **Bem livre (Recomendado)**: tudo o que dá para desfazer é 🟢/🟡 — dependência de dev 🟢, commit local 🟢, refatoração ampla 🟡, mexer fora do escopo 🟡, push da própria branch e abrir PR 🟡; mensagens externas (e-mail, Slack), custo acima do teto e configs de produção 🟠; 🔴 sem mudança. **Médio** = a matriz padrão. **Cauteloso** = 🟡 da matriz vira 🟠. Uma linha: o perfil vale para este agente e a guarda continua bloqueando o 🔴.
- [ ] **Step 2:** Commit `feat(autonomia): perfis de liberdade, bem livre recomendado`.

### Task 4: Modelo do agente e ficha

**Files:**
- Modify: `templates/agente.md` (entre o cabeçalho e `## Regras do negócio`; seção `## Como escrever para o usuário`), `templates/ficha.md`

- [ ] **Step 1:** No modelo: `## Missão (nas palavras do usuário)` com a resposta da abertura (resumida só se passar de 8 linhas, sem trocar palavras) e `## Como trabalha` com o passo a passo aprovado (rodada 2). Em `## Como escrever para o usuário`, uma linha `<preferência da entrevista: curto/detalhado, formato>`.
- [ ] **Step 2:** Na ficha: linhas "Por que (abertura, palavras do usuário)", "Tipo", "Age / só reporta / só coleta", "Passo a passo", "Perfil de liberdade".
- [ ] **Step 3:** `python3 scripts/validar_agente.py --autoteste | tail -1` → tudo OK.
- [ ] **Step 4:** Commit `feat(modelo): missão e passo a passo no agente`.

### Task 5: README

**Files:** Modify: `README.md` ("Como usar", parágrafo da criação)

- [ ] **Step 1:** Trocar "pergunta o que o agente faz e as regras" por: abre perguntando por que você está criando o agente, depois até 16 perguntas sobre ele (para que serve, quando e como age, com que liberdade, regras e jeito); nada técnico. "Quer rápido? diga 'crie rápido'."
- [ ] **Step 2:** Commit `docs: README com a entrevista detalhada`.

### Task 6: Teste real com usuário leigo (3 tipos)

**Files:** scratchpad (fora do repo): `teste_real.sh` com respostas por tipo.

- [ ] **Step 1:** Exportar o kit da branch para `scratchpad/kit-v3`; `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1`.
- [ ] **Step 2:** Rodar 3 criações (Sonnet, teto US$ 4 cada): revisor (pedido curto; respostas "não entendo muito, siga o que recomendar" + uma regra), relatório (pedido curto; abertura respondida com dor detalhada), dev (pedido já com o porquê detalhado).
- [ ] **Step 3:** Critérios por execução: perguntas recebidas ≤ 16 (contar `?` por volta); abertura feita só nos dois primeiros; nenhuma pergunta técnica; validador 0 falhas; agente com `## Missão`, `## Como trabalha`, perfil de liberdade aplicado e 🔴 da guarda intactos; custo.
- [ ] **Step 4:** Ajustar o guia se algum critério falhar e repetir só o tipo que falhou.
- [ ] **Step 5:** PR com a tabela dos 3 testes.
