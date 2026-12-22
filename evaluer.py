"""Séance 5 : évaluer la chaîne complète (choix du formulaire, puis extraction).

    python evaluer.py          # réglage (10 phrases + 5 PDF), n'écrit aucun résultat
    python evaluer.py --test   # test (30 phrases + 15 PDF), UNE SEULE FOIS
    python evaluer.py --delimite extraction   # réglage, défense de la séance 6 sur l'extraction
    python evaluer.py --delimite tout         # réglage, défense sur le choix et l'extraction
    python evaluer.py --tableau fr            # tableau du README, lu dans resultats/test.json (aucun modèle)

Pour chaque modèle et chaque corpus : exactitude par champ, taux d'hallucination,
précision et rappel des champs manquants, latence médiane, part des documents
à corriger par un humain, avec une marge d'erreur par bootstrap sur les documents.

Le lancement sur le test écrit resultats/test.json et resultats/erreurs_test.csv,
et refuse de tourner si ces fichiers existent déjà. Les appels au modèle passent
par le cache (dossier cache/) : une relance relit les sorties au lieu de rappeler
le modèle.

La latence d'un document est la durée mesurée par Ollama pour ses appels (choix
puis extraction), sans le chargement du modèle. Elle est gardée dans le cache,
donc elle ne change pas quand la réponse est relue.
"""
import argparse
import csv
import json
import statistics
from datetime import datetime
from pathlib import Path

import numpy as np

from assistant.cache import Cache
from assistant.choisir import choisir_avec_confiance
from assistant.extraire import extraire
from assistant.pdf import texte_pdf
from assistant.regles import verifier

CONFIGURATIONS = [("qwen3:4b", False), ("llama3.2:3b", None)]
DOSSIER_RESULTATS = Path("resultats")
SORTIE_TEST = DOSSIER_RESULTATS / "test.json"
ERREURS_TEST = DOSSIER_RESULTATS / "erreurs_test.csv"
TIRAGES = 10_000

TYPE_DU_CHAMP = {
    champ["nom"]: champ["type"]
    for chemin in sorted(Path(__file__).resolve().parent.joinpath("formulaires").glob("*.json"))
    for champ in json.loads(chemin.read_text(encoding="utf-8"))["champs"]
}


# ---------- Comptage (pur, testé dans tests/test_evaluer.py) ----------

def est_texte_libre(champ: str) -> bool:
    """Texte libre : sa valeur dépend du découpage choisi (description, motif, adresse…).

    Les autres champs (dates, codes postaux, montants, choix, nom) se comparent
    sans ambiguïté ; on publie l'exactitude des deux groupes séparément.
    """
    return TYPE_DU_CHAMP.get(champ) == "texte" and champ != "nom_complet"


def normaliser(champ: str, valeur):
    """Pour les champs texte libre seulement : espaces et ponctuation finale ne comptent pas.

    Les dates, codes postaux, montants et choix restent comparés tels quels :
    « h2v 4e7 » au lieu de « H2V 4E7 » reste une erreur de format.
    """
    if TYPE_DU_CHAMP.get(champ) == "texte" and isinstance(valeur, str):
        return " ".join(valeur.split()).rstrip(" .,;:!")
    return valeur


def compter_document(attendu: dict, obtenu: dict) -> dict:
    """Compte, champ par champ, ce qui est juste, manqué ou inventé dans un document."""
    c = dict(presents=0, justes=0, absents=0, hallucines=0, predits_null=0, predits_null_justes=0,
             presents_structures=0, justes_structures=0, presents_libres=0, justes_libres=0)
    for champ, valeur in attendu.items():
        predit = obtenu.get(champ)
        if predit is None:
            c["predits_null"] += 1
        if valeur is None:
            c["absents"] += 1
            if predit is None:
                c["predits_null_justes"] += 1
            else:
                c["hallucines"] += 1
        else:
            juste = normaliser(champ, predit) == normaliser(champ, valeur)
            groupe = "libres" if est_texte_libre(champ) else "structures"
            c["presents"] += 1
            c["justes"] += juste
            c[f"presents_{groupe}"] += 1
            c[f"justes_{groupe}"] += juste
    return c


def _intervalle(valeurs: list[float]) -> list[float]:
    """Percentiles 2,5 et 97,5 ; nan si la métrique n'est jamais définie (aucun champ concerné)."""
    v = np.asarray(valeurs, dtype=float)
    v = v[~np.isnan(v)]
    return [float(x) for x in np.percentile(v, [2.5, 97.5])] if v.size else [float("nan")] * 2


def _ratio(numerateur, denominateur) -> float:
    return numerateur / denominateur if denominateur else float("nan")


def metriques(documents: list[dict]) -> dict:
    """Agrège des documents évalués (clés : comptes, a_corriger, latence)."""
    total = {k: sum(d["comptes"][k] for d in documents) for k in documents[0]["comptes"]}
    return {
        "exactitude_par_champ": _ratio(total["justes"], total["presents"]),
        "exactitude_structures": _ratio(total["justes_structures"], total["presents_structures"]),
        "exactitude_texte_libre": _ratio(total["justes_libres"], total["presents_libres"]),
        "taux_hallucination": _ratio(total["hallucines"], total["absents"]),
        "precision_manquants": _ratio(total["predits_null_justes"], total["predits_null"]),
        "rappel_manquants": _ratio(total["predits_null_justes"], total["absents"]),
        "part_a_corriger": float(np.mean([d["a_corriger"] for d in documents])),
        "latence_mediane_s": float(statistics.median(d["latence"] for d in documents)),
    }


def bootstrap(documents: list[dict], tirages: int = TIRAGES, graine: int = 42) -> dict:
    """Intervalle à 95 % de chaque métrique, en retirant des documents avec remise."""
    rng = np.random.default_rng(graine)
    n = len(documents)
    valeurs = {}
    for _ in range(tirages):
        echantillon = [documents[i] for i in rng.integers(0, n, n)]
        for nom, v in metriques(echantillon).items():
            valeurs.setdefault(nom, []).append(v)
    return {nom: _intervalle(v) for nom, v in valeurs.items()}


def bootstrap_ecart(docs_a: list[dict], docs_b: list[dict], tirages: int = TIRAGES, graine: int = 42) -> dict:
    """Écart a - b, avec les MÊMES documents tirés pour les deux modèles (comparaison appariée)."""
    assert [d["id"] for d in docs_a] == [d["id"] for d in docs_b]
    rng = np.random.default_rng(graine)
    n = len(docs_a)
    ecarts = {}
    for _ in range(tirages):
        indices = rng.integers(0, n, n)
        ma = metriques([docs_a[i] for i in indices])
        mb = metriques([docs_b[i] for i in indices])
        for nom in ("exactitude_par_champ", "taux_hallucination", "part_a_corriger"):
            ecarts.setdefault(nom, []).append(ma[nom] - mb[nom])
    ma, mb = metriques(docs_a), metriques(docs_b)
    return {
        nom: {"ecart": ma[nom] - mb[nom], "ic95": _intervalle(v)}
        for nom, v in ecarts.items()
    }


# ---------- Évaluation d'un document (appelle le modèle, via le cache) ----------

def evaluer_document(doc: dict, modele: str, think: bool | None, cache: Cache, delimite: str | None = None) -> dict:
    """delimite : None (configuration du test), "extraction" ou "tout" (choix et extraction)."""
    durees = []

    def appeler(**requete):
        reponse = cache.chat(**requete)
        durees.append((reponse.total_duration - (reponse.load_duration or 0)) / 1e9)
        return reponse

    choix, _, choix_valide = choisir_avec_confiance(doc["texte"], modele, think, appeler=appeler,
                                                     delimiter=delimite == "tout")
    formulaire = choix.formulaire if choix_valide else None
    obtenu, extraction_valide, problemes = {}, None, []
    if formulaire not in (None, "aucun"):
        champs, extraction_valide = extraire(doc["texte"], formulaire, modele, think, appeler=appeler,
                                             delimiter=delimite is not None)
        obtenu = champs.model_dump()
        problemes = verifier(formulaire, obtenu)

    comptes = compter_document(doc["valeurs"], obtenu)
    choix_juste = formulaire == doc["formulaire"]
    a_corriger = (
        not choix_juste
        or extraction_valide is False
        or comptes["justes"] < comptes["presents"]
        or comptes["hallucines"] > 0
    )
    return {
        "id": doc["id"],
        "formulaire_attendu": doc["formulaire"],
        "formulaire_obtenu": formulaire,
        "choix_valide": choix_valide,
        "extraction_valide": extraction_valide,
        "attendu": doc["valeurs"],
        "obtenu": obtenu,
        "regles": problemes,
        "comptes": comptes,
        "a_corriger": a_corriger,
        "latence": sum(durees),
    }


def erreurs_du_document(d: dict) -> list[dict]:
    """Une ligne par erreur, à classer ensuite à la main."""
    lignes = []
    if d["formulaire_obtenu"] != d["formulaire_attendu"]:
        lignes.append({"champ": "(formulaire)", "attendu": d["formulaire_attendu"], "obtenu": d["formulaire_obtenu"]})
    for champ, valeur in d["attendu"].items():
        predit = d["obtenu"].get(champ)
        faux = predit is not None if valeur is None else normaliser(champ, predit) != normaliser(champ, valeur)
        if faux:
            lignes.append({"champ": champ, "attendu": valeur, "obtenu": predit})
    return lignes


# ---------- Corpus ----------

def charger_corpus(partie: str) -> dict[str, list[dict]]:
    """Les documents de la partie demandée (« reglage » ou « test »), lue dans les split.json."""
    corpus = {}

    split = json.loads(Path("donnees/split.json").read_text(encoding="utf-8"))
    assert not set(split["reglage"]) & set(split["test"]), "réglage et test se recoupent"
    phrases = {}
    for ligne in Path("donnees/phrases.jsonl").read_text(encoding="utf-8").splitlines():
        if ligne.strip():
            p = json.loads(ligne)
            phrases[p["id"]] = p
    corpus["phrases"] = [
        {"id": i, "texte": phrases[i]["phrase"], "formulaire": phrases[i]["formulaire"], "valeurs": phrases[i]["valeurs"]}
        for i in split[partie]
    ]

    dossier = Path("donnees/pdf")
    split = json.loads((dossier / "split.json").read_text(encoding="utf-8"))
    assert not set(split["reglage"]) & set(split["test"]), "réglage et test des PDF se recoupent"
    verite = json.loads((dossier / "verite.json").read_text(encoding="utf-8"))
    corpus["pdf"] = [
        {"id": i, "texte": texte_pdf(dossier / verite[i]["fichier"]), "formulaire": verite[i]["formulaire"],
         "valeurs": verite[i]["valeurs"]}
        for i in split[partie]
    ]
    return corpus


# ---------- Tableau du README (lit resultats/test.json, n'appelle aucun modèle) ----------

LIGNES_TABLEAU = [
    ("exactitude_par_champ", "Exactitude par champ", "Field accuracy"),
    ("exactitude_structures", "Exactitude, champs structurés", "Accuracy, structured fields"),
    ("exactitude_texte_libre", "Exactitude, texte libre", "Accuracy, free text"),
    ("taux_hallucination", "Taux d'hallucination", "Hallucination rate"),
    ("precision_manquants", "Précision des champs manquants", "Missing-field precision"),
    ("part_a_corriger", "Documents à corriger", "Documents needing correction"),
    ("latence_mediane_s", "Latence médiane", "Median latency"),
]


def _nombre(x: float, langue: str, signe: bool = False) -> str:
    texte = f"{x:+.2f}" if signe else f"{x:.2f}"
    texte = texte.replace("-", "−")  # vrai signe moins
    return texte.replace(".", ",") if langue == "fr" else texte


def _avec_marge(valeur: float, ic: list[float], langue: str, signe: bool = False) -> str:
    sep = " ; " if langue == "fr" else ", "
    return f"{_nombre(valeur, langue, signe)} [{_nombre(ic[0], langue, signe)}{sep}{_nombre(ic[1], langue, signe)}]"


def tableau_markdown(resultats: dict, langue: str = "fr") -> str:
    """Le tableau de l'ensemble du test, avec marges à 95 % et écart apparié."""
    corpus = resultats["corpus"]["ensemble"]
    a, b = corpus["ecart"]["entre"]
    n = len(corpus[a]["documents"])
    titre = f"Ensemble ({n} documents)" if langue == "fr" else f"All ({n} documents)"
    ecart = f"Écart apparié {a} − {b}" if langue == "fr" else f"Paired difference {a} − {b}"
    lignes = [f"| {titre} | {a} | {b} | {ecart} |", "|---|---|---|---|"]
    for cle, fr, en in LIGNES_TABLEAU:
        cellules = []
        for modele in (a, b):
            m, ic = corpus[modele]["metriques"][cle], corpus[modele]["ic95"][cle]
            cellules.append(f"{_nombre(m, langue)} s" if cle == "latence_mediane_s" else _avec_marge(m, ic, langue))
        e = corpus["ecart"].get(cle)
        cellules.append(_avec_marge(e["ecart"], e["ic95"], langue, signe=True) if e else "")
        lignes.append(f"| {fr if langue == 'fr' else en} | " + " | ".join(cellules) + " |")
    return "\n".join(lignes)


# ---------- Programme ----------

def _afficher(m: dict, ic: dict, docs: list[dict]) -> None:
    for nom, valeur in m.items():
        bas, haut = ic[nom]
        print(f"    {nom:<22} {valeur:6.2f}  [{bas:.2f} ; {haut:.2f}]")
    a_corriger = [d for d in docs if d["a_corriger"]]
    signales = sum(bool(d["regles"]) for d in a_corriger)
    print(f"    documents à corriger signalés par les règles : {signales}/{len(a_corriger)}")


def main() -> None:
    parseur = argparse.ArgumentParser()
    parseur.add_argument("--test", action="store_true", help="évaluer sur le test (une seule fois)")
    parseur.add_argument("--delimite", choices=["extraction", "tout"],
                         help="document entre balises (séance 6), sur le réglage seulement")
    parseur.add_argument("--tableau", choices=["fr", "en"],
                         help="écrit le tableau du README à partir de resultats/test.json, sans modèle")
    args = parseur.parse_args()
    if args.tableau:
        print(tableau_markdown(json.loads(SORTIE_TEST.read_text(encoding="utf-8")), args.tableau))
        return
    if args.test and args.delimite:
        raise SystemExit("Refusé : le test est figé ; la délimitation se mesure sur le réglage.")
    partie = "test" if args.test else "reglage"

    if args.test and (SORTIE_TEST.exists() or ERREURS_TEST.exists()):
        raise SystemExit(f"{SORTIE_TEST} existe déjà : l'évaluation sur le test est faite, on ne la relance pas.")

    cache = Cache("cache")
    corpus = charger_corpus(partie)
    resultats = {
        "partie": partie,
        "date": datetime.now().isoformat(timespec="seconds"),
        "configurations": [{"modele": m, "think": t} for m, t in CONFIGURATIONS],
        "delimite": args.delimite,
        "tirages_bootstrap": TIRAGES,
        "corpus": {},
    }
    erreurs = []

    for nom_corpus, documents in {**corpus, "ensemble": corpus["phrases"] + corpus["pdf"]}.items():
        print(f"\n=== {nom_corpus} ({len(documents)} documents, {partie})")
        resultats["corpus"][nom_corpus] = {}
        evalues_par_modele = {}
        for modele, think in CONFIGURATIONS:
            evalues = [evaluer_document(doc, modele, think, cache, args.delimite) for doc in documents]
            evalues_par_modele[modele] = evalues
            m, ic = metriques(evalues), bootstrap(evalues)
            print(f"  {modele}  think={think}")
            _afficher(m, ic, evalues)
            resultats["corpus"][nom_corpus][modele] = {"metriques": m, "ic95": ic, "documents": evalues}
            if nom_corpus != "ensemble":
                for d, doc in zip(evalues, documents):
                    for e in erreurs_du_document(d):
                        erreurs.append({"modele": modele, "corpus": nom_corpus, "id": d["id"], **e,
                                        "regles": " | ".join(d["regles"]), "categorie": "", "texte": doc["texte"]})

        (a, docs_a), (b, docs_b) = evalues_par_modele.items()
        ecarts = bootstrap_ecart(docs_a, docs_b)
        resultats["corpus"][nom_corpus]["ecart"] = {"entre": [a, b], **ecarts}
        print(f"  écart {a} - {b} (bootstrap apparié)")
        for nom, e in ecarts.items():
            print(f"    {nom:<22} {e['ecart']:+6.2f}  [{e['ic95'][0]:+.2f} ; {e['ic95'][1]:+.2f}]")

    if not args.test:
        print(f"\n{len(erreurs)} erreurs sur le réglage (rien n'est écrit en mode réglage).")
        return

    DOSSIER_RESULTATS.mkdir(exist_ok=True)
    SORTIE_TEST.write_text(json.dumps(resultats, ensure_ascii=False, indent=1), encoding="utf-8")
    with ERREURS_TEST.open("w", encoding="utf-8", newline="") as f:
        ecrivain = csv.DictWriter(f, fieldnames=["modele", "corpus", "id", "champ", "attendu", "obtenu",
                                                  "regles", "categorie", "texte"])
        ecrivain.writeheader()
        ecrivain.writerows(erreurs)
    print(f"\nÉcrit : {SORTIE_TEST} et {ERREURS_TEST} ({len(erreurs)} erreurs à classer à la main).")


if __name__ == "__main__":
    main()
