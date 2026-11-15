PYTHON ?= python3

.PHONY: install test lint build doctor

install:
	$(PYTHON) -m pip install -e ".[dev,full]"

test:
	PYTHONPATH=src $(PYTHON) -m pytest

lint:
	$(PYTHON) -m ruff check src tests

build:
	$(PYTHON) -m hatchling build -t wheel

doctor:
	PYTHONPATH=src $(PYTHON) -m ytlab doctor
