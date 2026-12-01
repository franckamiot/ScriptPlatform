"""Configuration pytest : URL de base, session SSO, fixtures (uid, data), enregistrement des tags."""
import json
import os
import time
import random
import string

import pytest

from core.env import BASE_URL, NAME, STATE
from core.scenario import DATA_DIR, Row, apply_mappings


def pytest_report_header(config):
    session = "présente" if STATE.exists() else "ABSENTE (lancez: make login)"
    lines = [f"portail: env={NAME or '(défaut)'} -> {BASE_URL or 'BASE_URL non défini !'}", f"session SSO: {STATE.name} ({session})"]
    try:
        origins = [o["origin"] for o in json.loads(STATE.read_text())["origins"]]
        if origins and BASE_URL and BASE_URL not in origins:
            lines.append(f"⚠ la session a été enregistrée pour {origins}, pas pour {BASE_URL} : refaites 'make login'")
    except (OSError, ValueError, KeyError):
        pass
    return lines


def pytest_configure(config):
    """Déclare automatiquement les tags (@smoke -> marker 'smoke') trouvés dans data/**/*.scenarios.json."""
    tags = set()
    for f in DATA_DIR.glob("*/*.scenarios.json"):
        try:
            for sc in json.loads(f.read_text(encoding="utf-8")).get("scenarios", []):
                tags.update(t.lstrip("@") for t in sc.get("tags", []))
        except json.JSONDecodeError:
            pass  # l'erreur détaillée est levée à la collecte
    for t in sorted(tags):
        config.addinivalue_line("markers", f"{t}: scénarios tagués @{t}")


@pytest.fixture
def browser_context_args(browser_context_args, request):
    """Charge la session SSO enregistrée, sauf pour les scénarios `anonymous`."""
    args = dict(browser_context_args)
    case = getattr(getattr(request.node, "callspec", None), "params", {}).get("case")
    if BASE_URL:
        args["base_url"] = BASE_URL
    if STATE.exists() and not (case and case.anonymous):
        args["storage_state"] = str(STATE)
    return args


@pytest.fixture
def uid() -> str:
    """Identifiant unique par test (créer des données sans doublon). Dispo en {{uid}}."""
    b36 = lambda n: "" if n == 0 else b36(n // 36) + (string.digits + string.ascii_lowercase)[n % 36]  # noqa: E731
    return b36(int(time.time() * 1000)) + "".join(random.choices(string.ascii_lowercase + string.digits, k=3))


@pytest.fixture
def data(case, uid) -> Row:
    """Ligne CSV du test, {{uid}} résolu dans toutes les valeurs."""
    try:
        row = apply_mappings(case.row, case.scenario.mappings)
    except (KeyError, ValueError) as e:
        pytest.fail(str(e), pytrace=False)
    return {"uid": uid, **{k: v.replace("{{uid}}", uid) for k, v in row.items()}}
