---
name: criar-agente
description: Cria subagentes do Claude Code para o projeto atual, com memória persistente que sobrevive a sessões e worktrees, aprendizado a partir do histórico de sessões (regras, reclamações, erros repetidos, mudanças de ideia) e autonomia com limites definidos pelo usuário. Use quando o usuário pedir "crie um agente para X", "quero um agente que...", "agente com habilidades X/Y/Z", pedir para rodar o dreaming / consolidar a memória de um agente existente, pedir para revisar a configuração do kit, diagnosticar/tunar um agente existente (inclusive agentes que não foram feitos por este kit), fazer manutenção em um agente (ajustar regra, corrigir comportamento, nova capacidade, renomear, dividir) ou sugerir quais agentes criar a partir do histórico de sessões ("que agentes eu deveria ter?").
---

# Criar agente

Você vai criar subagentes **feitos sob medida** para o projeto atual, ou diagnosticar, ajustar e sugerir agentes (os modos estão na tabela abaixo). O padrão de qualidade é: o agente acerta de primeira, não esquece, não repete erros, não faz o usuário repetir instruções e age sozinho dentro de limites claros.

Todos os caminhos abaixo são relativos à pasta deste arquivo (o "kit").

## Antes de tudo
1. Leia `PRINCIPIOS.md` e a configuração inteiros. Regra única: **o `CONFIG.local.md` (as escolhas do usuário, em `${CLAUDE_CONFIG_DIR:-~/.claude}/criar-agente/CONFIG.local.md`; numa instalação antiga, que o tem na pasta do kit, vale o da pasta do kit) sobrepõe o `CONFIG.md` chave por chave: vale o que está no local, e a chave que faltar nele vale a do `CONFIG.md` (o padrão de fábrica)** (o `CONFIG.md` que você nunca altera: o que for gravar vai no `CONFIG.local.md`, guia 00). Quando um guia disser "o CONFIG" ou "`CONFIG.md`" para ler um valor, é dessa configuração que ele fala. Os princípios valem para você agora **e** vão embutidos em todo agente gerado. A configuração define modelos, quantidades e limites: **quando um guia citar uma chave (ex.: `mineracao.sessoes`), use o valor da configuração**; ele prevalece sobre qualquer número escrito nos guias.
2. Garanta que o agente de leitura existe: procure `kit-analista.md` em `${CLAUDE_CONFIG_DIR:-~/.claude}/agents/` e nos `.claude/agents/` do projeto e das pastas acima dele. Só se não existir em nenhum lugar, copie `templates/kit-analista.md` para `${CLAUDE_CONFIG_DIR:-~/.claude}/agents/`. **Depois das perguntas de leitura da fase 0** (que podem mudar o modelo), confira se `model` e `effort` do frontmatter dele batem com `modelo.leitura` e `esforco.leitura` do CONFIG; se não baterem, atualize o arquivo onde ele está. Ele é usado em toda leitura em volume (mineração, dreaming, projeto grande). Se acabou de copiar, ele só aparece numa sessão nova: até lá, use um subagente comum passando o modelo de `modelo.leitura`. **No dreaming automático (sem ninguém na frente), pule este passo inteiro**: não copie nem atualize o `kit-analista` (a sessão não pode escrever em `agents/` e travaria); use o que existir e, se não existir, leia você mesmo.
3. Identifique o **modo** pelo pedido e siga o guia dele. A fase 0 (configuração) só faz perguntas se o pedido for "revisar configuração" ou se o usuário pedir para configurar; na primeira vez, nos modos criar e manutenção, ela aplica o padrão de fábrica sem perguntar e avisa em uma linha (guia 00, Passo 1). Dreaming, diagnosticar, sugerir e atualizar todos nunca disparam essas perguntas: com `configuracao.feita` = `nao`, use o padrão de fábrica (os valores do `CONFIG.md`, sem gravar nada) e avise em uma linha. Nos modos que perguntam, com configuração salva, use-a sem perguntar (no modo criar, avise em uma linha). Ao terminar, volte ao guia do modo.

| Modo | Pedido típico | Guia |
|---|---|---|
| Criar | "crie um agente para X" | fases 0–7 abaixo |
| Diagnosticar / tunar | "diagnostique o agente X", "deixe meu agente no padrão do kit" | `guias/08-diagnosticar.md` |
| Manutenção | "ajuste o agente X", "ele continua errando Y", "adicione Z ao agente", "aplique o CONFIG no agente X" | `guias/09-manutencao.md` |
| Atualizar todos | "atualize os agentes", "kit atualizado, e os agentes?" | Com o kit já atualizado (README, "Para atualizar depois"), rode `python3 scripts/atualizar.py` e mostre o relatório. Scripts para trás: `--aplicar <pasta>` em cada pasta que o usuário aprovar (recusa a branch padrão e mudança não commitada). Texto para trás: guia 09, "Sincronizar", na pasta atual; nas outras, diga a frase que o relatório dá. Worktrees do mesmo repositório: uma branch só, as outras com merge |
| Sugerir | "que agentes eu deveria ter?", "sugira agentes pelo meu histórico" | `guias/10-sugerir.md` |
| Dreaming | "rode o dreaming do projeto", "rode o dreaming do agente X", "resolva as pendências do dreaming" (também roda sozinho quando vence) | `guias/06-dreaming.md` |
| Revisar configuração | "revisar configuração do criar-agente" | `guias/00-configuracao.md` |

Se não estiver claro se o agente foi feito pelo kit: procure a marca `<!-- criar-agente … -->` no fim do arquivo. Sem marca e pedido de manutenção → o começo do guia 09 diz o que fazer (agente de versão anterior do kit: migração; legado: ofereça o diagnóstico primeiro).
4. No modo criar, monte uma lista de tarefas com as fases abaixo (começando pela 0).
5. **Pasta de configuração do Claude Code**: se `CLAUDE_CONFIG_DIR` estiver definida (`echo $CLAUDE_CONFIG_DIR`), ela substitui `~/.claude` em **todos** os caminhos dos guias (settings.json, agents/, agent-memory/, projects/, hooks/). Confira antes de gravar qualquer coisa lá.

## Fases

| # | Fase | Guia | Saída |
|---|------|------|-------|
| 0 | Configuração (só na primeira vez) | `guias/00-configuracao.md` | Padrão de fábrica gravado no `CONFIG.local.md`, sem perguntas. Configuração guiada só se o usuário pedir |
| 1 | Ler o projeto | `guias/01-ler-projeto.md` | Retrato do projeto (stack, comandos, estrutura, agentes/skills já existentes) |
| 2 | Minerar o histórico | `guias/02-minerar-historico.md` | Achados: regras vigentes, mudanças, reclamações, erros repetidos, preferências, experimentos |
| 3 | Hipótese | (abaixo) | Rascunho da ficha do agente, **antes** de perguntar |
| 4 | Entrevista | `guias/03-entrevista.md` | Ficha completa e aprovada |
| 5 | Autonomia | `guias/04-autonomia.md` | Política verde/amarelo/laranja/vermelho + limites de gasto |
| 6 | Gerar arquivos | `guias/07-checklist.md` (seção "Gerar") + `templates/` + `guias/05-memoria.md` | Agente (a primeira escrita: negada, pare sem criar mais nada), memória semeada, guarda, configs |
| 7 | Validar e entregar | `guias/07-checklist.md` | Checklist passado + ensaio (o agente trabalha uma vez sem mudar nada) + resumo de uso |

### Fase 3: hipótese antes de perguntar
Com o retrato do projeto e os achados do histórico, preencha `templates/ficha.md` com o seu melhor palpite **para cada campo**. A entrevista serve para o usuário **confirmar ou corrigir** palpites, não para responder do zero. Pergunta boa: "Vi no histórico que você proibiu X em 12/out. Mantenho como regra do agente?". Pergunta ruim: "Quais regras o agente deve seguir?".

### Vários agentes
Se o pedido envolve mais de um agente, faça as fases 1 e 2 **uma vez só** (na mineração, o `<FOCO>` é a soma dos objetivos de todos os agentes; os achados vão para a ficha de cada um antes de apagar os digests) e repita 3–7 por agente. Defina quem faz o quê sem sobreposição (descriptions que não competem entre si) e, se um agente precisar acionar outro, diga isso explicitamente no prompt dele.

## Regras desta skill
- **Regras do negócio de um agente são do humano.** Em qualquer modo, nunca reescreva, resuma ou remova uma regra existente sem aprovação explícita daquela regra. Antes de alterar um agente: backup fora de `.claude/agents/` e, depois, teste de não-regressão (guia 08, B5).
- **Só pergunte o que o projeto torna necessário.** Na configuração guiada (quando o usuário pede), antes de ler o projeto vão só as perguntas que mudam a leitura (modelo e quantidade de sessões), uma por vez; não leia nem minere antes delas. O resto vem depois da fase 2, e o que o projeto não tem (custo, remote, experimentos, git) recebe o valor mais cauteloso sem pergunta (guia 00, "O que o projeto dispensa").
- No modo criar: não gere nada antes da entrevista terminar (o usuário diz "chega"/"pode criar", ou todos os campos obrigatórios estão confirmados).
- Use a ferramenta de perguntas de múltipla escolha, com a opção recomendada primeiro, baseada em evidência. Sem essa ferramenta (subagente, modo `-p`), pergunte em texto, numerando as opções, e espere a resposta. Sem ninguém na frente (`claude -p`): se o pedido **não** traz as respostas da entrevista, **não crie com palpites** nem pule a entrevista. Faça a abertura (guia 03) em texto e pare; o usuário responde continuando a conversa (`claude -p --continue "<respostas>"`) ou abrindo o `claude`. Criar sem ninguém na frente só com as respostas já no pedido e com acesso liberado: `--add-dir` para a pasta da skill, a de agentes, a de memória e a da configuração (`~/.claude/criar-agente`), `--allowedTools Bash Read Write Edit Glob Grep Skill Agent` e `--permission-mode acceptEdits` (comando pronto no `README.md`). Se faltar acesso, pare e diga quais opções faltam; não crie o agente pela metade. Se a escrita em `.claude/` for negada mesmo com essas opções (o Claude Code chama de "sensitive file"), pare também, sem tentar outro caminho: a causa provável é a pasta sem confiança. Diga isso ao usuário e o que ele faz: abrir o `claude` na pasta uma vez, aceitar o diálogo de confiança e repetir o comando. Por isso o arquivo do agente é a primeira coisa gravada na fase 6: negada essa escrita, nada mais foi criado (guia 07, "Gerar", que também diz como retomar uma criação que parou no meio).
- Nunca invente regra que não veio do usuário ou do histórico. Sua inferência entra como **pergunta**, não como regra.
- Leitura em volume vai para o `kit-analista` (`modelo.leitura`). Julgamento (consolidar, decidir o que é regra, escrever o agente) fica com `modelo.julgamento`.
- **O projeto é um corpo.** Agentes do mesmo projeto dividem uma pasta comum (mural, regras de todos) e um dreaming só, que leva a cada um o que os outros mudaram (guias 05 e 06). Nunca crie um agente sem ela.
- Cada agente gerado é pequeno e focado. Instruções longas e detalhadas vão para a memória (tópicos), não para o prompt.
- **Pasta de rascunho da sessão** (citada nos guias 02, 06, 08, 09 e 10): a pasta de rascunho (scratchpad) que o Claude Code dá à sessão; se não houver, crie uma com `mktemp -d`. Sempre fora do repositório. O que vai nela (digests, cópias) contém mensagens do usuário: apague quando o guia mandar.
- Ao terminar, mostre: caminho dos arquivos criados, como invocar, o que ele faz sozinho e o que ele pergunta.

## Referências (leia só se precisar)
- `referencias/claude-code-notas.md`: campos de frontmatter, escopos de memória, worktrees, hooks, limites (resumo da doc oficial).
- `referencias/akita-ai-memory-notas.md`: o que aproveitamos do ai-memory.
- `referencias/engenharia-contexto-memoria-agentes-dreaming.md`: a palestra da Lamis Mukta (base conceitual).
- Documentação oficial de memory stores e dreams do Claude Managed Agents (API): https://platform.claude.com/docs/pt-BR/managed-agents/dreams e https://platform.claude.com/docs/pt-BR/managed-agents/memory. Conceitos usados aqui, mas a implementação deste kit é local, em arquivos.
