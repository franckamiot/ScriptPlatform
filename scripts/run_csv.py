"""Usage : python -m scripts.run_csv <domaine> <fichier.csv> [options pytest...]

Rejoue les scénarios "dataset" du domaine avec le CSV fourni (chemin absolu ou relatif).
"""
import os
import sys
from pathlib import Path

import pytest


def main() -> int:
    if len(sys.argv) < 3:
        print("Usage: python -m scripts.run_csv <domaine> <fichier.csv> [-k ...]", file=sys.stderr)
        return 1
    domaine, csv, *rest = sys.argv[1:]
    os.environ["DATASET"] = str(Path(csv).resolve())
    return pytest.main([f"tests/{domaine}", *rest])


if __name__ == "__main__":
    sys.exit(main())
