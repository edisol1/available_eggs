# Convenience commands (macOS/Linux). Windows: see README for the two plain commands.
PYTHON ?= python3
VENV   := .venv
BIN    := $(VENV)/bin

.PHONY: run test seed docker clean

run: $(VENV)/.installed          ## create venv (first time only), install deps, start the app
	$(BIN)/python app.py

test: $(VENV)/.installed         ## run the test suite
	$(BIN)/python -m pytest -v

seed: $(VENV)/.installed         ## add 5 sample entries
	$(BIN)/python seed.py

docker:                          ## run in Docker (data kept in a named volume)
	docker compose up --build

clean:                           ## remove the venv and caches (keeps your data/)
	rm -rf $(VENV) .pytest_cache __pycache__ tests/__pycache__

$(VENV)/.installed: requirements.txt requirements-dev.txt
	$(PYTHON) -m venv $(VENV)
	$(BIN)/python -m pip install --quiet --upgrade pip
	$(BIN)/python -m pip install --quiet -r requirements-dev.txt
	touch $@
