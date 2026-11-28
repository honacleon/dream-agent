# 06 · Dreaming (consolidação periódica)

Na sessão, o agente grava memória de forma local e incremental. Com o tempo isso acumula duplicatas, contradições e coisas obsoletas, e o agente, focado na tarefa, não tem distância para enxergar padrões entre sessões. O dreaming é o "diretor da escola": olha tudo de cima, de tempos em tempos, e reorganiza o currículo.

Versão oficial via API: Dreams do Claude Managed Agents (https://platform.claude.com/docs/pt-BR/managed-agents/dreams). Aqui fazemos o equivalente local, com arquivos.

## Quando rodar
- Quando o usuário pedir ("rode o dreaming do agente X", "consolide a memória").
- Quando o próprio agente sugerir: ele sugere no resumo final se a última consolidação tem mais de `dreaming.sugerir_apos_dias` dias **ou** se `diario/` tem `dreaming.sugerir_apos_diarios`+ arquivos novos desde então.
- Frequência combinada na entrevista.

## Entradas
1. A memória atual do agente (`<pasta da memória>`, ver guia 05; sem `arquivo/`).
2. Os arquivos de `diario/` desde a última consolidação.
3. As sessões do projeto desde a última consolidação: `minerar_sessoes.py --desde <data da última consolidação> --n <dreaming.max_sessoes> --lote <mineracao.por_lote> --max-chars <mineracao.corte_mensagem> --saida <rascunho>` (pega worktrees e clones; sem data registrada, use `--desde nunca`). Se não houver sessão nova com mensagens, o script avisa e sai: consolide só com o `diario/`.

## Passos
1. **Snapshot** (ponto de restauração): `bash <hooks>/commit_memoria.sh <agente> <escopo>` (commita só a pasta do agente). Confira que não ficou `ERRO_COMMIT`; se ficou, resolva antes de mexer na memória. Duas exceções: (a) `memoria.git` = `nao`: não há commit; o snapshot é uma cópia da pasta da memória na pasta de rascunho da sessão, e o passo 6 termina sem commit; (b) escopo `project` em HEAD destacado, ou em branch `teste/*` com `memoria.commit_em_branch_teste` = `nao`: o commit é recusado de propósito; peça ao usuário para voltar à branch de trabalho antes do dreaming.
2. **Minerar** as sessões novas (guia 02, passo 1).
3. **Analisar** (abaixo de `mineracao.minimo_paralelo` sessões, leia você mesmo; senão, em paralelo): o `kit-analista` (`modelo.leitura`), um por digest, com o prompt do guia 02, acrescentando:
   > "Compare com a memória atual em <pasta>. Aponte: (a) o que é novo, (b) o que contradiz a memória e qual é mais recente, (c) erros que se repetiram apesar de já estarem em erros-conhecidos.md (sinal de que a entrada está fraca ou mal posicionada), (d) itens da memória que nunca foram relevantes nessas sessões."
4. **Propor** (você, orquestrador, em `modelo.julgamento`: é a parte que exige mais julgamento), em 4 grupos:
   - **Mesclar**: duplicatas viram uma entrada.
   - **Substituir**: regra antiga → `arquivo/`, nova entra com data.
   - **Promover**: erro/regra que se repetiu sobe para o "Nunca esquecer" do `MEMORY.md`; erro que se repetiu **mesmo já registrado** precisa de entrada reescrita, mais explícita.
   - **Podar**: itens sem uso e sem valor provável → `arquivo/`. Diários já consolidados → `arquivo/diario/`.
5. **Aprovar**:
   - Aplica direto (🟢): o que estiver em `dreaming.aplicar_sozinho` (padrão: mesclar duplicatas, incrementar contadores, mover diários consolidados, atualizar "Estado atual") e a data da consolidação.
   - Pede aprovação (🟠), numa pergunta só com a lista: regras novas, substituições de regra, poda de regras, qualquer mudança de autonomia (essa última é sempre **proposta para o humano editar** o arquivo do agente).
6. **Aplicar e registrar**: `MEMORY.md` dentro do limite, "Última consolidação: <data>", e commit só da pasta do agente: `git -C <repo da memória> add -- <pasta> && git -C <repo da memória> commit -m "dreaming <agente> <data>: +N ~M -K" -- <pasta>` (N = itens novos, M = alterados/mesclados, K = movidos para `arquivo/`). Agente `usuario`: minere todos os projetos onde ele trabalhou (`--repo A --repo B`, a lista está em `projetos/` da memória). Se uma preferência nova contradiz o texto do prompt do agente, **proponha** ao usuário a edição do `.md` do agente (o dreaming não edita o agente).
7. **Relatório curto** ao usuário: o que mudou, o que precisa de decisão dele, sugestões para o `CLAUDE.md` do projeto.

## Direcionamento
O usuário pode dar foco ("foque nos erros de deploy", "ignore o módulo legado"). Isso entra no prompt dos subagentes do passo 3, como as `instructions` do dream oficial: orienta o que ler com atenção e o que descartar.

## Custo
Proporcional ao número de sessões. O teto é `dreaming.max_sessoes`. O retorno vem em menos tentativa e erro nas sessões seguintes.
