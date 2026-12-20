# Journal du projet

## Section 1.1 : Ce que fait un modèle de langage

**Question :** explique en trois phrases pourquoi un modèle peut inventer un code postal.

Un modèle génère le jeton le plus probable à partir du texte précédent, sans consulter aucune base d'adresses. Quand le code postal est absent du texte, la suite la plus probable d'un formulaire rempli reste une valeur plausible, donc le modèle comble le vide : c'est une hallucination. Le piège, c'est que le code inventé a souvent le bon format, et une règle qui vérifie le format ne le détecte pas.

## Section 1.4 : Évaluer honnêtement

**Question :** explique pourquoi deux modèles à 0,80 et 0,85 sur 20 documents ne prouvent pas que le second est meilleur.

Sur seulement 20 documents, un écart de 0,05 (0,80 contre 0,85) correspond à la réussite d'un seul document supplémentaire. Or, nos 20 documents ne sont qu'un échantillon parmi tous les documents possibles : avec 20 autres exemples tout aussi valables, les scores fluctueraient naturellement. Pour un score de 0,80 sur 20 documents, l'écart-type du nombre de réussites vaut √(20 × 0,8 × 0,2) ≈ 1,8 document : le bruit dû à l'échantillonnage est donc plus grand que l'écart observé (le signal). Avec une marge d'erreur aussi large (un score de 0,80 sur 20 cas couvre en réalité une plage d'environ 0,60 à 0,95), les intervalles de performance des deux modèles se chevauchent largement, ce qui rend impossible de les départager. Le bootstrap permet de mesurer cette incertitude ; seul un jeu de test plus grand la réduirait.

## Séance 1 : le partage réglage / test

**Question :** pourquoi fixer le partage avant de voir un seul résultat ?

Le partage des données n'aide pas le modèle à mieux classer : il sert à mesurer honnêtement ses performances. Les phrases de réglage sont des exercices d'entraînement, sur lesquels on peut ajuster le prompt autant qu'on veut. Les phrases de test sont l'examen final. On ne les regarde qu'une fois, à la fin, pour savoir comment le prompt se comporte sur des phrases qui n'ont pas servi à le régler. Il faut donc fixer le partage et le commiter avant d'obtenir le moindre résultat. Si on voyait les prédictions avant de diviser les données, on risquerait, même sans le vouloir, de mettre les cas difficiles en réglage et les cas réussis en test. Le score final serait gonflé et la mesure faussée, ce qui est une forme de fuite de données. Le commit de `split.json`, antérieur à tout résultat, sert de preuve : n'importe qui peut vérifier dans l'historique Git que le partage n'a pas bougé après coup.


## Séance 2 : choisir le formulaire (réglage, 10 phrases)

Mesuré avec `mesurer_choix.py` (température 0, latence médiane après un appel de chauffe).

| Modèle | Exactitude | Latence médiane |
|---|---|---|
| qwen3:4b, `think=False` | 9/10 | 0,47 s |
| qwen3:4b, `think=True` | 9/10 | 8,05 s |
| llama3.2:3b | 9/10 | 0,35 s |

Avec Qwen3, la réflexion multiplie la latence par environ 17 sans gagner une seule phrase sur le réglage. Les trois configurations ratent la même phrase, au04 (« Je déménage et j'ai payé le camion moi-même… ») : elles répondent `changement_adresse` avec une confiance proche de 1, alors que la phrase touche deux formulaires.

**Exercice : retirer « aucun » du Literal.** Sur au01 (la météo), les deux modèles mettent plus de 99 % de leur probabilité sur `aucun`, mais le format les force à choisir ailleurs : qwen3 prend `demande_acces` et llama3.2 prend `incident`, chacun avec une confiance quasi nulle. Sur au04, rien ne change : les modèles choisissaient déjà `changement_adresse`. Sans « aucun », le schéma oblige le modèle à donner une mauvaise réponse qui a l'air valide, et rien dans le JSON ne le signale. Seuls les logprobs le révèlent.

Aucune réponse invalide sur les trois configurations : `mesurer_choix.py` les compte à part et ne les compte jamais comme justes, même si `choisir` les replie sur `aucun`.

**Confiance : logprobs plutôt qu'un champ `confiance`.** Je n'ai pas repris le champ `confiance` du guide dans `ChoixFormulaire`, parce qu'une confiance que le modèle déclare lui-même est un texte généré comme un autre, alors que les logprobs mesurent la probabilité qu'il donne réellement à chaque réponse.

**Aide d'une IA.** La fonction `_confiance` de `assistant/choisir.py` a été écrite avec l'aide de Claude (Claude Code). Son principe : Ollama renvoie, pour chaque jeton généré, sa log-probabilité et les 20 jetons les plus probables, calculés avant la contrainte du format. La fonction repère le premier jeton de la valeur de `formulaire`. Elle additionne ensuite la probabilité (exp du logprob) des jetons qui commencent une des réponses du prompt, puis renormalise pour que la somme fasse 1. Avec `think=True`, les logprobs incluent la réflexion : la fonction ne garde que les derniers jetons, ceux qui forment la réponse.

## Séance 3 : une date inventée que la règle ne voit pas

J'ai cherché une phrase où le modèle invente une date (extraction minimale, température 0, `think=False` pour qwen3). Sur les phrases de réglage sans date (rb05 sans `date_depense`, da02 et da04 sans `date_fin`), les deux modèles mettent correctement `null`. J'ai donc écrit deux phrases à la main avec une date relative, hors du jeu de données.

Sur « J'ai payé 30 $ de taxi hier pour aller chez un client. Ana Silva », llama3.2:3b remplit `date_depense = "2024-01-01"`. La phrase ne permet pas de connaître la date (on ne sait pas quel jour est « hier »), donc cette date est inventée. Pourtant `verifier` ne renvoie aucun problème : `2024-01-01` est une date AAAA-MM-JJ valide.

**Limite importante : une règle vérifie un format, pas une vérité.** Une hallucination bien formée passe toutes les règles. C'est le même piège que le code postal inventé de la séance 1. Seule l'évaluation contre les valeurs attendues (le champ devait être `null`) la détecte.

Autre observation : sur « La semaine dernière, une étagère est tombée… », qwen3:4b a renvoyé la chaîne `"null"` au lieu de la valeur `null`. Ici, la règle la rattrape, parce que `"null"` n'est pas une date valide : une erreur mal formée est facile à attraper, une erreur bien formée ne l'est pas.
