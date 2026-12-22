"""Tests des règles de contenu (assistant/regles.py).

Valeurs écrites à la main : on n'utilise pas les phrases du jeu de données,
pour ne pas régler les règles sur les phrases de test.
"""
import pytest

from assistant.regles import (
    charger_formulaire, code_postal_valide, date_valide, montant_valide, questions_manquantes, verifier,
    verifier_brouillon,
)

# --- Fonctions de base : valides, invalides, limites -------------------------

@pytest.mark.parametrize("date", ["2027-01-15", "2027-12-31", "2028-02-29", "2000-02-29"])
def test_date_valide_accepte(date):
    assert date_valide(date) is True


@pytest.mark.parametrize("date", [
    "2027-02-30",   # n'existe pas
    "2027-02-29",   # 2027 n'est pas bissextile
    "1900-02-29",   # divisible par 100 sans l'être par 400 : pas bissextile
    "2027-04-31",   # avril a 30 jours
    "2027-00-10", "2027-13-01", "2027-01-00",
    "15/01/2027", "2027/01/15", "2027-1-15",
    "", " ", "2027-01-15 ", "2027-01-15\n",
    None, 20270115,
])
def test_date_valide_refuse(date):
    assert date_valide(date) is False


@pytest.mark.parametrize("code", ["G1R 2K5", "H2V 4E7", "A0A 0A0"])
def test_code_postal_valide_accepte(code):
    assert code_postal_valide(code) is True


@pytest.mark.parametrize("code", [
    "h2v 4e7",   # minuscules : refusé, à normaliser avant la règle
    "H2v 4E7",   # une seule minuscule
    "H2V4E7", "H2V  4E7", "H2V-4E7", "2HV 4E7", "12345",
    "", " ", "H2V 4E7\n", None, 123456,
])
def test_code_postal_valide_refuse(code):
    assert code_postal_valide(code) is False


@pytest.mark.parametrize("montant", [0.01, 1, 42.5, 10_000])
def test_montant_valide_accepte(montant):
    assert montant_valide(montant) is True


@pytest.mark.parametrize("montant", [0, 0.0, -0.01, -5, "", "42.50", None, True, False,
                                     float("nan"), float("inf"), float("-inf")])
def test_montant_valide_refuse(montant):
    assert montant_valide(montant) is False


ADRESSE_VALIDE = {
    "nom_complet": "Léa Tremblay",
    "nouvelle_adresse": "245 rue des Érables, Québec",
    "code_postal": "G1R 2K5",
    "date_effet": "2027-02-01",
    "ancienne_adresse": None,
    "telephone": None,
}
ACCES_VALIDE = {
    "nom_complet": "Rémi Fournier",
    "systeme": "Nova",
    "niveau_acces": "lecture",
    "date_debut": "2027-04-01",
    "date_fin": "2027-04-30",
    "justification": "projet d'analyse",
}
INCIDENT_VALIDE = {
    "nom_complet": "Paul Côté",
    "date_incident": "2027-01-15",
    "lieu": "entrepôt B",
    "description": "chute d'une étagère",
    "gravite": "moyenne",
    "blesses": "non",
}
REMBOURSEMENT_VALIDE = {
    "nom_complet": "Ana Silva",
    "montant": 42.5,
    "date_depense": "2027-03-10",
    "motif": "taxi",
    "categorie": "transport",
    "numero_facture": "F-1234",
}


# --- Cas valides -----------------------------------------------------------

@pytest.mark.parametrize("nom, valeurs", [
    ("changement_adresse", ADRESSE_VALIDE),
    ("demande_acces", ACCES_VALIDE),
    ("incident", INCIDENT_VALIDE),
    ("remboursement", REMBOURSEMENT_VALIDE),
])
def test_formulaire_valide_sans_probleme(nom, valeurs):
    assert verifier(nom, valeurs) == []


@pytest.mark.parametrize("nom", ["changement_adresse", "demande_acces", "incident", "remboursement"])
def test_tout_a_null_sans_probleme(nom):
    # Un champ absent n'est pas un problème de format
    valeurs = {c["nom"]: None for c in charger_formulaire(nom)["champs"]}
    assert verifier(nom, valeurs) == []
    assert verifier(nom, {}) == []


def test_champ_inconnu_ignore():
    assert verifier("incident", {**INCIDENT_VALIDE, "champ_invente": "x"}) == []


# --- Dates -----------------------------------------------------------------

@pytest.mark.parametrize("date", [
    "15/01/2027",       # autre format
    "2027-1-15",        # pas de zéro
    "15 janvier 2027",  # en toutes lettres
    "2027-02-30",       # bon format, date inexistante
    "2027-13-01",       # mois 13
    "2027-01-15 ",      # espace en trop
    "2027-01-15\n",     # retour à la ligne en trop
    "",
    20270115,           # pas une chaîne
])
def test_date_invalide_signalee(date):
    problemes = verifier("incident", {**INCIDENT_VALIDE, "date_incident": date})
    assert len(problemes) == 1
    assert problemes[0].startswith("date_incident")


def test_29_fevrier_annee_bissextile_accepte():
    assert verifier("incident", {**INCIDENT_VALIDE, "date_incident": "2028-02-29"}) == []
    assert len(verifier("incident", {**INCIDENT_VALIDE, "date_incident": "2027-02-29"})) == 1


# --- Code postal -------------------------------------------------------------

@pytest.mark.parametrize("code", [
    "h2v 4e7",     # minuscules
    "H2V4E7",      # sans espace
    "H2V-4E7",
    "12345",       # code américain
    "H2V 4E",      # trop court
    "H2V 4E7 ",    # espace en trop
    "H2V 4E7\n",   # retour à la ligne en trop
    "",
])
def test_code_postal_invalide_signale(code):
    problemes = verifier("changement_adresse", {**ADRESSE_VALIDE, "code_postal": code})
    assert len(problemes) == 1
    assert problemes[0].startswith("code_postal")


# --- Montant -----------------------------------------------------------------

@pytest.mark.parametrize("montant", [0.01, 1, 42.5, 10000])
def test_montant_positif_accepte(montant):
    assert verifier("remboursement", {**REMBOURSEMENT_VALIDE, "montant": montant}) == []


@pytest.mark.parametrize("montant", [0, 0.0, -5, -0.01, "", "42.50", True, float("nan"), float("inf")])
def test_montant_invalide_signale(montant):
    problemes = verifier("remboursement", {**REMBOURSEMENT_VALIDE, "montant": montant})
    assert len(problemes) == 1
    assert problemes[0].startswith("montant")


# --- Ordre des dates (date_fin après date_debut) -----------------------------

def test_date_fin_avant_date_debut_signalee():
    valeurs = {**ACCES_VALIDE, "date_debut": "2027-04-30", "date_fin": "2027-04-01"}
    assert verifier("demande_acces", valeurs) == [
        "date_fin (2027-04-01) doit être après date_debut (2027-04-30)"
    ]


def test_date_fin_egale_date_debut_signalee():
    # « après » est strict : une période d'accès vide est signalée
    valeurs = {**ACCES_VALIDE, "date_debut": "2027-04-01", "date_fin": "2027-04-01"}
    assert len(verifier("demande_acces", valeurs)) == 1


def test_ordre_compare_les_dates_pas_le_texte_seul():
    # Changement d'année : 2028-01-01 est bien après 2027-12-31
    valeurs = {**ACCES_VALIDE, "date_debut": "2027-12-31", "date_fin": "2028-01-01"}
    assert verifier("demande_acces", valeurs) == []


@pytest.mark.parametrize("debut, fin", [(None, "2027-04-01"), ("2027-04-30", None), (None, None)])
def test_ordre_ignore_si_une_date_manque(debut, fin):
    valeurs = {**ACCES_VALIDE, "date_debut": debut, "date_fin": fin}
    assert verifier("demande_acces", valeurs) == []


def test_ordre_ignore_si_une_date_est_invalide():
    # Seul le format est signalé : comparer une date invalide n'a pas de sens
    valeurs = {**ACCES_VALIDE, "date_debut": "30/04/2027", "date_fin": "2027-04-01"}
    problemes = verifier("demande_acces", valeurs)
    assert len(problemes) == 1
    assert problemes[0].startswith("date_debut")


# --- Plusieurs problèmes, jamais d'exception ---------------------------------

def test_tous_les_problemes_sont_listes():
    valeurs = {**REMBOURSEMENT_VALIDE, "montant": -5, "date_depense": "2027-02-30"}
    problemes = verifier("remboursement", valeurs)
    assert len(problemes) == 2
    assert {p.split()[0] for p in problemes} == {"montant", "date_depense"}


@pytest.mark.parametrize("valeur", [[], {}, 3.14, ["2027-01-01"], object()])
def test_valeurs_bizarres_sans_exception(valeur):
    # Le modèle peut renvoyer n'importe quoi : verifier signale, ne plante pas
    for nom, valide in [("demande_acces", ACCES_VALIDE), ("changement_adresse", ADRESSE_VALIDE),
                        ("remboursement", REMBOURSEMENT_VALIDE)]:
        for champ in valide:
            verifier(nom, {**valide, champ: valeur})


# --- Brouillon envoyé par un client (MCP) ------------------------------------

def test_brouillon_champ_inconnu_et_choix_hors_liste():
    problemes = verifier_brouillon("incident", {"gravite": "critique", "couleur": "rouge"})
    assert "couleur : ce champ n'existe pas dans le formulaire" in problemes
    assert any(p.startswith("gravite : « critique »") for p in problemes)


def test_brouillon_reprend_les_regles_de_verifier():
    problemes = verifier_brouillon("remboursement", {"montant": 0, "date_depense": "2027-02-30"})
    assert problemes == verifier("remboursement", {"montant": 0, "date_depense": "2027-02-30"})


def test_brouillon_valide_sans_probleme():
    assert verifier_brouillon("incident", {"nom_complet": "Ana Silva", "gravite": "faible", "blesses": None}) == []


def test_questions_des_obligatoires_vides():
    questions = questions_manquantes("remboursement", {"nom_complet": "Ana Silva", "montant": None})
    assert set(questions) == {"montant", "date_depense", "motif"}
    assert questions["montant"] == "Quel est le montant à rembourser ?"
