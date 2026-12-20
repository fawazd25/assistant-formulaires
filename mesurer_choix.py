"""Mesure le choix du formulaire sur les 10 phrases de RÉGLAGE uniquement.

Les identifiants viennent de la liste « reglage » de split.json : le script
ne peut pas tourner sur les phrases de test.

    python mesurer_choix.py                 # toutes les configurations
    python mesurer_choix.py --ids au01 au04 # un sous-ensemble du réglage
"""
import argparse
import json
import statistics
import time
from pathlib import Path

import ollama

from assistant.choisir import choisir_avec_confiance

CONFIGURATIONS = [
    ("qwen3:4b", False),
    ("qwen3:4b", True),
    ("llama3.2:3b", None),  # llama3.2 ne gère pas le paramètre think
]

split = json.loads(Path("donnees/split.json").read_text(encoding="utf-8"))
reglage = split["reglage"]
assert not set(reglage) & set(split["test"]), "réglage et test se recoupent"

parseur = argparse.ArgumentParser()
parseur.add_argument("--ids", nargs="+", help="sous-ensemble des phrases de réglage")
args = parseur.parse_args()
ids = args.ids or reglage
hors_reglage = set(ids) - set(reglage)
if hors_reglage:
    raise SystemExit(f"Refusé : {sorted(hors_reglage)} ne sont pas des phrases de réglage.")

toutes = {}
for ligne in Path("donnees/phrases.jsonl").read_text(encoding="utf-8").splitlines():
    if ligne.strip():
        p = json.loads(ligne)
        toutes[p["id"]] = p
phrases = [toutes[i] for i in ids]

for modele, think in CONFIGURATIONS:
    # Appel de chauffe, hors mesure : charge le modèle en mémoire
    ollama.chat(model=modele, messages=[{"role": "user", "content": "Bonjour"}], think=think)

    latences, ratees, invalides = [], [], []
    print(f"\n=== {modele}  think={think}")
    for p in phrases:
        debut = time.perf_counter()
        choix, confiance, valide = choisir_avec_confiance(p["phrase"], modele, think)
        latences.append(time.perf_counter() - debut)

        if not valide:
            # Le repli « aucun » de choisir ne doit pas compter comme une réussite
            invalides.append(p["id"])
            ratees.append(f"{p['id']} : attendu {p['formulaire']}, réponse invalide")
            print(f"  {p['id']}  RATÉ  réponse invalide")
            continue

        conf = f"{confiance.get(choix.formulaire, 0):.2f}" if confiance else "  ? "
        autres = ", ".join(f"{v} {c:.2f}" for v, c in [kv for kv in confiance.items() if kv[0] != choix.formulaire][:2]) if confiance else ""
        ok = choix.formulaire == p["formulaire"]
        if not ok:
            ratees.append(f"{p['id']} : attendu {p['formulaire']}, obtenu {choix.formulaire}")
        print(f"  {p['id']}  {'ok ' if ok else 'RATÉ'}  {choix.formulaire:<20} conf {conf}  ({autres})")

    print(f"  exactitude : {len(phrases) - len(ratees)}/{len(phrases)}")
    print(f"  réponses invalides : {len(invalides)}{' (' + ', '.join(invalides) + ')' if invalides else ''}")
    print(f"  latence médiane : {statistics.median(latences):.2f} s")
    for r in ratees:
        print(f"  raté : {r}")
