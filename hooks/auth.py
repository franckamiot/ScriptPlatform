"""Connexion au portail (écran de choix d'organisation + formulaire d'identification)."""
from __future__ import annotations

import time

from playwright.sync_api import Page

# page "connecté" : la barre latérale existe
CONNECTE = 'internal:testid=[data-testid="sidebar-item-contacts"s]'
USER = 'input[name="username"], #username, input[type="email"]'
PWD = 'input[name="password"], #password, input[type="password"]'
SUBMIT = '#kc-login, button[type="submit"], input[type="submit"]'


def _visible(page: Page, sel: str):
    loc = page.locator(sel).filter(visible=True)
    return loc.first if loc.count() else None


def connexion(page: Page, organisation: str, user: str, password: str, timeout: float = 60.0) -> None:
    """Se connecte quel que soit l'ordre des écrans : choix d'organisation (`organisation` = sélecteur de la carte),
    identifiant et mot de passe (sur un seul écran ou deux). S'arrête dès que la page connectée est visible."""
    fin = time.time() + timeout
    org_choisie, soumissions = False, 0
    while time.time() < fin:
        if page.locator(CONNECTE).filter(visible=True).count():
            return
        carte = _visible(page, organisation)
        champ_user, champ_pwd = _visible(page, USER), _visible(page, PWD)
        if carte is not None and not org_choisie:
            carte.click()
            org_choisie = True
        elif champ_user is not None or champ_pwd is not None:
            if soumissions >= 3:
                raise AssertionError(f"connexion refusée après {soumissions} essais (identifiants incorrects ?) — url: {page.url}")
            if champ_user is not None:
                champ_user.fill(user)
            if champ_pwd is not None:
                champ_pwd.fill(password)
            bouton = _visible(page, SUBMIT)
            if bouton is not None:
                bouton.click()
            else:
                (champ_pwd or champ_user).press("Enter")
            soumissions += 1
        page.wait_for_timeout(700)
    vus = page.evaluate("""() => [...document.querySelectorAll('button,input,a')].filter(e => e.offsetParent)
        .slice(0, 12).map(e => (e.tagName + ' ' + (e.name || e.id || e.getAttribute('aria-label') || e.innerText || '')).trim().slice(0, 60))""")
    raise AssertionError(
        f"connexion non terminée après {timeout:.0f}s — url: {page.url}\n"
        f"organisation choisie: {org_choisie}, formulaires soumis: {soumissions}\nÉléments visibles: {vus}"
    )
