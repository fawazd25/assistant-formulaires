"""Tests de api.py, avec le modèle simulé (pas d'Ollama requis)."""
import io
import json
import logging
from unittest import mock

import pymupdf
import pytest

import api
from assistant.schemas import CHAMPS_PAR_FORMULAIRE, ChoixFormulaire

TEXTE = "Ana Silva demande le remboursement de 42,50 $ pour un taxi."


@pytest.fixture
def client():
    return api.app.test_client()


@pytest.fixture
def journal(caplog):
    caplog.set_level(logging.INFO, logger="api")
    return caplog


def pdf(texte: str) -> bytes:
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), texte)
    return doc.tobytes()


def envoi(contenu: bytes, nom="doc.pdf", type_="application/pdf", **autres):
    return {"data": {"fichier": (io.BytesIO(contenu), nom, type_), **autres}, "content_type": "multipart/form-data"}


def choix_simule(formulaire="remboursement", valide=True):
    confiance = {formulaire: 0.97}
    return mock.patch.object(api, "choisir_avec_confiance",
                             return_value=(ChoixFormulaire(formulaire=formulaire), confiance, valide))


def extraction_simulee(valide=True, **valeurs):
    champs = CHAMPS_PAR_FORMULAIRE["remboursement"](**valeurs)
    return mock.patch.object(api, "extraire", return_value=(champs, valide))


# ---------- /choisir ----------

def test_choisir_texte(client):
    with choix_simule() as appel:
        r = client.post("/choisir", json={"texte": TEXTE})
    assert "delimiter" not in appel.call_args.kwargs  # choix sans balises, voir le docstring de api.py
    assert r.status_code == 200
    assert r.get_json() == {"statut": "à valider par un humain", "formulaire": "remboursement", "confiance": 0.97}


def test_choisir_pdf_lit_le_texte(client):
    with choix_simule() as appel:
        r = client.post("/choisir", **envoi(pdf("Demande de remboursement")))
    assert r.status_code == 200
    assert "Demande de remboursement" in appel.call_args.args[0]


def test_choisir_reponse_invalide_donne_aucun(client):
    with choix_simule(valide=False):
        r = client.post("/choisir", json={"texte": TEXTE})
    assert r.get_json()["formulaire"] == "aucun" and r.get_json()["confiance"] is None


# ---------- /extraire ----------

def test_extraire_brouillon_avec_problemes_et_questions(client):
    with extraction_simulee(nom_complet="Ana Silva", montant=0.0, motif="Taxi") as appel:
        r = client.post("/extraire", json={"texte": TEXTE, "formulaire": "remboursement"})
    corps = r.get_json()
    assert r.status_code == 200
    assert corps["statut"] == "à valider par un humain"
    assert corps["champs"]["nom_complet"] == "Ana Silva"
    assert corps["problemes"] == ["montant : 0.0 n'est pas un montant positif"]
    assert corps["questions"] == {"date_depense": "À quelle date la dépense a-t-elle été faite ?"}
    assert appel.call_args.kwargs["delimiter"] is True


def test_extraire_reponse_invalide_le_dit(client):
    with extraction_simulee(valide=False):
        r = client.post("/extraire", json={"texte": TEXTE, "formulaire": "remboursement"})
    corps = r.get_json()
    assert corps["problemes"][0].startswith("L'extraction n'a pas abouti")
    assert set(corps["questions"]) == {"nom_complet", "montant", "date_depense", "motif"}


@pytest.mark.parametrize("formulaire", [None, "aucun", "inconnu", 3])
def test_extraire_formulaire_invalide(client, formulaire):
    with extraction_simulee() as appel:
        r = client.post("/extraire", json={"texte": TEXTE, "formulaire": formulaire})
    assert r.status_code == 400
    appel.assert_not_called()


def test_extraire_pdf_avec_formulaire(client):
    with extraction_simulee() as appel:
        r = client.post("/extraire", **envoi(pdf("Montant : 42,50 $"), formulaire="remboursement"))
    assert r.status_code == 200
    assert appel.call_args.args[1] == "remboursement"


# ---------- Entrées refusées ----------

@pytest.mark.parametrize("corps", [{}, {"texte": 3}, ["texte"], {"autre": "x"}])
def test_json_invalide(client, corps):
    assert client.post("/choisir", json=corps).status_code == 400


def test_pas_de_json(client):
    assert client.post("/choisir", data="texte brut").status_code == 400


@pytest.mark.parametrize("texte", ["", "   \n "])
def test_texte_vide(client, texte):
    assert client.post("/choisir", json={"texte": texte}).status_code == 422


def test_pdf_sans_texte(client):
    doc = pymupdf.open()
    doc.new_page()
    assert client.post("/choisir", **envoi(doc.tobytes())).status_code == 422


@pytest.mark.parametrize("nom, type_, contenu", [
    ("doc.txt", "application/pdf", pdf("x")),          # mauvaise extension
    ("doc.pdf", "application/pdf", b"MZ\x90\x00exe"),  # pas la signature %PDF-
])
def test_type_de_fichier_refuse(client, nom, type_, contenu):
    with choix_simule() as appel:
        r = client.post("/choisir", **envoi(contenu, nom, type_))
    assert r.status_code == 415
    appel.assert_not_called()


def test_type_annonce_ignore(client):
    # Le type annoncé ne prouve rien : un vrai PDF en octet-stream est accepté
    with choix_simule():
        r = client.post("/choisir", **envoi(pdf("Demande de remboursement"), type_="application/octet-stream"))
    assert r.status_code == 200


def test_pdf_corrompu(client):
    assert client.post("/choisir", **envoi(b"%PDF-1.7 pas vraiment un pdf")).status_code == 400


def test_requete_trop_grosse(client):
    r = client.post("/choisir", json={"texte": "a" * (api.TAILLE_MAX + 1)})
    assert r.status_code == 413
    assert r.get_json() == {"erreur": "Requête trop volumineuse."}


# ---------- Erreurs qui ne révèlent rien ----------

def test_erreur_interne_sans_detail(client):
    secret = "ConnectionError vers http://127.0.0.1:11434 dans /Users/..."
    with mock.patch.object(api, "choisir_avec_confiance", side_effect=RuntimeError(secret)):
        r = client.post("/choisir", json={"texte": TEXTE})
    assert r.status_code == 500
    assert r.get_json() == {"erreur": "Erreur interne."}
    assert "11434" not in r.get_data(as_text=True)


@pytest.mark.parametrize("methode, route, code", [("post", "/inconnue", 404), ("get", "/choisir", 405)])
def test_erreurs_http_en_json(client, methode, route, code):
    r = getattr(client, methode)(route)
    assert r.status_code == code
    assert set(r.get_json()) == {"erreur"}
    assert "<" not in r.get_data(as_text=True)  # pas la page HTML de Werkzeug


# ---------- Journal ----------

def test_journal_empreinte_jamais_le_texte(client, journal):
    with extraction_simulee(nom_complet="Ana Silva", montant=42.5):
        client.post("/extraire", json={"texte": TEXTE, "formulaire": "remboursement"})
    lignes = [json.loads(r.getMessage()) for r in journal.records]
    assert lignes[-1]["empreinte"] == api.empreinte(TEXTE)
    assert lignes[-1]["formulaire"] == "remboursement" and lignes[-1]["code"] == 200
    tout = journal.text
    assert TEXTE not in tout and "Ana Silva" not in tout and "42.5" not in tout


def test_journal_ne_recopie_pas_une_adresse_inconnue(client, journal):
    client.post("/Ana-Silva-42-50")
    ligne = json.loads(journal.records[-1].getMessage())
    assert ligne["route"] == "inconnue" and ligne["code"] == 404
    assert "Ana" not in journal.text


def test_journal_note_aussi_les_refus(client, journal):
    client.post("/choisir", json={"texte": "  "})
    ligne = json.loads(journal.records[-1].getMessage())
    assert ligne["code"] == 422 and ligne["route"] == "/choisir"


def test_journal_erreur_interne_garde_le_type_seulement(client, journal):
    with mock.patch.object(api, "choisir_avec_confiance", side_effect=RuntimeError("détail secret")):
        client.post("/choisir", json={"texte": TEXTE})
    assert "détail secret" not in journal.text
    assert json.loads(journal.records[-1].getMessage())["exception"] == "RuntimeError"
