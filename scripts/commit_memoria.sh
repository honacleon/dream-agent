#!/usr/bin/env bash
# Commit automático da memória de um agente (hook Stop do agente; o Claude Code roda como SubagentStop).
# Uso: commit_memoria.sh <nome-do-agente> <user|project> [hook] [em-teste] [sem-trava]
#   hook      → chamado pelo hook Stop do agente: lê o JSON do evento (stdin), aplica a trava do diário e grava o marcador
#   sem-trava → (com hook) não exige diário (CONFIG memoria.diario = nao)
#   em-teste → (só project) commita também em branch teste/*, test/*, sandbox/* (CONFIG memoria.commit_em_branch_teste = sim)
#   user    → repo ~/.claude/agent-memory (pasta <nome>/)
#   project → repo do projeto ($CLAUDE_PROJECT_DIR), pasta .claude/agent-memory/<nome>/
# Nunca falha calado: qualquer falha vira o arquivo <pasta da memória>/ERRO_COMMIT (data + erro do git),
# que o agente lê ao começar e reporta. Um commit que dá certo apaga o ERRO_COMMIT.
# Sai sempre com 0, menos num caso: com `hook`, se o agente editou algo e não gravou o diário, sai com 2 uma vez
# (o Claude Code devolve o agente para gravar; na segunda chamada passa).
nome="$1"; escopo="${2:-user}"; em_teste=""; hook=""; sem_trava=""
for a in "${@:3}"; do case "$a" in em-teste) em_teste="em-teste" ;; hook) hook=1 ;; sem-trava) sem_trava="sem-trava" ;; esac; done
# erro de uso: avisa em stderr e sai com 0 (um hook mal escrito não pode derrubar o agente)
case "$nome" in ""|-h|--help) echo "uso: commit_memoria.sh <nome-do-agente> <user|project> [hook] [em-teste] [sem-trava]" >&2; exit 0 ;; esac
case "$escopo" in user|project|local) ;; *) echo "commit_memoria: escopo inválido: '$escopo' (use user ou project). Nada commitado." >&2; exit 0 ;; esac
# Só quando chamado pelo hook (palavra `hook`): lê o JSON do evento e passa pelo memoria.py, que (1) devolve o agente
# uma vez para gravar o diário se ele trabalhou e não gravou (única saída 2 deste script) e (2) grava o marcador
# "até onde eu vi". Rodado à mão (dreaming, validação) não lê o stdin, para não ficar esperando.
if [ -n "$hook" ]; then
  M="$(dirname "$0")/memoria.py"; PY="$(command -v python3 || command -v python)"
  if [ -f "$M" ] && [ -n "$PY" ]; then cat | "$PY" "$M" parar "$nome" "$escopo" $sem_trava; [ $? -eq 2 ] && exit 2; fi
fi
[ "$escopo" = "local" ] && exit 0   # memória local é ignorada pelo git por definição: nada a commitar
if [ "$escopo" = "project" ]; then
  repo="${CLAUDE_PROJECT_DIR:-$(git rev-parse --show-toplevel 2>/dev/null || pwd)}"; spec=".claude/agent-memory/$nome"
else
  repo="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/agent-memory"; spec="$nome"
fi
pasta="$repo/$spec"
if [ ! -d "$pasta" ]; then   # sem pasta não há onde gravar o ERRO_COMMIT: avisa em stderr (aparece em quem rodou à mão)
  echo "commit_memoria: pasta da memória não existe: $pasta (nome do agente ou escopo errado?). Nada commitado." >&2
  exit 0
fi
erro="$pasta/ERRO_COMMIT"
rm -f "$erro"   # o erro antigo sai antes do git add (se for ignorado pelo .gitignore, o add com exclusão falharia); falha nova grava outro
falha() { { date '+%Y-%m-%d %H:%M:%S'; printf '%s\n' "$1"; } > "$erro"; exit 0; }

git -C "$repo" rev-parse --git-dir >/dev/null 2>&1 \
  || falha "$repo não é um repositório git. Rode: git -C \"$repo\" init"
if [ "$escopo" != "project" ] && [ "$(cd "$repo" && pwd -P)" != "$(cd "$(git -C "$repo" rev-parse --show-toplevel)" && pwd -P)" ]; then
  falha "$repo está dentro de outro repositório git ($(git -C "$repo" rev-parse --show-toplevel)). Rode: git -C \"$repo\" init"
fi
git -C "$repo" check-ignore -q -- "$spec/MEMORY.md" \
  && falha "$spec está no .gitignore de $repo: a memória NÃO está sendo versionada. Tire a regra do .gitignore (ou use o escopo local)."
# nada mudou na memória → nada a commitar, e nenhum alarme (mesmo em branch de teste ou HEAD destacado)
[ -z "$(git -C "$repo" status --porcelain --untracked-files=all -- "$spec" 2>/dev/null)" ] && exit 0
if [ -z "$(git -C "$repo" config user.name)" ] || [ -z "$(git -C "$repo" config user.email)" ]; then
  falha "git sem identidade em $repo. Rode: git -C \"$repo\" config user.name \"Seu Nome\" && git -C \"$repo\" config user.email \"voce@exemplo.com\""
fi
if [ "$escopo" = "project" ]; then
  br="$(git -C "$repo" symbolic-ref -q --short HEAD 2>/dev/null)" || br="HEAD"   # vazio/erro = detached
  case "$br" in
    HEAD)
      falha "HEAD destacado (detached): memória NÃO commitada (o commit sumiria ao voltar para uma branch). Volte para a branch de trabalho." ;;
    teste/*|test/*|sandbox/*)
      # memória commitada em branch de teste some quando a branch é apagada: deixa sem commit
      # (arquivos não commitados acompanham a troca de branch) e o agente avisa.
      [ "$em_teste" = "em-teste" ] || falha "branch de teste '$br': memória NÃO commitada de propósito. Commite na branch de trabalho: git add $spec && git commit -m 'memória $nome' -- $spec" ;;
  esac
  if [ -e "$(git -C "$repo" rev-parse --git-path MERGE_HEAD)" ] || [ -d "$(git -C "$repo" rev-parse --git-path rebase-merge)" ] \
     || [ -d "$(git -C "$repo" rev-parse --git-path rebase-apply)" ]; then
    falha "merge/rebase em andamento em $repo: memória não commitada agora (tenta de novo na próxima execução)."
  fi
fi

# Segredo na memória não vai para o git (guia 05): com arquivo de segredo ou token colado numa nota, NADA é commitado e o
# ERRO_COMMIT diz qual arquivo. Só olha o que mudou ou é novo; some o segredo, a memória volta a ser commitada sozinha.
suspeitos=""
while IFS= read -r -d '' f; do
  [ -f "$repo/$f" ] || continue
  case "$(basename "$f")" in
    .env.example|.env.sample|.env.template|.env.dist) ;;
    .env|.env.*|*.env|id_rsa|id_ed25519|id_ecdsa|*.pem|*.key|.netrc|.pgpass|credentials.json|.credentials.json|.git-credentials|.token|secrets.json|secrets.yml|secrets.yaml|secrets.toml)
      suspeitos="$suspeitos"$'\n'"  $f (nome de arquivo de segredo)"; continue ;;
  esac
  if grep -Eq -e '-----BEGIN [A-Z ]*PRIVATE KEY-----' -e 'sk-ant-[A-Za-z0-9_-]{20,}' -e 'sk-[A-Za-z0-9]{32,}' -e 'gh[pousr]_[A-Za-z0-9]{30,}' \
       -e 'github_pat_[A-Za-z0-9_]{30,}' -e 'AKIA[0-9A-Z]{16}' -e 'xox[baprs]-[A-Za-z0-9-]{10,}' -e 'AIza[0-9A-Za-z_-]{35}' -- "$repo/$f" 2>/dev/null; then
    suspeitos="$suspeitos"$'\n'"  $f (parece conter um token ou chave)"
  fi
done < <(git -C "$repo" ls-files -z --others --modified --exclude-standard -- "$spec" 2>/dev/null)
[ -n "$suspeitos" ] && falha "segredo na memória: NADA foi commitado. Tire o arquivo da pasta ou apague o trecho (na memória anota-se ONDE o segredo fica, nunca o valor) e avise o usuário:$suspeitos"

saida="$(git -C "$repo" add -A -- "$spec" 2>&1)" || { git -C "$repo" reset -q -- "$spec" 2>/dev/null; falha "git add falhou: $saida"; }
if git -C "$repo" diff --cached --quiet -- "$spec"; then rm -f "$erro"; exit 0; fi
for tentativa in 1 2 3; do   # outra sessão commitando ao mesmo tempo (index.lock) → espera e tenta de novo
  saida="$(git -C "$repo" commit -q -m "auto: memória $nome" -- "$spec" 2>&1)" && break
  case "$saida" in *index.lock*) sleep 2 ;; *) break ;; esac
done
if ! git -C "$repo" diff --cached --quiet -- "$spec"; then
  git -C "$repo" reset -q -- "$spec" 2>/dev/null   # não deixa a memória "staged" no índice do usuário
  falha "git commit falhou: ${saida:-sem mensagem do git (um hook pre-commit do projeto recusou?)}"
fi
rm -f "$erro"
exit 0
