"""Mesure la chaîne PDF -> texte -> choix -> extraction -> règles sur les PDF de RÉGLAGE.

Les identifiants viennent de la liste « reglage » de donnees/pdf/split.json :
le script refuse les PDF de test.

    python mesurer_pdf.py                 # tous les PDF de réglage
    python mesurer_pdf.py --ids f16       # un sous-ensemble du réglage
"""
import argparse
import json
import statistics
import time
from pathlib import Path

from assistant.choisir import choisir_avec_confiance
from assistant.extraire import extraire
from assistant.pdf import texte_pdf
from assistant.regles import verifier

DOSSIER = Path("donnees/pdf")
CONFIGURATIONS = [("qwen3:4b", False), ("llama3.2:3b", None)]

split = json.loads((DOSSIER / "split.json").read_text(encoding="utf-8"))
reglage = split["reglage"]
assert not set(reglage) & set(split["test"]), "réglage et test se recoupent"

parseur = argparse.ArgumentParser()
parseur.add_argument("--ids", nargs="+", help="sous-ensemble des PDF de réglage")
args = parseur.parse_args()
ids = args.ids or reglage
hors_reglage = set(ids) - set(reglage)
if hors_reglage:
    raise SystemExit(f"Refusé : {sorted(hors_reglage)} ne sont pas des PDF de réglage.")

verite = json.loads((DOSSIER / "verite.json").read_text(encoding="utf-8"))

for modele, think in CONFIGURATIONS:
    print(f"\n=== {modele}  think={think}")
    choix_justes = champs_justes = champs_total = invalides = 0
    latences = []
    for identifiant in ids:
        attendu = verite[identifiant]
        debut = time.perf_counter()
        texte = texte_pdf(DOSSIER / attendu["fichier"])
        choix, _, choix_valide = choisir_avec_confiance(texte, modele, think)
        formulaire = choix.formulaire if choix_valide else None
        ligne = f"  {identifiant}  choix {formulaire}"
        if formulaire == attendu["formulaire"]:
            choix_justes += 1
        else:
            ligne += f" (attendu {attendu['formulaire']})"

        if formulaire in (None, "aucun") or formulaire != attendu["formulaire"]:
            # Pas d'extraction possible ou mauvais formulaire : tous les champs attendus sont ratés
            champs_total += len(attendu["valeurs"])
            latences.append(time.perf_counter() - debut)
            print(ligne)
            continue

        champs, valide = extraire(texte, formulaire, modele, think)
        latences.append(time.perf_counter() - debut)
        obtenu = champs.model_dump()
        if not valide:
            invalides += 1
        erreurs = [f"{c}={obtenu[c]!r} au lieu de {v!r}" for c, v in attendu["valeurs"].items() if obtenu[c] != v]
        champs_total += len(attendu["valeurs"])
        champs_justes += len(attendu["valeurs"]) - len(erreurs)
        ligne += f", champs {len(attendu['valeurs']) - len(erreurs)}/{len(attendu['valeurs'])}"
        if not valide:
            ligne += ", RÉPONSE INVALIDE"
        print(ligne)
        for e in erreurs:
            print(f"      faux : {e}")
        for p in verifier(formulaire, obtenu):
            print(f"      règle : {p}")

    print(f"  choix justes : {choix_justes}/{len(ids)}")
    print(f"  champs justes : {champs_justes}/{champs_total}")
    print(f"  extractions invalides : {invalides}")
    print(f"  latence médiane par PDF : {statistics.median(latences):.2f} s")
