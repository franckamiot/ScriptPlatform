"""Fonctions Python appelables depuis les scénarios (action "call").

Exemple : {"action": "call", "function": "hooks.contacts:choisir_adresse",
           "args": {"adresse1": "{{Adresse1}}", "cp": "{{CP}}", "ville": "{{VILLE}}"}}
"""
from __future__ import annotations

import re
import time
import unicodedata

from playwright.sync_api import Page

CIVILITE = 'internal:role=combobox[name="Civilité"i]'
ADRESSE = 'internal:role=combobox[name="Adresse"i]'
# éléments d'une liste déroulante, du plus fiable au moins fiable
ITEMS_ADRESSE = ['[role="option"]', '[data-testid="dropdown-list-item-highlight"]', '[data-testid="dropdown-list-item-content"]']


# ───────────────────────────── Civilité ─────────────────────────────
def choisir_civilite(page: Page, code: str) -> None:
    """Choisit la civilité par son code (Mr, Mme, Mlle, DR…). Si le code est introuvable et qu'il s'agit
    d'« Autres », retombe sur l'option dont le code ou le libellé contient « autre » / « other »."""
    page.locator(CIVILITE).click()
    options = page.locator('[data-testid^="select-option-"]')
    options.first.wait_for(state="visible")
    candidats = [page.locator(f'[data-testid="select-option-{code}"]')]
    if re.fullmatch(r"autres?|other", code.strip(), re.I):
        candidats += [
            options.filter(has_text=re.compile(r"autre|other", re.I)),
            page.locator('[data-testid^="select-option-"][data-testid*="autre" i], [data-testid^="select-option-"][data-testid*="other" i]'),
        ]
    for c in candidats:
        if c.count():
            c.first.click()
            return
    dispo = [o.get_attribute("data-testid") for o in options.all()]
    raise AssertionError(f"civilité '{code}' introuvable. Options proposées : {dispo}")


# ───────────────────────────── Adresse ─────────────────────────────
def _tokens(s: str) -> list[str]:
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", " ", s).split()


def _ratio(wanted: list[str], text_tokens: set[str]) -> float:
    return sum(t in text_tokens for t in wanted) / len(wanted) if wanted else 1.0


def meilleur_choix(suggestions: list[str], adresse1: str, cp: str, ville: str) -> int | None:
    """Index de la suggestion qui contient à la fois l'adresse, le code postal et la ville (sinon None).

    Comparaison sans accents ni casse ni ponctuation. Exigé : CP présent, ≥ 60 % des mots de l'adresse,
    ≥ 50 % des mots de la ville (« Paris 19 » est reconnu dans « 75019 Paris »).
    """
    rue, v = _tokens(adresse1), _tokens(ville)
    cp = re.sub(r"\D", "", cp or "")
    best, best_score = None, 0.0
    for i, text in enumerate(suggestions):
        toks = set(_tokens(text))
        cp_ok = (not cp) or cp in toks
        r_rue, r_ville = _ratio(rue, toks), _ratio(v, toks)
        if cp_ok and r_rue >= 0.6 and r_ville >= 0.5:
            score = 3 * bool(cp) + r_rue + r_ville
            if score > best_score:
                best, best_score = i, score
    return best


def choisir_adresse(page: Page, adresse1: str, cp: str, ville: str, timeout: float = 12.0) -> None:
    """Saisit « adresse1 » dans le champ Adresse, lit les suggestions (qui arrivent avec un délai) et clique celle
    qui correspond à adresse1 + CP + ville. Si l'adresse seule ne la fait pas apparaître (rue répandue : le portail
    ne renvoie que quelques villes), refait la saisie avec « adresse1 CP ville » pour affiner. Échoue en listant
    les dernières suggestions reçues. Adresse vide = rien à faire."""
    if not adresse1.strip():
        return
    champ = page.locator(ADRESSE)
    saisies = [adresse1.strip(), " ".join(x.strip() for x in (adresse1, cp, ville) if x.strip())]
    derniers: list[str] = []
    for n, saisie in enumerate(dict.fromkeys(saisies)):  # 2e saisie seulement si différente
        champ.click()
        champ.fill("")
        champ.fill(saisie)
        fin = time.time() + timeout
        derniere, depuis = None, time.time()
        while time.time() < fin:
            for sel in ITEMS_ADRESSE:
                items = page.locator(sel).filter(visible=True)
                textes = [t.strip() for t in items.all_inner_texts()]
                if not any(textes):
                    continue
                derniers = [t for t in textes if t]
                i = meilleur_choix(textes, adresse1, cp, ville)
                if i is not None and items.nth(i).inner_text().strip() == textes[i]:  # liste inchangée entre-temps
                    items.nth(i).click()
                    return
                if textes != derniere:
                    derniere, depuis = textes, time.time()
            if derniere is not None and time.time() - depuis > 3:
                break  # liste stable sans correspondance : inutile d'attendre davantage, on affine
            page.wait_for_timeout(300)
    if not derniers:
        raise AssertionError(f"adresse '{adresse1}' : aucune suggestion affichée (sélecteurs: {ITEMS_ADRESSE})")
    raise AssertionError(
        f"adresse introuvable pour '{adresse1} / {cp} / {ville}'. Dernières suggestions reçues :\n  - " + "\n  - ".join(derniers)
    )
