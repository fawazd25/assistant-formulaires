"""Tests du cache des appels au modèle, avec Ollama simulé."""
from unittest import mock

import ollama

from assistant.cache import Cache

REQUETE = {"model": "qwen3:4b", "messages": [{"role": "user", "content": "bonjour"}], "options": {"temperature": 0}}


def reponse(contenu):
    return ollama.ChatResponse(model="qwen3:4b", message={"role": "assistant", "content": contenu},
                               total_duration=2_000_000_000, load_duration=500_000_000)


def test_deuxieme_appel_relu_dans_le_cache(tmp_path):
    cache = Cache(tmp_path)
    with mock.patch.object(ollama, "chat", return_value=reponse("salut")) as chat:
        r1 = cache.chat(**REQUETE)
        r2 = cache.chat(**REQUETE)
    assert chat.call_count == 1
    assert r1 == r2 and r2.message.content == "salut"
    assert r2.total_duration == 2_000_000_000  # la latence d'origine est gardée


def test_cle_depend_du_modele_et_de_l_entree(tmp_path):
    cache = Cache(tmp_path)
    autre_texte = {**REQUETE, "messages": [{"role": "user", "content": "bonsoir"}]}
    autre_modele = {**REQUETE, "model": "llama3.2:3b"}
    chemins = {cache.chemin(REQUETE), cache.chemin(autre_texte), cache.chemin(autre_modele)}
    assert len(chemins) == 3
    assert cache.chemin(autre_modele).parent.name == "llama3.2_3b"
    assert cache.chemin(dict(reversed(list(REQUETE.items())))) == cache.chemin(REQUETE)  # ordre des clés indifférent
