# delegating-to-local-pi

Une skill [Mistral Vibe](https://mistral.ai/vibe) pour confier du travail à une
**LLM locale** : l'agent [pi](https://omp.sh) servi par [kapitsa](https://github.com/nace-ai/kapitsa)
sur votre Mac (Apple Silicon). Vibe rédige le brief, la LLM locale peut contester
le plan puis réalise, Vibe vérifie et demande des corrections.

> [!NOTE]
> **Rien ne quitte la machine.** Le modèle tourne en local via kapitsa ; aucun
> contenu du dépôt n'est transmis à un service tiers. C'est précisément le cas
> d'usage « local only » / « offline ».

> [!WARNING]
> **Par défaut, pi tourne avec tous ses outils, sans aucune approbation.** pi 1.8
> n'a pas de garde-fou de commandes : il peut lire, modifier ou supprimer des fichiers
> **en dehors du dépôt** et exécuter n'importe quelle commande avec vos droits.
> Un worktree git n'est pas un bac à sable. La skill isole donc chaque tâche dans
> un worktree voisin, et les consignes du brief restent la seule barrière en mode auto.
>
> Pour un mode protégé, écrivez **« restricted pi »** ou **« monitored pi »** dans
> votre demande : l'outil `bash` est alors retiré, la LLM locale ne peut plus rien
> exécuter.

## Les deux modes

| | Auto (défaut) | Protégé (« restricted pi », « monitored pi ») |
|---|---|---|
| Outils de pi | tous (`read`, `edit`, `write`, `bash`) | `read`, `edit`, `write` — `bash` exclu (`--exclude-tools bash`) |
| Barrière | worktree git isolé + brief | idem, plus aucune exécution possible |

Dans les deux cas, Vibe ne fusionne, ne pousse et ne supprime rien sans votre accord.

## Prérequis

- macOS sur Apple Silicon avec assez de mémoire pour le modèle (testé : M4 Pro 48 Go
  avec un modèle de 35 Go).
- [kapitsa](https://github.com/nace-ai/kapitsa) (`brew install nace-ai/tap/kapitsa`) et
  [pi](https://omp.sh) (`npm install -g @earendil-works/pi-coding-agent`) installés.
- Le modèle téléchargé : `kapitsa pull nace-ai/Qwen4-35B-A3B-MLX-4bit` (ou un autre,
  réglable via `PI_LOCAL_MODEL`).
- Un dépôt git avec au moins un commit.

Réglages : `PI_LOCAL_MODEL` (défaut `nace-ai/Qwen4-35B-A3B-MLX-4bit`),
`PI_LOCAL_PORT` (défaut `8001`), `PI_LOCAL_THINKING` (défaut `off` ; `off`, `low`,
`high`, `xhigh` — ce modèle refuse `medium`).

## Installation

```bash
git clone https://github.com/Nosenzor/vibe-from-local-pi.git
mkdir -p ~/.vibe/skills
cp -r vibe-from-local-pi/skills/delegating-to-local-pi ~/.vibe/skills/
```

Ouvrez ensuite une nouvelle session Vibe (ou `/reload`).

## Utilisation

Dans une session ouverte sur votre projet :

```text
Demande à la LLM locale son avis sur ce plan : ...
```

```text
délègue à pi la correction du test qui échoue dans parser.
```

```text
restricted pi : fais le cycle complet sur cette tâche : objectif et critères de réussite.
```

Vibe choisit la voie : one-shot (`pi-prompt.sh`) pour un avis, session longue pilotée
en RPC (`pi-rpc.py`) pour une réalisation. Selon la demande, il joue une partie ou la
totalité du cycle :

1. **Brief** : objectif, contraintes, critères de fin, dans `.pi-exchange/<tâche>/NNN-brief.md`.
2. **Contradiction** : la LLM locale conteste le plan, sans coder (2 échanges au plus).
3. **Réalisation** : par jalons testables, un brief par jalon, session pi reprise par id.
4. **Recette** : Vibe lit le diff, relance les tests et demande des corrections (3 au plus).

Les échanges passent par des fichiers `.pi-exchange/<tâche>/`, exclus de git. pi
travaille dans un worktree voisin, sur une branche `pi/<tâche>` ; si c'est impossible,
dans le worktree de votre session. La LLM locale coche au fil de l'eau une liste
d'étapes (`NNN-todo.md`), et sa réponse se termine par le marqueur `PI-REPLY-END`.

Le serveur kapitsa est lancé en persistant sur le port 8001 par
`scripts/ensure-server.sh` (idempotent) ; les lancements pi s'y connectent.

## Ce qui est établi, et ce qui ne l'est pas

- **Testé de bout en bout sur un Mac** (M4 Pro 48 Go, macOS, kapitsa 0.2.43, pi 1.8.0,
  modèle `nace-ai/Qwen4-35B-A3B-MLX-4bit`) : démarrage du serveur, one-shot
  `kapitsa pi -p`, pilotage RPC (`--mode rpc`, JSONL, fin de tour `agent_settled`),
  reprise de session par `--session-id` avec mémoire confirmée, mode protégé
  `--exclude-tools bash` confirmé par le modèle, recette complète (brief → réalisation
  de `mul()` + test → vérification du diff et des tests par le donneur d'ordre).
- **Pièges documentés et testés** : `KAPITSA_NO_AUTO_UPDATE=1` obligatoire (sinon
  blocage ~300 s), stdin sur `/dev/null`, `--thinking` jamais `medium`, pas de
  frame `ready` en RPC avant le premier prompt.
- **Non testé** : d'autres Macs (mémoire insuffisante pour un 35 Go), d'autres
  modèles (le `--thinking` supporté dépend du chat template de chaque modèle),
  plusieurs lancements pi concurrents sur le même serveur (4 slots), Windows/Linux.
- L'économie de tokens n'a pas été mesurée ; sur une petite tâche, déléguer coûte
  plus que faire seul.

## Contenu du dépôt

| Chemin | Rôle |
|---|---|
| [`skills/delegating-to-local-pi/`](skills/delegating-to-local-pi/SKILL.md) | La skill, ses références et ses scripts |
| `references/kapitsa-pi.md` | Recette de lancement testée et pièges connus |
| `references/templates.md` | Modèles de brief, réponse et liste d'avancement |
| `scripts/` | `ensure-server.sh`, `pi-prompt.sh`, `pi-rpc.py`, `wait-reply.sh`, provider kapitsa |

## Licence

[MIT](LICENSE). Le logiciel est fourni sans garantie, y compris pour ce que la LLM
locale fait sur votre machine en mode auto.
