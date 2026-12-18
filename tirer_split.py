"""Tire une fois pour toutes le partage réglage / test des 40 phrases.

Tirage stratifié avec une graine fixe : 2 phrases de réglage par formulaire
et 2 parmi « aucun », soit 10 en réglage et 30 en test. Les phrases pièges
restent toujours dans le test. Le script refuse d'écraser un partage existant.
"""
import json
import random
from collections import defaultdict
from pathlib import Path

GRAINE = 42
PAR_GROUPE = 2
SORTIE = Path("donnees/split.json")

if SORTIE.exists():
    raise SystemExit(f"{SORTIE} existe déjà : le partage est figé, on ne le retire pas.")

phrases = [json.loads(l) for l in Path("donnees/phrases.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]

candidats = defaultdict(list)
for p in phrases:
    if not p["piege"]:
        candidats[p["formulaire"]].append(p["id"])

rng = random.Random(GRAINE)
reglage = []
for formulaire in sorted(candidats):
    reglage += rng.sample(sorted(candidats[formulaire]), PAR_GROUPE)

test = [p["id"] for p in phrases if p["id"] not in reglage]
split = {"graine": GRAINE, "reglage": sorted(reglage), "test": sorted(test)}
SORTIE.write_text(json.dumps(split, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"réglage : {len(reglage)}, test : {len(test)}")
print("réglage :", split["reglage"])
