ifeq ($(OS),Windows_NT)
	VENV_PY := .venv/Scripts/python.exe
	SYS_PY := python
else
	VENV_PY := .venv/bin/python
	SYS_PY := python3
endif

PYTHON := $(if $(wildcard $(VENV_PY)),$(VENV_PY),$(SYS_PY))

.PHONY: setup film radio test validate

setup:
	@if [ ! -f "$(VENV_PY)" ]; then $(SYS_PY) -m venv .venv && $(VENV_PY) -m pip install -r requirements.txt; fi

film:
	$(PYTHON) -m pipeline.run --mode full

radio:
	$(PYTHON) -m pipeline.run --mode radio

validate:
	$(PYTHON) -m pipeline.run --mode full --dry-run

test:
	$(PYTHON) -m pytest -v
