"""Tests de serveur_mcp.py, par un client MCP branché sur le serveur en mémoire."""
import anyio
from mcp import Client

import serveur_mcp


def appeler(outil: str, arguments: dict):
    async def principal():
        async with Client(serveur_mcp.mcp) as client:
            return await client.call_tool(outil, arguments)
    return anyio.run(principal)


def test_outils_exposes():
    async def principal():
        async with Client(serveur_mcp.mcp) as client:
            return {outil.name for outil in (await client.list_tools()).tools}
    assert anyio.run(principal) == {"lister_formulaires", "decrire_formulaire", "valider_brouillon",
                                    "valider_code_postal"}


def test_lister_formulaires():
    r = appeler("lister_formulaires", {})
    assert not r.is_error
    assert [f["nom"] for f in r.structured_content["result"]] == ["changement_adresse", "demande_acces",
                                                                   "incident", "remboursement"]


def test_decrire_formulaire_donne_les_questions():
    r = appeler("decrire_formulaire", {"formulaire": "remboursement"})
    champs = {c["nom"]: c for c in r.structured_content["champs"]}
    assert champs["montant"]["obligatoire"] is True
    assert champs["categorie"]["valeurs"] == ["transport", "repas", "hebergement", "materiel", "autre"]


def test_formulaire_inconnu_refuse():
    r = appeler("decrire_formulaire", {"formulaire": "inconnu"})
    assert r.is_error


def test_brouillon_avec_problemes_et_questions():
    r = appeler("valider_brouillon", {"formulaire": "remboursement",
                                      "valeurs": {"nom_complet": "Ana Silva", "montant": 0, "categorie": "taxi"}})
    resultat = r.structured_content
    assert resultat["statut"] == "à valider par un humain"
    assert resultat["complet"] is False
    assert "montant : 0 n'est pas un montant positif" in resultat["problemes"]
    assert any(p.startswith("categorie : « taxi »") for p in resultat["problemes"])
    assert set(resultat["questions"]) == {"date_depense", "motif"}


def test_brouillon_complet():
    valeurs = {"nom_complet": "Ana Silva", "montant": 42.5, "date_depense": "2027-03-10",
               "motif": "Taxi pour une réunion client", "categorie": "transport", "numero_facture": None}
    resultat = appeler("valider_brouillon", {"formulaire": "remboursement", "valeurs": valeurs}).structured_content
    assert resultat["complet"] is True and resultat["problemes"] == [] and resultat["questions"] == {}
    assert resultat["statut"] == "à valider par un humain"


def test_erreur_imprevue_sans_detail(monkeypatch):
    def plante(*_):
        raise RuntimeError("chemin secret /Users/...")
    monkeypatch.setattr(serveur_mcp, "verifier_brouillon", plante)
    r = appeler("valider_brouillon", {"formulaire": "incident", "valeurs": {}})
    assert r.is_error
    assert "secret" not in " ".join(c.text for c in r.content)


def test_valider_code_postal():
    assert appeler("valider_code_postal", {"code": "G1V 0A6"}).structured_content == {"result": True}
    assert appeler("valider_code_postal", {"code": "g1v0a6"}).structured_content == {"result": False}
