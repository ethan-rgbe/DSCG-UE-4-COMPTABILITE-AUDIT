# LE PRÉCIS — DSCG UE 4 « Comptabilité et audit »

Site statique de révision, programme de l'arrêté du 4 août 2025 (session 2027). Construit par `scripts/build.py` et publié par GitHub Actions : **ne commiter que les sources**, jamais `public/`.

## Ajouter une fiche
Déposer un fichier `content/fiches/<id>.md` :

```
---
id: mon-identifiant
titre: Titre de la fiche
type: notion            # notion | methode | traitement | comparatif | norme | procedure-audit | cas-pratique | synthese
noeuds: ["1.2.c"]       # nœuds de data/programme.json
referentiel: commun     # FR | IFRS | commun
perimetre: programme    # programme | limite | exclu | prerequis
statut: brouillon       # brouillon | a-verifier | valide
alias: ["synonyme"]     # facultatif, alimente la recherche
voir_aussi: ["autre-id"]# facultatif
resume: Une phrase.
---

Corps en Markdown. Blocs : :::regle, :::pedago, :::exemple, :::ecriture, :::comparatif, :::table (fermés par :::).
```

Écriture : `@ légende` puis des lignes `compte | libellé | débit | crédit` (le build refuse une écriture déséquilibrée).
Un renvoi `voir_aussi` vers une fiche absente n'est jamais bloquant ; un nœud inexistant, un type ou un statut inconnu l'est.
