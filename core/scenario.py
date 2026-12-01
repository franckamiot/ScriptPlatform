"""Modèle de données : schémas des scénarios JSON, chargement JSON/CSV, résolution des variables."""
from __future__ import annotations

import csv
import io
import json
import os
import re
from pathlib import Path
from typing import Annotated, Any, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .env import ROOT  # noqa: E402  (charge aussi .env / .env.<PORTAL_ENV>)
DATA_DIR = ROOT / "data"

Row = dict[str, str]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")  # une faute de frappe dans le JSON = erreur explicite


class Goto(_Strict):
    action: Literal["goto"]
    url: str


class Fill(_Strict):
    action: Literal["fill"]
    target: str
    value: str


class Click(_Strict):
    action: Literal["click"]
    target: str


class Press(_Strict):
    action: Literal["press"]
    target: str
    key: str


class Check(_Strict):
    action: Literal["check"]
    target: str


class Uncheck(_Strict):
    action: Literal["uncheck"]
    target: str


class Select(_Strict):
    action: Literal["select"]
    target: str
    value: str


class ExpectVisible(_Strict):
    action: Literal["expectVisible"]
    target: str


class ExpectText(_Strict):
    action: Literal["expectText"]
    target: str
    text: str
    exact: bool | None = None


class ExpectCount(_Strict):
    action: Literal["expectCount"]
    target: str
    count: int


class ExpectUrl(_Strict):
    action: Literal["expectUrl"]
    pattern: str


class Call(_Strict):
    """Appelle une fonction Python : "function": "hooks.contacts:choisir_adresse", "args": {...}.
    La fonction reçoit la page Playwright puis les args (variables résolues)."""
    action: Literal["call"]
    function: str
    args: dict[str, str] = {}


Step = Annotated[
    Union[Call, Goto, Fill, Click, Press, Check, Uncheck, Select, ExpectVisible, ExpectText, ExpectCount, ExpectUrl],
    Field(discriminator="action"),
]


class Scenario(_Strict):
    id: str
    title: str
    tags: list[str] = []  # ex: ["@smoke", "@regression"]
    skip: bool = False
    dataset: str | None = None  # CSV (data/<domaine>/) : 1 test par ligne, colonnes -> {{colonne}}
    anonymous: bool = False  # True = ignore la session enregistrée (tests de login)
    # alias utilisables dans {{...}} pour les colonnes à nom long : {"Mode_paiement": "Mode paiement : 1 CB - ..."}
    columns: dict[str, str] = {}
    label: str | None = None  # suffixe du nom de test, ex. "{{Prénom}} {{Nom}}" (colonnes CSV)
    # traduction de valeurs CSV avant les étapes, ex. {"Titre": {"Monsieur": "Mr"}}
    mappings: dict[str, dict[str, str]] = {}
    steps: list[Step] = Field(min_length=1)


class ScenarioFile(_Strict):
    feature: str
    scenarios: list[Scenario] = Field(min_length=1)


def load_scenarios(domaine: str) -> list[ScenarioFile]:
    """Charge et valide tous les *.scenarios.json de data/<domaine>/. Échec explicite si JSON invalide."""
    folder = DATA_DIR / domaine
    files = []
    for f in sorted(folder.glob("*.scenarios.json")):
        try:
            files.append(ScenarioFile.model_validate(json.loads(f.read_text(encoding="utf-8"))))
        except (ValidationError, json.JSONDecodeError) as e:
            raise ValueError(f"Scénario invalide {domaine}/{f.name}:\n{e}") from e
    return files


def load_dataset(domaine: str, file: str) -> list[Row]:
    """Charge un CSV (séparateur , ou ;). Chemin absolu, relatif au cwd, ou relatif à data/<domaine>/."""
    candidates = [Path(file).resolve(), DATA_DIR / domaine / file]
    found = next((c for c in candidates if c.is_file()), None)
    if found is None:
        raise FileNotFoundError(f"CSV introuvable: {file} (cherché: {', '.join(map(str, candidates))})")
    text = found.read_text(encoding="utf-8-sig")  # utf-8-sig : ignore le BOM
    delimiter = ";" if text.splitlines()[0].count(";") > text.splitlines()[0].count(",") else ","
    rows = [
        {k.strip(): (v or "").strip() for k, v in r.items() if k is not None}
        for r in csv.DictReader(io.StringIO(text), delimiter=delimiter)
        if any((v or "").strip() for v in r.values())
    ]
    if not rows:
        raise ValueError(f"CSV vide: {found}")
    return rows


def resolve(s: str, row: Row | None = None) -> str:
    """Remplace ${ENV_VAR} (environnement) et {{colonne}} / {{uid}} (ligne CSV, identifiant unique du test)."""
    row = row or {}

    def env(m: re.Match) -> str:
        v = os.environ.get(m.group(1))
        if v is None:
            raise KeyError(f"Variable d'environnement manquante: {m.group(1)}")
        return v

    def col(m: re.Match) -> str:
        if m.group(1) not in row:
            raise KeyError(
                f"Colonne/variable inconnue: {{{{{m.group(1)}}}}} (disponibles: {', '.join(row) or 'aucune'})"
            )
        return row[m.group(1)]

    return re.sub(r"\{\{(\w+)\}\}", col, re.sub(r"\$\{(\w+)\}", env, s))


def apply_mappings(row: Row, mappings: dict[str, dict[str, str]]) -> Row:
    """Traduit les valeurs d'une ligne CSV (ex. Titre: Monsieur -> Mr), sans tenir compte de la casse.

    La clé "*" sert de valeur par défaut (valeur vide ou non prévue). Sans "*", une valeur non prévue est une erreur.
    """
    out = dict(row)
    for col, table in mappings.items():
        if col not in out:
            raise KeyError(f"mappings: colonne '{col}' absente du CSV (colonnes: {', '.join(row)})")
        folded = {k.casefold(): v for k, v in table.items() if k != "*"}
        value = out[col].strip().casefold()
        if value in folded:
            out[col] = folded[value]
        elif "*" in table:
            out[col] = table["*"]
        else:
            raise ValueError(f"mappings: valeur '{out[col]}' non prévue pour '{col}' (prévues: {', '.join(table)})")
    return out


def resolve_obj(o: Any, row: Row) -> Any:
    """Applique resolve() à toutes les chaînes d'une structure (dict/list)."""
    if isinstance(o, str):
        return resolve(o, row)
    if isinstance(o, dict):
        return {k: resolve_obj(v, row) for k, v in o.items()}
    if isinstance(o, list):
        return [resolve_obj(v, row) for v in o]
    return o
