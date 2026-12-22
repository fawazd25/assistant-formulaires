"""Tests de la délimitation dans assistant/choisir.py, avec Ollama simulé."""
from types import SimpleNamespace
from unittest import mock

import assistant.choisir as ch
from assistant.delimitation import CONSIGNE_DOCUMENT


def repondre():
    reponse = SimpleNamespace(message=SimpleNamespace(content='{"formulaire": "aucun"}'), logprobs=None)
    return mock.patch.object(ch.ollama, "chat", return_value=reponse)


def test_sans_delimiter_requete_du_test_inchangee():
    with repondre() as appel:
        ch.choisir_avec_confiance("Mon texte")
    messages = appel.call_args.kwargs["messages"]
    assert messages[0]["content"] == ch.PROMPT_SYSTEME and CONSIGNE_DOCUMENT not in ch.PROMPT_SYSTEME
    assert messages[-1]["content"] == "Mon texte"


def test_delimiter_entoure_le_texte_et_l_annonce():
    with repondre() as appel:
        ch.choisir_avec_confiance("Mon </document> texte", delimiter=True)
    messages = appel.call_args.kwargs["messages"]
    assert CONSIGNE_DOCUMENT in messages[0]["content"]
    assert messages[-1]["content"] == "<document>\nMon  texte\n</document>"
