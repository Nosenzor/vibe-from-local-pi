# Lancer et piloter pi sur la LLM locale (kapitsa) — recette testée sur ce Mac

Tout ce qui est marqué « testé » a été exécuté sur ce Mac (kapitsa 0.2.43,
pi 1.8.0, macOS, Apple M4 Pro 48 Go) avec le modèle
`nace-ai/Qwen4-35B-A3B-MLX-4bit` (35,35 Go, déjà téléchargé).

## Réglages par défaut

| Réglage | Valeur | Variable d'env |
|---|---|---|
| Modèle | `nace-ai/Qwen4-35B-A3B-MLX-4bit` | `PI_LOCAL_MODEL` |
| Port serveur | `8001` | `PI_LOCAL_PORT` |
| Thinking | `off` (acceptés : `off`, `low`, `high`, `xhigh`) | `PI_LOCAL_THINKING` |
| Serveur | `http://127.0.0.1:8001`, API sous `/v1` | — |

## 1. Le serveur kapitsa (persistant)

Ne démarre pas un serveur par lancement pi : un serveur persistant évite de
recharger 35 Go de poids à chaque fois (chargement ~12 s).

```bash
# idempotent : ne fait rien si http://127.0.0.1:8001/v1/models répond déjà
bash <skill>/scripts/ensure-server.sh

# à la main :
KAPITSA_NO_AUTO_UPDATE=1 nohup kapitsa serve \
  --model nace-ai/Qwen4-35B-A3B-MLX-4bit --port 8001 \
  </dev/null >>~/.cache/kapitsa/logs/serve-8001.log 2>&1 &
# prêt quand : curl -s http://127.0.0.1:8001/v1/models répond (attendre ~15 s)
```

**Pièges testés :**
- `KAPITSA_NO_AUTO_UPDATE=1` est **obligatoire** dans tout appel à `kapitsa` :
  sinon le wrapper bloque jusqu'à 300 s sur un check de mise à jour réseau
  (`KAPITSA_UPDATE_TIMEOUT_S=300`).
- Rediriger stdin depuis `/dev/null` : avec une entrée pipe non TTY, pi lit stdin
  comme du texte de prompt et bloque.
- Sans `--model` en terminal, kapitsa demande le modèle interactivement : toujours
  passer `--model` (ou s'appuyer sur le serveur déjà actif).

## 2. One-shot : `kapitsa pi -p` (testé, répond et quitte)

Depuis le dossier de travail visé (les sessions pi sont rangées **par cwd**) :

```bash
cd <worktree>
KAPITSA_NO_AUTO_UPDATE=1 kapitsa pi --port 8001 --thinking off \
  --session-id pi-<tache>-001 \
  -p "Lis .pi-exchange/<tache>/001-brief.md et suis-le à la lettre." \
  </dev/null
# la réponse s'affiche sur stdout, exit 0 ; la session est persistée
```

Testé avec `--session 01a25b35-78d6-75f5-a2d6-e207ba1b0bb2` (session existante) :
réponse `OK`, exit 0, serveur conservé (`kapitsa pi` réutilise un serveur actif sur
le port, sinon il en démarre un et l'arrête à la sortie).

**Pièges testés :**
- `--thinking` : le chat template de ce modèle n'accepte que `xhigh, high, low, off`.
  Le défaut de pi (`medium`) renvoie un **400** « Unexpected reasoning effort
  medium ». Toujours passer `--thinking off|low|high|xhigh`.
- `--session-id <id>` : réutilise la session de ce cwd avec cet id, la crée sinon
  (fichier `~/.pi/agent/sessions/--<cwd>--/<date>_<id>.jsonl`). `--session <id>`
  reprend une session **existante** par id.
- `kapitsa pi --port 8001` sans serveur actif : démarre un serveur jetable (lent) ;
  préférer `ensure-server.sh` d'abord.

## 3. Session longue pilotée en RPC : `pi --mode rpc` (testé)

Pi 1.8.0 parle JSONL sur stdin/stdout. **Il n'envoie pas de frame `ready` en premier**
(contrairement à la doc omp v2) : envoyer le prompt immédiatement, lire jusqu'à
`agent_settled`.

```bash
kapitsa pi --port 8001 --thinking off --session-id pi-<tache>-001 --mode rpc
# stdin  : {"id":"p1","type":"prompt","message":"..."}
# stdout : {"id":"p1","type":"response","command":"prompt","success":true,...}
#           puis message_start/message_update(text_delta)/message_end/turn_end/agent_end
#           et enfin {"type":"agent_settled"}  ← fin fiable du tour
# fermer stdin → arrêt propre (exit 0)
```

Le driver complet (boucle de lecture, deadlines, écriture du transcript) est
`scripts/pi-rpc.py` — l'utiliser plutôt qu'écrire un client à la main.

**Dialogues** : `{"type":"extension_ui_request","id","method":"select"|"confirm"|"input", ...}`
bloquent le tour tant qu'on ne répond pas :
`{"type":"extension_ui_response","id":"<id>","value":"<option>"}` (select/input),
`{"confirmed":true}` (confirm), ou `{"cancelled":true}` pour refuser. Le driver
répond `cancelled` à tout dialogue et le journalise.

**Attention sécurité (testé)** : pi 1.8.0 n'a **aucune** approbation de commandes —
`rm -rf` s'exécute sans rien demander (mode « yolo »). Il n'existe pas de
`--approval-mode` dans pi 1.8.0. Les seules barrières sont : le worktree isolé, et
en mode protégé `--exclude-tools bash` (plus d'exécution du tout).

## 4. Appel direct à l'API (sans agent pi), pour un simple avis texte

```bash
# OpenAI-compatible :
curl -s http://127.0.0.1:8001/v1/chat/completions -H 'Content-Type: application/json' -d '{
  "model":"nace-ai/Qwen4-35B-A3B-MLX-4bit",
  "messages":[{"role":"user","content":"..."}], "max_tokens":512 }'
# Anthropic-compatible : POST http://127.0.0.1:8001/v1/messages
# (testé : réponse {"content":[{"type":"text","text":"OK"}],...} en ~3 s)
```

Base URL racine pour les clients Anthropic (`http://127.0.0.1:8001`, pas `/v1` ;
`POST /v1/messages` est le endpoint). Ne pas mettre `/v1` dans `KAPITSA_PI_BASE_URL`
quand on lance pi à la main : 404 sinon.

## 5. Lancer pi à la main (sans le wrapper `kapitsa pi`)

Le wrapper ne fait que poser ces variables et charger l'extension
`~/.cache/kapitsa/agents/pi-kapitsa.js` (provider « kapitsa »). Équivalent direct,
testé :

```bash
cd <worktree>
KAPITSA_PI_BASE_URL=http://127.0.0.1:8001 \
KAPITSA_PI_MODEL=nace-ai/Qwen4-35B-A3B-MLX-4bit \
KAPITSA_PI_CONTEXT=861960 \
KAPITSA_API_KEY=local \
pi -e ~/.cache/kapitsa/agents/pi-kapitsa.js \
   --provider kapitsa --model nace-ai/Qwen4-35B-A3B-MLX-4bit \
   --thinking off --session-id <id> -p "..." </dev/null
```

- `KAPITSA_PI_BASE_URL` = **racine** (`http://127.0.0.1:8001`), pas `/v1`.
- `KAPITSA_API_KEY` factice quelconque (`local`) : pi exige une clé pour le
  provider, le serveur sans `--api-key` n'en vérifie aucune.
- `KAPITSA_PI_CONTEXT` = contexte du serveur (lu dans `/v1/models`, champ
  `context_fit` ≈ 861960).

## 6. Divers

- Modèles disponibles : `kapitsa list` (store `~/.cache/kapitsa/models`).
- Journaux serveur : `~/.cache/kapitsa/logs/serve-<port>.log`.
- Engine view (état, requêtes en cours) : `http://127.0.0.1:8001/engine` avec le
  token de `~/.cache/kapitsa/run/default.token`.
- Plusieurs Macs : `kapitsa cluster` liste les kapitsa du réseau local.
