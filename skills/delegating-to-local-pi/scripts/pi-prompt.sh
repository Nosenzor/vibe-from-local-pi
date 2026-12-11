#!/usr/bin/env bash
# Lance pi (via kapitsa) en one-shot sur un brief, depuis le worktree.
# usage: pi-prompt.sh <worktree> <tache> <NNN> [--session <id>] [--no-bash] [--thinking <niveau>] [--timeout <s>]
# Codes : 0 réponse complète (READY), 1 autre résultat, 2 lancement refusé.
#
# Le brief doit exister : <worktree>/.pi-exchange/<tache>/<NNN>-brief.md
# La réponse attendue : <worktree>/.pi-exchange/<tache>/<NNN>-reply.md (marqueur PI-REPLY-END)
# Journal de la sortie : <worktree>/.pi-exchange/<tache>/<NNN>-run.log
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
skill="$(dirname "$here")"

stop() { echo "pi-prompt: $*" >&2; exit 2; }
usage() { stop "usage: pi-prompt.sh <worktree> <tache> <NNN> [--session <id>] [--no-bash] [--thinking <niveau>] [--timeout <s>]"; }

[ $# -ge 3 ] || usage
wt=$1 task=$2 num=$3
shift 3
session= nobash=0 thinking="${PI_LOCAL_THINKING:-off}" limit="${PI_LOCAL_TIMEOUT:-3600}"
while [ $# -gt 0 ]; do
  case $1 in
    --session)   [ $# -ge 2 ] || usage; session=$2; shift 2 ;;
    --no-bash)   nobash=1; shift ;;
    --thinking)  [ $# -ge 2 ] || usage; thinking=$2; shift 2 ;;
    --timeout)   [ $# -ge 2 ] || usage; limit=$2; shift 2 ;;
    *) usage ;;
  esac
done

[[ $task =~ ^[A-Za-z0-9][A-Za-z0-9._-]*$ ]] || stop "nom de tâche invalide : $task"
[[ $num =~ ^[0-9]{3}$ ]] || stop "numéro attendu sur trois chiffres : $num"
[[ $limit =~ ^[1-9][0-9]{0,5}$ ]] || stop "timeout en secondes : $limit"
case $thinking in off|low|high|xhigh) ;; *) stop "thinking : off|low|high|xhigh (ce modèle refuse medium) : $thinking" ;; esac

[ -d "$wt" ] || stop "worktree introuvable : $wt"
exchange="$wt/.pi-exchange/$task"
brief="$exchange/$num-brief.md"
reply="$exchange/$num-reply.md"
[ -f "$brief" ] || stop "brief introuvable : $brief"
[ ! -e "$reply" ] || stop "réponse déjà présente, prends le numéro suivant : $reply"
[ -z "$session" ] && session="pi-${task}-${num}"

# Serveur kapitsa persistant (sinon kapitsa pi en démarre un jetable à chaque fois).
bash "$skill/scripts/ensure-server.sh" >/dev/null

port="${PI_LOCAL_PORT:-8001}"
args=(--port "$port" --thinking "$thinking" --session-id "$session")
[ "$nobash" -eq 1 ] && args+=(--exclude-tools bash)

runlog="$exchange/$num-run.log"
prompt="Lis .pi-exchange/${task}/${num}-brief.md et suis-le à la lettre."

# KAPITSA_NO_AUTO_UPDATE=1 (sinon blocage ~300 s sur le check de mise à jour) et
# stdin </dev/null (sinon pi lit stdin comme un prompt et bloque).
cd "$wt"
set +e
KAPITSA_NO_AUTO_UPDATE=1 timeout "$limit" kapitsa pi "${args[@]}" -p "$prompt" \
  </dev/null >"$runlog" 2>&1
rc=$?
set -e

if bash "$here/wait-reply.sh" "$reply" 1 1 >/dev/null 2>&1; then state=READY
elif [ -f "$reply" ]; then state=INCOMPLET
else state=ABSENT
fi

mode=auto; [ "$nobash" -eq 1 ] && mode=protege
todo="$exchange/$num-todo.md"
progress=
if [ -f "$todo" ]; then
  items=$(grep -E '^[[:space:]]*[-*] \[[ xX]\] ' "$todo" || true)
  if [ -n "$items" ]; then
    progress="$(grep -cE '^[[:space:]]*[-*] \[[xX]\] ' <<<"$items")/$(grep -c . <<<"$items")"
  fi
fi

echo "MODE: $mode"
echo "ETAT: $state"
[ -z "$progress" ] || echo "AVANCEMENT: $progress"
echo "ISSUE: code $rc"
echo "SESSION: $session"
echo "JOURNAL: $runlog"
[ "$state" = READY ] && exit 0
exit 1
