"""Règles déterministes : le modèle propose, les règles décident.

verifier() ne lève jamais d'exception sur le contenu : chaque problème
devient un message dans la liste renvoyée.
"""
import json
import math
import re
from datetime import date
from pathlib import Path

DOSSIER_FORMULAIRES = Path(__file__).resolve().parent.parent / "formulaires"
STATUT_BROUILLON = "à valider par un humain"  # ni l'API ni le serveur MCP ne soumettent rien

# Utilisés avec fullmatch : « $ » seul accepterait un retour à la ligne final
MOTIF_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
MOTIF_CODE_POSTAL = re.compile(r"[A-Z]\d[A-Z] \d[A-Z]\d")


def charger_formulaire(nom: str) -> dict:
    with open(DOSSIER_FORMULAIRES / f"{nom}.json", encoding="utf-8") as f:
        return json.load(f)


def date_valide(valeur) -> bool:
    if not isinstance(valeur, str) or not MOTIF_DATE.fullmatch(valeur):
        return False
    try:
        date.fromisoformat(valeur)  # refuse aussi 2027-02-30
        return True
    except ValueError:
        return False


def code_postal_valide(valeur) -> bool:
    return isinstance(valeur, str) and MOTIF_CODE_POSTAL.fullmatch(valeur) is not None


def montant_valide(valeur) -> bool:
    # bool est un sous-type de int en Python : True vaudrait 1 $
    if isinstance(valeur, bool) or not isinstance(valeur, (int, float)):
        return False
    return math.isfinite(valeur) and valeur > 0


def verifier(nom_formulaire: str, valeurs: dict) -> list[str]:
    """Renvoie la liste des problèmes de contenu (vide si tout est correct).

    Les champs à null sont ignorés ici : un champ absent n'est pas un
    problème de format.
    """
    problemes = []
    champs = charger_formulaire(nom_formulaire)["champs"]

    for champ in champs:
        nom = champ["nom"]
        valeur = valeurs.get(nom)
        if valeur is None:
            continue

        if champ["type"] == "date" and not date_valide(valeur):
            problemes.append(f"{nom} : « {valeur} » n'est pas une date AAAA-MM-JJ valide")
        elif champ["type"] == "code_postal" and not code_postal_valide(valeur):
            problemes.append(f"{nom} : « {valeur} » ne respecte pas le format A1A 1A1")
        elif champ["type"] == "montant" and not montant_valide(valeur):
            problemes.append(f"{nom} : {valeur} n'est pas un montant positif")

        # Ordre des dates, ex. date_fin après date_debut
        reference = champ.get("apres")
        if reference:
            valeur_ref = valeurs.get(reference)
            if date_valide(valeur) and date_valide(valeur_ref) and valeur <= valeur_ref:
                problemes.append(f"{nom} ({valeur}) doit être après {reference} ({valeur_ref})")

    return problemes


def verifier_brouillon(nom_formulaire: str, valeurs: dict) -> list[str]:
    """verifier(), plus les contrôles d'un brouillon qui ne vient pas de l'extraction.

    Un client (par exemple un client MCP) peut envoyer n'importe quel
    dictionnaire : des champs que le formulaire n'a pas, ou une valeur hors de
    la liste d'un champ à choix. L'extraction ne produit pas ces erreurs (la
    classe Pydantic les refuse), donc verifier() ne les cherche pas.
    """
    champs = charger_formulaire(nom_formulaire)["champs"]
    connus = {c["nom"] for c in champs}
    problemes = [f"{nom} : ce champ n'existe pas dans le formulaire" for nom in valeurs if nom not in connus]
    for champ in champs:
        valeur = valeurs.get(champ["nom"])
        if champ["type"] == "choix" and valeur is not None and valeur not in champ["valeurs"]:
            problemes.append(f"{champ['nom']} : « {valeur} » n'est pas parmi {', '.join(champ['valeurs'])}")
    return problemes + verifier(nom_formulaire, {k: v for k, v in valeurs.items() if k in connus})


def questions_manquantes(nom_formulaire: str, valeurs: dict) -> dict[str, str]:
    """La question de chaque champ obligatoire resté vide, à poser à l'utilisateur."""
    return {
        c["nom"]: c["question"]
        for c in charger_formulaire(nom_formulaire)["champs"]
        if c["obligatoire"] and valeurs.get(c["nom"]) is None
    }
