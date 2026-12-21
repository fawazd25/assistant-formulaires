"""Cache des appels au modèle : clé (modèle, empreinte de l'entrée), valeur = sortie du modèle.

L'empreinte couvre toute la requête (messages, schéma, think, options) : changer
le prompt ou le schéma donne une nouvelle clé, donc un nouvel appel. Une fois une
sortie en cache, les relances la relisent au lieu de rappeler le modèle, et les
résultats publiés ne bougent plus.

La sortie gardée est la réponse complète d'Ollama, durées comprises : la latence
reste celle de l'appel d'origine, même quand la réponse vient du cache.
"""
import hashlib
import json
from pathlib import Path

import ollama


class Cache:
    def __init__(self, dossier: Path | str):
        self.dossier = Path(dossier)

    def chemin(self, requete: dict) -> Path:
        empreinte = hashlib.sha256(
            json.dumps(requete, sort_keys=True, ensure_ascii=False).encode("utf-8")
        ).hexdigest()
        modele = requete["model"].replace(":", "_").replace("/", "_")
        return self.dossier / modele / f"{empreinte}.json"

    def chat(self, **requete) -> ollama.ChatResponse:
        """Même signature que ollama.chat."""
        chemin = self.chemin(requete)
        if chemin.exists():
            return ollama.ChatResponse.model_validate(json.loads(chemin.read_text(encoding="utf-8"))["reponse"])
        reponse = ollama.chat(**requete)
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text(
            json.dumps({"requete": requete, "reponse": reponse.model_dump(mode="json")}, ensure_ascii=False, indent=1),
            encoding="utf-8",
        )
        return reponse
