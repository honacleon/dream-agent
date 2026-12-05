# 07 · Gerar, validar e entregar

> `~/.claude` abaixo = `${CLAUDE_CONFIG_DIR:-~/.claude}` (ver SKILL.md, passo 5).

## Gerar (nesta ordem)
1. **Agente**: `.claude/agents/<projeto>-<funcao>.md` (ou `~/.claude/agents/` se `agente.local` = `usuario`) a partir de `templates/agente.md`. Substitua **todos** os `<...>` de configuração, inclusive os condicionais (`<se X: ...>` vira o texto certo ou some). Ficam como estão só os marcadores que o agente preenche ao trabalhar: `<AAAA-MM-DD-HHMM>`, `<tema>`, `<data>`, `<repo>`, `<slug>`, `<arquivos>`, `<o que mudou; por quê>` e, na seção "Quadro", `<texto>`, `<chave>`, `<coluna>`, `<hash|novo>`, `<título>`, `<você|->`, `<situação>`, `<linha de hoje>` (o validador sabe a diferença). O `<projeto>-<funcao>` dos comandos (memória e quadro) é de configuração: vira o nome do agente em todos os lugares. O `<python3|python>` também: troque pelo interpretador da máquina no arquivo inteiro (hook do frontmatter, comandos de memória e comandos do quadro). No frontmatter, apague os comentários do molde, que são instrução para quem cria o agente: `# remova o bloco cujo item do CONFIG estiver desligado ...`, `# mínimo necessário`, `# inherit | sonnet | opus | haiku`, `# medium | high` e `# user | project` (se sobrarem, o validador avisa). Projeto sem custo: tire o item de gasto da linha 🟡 e, na 🟠, deixe só "qualquer ação que custe dinheiro" (guia 04).
   **A marca do kit** (regra única; os guias 08 e 09 seguem esta): uma linha só, a **última** do arquivo, sem nenhum `<...>` dentro (o `<AAAA-MM-DD>` do molde vira a data de hoje):
   `<!-- criar-agente v1 | criado AAAA-MM-DD | não remova: identifica agentes no padrão do kit -->`.
   Campos que entram depois, sempre **antes** do "não remova", cada um uma vez só (repetiu o evento → troque a data): `tunado AAAA-MM-DD | pacote: essencial|completo|item-a-item` (guia 08; agente legado não tem `criado`), `migrado AAAA-MM-DD` (guia 09), `atualizado AAAA-MM-DD` (sincronização; a migração não põe este), `antes: <nome antigo>` (renomeado). `<pasta da memória>` (no prompt): o caminho **resolvido** (`user` → `${CLAUDE_CONFIG_DIR:-~/.claude}` expandido + `/agent-memory/<nome>/`; `project` → `.claude/agent-memory/<nome>/`). `<pasta da memória no hook>` (no hook Stop): `user` → `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/agent-memory/<nome>`; `project` → `$CLAUDE_PROJECT_DIR/.claude/agent-memory/<nome>`. Seção "Regras do negócio (do humano)": as regras, restrições, procedimentos e formatos que o **usuário ditou** para este agente (na entrevista, ou regras do histórico que ele confirmou), com as palavras dele; o que o agente aprende depois vai para `regras.md` na memória. Sem nenhuma: "Nenhuma além do escopo e da autonomia acima." Agente `usuario`: o prompt não cita um projeto só (variante do template); o que é de cada projeto vai para `projetos/<slug>.md` na memória.
2. **Memória**: crie a pasta conforme o escopo e semeie com os achados **aprovados** da mineração/entrevista, no formato do guia 05. O report aprovado na entrevista (8e) entra em `preferencias.md`, valendo com ou sem quadro. `MEMORY.md` a partir de `templates/MEMORY.md`, com "Última consolidação" = data de hoje (a semeadura conta como a 1ª).
   **Pasta comum do projeto** (guia 05), ao lado da pasta do agente: se `<projeto>-comum/` não existe, crie com `mural.md` (só o título `# Mural do projeto <projeto>`), `regras.md` (as regras gerais do projeto que o usuário confirmou e que valem para **todos** os agentes; sem nenhuma, só o título) e `dreaming.json` com `{"kit": "<caminho absoluto da pasta do kit>", "ultima": "<hoje, AAAA-MM-DD>"}`. Se já existe (outro agente do projeto): não mexa no conteúdo; só confira que `kit` aponta para a pasta do kit desta máquina. Agente `usuario`: não crie pasta comum aqui; ela é por projeto e nasce quando o projeto ganhar um agente dele.
3. **Git da memória** (se `memoria.git` = `sim`):
   - Escopo `user` (uma vez por máquina): se `~/.claude/agent-memory/.git` não existir, `git -C ~/.claude/agent-memory init`, confira a identidade (abaixo) **antes** do primeiro commit e ponha `ERRO_COMMIT`, `dreaming.log`, `.dreaming.lock/`, `.rascunho/` e `.token` (a chave da página do quadro) no `.gitignore` dessa pasta.
   - Escopo `project`: a memória vai no git do projeto. Ponha `.claude/agent-memory/*/ERRO_COMMIT`, `.claude/agent-memory/*/dreaming.log`, `.claude/agent-memory/*/.dreaming.lock/`, `.claude/agent-memory/*/.rascunho/` e `.claude/agent-memory/*/quadro/.token` (a chave da página do quadro) no `.gitignore` do projeto.
   - **Identidade**: `git -C <repo da memória> config user.name` e `user.email` não podem estar vazios, senão todo commit falha. Se faltar, siga `git.identidade_faltando`: `perguntar` = pergunte nome e e-mail ao usuário (uma pergunta; diga que ficam só neste repositório e aparecem como autor dos commits) e rode `git -C <repo da memória> config user.name "…"` e `user.email "…"`, **sem** `--global`; `avisar` = mostre o comando e espere o usuário rodar. Nunca invente nome ou e-mail, nunca copie de outro repositório sem perguntar.
4. **Hooks** (os três scripts ficam juntos):
   - `agente.local` = `projeto`: copie `scripts/guarda.py`, `scripts/commit_memoria.sh` e `scripts/memoria.py` para `<projeto>/.claude/hooks/`. `<pasta dos hooks>` (no prompt) = `.claude/hooks`; agente `usuario` = `${CLAUDE_CONFIG_DIR:-~/.claude}/hooks` expandido. `<pasta comum>` (no prompt) = o caminho resolvido de `<projeto>-comum/` (agente `usuario`: "a pasta `<slug do projeto>-comum` ao lado da sua, se existir").
   - `agente.local` = `usuario`: copie para `~/.claude/hooks/` (o agente roda em qualquer projeto; o hook procura primeiro no projeto, depois ali).
   - **Não edite o `guarda.py`** (ele é igual ao do kit; atualizar = copiar de novo). Os 🔴 do projeto vão em `<projeto>/.claude/hooks/guarda_config.json` (também para agente `usuario`: um arquivo por projeto, assim as regras de um projeto não vazam para outro):
     ```json
     {"proteger_escrita": ["data/vendas\\.csv$"], "proibir_executar": ["(^|/)deploy\\.sh$"],
      "branches_protegidas": ["main"], "bloquear_extra": [["regex", "motivo"]],
      "casos": [["Bash", "bash scripts/deploy.sh", 2], ["Bash", "cat scripts/deploy.sh", 0],
                ["Edit", "data/vendas.csv", 2], ["Read", "data/vendas.csv", 0]]}
     ```
     `proteger_escrita` = não pode escrever (ler pode); `proibir_executar` = não pode rodar (ler pode). Para cada 🔴, um caso que bloqueia (2) **e** um parecido que passa (0). Teste: `python3 <pasta dos hooks>/guarda.py --autoteste --projeto <pasta do projeto>` (a pasta, não o nome: na raiz do projeto é `--projeto .`; com o nome, os casos do projeto não são testados. `<pasta dos hooks>` = `.claude/hooks` ou, para agente `usuario`, `${CLAUDE_CONFIG_DIR:-~/.claude}/hooks`). O `guarda_config.json` é versionado no projeto (passo 5), **também** para agente `usuario`: sem ele num clone, as regras do projeto somem.
   - **Proibições para a sessão inteira** (só se houver 🔴 no `guarda_config.json`; siga `autonomia.guarda_sessao`: `perguntar` = uma pergunta ao usuário, `sim` = instale e avise, `nao` = pule): o hook do frontmatter só vale quando é o agente que age. Se o agente recusa, a sessão principal ainda pode fazer a mesma coisa. Para os 🔴 do projeto valerem para a sessão principal e para todos os agentes, acrescente ao `.claude/settings.json` do projeto (mescle com o que já existe):
     ```json
     {"hooks": {"PreToolUse": [{"matcher": "Bash|Edit|Write|MultiEdit|NotebookEdit",
       "hooks": [{"type": "command", "command": "python3 \"$CLAUDE_PROJECT_DIR/.claude/hooks/guarda.py\" --so-projeto"}]}]}}
     ```
     `--so-projeto` aplica **só** `proteger_escrita`, `proibir_executar`, `bloquear_extra` e push forçado: não protege `.claude/` nem limita `rm`/git (a sessão principal precisa editar agentes e hooks, e o usuário está presente). Diga ao usuário como passar por cima quando ele quiser de verdade: digitar `! <comando>` (o que ele digita não passa por hook) ou tirar a regra do `guarda_config.json`. Vale a partir da próxima sessão.
   - Troque `<python3|python>` pelo interpretador que existe na máquina, no arquivo inteiro do agente: no frontmatter e nos comandos de memória e de quadro do prompt. No hook Stop, a palavra `hook` fica sempre (é ela que liga a trava do diário e o marcador); `<memoria.commit_em_branch_teste = …>` vira ` em-teste` (com o espaço) se a chave for `sim`, ou some se for `nao`; `<memoria.diario = …>` vira ` sem-trava` se a chave for `nao`, ou some se for `sim`. Remova o hook cujo item do CONFIG estiver desligado (`autonomia.guarda`; `memoria.commit_automatico` **ou** `memoria.git` = `nao` tiram o Stop).
4c. **Gatilho do dreaming** (uma vez por projeto; pule se `dreaming.max_dias` = 0): acrescente ao `.claude/settings.json` do projeto (mescle com o que já existe; se já houver um `memoria.py gatilho`, não repita):
     ```json
     {"hooks": {"SessionStart": [{"hooks": [{"type": "command",
       "command": "python3 \"$CLAUDE_PROJECT_DIR/.claude/hooks/memoria.py\" gatilho <projeto> <memoria.escopo_padrao>"}]}]}}
     ```
     (troque `python3` pelo interpretador da máquina). A cada sessão aberta no projeto ele confere se o dreaming venceu (guia 06) e, se sim, lança o dreaming em segundo plano com `claude -p`; não dispara de dentro do próprio dreaming, nem duas vezes ao mesmo tempo, nem mais de uma vez por dia. Precisa do comando `claude` no PATH e da pasta marcada como confiável (passo 8). Diga ao usuário, em uma frase, que isso gasta tokens sem ele pedir e como desligar (`dreaming.max_dias` = 0 no `CONFIG.md`, ou tirar o hook). Agente `usuario`: o mesmo hook em `${CLAUDE_CONFIG_DIR:-~/.claude}/settings.json`, com o caminho `~/.claude/hooks/memoria.py` e `auto` no lugar de `<projeto>` (sai na hora em projeto sem pasta comum); só com aprovação do usuário, porque vale para todos os projetos.
4b. **Quadro** (conforme a ficha; ver `quadro.usar`). Ficha sem resposta do quadro e `quadro.usar` = `perguntar`: pare e faça a pergunta 8d da entrevista antes de seguir. O quadro é **um por projeto**: se `<projeto>/.claude/quadro.json` já existe, não refaça nada; só mantenha a seção "Quadro" no agente novo.
   **Nível `html`** (página local, só leitura; sem `gh`):
   1. Copie `scripts/quadro_local.py` do kit para `<projeto>/.claude/quadro.py`.
   2. Crie `<projeto>/.claude/quadro.json` com `{"projeto": "<slug do projeto>", "memoria": "<memoria.escopo_padrao>", "arquivar_dias": <quadro.arquivar_dias>}`. Os cards ficam em `<pasta comum>/quadro/` (guia 05).
   3. Rode `python3 .claude/quadro.py --autoteste` e `python3 .claude/quadro.py criar`; mostre ao usuário o caminho da página (`quadro.html`) e diga: abra no navegador e deixe aberta, ela se atualiza sozinha. No WSL, o caminho para o navegador do Windows é `\\wsl.localhost\<distro>\<caminho>`.
   4. Report aprovado na ficha (8e) e o projeto ainda sem `<pasta comum>/quadro/status-modelo.md`: grave ali o report aprovado, em Markdown, uma seção `##` por item. Já existe: mostre a diferença e pergunte se troca (o formato é do projeto, vale para todos os agentes dele).
   5. No agente, mantenha a seção "Quadro" na variante `html`. Libere o `Bash` no `tools`. `quadro.py` e `quadro.json` entram no git junto com o agente (passo 5).
   **Nível `local`** (a página com pedidos; precisa do comando `claude` no terminal): os 5 passos do `html`, com duas diferenças.
   1. O `quadro.json` leva também `"despacho": true, "teto_pedido": <quadro.teto_pedido da ficha>`.
   2. Em vez do caminho da página, entregue o comando que liga o quadro: `python3 .claude/quadro.py servir` (um projeto) ou `python3 <kit>/scripts/quadro_local.py servir --global` (painel de todos os projetos, com as telas Status, Agentes e Quadro). Diga: "Abra o endereço completo que o comando imprime; o código no fim é a sua chave e muda a cada vez que você liga. Enquanto estiver ligado, um pedido feito na página faz o agente trabalhar; desligado, os pedidos esperam." No agente, a seção "Quadro" vai na variante `local`. O agente, os hooks e o `quadro.py` precisam estar **commitados** (passo 5) antes do primeiro pedido: a cópia de trabalho de cada tarefa nasce do git.
   **Nível `github`**:
   1. `gh auth status`: precisa estar logado e com o escopo `project` nas "Token scopes". Sem o escopo, peça ao usuário para rodar **num terminal separado** (é interativo; o `!` do Claude Code não serve) `gh auth refresh -h github.com -s project`, apertar Enter, colar o código em https://github.com/login/device e **esperar `Authentication complete`** sem apertar Ctrl+C (o Ctrl+C antes disso perde a autorização). Confira de novo com `gh auth status`. Sem `gh` ou sem login: pule o quadro e diga no resumo.
   2. Copie `scripts/quadro.py` do kit para `<projeto>/.claude/quadro.py` (agente `usuario`: `~/.claude/quadro.py`).
   3. Crie `<projeto>/.claude/quadro.json` com `{"projeto": "<quadro.nome: slug do projeto ou o nome fixo>", "repo": "<o mesmo nome>-quadro", "arquivar_dias": <quadro.arquivar_dias>}`. Se o arquivo já existe (outro agente do projeto), não mexa: o quadro é um por projeto.
   4. Rode `python3 .claude/quadro.py --autoteste` e `python3 .claude/quadro.py criar` (idempotente: cria o repositório privado dos cards, o Project privado, as colunas `Precisa de você · Aguardando agente · A fazer · Fazendo · Feito`, os campos e a visão de quadro). Mostre ao usuário o link do Project (`gh project list --owner @me`) e diga como conversar: comentar no card.
   4.1. Vigia (se a ficha diz sim): a cada 5 minutos, `cd <projeto> && python3 .claude/quadro.py pedidos >> <pasta de logs>/quadro-pedidos.log 2>&1`. Linux/macOS: mostre a linha de `crontab -e` (`*/5 * * * * cd <projeto> && python3 .claude/quadro.py pedidos >> ~/quadro-pedidos.log 2>&1`) e peça para o usuário colar (não edite o crontab dele sem permissão). Windows com WSL: tarefa do Agendador com `wsl.exe -d <distro> -- bash -lc '<o comando>'`, repetição de 5 minutos por 1 dia num gatilho diário; mostre o comando `Register-ScheduledTask` para ele rodar no PowerShell. Sem vigia: o agente roda `pedidos` ao começar cada sessão (está no template).
   5. No agente, mantenha a seção "Quadro" do template (sem quadro: apague a seção inteira). Libere no `tools` o `Bash` (o agente roda `python3 .claude/quadro.py ...`).
   6. `quadro.py` e `quadro.json` entram no git junto com o agente (passo 5).
5. **Versionar junto**: agente e hooks entram no git **juntos** (ou ficam os dois fora). Siga `git.versionar_gerados`: `perguntar` = pergunte antes (uma pergunta, listando os arquivos); `commitar` = commite e avise no resumo (🟡); `nao` = não commite e lembre no resumo. Quando commitar, é um commit só (agente + hooks + `guarda_config.json` + `.gitignore`/`settings.json` se você mexeu + memória, se `project`), só com esses arquivos, na branch de trabalho atual, nunca numa `teste/*`. Se a branch atual **é** uma `teste/*` (ou HEAD destacado): não commite; deixe os arquivos sem commit (eles acompanham a troca de branch) e diga ao usuário para commitar quando voltar à branch de trabalho (o validador vai avisar "ainda não versionados"). Worktrees de outras branches só enxergam o agente depois do merge: diga isso ao usuário. Agente `usuario` (agente e hooks em `~/.claude`): não há git do projeto envolvido; se o usuário versiona `~/.claude` (dotfiles), recomende commitar `agents/` e `hooks/` juntos. Agente commitado com hook não commitado = em outra worktree o agente existe mas a guarda não → todo Bash bloqueado ("guarda.py não encontrada").
6. **Histórico**: se `cleanupPeriodDays` não estiver no `~/.claude/settings.json` **que esta sessão usa**, recomende (não altere sem permissão) `"cleanupPeriodDays": <mineracao.reter_historico_dias>`.
7. **Gitignore**: se houver worktrees em `.claude/worktrees/`, essa pasta precisa estar no `.gitignore`. Quadro no nível `local`: não precisa mexer no `.gitignore` por causa dele; o quadro põe `.claude/worktrees/` no ignorar local do git (`.git/info/exclude`) quando cria a primeira cópia de trabalho.
8. **Confiança da pasta**: hooks de agente de projeto só rodam depois que o usuário abriu o Claude Code na pasta e aceitou o diálogo de confiança (sessões `-p` não contam). Sem isso, a guarda e o commit somem calados. O validador avisa; se faltar, peça ao usuário para abrir o Claude Code na pasta uma vez. Enquanto faltar, **não rode o agente sem ninguém na frente** (despacho pelo quadro, agendador, `claude -p --agent`): ele trabalharia sem guarda. O quadro local recusa o despacho e o painel mostra "Guarda desligada" até a pasta ser confiada; agendador e `claude -p` não têm essa trava. No resumo final, ponha isso em **primeiro lugar e em destaque**, não no meio da lista.

## Agente `usuario` (global)
- **Nome**: prefixo `global-` (ou o que o usuário escolher), nunca o slug do projeto atual.
- **Mineração**: o projeto atual e os outros que o usuário citar (`--repo A --repo B`).
- **Concorrência**: liste os agentes de projeto com função parecida (`.claude/agents/` dos projetos citados) e escreva na `description` do global: "se o projeto tiver agente próprio para isso, prefira o do projeto".
- **Regras por projeto**: no `guarda_config.json` de cada projeto (passo 4), nunca na guarda global.

## Validar (mecânico, obrigatório)
```bash
python3 <kit>/scripts/validar_agente.py <projeto>/.claude/agents/<nome>.md --kit <kit>
```
Ele confere e **roda de verdade**: frontmatter válido; `name` = arquivo; nenhum `<...>` sobrando; autoteste da guarda (gerais + `casos` do `guarda_config.json`); o comando exato do hook `PreToolUse` com `ls` (→ 0), `git reset --hard` (→ 2) e edição da própria guarda (→ 2); o hook `Stop` gerando commit sem `ERRO_COMMIT`; identidade do git; pasta e `MEMORY.md` da memória (sem marcadores do template sobrando); tamanho do prompt (fora a seção "Regras do negócio"); a seção "Regras do negócio" e a marca do kit; menção a pasta de memória de outro nome; hooks iguais aos do kit; hooks versionados junto com o agente. **Tudo tem que dar OK** (avisos vão para o resumo ao usuário). Se der FALHA:
| Checagem que falhou | O que fazer |
|---|---|
| marcadores não substituídos | volte ao passo 1 e troque cada um pelo valor da ficha/CONFIG |
| hook guarda: comando → código errado | confira `CLAUDE_PROJECT_DIR`, o interpretador no frontmatter e se a guarda foi copiada; com `CLAUDE_CONFIG_DIR` fora do padrão, rode o validador com essa variável exportada |
| autoteste da guarda | caso geral falhou: recopie o `guarda.py` do kit (nunca edite); caso do projeto falhou: ajuste o `guarda_config.json` |
| identidade do git | passo 3 (`git.identidade_faltando`) |
| repositório da memória | escopo `user`: `git -C ~/.claude/agent-memory init`; dentro de outro repo: idem |
| hook Stop (simulação) | leia o erro mostrado; quase sempre é script não copiado (passo 4) ou caminho errado no frontmatter |
| trava do diário / marcador | `memoria.py` não foi copiado junto, ou falta a palavra `hook` no comando do Stop (passo 4) |
| pasta comum sem `dreaming.json` | passo 2 (pasta comum) |
| agente versionado sem hooks | commite `.claude/hooks/` junto (passo 5) |
| prompt longo demais | mova detalhes para `projeto.md`/`regras.md` da memória |
Corrija e rode de novo até zerar as falhas. Se uma falha parecer bug do próprio kit, diga isso ao usuário em vez de contornar.

## Checklist de julgamento (o validador não vê)
- [ ] `description` específica: diz **quando** acionar, não compete com outros agentes do projeto; tem "use proactively" só se o usuário quis acionamento automático.
- [ ] `tools` mínimo necessário. Leitura pura? Sem `Edit`/`Write`. Precisa delegar? Inclui `Agent`.
- [ ] Política de autonomia preenchida com as respostas do usuário, incluindo tetos de gasto em número. Itens 🟠 que a guarda bloqueia (ex.: push na main) dizem "o usuário executa".
- [ ] Modo teste descrito com as palavras e o local combinados.
- [ ] Valores vindos do CONFIG (tetos, palavras de teste, limites) aplicados, exceto onde a entrevista definiu outro. Configuração "só para este agente" (guia 00) tem precedência.
- [ ] Seção "Regras do negócio" com as palavras do usuário, sem paráfrase (o validador só vê se ela existe e não está vazia).
- [ ] Nenhuma regra inventada: tudo veio do usuário, do histórico ou do código.
- [ ] `MEMORY.md` semeado, com "Nunca esquecer" contendo as reclamações mais repetidas do histórico.
- [ ] Mais de um agente no projeto: a seção "Ferramentas e colegas" de cada um diz quem são os outros e o que é de cada um, para o agente saber o que é "fora da minha área" (é o critério do mural).
- [ ] Os digests da mineração foram apagados (contêm mensagens do usuário).

## Entregar
Resumo curto ao usuário:
- **Confiança da pasta, em primeiro lugar e em destaque** (só se faltar; passo 8): abrir o Claude Code na pasta uma vez e aceitar o diálogo de confiança. Até lá, a guarda e o commit não rodam.
- Arquivos criados (caminhos).
- Como invocar: "use o agente <nome> para…", `@<nome>`, ou `claude --agent <nome>` para usá-lo como sessão principal.
- O que ele faz sozinho / o que ele pergunta / o que ele nunca faz (3 linhas).
- Quantos itens de memória foram semeados e os 3 mais importantes.
- Como a memória se mantém: ele anota ao trabalhar, avisa os outros agentes pelo mural, e o dreaming do projeto roda sozinho quando vence (diga os números de `dreaming.*` em uma frase e onde ver o que ficou esperando decisão: `pendencias.md` ou o quadro).
- Resultado do validador e avisos ⚠️.
- **O que só o usuário pode fazer** (liste só o que faltar; a confiança da pasta já foi no primeiro item): commitar os arquivos, se `git.versionar_gerados` = `nao` ou a branch for `teste/*`; rodar `! <comando>` quando quiser passar por cima de uma proibição.
- Sugestões para o `CLAUDE.md` do projeto (regras gerais achadas no histórico), se houver.
- Lembrete: editar o agente é editar `.claude/agents/<nome>.md`; editar a memória é editar os `.md` na pasta da memória. Agentes novos aparecem numa sessão nova (ou depois de recarregar).
