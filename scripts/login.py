"""Connexion au portail et sauvegarde de la session (.auth/<env>.json).

Usage : python -m scripts.login [--headless] [--manual]

- Si data/auth/*.scenarios.json contient un scénario d'id LOGIN, il est rejoué automatiquement.
  Son étape de choix d'environnement utilise le sélecteur de l'env : "target": "${PORTAL_SELECTOR}"
  (valeur définie dans .env.<PORTAL_ENV>).
- Sinon (ou avec --manual) : le navigateur s'ouvre, vous vous connectez à la main puis fermez la fenêtre.
"""
import argparse
import subprocess
import sys

from playwright.sync_api import sync_playwright

from core.env import BASE_URL, NAME, STATE
from core.runner import run_step
from core.scenario import DATA_DIR, load_scenarios


def find_login():
    if not (DATA_DIR / "auth").is_dir():
        return None
    for f in load_scenarios("auth"):
        for sc in f.scenarios:
            if sc.id == "LOGIN":
                return sc
    return None


def main() -> int:
    ap = argparse.ArgumentParser(prog="python -m scripts.login")
    ap.add_argument("--headless", action="store_true", help="sans fenêtre (login automatique uniquement)")
    ap.add_argument("--manual", action="store_true", help="connexion à la main, même si un scénario LOGIN existe")
    a = ap.parse_args()

    STATE.parent.mkdir(exist_ok=True)
    print(f"Connexion à {BASE_URL} (env: {NAME or 'défaut'}) -> {STATE.name}")
    login = None if a.manual else find_login()

    if login is None:
        subprocess.run([sys.executable, "-m", "playwright", "codegen", f"--save-storage={STATE}", BASE_URL])
    else:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=a.headless)
            ctx = browser.new_context(base_url=BASE_URL)
            page = ctx.new_page()
            page.set_default_timeout(15_000)
            for i, step in enumerate(login.steps, 1):
                raw = step.model_dump(exclude_none=True)
                try:
                    run_step(page, raw, {})
                except Exception as e:
                    print(f"✘ LOGIN étape {i}/{len(login.steps)} ({raw['action']} {raw.get('target', '')}) :\n{e}", file=sys.stderr)
                    browser.close()
                    return 1
            ctx.storage_state(path=str(STATE))
            browser.close()
    print("✔ session enregistrée" if STATE.exists() else "Aucune session enregistrée")
    return 0 if STATE.exists() else 1


if __name__ == "__main__":
    sys.exit(main())
