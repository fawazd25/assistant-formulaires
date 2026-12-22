"""Séance 6, vérification de l'API avec un vrai serveur et le vrai modèle.

1. Un fichier de plus de 2 Mo est refusé avec le code 413.
2. Après l'envoi des 10 phrases et des 5 PDF de réglage, le journal ne contient
   aucun des noms inventés, ni aucune autre valeur de ces documents ou des
   réponses de l'API.

Le script lance api.py, envoie les requêtes, arrête le serveur et lit
journal_api.log (supprimé avant le lancement). Il n'envoie que des documents
de réglage.

    python verifier_api.py
"""
import json
import subprocess
import sys
import time
from pathlib import Path

import httpx

import api

URL = f"http://127.0.0.1:{api.PORT}"
JOURNAL = Path(api.JOURNAL)


def documents_de_reglage() -> list[tuple[str, str, dict, dict]]:
    """(id, route, requête, valeurs vraies) : 10 phrases puis 5 PDF.

    Les phrases hors sujet (formulaire « aucun ») vont à /choisir, que /extraire refuse.
    """
    split = json.loads(Path("donnees/split.json").read_text(encoding="utf-8"))
    phrases = {}
    for ligne in Path("donnees/phrases.jsonl").read_text(encoding="utf-8").splitlines():
        d = json.loads(ligne)
        phrases[d["id"]] = d
    docs = []
    for i in split["reglage"]:
        d = phrases[i]
        route = "/choisir" if d["formulaire"] == "aucun" else "/extraire"
        docs.append((i, route, {"json": {"texte": d["phrase"], "formulaire": d["formulaire"]}}, d["valeurs"]))
    split_pdf = json.loads(Path("donnees/pdf/split.json").read_text(encoding="utf-8"))
    verite = json.loads(Path("donnees/pdf/verite.json").read_text(encoding="utf-8"))
    for i in split_pdf["reglage"]:
        v = verite[i]
        contenu = (Path("donnees/pdf") / v["fichier"]).read_bytes()
        docs.append((i, "/extraire", {"files": {"fichier": (v["fichier"], contenu, "application/pdf")},
                         "data": {"formulaire": v["formulaire"]}}, v["valeurs"]))
    return docs


def attendre_serveur(serveur: subprocess.Popen):
    """Attend notre serveur ; s'arrête s'il meurt (port déjà pris par un autre programme)."""
    for _ in range(50):
        if serveur.poll() is not None:
            raise SystemExit(f"api.py s'est arrêté au démarrage : le port {api.PORT} est sans doute déjà pris.")
        try:
            r = httpx.get(URL + "/", timeout=1)
        except httpx.TransportError:
            time.sleep(0.2)
            continue
        # Notre API répond 404 en JSON sur « / » ; un autre programme sur le port, non
        est_json = r.headers.get("content-type", "").startswith("application/json")
        if serveur.poll() is None and r.status_code == 404 and est_json and r.json() == {"erreur": api.MESSAGES[404]}:
            return
        raise SystemExit(f"Un autre programme répond sur le port {api.PORT}.")
    raise SystemExit("Le serveur ne démarre pas.")


def main():
    JOURNAL.unlink(missing_ok=True)
    serveur = subprocess.Popen([sys.executable, "api.py"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        attendre_serveur(serveur)

        # 1. Fichier trop gros : un PDF valide au début, gonflé au-delà de 2 Mo
        gros = b"%PDF-1.7\n" + b"0" * (api.TAILLE_MAX + 1)
        try:
            r = httpx.post(URL + "/choisir", files={"fichier": ("gros.pdf", gros, "application/pdf")}, timeout=30)
            print(f"1. fichier de {len(gros)} octets : code {r.status_code}, réponse {r.text.strip()}")
            gros_refuse = r.status_code == 413
        except httpx.TransportError as e:
            print(f"1. fichier trop gros : connexion coupée sans réponse ({type(e).__name__})")
            gros_refuse = False

        # 2. Documents de réglage : on garde toutes les valeurs envoyées et reçues
        sensibles = set()
        for identifiant, route, requete, valeurs in documents_de_reglage():
            r = httpx.post(URL + route, timeout=120, **requete)
            print(f"   {identifiant} {route} : code {r.status_code}")
            recues = r.json().get("champs", {}) if r.status_code == 200 else {}
            for v in list(valeurs.values()) + list(recues.values()):
                if isinstance(v, str) and len(v) >= 4:
                    sensibles.add(v)
                elif isinstance(v, (int, float)) and not isinstance(v, bool):
                    sensibles.add(str(v))
            if "json" in requete:
                sensibles.add(requete["json"]["texte"])
    finally:
        serveur.terminate()
        serveur.wait()

    contenu = JOURNAL.read_text(encoding="utf-8")
    trouvees = sorted(s for s in sensibles if s in contenu)
    noms = sorted(s for s in sensibles if s in {v for _, _, _, val in documents_de_reglage()
                                               for k, v in val.items() if k == "nom_complet"})
    print(f"\n2. journal : {len(contenu.splitlines())} lignes, {len(sensibles)} valeurs cherchées "
          f"dont {len(noms)} noms ; trouvées : {trouvees or 'aucune'}")
    print(f"\nFichier trop gros refusé en 413 : {'oui' if gros_refuse else 'NON'}")
    lignes = len(contenu.splitlines())
    attendues = 2 + len(documents_de_reglage())  # démarrage (« / »), fichier trop gros, documents
    print(f"Journal non vide (une ligne par requête, {attendues} attendues) : {'oui' if lignes == attendues else 'NON'}")
    print(f"Journal sans nom ni valeur : {'oui' if lignes and not trouvees else 'NON'}")


if __name__ == "__main__":
    main()
