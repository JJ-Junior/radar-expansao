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
# RADAR DE EXPANSAO - ETAPA 7: TESTES DE SEGURANCA
# =============================================================================
#
# OBJETIVO: garantir que o segredo do compartilhamento CNPJ venha somente do
#           ambiente e que a carga falhe de modo explicito sem configuracao.
# ENTRADA:  variavel de ambiente CNPJ_COMPARTILHAMENTO
# SAIDA:    assercoes pytest
#
# =============================================================================
# NOVIDADES DESTA ETAPA (vs o que voce ja aprendeu no curso)
# =============================================================================
#
# JA APRENDIDO:
#   - importar modulos Python e usar variaveis de ambiente
#
# NOVIDADES:
#   1. monkeypatch do pytest -> restaura o ambiente ao fim de cada teste
#   2. reload de modulo -> reavalia a configuracao sem depender de estado global
#
# INSTALACAO: pip install -r requirements-dev.txt
# COMO RODAR: python -m pytest tests/test_seguranca_bairros.py
#
# =============================================================================

# ============================== CONFIG ==============================
MODULO_CONFIG = "src.bairros.config"
MODULO_CNPJ = "src.bairros.base_cnpj"
# ====================================================================

import importlib

import pytest


def recarregar_modulos():
    """Recarrega a configuracao e o consumidor do segredo."""
    config = importlib.import_module(MODULO_CONFIG)
    cnpj = importlib.import_module(MODULO_CNPJ)
    return importlib.reload(config), importlib.reload(cnpj)


def test_compartilhamento_vem_do_ambiente(monkeypatch):
    """O valor de autenticacao e lido do ambiente, nao do codigo."""
    monkeypatch.setenv("CNPJ_COMPARTILHAMENTO", "segredo-de-teste")
    config, cnpj = recarregar_modulos()

    assert config.CNPJ_COMPARTILHAMENTO == "segredo-de-teste"
    assert cnpj.cabecalho_auth().startswith("Basic ")


def test_carga_falha_sem_compartilhamento(monkeypatch):
    """A rotina nao tenta baixar arquivos sem o segredo obrigatorio."""
    monkeypatch.delenv("CNPJ_COMPARTILHAMENTO", raising=False)
    _, cnpj = recarregar_modulos()

    with pytest.raises(RuntimeError, match="CNPJ_COMPARTILHAMENTO ausente"):
        cnpj.cabecalho_auth()
