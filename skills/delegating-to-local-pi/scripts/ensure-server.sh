#!/usr/bin/env bash
# Démarre le serveur kapitsa sur le port local s'il ne répond pas déjà.
# Idempotent. Affiche READY quand http://127.0.0.1:<port>/v1/models répond.
# Réglages : PI_LOCAL_MODEL, PI_LOCAL_PORT (défaut 8001).
set -euo pipefail

MODEL="${PI_LOCAL_MODEL:-nace-ai/Qwen4-35B-A3B-MLX-4bit}"
PORT="${PI_LOCAL_PORT:-8001}"
BASE="http://127.0.0.1:${PORT}"

if curl -s -m 2 "$BASE/v1/models" >/dev/null 2>&1; then
  echo "READY serveur déjà actif sur $BASE (modèle servi : $(curl -s -m 2 "$BASE/v1/models" | grep -o '"id":"[^"]*"' | head -1))"
  exit 0
fi

command -v kapitsa >/dev/null 2>&1 || { echo "kapitsa introuvable (brew install nace-ai/tap/kapitsa)" >&2; exit 1; }

LOGDIR="$HOME/.cache/kapitsa/logs"
mkdir -p "$LOGDIR"
LOG="$LOGDIR/serve-${PORT}.log"

# KAPITSA_NO_AUTO_UPDATE=1 : sinon le check de mise à jour réseau bloque jusqu'à 300 s.
KAPITSA_NO_AUTO_UPDATE=1 nohup kapitsa serve --model "$MODEL" --port "$PORT" \
  </dev/null >>"$LOG" 2>&1 &
pid=$!
echo "démarrage de kapitsa serve (pid $pid, modèle $MODEL, port $PORT, log $LOG)"

for _ in $(seq 1 90); do
  if curl -s -m 2 "$BASE/v1/models" >/dev/null 2>&1; then
    echo "READY $BASE sert $(curl -s -m 2 "$BASE/v1/models" | grep -o '"id":"[^"]*"' | head -1)"
    exit 0
  fi
  kill -0 "$pid" 2>/dev/null || { echo "kapitsa serve est mort, voir $LOG" >&2; exit 1; }
  sleep 2
done
echo "TIMEOUT après 180 s, voir $LOG" >&2
exit 1
