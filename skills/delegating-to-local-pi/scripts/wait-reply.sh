#!/usr/bin/env bash
# Attend qu'un fichier réponse se termine par le marqueur PI-REPLY-END.
# usage: wait-reply.sh <fichier-reply> <timeout_secondes> [intervalle_s]
# affiche READY ou TIMEOUT, exit 0 si READY.
set -euo pipefail

file=$1
timeout_s=${2:-90}
poll=${3:-2}

[ -n "$file" ] || { echo "usage: wait-reply.sh <fichier> <timeout_s> [intervalle]" >&2; exit 2; }
[[ $timeout_s =~ ^[0-9]+$ ]] || { echo "timeout en secondes : $timeout_s" >&2; exit 2; }

deadline=$(( $(date +%s) + timeout_s ))
while :; do
  if [ -f "$file" ]; then
    last=$(grep -v '^[[:space:]]*$' "$file" | tail -n 1 | tr -d '\r')
    if [ "$last" = "PI-REPLY-END" ]; then
      echo "READY"
      exit 0
    fi
  fi
  [ "$(date +%s)" -lt "$deadline" ] || { echo "TIMEOUT"; exit 1; }
  sleep "$poll"
done
