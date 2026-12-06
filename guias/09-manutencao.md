# 09 · Manutenção de um agente

Para ajustar um agente que **já está no padrão do kit** (tem a marca `<!-- criar-agente … -->` na última linha).

> `~/.claude` abaixo = `${CLAUDE_CONFIG_DIR:-~/.claude}` (ver SKILL.md, passo 5).

**Sem a marca**, veja qual é o caso:
- **Feito por uma versão anterior do kit** (tem a seção "Princípios (inegociáveis)", a tabela de autonomia 🟢🟡🟠🔴 e o hook da `guarda.py`): não precisa de diagnóstico. Faça a **migração** junto com o pedido: backup (passo 3.1); acrescente a seção "Regras do negócio (do humano)" do template, só com as regras do usuário que hoje estão soltas no prompt, com o texto original (o que já está em Escopo, na tabela de autonomia e em "Como validar" fica onde está, sem duplicar; se não sobrar nada, escreva "Nenhuma além do escopo e da autonomia acima."); sincronize (passo 3.6); ponha a marca com `criado` = data do 1º commit do arquivo (ou hoje) e `migrado` = hoje (sem `atualizado`), no formato do guia 07.
- **Legado** (qualquer outro): ofereça o diagnóstico (guia 08) antes; se o usuário não quiser, faça só a mudança pedida, com backup, sem marcar o agente como do kit.

**A marca**: formato e campos no guia 07 (passo 1, "A marca do kit"). Nunca apague o que já está nela; campos novos entram antes do "não remova".

Regra de ouro: **mudança mínima, causa certa.** Manutenção não é reescrever o agente. É mexer no menor lugar que resolve, e no lugar certo.

## 1. Entender o pedido
Classifique em um destes tipos (se não der para saber, uma pergunta):

| Tipo | Exemplo | Onde costuma ser a mudança |
|---|---|---|
| **Corrigir comportamento** | "ele continua usando pandas", "ele não roda os testes" | Depende: ver passo 2 |
| **Nova regra / mudar regra** | "a partir de agora, relatório em PDF" | Regra que o usuário dita → seção "Regras do negócio" do arquivo do agente, com as palavras dele e a data (`- [AAAA-MM-DD] "…"`), **e**, na mesma execução, `regras.md` da memória dele (`- [AAAA-MM-DD | usuário] …`, guia 05). O prompt diz que `regras.md` vence quando os dois divergem: regra só no prompt deixa a memória para trás. Regra antiga: passo 3.3 |
| **Nova capacidade** | "quero que ele também faça deploy de staging" | Escopo, ferramentas, autonomia, validação |
| **Ajustar autonomia** | "pode gastar até US$ 50", "pode fazer push sozinho" | Tabela de autonomia + guarda |
| **Sincronizar** | "aplique o CONFIG novo", kit atualizado | Partes geradas pelo kit (nunca as regras) |
| **Reorganizar** | renomear, dividir em dois, juntar dois, aposentar | Arquivo + pasta de memória juntos |

## 2. Achar a causa (só para "corrigir comportamento")
Antes de editar, descubra **por que** ele errou. Leia o agente, a memória e as chamadas recentes: `python3 <kit>/scripts/minerar_sessoes.py --repo . --n <mineracao.sessoes> --lote <mineracao.por_lote> --max-chars <mineracao.corte_mensagem> --agente <nome> --saida <pasta de rascunho da sessão>/manutencao` (se a marca tiver `antes: <nome antigo>`, rode também com esse nome, na mesma pasta: cada nome gera o seu `agente-<nome>.md`; apague a pasta ao terminar: contém mensagens do usuário):
- **A regra não existe** em lugar nenhum → criar (regra do humano: "Regras do negócio" e `regras.md`, os dois; aprendizado: só `regras.md`).
- **A regra existe na memória mas num tópico** que ele não lê nessa situação → subir para "Nunca esquecer" ou para o prompt.
- **Existe mas é vaga** ("usar a lib certa") → reescrever de forma verificável ("usar polars; pandas é proibido em `ingestao/`"), **com aprovação** se for regra do negócio.
- **Duas regras se contradizem** → a antiga vai para `arquivo/` (pergunte qual vale se não houver data).
- **Falta ferramenta ou permissão** → ajustar `tools` ou a autonomia.
- **A description não dispara o agente** quando deveria (ou dispara quando não deveria) → ajustar a description.
- **O erro é do modelo** (tarefa difícil demais para o modelo/esforço) → sugerir trocar `model`/`effort`.
Diga a causa ao usuário em uma frase antes de mexer.

## 3. Aplicar
1. Backup do arquivo em `<memória>/arquivo/versoes-agente/<nome>-<AAAA-MM-DD-HHMMSS>.md` (nunca dentro de `.claude/agents/`; nunca por cima de um backup que já existe). Agente sem pasta de memória: backup na pasta de rascunho da sessão, e diga o caminho ao usuário.
2. Faça a mudança mínima com `Edit`. Regra nova ditada pelo usuário: no arquivo do agente ("Regras do negócio") **e** em `<memória>/regras.md`, com a data, antes de seguir; não deixe a cópia para o agente fazer depois.
3. Regra que mudou: procure a regra antiga no arquivo do agente **e em toda a memória** (`grep -rn`, fora de `arquivo/`): costuma estar em mais de um lugar (prompt, "Nunca esquecer" do `MEMORY.md`, `regras.md`, `projeto.md`, tabela de autonomia). Troque em todos; a versão antiga vai para `<memória>/arquivo/regras.md` com "substituída por … em <data>". Nada convive com a sua versão antiga.
4. Autonomia mudou para algo 🔴 → 🟠/🟡: confira se a guarda não continua bloqueando. Regra do projeto: tire-a do `.claude/hooks/guarda_config.json` junto com os casos que esperavam bloqueio (2) por causa dela (os casos parecidos que esperam 0 ficam), só com aprovação, e avisando antes: **o `guarda_config.json` é do projeto inteiro**, então a trava sai para todos os agentes e para a sessão principal; o "pergunta antes" passa a existir só no prompt deste agente. Depois rode `guarda.py --autoteste --projeto <pasta do projeto>` (a pasta, não o nome: na raiz do projeto é `--projeto .`). Bloqueio geral do kit (ex.: push forçado, `git reset --hard`): não se afrouxa; o `guarda.py` nunca é editado, e essas ações o usuário executa com `! <comando>`. Autonomia mudou para 🔴: acrescente a regra e os casos no `guarda_config.json`.
5. **Reorganizar**:
   - Renomear: o nome aparece em **onze** lugares; troque todos: (1) nome do arquivo; (2) `name` no frontmatter; (3) pasta de memória; (4) o argumento do `commit_memoria.sh` no hook Stop; (5) o caminho `…/agent-memory/<nome>` no mesmo hook; (6) a linha "Sua pasta de memória" e qualquer outra menção no prompt; (7) os títulos e menções dentro da memória (`grep -rn <nome antigo> <pasta da memória>`, fora de `arquivo/`; o `MEMORY.md` é lido pelo agente em toda execução); (8) a menção a ele na seção "Ferramentas e colegas" dos **outros** agentes do projeto (`grep -rn <nome antigo> .claude/agents/`); (9) o campo `agente` dos cards do quadro, nos arquivos `.json` de `<pasta comum>/quadro/` (senão o painel mostra cards sem dono); (10) o campo `nome` de cada item de `eventos` nos mesmos cards (é quem aparece falando na conversa do card); (11) os arquivos de relatório `<pasta comum>/quadro/status/<data>_<nome antigo>.md`: renomeie para `<data>_<nome novo>.md` (senão a tela Status mostra o relatório de um agente que não existe e "sem relatório" para o novo). Confira o 9, o 10 e o 11: `grep -rl "<nome antigo>" <pasta comum>/quadro/*.json <pasta comum>/quadro/status/` e `ls <pasta comum>/quadro/status/ | grep "<nome antigo>"` não devem listar nada. As linhas antigas do `mural.md` assinadas pelo nome antigo são histórico: não mexa. O validador confere parte disso (não vê do 8 ao 11). Em repositório git, use `git mv` no arquivo e na pasta (senão o nome antigo continua versionado e volta num checkout). Acrescente `| antes: <nome antigo>` na marca e uma linha em `decisoes.md`. Avise que agora se chama pelo nome novo. Atenção ao `git mv`: no escopo `user` a pasta de memória fica em outro repositório (a pasta de memória do Claude Code), então lá o comando é `git -C <pasta de memória> mv <nome antigo> <nome novo>`; rodado de dentro do projeto, ele falha. Com o painel ligado, o nome novo aparece sozinho em alguns segundos.
   - Dividir: cada agente novo herda as regras e a memória que são dele; regras comuns ficam nos dois. Descriptions que não competem.
   - Juntar: inventário de regras dos dois (guia 08, B2) e não-regressão (B5) contra o arquivo final.
   - Aposentar: mova o arquivo para `<memória>/arquivo/versoes-agente/` e mantenha a memória (pode virar semente de outro agente).
6. **Sincronizar com o CONFIG/kit**: `python3 <kit>/scripts/atualizar.py` mostra o que ficou para trás em cada pasta, e `--aplicar <pasta>` faz a recópia dos scripts com teste e commit. Sem ele, recopie `guarda.py`, `commit_memoria.sh` e `memoria.py` do kit para a pasta dos hooks. Agente anterior à memória entre agentes (o validador avisa: sem `memoria.py novidades` no prompt): crie a pasta comum do projeto (guia 07, passo 2), instale o gatilho do dreaming (passo 4c), ponha a palavra `hook` no comando do Stop e troque no prompt os trechos "Ao começar", "Durante" e a linha do dreaming no "Resumo final" pelos do `templates/agente.md`; a seção "Regras do negócio" não muda. Agente sem a seção "Como escrever para o usuário": acrescente a do `templates/agente.md` antes do "Resumo final". O validador avisa quando os scripts instalados estão diferentes dos do kit. Deixe o bloco `hooks` do frontmatter com a mesma forma do `templates/agente.md`, com todos os `<...>` preenchidos (guia 07, passos 1 e 4) com os dados **do próprio agente** (o `name` dele, o `memory:` dele, a pasta de memória dele), não com os padrões do CONFIG. No corpo, só troque texto fixo do template (seções "Princípios", "Memória", "Modo teste", "Resumo final", incluindo a linha do dreaming) quando o template mudou. Não toque: "Regras do negócio", escopo, objetivo, a tabela de autonomia e os tetos (vieram da entrevista). "Aplique o CONFIG novo": mostre ao usuário, chave por chave, o que mudaria neste agente e só troque o que ele aprovar. Acrescente `| atualizado <data>` na marca.

## Depois de editar o agente à mão ou pelo painel
Quem edita o `.md` do agente direto (num editor, ou pelo botão "Editar" do painel) muda só o texto. O `guarda_config.json` e a marca do kit ficam como estavam. Para alinhar, dois caminhos:
- **Pelo painel**: na tela do agente, o botão "Alinhar guarda e git". Ele usa o Sonnet, gasta até US$ 2 e faz "Sincronizar" e "Ajustar autonomia" deste guia: ajusta o `guarda_config.json` e a marca do kit ao texto atual do agente, roda o autoteste da guarda e commita. Se o teste falhar, desfaz tudo. O texto que você gravou vale como aprovação: um 🔴 que você tirou do texto sai também da guarda, sem outra pergunta. Antes de clicar, commite o que estiver pendente no agente e no `guarda_config.json`.
- **À mão** (ou pedindo "faça a manutenção do agente X" numa sessão): se a autonomia mudou, passo 3.4; depois o passo 4 (validador) e o passo 5 (registrar e commitar).

## 4. Conferir
- **Não-regressão**, sempre: `diff` do backup contra o arquivo novo. Toda linha de regra que mudou ou sumiu precisa ter sido pedida ou aprovada pelo usuário; o resto, desfaça. Juntou ou dividiu agentes? Use o inventário e o placar do guia 08 (B2 e B5).
- Rode o validador (guia 07, "Validar") até zerar as falhas.
- Se o pedido foi "corrigir comportamento": proponha um teste concreto que reproduz o erro antigo, para o usuário rodar numa sessão nova (agentes alterados valem a partir de uma sessão nova).

## 5. Registrar
Em `<memória>/decisoes.md`: `- [data | usuário] Manutenção: <o que mudou> (motivo: <causa>). Backup: <arquivo>`. Se o arquivo é novo, acrescente-o ao "Mapa" do `MEMORY.md`.

**Versionar** (guia 07, passo 5, seguindo `git.versionar_gerados`; nunca numa branch `teste/*`): um commit só com o que a manutenção mudou (arquivo do agente, `guarda_config.json`, hooks, memória se `project`; no renomear, o nome antigo sai no mesmo commit). Memória `user` com `memoria.git` = `sim`: `bash <hooks>/commit_memoria.sh <nome> user`.

Resumo ao usuário: causa, o que mudou (diff curto), como desfazer.
