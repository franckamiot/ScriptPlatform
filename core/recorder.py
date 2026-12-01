"""Convertit la sortie `playwright codegen --target=jsonl` en étapes de scénario JSON."""
from __future__ import annotations

import json
import os
import re
import unicodedata

PASSWORD_RE = re.compile(r"password|mot de passe|passwd", re.I)


def make_aliases(headers: list[str]) -> dict[str, str]:
    """Nom utilisable dans {{...}} pour chaque en-tête CSV : {alias: en-tête}. Les en-têtes déjà valides
    (lettres/chiffres/_) gardent leur nom ; les autres donnent leurs 2 premiers mots significatifs
    (ex. « Mode paiement : 1 CB - 2 Chq » -> Mode_paiement). Collision -> suffixe _2, _3…"""
    aliases: dict[str, str] = {}
    for h in headers:
        if re.fullmatch(r"\w+", h):
            alias = h
        else:
            plain = "".join(c for c in unicodedata.normalize("NFKD", h) if not unicodedata.combining(c))
            words = [w for w in re.split(r"[^A-Za-z0-9]+", plain) if len(w) > 2][:2] or ["col"]
            alias = "_".join(words)
        base, n = alias, 2
        while alias in aliases:
            alias, n = f"{base}_{n}", n + 1
        aliases[alias] = h
    return aliases


def value_map(row: dict[str, str], aliases: dict[str, str]) -> dict[str, str]:
    """{valeur de la ligne: alias de colonne} pour les valeurs non vides (1re colonne en cas de doublon)."""
    by_header = {h: a for a, h in aliases.items()}
    out: dict[str, str] = {}
    for h, v in row.items():
        if v.strip() and h in by_header:
            out.setdefault(v.strip(), by_header[h])
    return out


def convert_jsonl(jsonl: str, base_url: str = "", env: dict | None = None,
                  values: dict[str, str] | None = None, notes: list[str] | None = None) -> tuple[list[dict], list[str]]:
    """`values` ({valeur: colonne}) : les valeurs saisies égales à une cellule de la ligne CSV de référence sont
    remplacées par {{colonne}} ; chaque remplacement est ajouté à `notes`."""
    env = os.environ if env is None else env
    steps: list[dict] = []
    warnings: list[str] = []

    def rel(u: str) -> str:
        return (u[len(base_url):] or "/") if base_url and u.startswith(base_url) else u

    # valeurs TEST_* de .env -> remplacées par ${NOM} pour ne jamais écrire un secret dans un JSON
    secrets = [(k, v) for k, v in env.items() if k.startswith("TEST_") and v]

    def var(value: str) -> str:
        col = (values or {}).get(value.strip())
        if col is None:
            return value
        if notes is not None:
            notes.append(f"'{value.strip()}' -> {{{{{col}}}}}")
        return "{{" + col + "}}"

    def mask(selector: str, value: str) -> str:
        for k, v in secrets:
            if v == value:
                return "${" + k + "}"
        if PASSWORD_RE.search(selector):
            warnings.append(f"champ mot de passe masqué ({selector}) -> ${{TEST_PASSWORD}}")
            return "${TEST_PASSWORD}"
        return var(value)

    for line in (l.strip() for l in jsonl.split("\n")):
        if not line:
            continue
        a = json.loads(line)
        name, raw_sel = a.get("name"), a.get("selector")
        if name is None:  # ligne sans action (en-tête / signal de codegen)
            continue
        # sélecteur de l'environnement (PORTAL_SELECTOR) -> variable, pour réutiliser le scénario d'un env à l'autre
        sel = "${PORTAL_SELECTOR}" if raw_sel and raw_sel == env.get("PORTAL_SELECTOR") else raw_sel
        if a.get("framePath"):
            warnings.append(f"action dans une iframe non supportée: {name} {sel}")
        if name == "openPage":
            if a.get("url") and a["url"] != "about:blank" and not steps:
                steps.append({"action": "goto", "url": rel(a["url"])})
        elif name == "navigate":
            steps.append({"action": "goto", "url": rel(a["url"])})
        elif name == "click":
            steps.append({"action": "click", "target": sel})
        elif name == "fill":
            steps.append({"action": "fill", "target": sel, "value": mask(raw_sel, a["text"])})
        elif name == "press":
            steps.append({"action": "press", "target": sel, "key": a["key"]})
        elif name == "check":
            steps.append({"action": "check", "target": sel})
        elif name == "uncheck":
            steps.append({"action": "uncheck", "target": sel})
        elif name == "select":
            steps.append({"action": "select", "target": sel, "value": var((a.get("options") or [""])[0])})
        elif name == "assertVisible":
            steps.append({"action": "expectVisible", "target": sel})
        elif name == "assertText":
            steps.append({"action": "expectText", "target": sel, "text": var(a.get("text") or a.get("substring") or "")})
        elif name == "closePage":
            pass
        else:
            warnings.append(f"action ignorée: {name}")
    return steps, warnings
