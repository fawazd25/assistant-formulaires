"""Lecture du texte d'un PDF avec PyMuPDF."""
from pathlib import Path

import pymupdf


def texte_pdf(chemin: str | Path) -> str:
    """Renvoie le texte de toutes les pages du PDF, dans l'ordre.

    Un PDF scanné (une image sans couche de texte) donne une chaîne vide :
    il faudrait de l'OCR, que ce projet ne fait pas.
    """
    with pymupdf.open(chemin) as doc:
        return "\n".join(page.get_text() for page in doc).strip()
