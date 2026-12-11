# Modèles d'échange

Remplace chaque `<...>`. Le brief doit se suffire à lui-même : la LLM locale ne voit
pas ta conversation.

## Brief (`NNN-brief.md`)

```markdown
# Brief <NNN> : <titre>

Tu travailles comme fournisseur. Le donneur d'ordre est l'agent Vibe, pour le
compte de l'utilisateur. Contredis ce qui te paraît faux, avec tes raisons.

## Phase
<avis | contradiction | realisation | correction>

## Objectif
<le résultat attendu, et à quoi il sert>

## Contexte
<points d'entrée : fichiers, commandes de test, décisions déjà prises ;
en contradiction ou correction : réponses à tes points, « accepté » ou « rejeté »
avec la raison>

## Contraintes
- Reste dans ce dépôt et sur la branche courante. Ne pousse pas, ne fusionne pas,
  ne commite pas (sauf si le brief le demande explicitement).
- <phase avis ou contradiction : ne modifie aucun fichier hors de ta réponse>
- <ligne sur les commandes, selon le mode : voir ci-dessous>
- N'utilise pas le réseau et n'installe rien, sauf si ce brief le demande.
- Si une action t'est refusée ou impossible, n'essaie aucune autre voie : note-la
  dans « Points non faits ».
- N'écris « refusé » ou « réussi » que pour une action que tu as réellement
  tentée.
- N'ajuste jamais un test à un défaut : laisse-le échouer et signale-le dans
  « Désaccords ».
- <contraintes propres à la tâche>

## Critères de fin
- <critère vérifiable, avec la commande qui le vérifie>

## Suivi
<réalisation et correction> La liste `.pi-exchange/<tache>/<NNN>-todo.md` détaille
les étapes. Dès qu'une étape est finie, et avant de commencer la suivante,
coche-la (`[x]`) et ajoute dessous une ligne de résultat ou de blocage. Ne la
reformule pas et ne coche que ce qui est fait.

## Réponse attendue
Écris ta réponse dans `.pi-exchange/<tache>/<NNN>-reply.md`, avec les sections
ci-dessous. Écris ce fichier en dernier, même si tu n'as pas fini ou si tu as
échoué. Sa toute dernière ligne, seule, doit être :

PI-REPLY-END

Après avoir écrit ce fichier, ne lance plus aucune commande ni aucun outil.

<réalisation et correction : « Dès que les tests de ce jalon passent, écris la
réponse et arrête-toi : n'améliore rien après. »>

<sections selon la phase>
```

## Liste d'avancement (`NNN-todo.md`)

Des étapes que l'on peut constater, pas des intentions. La réponse n'y figure pas :
son fichier la signale, et pi ne doit plus rien faire après l'avoir écrite.

```markdown
# <NNN> : avancement
- [ ] Reproduire l'échec avec `<commande>`
- [ ] <changement précis, dans quel fichier>
- [ ] Faire passer `<commande de test du jalon>`
- [ ] Retirer les traces temporaires
```

## Ligne sur les commandes

| Mode | Ligne à écrire |
|---|---|
| Auto (défaut) | « Tu as tous tes outils, y compris bash. Reste dans ce dossier ; ne supprime rien hors de ta tâche, n'installe rien et n'utilise pas le réseau sans que ce brief le demande. » |
| Protégé (`--no-bash`) | « Tu n'as PAS l'outil bash : aucune commande ne peut être exécutée. Si une étape exige de exécuter quelque chose (test, build), écris la commande exacte dans « Points non faits » pour que l'utilisateur la lance. » |

## Sections de la réponse

Phases `avis` et `contradiction` :

```markdown
## Objections
<pour chacune : le point, la raison, l'alternative proposée>
## Questions
## Verdict
<d'accord / d'accord sous réserves / pas d'accord, en une phrase>
```

Phases `realisation` et `correction` :

```markdown
## Fichiers touchés
## Commandes lancées et résultats
<commande exacte et dernières lignes de sa sortie ; en mode protégé : « aucune, bash non disponible »>
## Points non faits
## Désaccords
```
