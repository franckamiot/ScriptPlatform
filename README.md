# ScriptPlateform — Tests E2E du portail (Python)

Plateforme de tests end-to-end basée sur [Playwright](https://playwright.dev/python/) et **pytest**. Les scénarios s'écrivent en **JSON** (ou s'enregistrent en cliquant dans le navigateur), peuvent être **joués avec un jeu de données CSV**, et sont organisés **par domaine** (contacts, …).

## Sommaire

1. [Installation](#1-installation)
2. [Configuration](#2-configuration)
3. [Connexion (SSO)](#3-connexion-sso)
4. [Lancer les tests](#4-lancer-les-tests)
5. [Enregistrer un scénario](#5-enregistrer-un-scénario)
6. [Écrire / modifier un scénario en JSON](#6-écrire--modifier-un-scénario-en-json)
7. [Jeux de données CSV](#7-jeux-de-données-csv)
8. [Variables et secrets](#8-variables-et-secrets)
9. [Ajouter un nouveau domaine](#9-ajouter-un-nouveau-domaine)
10. [Rapports et debug](#10-rapports-et-debug)
11. [Structure technique](#11-structure-technique)
12. [Limites connues](#12-limites-connues)

---

## 1. Installation

Prérequis : Python 3.10+ (testé avec 3.14).

```bash
make install
```

ou, à la main :

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m playwright install chromium
```

Pensez à activer l'environnement (`source .venv/bin/activate`) si vous lancez `pytest` directement. Les commandes `make` utilisent `.venv` automatiquement.

### Sous Windows (PowerShell)

Le code est identique sur Mac, Linux et Windows ; seules les commandes du terminal changent :

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1          # si bloqué : Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
pip install -r requirements.txt
python -m playwright install chromium
copy .env.example .env               # puis renseigner TEST_USER / TEST_PASSWORD / PORTAL_ENV

python -m scripts.login --headless
python -m pytest tests/contacts -m aca
python data/scripts/injection_aca.py --env eudo-demo-2 --dry-run
```

- Une fois le venv activé, `python ...` et `pytest ...` remplacent `.venv/bin/python ...`.
- `make` n'existe pas par défaut sous Windows : lancez directement les commandes `python`/`pytest` des sections suivantes (ou utilisez WSL / Git Bash).
- Variable d'environnement ponctuelle : `$env:PORTAL_ENV="eudo-demo-2"; pytest tests/contacts` (au lieu de `PORTAL_ENV=... pytest`). Le plus simple : `PORTAL_ENV` dans `.env`, ou `--env` avec le script d'injection.
- Chaque personne a son propre `.env` et ses propres sessions `.auth/` (non versionnés).
- `data/contacts/Contacts_ACA.csv` contient de vraies données de donateurs : il est ignoré par git et se partage hors dépôt.

## 2. Configuration et choix de l'environnement

Les environnements de démo partagent la **même URL** : on choisit celui voulu en cliquant sur la **carte d'organisation** du portail (`eudo-demo-1`, `eudo-demo-2`…). **Le nom de l'environnement est donc le nom de l'organisation affiché sur la carte.**

```bash
cp .env.example .env     # puis renseignez BASE_URL, TEST_USER, TEST_PASSWORD
```

On choisit l'environnement avec `PORTAL_ENV`, soit dans `.env` (environnement par défaut), soit dans le shell (prioritaire) :

```bash
# .env
PORTAL_ENV=eudo-demo-2

# ou ponctuellement
make smoke PORTAL_ENV=eudo-demo-1
PORTAL_ENV=eudo-demo-2 pytest tests/contacts
```

| Variable          | Rôle                                                                              |
| ----------------- | --------------------------------------------------------------------------------- |
| `BASE_URL`        | URL du portail testé                                                              |
| `TEST_USER`       | Identifiant du compte de test                                                     |
| `TEST_PASSWORD`   | Mot de passe du compte de test                                                    |
| `PORTAL_ENV`      | Nom de l'organisation à utiliser (ex. `eudo-demo-2`)                              |
| `PORTAL_SELECTOR` | *Optionnel.* Sélecteur de la carte ; par défaut déduit de `PORTAL_ENV`            |

- Sans `PORTAL_ENV`, seul `.env` est utilisé et la session est `.auth/state.json`.
- Si le portail change et que le sélecteur par défaut ne trouve plus la carte, définissez `PORTAL_SELECTOR` dans `.env.<nom>` (ex. `.env.eudo-demo-2`) ; ce fichier est optionnel et surcharge `.env`.
- Priorité des valeurs : variables du shell > `.env.<nom>` > `.env`.
- Chaque lancement de pytest affiche en en-tête l'environnement ciblé. Vérifiez-le avant de lancer des tests qui créent des données.

> `.env*` (sauf `.env.example`) et `.auth/` sont ignorés par git : ne les commitez jamais.

## 3. Connexion (SSO)

Comme l'URL est la même, c'est la **session** qui désigne l'environnement. Elle est enregistrée par environnement dans `.auth/<nom>.json` (ou `.auth/state.json` sans `PORTAL_ENV`).

Un scénario `LOGIN` prêt à l'emploi est fourni dans `data/auth/login.scenarios.json` : il appelle `hooks.auth:connexion`, qui clique la carte de l'organisation choisie, puis saisit identifiant et mot de passe (`TEST_USER`, `TEST_PASSWORD`), quel que soit l'ordre des écrans. **Il n'y a rien à enregistrer.**

```bash
make login                          # organisation de PORTAL_ENV (.env)
make login PORTAL_ENV=eudo-demo-1   # une autre organisation
python -m scripts.login --headless  # sans fenêtre
```

En cas d'échec, le message indique l'étape et la liste des éléments visibles à l'écran. Sans scénario `LOGIN` (ou avec `--manual`), le navigateur s'ouvre et vous vous connectez à la main puis fermez la fenêtre.

La session est chargée automatiquement par les tests (sauf scénarios `anonymous`) et est à refaire quand elle expire.

### Format du scénario de login

Le scénario peut être modifié ou remplacé par un enregistrement (`PORTAL_ENV=<nom> python -m scripts.record auth login LOGIN "Connexion" --anonymous`). Dans ce cas, le clic sur la carte d'organisation est remplacé par `"target": "${PORTAL_SELECTOR}"` quand le sélecteur enregistré est identique à `PORTAL_SELECTOR`.

## 4. Lancer les tests

| Commande                          | Effet                                      |
| --------------------------------- | ------------------------------------------ |
| `make test`                       | Tous les tests                             |
| `make smoke`                      | Uniquement les scénarios tagués `@smoke`   |
| `make domaine D=contacts`         | Un seul domaine                            |
| `make csv D=contacts F=fichier.csv` | Un domaine avec un autre CSV (voir §7)   |
| `make report`                     | Ouvre le rapport HTML                      |

Équivalents pytest directs, avec toutes ses options :

```bash
pytest                           # tout
pytest -m smoke                  # tag @smoke
pytest tests/contacts            # un domaine
pytest -k CTC-001                # un scénario par son ID
pytest --headed                  # voir le navigateur
pytest --headed --slowmo 500     # ralenti
pytest -n 4                      # en parallèle (pytest-xdist)
PWDEBUG=1 pytest -k CTC-001      # inspecteur pas à pas
```

### Injection ACA en une commande

`data/scripts/injection_aca.py` enchaîne **login → création des contacts (CTC-002) → création des dons (DON-001)** à partir de `Contacts_ACA.csv` :

```bash
.venv/bin/python data/scripts/injection_aca.py --dry-run          # liste ce qui serait créé, ne touche à rien
.venv/bin/python data/scripts/injection_aca.py                    # injection (confirmation demandée)
.venv/bin/python data/scripts/injection_aca.py --env eudo-demo-1 --csv /chemin/autre.csv --yes
```

| Option | Effet |
| --- | --- |
| `--env NOM` | Organisation cible (sinon `PORTAL_ENV`) |
| `--csv FICHIER` | Autre CSV, même format |
| `--only login\|contacts\|dons` | Une seule étape |
| `--skip-login` | Réutilise la session enregistrée |
| `--filter TEXTE` | Seulement les lignes dont le nom contient TEXTE (ex. `Richard`) |
| `--headed` | Affiche le navigateur |
| `--dry-run` | Simulation (aucun login, aucune création) |
| `--continue` | Enchaîne les dons même si des contacts ont échoué |
| `--yes` | Pas de confirmation |

Le récapitulatif affiche le portail, l'environnement, le CSV et le nombre de lignes avant toute création. Le script s'arrête à la première étape en échec. **L'injection n'est pas rejouable** : relancer crée des doublons. Pour reprendre une ligne en échec : `--skip-login --only dons --filter <nom>`.

### Nettoyage (⚠ destructif, irréversible)

Les scénarios de `data/contacts/nettoyage.scenarios.json` utilisent `hooks/nettoyage.py` (boucles « tant qu'il reste une ligne ») :

| Commande | Effet |
| --- | --- |
| `pytest tests/contacts -m nettoyage_tout` | Supprime **tous** les dons (NET-001), puis **tous** les contacts (NET-002) de l'environnement |
| `pytest tests/contacts -m nettoyage` | Supprime dons et contact de chaque ligne de la CSV (NET-003) |
| `NETTOYAGE_SIMULATION=oui pytest … -m nettoyage_tout` | Simulation : va jusqu'à la fenêtre de confirmation puis annule, rien n'est supprimé |

Vérifiez `env=` dans l'en-tête de pytest avant de lancer. **Limite du portail :** un contact qui a eu un don ne peut plus être supprimé (« Ce contact est lié à des dons »), même une fois ses dons supprimés. Ces contacts sont ignorés et listés dans l'erreur finale du test.

## 5. Enregistrer un scénario

```bash
make record ARGS='<domaine> <fichier> <ID> "<titre>" [@tag1,@tag2] [--anonymous]'
# ou
python -m scripts.record <domaine> <fichier> <ID> "<titre>" [@tag1,@tag2] [--anonymous]
```

Exemple :

```bash
python -m scripts.record contacts creation CTC-002 "Modifier un contact" @smoke,@regression
```

1. Le navigateur s'ouvre (déjà connecté grâce à la session de l'environnement choisi : ajoutez `PORTAL_ENV=<nom>`).
2. Effectuez le parcours ; vous pouvez ajouter des assertions depuis la barre d'outils de l'enregistreur.
3. **Fermez la fenêtre** : le scénario est ajouté à `data/<domaine>/<fichier>.scenarios.json`.
4. `tests/<domaine>/test_<domaine>.py` est créé s'il n'existe pas.

Détails :

- Relancer avec le **même ID** remplace le scénario existant.
- **Partir d'un CSV :** `--dataset Fichier.csv [--row N]` affiche les valeurs de la ligne N (1 par défaut) à saisir pendant l'enregistrement. Celles qui sont égales à une cellule de cette ligne sont remplacées par `{{colonne}}` (chaque remplacement est listé avec `↻`), et le scénario est relié au CSV (un test par ligne). Les colonnes à nom long reçoivent un alias (`Mode paiement : 1 CB - …` → `Mode_paiement`) déclaré dans `columns`. Les choix de listes déroulantes (clic sur une option) ne sont pas remplacés : adaptez-les à la main, avec `mappings` si les codes diffèrent.
- `--anonymous` enregistre/joue **sans** la session sauvegardée (ex. : tests de login).
- Les valeurs égales à une variable `TEST_*` du `.env` (et les champs « mot de passe ») sont remplacées automatiquement par `${TEST_…}` : aucun secret n'est écrit dans le JSON.
- Les valeurs saisies sont figées : remplacez-les par `{{colonne}}` pour piloter le scénario par CSV (§7).

## 6. Écrire / modifier un scénario en JSON

Les scénarios vivent dans `data/<domaine>/*.scenarios.json` :

```json
{
  "feature": "Contacts",
  "scenarios": [
    {
      "id": "CTC-001",
      "title": "Créer un contact",
      "tags": ["@smoke"],
      "dataset": "contacts.csv",
      "steps": [
        { "action": "goto", "url": "/" },
        { "action": "click", "target": "[data-testid=\"contact-create-button\"]" },
        { "action": "fill", "target": "[data-testid=\"contact-create-last-name\"] input", "value": "{{nom}}" },
        { "action": "expectUrl", "pattern": "/contacts/[0-9a-f-]{36}" }
      ]
    }
  ]
}
```

### Propriétés d'un scénario

| Champ       | Obligatoire | Description                                                            |
| ----------- | :---------: | ---------------------------------------------------------------------- |
| `id`        | oui         | Identifiant unique (ex. `CTC-001`), utilisable avec `-k`               |
| `title`     | oui         | Libellé du test                                                        |
| `steps`     | oui         | Liste d'étapes (au moins une)                                          |
| `tags`      | non         | Ex. `["@smoke", "@regression"]` → markers pytest `smoke`, `regression` |
| `dataset`   | non         | CSV de `data/<domaine>/` : un test généré par ligne (voir §7)          |
| `anonymous` | non         | `true` = ignore la session enregistrée                                 |
| `skip`      | non         | `true` = scénario ignoré                                               |
| `columns`   | non         | Alias pour les colonnes à nom long : `{"Mode_paiement": "Mode paiement : 1 CB - …"}` (généré par l'enregistreur) |
| `label`     | non         | Suffixe du nom de test, avec des colonnes CSV : `"{{Prénom}} {{Nom}}"` |
| `mappings`  | non         | Traduit des valeurs CSV avant les étapes : `{"Titre": {"Monsieur": "Mr", "*": "Autres"}}`. Insensible à la casse ; `*` = valeur par défaut (vide ou non prévue), sans `*` une valeur non prévue est une erreur |

### Actions disponibles

| Action            | Champs                     | Description                               |
| ----------------- | -------------------------- | ----------------------------------------- |
| `goto`            | `url`                      | Navigue (relatif à `BASE_URL` ou absolu)  |
| `click`           | `target`                   | Clique                                    |
| `fill`            | `target`, `value`          | Saisit du texte                           |
| `press`           | `target`, `key`            | Appuie sur une touche (`Tab`, `Enter`…)   |
| `check`/`uncheck` | `target`                   | Coche / décoche                           |
| `select`          | `target`, `value`          | Choisit une option d'un `<select>`        |
| `expectVisible`   | `target`                   | Vérifie qu'un élément est visible         |
| `expectText`      | `target`, `text`, `exact?` | Contient (ou égale si `exact`) le texte   |
| `expectCount`     | `target`, `count`          | Vérifie le nombre d'éléments              |
| `expectUrl`       | `pattern`                  | L'URL correspond à l'expression régulière |
| `call`            | `function`, `args`         | Appelle une fonction Python (voir ci-dessous) |

`target` accepte n'importe quel sélecteur Playwright (CSS, `internal:testid=…`, `internal:role=…` — ceux produits par l'enregistreur fonctionnent tels quels).

### Fonctions Python dans un scénario (`call`)

Quand une étape demande de la logique (comparer, chercher, choisir), écrivez une fonction Python dans `hooks/` et appelez-la depuis le JSON. Elle reçoit la page Playwright, puis les `args` (variables `{{…}}` et `${…}` déjà résolues, toujours des chaînes) :

```json
{ "action": "call", "function": "hooks.contacts:choisir_adresse",
  "args": { "adresse1": "{{Adresse1}}", "cp": "{{CP}}", "ville": "{{VILLE}}" } }
```

```python
# hooks/contacts.py
def choisir_adresse(page, adresse1, cp, ville): ...
```

Fonctions fournies dans `hooks/contacts.py` :

| Fonction | Rôle |
| --- | --- |
| `choisir_civilite(code)` | Choisit la civilité par son code (`Mr`, `Mme`, `Mlle`, `DR`…) ; pour « Autres », retombe sur l'option dont le code ou le libellé contient « autre »/« other » |
| `choisir_adresse(adresse1, cp, ville)` | Tape `adresse1`, lit les suggestions et clique celle qui contient adresse **+ CP + ville** (sans accents ni casse). Échoue en listant les suggestions si aucune ne correspond. Adresse vide = ignorée |

Les tests unitaires (`tests/unit/`, sans navigateur) couvrent les mappings et la comparaison d'adresses : `pytest tests/unit`.

Le JSON est validé avec pydantic **en mode strict** : un champ inconnu ou mal orthographié (`"taget"`) fait échouer la collecte avec un message précis.

## 7. Jeux de données CSV

Un scénario avec `"dataset": "contacts.csv"` génère **un test par ligne** du CSV. Les colonnes s'utilisent dans les étapes via `{{colonne}}`.

`data/contacts/contacts.csv` :

```csv
prenom,nom,email,adresse
Alice,Test-{{uid}},alice.{{uid}}@example.com,156 impasse des loges
Bob,Test-{{uid}},bob.{{uid}}@example.com,10 rue de la Paix
```

- Séparateur `,` ou `;` (détecté sur l'en-tête), BOM et espaces tolérés.
- `{{uid}}` est un identifiant **unique par test** : idéal pour créer des données sans doublon.
- Le nom du test inclut le numéro de ligne : `CTC-001 - Créer un contact [#2 Bob]`.

### Rejouer avec un autre CSV

```bash
make csv D=contacts F=./mon-fichier.csv
python -m scripts.run_csv contacts /chemin/absolu/import.csv -k CTC-001
```

Le CSV fourni remplace celui déclaré dans les scénarios (variable d'environnement `DATASET`). Chemin absolu, relatif au dossier courant, ou relatif à `data/<domaine>/`.

## 8. Variables et secrets

| Syntaxe       | Source                             | Exemple            |
| ------------- | ---------------------------------- | ------------------ |
| `${NOM}`      | Variable d'environnement (`.env`)  | `${TEST_PASSWORD}` |
| `{{colonne}}` | Colonne de la ligne CSV courante   | `{{email}}`        |
| `{{uid}}`     | Identifiant unique généré par test | `Test-{{uid}}`     |

Une variable ou une colonne inconnue fait échouer le test en listant ce qui est disponible.

## 9. Ajouter un nouveau domaine

Un domaine = un dossier dans `tests/` + un dossier du même nom dans `data/`. Le plus simple : enregistrer un premier scénario, tout est créé.

```bash
python -m scripts.record factures creation FAC-001 "Créer une facture" @smoke
pytest tests/factures
```

Manuellement :

1. `data/<domaine>/xxx.scenarios.json` — les scénarios
2. `tests/<domaine>/test_<domaine>.py` :

   ```python
   import pytest
   from core.runner import run_scenario, scenario_params


   @pytest.mark.parametrize("case", scenario_params("<domaine>"))
   def test_<domaine>(page, case, data):
       run_scenario(page, case, data)
   ```

Pour un test qui ne tient pas dans le format JSON, écrivez un test pytest classique : vous disposez de la fixture `page` (Playwright) et de la fixture `uid`.

## 10. Rapports et debug

- **Rapport HTML** : `playwright-report/report.html` (`make report`).
- **JUnit** : `test-results/junit.xml` (pour la CI).
- **Échec d'un test** : capture, vidéo et trace conservées dans `test-results/`. Ouvrir une trace : `python -m playwright show-trace test-results/<test>/trace.zip`.
- **Message d'erreur** : indique le scénario, le numéro d'étape et l'action en échec (`étape 7/20 (click …)`).
- **Debug** : `PWDEBUG=1 pytest -k <ID>` ou `pytest --headed --slowmo 500`.

## 11. Structure technique

```
.
├── .env / .env.<nom>        # Valeurs communes / sélecteur de chaque environnement
├── .auth/<nom>.json         # Session SSO par environnement (non versionnée)
├── pytest.ini               # Options par défaut (navigateur, rapports, vidéo, trace)
├── conftest.py              # Fixtures : session SSO, uid, data ; déclaration des tags
├── Makefile                 # Raccourcis
├── requirements.txt
├── data/
│   └── <domaine>/
│       ├── *.scenarios.json # Scénarios déclaratifs
│       └── *.csv            # Jeux de données
├── tests/
│   └── <domaine>/test_<domaine>.py   # Point d'entrée du domaine (4 lignes)
├── data/scripts/            # injection_aca.py (login + contacts + dons)
├── hooks/                   # Fonctions Python appelées par les scénarios (action `call`)
├── scripts/                 # login.py (scénario LOGIN), record.py, run_csv.py
└── core/
    ├── env.py               # Choix de l'environnement (PORTAL_ENV), chemin de la session
    ├── scenario.py          # Schémas pydantic, chargement JSON/CSV, résolution des variables
    ├── runner.py            # Exécution des étapes, génération des cas de test
    └── recorder.py          # Conversion codegen -> étapes JSON
```

Flux : `scenario_params("<domaine>")` lit le JSON et le CSV et produit un cas pytest par scénario et par ligne CSV. `run_scenario` exécute les étapes une à une avec la fixture `page`. Les tags deviennent des markers, `skip` un `pytest.mark.skip`, et `anonymous` retire la session SSO du contexte du navigateur (voir `conftest.py`).

## 12. Limites connues

- Les actions dans une **iframe** ne sont pas supportées par l'enregistreur (avertissement affiché).
- L'enregistreur ne convertit pas toutes les actions Playwright (les actions ignorées sont signalées par `⚠`).
- Les sélecteurs enregistrés sont figés : si l'interface change, mettez à jour le JSON ou réenregistrez avec le même ID.
- En cas d'expiration de la session SSO, relancez `make login PORTAL_ENV=<organisation>`.
- Pas de réessai automatique en cas d'échec (ajoutez `pytest-rerunfailures` et `--reruns 2` si besoin en CI).
