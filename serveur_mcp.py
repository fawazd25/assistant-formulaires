"""Séance 7 : serveur MCP de l'assistant (SDK mcp 2.x, où FastMCP s'appelle MCPServer).

Le client MCP (par exemple Claude Desktop) mène la conversation et remplit le
brouillon ; le serveur ne fait qu'exposer les formulaires et les règles. Il
n'appelle aucun modèle : les règles restent dans assistant/regles.py, et
valider_brouillon renvoie un brouillon « à valider par un humain », jamais une
soumission.

Outils :
  lister_formulaires    les formulaires disponibles
  decrire_formulaire    les champs d'un formulaire (type, obligatoire, format, valeurs, question)
  valider_brouillon     les problèmes d'un brouillon et les questions qui restent
  valider_code_postal   le format A1A 1A1 (exemple du guide)

    python serveur_mcp.py     # transport stdio, lancé par le client MCP
"""
from typing import Any, Literal

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from assistant.regles import (
    DOSSIER_FORMULAIRES, STATUT_BROUILLON, charger_formulaire, code_postal_valide, questions_manquantes,
    verifier_brouillon,
)

FORMULAIRES = sorted(chemin.stem for chemin in DOSSIER_FORMULAIRES.glob("*.json"))
NomFormulaire = Literal[tuple(FORMULAIRES)]  # le client voit les noms permis dans le schéma de l'outil

mcp = MCPServer(
    "formulaires",
    instructions=(
        "Aide l'utilisateur à remplir un formulaire administratif. Trouve le formulaire avec "
        "lister_formulaires, lis ses champs avec decrire_formulaire, pose les questions des champs "
        "manquants sans inventer de valeur, puis appelle valider_brouillon et corrige ce qu'il signale. "
        "Le résultat est un brouillon à valider par un humain : ne dis jamais qu'il a été soumis."
    ),
)


def _formulaire(nom: str) -> dict:
    # ToolError : son message va au client, qui peut se corriger. Toute autre
    # exception reste sur le serveur, et le client ne lit qu'une erreur générique.
    if nom not in FORMULAIRES:
        raise ToolError(f"Formulaire inconnu : « {nom} ». Formulaires disponibles : {', '.join(FORMULAIRES)}.")
    return charger_formulaire(nom)


@mcp.tool()
def lister_formulaires() -> list[dict[str, str]]:
    """Liste les formulaires disponibles : nom, titre et à quoi sert chacun."""
    return [
        {"nom": f["nom"], "titre": f["titre"], "description": f["description"]}
        for f in map(charger_formulaire, FORMULAIRES)
    ]


@mcp.tool()
def decrire_formulaire(formulaire: NomFormulaire) -> dict[str, Any]:
    """Décrit les champs d'un formulaire : type, obligatoire, format attendu, valeurs permises, question à poser."""
    return _formulaire(formulaire)


@mcp.tool()
def valider_brouillon(formulaire: NomFormulaire, valeurs: dict[str, Any]) -> dict[str, Any]:
    """Vérifie un brouillon avec les règles du formulaire.

    valeurs : nom du champ -> valeur (null pour un champ inconnu). Les dates
    sont au format AAAA-MM-JJ et le montant est un nombre. Renvoie les
    problèmes à corriger et les questions des champs obligatoires encore vides.
    Le brouillon reste à valider par un humain : rien n'est soumis.
    """
    _formulaire(formulaire)
    problemes = verifier_brouillon(formulaire, valeurs)
    questions = questions_manquantes(formulaire, valeurs)
    return {
        "statut": STATUT_BROUILLON,
        "formulaire": formulaire,
        "complet": not problemes and not questions,
        "problemes": problemes,
        "questions": questions,
    }


@mcp.tool()
def valider_code_postal(code: str) -> bool:
    """Vérifie le format d'un code postal canadien (A1A 1A1, majuscules, une espace)."""
    return code_postal_valide(code)


if __name__ == "__main__":
    mcp.run()
