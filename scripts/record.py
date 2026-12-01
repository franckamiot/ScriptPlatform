"""Usage : python -m scripts.record <domaine> <fichier> <ID> "<titre>" [@tag1,@tag2] [--anonymous]
                                   [--dataset Fichier.csv [--row N]]

--dataset : les valeurs que vous saisissez et qui sont égales à une cellule de la ligne N (défaut 1) du CSV
            sont remplacées par {{colonne}} ; le scénario est relié au CSV (une exécution par ligne).

Ouvre le navigateur, vous cliquez, vous fermez la fenêtre -> le scénario est ajouté
à data/<domaine>/<fichier>.scenarios.json (et le test du domaine est créé si besoin).
"""
import argparse
import json
import subprocess
import sys
import time

from core.recorder import convert_jsonl, make_aliases, value_map
from core.env import BASE_URL as base_url, NAME, STATE as state
from core.scenario import DATA_DIR, ROOT, load_dataset

TEST_TEMPLATE = '''import pytest
from core.runner import run_scenario, scenario_params


@pytest.mark.parametrize("case", scenario_params("{d}"))
def test_{d}(page, case, data):
    run_scenario(page, case, data)
'''


def main() -> int:
    p = argparse.ArgumentParser(prog="python -m scripts.record")
    p.add_argument("domaine")
    p.add_argument("fichier")
    p.add_argument("id")
    p.add_argument("titre")
    p.add_argument("tags", nargs="?", default="", help="ex: @smoke,@regression")
    p.add_argument("--anonymous", action="store_true", help="ignore la session enregistrée")
    p.add_argument("--dataset", help="CSV de data/<domaine>/ servant de modèle (ex. Contacts_ACA.csv)")
    p.add_argument("--row", type=int, default=1, help="ligne du CSV dont vous saisissez les valeurs (défaut 1)")
    a = p.parse_args()

    print(f"Enregistrement sur {base_url} (env: {NAME or 'défaut'})")
    values, aliases = None, {}
    if a.dataset:
        rows = load_dataset(a.domaine, a.dataset)
        if not 1 <= a.row <= len(rows):
            print(f"--row doit être entre 1 et {len(rows)}", file=sys.stderr)
            return 1
        aliases = make_aliases(list(rows[0]))
        values = value_map(rows[a.row - 1], aliases)
        print(f"Saisissez les valeurs de la ligne {a.row} du CSV :")
        for alias, h in aliases.items():
            v = rows[a.row - 1][h]
            if v.strip():
                print(f"  {{{{{alias}}}}} = {v.strip()}")
    tmp = ROOT / ".auth" / f"rec-{int(time.time() * 1000)}.jsonl"
    tmp.parent.mkdir(exist_ok=True)

    cmd = [sys.executable, "-m", "playwright", "codegen", "--target=jsonl", "-o", str(tmp)]
    if not a.anonymous and state.exists():
        cmd += ["--load-storage", str(state)]
    subprocess.run(cmd + [base_url])

    if not tmp.exists():
        print("Aucun enregistrement produit.", file=sys.stderr)
        return 1
    notes: list[str] = []
    steps, warnings = convert_jsonl(tmp.read_text(encoding="utf-8"), base_url, values=values, notes=notes)
    tmp.unlink()
    for w in warnings:
        print("⚠", w, file=sys.stderr)
    for n in notes:
        print("↻ valeur remplacée par la colonne CSV :", n)
    if not steps:
        print("Aucune étape enregistrée.", file=sys.stderr)
        return 1

    file = DATA_DIR / a.domaine / f"{a.fichier}.scenarios.json"
    file.parent.mkdir(parents=True, exist_ok=True)
    doc = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {"feature": a.domaine, "scenarios": []}
    doc["scenarios"] = [s for s in doc["scenarios"] if s["id"] != a.id]  # même ID = remplacement
    extra = {}
    if a.dataset:
        extra["dataset"] = a.dataset
        extra_cols = {al: h for al, h in aliases.items() if al != h}
        if extra_cols:
            extra["columns"] = extra_cols
        if "Prénom" in aliases and "Nom" in aliases:
            extra["label"] = "{{Prénom}} {{Nom}}"
    doc["scenarios"].append(
        {"id": a.id, "title": a.titre, "tags": a.tags.split(",") if a.tags else [],
         **({"anonymous": True} if a.anonymous else {}), **extra, "steps": steps}
    )
    file.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    spec = ROOT / "tests" / a.domaine / f"test_{a.domaine}.py"
    if not spec.exists():
        spec.parent.mkdir(parents=True, exist_ok=True)
        spec.write_text(TEST_TEMPLATE.format(d=a.domaine), encoding="utf-8")
    print(f"✔ {len(steps)} étapes -> {file.relative_to(ROOT)}  (lancer: pytest tests/{a.domaine})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
