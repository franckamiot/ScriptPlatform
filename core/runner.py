"""Exécution des étapes et génération des cas de test (1 par scénario × ligne CSV)."""
from __future__ import annotations

import importlib
import os
import re
from dataclasses import dataclass

import pytest
from playwright.sync_api import Page, expect

from .scenario import Row, Scenario, load_dataset, load_scenarios, resolve, resolve_obj


@dataclass
class Case:
    scenario: Scenario
    row: Row
    test_id: str

    @property
    def anonymous(self) -> bool:
        return self.scenario.anonymous


class StepError(AssertionError):
    pass


def run_step(page: Page, raw: dict, data: Row) -> None:
    s = resolve_obj(raw, data)
    a = s["action"]
    loc = lambda: page.locator(s["target"])  # noqa: E731
    if a == "goto":
        page.goto(s["url"], wait_until="domcontentloaded")  # les actions suivantes attendent leurs éléments
    elif a == "fill":
        loc().fill(s["value"])
    elif a == "click":
        loc().click()
    elif a == "press":
        loc().press(s["key"])
    elif a == "check":
        loc().check()
    elif a == "uncheck":
        loc().uncheck()
    elif a == "select":
        loc().select_option(s["value"])
    elif a == "expectVisible":
        expect(loc()).to_be_visible()
    elif a == "expectText":
        expect(loc()).to_have_text(s["text"]) if s.get("exact") else expect(loc()).to_contain_text(s["text"])
    elif a == "expectCount":
        expect(loc()).to_have_count(s["count"])
    elif a == "call":
        module, _, name = s["function"].partition(":")
        if not name:
            raise ValueError(f"call: 'function' attendu sous la forme 'module:fonction' (reçu: {s['function']})")
        getattr(importlib.import_module(module), name)(page, **s.get("args", {}))
    elif a == "expectUrl":
        expect(page).to_have_url(re.compile(s["pattern"]))
    else:  # inatteignable : le schéma pydantic valide déjà l'action
        raise ValueError(f"Action inconnue: {a}")


def run_scenario(page: Page, case: Case, data: Row) -> None:
    for i, step in enumerate(case.scenario.steps, 1):
        raw = step.model_dump(exclude_none=True)
        try:
            run_step(page, raw, data)
        except Exception as e:
            target = raw.get("target") or raw.get("url") or raw.get("pattern") or raw.get("function") or ""
            raise StepError(f"[{case.test_id}] étape {i}/{len(case.scenario.steps)} ({raw['action']} {target}) :\n{e}") from e


def scenario_params(domaine: str) -> list:
    """Paramètres pytest d'un domaine : un cas par scénario (ou par ligne CSV si 'dataset').

    La variable d'environnement DATASET remplace le CSV déclaré dans les scénarios.
    """
    params = []
    for file in load_scenarios(domaine):
        for sc in file.scenarios:
            csv_name = (os.environ.get("DATASET") or sc.dataset) if sc.dataset else None
            rows = load_dataset(domaine, csv_name) if csv_name else [{}]
            for i, row in enumerate(rows, 1):
                missing = [h for h in sc.columns.values() if h not in row] if csv_name else []
                if missing:
                    raise ValueError(f"{sc.id}: colonnes déclarées dans 'columns' absentes du CSV {csv_name}: {missing}")
                row = {**row, **{alias: row[h] for alias, h in sc.columns.items()}} if csv_name else row
                label = resolve(sc.label, row) if sc.label else next((v for v in row.values() if v), "")
                suffix = f" [#{i} {label}]" if csv_name else ""
                test_id = f"{sc.id} - {sc.title}{suffix}"
                marks = [getattr(pytest.mark, t.lstrip("@")) for t in sc.tags]
                if sc.skip:
                    marks.append(pytest.mark.skip(reason="skip: true dans le scénario"))
                params.append(pytest.param(Case(sc, row, test_id), id=test_id, marks=marks))
    return params
