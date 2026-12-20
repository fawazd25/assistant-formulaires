"""Tests de assistant/pdf.py, sur des PDF créés dans un dossier temporaire."""
import pymupdf
import pytest

from assistant.pdf import texte_pdf


def creer_pdf(chemin, pages):
    doc = pymupdf.open()
    for texte in pages:
        page = doc.new_page()
        if texte:
            page.insert_text((72, 72), texte, fontsize=11)
    doc.save(chemin)


def test_texte_une_page_avec_accents(tmp_path):
    chemin = tmp_path / "a.pdf"
    creer_pdf(chemin, ["Changement d'adresse\nNom complet : Léa Tremblay\nCode postal : G1V 0A6"])
    assert texte_pdf(chemin) == "Changement d'adresse\nNom complet : Léa Tremblay\nCode postal : G1V 0A6"


def test_plusieurs_pages_dans_l_ordre(tmp_path):
    chemin = tmp_path / "b.pdf"
    creer_pdf(chemin, ["Page un", "Page deux"])
    texte = texte_pdf(chemin)
    assert "Page un" in texte and "Page deux" in texte
    assert texte.index("Page un") < texte.index("Page deux")


def test_page_sans_texte_donne_chaine_vide(tmp_path):
    chemin = tmp_path / "c.pdf"
    creer_pdf(chemin, [""])
    assert texte_pdf(chemin) == ""


def test_accepte_str_et_path(tmp_path):
    chemin = tmp_path / "d.pdf"
    creer_pdf(chemin, ["Bonjour"])
    assert texte_pdf(str(chemin)) == texte_pdf(chemin) == "Bonjour"


def test_fichier_absent_leve_une_erreur(tmp_path):
    with pytest.raises(Exception):
        texte_pdf(tmp_path / "absent.pdf")
