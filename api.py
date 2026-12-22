"""Séance 6 : API Flask de l'assistant, deux routes.

    POST /choisir   texte ou PDF -> formulaire proposé
    POST /extraire  texte ou PDF + formulaire -> champs proposés, problèmes, questions

Entrée : soit du JSON {"texte": "..."}, soit un envoi multipart avec un PDF
dans « fichier ». /extraire demande aussi « formulaire » (champ JSON ou de
formulaire). La réponse est toujours un brouillon marqué
"statut": "à valider par un humain" : l'API ne soumet jamais rien.

Le modèle est qwen3:4b, celui retenu à la séance 5. L'extraction utilise la
défense de la séance 6 (document entre balises), pas le choix : sur le
réglage, délimiter le choix a fait répondre « aucun » à une demande d'incident
(in06), et aucune injection visant le choix n'a été mesurée
(python evaluer.py --delimite extraction / tout). Le journal garde l'empreinte SHA-256 du
texte et la décision, jamais le texte ni les valeurs extraites.

    python api.py      # écoute sur 127.0.0.1:5050, journal dans journal_api.log

Dans Docker (voir le Dockerfile), gunicorn sert application() ; les variables
d'environnement API_JOURNAL et OLLAMA_HOST fixent le journal et l'adresse
d'Ollama (le client ollama lit OLLAMA_HOST tout seul).
"""
import hashlib
import json
import logging
import os

import pymupdf
from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

from assistant.choisir import choisir_avec_confiance
from assistant.extraire import extraire
from assistant.regles import STATUT_BROUILLON, questions_manquantes, verifier
from assistant.schemas import CHAMPS_PAR_FORMULAIRE

MODELE = "qwen3:4b"
THINK = False
STATUT = STATUT_BROUILLON
TAILLE_MAX = 2 * 1024 * 1024  # 2 Mo par requête, PDF compris
JOURNAL = os.environ.get("API_JOURNAL", "journal_api.log")
ROUTES = {"/choisir", "/extraire"}
PORT = 5050  # pas 5000 : sur macOS, AirPlay écoute déjà ce port

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = TAILLE_MAX
app.json.ensure_ascii = False  # « à valider » plutôt que « \u00e0 valider »
journal = logging.getLogger("api")

# Messages fixes : rien ne vient de l'exception ni de l'entrée
MESSAGES = {
    400: "Requête invalide.",
    404: "Route inconnue.",
    405: "Méthode non permise.",
    413: "Requête trop volumineuse.",
    415: "Type de fichier non accepté : seul le PDF l'est.",
    422: "Aucun texte lisible dans l'entrée.",
    500: "Erreur interne.",
}


class ErreurEntree(Exception):
    """Entrée refusée ; code est le statut HTTP renvoyé."""

    def __init__(self, code: int):
        self.code = code


def empreinte(texte: str) -> str:
    return hashlib.sha256(texte.encode()).hexdigest()


def route_notee() -> str:
    """La route pour le journal : l'adresse vient de l'appelant, on n'y recopie que nos routes."""
    return request.path if request.path in ROUTES else "inconnue"


def noter(texte: str | None, code: int, **decision):
    """Une ligne JSON par requête : jamais le texte, seulement son empreinte."""
    ligne = {"route": route_notee(), "empreinte": empreinte(texte) if texte is not None else None, "code": code}
    journal.info(json.dumps(ligne | decision, ensure_ascii=False))


def texte_du_pdf(fichier) -> str:
    """Vérifie que le fichier est un PDF (extension, signature %PDF-) et lit son texte.

    Le type annoncé (Content-Type) n'est pas vérifié : l'appelant le choisit, et
    certains clients envoient un vrai PDF en application/octet-stream.
    """
    contenu = fichier.read()
    if not (fichier.filename or "").lower().endswith(".pdf") or not contenu.startswith(b"%PDF-"):
        raise ErreurEntree(415)
    try:
        with pymupdf.open(stream=contenu, filetype="pdf") as doc:
            return "\n".join(page.get_text() for page in doc).strip()
    except Exception:
        raise ErreurEntree(400)


def lire_entree() -> tuple[str, dict]:
    """Renvoie (texte, autres paramètres) depuis un PDF envoyé ou du JSON."""
    if "fichier" in request.files:
        texte, parametres = texte_du_pdf(request.files["fichier"]), request.form
    else:
        donnees = request.get_json(silent=True)
        if not isinstance(donnees, dict) or not isinstance(donnees.get("texte"), str):
            raise ErreurEntree(400)
        texte, parametres = donnees["texte"].strip(), donnees
    if not texte:
        raise ErreurEntree(422)
    return texte, parametres


@app.post("/choisir")
def route_choisir():
    texte = None
    try:
        texte, _ = lire_entree()
        choix, confiance, valide = choisir_avec_confiance(texte, MODELE, THINK)
    except ErreurEntree as e:
        noter(texte, e.code)
        return erreur(e.code)
    formulaire = choix.formulaire if valide else "aucun"
    noter(texte, 200, formulaire=formulaire, valide=valide)
    return jsonify({
        "statut": STATUT,
        "formulaire": formulaire,
        "confiance": round(confiance[formulaire], 3) if valide and confiance and formulaire in confiance else None,
    })


@app.post("/extraire")
def route_extraire():
    texte = None
    try:
        texte, parametres = lire_entree()
        formulaire = parametres.get("formulaire")
        if formulaire not in CHAMPS_PAR_FORMULAIRE:
            raise ErreurEntree(400)
        champs, valide = extraire(texte, formulaire, MODELE, THINK, delimiter=True)
    except ErreurEntree as e:
        noter(texte, e.code)
        return erreur(e.code)
    valeurs = champs.model_dump()
    problemes = verifier(formulaire, valeurs)
    if not valide:
        problemes.insert(0, "L'extraction n'a pas abouti : tous les champs sont à remplir.")
    questions = questions_manquantes(formulaire, valeurs)
    noter(texte, 200, formulaire=formulaire, valide=valide,
          champs_remplis=sum(v is not None for v in valeurs.values()), problemes=len(problemes))
    return jsonify({
        "statut": STATUT,
        "formulaire": formulaire,
        "champs": valeurs,
        "problemes": problemes,
        "questions": questions,
    })


def erreur(code: int):
    return jsonify({"erreur": MESSAGES.get(code, MESSAGES[500])}), code


@app.errorhandler(HTTPException)
def erreur_http(e: HTTPException):
    # 404, 405, 413 (MAX_CONTENT_LENGTH) : message fixe, sans la description de Werkzeug
    noter(None, e.code)
    return erreur(e.code if e.code in MESSAGES else 400)


@app.errorhandler(Exception)
def erreur_interne(e: Exception):
    # Modèle injoignable, bogue… : seul le type de l'exception va au journal
    noter(None, 500, exception=type(e).__name__)
    return erreur(500)


def configurer_journal():
    """Envoie le journal dans le fichier JOURNAL (une seule fois)."""
    if not any(isinstance(g, logging.FileHandler) for g in journal.handlers):
        gestionnaire = logging.FileHandler(JOURNAL, encoding="utf-8")
        gestionnaire.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
        journal.addHandler(gestionnaire)
        journal.setLevel(logging.INFO)


def application():
    """Point d'entrée de gunicorn (gunicorn "api:application()") : l'app, journal configuré."""
    configurer_journal()
    return app


if __name__ == "__main__":
    configurer_journal()
    app.run(host="127.0.0.1", port=PORT, debug=False)
