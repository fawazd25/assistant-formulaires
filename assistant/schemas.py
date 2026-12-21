"""Forme des réponses attendues du modèle.

Les classes ne décrivent que la forme (types, Optional, Literal) : elles ne
lèvent jamais d'exception sur le contenu. Les vérifications de contenu
(formats, montant positif, ordre des dates) sont dans regles.py.
"""
from typing import Literal, Optional
from pydantic import BaseModel, Field


class ChoixFormulaire(BaseModel):
    formulaire: Literal[
        "changement_adresse", "demande_acces", "incident", "remboursement", "aucun"
    ] = Field(description="Le formulaire qui correspond à la demande, ou aucun")


class ChampsAdresse(BaseModel):
    nom_complet: Optional[str] = Field(None, description="null si absent du texte")
    nouvelle_adresse: Optional[str] = Field(None, description="null si absente du texte")
    code_postal: Optional[str] = Field(None, description="Lettre, chiffre, lettre, une espace, chiffre, lettre, chiffre (majuscules), null si absent")
    date_effet: Optional[str] = Field(None, description="AAAA-MM-JJ, null si absente")
    ancienne_adresse: Optional[str] = Field(None, description="null si absente du texte")
    telephone: Optional[str] = Field(None, description="null si absent du texte")


class ChampsAcces(BaseModel):
    nom_complet: Optional[str] = Field(None, description="null si absent du texte")
    systeme: Optional[str] = Field(None, description="null si absent du texte")
    niveau_acces: Optional[Literal["lecture", "ecriture", "administrateur"]] = Field(
        None, description="null si absent du texte"
    )
    date_debut: Optional[str] = Field(None, description="AAAA-MM-JJ, null si absente")
    date_fin: Optional[str] = Field(None, description="AAAA-MM-JJ, null si absente")
    justification: Optional[str] = Field(None, description="null si absente du texte")


class ChampsIncident(BaseModel):
    nom_complet: Optional[str] = Field(None, description="null si absent du texte")
    date_incident: Optional[str] = Field(None, description="AAAA-MM-JJ, null si absente")
    lieu: Optional[str] = Field(None, description="null si absent du texte")
    description: Optional[str] = Field(None, description="null si absente du texte")
    gravite: Optional[Literal["faible", "moyenne", "elevee"]] = Field(
        None, description="null si absente du texte"
    )
    blesses: Optional[Literal["oui", "non"]] = Field(
        None, description="null si non mentionné"
    )


class ChampsRemboursement(BaseModel):
    nom_complet: Optional[str] = Field(None, description="null si absent du texte")
    montant: Optional[float] = Field(None, description="En dollars, null si absent")
    date_depense: Optional[str] = Field(None, description="AAAA-MM-JJ, null si absente")
    motif: Optional[str] = Field(None, description="null si absent du texte")
    categorie: Optional[
        Literal["transport", "repas", "hebergement", "materiel", "autre"]
    ] = Field(None, description="null si absente du texte")
    numero_facture: Optional[str] = Field(None, description="null si absent du texte")


# Nom du formulaire (clé "nom" des JSON) -> classe de ses champs
CHAMPS_PAR_FORMULAIRE: dict[str, type[BaseModel]] = {
    "changement_adresse": ChampsAdresse,
    "demande_acces": ChampsAcces,
    "incident": ChampsIncident,
    "remboursement": ChampsRemboursement,
}
