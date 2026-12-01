PY := .venv/bin/python
.PHONY: install login test smoke domaine csv record report

install:
	python3 -m venv .venv
	$(PY) -m pip install -r requirements.txt
	$(PY) -m playwright install chromium

login:            ## Enregistre la session SSO
	$(PY) -m scripts.login
test:             ## Tous les tests
	$(PY) -m pytest
smoke:            ## Scénarios @smoke
	$(PY) -m pytest -m smoke
domaine:          ## make domaine D=contacts
	$(PY) -m pytest tests/$(D)
csv:              ## make csv D=contacts F=fichier.csv
	$(PY) -m scripts.run_csv $(D) $(F)
record:           ## make record ARGS='contacts creation CTC-002 "Titre" @smoke'
	$(PY) -m scripts.record $(ARGS)
report:
	open playwright-report/report.html
