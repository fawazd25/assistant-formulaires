"""Tests de evaluer.py : le mini-exemple de 2 documents est calculé à la main."""
import math

import pytest

from evaluer import bootstrap, bootstrap_ecart, compter_document, erreurs_du_document, metriques, normaliser

# Document A (remboursement)
#   présents : nom_complet juste, montant juste, date_depense FAUSSE, motif juste (point final ignoré)
#   absents  : categorie inventée ("transport"), numero_facture bien laissé à null
ATTENDU_A = {"nom_complet": "Ana Silva", "montant": 42.5, "date_depense": "2027-01-10",
             "motif": "Taxi pour un client.", "categorie": None, "numero_facture": None}
OBTENU_A = {"nom_complet": "Ana Silva", "montant": 42.5, "date_depense": "2027-01-11",
            "motif": "Taxi pour un client", "categorie": "transport", "numero_facture": None}

# Document B (incident)
#   présents : nom_complet juste (double espace ignoré), date_incident MANQUÉE (null), description juste
#   absents  : lieu bien à null, gravite inventée ("faible"), blesses bien à null
ATTENDU_B = {"nom_complet": "Léo Roy", "date_incident": "2027-03-02", "lieu": None,
             "description": "Chute dans l'escalier", "gravite": None, "blesses": None}
OBTENU_B = {"nom_complet": "Léo  Roy", "date_incident": None, "lieu": None,
            "description": "Chute dans l'escalier", "gravite": "faible", "blesses": None}


def test_comptes_document_a():
    assert compter_document(ATTENDU_A, OBTENU_A) == dict(
        presents=4, justes=3, absents=2, hallucines=1, predits_null=1, predits_null_justes=1,
        presents_structures=3, justes_structures=2, presents_libres=1, justes_libres=1)


def test_comptes_document_b():
    assert compter_document(ATTENDU_B, OBTENU_B) == dict(
        presents=3, justes=2, absents=3, hallucines=1, predits_null=3, predits_null_justes=2,
        presents_structures=2, justes_structures=1, presents_libres=1, justes_libres=1)


def test_mini_exemple_calcule_a_la_main():
    docs = [
        {"id": "A", "comptes": compter_document(ATTENDU_A, OBTENU_A), "a_corriger": True, "latence": 1.0},
        {"id": "B", "comptes": compter_document(ATTENDU_B, OBTENU_B), "a_corriger": True, "latence": 3.0},
    ]
    m = metriques(docs)
    assert m["exactitude_par_champ"] == pytest.approx(5 / 7)  # (3 + 2) justes sur (4 + 3) présents
    assert m["exactitude_structures"] == pytest.approx(3 / 5)  # nom, montant, date (A) ; nom, date (B)
    assert m["exactitude_texte_libre"] == 1.0                 # motif (A) et description (B), justes
    assert m["taux_hallucination"] == pytest.approx(2 / 5)    # (1 + 1) inventés sur (2 + 3) absents
    assert m["precision_manquants"] == pytest.approx(3 / 4)   # 3 null justes sur 4 null prédits
    assert m["rappel_manquants"] == pytest.approx(3 / 5)      # 3 null justes sur 5 absents
    assert m["part_a_corriger"] == 1.0
    assert m["latence_mediane_s"] == 2.0


def test_normalisation_seulement_pour_le_texte_libre():
    assert normaliser("motif", "  Taxi\npour un client. ") == "Taxi pour un client"
    assert normaliser("code_postal", "h2v 4e7") == "h2v 4e7"
    assert normaliser("date_depense", "2027-01-10 ") == "2027-01-10 "
    assert normaliser("montant", 42.5) == 42.5


def test_document_aucun_ne_compte_aucun_champ():
    assert set(compter_document({}, {}).values()) == {0}


def test_mauvais_formulaire_rate_les_champs_presents():
    c = compter_document(ATTENDU_A, {})
    assert c["justes"] == 0 and c["hallucines"] == 0 and c["predits_null"] == 6


def test_ratio_sans_denominateur_donne_nan():
    docs = [{"id": "X", "comptes": compter_document({}, {}), "a_corriger": False, "latence": 0.5}]
    assert math.isnan(metriques(docs)["exactitude_par_champ"])


def test_erreurs_du_document():
    d = {"formulaire_attendu": "remboursement", "formulaire_obtenu": "remboursement",
         "attendu": ATTENDU_A, "obtenu": OBTENU_A}
    assert [e["champ"] for e in erreurs_du_document(d)] == ["date_depense", "categorie"]
    d = {"formulaire_attendu": "aucun", "formulaire_obtenu": "incident", "attendu": {}, "obtenu": {}}
    assert [e["champ"] for e in erreurs_du_document(d)] == ["(formulaire)"]


def _docs(scores):
    return [{"id": str(i), "comptes": dict(presents=1, justes=s, absents=0, hallucines=0, predits_null=0,
                                           predits_null_justes=0, presents_structures=1, justes_structures=s,
                                           presents_libres=0, justes_libres=0),
             "a_corriger": not s, "latence": 1.0}
            for i, s in enumerate(scores)]


def test_bootstrap_reproductible_et_encadre_la_valeur():
    docs = _docs([1, 1, 1, 0, 1, 0, 1, 1, 1, 1])
    ic = bootstrap(docs, tirages=2000)
    assert ic["exactitude_par_champ"] == bootstrap(docs, tirages=2000)["exactitude_par_champ"]
    assert all(math.isnan(x) for x in ic["taux_hallucination"])  # aucun champ absent : non défini
    bas, haut = ic["exactitude_par_champ"]
    assert bas <= 0.8 <= haut and bas < haut


def test_bootstrap_ecart_apparie_nul_pour_deux_modeles_identiques():
    docs = _docs([1, 0, 1, 1])
    e = bootstrap_ecart(docs, docs, tirages=500)
    assert e["exactitude_par_champ"] == {"ecart": 0.0, "ic95": [0.0, 0.0]}


def test_tableau_markdown_depuis_les_resultats():
    from evaluer import tableau_markdown
    metriques = {cle: 0.5 for cle, _, _ in __import__("evaluer").LIGNES_TABLEAU}
    ic = {cle: [0.25, 0.75] for cle in metriques}
    modele = {"metriques": metriques, "ic95": ic, "documents": [{}] * 3}
    resultats = {"corpus": {"ensemble": {"a": modele, "b": modele, "ecart": {
        "entre": ["a", "b"], "taux_hallucination": {"ecart": -0.1, "ic95": [-0.2, 0.05]}}}}}
    fr = tableau_markdown(resultats, "fr")
    assert fr.splitlines()[0] == "| Ensemble (3 documents) | a | b | Écart apparié a − b |"
    assert "| Taux d'hallucination | 0,50 [0,25 ; 0,75] | 0,50 [0,25 ; 0,75] | −0,10 [−0,20 ; +0,05] |" in fr
    assert "| Latence médiane | 0,50 s | 0,50 s |  |" in fr
    assert "| Hallucination rate | 0.50 [0.25, 0.75] | 0.50 [0.25, 0.75] | −0.10 [−0.20, +0.05] |" in tableau_markdown(resultats, "en")


@pytest.mark.parametrize("langue", ["fr", "en"])
def test_tableaux_du_readme_viennent_du_script(langue):
    """Le tableau du README doit être la sortie exacte de « python evaluer.py --tableau »."""
    import json
    from pathlib import Path

    from evaluer import SORTIE_TEST, tableau_markdown
    racine = Path(__file__).resolve().parent.parent
    readme = (racine / "README.md").read_text(encoding="utf-8")
    debut, fin = f"<!-- tableau:{langue} -->\n", f"\n<!-- /tableau:{langue} -->"
    dans_le_readme = readme[readme.index(debut) + len(debut):readme.index(fin)]
    resultats = json.loads((racine / SORTIE_TEST).read_text(encoding="utf-8"))
    assert dans_le_readme == tableau_markdown(resultats, langue)
