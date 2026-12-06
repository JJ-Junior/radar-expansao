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
# RADAR DE EXPANSAO - ETAPA 7: ORQUESTRACAO PONTA A PONTA
# =============================================================================
#
# OBJETIVO: executar estrutura, ingestao, transformacao e exportacao em uma
#           unica chamada, registrando o resultado de cada etapa em JSON.
# ENTRADA:  .env, banco Postgres e APIs publicas configuradas no projeto
# SAIDA:    output/execucao.json, snapshots do site e Parquet particionado
#
# =============================================================================
# NOVIDADES DESTA ETAPA (vs o que voce ja aprendeu no curso)
# =============================================================================
#
# JA APRENDIDO:
#   - executar modulos Python com python -m
#   - codigo de saida para indicar sucesso ou falha
#
# NOVIDADES:
#   1. subprocess seguro        -> cada etapa e executada sem shell e com o
#                                  mesmo interpretador do comando principal.
#   2. relatorio de execucao    -> duracao, status e saida resumida ficam em
#                                  output/execucao.json para auditoria.
#
# INSTALACAO: pip install -r requirements.txt
# COMO RODAR: python -m src.pipeline.run --modo incremental
#
# =============================================================================

# ============================== CONFIG ==============================
PASTA_SAIDA_PADRAO = "output"
ARQUIVO_EXECUCAO = "execucao.json"
LIMITE_LINHAS_SAIDA = 20
# ====================================================================


import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Sequence


RAIZ = Path(__file__).resolve().parents[2]


def _agora() -> str:
    """Devolve o horario local com fuso no formato ISO."""
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _linhas_finais(texto: str) -> list[str]:
    """Retorna apenas o final da saida para evitar gravar dados sensiveis em excesso."""
    linhas = [linha for linha in texto.splitlines() if linha.strip()]
    return linhas[-LIMITE_LINHAS_SAIDA:]


def _gravar_relatorio(relatorio: dict[str, Any], destino: Path) -> None:
    """Grava o relatorio da rodada com troca atomica."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporario = destino.with_suffix(".tmp")
    temporario.write_text(json.dumps(relatorio, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temporario, destino)


def _comando(modulo: str, argumentos: Sequence[str] = ()) -> list[str]:
    """Monta um comando sem shell injection."""
    return [sys.executable, "-m", modulo, *argumentos]


def executar_etapa(nome: str, comando: Sequence[str], relatorio: dict[str, Any], destino: Path) -> None:
    """Executa uma etapa e atualiza o relatorio antes de propagar falhas."""
    inicio = time.monotonic()
    print(f"\n==> {nome}: {' '.join(comando)}")
    processo = subprocess.run(comando, cwd=RAIZ, text=True, capture_output=True, check=False)
    saida = "\n".join(_linhas_finais(f"{processo.stdout}\n{processo.stderr}"))
    etapa = {
        "nome": nome,
        "iniciado_em": _agora(),
        "duracao_segundos": round(time.monotonic() - inicio, 3),
        "codigo_saida": processo.returncode,
        "status": "aprovado" if processo.returncode == 0 else "reprovado",
        "saida_final": saida,
    }
    relatorio["etapas"].append(etapa)
    _gravar_relatorio(relatorio, destino)
    if processo.stdout:
        print(processo.stdout, end="")
    if processo.stderr:
        print(processo.stderr, end="", file=sys.stderr)
    if processo.returncode != 0:
        raise RuntimeError(f"etapa {nome} falhou com codigo {processo.returncode}")


def main() -> int:
    """Executa o pipeline completo e retorna codigo de processo."""
    parser = argparse.ArgumentParser(description="Executa o Radar de Expansao ponta a ponta")
    parser.add_argument("--modo", choices=("inicial", "incremental"), default="incremental")
    parser.add_argument("--fonte", nargs="+", choices=("ibge", "bcb"), default=("ibge", "bcb"))
    parser.add_argument("--sem-testes-sql", action="store_true")
    argumentos = parser.parse_args()

    destino = RAIZ / PASTA_SAIDA_PADRAO / ARQUIVO_EXECUCAO
    relatorio: dict[str, Any] = {
        "pipeline": "radar-expansao",
        "modo": argumentos.modo,
        "iniciado_em": _agora(),
        "status": "em_execucao",
        "etapas": [],
    }
    _gravar_relatorio(relatorio, destino)

    ingestao = "src.ingestao.carga_inicial" if argumentos.modo == "inicial" else "src.ingestao.carga_incremental"
    argumentos_ingestao = ["--fonte", *argumentos.fonte, "--disparado-por", "manual"]
    try:
        executar_etapa("estrutura", _comando("src.transformacao.criar_estrutura"), relatorio, destino)
        executar_etapa("ingestao", _comando(ingestao, argumentos_ingestao), relatorio, destino)
        argumentos_transformacao = []
        if argumentos.sem_testes_sql:
            argumentos_transformacao.append("--sem-testes")
        executar_etapa("transformacao", _comando("src.transformacao.executar", argumentos_transformacao), relatorio, destino)
        executar_etapa("exportacao_e_qualidade", _comando("src.exportacao.exportar_site"), relatorio, destino)
    except (OSError, RuntimeError) as erro:
        relatorio["status"] = "reprovado"
        relatorio["erro"] = str(erro)
        relatorio["finalizado_em"] = _agora()
        _gravar_relatorio(relatorio, destino)
        return 1

    relatorio["status"] = "aprovado"
    relatorio["finalizado_em"] = _agora()
    _gravar_relatorio(relatorio, destino)
    print(f"\nExecucao aprovada. Relatorio: {destino.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
