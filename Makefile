# Works on Windows (Git Bash / PowerShell) and Linux/macOS.
ifeq ($(OS),Windows_NT)
VENV_BIN = .venv/Scripts
else
VENV_BIN = .venv/bin
endif
PY = $(VENV_BIN)/python

.PHONY: setup lint test mcp-smoke paper e0 e1 e2 reproduce

setup:
	python -m venv .venv
	$(PY) -m pip install --quiet --upgrade pip
	$(PY) -m pip install --quiet -e ".[dev]"

lint:
	$(PY) -m ruff check src tests

test:
	$(PY) -m pytest -q

# Later cards fill these in (SC-06, SC-07, SC-08, SC-09).
mcp-smoke:
	$(PY) -m pwarm.mcp_local.smoke

paper:
	pdflatex -interaction=nonstopmode -halt-on-error -output-directory=paper paper/main.tex
	cd paper && bibtex main
	pdflatex -interaction=nonstopmode -halt-on-error -output-directory=paper paper/main.tex
	pdflatex -interaction=nonstopmode -halt-on-error -output-directory=paper paper/main.tex

e0 e1 e2 reproduce:
	@echo "$@: not implemented yet"
