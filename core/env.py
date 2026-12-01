"""Choix de l'environnement de démo = nom de l'organisation affichée sur le portail (ex. eudo-demo-2).

Tous les envs partagent la même BASE_URL : c'est la carte d'organisation cliquée au login qui choisit
l'environnement, d'où une session par env (.auth/<nom>.json).

PORTAL_ENV=<nom>  (variable du shell, sinon ligne PORTAL_ENV=<nom> de .env)
  -> PORTAL_SELECTOR par défaut = la carte d'organisation dont le nom est exactement <nom>
     (surchargeable dans .env.<nom> ou le shell si le portail change)
Priorité : variables du shell > .env.<nom> > .env
Sans PORTAL_ENV : .env seul et session .auth/state.json.
"""
import os
import sys

# Console Windows (cp1252) : évite les UnicodeEncodeError sur ▶ ✘ ⚠ et les accents
for _flux in (sys.stdout, sys.stderr):
    try:
        _flux.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
from pathlib import Path

from dotenv import dotenv_values, load_dotenv

ROOT = Path(__file__).resolve().parent.parent
NAME = (os.environ.get("PORTAL_ENV") or dotenv_values(ROOT / ".env").get("PORTAL_ENV") or "").strip()


def organisation_selector(nom: str) -> str:
    """Sélecteur de la carte d'organisation dont le nom affiché est exactement `nom`."""
    nom = nom.replace("\\", "\\\\").replace('"', '\\"')
    return f'.eudonet-organization-card:has(.eudonet-organization-name:text-is("{nom}"))'


if NAME:
    load_dotenv(ROOT / f".env.{NAME}")  # optionnel : surcharges propres à l'env
load_dotenv(ROOT / ".env")
if NAME:
    os.environ["PORTAL_ENV"] = NAME
    os.environ.setdefault("PORTAL_SELECTOR", organisation_selector(NAME))

STATE = ROOT / ".auth" / (f"{NAME}.json" if NAME else "state.json")
BASE_URL = os.environ.get("BASE_URL", "").rstrip("/")
