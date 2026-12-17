#!/usr/bin/env bash
# Commit automático da memória de um agente (hook Stop do agente; o Claude Code roda como SubagentStop).
# Uso: commit_memoria.sh <nome-do-agente> <user|project> [hook] [em-teste] [sem-trava] [sem-revisao] [sem-commit]
#   sem-revisao → (com hook) sem revisor de modelo acima conferindo as checagens (CONFIG revisao.revisor = nao)
#   sem-commit → (com hook) só a trava do diário e o marcador; não commita (CONFIG memoria.git ou memoria.commit_automatico = nao)
#   hook      → chamado pelo hook Stop do agente: lê o JSON do evento (stdin), aplica a trava do diário e grava o marcador
#   sem-trava → (com hook) não exige diário (CONFIG memoria.diario = nao)
#   em-teste → (só project) commita também em branch teste/*, test/*, sandbox/* (CONFIG memoria.commit_em_branch_teste = sim)
#   user    → repo ~/.claude/agent-memory (pasta <nome>/)
#   project → repo do projeto ($CLAUDE_PROJECT_DIR), pasta .claude/agent-memory/<nome>/
# Depois da memória do agente, commita também a pasta comum do projeto dele (<projeto>-comum/: mural, regras, quadro),
# num commit separado ("auto: pasta comum <projeto>"), com as mesmas travas. Um não impede nem desfaz o outro.
# Nunca falha calado: qualquer falha vira o arquivo <pasta da memória>/ERRO_COMMIT (data + erro do git),
# que o agente lê ao começar e reporta (falha da pasta comum também vai para o do agente, dizendo que foi ela).
# Um commit que dá certo apaga o ERRO_COMMIT.
# Sai sempre com 0, menos num caso: com `hook`, se o agente editou algo e não gravou o diário, sai com 2 uma vez
# (o Claude Code devolve o agente para gravar; na segunda chamada passa).
nome="$1"; escopo="${2:-user}"; em_teste=""; hook=""; sem_trava=""; sem_revisao=""; sem_commit=""
for a in "${@:3}"; do case "$a" in em-teste) em_teste="em-teste" ;; hook) hook=1 ;; sem-trava) sem_trava="sem-trava" ;; sem-revisao) sem_revisao="sem-revisao" ;; sem-commit) sem_commit=1 ;; esac; done
# erro de uso: avisa em stderr e sai com 0 (um hook mal escrito não pode derrubar o agente)
case "$nome" in ""|-h|--help) echo "uso: commit_memoria.sh <nome-do-agente> <user|project> [hook] [em-teste] [sem-trava] [sem-commit]" >&2; exit 0 ;; esac
case "$escopo" in user|project|local) ;; *) echo "commit_memoria: escopo inválido: '$escopo' (use user ou project). Nada commitado." >&2; exit 0 ;; esac
# Só quando chamado pelo hook (palavra `hook`): lê o JSON do evento e passa pelo memoria.py, que (1) devolve o agente
# uma vez para gravar o diário se ele trabalhou e não gravou (única saída 2 deste script) e (2) grava o marcador
# "até onde eu vi". Rodado à mão (dreaming, validação) não lê o stdin, para não ficar esperando.
if [ -n "$hook" ]; then
  M="$(dirname "$0")/memoria.py"; PY="$(command -v python3 || command -v python)"
  if [ -f "$M" ] && [ -n "$PY" ]; then cat | "$PY" "$M" parar "$nome" "$escopo" $sem_trava $sem_revisao; [ $? -eq 2 ] && exit 2; fi
fi
[ -n "$sem_commit" ] && exit 0      # o dono desligou o commit: a trava do diário e o marcador (acima) continuam valendo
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
de=""   # prefixo do erro: vazio na memória do agente; na pasta comum, diz que foi ela
# acrescenta (>>): a falha da pasta comum não apaga a da memória do agente, gravada na mesma execução
falha() { { date '+%Y-%m-%d %H:%M:%S'; printf '%s\n' "$de$1"; } >> "$erro"; exit 0; }

git -C "$repo" rev-parse --git-dir >/dev/null 2>&1 \
  || falha "$repo não é um repositório git. Rode: git -C \"$repo\" init"
if [ "$escopo" != "project" ] && [ "$(cd "$repo" && pwd -P)" != "$(cd "$(git -C "$repo" rev-parse --show-toplevel)" && pwd -P)" ]; then
  falha "$repo está dentro de outro repositório git ($(git -C "$repo" rev-parse --show-toplevel)). Rode: git -C \"$repo\" init"
fi

# Da pasta comum fica de fora o que é volátil ou não é dado: a página gerada a cada escrita do quadro, travas, temporários,
# rascunho do dreaming, a chave da página e a pasta do painel. Vai para a lista de ignorados LOCAL do repositório
# (.git/info/exclude): não mexe no .gitignore de ninguém, o `git status` fica limpo, e não depende de pathspec de exclusão
# (que faz o `git add` falhar quando o caminho excluído existe e também está num .gitignore).
no_git() { local x; x="$(git -C "$repo" rev-parse --git-path "$1" 2>/dev/null)" || return 1; case "$x" in /*) printf '%s' "$x" ;; *) printf '%s' "$repo/$x" ;; esac; }
volateis() {
  local ex p; ex="$(no_git info/exclude)" || return 0
  mkdir -p "$(dirname "$ex")" 2>/dev/null
  for p in '**/*-comum/quadro/quadro.html' '**/*-comum/quadro/.token' '**/*-comum/.dreaming.lock' '**/*-comum/.rascunho/' \
           '**/*-comum/painel/' '**/*-comum/ERRO_COMMIT' '**/*-comum/quadro/.exec-*.lock/' '**/*-comum/**/.tmp-*'; do
    grep -qxF -- "$p" "$ex" 2>/dev/null || printf '%s\n' "$p" >> "$ex"
  done
}
# O que foi versionado antes desta regra sai do git (o arquivo continua no disco). Tirar só do índice não basta: o
# `git commit -- <pasta>` relê o disco e põe o arquivo de volta (medido). Por isso a remoção vira um commit próprio, montado
# num índice temporário: nada do que o dono tenha preparado para commit entra junto.
desrastreia() {
  local v=("$1/quadro/quadro.html" "$1/quadro/.token" "$1/.dreaming.lock" "$1/.rascunho" "$1/painel" "$1/ERRO_COMMIT") idx arv novo
  [ -n "$(git -C "$repo" ls-tree -r --name-only HEAD -- "${v[@]}" 2>/dev/null)" ] || return 0
  idx="$(no_git index.volateis)" || return 0
  if GIT_INDEX_FILE="$idx" git -C "$repo" read-tree HEAD 2>/dev/null \
     && GIT_INDEX_FILE="$idx" git -C "$repo" rm -q -r --cached --ignore-unmatch -- "${v[@]}" >/dev/null 2>&1 \
     && arv="$(GIT_INDEX_FILE="$idx" git -C "$repo" write-tree 2>/dev/null)" \
     && novo="$(git -C "$repo" commit-tree "$arv" -p HEAD -m "auto: tira do git os arquivos voláteis de $1" 2>/dev/null)" \
     && git -C "$repo" update-ref HEAD "$novo" 2>/dev/null; then
    git -C "$repo" rm -q -r -f --cached --ignore-unmatch -- "${v[@]}" >/dev/null 2>&1   # -f: o arquivo mudou no disco desde o commit antigo
  fi
  rm -f "$idx"
}
# Commita uma pasta ($spec) com a mensagem $msg. Roda num subshell: `falha` e os `exit 0` encerram só esta pasta.
commita() {
ps=("$spec")
git -C "$repo" check-ignore -q -- "$spec/$sonda" \
  && falha "$spec está no .gitignore de $repo: a memória NÃO está sendo versionada. Tire a regra do .gitignore (ou use o escopo local)."
# nada mudou na memória → nada a commitar, e nenhum alarme (mesmo em branch de teste ou HEAD destacado)
[ -z "$(git -C "$repo" status --porcelain --untracked-files=all -- "${ps[@]}" 2>/dev/null)" ] && exit 0
# identidade: pergunta ao próprio git (config, GIT_AUTHOR_*/GIT_COMMITTER_*, ou a que ele deduz da máquina); só acusa se o commit falharia
if ! git -C "$repo" var GIT_AUTHOR_IDENT >/dev/null 2>&1 || ! git -C "$repo" var GIT_COMMITTER_IDENT >/dev/null 2>&1; then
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
  # caminho absoluto: o `--git-path` vem relativo ao repositório, e o hook pode ser chamado de outra pasta
  if [ -e "$(no_git MERGE_HEAD)" ] || [ -d "$(no_git rebase-merge)" ] || [ -d "$(no_git rebase-apply)" ]; then
    falha "merge/rebase em andamento em $repo: memória não commitada agora (tenta de novo na próxima execução)."
  fi
fi

# Segredo na memória não vai para o git (guia 05): com arquivo de segredo ou token colado numa nota, NADA é commitado e o
# ERRO_COMMIT diz qual arquivo. O conteúdo só é olhado no que mudou ou é novo; o nome, também no que já está versionado.
# Some o segredo, a memória volta a ser commitada sozinha.
nome_de_segredo() {
  case "$(basename "$1" | tr '[:upper:]' '[:lower:]')" in   # sem diferenciar maiúsculas: `.ENV` é o mesmo arquivo em macOS e Windows
    .env.example|.env.sample|.env.template|.env.dist|.env.md|.env.txt) return 1 ;;
    .env.*.example|.env.*.sample|.env.*.template|.env.*.dist) return 1 ;;   # exemplo por ambiente (.env.local.example), como na guarda.py
    cert.pem|ca.pem|chain.pem|fullchain.pem|pub*.pem|public*.pem) return 1 ;;   # certificado público (a guarda.py também libera); chave privada dentro cai no conteúdo
    .env|.env.*|*.env|id_rsa|id_ed25519|id_ecdsa|*.pem|*.key|.netrc|.pgpass|credentials.json|.credentials.json|.git-credentials|.token|secrets.json|secrets.yml|secrets.yaml|secrets.toml) return 0 ;;
    secret.json|secret.yml|secret.yaml|secret.toml|.pypirc|service-account*.json|kubeconfig|*.p12|*.pfx|*.jks|*.tfvars) return 0 ;;
  esac
  case "/$1" in */.aws/credentials|*/.kube/config|*/.docker/config.json|*/gh/hosts.yml) return 0 ;; esac   # os que a guarda.py reconhece pelo caminho
  return 1
}
case "$spec" in *-comum) desrastreia "$spec" ;; esac   # antes da trava de segredo: a chave da página (quadro/.token) já versionada sai sozinha
suspeitos=""
while IFS= read -r -d '' f; do   # commitado antes da trava existir: sem isto passaria calado para sempre
  [ -f "$repo/$f" ] && nome_de_segredo "$f" \
    && suspeitos="$suspeitos"$'\n'"  $f (arquivo de segredo que JÁ está no histórico do git. Rode: git -C \"$repo\" rm --cached \"$f\", tire o arquivo da pasta e troque o segredo, que continua nos commits antigos)"
done < <(git -C "$repo" ls-files -z -- "${ps[@]}" 2>/dev/null)
while IFS= read -r -d '' f; do
  [ -f "$repo/$f" ] || continue
  if nome_de_segredo "$f"; then
    case "$suspeitos" in *"  $f ("*) ;; *) suspeitos="$suspeitos"$'\n'"  $f (nome de arquivo de segredo)" ;; esac
    continue
  fi
  # além dos tokens de formato conhecido, o que o minerar_sessoes.py remove: JWT, Bearer, URL com usuário e senha
  # (Google OAuth, Stripe, SendGrid, npm, GitLab, Authorization: Basic, Token <40 hex>.) Na URL, senha que é palavra de
  # exemplo (postgres://user:senha@host/db) não conta; marcador (<…>, ${…}, $VAR, ***) já fica de fora pelo primeiro caractere.
  # `sk-`, `hf_`, Twilio e Discord só no começo de palavra (task-<id> não é chave); o token do Slack precisa de um número
  # (xoxb-token-aqui é exemplo). Hugging Face, webhook do Slack, AccountKey do Azure, Twilio (SK/AC + 32 hex) e bot do Discord.
  if grep -Eq -e '-----BEGIN [A-Z ]*PRIVATE KEY( BLOCK)?-----' -e 'sk-ant-[A-Za-z0-9_-]{20,}' -e '(^|[^A-Za-z0-9_-])sk-[A-Za-z0-9]{32,}' -e '(^|[^A-Za-z0-9_-])sk-(proj|svcacct|admin)-[A-Za-z0-9_-]{20,}' -e 'gh[pousr]_[A-Za-z0-9]{30,}' \
       -e 'github_pat_[A-Za-z0-9_]{30,}' -e 'AKIA[0-9A-Z]{16}' -e 'xox[baprs]-[A-Za-z-]*[0-9][A-Za-z0-9-]{8,}' -e 'AIza[0-9A-Za-z_-]{35}' \
       -e 'eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,}' -e '[Bb]earer +[A-Za-z0-9._~+/-]{16,}' \
       -e 'ya29\.[A-Za-z0-9_-]{20,}' -e '[sr]k_live_[A-Za-z0-9]{10,}' -e 'SG\.[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,}' \
       -e 'npm_[A-Za-z0-9]{36}' -e 'glpat-[A-Za-z0-9_-]{20,}' -e '[Tt]oken +[0-9a-fA-F]{40}' \
       -e '[Aa]uthorization[^[:alnum:]]{1,6}[Bb]asic +[A-Za-z0-9+/=]{16,}' \
       -e '(^|[^A-Za-z0-9_])hf_[A-Za-z0-9]{30,}' -e 'hooks\.slack\.com/services/T[A-Za-z0-9]+/B[A-Za-z0-9]+/[A-Za-z0-9]{16,}' \
       -e 'AccountKey=[A-Za-z0-9+/]{40,}' -e '(^|[^A-Za-z0-9])(SK|AC)[0-9a-f]{32}([^A-Za-z0-9]|$)' \
       -e '(^|[^A-Za-z0-9_.-])[MNO][A-Za-z0-9_-]{23,25}\.[A-Za-z0-9_-]{6}\.[A-Za-z0-9_-]{27,}' -- "$repo/$f" 2>/dev/null \
     || grep -Eo -e '://[^[:space:]/:@]*:[^][:space:]/@$<{*[][^[:space:]/@]*@' -- "$repo/$f" 2>/dev/null \
       | grep -Eivq ':(senha|password|passwd|pass|pwd|secret|segredo|x{3,}|changeme|example|exemplo)@$'; then
    suspeitos="$suspeitos"$'\n'"  $f (parece conter um token ou chave)"
  # shortcut: `senha=valor`, `senha: valor`, `senha = "valor"`, `senha do banco: valor` só contam com valor colado (sem espaço) de 6+
  # caracteres que misture letra e número; assim "a senha fica no cofre", "senha: veja o cofre", `password: str`, max_tokens=4096 e
  # api_key=settings.API_KEY passam, e senha só de letras também passa. `pwd` e `pass` só como palavra inteira (db_pass=, não bypass=).
  # Valor que é caminho em minúsculas com número só no fim de cada pedaço (secret_ref: vault/kv/app1) é referência, não senha.
  # Sem sinal (`the password is X`, `senha X`) o valor precisa de 8+. Se vazar uma fora disso, apertar aqui.
  # Palavra que só começa igual (secretaria=, tokenizer:) não é a palavra-chave.
  elif grep -Eio "((senha|password|passwd|token|secret|segredo|api[_-]?key|access[_-]?key)[a-z0-9_.-]*|(^|[^a-z0-9])(pwd|pass)([_.-][a-z0-9_.-]*)?)( +[^[:space:]=:]+){0,3}[\"'*\`]*[[:space:]]*[=:][[:space:]]*[\"'\`]?[^][:space:]\"',;\$<{[][^[:space:]\"',;]{5,}" -- "$repo/$f" 2>/dev/null \
       | grep -Ev "^[^=:]*[=:][[:space:]]*[\"'\`]?/?[a-z_.-]+[0-9]*(/[a-z_.-]+[0-9]*)+/?[\"'\`.)]*\$" \
       | grep -Eiv '^(secret[aá]ri|tokeniz)' \
       | grep -E '[=:].*[0-9]' | grep -Eq '[=:].*[A-Za-z]' \
     || grep -Eio "(senha|password|passwd)( +(is|é|eh))? +[\"'\`]?[a-z0-9!@#%^&*+._-]{8,}" -- "$repo/$f" 2>/dev/null \
       | grep -E '[0-9][^[:space:]]*$' | grep -Eq '[A-Za-z][^[:space:]]*$'; then
    suspeitos="$suspeitos"$'\n'"  $f (parece conter uma senha ou chave com valor)"
  fi
done < <(git -C "$repo" ls-files -z --others --modified --exclude-standard -- "${ps[@]}" 2>/dev/null)
[ -n "$suspeitos" ] && falha "segredo na memória: NADA foi commitado. Tire o arquivo da pasta ou apague o trecho (na memória anota-se ONDE o segredo fica, nunca o valor) e avise o usuário:$suspeitos"

saida="$(git -C "$repo" add -A -- "${ps[@]}" 2>&1)" || { git -C "$repo" reset -q -- "$spec" 2>/dev/null; falha "git add falhou: $saida"; }
if git -C "$repo" diff --cached --quiet -- "${ps[@]}"; then [ -n "$de" ] || rm -f "$erro"; exit 0; fi
for tentativa in 1 2 3; do   # outra sessão commitando ao mesmo tempo (index.lock) → espera e tenta de novo
  saida="$(git -C "$repo" commit -q -m "$msg" -- "${ps[@]}" 2>&1)" && break
  case "$saida" in *index.lock*) sleep 2 ;; *) break ;; esac
done
if ! git -C "$repo" diff --cached --quiet -- "${ps[@]}"; then
  git -C "$repo" reset -q -- "$spec" 2>/dev/null   # não deixa a memória "staged" no índice do usuário
  falha "git commit falhou: ${saida:-sem mensagem do git (um hook pre-commit do projeto recusou?)}"
fi
[ -n "$de" ] || rm -f "$erro"
exit 0
}

msg="auto: memória $nome"; sonda="MEMORY.md"
case "$nome" in *-comum) volateis "$spec" ;; esac   # o snapshot do dreaming chama com a própria pasta comum
( commita )
case "$nome" in *-comum) exit 0 ;; esac

# Pasta comum do projeto: o agente é <projeto>-<função> e o projeto pode ter hífen; entre as pastas <X>-comum ao lado,
# vale a de maior X em que o nome do agente começa por "<X>-" (a mesma conta de `agentes` no memoria.py). Sem nenhuma, nada.
proj=""
for d in "$(dirname "$pasta")"/*-comum; do
  [ -d "$d" ] || continue
  x="$(basename "$d")"; x="${x%-comum}"
  case "$nome" in "$x"-*) [ ${#x} -gt ${#proj} ] && proj="$x" ;; esac
done
[ -n "$proj" ] || exit 0
spec="${spec%"$nome"}$proj-comum"; msg="auto: pasta comum $proj"; sonda="mural.md"; volateis "$spec"
de="pasta comum $spec (a memória do agente não foi afetada): "
( commita )
exit 0
