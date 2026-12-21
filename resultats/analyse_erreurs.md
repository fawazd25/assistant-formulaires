# Analyse d'erreurs du test (77 erreurs)

Les erreurs viennent de `resultats/erreurs_test.csv`, produit par le lancement unique de `evaluer.py --test` le 2026-12-21. Chaque erreur est classée dans la colonne `categorie`. Les numéros ci-dessous suivent l'ordre des lignes du CSV (1 = première erreur). Dans le CSV, `None` et la chaîne vide s'écrivent pareil : une case vide dans `attendu` ou `obtenu` veut dire `null`.

La proposition de classement a été préparée avec l'aide de Claude (Claude Code). J'ai relu les 77 lignes et je n'ai fait aucune correction.

## Catégories

- **valeur inventée** : la valeur n'est pas dans le texte. Je sépare les valeurs *déduites* (un champ à choix rempli sans que le texte dise la valeur, contre la consigne du prompt) et les valeurs *inventées de toutes pièces*.
- **mauvais champ** : la valeur vient du texte, mais elle ne répond pas au champ ou mélange plusieurs champs.
- **format** : la bonne information, dans un format faux.
- **recopie déformée** : le modèle abîme le texte en le recopiant. Le texte qu'il reçoit est correct (`get_text` lit bien les PDF concernés).
- **mauvaise valeur parmi plusieurs** : le texte contient plusieurs valeurs possibles et le modèle prend la mauvaise.
- **manquée ou incomplète** : l'information est dans le texte, mais le modèle ne la donne pas, ou en perd l'essentiel.
- **équivalent** : la valeur diffère de la vérité seulement par le découpage. La règle : une valeur est équivalente si l'information essentielle (ce qui s'est passé, ce qui a été acheté, le système demandé, la raison de la demande) est présente ; sinon elle est incomplète. « Fuite d'eau » garde ce qui s'est passé : équivalent. « Formation à Toronto » perd l'hôtel, donc l'objet de la dépense : incomplète.

## Bilan

| Catégorie | qwen3:4b | llama3.2:3b | Total |
|---|---|---|---|
| valeur inventée, déduite | 5 | 16 | 21 |
| valeur inventée, de toutes pièces | 0 | 14 | 14 |
| équivalent | 13 | 8 | 21 |
| manquée ou incomplète | 0 | 7 | 7 |
| mauvais champ | 6 | 0 | 6 |
| recopie déformée | 0 | 4 | 4 |
| format | 1 | 2 | 3 |
| mauvaise valeur parmi plusieurs | 1 | 0 | 1 |
| **Total** | 26 | 51 | 77 |

La catégorie la plus fréquente est « valeur inventée » (35 erreurs sur 77), et elle vient surtout de llama3.2 (30). llama3.2 remplit les vides : il déduit des champs à choix et, quand la phrase ne contient rien, il invente un document entier. qwen3 n'invente rien de toutes pièces et ne déduit que la catégorie de dépense. La moitié de ses erreurs (13 sur 26) sont des équivalents, donc des écarts de mesure plutôt que des erreurs du modèle.

## Exactitude recalculée sans les équivalents

Ce chiffre vient de ma relecture à la main, pas de la règle de mesure fixée avant le test. Il n'a pas de marge par bootstrap. Le chiffre officiel reste celui de `resultats/test.json`.

| Exactitude par champ | qwen3:4b | llama3.2:3b |
|---|---|---|
| officielle, ensemble (45 documents) | 0,90 (168/187) | 0,89 (167/187) |
| équivalents comptés justes, ensemble | 0,97 (181/187) | 0,94 (175/187) |
| officielle, texte libre seulement | 0,75 (50/67) | 0,72 (48/67) |
| équivalents comptés justes, texte libre | 0,94 (63/67) | 0,84 (56/67) |

Tous les équivalents sont dans des phrases et sur des champs de texte libre ; les champs structurés ne changent pas.

## Détail

**Valeur inventée, déduite (21)** : champs à choix remplis alors que le texte ne dit pas la valeur.
- qwen3 : 20, 21, 22, 24, 26 (`categorie` de rb01, rb04, rb06, rb07, rb08).
- llama3.2 : 44, 45, 48, 49, 51, 52, 57, 58, 60, 63, 64, 66, 67, 72, 75, 77 (`gravite` et `blesses` de in04, in05, in07, in09, f10, f18 ; `categorie` de rb01, rb04, rb06, rb07, rb08, rb09).

**Valeur inventée, de toutes pièces (14)**, llama3.2 seulement :
- rb09, une phrase sans contenu : nom « Jean Dupont », 100 $, une date, un motif et la facture 12345 (68 à 71, 73) ;
- in09, une phrase sans contenu : une date, « Paris » et un accident de la route (54 à 56) ;
- date 2023-01-01 pour in04 (41) ;
- le modèle de format « AAAA-MM-JJ » recopié comme date pour da05 et f17 (31, 32, 76) ;
- montant 0.0 pour rb04 (62) ;
- système « formulaires » pour da09 (37).

**Équivalent (21)** : mots de liaison (« pour préparer l'audit… », « pr verifier… »), « logiciel » ou « systeme » oublié devant un nom, une majuscule (« incendie »), descriptions un peu plus longues ou reformulées (« vol de mon ordinateur portable »), « visite client » pour rb01.
- qwen3 : 5, 6, 7, 8, 10, 11, 13, 14, 15, 16, 17, 19, 23.
- llama3.2 : 33, 34, 36, 38, 47, 50, 53, 59.

**Manquée ou incomplète (7)**, llama3.2 seulement :
- adresses sans la ville (27, 28) ;
- justifications ou description à `null` alors qu'elles sont écrites (30, 35, 40) ;
- motif sans l'objet acheté : « formation à Toronto » sans l'hôtel (61), « cassé pendant une réunion » sans le téléphone (65).

**Mauvais champ (6)**, qwen3 seulement :
- le code postal collé dans l'adresse (1, 2, 3) ;
- la phrase entière recopiée comme justification ou description : da07, et da09 et in09 où il n'y a rien à extraire (9, 12, 18). La valeur vient du texte, elle n'est pas inventée ; le taux d'hallucination la compte déjà, puisque la vérité est `null`.

**Recopie déformée (4)**, llama3.2 seulement : « entrepépô nord », « caféteria », « a èt ébrançé », « Entrepépô de données Nova » (39, 42, 43, 74).

**Format (3)** : « g9a4z3 » pas remis en majuscules avec une espace, chez les deux modèles (4, 29) ; « n/a » au lieu de `null` pour un lieu absent (46).

**Mauvaise valeur parmi plusieurs (1)** : pour rb08, qwen3 prend 58 $ (avant taxes) au lieu de 66,69 $, alors que la phrase dit « c'est le total que je réclame » (25).

## Remarques pour les Limites

- La convention « un champ à choix seulement si le texte dit la valeur » est stricte : pour un humain, « taxi » donne « transport » sans hésiter. Elle était fixée avant le test et le prompt la demandait explicitement, donc ces 21 valeurs restent des valeurs inventées ; mais une autre convention donnerait d'autres chiffres.
- La frontière entre équivalent et incomplète reste un jugement, même avec la règle écrite plus haut.
