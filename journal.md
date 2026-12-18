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

