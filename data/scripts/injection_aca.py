"""Injection ACA : connexion, création des contacts, puis création des dons, à partir de la CSV.

Usage (depuis la racine du projet) :
    .venv/bin/python data/scripts/injection_aca.py [options]

Étapes : 1. login  ->  2. contacts (CTC-002, tag @aca)  ->  3. dons (DON-001, tag @dons)

⚠ L'injection n'est PAS rejouable : relancer crée des doublons (contacts et dons). Un récapitulatif de
l'environnement ciblé est affiché et une confirmation est demandée (sauf --yes).

Options :
    --env NOM        organisation cible (ex. eudo-demo-2) ; sinon PORTAL_ENV du shell ou de .env
    --csv FICHIER    autre CSV (même format que Contacts_ACA.csv) ; sinon celui des scénarios
    --only ETAPE     login | contacts | dons : n'exécuter qu'une étape
    --skip-login     réutiliser la session déjà enregistrée
    --filter TEXTE   ne traiter que les lignes dont le nom de test contient TEXTE (ex. Richard)
    --headed         afficher le navigateur
    --dry-run        lister ce qui serait créé, sans login ni création
    --continue       enchaîner les dons même si des contacts ont échoué
    --yes            ne pas demander de confirmation
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path

os.environ.setdefault("PYTHONUTF8", "1")  # sous-processus (pytest, login) en UTF-8, même sous Windows
ROOT = Path(__file__).resolve().parents[2]
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))

ETAPES = ("login", "contacts", "dons")
MARQUEURS = {"contacts": "aca", "dons": "dons"}


def main() -> int:
    ap = argparse.ArgumentParser(description="Injection ACA (login, contacts, dons)", formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--env")
    ap.add_argument("--csv")
    ap.add_argument("--only", choices=ETAPES)
    ap.add_argument("--skip-login", action="store_true")
    ap.add_argument("--filter")
    ap.add_argument("--headed", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--continue", dest="cont", action="store_true")
    ap.add_argument("--yes", action="store_true")
    a = ap.parse_args()

    # l'environnement doit être fixé AVANT d'importer core.env (il lit PORTAL_ENV à l'import)
    if a.env:
        os.environ["PORTAL_ENV"] = a.env
    if a.csv:
        os.environ["DATASET"] = str(Path(a.csv).resolve())
    from core.env import BASE_URL, NAME, STATE
    from core.scenario import load_dataset

    etapes = [a.only] if a.only else [e for e in ETAPES if not (e == "login" and (a.skip_login or a.dry_run))]
    csv_nom = os.environ.get("DATASET") or "Contacts_ACA.csv"
    rows = load_dataset("contacts", csv_nom)

    print("=" * 64)
    print(f"  Portail      : {BASE_URL}")
    print(f"  Environnement: {NAME or '(défaut : .env)'}")
    print(f"  CSV          : {Path(csv_nom).name}  ({len(rows)} lignes)")
    print(f"  Étapes       : {', '.join(etapes)}{'  [DRY-RUN]' if a.dry_run else ''}")
    if a.filter:
        print(f"  Filtre       : {a.filter}")
    print("=" * 64)
    if not NAME:
        print("⚠ Aucun PORTAL_ENV : la session et le choix d'organisation ne sont pas ciblés.")
    if "login" not in etapes and not STATE.exists() and not a.dry_run:
        print(f"✘ Pas de session ({STATE.name}) : retirez --skip-login pour vous connecter d'abord.")
        return 1
    if not a.dry_run and not a.yes and set(etapes) & {"contacts", "dons"}:
        if input("Créer ces données sur le portail ? (relancer = doublons) [oui/N] ").strip().lower() not in ("o", "oui", "y", "yes"):
            print("Annulé.")
            return 0

    py = sys.executable
    resultats: dict[str, int] = {}
    for etape in etapes:
        print(f"\n▶ {etape.upper()}")
        if etape == "login":
            cmd = [py, "-m", "scripts.login"] + ([] if a.headed else ["--headless"])
        else:
            cmd = [py, "-m", "pytest", "tests/contacts", "-m", MARQUEURS[etape], "-p", "no:cacheprovider"]
            cmd += ["--collect-only", "-q"] if a.dry_run else (["--headed"] if a.headed else [])
            if a.filter:
                cmd += ["-k", a.filter]
        code = subprocess.run(cmd).returncode
        resultats[etape] = code
        if code != 0 and not (etape == "contacts" and a.cont):
            print(f"\n✘ Étape '{etape}' en échec (code {code}) : arrêt. "
                  f"{'Les dons dépendent des contacts : corrigez puis relancez avec --only dons --filter <nom>.' if etape == 'contacts' else ''}")
            break

    print("\n" + "=" * 64)
    for e in etapes:
        print(f"  {e:<9} {'—' if e not in resultats else ('OK' if resultats[e] == 0 else 'ÉCHEC')}")
    print("  Rapport : playwright-report/report.html")
    return 0 if all(c == 0 for c in resultats.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
