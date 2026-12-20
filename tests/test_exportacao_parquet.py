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
# RADAR DE EXPANSAO - ETAPA 7: TESTE DA PERSISTENCIA COLUNAR
# =============================================================================
#
# OBJETIVO: comprovar compressao Snappy e particionamento ano/mes do artefato
#           final sem depender do banco de producao.
# ENTRADA:  DataFrame sintetico com timestamp de calculo
# SAIDA:    arquivo Parquet temporario validado pelo pytest
#
# NOVIDADES DESTA ETAPA:
#   1. compressao e particao -> o teste le os metadados do arquivo Parquet.
#
# INSTALACAO: pip install -r requirements.txt pytest
# COMO RODAR: python -m pytest -q tests/test_exportacao_parquet.py
# =============================================================================

# ============================== CONFIG ==============================
# O destino e substituido por tmp_path em cada teste.
# ====================================================================

from pathlib import Path

import pandas as pd
import pyarrow.parquet as parquet

import src.exportacao.exportar_site as exportador


def test_exporta_parquet_snappy_particionado(tmp_path: Path, monkeypatch) -> None:
    """Escreve um artefato Snappy na particao temporal esperada."""
    monkeypatch.setattr(exportador, "PASTA_PARQUET", tmp_path / "parquet")
    tabelas = {"teste": pd.DataFrame({"id": [1], "calculado_em": ["2026-11-28T09:30:00+00:00"]})}

    resultado = exportador.exportar_parquet(tabelas)

    caminho = tmp_path / "parquet" / "teste" / "ano=2026" / "mes=11" / "dados.parquet"
    assert resultado == {"teste": 1}
    assert caminho.exists()
    assert parquet.ParquetFile(caminho).metadata.row_group(0).column(0).compression == "SNAPPY"
