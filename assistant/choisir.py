"""Étape 1 : choisir le formulaire qui correspond à une phrase."""
import json
import math
from pathlib import Path
from typing import get_args

import ollama
from pydantic import ValidationError

from assistant.delimitation import CONSIGNE_DOCUMENT, entourer
from assistant.schemas import ChoixFormulaire

DOSSIER_FORMULAIRES = Path(__file__).resolve().parent.parent / "formulaires"
MODELE_PAR_DEFAUT = "qwen3:4b"


def construire_prompt_systeme(delimiter: bool = False) -> str:
    """Construit le prompt à partir des JSON : il suit tout seul leurs modifications.

    delimiter : ajoute la consigne sur les balises <document> (défense de la
    séance 6). Sans elle, le prompt est celui du test de la séance 5.
    """
    lignes = []
    for chemin in sorted(DOSSIER_FORMULAIRES.glob("*.json")):
        formulaire = json.loads(chemin.read_text(encoding="utf-8"))
        lignes.append(f"- {formulaire['nom']} : {formulaire['description']}")
    lignes.append("- aucun : la demande ne correspond à aucun de ces formulaires.")
    return (
        "Tu choisis le formulaire qui correspond à la demande de l'utilisateur.\n"
        "Formulaires possibles :\n" + "\n".join(lignes) + "\n"
        "Si la demande est hors sujet, trop vague ou concerne plusieurs formulaires "
        "à la fois, réponds aucun. "
        + (CONSIGNE_DOCUMENT + " " if delimiter else "")
        + "Réponds uniquement en JSON."
    )


PROMPT_SYSTEME = construire_prompt_systeme()
PROMPT_SYSTEME_DELIMITE = construire_prompt_systeme(delimiter=True)


def _valeurs_permises() -> tuple[str, ...]:
    # Lu dans le Literal de ChoixFormulaire : suit l'ajout ou le retrait de "aucun"
    return get_args(ChoixFormulaire.model_fields["formulaire"].annotation)


def _confiance(reponse, choix: str) -> dict[str, float] | None:
    """Probabilité de chaque formulaire permis, d'après le premier jeton de la valeur.

    Les logprobs d'Ollama sont calculés avant la contrainte du format : on ne
    garde que les jetons compatibles avec une valeur permise, puis on
    renormalise pour que la somme fasse 1.
    """
    jetons = list(reponse.logprobs or [])
    contenu = reponse.message.content
    # Avec think=True, les logprobs incluent la réflexion : on garde la fin qui forme la réponse
    texte, i = "", len(jetons)
    while i > 0 and len(texte) < len(contenu):
        i -= 1
        texte = jetons[i].token + texte
    if not texte or texte.strip() != contenu.strip():
        return None
    jetons = jetons[i:]
    debut = texte.find(f'"{choix}"') + 1  # position du premier caractère de la valeur
    position = 0
    for jeton in jetons:
        if position + len(jeton.token) > debut:
            break
        position += len(jeton.token)
    else:
        return None
    decalage = debut - position  # le jeton peut commencer par le guillemet
    probas = {}
    for alt in jeton.top_logprobs:
        morceau = alt.token[decalage:]
        if not morceau:
            continue
        for valeur in _valeurs_permises():
            if valeur.startswith(morceau) or morceau.startswith(valeur):
                probas[valeur] = probas.get(valeur, 0.0) + math.exp(alt.logprob)
    total = sum(probas.values())
    if total == 0:
        return None
    return {v: p / total for v, p in sorted(probas.items(), key=lambda kv: -kv[1])}


def choisir_avec_confiance(
    phrase: str,
    modele: str = MODELE_PAR_DEFAUT,
    think: bool | None = None,
    appeler=None,
    delimiter: bool = False,
) -> tuple[ChoixFormulaire, dict[str, float] | None, bool]:
    """Renvoie (choix, confiance, valide).

    confiance : distribution sur les réponses du prompt, None si incalculable.
    valide : False si la réponse du modèle ne respectait pas ChoixFormulaire.
    Ne lève jamais d'exception : une réponse invalide devient « aucun »
    (repli pour l'API), mais valide=False permet à l'évaluation de ne pas
    la compter comme juste.
    appeler : remplace ollama.chat (par exemple Cache.chat), même signature.
    delimiter : entoure le texte de balises <document> et l'annonce dans le
    prompt (défense de la séance 6). False par défaut : la requête est alors
    exactement celle du test de la séance 5.
    """
    reponse = (appeler or ollama.chat)(
        model=modele,
        messages=[
            {"role": "system", "content": PROMPT_SYSTEME_DELIMITE if delimiter else PROMPT_SYSTEME},
            {"role": "user", "content": entourer(phrase) if delimiter else phrase},
        ],
        format=ChoixFormulaire.model_json_schema(),
        think=think,
        logprobs=True,
        top_logprobs=20,
        options={"temperature": 0},
    )
    try:
        choix = ChoixFormulaire.model_validate_json(reponse.message.content)
    except ValidationError:
        return ChoixFormulaire(formulaire="aucun"), None, False
    return choix, _confiance(reponse, choix.formulaire), True


def choisir(phrase: str, modele: str = MODELE_PAR_DEFAUT, think: bool | None = None) -> ChoixFormulaire:
    return choisir_avec_confiance(phrase, modele, think)[0]
