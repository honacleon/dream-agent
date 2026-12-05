# 08 · Diagnosticar (e tunar) um agente

> `~/.claude` abaixo = `${CLAUDE_CONFIG_DIR:-~/.claude}` (ver SKILL.md, passo 5).

Para qualquer agente: criado por este kit ou não ("legado"). Primeiro um **diagnóstico só de leitura**, que não muda nada. Depois, se o usuário quiser, o **tunar**: deixa o agente no padrão do kit **sem perder as regras dele**.

> Princípio central: **as regras do agente são do humano.** Regra de negócio é patrimônio: nunca é reescrita, resumida, "melhorada" ou removida sem aprovação explícita, item por item. O kit acrescenta estrutura em volta dela, não mexe nela.

## Parte A: diagnóstico (só leitura)

### A1. Juntar as evidências
1. **O arquivo do agente**: `.claude/agents/<nome>.md` ou `~/.claude/agents/<nome>.md`. Se o nome não foi dito, liste os agentes do projeto e pergunte qual (uma pergunta).
2. **Marca do kit**: a linha `<!-- criar-agente v… -->` no fim do arquivo diz se ele já foi criado/tunado pelo kit e em que versão.
3. **Memória existente**, onde quer que esteja: campo `memory` (pastas `~/.claude/agent-memory/<nome>/`, `.claude/agent-memory/<nome>/`, `.claude/agent-memory-local/<nome>/`), arquivos de notas citados no prompt, `MEMORY.md`, `CLAUDE.md` com regras do agente.
4. **Como ele se saiu de verdade**: rode o minerador com o nome do agente:
   ```bash
   python3 <kit>/scripts/minerar_sessoes.py --repo . --n <mineracao.sessoes> --lote <mineracao.por_lote> \
     --max-chars <mineracao.corte_mensagem> --agente <nome> --saida <pasta de rascunho da sessão>/diagnostico
   ```
   Agente de usuário (em `~/.claude/agents/`): troque `--repo .` por `--todos`, porque ele é chamado em vários projetos.
   O `agente-<nome>.md` lista cada vez que o agente foi chamado: o pedido, o resultado, se deu erro e **a sua primeira mensagem depois**. Essa reação é o melhor termômetro: "de novo?", "errado", "não era isso" contam como falha do agente. (Execuções com `claude --agent <nome>` aparecem nos digests normais, não neste arquivo.) A pasta de saída contém mensagens do usuário: apague-a quando o diagnóstico (ou a tunagem) terminar.
5. **O projeto**: guia 01, versão rápida, para saber se o agente está alinhado com o projeto **atual** (comandos, pastas e stack podem ter mudado depois que ele foi escrito).

Leituras grandes vão para o `kit-analista` (`modelo.leitura`). O veredito fica com você.

### A2. Avaliar (15 itens)
Para cada item: ✅ ok · ⚠️ fraco · ❌ ausente, com **evidência** (linha do arquivo, trecho do histórico) e **impacto** (crítico / importante / melhoria).

| # | Dimensão | O que verificar |
|---|---|---|
| 1 | Frontmatter válido | YAML abre e fecha; campos com nome certo (erro de digitação é ignorado em silêncio pelo Claude Code); `name` igual ao arquivo |
| 2 | Description | Diz **quando** acionar; não compete com outro agente do projeto; "use proactively" só se for para acionar sozinho |
| 3 | Ferramentas | Mínimo necessário; agente só de leitura sem `Edit`/`Write` |
| 4 | Memória persistente | Tem `memory`? O escopo sobrevive a worktrees (`user`)? O nome é único entre projetos (com `user`, dois projetos com agente do mesmo nome dividiriam a memória)? |
| 5 | Protocolo de memória | O prompt manda ler antes e gravar **na hora**? Formato com data e origem? |
| 6 | Anti-repetição | Existe `erros-conhecidos.md` ou equivalente? O agente consulta antes de agir? O histórico mostra o mesmo erro voltando? |
| 7 | Evolução de regras | Regras têm data? Há como substituir regra antiga sem conviver com as duas? Há regras contraditórias no próprio arquivo? |
| 8 | Regra desatualizada | Regras do agente que o histórico ou o código recente contradizem (o usuário mudou de ideia e o agente não sabe) |
| 9 | Modo teste | Distingue "só testar" de mudança definitiva? |
| 10 | Autonomia | Política explícita (faz / avisa / pergunta / nunca)? Tetos de gasto em número? Ciclo de correção de erro com limite de tentativas? |
| 11 | Segurança | Guarda (hook) contra destrutivos, igual à do kit (`guarda.py --autoteste` passa)? Os "nunca" do agente estão no `guarda_config.json` com casos de teste? Segredos protegidos? |
| 12 | Versão e concorrência | Memória em git? Escrita com `Edit` (não `Write` no arquivo inteiro)? Diário por sessão? |
| 13 | Validação | O agente sabe provar que terminou certo (comando de teste, checagem)? |
| 14 | Contexto e tamanho | Prompt acima de `agente.prompt_max_linhas`? `MEMORY.md` acima do limite? Material de consulta no prompt que poderia ir para a memória (as regras ficam no prompt) |
| 15 | Desempenho real | Do `agente-<nome>.md`: nº de chamadas, % com erro, % com reação negativa, reclamações repetidas |

### A3. Relatório
Preencha `templates/relatorio-diagnostico.md` e mostre ao usuário. Termine com o plano proposto em 3 pacotes:
- **Essencial**: o que resolve esquecimento e erro repetido (memória + protocolo + anti-repetição + guarda).
- **Completo**: essencial + autonomia, modo teste, validação, dreaming.
- **Item a item**: o usuário escolhe.

E uma pergunta: "Quer que eu tune o agente agora?" com as opções Completo / Essencial / Item a item / Só o relatório. A recomendada vem primeiro: Completo quando o placar tem ❌ em autonomia, modo teste ou validação; senão Essencial.

No relatório, o número de regras é uma estimativa ("cerca de N"): o inventário exato é o B2.

## Parte B: tunar (aplicar)

### B1. Proteger
1. **Backup** do arquivo atual em `<pasta de memória do agente>/arquivo/versoes-agente/<nome>-<AAAA-MM-DD-HHMMSS>.md` (crie a pasta; se o agente ainda não tem memória, ela é a que o tunar vai criar, conforme `memoria.escopo_padrao`). **Nunca** guarde a cópia dentro de `.claude/agents/`: o Claude Code lê aquela pasta inteira e carregaria a cópia como um segundo agente com o mesmo nome.
2. Se a memória usa git: commit "pré-tunagem <nome>", só da pasta da memória (`git add` + `git commit -m "pré-tunagem <nome>"` só dessa pasta). Memória `project` em branch `teste/*` ou HEAD destacado: não commite; o ponto de restauração é o backup do passo 1 mais uma cópia da pasta da memória na pasta de rascunho.
3. Agente sem memória nenhuma: a pasta nasce agora, no escopo de `memoria.escopo_padrao`; se for `user` e `memoria.git` = `sim`, faça antes o passo 3 do guia 07 (git init e identidade).

### B2. Inventário de regras (a peça que garante que nada se perde)
Liste **todas** as regras, restrições, procedimentos e formatos do agente atual, cada uma com o trecho original e a linha:
```
R01 (l.14) "Nunca alterar a tabela de preços sem aprovação"
R02 (l.22-25) Procedimento de fechamento diário: 1)… 2)… 3)…
```
Esse inventário é a régua do passo B5.

### B3. Resolver conflitos (com o usuário)
Dois tipos de conflito, uma pergunta para cada um:
- **Regras do próprio arquivo que se contradizem** (item 7): "Seu agente diz A (linha N) e também B (linha M). O que vale?" Opções: Vale A · Vale B · Manter as duas e eu explico quando vale cada uma.
- **Regra contradita pelo histórico ou pelo código** (item 8): "Seu agente diz X (linha N). Em <data>, na sessão <id>, você disse Y. O que vale?" Opções: Manter a regra do agente (padrão) · Atualizar para Y · Remover · Deixar as duas e eu explico. Na opção "Atualizar", mostre o **texto novo completo** da regra, para o usuário aprovar a redação.

Também vira pergunta, uma por regra: (a) "nunca… **sem eu pedir**" (ou outra proibição com condição): "Travo na guarda (aí só você roda, com `! <comando>`) ou deixo só como regra escrita?" A guarda não sabe se você pediu: travar bloqueia sempre. (b) Regra do humano sobre commit ("não commitar sem avisar") com `memoria.commit_automatico` = `sim` e memória `project`: "O agente commita a própria memória sozinho no git do projeto. Mantenho (só a pasta da memória), ou desligo esse commit?"
Regras de negócio **só mudam** com resposta explícita. Sem resposta = mantém.

### B4. Reescrever na estrutura do kit
Monte o arquivo novo a partir de `templates/agente.md`:
- Seção **"Regras do negócio (do humano)"**: todas as regras do inventário, **com o texto original**, salvo as que o usuário mandou mudar em B3. Pode reorganizar a ordem e agrupar por tema; não pode parafrasear.
- **Mantenha o `name`.** Trocar o nome perde a memória ligada a ele e quebra o costume do usuário de chamar o agente. Só troque se o item 4 apontou colisão entre projetos e o usuário aprovar; nesse caso renomeie a pasta de memória junto.
- Acrescente só as seções dos pacotes escolhidos (memória, autonomia, modo teste, validação, resumo final). **Memória (com `memory` no frontmatter e `MEMORY.md`) entra em qualquer pacote**, inclusive no "item a item": sem ela o validador não passa. Os "Princípios" entram inteiros; no Essencial, "Autonomia" e "Modo teste" entram na forma do template com os valores da configuração, sem entrevista (o Completo é que pergunta). Memória que o legado já tinha fica no escopo em que está, a menos que o usuário peça para mudar.
- Regras longas: a seção "Regras do negócio" não conta no limite de linhas do prompt. Se passar do limite sozinha, o validador avisa: proponha ao usuário mover parte para `regras.md` (texto original, só com aprovação).
- Frontmatter: entram `memory` e o bloco `hooks` (todo pacote); `model` e `effort` ficam como estavam (se faltarem, os do CONFIG). `description` e `tools` são do humano: se o diagnóstico marcou ⚠️/❌ nos itens 2 ou 3, proponha o texto novo e pergunte antes de trocar.
- Colisão de nome (só importa com `memory: user`): existe `~/.claude/agent-memory/<nome>/` com conteúdo de outro projeto, ou outro projeto do usuário tem um agente com o mesmo `name`. Sem colisão, o nome fica como está, mesmo sem o prefixo do projeto.
- Autonomia: use o que o agente já dizia + a configuração; o que faltar vira pergunta curta (guia 04).
- Hooks conforme a configuração, pelo guia 07 ("Gerar", passos 3 a 5): copie `guarda.py` e `commit_memoria.sh` do kit sem editar, para o lugar que corresponde a **onde o arquivo do agente mora** (agente em `~/.claude/agents/` → `~/.claude/hooks/`, e o validador roda com `--projeto`; agente do projeto → `.claude/hooks/` do projeto), não pelo `agente.local` do CONFIG; cada "nunca" do agente que dá para checar por máquina vira regra no `guarda_config.json`, com um caso que bloqueia e um parecido que passa. Se o agente já tinha um hook próprio, pergunte antes de trocar.
- Marca na última linha, no formato do guia 07 (passo 1, "A marca do kit"): agente legado ganha `<!-- criar-agente v1 | tunado AAAA-MM-DD | pacote: … | não remova: … -->`; se já havia marca, acrescente `tunado … | pacote: …` antes do "não remova".
- Dentro de "Regras do negócio" o usuário pode ter títulos; mantenha-os (o validador delimita a seção pelos títulos do template).

### B5. Teste de não-regressão das regras
Peça ao `kit-analista` para comparar o inventário (B2) com o arquivo novo e responder, regra por regra: **presente igual / presente alterada / ausente**. Toda "alterada" ou "ausente" sem aprovação do usuário em B3 = erro: corrija antes de seguir. Mostre ao usuário o placar com quatro números que somam o total do inventário: "27 regras: 24 iguais · 2 atualizadas a seu pedido · 1 removida a seu pedido · 0 erros".

### B6. Memória
- Se havia memória antiga: **migre** para a estrutura do guia 05 sem perder conteúdo (o que não couber em nenhum arquivo vai para `projeto.md`). Origem de cada item: `migrado`.
- Semeie com o que o diagnóstico achou no histórico do agente: reclamações repetidas → "Nunca esquecer"; erros → `erros-conhecidos.md`.
- Regra atualizada ou removida no B3: o texto antigo vai para `arquivo/regras.md` com "substituída por … em <data>" (ou "removida em <data>"), e a nova fica em `regras.md` com a data e origem `usuário`.
- `decisoes.md`: "[data | kit] Agente tunado (pacote X). Backup em arquivo/versoes-agente/…".
- No `MEMORY.md`, a linha de origem diz "tunagem em <data>" no lugar de "entrevista".

### B6b. Versionar e validar
1. Versione como no guia 07, passo 5 (seguindo `git.versionar_gerados`): agente, hooks, `guarda_config.json` e memória (se `project`) num commit só. Um agente legado normalmente já está no git: se os hooks novos ficarem fora, o validador falha.
2. Rode o validador (guia 07, "Validar") até zerar as falhas. Ele também vale para agente tunado.

### B7. Entregar
Apague a pasta dos digests. Diff resumido (o que entrou, o que mudou a pedido, placar de regras), caminho do backup, como desfazer (copiar o backup de volta), e uma sugestão de tarefa real para testar o agente tunado numa sessão nova.
