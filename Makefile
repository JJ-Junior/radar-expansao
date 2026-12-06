# =============================================================================
# Radar de Expansao - atalhos do dia a dia
# =============================================================================
# make setup | run | test | lint | clean
# Pensado para Linux/macOS/WSL (o make cria .venv/bin). No Windows sem make,
# use .\run.ps1 ou os comandos "python -m ..." do README (secao 6).
# =============================================================================

PYTHON ?= python

.PHONY: setup run test lint clean

setup: ## cria o .venv, instala as dependencias fixadas e prepara o .env
	$(PYTHON) -m venv .venv
	.venv/bin/python -m pip install --upgrade pip
	.venv/bin/python -m pip install -r requirements-dev.txt
	@test -f .env || cp .env.example .env
	@echo "Pronto. Ative o ambiente: source .venv/bin/activate (e preencha o .env)"

run: ## pipeline ponta a ponta; argumentos extras: make run ARGS="--modo inicial"
	bash run.sh $(ARGS)

test: ## testes automatizados + contrato de qualidade dos snapshots
	$(PYTHON) -m pytest -q tests
	$(PYTHON) -m src.quality.validar --snapshot-dir site/dados --output output/qualidade-local.json

lint: ## lint (ruff) com as regras de ruff.toml
	$(PYTHON) -m ruff check src tests infra/radar-etl/disparador.py infra/radar-bairros/worker.py

clean: ## remove caches e artefatos gerados (output/)
	rm -rf .pytest_cache .ruff_cache output
	find . -type d -name __pycache__ -prune -exec rm -rf {} +