"""Les versions de l'image Docker (requirements-api.txt) suivent celles de requirements.txt."""
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
PROPRES_A_L_IMAGE = {"gunicorn"}  # le serveur de l'image, inutile dans le .venv


def versions(fichier: str) -> dict[str, str]:
    lignes = (RACINE / fichier).read_text(encoding="utf-8").splitlines()
    return {nom.lower(): version for nom, _, version in (l.partition("==") for l in lignes if "==" in l)}


def test_image_et_venv_ont_les_memes_versions():
    image, venv = versions("requirements-api.txt"), versions("requirements.txt")
    differences = {nom: (v, venv.get(nom)) for nom, v in image.items()
                   if nom not in PROPRES_A_L_IMAGE and venv.get(nom) != v}
    assert differences == {}, f"requirements-api.txt diverge de requirements.txt : {differences}"
