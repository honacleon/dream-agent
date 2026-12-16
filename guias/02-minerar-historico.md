# 02 · Minerar o histórico de sessões

O histórico é onde está o que o usuário **realmente** quer: as reclamações, as regras ditas no calor do momento, as mudanças de ideia, os erros que se repetem. É a fonte mais valiosa deste kit.

## Onde está
O Claude Code grava cada sessão em `${CLAUDE_CONFIG_DIR:-~/.claude}/projects/<pasta-codificada>/<id>.jsonl`. A pasta é o caminho de onde a sessão foi aberta, então **cada worktree e cada clone tem a sua pasta**. O script junta tudo do mesmo repositório: checkout principal, worktrees e **outros clones** (mesmo remote ou mesmo commit-raiz), lendo o `cwd` de cada sessão. O resumo lista os clones achados; se algum não for do projeto, rode de novo com `--sem-clones`. Ele também lista sessões de pastas que **não existem mais** (clone apagado, pasta movida): se forem deste projeto, pergunte ao usuário e rode de novo com `--incluir <pasta>`.

> ⚠️ O Claude Code apaga transcrições com mais de 30 dias por padrão (`cleanupPeriodDays`). Se o histórico estiver curto, recomende ao usuário colocar `"cleanupPeriodDays": <mineracao.reter_historico_dias>` no `settings.json` da pasta de configuração desta sessão. **Nunca 0** (zero desliga a gravação das sessões).

## Passo 1: rodar o script
```bash
python3 <kit>/scripts/minerar_sessoes.py --repo . --n <mineracao.sessoes> --lote <mineracao.por_lote> --max-chars <mineracao.corte_mensagem> --saida <pasta de rascunho da sessão>/mineracao
# no Windows pode ser: python <kit>/scripts/minerar_sessoes.py ...
```
Ele gera `resumo.md` e `digest-01.md`, `digest-02.md`… na pasta de `--saida` (sem ela, numa pasta temporária nova; o caminho é impresso). Cada digest tem só: mensagens do usuário (marcadas com sinais como `{reclamacao,regra}`, com data e hora locais), argumentos de comandos `/...`, recusas de ferramenta (com o comentário do usuário, quando houver), erros de ferramentas com o comando que falhou, interrupções e resumos de compactação (`RESUMO`, sem sinais). Mensagens repetidas por sessões retomadas aparecem uma vez só. O texto do assistente é descartado de propósito.

**Privacidade**: os digests têm mensagens do usuário (às vezes com tokens colados). Antes de apagar, copie para a ficha (`templates/ficha.md`) a evidência de **todos** os achados (sessão + data + palavras do usuário; a aprovação vem na entrevista): é dela que a memória é semeada na fase 6. Depois apague a pasta (ao fim da fase 3; criando vários agentes, ao fim da fase 3 do **último**).

Se houver menos sessões que `mineracao.minimo_paralelo`, complemente com `git log` detalhado e pule o passo 2: leia o digest você mesmo.

## Passo 2: análise em paralelo (o "dreaming" inicial)
Dispare o agente **`kit-analista`** (`modelo.leitura` / `esforco.leitura`) **uma vez por digest, em paralelo**, com este prompt (troque `<FOCO>` pelo objetivo do agente que está sendo criado). Se o `kit-analista` não estiver instalado, use um subagente comum passando o modelo de `modelo.leitura`.

```
Leia <caminho do digest>. São sessões reais de Claude Code do projeto <slug>, da mais recente para a mais antiga.
O agente que vamos criar tem este foco: <FOCO>. Priorize o que é relevante para ele, mas não descarte regras gerais do projeto.

Extraia, citando sessão (8 primeiros caracteres do id) e data em cada item:
1. REGRAS ditas pelo usuário (sempre/nunca/não pode/obrigatório). Use as palavras dele.
2. MUDANÇAS: regra ou decisão que substituiu outra. Registre antes → depois e a data.
3. RECLAMAÇÕES e correções ("de novo", "já falei", "errado"): o que o assistente fez de errado e o que o usuário queria.
4. ERROS RECORRENTES de ferramentas/comandos: padrão do erro, causa provável, como foi resolvido (se foi).
5. PREFERÊNCIAS de forma (formato, estilo, idioma, nível de detalhe, fluxo de trabalho).
6. ACERTOS: o que o usuário elogiou ou aprovou e deve ser mantido.
7. EXPERIMENTOS: coisas marcadas como teste/POC. Não são regras.
8. CUSTOS e LIMITES: menções a gasto, dinheiro, tokens, aprovação.
9. AUTONOMIA: onde o usuário mandou o assistente seguir sozinho vs. onde mandou parar e perguntar.
10. O QUE O USUÁRIO QUER SABER: as perguntas que ele repete ("e aí?", "como estamos?", "como foi?", "o que falta?", "quanto falta?", "quanto custou?", "funcionou?", "está completo?", "por quê?", e o que mais soar como pedido de situação), com contagem; os números que ele pede ou confere; e como ele pediu ou corrigiu um report (ordem, tamanho, o que sobrou, o que faltou). As perguntas dele, com as palavras dele.

Regras: não invente; se um item é ambíguo, marque [?]. Conte ocorrências quando o mesmo ponto aparecer em várias sessões.
Saída: Markdown com as 10 seções, itens curtos, no máximo ~80 linhas.
```

## Passo 3: consolidar (você, o orquestrador, em `modelo.julgamento`)
Junte os relatórios e aplique:
- **Recência vence.** Se a mesma regra aparece com versões diferentes, vale a mais recente. A antiga vira histórico (`arquivo/`), não regra.
- **Frequência pesa.** Reclamação que aparece em `memoria.promover_apos`+ sessões é prioridade máxima: vai para o topo do `MEMORY.md` do agente.
- **Experimento não é regra.** Fica em `experimentos.md` com status.
- **Conflito sem data clara → pergunta** na entrevista.
- **O que o usuário quer saber vira o report.** Some as contagens do item 10 entre os digests e escreva um rascunho de relatório: uma seção por pergunta que se repete, na ordem de frequência, com os números que ele mais pede; a forma segue as correções de report que ele fez. Vai para a entrevista (8e) e, aprovado, vira o formato do relatório do projeto e as preferências do agente.
- **Fora do foco** do agente mas é regra geral do projeto? Anote como sugestão para o `regras.md` da pasta comum do projeto (vale para todos os agentes; guia 05) e mencione ao usuário no final. Nunca escreva no `CLAUDE.md`.

Saída desta fase: lista de achados com evidência (sessão + data), já separados em: vigente / substituído / experimento / dúvida. Isso alimenta a hipótese (fase 3) e as perguntas (fase 4), e depois é a semente da memória do agente.
