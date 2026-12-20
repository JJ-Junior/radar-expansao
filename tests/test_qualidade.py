# +======================================================================================+
# |                                                                                      |
# |    ____    ___   _   _      _     ____      ____     _     ___    ___     _          |
# |   / ___|  / _ \ | | | |    / \   |  _ \     |___ \  / |   / _ \  / _ \   / |         |
# |   \___ \ | | | || | | |   / _ \  | | | |      __) | | |  | | | || | | |  | |         |
# |    ___) || |_| || |_| |  / ___ \ | |_| |     / __/  | |  | |_| || |_| |  | |         |
# |   |____/  \__\_\ \___/  /_/   \_\|____/     |_____| |_|   \___/  \___/   |_|         |
# |                                                                                      |
# +======================================================================================+
#
# =============================================================================
# RADAR DE EXPANSAO - ETAPA 7: TESTES DE QUALIDADE
# =============================================================================
#
# OBJETIVO: garantir que o contrato de dados detecta nulos, duplicidades e
#           valores fora do intervalo antes da publicacao.
# ENTRADA:  DataFrames pequenos e copia versionada em src/app/dados_snapshot/
# SAIDA:    falha do pytest quando uma regra de qualidade deixa de funcionar
#
# NOVIDADES DESTA ETAPA:
#   1. testes de contrato -> exercitam as mesmas regras usadas antes da publicacao.
#
# INSTALACAO: pip install -r requirements.txt pytest
# COMO RODAR: python -m pytest -q tests/test_qualidade.py
#
# =============================================================================

# ============================== CONFIG ==============================
# Os contratos exercitados ficam em src/transformacao/qualidade.py.
# ====================================================================

from pathlib import Path

import pandas as pd

from src.transformacao.qualidade import validar_intervalos, validar_null_ratio, validar_unicidade, validar_pasta_snapshot


def test_detecta_null_ratio_acima_do_limite() -> None:
    """Reprova coluna obrigatoria com valor ausente."""
    resultado = validar_null_ratio("teste", pd.DataFrame({"id": [1, None]}), {"id": 0.0})
    assert resultado[0].passou is False
    assert resultado[0].observado == 0.5


def test_detecta_chave_duplicada() -> None:
    """Reprova duas linhas com a mesma chave."""
    resultado = validar_unicidade("teste", pd.DataFrame({"id": [1, 1]}), ("id",))
    assert resultado.passou is False
    assert resultado.observado == 2


def test_detecta_valor_fora_do_intervalo() -> None:
    """Reprova coordenada fora do dominio geografico."""
    resultado = validar_intervalos("teste", pd.DataFrame({"latitude": [0, 91]}), {"latitude": (-90, 90)})
    assert resultado[0].passou is False
    assert resultado[0].observado == 1


def test_snapshots_versionados_atendem_ao_contrato() -> None:
    """Confere o contrato dos snapshots gold mantidos pelo projeto."""
    relatorio = validar_pasta_snapshot(Path("src/app/dados_snapshot"))
    assert relatorio["status"] == "aprovado", relatorio
