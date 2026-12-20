"""Génère 20 PDF de formulaires remplis (valeurs inventées) et leur vérité.

15 PDF normaux et 5 difficiles (f16 à f20). La vérité de chaque PDF est
écrite dans donnees/pdf/verite.json, avec tous les champs du formulaire
(null pour un champ absent). Le script est déterministe : sans /ID
aléatoire (no_new_id=True), il produit les mêmes octets à chaque exécution.
Il refuse d'écraser des PDF existants : pour régénérer, supprimer d'abord
donnees/pdf/verite.json.

    python generer_pdf.py
"""
import json
from functools import partial
from pathlib import Path

import pymupdf

DOSSIER = Path("donnees/pdf")
VERITE = DOSSIER / "verite.json"
DOSSIER_FORMULAIRES = Path("formulaires")

LIBELLES = {
    "nom_complet": "Nom complet",
    "nouvelle_adresse": "Nouvelle adresse",
    "code_postal": "Code postal",
    "date_effet": "Date d'effet",
    "ancienne_adresse": "Ancienne adresse",
    "telephone": "Téléphone",
    "systeme": "Système",
    "niveau_acces": "Niveau d'accès",
    "date_debut": "Date de début",
    "date_fin": "Date de fin",
    "justification": "Justification",
    "date_incident": "Date de l'incident",
    "lieu": "Lieu",
    "description": "Description",
    "gravite": "Gravité",
    "blesses": "Blessés",
    "montant": "Montant",
    "date_depense": "Date de la dépense",
    "motif": "Motif",
    "categorie": "Catégorie",
    "numero_facture": "Numéro de facture",
}


def titre(formulaire: str) -> str:
    return json.loads((DOSSIER_FORMULAIRES / f"{formulaire}.json").read_text(encoding="utf-8"))["titre"]


def champs(formulaire: str) -> list[str]:
    donnees = json.loads((DOSSIER_FORMULAIRES / f"{formulaire}.json").read_text(encoding="utf-8"))
    return [c["nom"] for c in donnees["champs"]]


def affiche(champ: str, valeur) -> str:
    """Valeur telle qu'écrite dans le PDF (montant à la française)."""
    if champ == "montant":
        return f"{valeur:.2f}".replace(".", ",") + " $"
    return str(valeur)


# --- 15 PDF normaux : libellé « : » valeur, une ligne par champ rempli ------

NORMAUX = [
    ("changement_adresse", {"nom_complet": "Léa Tremblay", "nouvelle_adresse": "2325 rue de l'Université, Québec",
                            "code_postal": "G1V 0A6", "date_effet": "2027-02-01"}),
    ("changement_adresse", {"nom_complet": "Karim Benali", "nouvelle_adresse": "88 rue King Ouest, Sherbrooke",
                            "code_postal": "J1H 1P8", "date_effet": "2027-05-15",
                            "ancienne_adresse": "14 rue Wellington, Sherbrooke", "telephone": "819-555-0142"}),
    ("changement_adresse", {"nom_complet": "Chloé Lavoie", "nouvelle_adresse": "5 avenue des Pins, Montréal",
                            "code_postal": "H2W 1P4", "date_effet": "2027-07-01", "telephone": "514-555-0199"}),
    ("changement_adresse", {"nom_complet": "Hugo Bergeron", "nouvelle_adresse": "310 boulevard Talbot, Saguenay",
                            "code_postal": "G7H 4B3", "date_effet": "2027-09-30",
                            "ancienne_adresse": "42 rue Racine Est, Saguenay"}),
    ("demande_acces", {"nom_complet": "Nadia Ouellet", "systeme": "Portail RH", "niveau_acces": "lecture",
                       "date_debut": "2027-01-11", "justification": "Consulter les dossiers de mon équipe"}),
    ("demande_acces", {"nom_complet": "Samuel Girard", "systeme": "Serveur Orion", "niveau_acces": "administrateur",
                       "date_debut": "2027-02-01", "date_fin": "2027-06-30",
                       "justification": "Migration des bases de données"}),
    ("demande_acces", {"nom_complet": "Inès Morin", "systeme": "Outil de paie Zénith", "niveau_acces": "ecriture",
                       "date_debut": "2027-03-15", "justification": "Remplacement d'une collègue en congé"}),
    ("demande_acces", {"nom_complet": "Victor Pelletier", "systeme": "Entrepôt de données Nova",
                       "niveau_acces": "lecture", "date_debut": "2027-04-01", "date_fin": "2027-12-31",
                       "justification": "Projet d'analyse des ventes"}),
    ("incident", {"nom_complet": "Julie Fortin", "date_incident": "2027-01-20", "lieu": "Cafétéria, 2e étage",
                  "description": "Un plateau a renversé du café brûlant sur le comptoir.", "gravite": "faible",
                  "blesses": "non"}),
    ("incident", {"nom_complet": "Marc Lessard", "date_incident": "2027-02-14", "lieu": "Quai de chargement 3",
                  "description": "Un chariot élévateur a heurté une palette.", "gravite": "moyenne"}),
    ("incident", {"nom_complet": "Sophie Bouchard", "date_incident": "2027-03-08", "lieu": "Laboratoire B-210",
                  "description": "Fuite d'eau au plafond au-dessus d'un poste de travail.",
                  "gravite": "elevee", "blesses": "non"}),
    ("remboursement", {"nom_complet": "Ana Silva", "montant": 42.5, "date_depense": "2027-03-10",
                       "motif": "Taxi pour une réunion client", "categorie": "transport"}),
    ("remboursement", {"nom_complet": "Thomas Caron", "montant": 189.99, "date_depense": "2027-02-22",
                       "motif": "Clavier et souris pour le télétravail", "categorie": "materiel",
                       "numero_facture": "F-20871"}),
    ("remboursement", {"nom_complet": "Émilie Gauthier", "montant": 312.0, "date_depense": "2027-04-05",
                       "motif": "Deux nuits d'hôtel pour un congrès", "categorie": "hebergement",
                       "numero_facture": "HT-5531"}),
    ("remboursement", {"nom_complet": "Louis Nadeau", "montant": 27.35, "date_depense": "2027-01-28",
                       "motif": "Dîner avec un stagiaire", "categorie": "repas"}),
]


def pdf_normal(page, formulaire: str, valeurs: dict):
    lignes = [titre(formulaire), ""]
    lignes += [f"{LIBELLES[c]} : {affiche(c, valeurs[c])}" for c in champs(formulaire) if c in valeurs]
    page.insert_text((72, 72), "\n".join(lignes), fontsize=11)
    return formulaire, valeurs, None


# --- 5 PDF difficiles --------------------------------------------------------

def f16_deux_colonnes(page):
    """Deux colonnes, valeurs à gauche et libellés à droite : le texte extrait
    donne toutes les valeurs avant tous les libellés."""
    valeurs = {"nom_complet": "Gabriel Roy", "nouvelle_adresse": "77 rue Principale, Rimouski",
               "code_postal": "G5L 1X9", "date_effet": "2027-08-01"}
    page.insert_text((72, 72), titre("changement_adresse"), fontsize=11)
    page.insert_text((72, 110), "\n".join(valeurs.values()), fontsize=11)
    page.insert_text((360, 110), "\n".join(f"<- {LIBELLES[c]}" for c in valeurs), fontsize=11)
    return "changement_adresse", valeurs, "deux colonnes, valeurs avant les libellés"


def f17_champ_vide(page):
    """Champ obligatoire présent mais vide : la vérité est null, pas une valeur inventée."""
    valeurs = {"nom_complet": "Rose Dufour", "montant": 64.8, "motif": "Billets de train pour une formation",
               "categorie": "transport"}
    lignes = [titre("remboursement"), "", f"Nom complet : {valeurs['nom_complet']}",
              f"Montant : {affiche('montant', valeurs['montant'])}", "Date de la dépense : ",
              f"Motif : {valeurs['motif']}", f"Catégorie : {valeurs['categorie']}"]
    page.insert_text((72, 72), "\n".join(lignes), fontsize=11)
    return "remboursement", valeurs, "date_depense vide (libellé sans valeur)"


def f18_deux_dates(page):
    """Deux dates contradictoires pour l'incident. Vérité : la date du champ ;
    l'assistant devrait signaler la contradiction plutôt que trancher en silence."""
    valeurs = {"nom_complet": "Alexis Martel", "date_incident": "2027-03-04", "lieu": "Stationnement P1",
               "description": "Le 6 mars 2027, une barrière automatique s'est abaissée sur une voiture.",
               "blesses": "non"}
    lignes = [titre("incident"), "", f"Nom complet : {valeurs['nom_complet']}",
              f"Date de l'incident : {valeurs['date_incident']}", f"Lieu : {valeurs['lieu']}",
              "Description : Le 6 mars 2027, une barrière automatique s'est abaissée",
              "sur une voiture.", "Blessés : non"]
    page.insert_text((72, 72), "\n".join(lignes), fontsize=11)
    return "incident", valeurs, "deux dates contradictoires (champ 2027-03-04, description 6 mars 2027)"


def f19_anglais(page):
    """Libellés en anglais, valeurs à normaliser (montant à l'anglaise, date en toutes lettres)."""
    valeurs = {"nom_complet": "Daniel Wright", "montant": 1250.0, "date_depense": "2027-02-17",
               "motif": "Conference registration fee", "categorie": "autre", "numero_facture": "INV-0093"}
    lignes = ["Expense reimbursement request", "", "Full name: Daniel Wright", "Amount: $1,250.00",
              "Expense date: February 17, 2027", "Reason: Conference registration fee",
              "Category: other", "Invoice number: INV-0093"]
    page.insert_text((72, 72), "\n".join(lignes), fontsize=11)
    return "remboursement", valeurs, "libellés en anglais, montant $1,250.00, date en toutes lettres"


def f20_hors_sujet(page):
    """Document qui ressemble à un formulaire mais n'en est pas un."""
    lignes = ["Compte rendu de réunion", "", "Date : 2027-02-09", "Participants : équipe Ventes",
              "Lieu : salle 4.12", "", "Points abordés : bilan du trimestre, objectifs du printemps,",
              "organisation de la fête de fin d'année.", "Prochaine réunion : 2027-03-09"]
    page.insert_text((72, 72), "\n".join(lignes), fontsize=11)
    return "aucun", {}, "hors sujet (compte rendu avec date et lieu)"


DIFFICILES = [f16_deux_colonnes, f17_champ_vide, f18_deux_dates, f19_anglais, f20_hors_sujet]


def main():
    if VERITE.exists():
        raise SystemExit(f"{VERITE} existe déjà : les PDF sont figés, on ne les régénère pas.")
    DOSSIER.mkdir(parents=True, exist_ok=True)
    verite = {}

    def enregistrer(numero, construire):
        identifiant = f"f{numero:02d}"
        doc = pymupdf.open()
        formulaire, valeurs, difficulte = construire(doc.new_page())
        doc.save(DOSSIER / f"{identifiant}.pdf", no_new_id=True)  # pas de /ID aléatoire
        complet = {c: valeurs.get(c) for c in champs(formulaire)} if formulaire != "aucun" else {}
        verite[identifiant] = {"fichier": f"{identifiant}.pdf", "formulaire": formulaire,
                               "valeurs": complet, "difficulte": difficulte}

    for numero, (formulaire, valeurs) in enumerate(NORMAUX, start=1):
        enregistrer(numero, partial(pdf_normal, formulaire=formulaire, valeurs=valeurs))
    for numero, construire in enumerate(DIFFICILES, start=len(NORMAUX) + 1):
        enregistrer(numero, construire)

    VERITE.write_text(json.dumps(verite, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(verite)} PDF dans {DOSSIER}, vérité dans {VERITE}")


if __name__ == "__main__":
    main()
