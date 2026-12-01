"""Tests unitaires (sans navigateur) : mappings CSV et choix de l'adresse parmi les suggestions."""
import pytest

from core.scenario import apply_mappings
from hooks.contacts import meilleur_choix

TITRE = {"Monsieur": "Mr", "Madame": "Mme", "Mademoiselle": "Mlle", "Docteur": "DR", "*": "Autres"}


@pytest.mark.parametrize("valeur,attendu", [
    ("Monsieur", "Mr"), ("madame", "Mme"), ("MADEMOISELLE", "Mlle"), ("Docteur", "DR"),
    ("Professeur", "Autres"), ("", "Autres"),
])
def test_mapping_titre(valeur, attendu):
    assert apply_mappings({"Titre": valeur}, {"Titre": TITRE})["Titre"] == attendu


def test_mapping_sans_joker_echoue():
    with pytest.raises(ValueError, match="non prévue"):
        apply_mappings({"Titre": "Madame"}, {"Titre": {"Monsieur": "Mr"}})


SUGGESTIONS = [
    "215 Rue de la Mairie 85480 Bournezeau",
    "215 La Menerie 85480 Bournezeau",
    "215 La Menerie 44000 Nantes",
]


def test_adresse_cp_et_ville_departagent():
    assert meilleur_choix(SUGGESTIONS, "215 la menerie", "85480", "Bournezeau") == 1
    assert meilleur_choix(SUGGESTIONS, "215 la menerie", "44000", "Nantes") == 2


@pytest.mark.parametrize("adresse1,cp,ville,suggestions,attendu", [
    ("15 BIS,RUE JULES ROMAINS", "75019", "Paris 19", ["15 Rue Jules Romains 75019 Paris", "15 Rue Jules Verne 75011 Paris"], 0),
    ("11 Rue Louis Braille", "33160", "Saint-médard-en-jalles", ["11 Rue Louis Braille 33160 Saint-Médard-en-Jalles"], 0),
    ("43 route de Châteaudun ", "41000 ", "Villebarou ", ["43 Route de Châteaudun 41000 Villebarou"], 0),
])
def test_adresses_du_csv(adresse1, cp, ville, suggestions, attendu):
    assert meilleur_choix(suggestions, adresse1, cp, ville) == attendu


def test_aucune_suggestion_valide():
    assert meilleur_choix(["10 Rue de la Paix 75002 Paris"], "215 la menerie", "85480", "Bournezeau") is None
    assert meilleur_choix([], "215 la menerie", "85480", "Bournezeau") is None


def test_suggestions_reelles_du_portail():
    """Liste réellement renvoyée par le portail pour « 215 la menerie » (accents et casse différents du CSV)."""
    reelles = ["215 la Ménerie 85480 Bournezeau", "La Menerie 35620 Ercé-en-Lamée", "La Menerie 35530 Noyal-sur-Vilaine",
               "La Mènerie 49220 Erdre-en-Anjou", "la Menerie 44110 Soudan"]
    assert meilleur_choix(reelles, "215 la menerie", "85480", "Bournezeau") == 0
    assert meilleur_choix(reelles, "la menerie", "44110", "Soudan") == 4


def test_alias_de_colonnes_et_remplacement_des_valeurs_saisies():
    import json
    from core.recorder import convert_jsonl, make_aliases, value_map

    aliases = make_aliases(["Prénom", "Mode paiement : 1 CB - 2 Chq", "N° de reçu", "Montant", "Mode paiement bis"])
    assert list(aliases) == ["Prénom", "Mode_paiement", "recu", "Montant", "Mode_paiement_2"]
    vm = value_map({"Prénom": "Richard", "Mode paiement : 1 CB - 2 Chq": "1", "N° de reçu": "", "Montant": "30",
                    "Mode paiement bis": "x"}, aliases)
    assert vm == {"Richard": "Prénom", "1": "Mode_paiement", "30": "Montant", "x": "Mode_paiement_2"}
    lignes = "\n".join(json.dumps(a) for a in [{"name": "fill", "selector": "#a", "text": " 30 "},
                                               {"name": "fill", "selector": "#b", "text": "libre"}])
    notes: list[str] = []
    steps, _ = convert_jsonl(lignes, values=vm, notes=notes, env={})
    assert [s["value"] for s in steps] == ["{{Montant}}", "libre"] and len(notes) == 1
