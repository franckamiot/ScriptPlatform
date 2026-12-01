"""Nettoyage de l'environnement (⚠ destructif et irréversible).

  vider_dons(noms="")      supprime les dons de /donations (tous, ou ceux des donateurs listés dans `noms`)
  vider_contacts(noms="")  supprime les contacts de /contacts (tous, ou ceux listés dans `noms`)
  supprimer_dons(nom) / supprimer_contact(nom)   un seul donateur

`noms` : prénom+nom séparés par « | » (ex. "Richard PICAUD|Fabien SAUTEREAU"). Vide = TOUS.
Simulation : variable d'environnement NETTOYAGE_SIMULATION=oui (ou argument simulation="oui") -> va jusqu'à la
fenêtre de confirmation du premier élément puis ANNULE : rien n'est supprimé.
Ordre conseillé : dons d'abord, contacts ensuite.
"""
from __future__ import annotations

import os
import re

from playwright.sync_api import Page

TID = lambda t: f'internal:testid=[data-testid="{t}"s]'  # noqa: E731
LIENS = "tbody tr a"  # un lien (le nom) par ligne


def _simule(arg: str) -> bool:
    v = (arg or os.environ.get("NETTOYAGE_SIMULATION", "")).strip().lower()
    return v in ("oui", "true", "1", "yes")


def _lien(page: Page, noms: list[str], ignores: set[str]):
    """(lien, texte) du premier élément de la liste correspondant à `noms` (tous si vide) et non ignoré."""
    liens = page.locator(LIENS)
    voulus = {n.casefold() for n in noms}
    for i, texte in enumerate(t.strip() for t in liens.all_inner_texts()):
        if texte in ignores or (voulus and texte.casefold() not in voulus):
            continue
        return liens.nth(i), texte
    return None, None


def _boucle(page: Page, url: str, noms: str, supprimer, libelle: str, simulation: str, maximum: str) -> None:
    """supprimer(page, nom, simule) -> "supprime" | "simule" | "bloque:<motif>" ."""
    cibles = [n.strip() for n in noms.split("|") if n.strip()]
    simule, supprimes, vus, bloques = _simule(simulation), 0, set(), {}
    for _ in range(int(maximum)):
        page.goto(url, wait_until="domcontentloaded")
        try:
            page.locator(LIENS).first.wait_for(state="visible", timeout=6000)
        except Exception:  # aucune ligne : on laisse finir le chargement avant de conclure
            page.wait_for_timeout(1500)
        lien, nom = _lien(page, cibles, set(bloques))
        if lien is None:
            break
        lien.click()
        page.wait_for_load_state("domcontentloaded")
        page.wait_for_timeout(600)
        if page.url in vus:
            raise AssertionError(f"{libelle} : « {nom} » ({page.url}) est toujours là après suppression — arrêt")
        vus.add(page.url)
        resultat = supprimer(page, nom, simule)
        if resultat == "simule":
            print(f"[{libelle}] SIMULATION : confirmation atteinte pour « {nom} », annulée (rien supprimé)")
            if bloques:
                print(f"[{libelle}] déjà bloqués : {list(bloques)}")
            return
        if resultat.startswith("bloque"):
            bloques[nom] = resultat.partition(":")[2]
            vus.discard(page.url)
            continue
        supprimes += 1
    else:
        raise AssertionError(f"{libelle} : limite de {maximum} atteinte ({supprimes} supprimés) — arrêt")
    portee = f"pour {', '.join(cibles)}" if cibles else "(liste vide)"
    print(f"[{libelle}] terminé {portee} — {supprimes} supprimé(s), {len(bloques)} bloqué(s)")
    if bloques:
        detail = "\n".join(f"  - {n} : {m}" for n, m in bloques.items())
        raise AssertionError(f"{libelle} : {supprimes} supprimé(s) mais {len(bloques)} NON supprimable(s) :\n{detail}")


# ───────────────────────────── dons ─────────────────────────────
def _supprimer_don(page: Page, nom: str, simule: bool) -> str:
    detail = page.locator(TID("donation-detail-view"))
    detail.wait_for(state="visible")
    detail.locator(TID("dropdown-trigger")).click()
    page.locator(TID("donation-action-delete")).click()
    confirmer = page.locator(TID("confirm-delete-modal-confirm"))
    confirmer.wait_for(state="visible")
    if simule:
        page.locator(TID("confirm-delete-modal-cancel")).click()
        return "simule"
    confirmer.click()
    confirmer.wait_for(state="hidden")
    return "supprime"


def vider_dons(page: Page, noms: str = "", simulation: str = "", max_dons: str = "500") -> None:
    _boucle(page, "/donations", noms, _supprimer_don, "vider_dons", simulation, max_dons)


def supprimer_dons(page: Page, nom: str, simulation: str = "") -> None:
    vider_dons(page, noms=nom, simulation=simulation)


# ───────────────────────────── contacts ─────────────────────────────
def _supprimer_contact(page: Page, nom: str, simule: bool) -> str:
    page.locator(TID("nav-header-secondary")).click()  # bouton « Actions » de la fiche
    page.locator('internal:role=menuitem[name="Supprimer"i]').click()  # pas « Pseudonymiser »
    modale = page.locator(TID("modal-container"))
    confirmer = page.locator(TID("delete-contact-confirm"))  # « Supprimer définitivement »
    bloque = modale.get_by_text("Suppression impossible")
    confirmer.or_(bloque).first.wait_for(state="visible")
    if bloque.is_visible():  # ex. « Ce contact est lié à des dons. Il ne peut pas être supprimé. »
        motif = re.sub(r"\s+", " ", modale.inner_text().split("Suppression impossible", 1)[1]).replace("Fermer", "").strip()
        modale.locator(TID("secondary-button")).click()  # « Fermer »
        modale.wait_for(state="hidden")
        return f"bloque:{motif}"
    if simule:
        modale.locator(TID("secondary-button")).click()  # « Annuler »
        return "simule"
    confirmer.click()
    confirmer.wait_for(state="hidden")
    return "supprime"


def vider_contacts(page: Page, noms: str = "", simulation: str = "", max_contacts: str = "500") -> None:
    _boucle(page, "/contacts", noms, _supprimer_contact, "vider_contacts", simulation, max_contacts)


def supprimer_contact(page: Page, nom: str, simulation: str = "") -> None:
    vider_contacts(page, noms=nom, simulation=simulation)
