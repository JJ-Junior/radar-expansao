#!/usr/bin/env bash
# =============================================================================
# Radar de Expansao - pipeline ponta a ponta (wrapper de src/pipeline/run.py)
# =============================================================================
# Uso: ./run.sh [--modo inicial|incremental] [--fonte ibge bcb] [--sem-testes-sql]
# Sem argumentos: carga incremental (o mesmo caminho da agenda semanal do n8n).
# Requer .env preenchido (modelo em .env.example) e o banco acessivel.
# =============================================================================
set -euo pipefail

cd "$(dirname "$0")"

if [[ ! -f .env ]]; then
    echo "ERRO: .env ausente. Copie .env.example para .env e preencha as credenciais." >&2
    exit 1
fi

if [[ $# -eq 0 ]]; then
    set -- --modo incremental
fi

exec python -m src.pipeline.run "$@"