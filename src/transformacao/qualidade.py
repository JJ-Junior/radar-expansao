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
# RADAR DE EXPANSAO - ETAPA 7: QUALIDADE E CONTRATO DOS DADOS
# =============================================================================
#
# OBJETIVO: validar schema, nulos, unicidade e intervalos das tabelas gold e
#           gerar um relatorio JSON reproduzivel da qualidade da exportacao.
# ENTRADA:  DataFrames da camada gold ou copia colunar em src/app/dados_snapshot/
# SAIDA:    relatorio JSON em output/qualidade.json
#
# =============================================================================
# NOVIDADES DESTA ETAPA (vs o que voce ja aprendeu no curso)
# =============================================================================
#
# JA APRENDIDO:
#   - DataFrames pandas e leitura de JSON
#   - funcoes pequenas com retorno estruturado
#
# NOVIDADES:
#   1. contrato de dados       -> schema e regras de qualidade ficam declarados
#                                 em uma estrutura unica, antes das validacoes.
#   2. null ratio              -> mede a proporcao de valores ausentes por coluna.
#   3. relatorio atomico       -> grava primeiro um arquivo temporario e troca o
#                                 destino apenas quando o JSON esta completo.
#   4. contrato condicional    -> as colunas de persistencia (v0.15) so sao
#                                 exigidas quando existem no snapshot; copias
#                                 antigas continuam validas sem elas
#
# INSTALACAO: pip install -r requirements.txt
# COMO RODAR: python -m src.transformacao.qualidade --snapshot-dir src/app/dados_snapshot
#
# =============================================================================

# ============================== CONFIG ==============================
PASTA_SNAPSHOT_PADRAO = "src/app/dados_snapshot"
PASTA_SAIDA_PADRAO = "output"
ARQUIVO_RELATORIO_PADRAO = "qualidade.json"
LIMITE_NULOS_PADRAO = 1.0
SINAIS_PERSISTENCIA = ("selic", "dolar", "ipca")
SUFIXOS_PERSISTENCIA = ("classificacao", "escore_persistencia", "direcao_longa",
                        "direcao_curta", "cobertura_pct")
DOMINIO_CLASSIFICACAO = ("estavel", "persistente_alta", "persistente_queda",
                         "pico_transitorio", "reversao_curta", "dados_insuficientes")
# ====================================================================


import argparse
import json
import os
import tempfile
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping, Sequence

import pandas as pd


@dataclass(frozen=True)
class ResultadoValidacao:
    """Representa uma regra de qualidade executada sobre uma tabela."""

    nome: str
    tipo: str
    passou: bool
    esperado: Any
    observado: Any
    detalhes: str


CONTRATOS: dict[str, dict[str, Any]] = {
    "indicadores_municipio": {
        "colunas": (
            "municipio_id", "municipio_nome", "uf_sigla", "regiao_sigla",
            "regiao_imediata_id", "regiao_imediata_nome", "populacao",
            "populacao_ano", "populacao_censo_2022", "crescimento_pop_aa",
            "pib_mil_reais", "pib_ano", "pib_per_capita",
            "pib_per_capita_tendencia", "tendencia_ano_inicial",
            "renda_dom_per_capita", "renda_ano", "academias_qtd", "academias_ano",
            "academias_por_10mil_hab", "salario_medio", "salario_ano", "atualizado_em",
            "latitude", "longitude", "faixa_renda", "populacao_projetada",
            "ano_projecao", "densidade_referencia", "lacuna_academias", "estimativa",
        ),
        "chaves": ("municipio_id",),
        "nulos": {"municipio_id": 0.0, "municipio_nome": 0.0, "uf_sigla": 0.0,
                  "latitude": 0.0, "longitude": 0.0},
        "intervalos": {"latitude": (-90.0, 90.0), "longitude": (-180.0, 180.0),
                        "faixa_renda": (1.0, 5.0)},
    },
    "ranking_expansao": {
        "colunas": (
            "municipio_id", "municipio_nome", "uf_sigla", "regiao_sigla",
            "regiao_imediata_id", "regiao_imediata_nome", "populacao",
            "nota_mercado", "nota_poder_compra", "nota_espaco_competitivo",
            "nota_crescimento", "nota_riqueza_nivel", "nota_riqueza_tendencia",
            "nota_riqueza", "nota_mercado_formal", "nota_final", "posicao_brasil",
            "posicao_regiao", "posicao_uf", "dados_incompletos", "criterios_ausentes",
            "peso_considerado", "verificar_concorrencia", "recomendado_top5",
            "ordem_recomendacao", "versao_pesos", "calculado_em", "elegivel_recomendacao",
            "latitude", "longitude",
        ),
        "chaves": ("municipio_id",),
        "nulos": {"municipio_id": 0.0, "municipio_nome": 0.0, "nota_final": 0.0,
                  "posicao_brasil": 0.0, "calculado_em": 0.0},
        "intervalos": {"nota_final": (0.0, 100.0), "peso_considerado": (0.0, 1.0),
                        "latitude": (-90.0, 90.0), "longitude": (-180.0, 180.0)},
    },
    "ranking_criterio": {
        "colunas": ("criterio", "grupo", "descricao", "fonte", "peso", "sentido", "ordem", "versao_pesos"),
        "chaves": ("criterio",),
        "nulos": {"criterio": 0.0, "peso": 0.0, "ordem": 0.0},
        "intervalos": {"peso": (0.0, 1.0)},
    },
    "parametro_ranking": {
        "colunas": ("parametro", "valor", "descricao", "versao_pesos"),
        "chaves": ("parametro",),
        "nulos": {"parametro": 0.0, "valor": 0.0},
        "intervalos": {"valor": (0.0, 1_000_000_000_000.0)},
    },
    "contexto_macro": {
        "colunas": ("mes", "mes_parcial", "selic_meta", "selic_var_12m_pp", "dolar_medio",
                     "dolar_var_12m_pct", "ipca_mensal", "ipca_12m", "atualizado_em"),
        "chaves": ("mes",),
        "nulos": {"mes": 0.0, "mes_parcial": 0.0, "atualizado_em": 0.0},
        "intervalos": {},
    },
    "momento_expansao": {
        "colunas": ("mes", "sinal_juros", "sinal_inflacao", "sinal_cambio", "pontuacao",
                     "recomendacao", "justificativa", "atualizado_em"),
        "chaves": ("mes",),
        "nulos": {"mes": 0.0, "sinal_juros": 0.0, "sinal_inflacao": 0.0,
                  "sinal_cambio": 0.0, "pontuacao": 0.0, "recomendacao": 0.0},
        "intervalos": {"pontuacao": (-3.0, 3.0)},
    },
    "momento_atual": {
        "colunas": ("momento_id", "mes", "janela_dias", "ref_juros", "ref_cambio", "ref_inflacao",
                     "sinal_juros", "sinal_inflacao", "sinal_cambio", "pontuacao", "recomendacao",
                     "justificativa", "atualizado_em"),
        "chaves": ("momento_id",),
        "nulos": {"momento_id": 0.0, "mes": 0.0, "janela_dias": 0.0,
                  "sinal_juros": 0.0, "sinal_inflacao": 0.0, "sinal_cambio": 0.0},
        "intervalos": {"pontuacao": (-3.0, 3.0), "janela_dias": (1.0, 366.0)},
    },
}


def _resultado(nome: str, tipo: str, passou: bool, esperado: Any, observado: Any, detalhes: str) -> ResultadoValidacao:
    """Cria um resultado com valores serializaveis em JSON."""
    return ResultadoValidacao(nome, tipo, bool(passou), esperado, observado, detalhes)


def validar_schema(nome: str, quadro: pd.DataFrame, colunas: Sequence[str]) -> ResultadoValidacao:
    """Confere se todas as colunas obrigatorias do contrato existem."""
    ausentes = [coluna for coluna in colunas if coluna not in quadro.columns]
    passou = not ausentes
    return _resultado(f"{nome}.schema", "schema", passou, list(colunas), list(quadro.columns),
                      "ok" if passou else f"colunas ausentes: {', '.join(ausentes)}")


def validar_null_ratio(nome: str, quadro: pd.DataFrame, limites: Mapping[str, float]) -> list[ResultadoValidacao]:
    """Calcula o percentual nulo e compara com o limite de cada coluna."""
    resultados: list[ResultadoValidacao] = []
    total = len(quadro)
    for coluna, limite in limites.items():
        if coluna not in quadro:
            resultados.append(_resultado(f"{nome}.null_ratio.{coluna}", "null_ratio", False,
                                         limite, None, "coluna ausente"))
            continue
        nulos = int(quadro[coluna].isna().sum())
        proporcao = nulos / total if total else 0.0
        resultados.append(_resultado(f"{nome}.null_ratio.{coluna}", "null_ratio",
                                     proporcao <= limite, limite, round(proporcao, 6),
                                     f"{nulos} nulos em {total} linhas"))
    return resultados


def validar_unicidade(nome: str, quadro: pd.DataFrame, chaves: Sequence[str]) -> ResultadoValidacao:
    """Confere se a combinacao de chaves nao possui duplicatas."""
    ausentes = [coluna for coluna in chaves if coluna not in quadro.columns]
    if ausentes:
        return _resultado(f"{nome}.unicidade", "unicidade", False, 0, None,
                          f"chaves ausentes: {', '.join(ausentes)}")
    duplicatas = int(quadro.duplicated(subset=list(chaves), keep=False).sum())
    return _resultado(f"{nome}.unicidade", "unicidade", duplicatas == 0, 0, duplicatas,
                      f"chaves: {', '.join(chaves)}")


def validar_intervalos(nome: str, quadro: pd.DataFrame, intervalos: Mapping[str, tuple[float, float]]) -> list[ResultadoValidacao]:
    """Confere se os valores numericos estao dentro dos limites declarados."""
    resultados: list[ResultadoValidacao] = []
    for coluna, (minimo, maximo) in intervalos.items():
        if coluna not in quadro:
            resultados.append(_resultado(f"{nome}.range.{coluna}", "range", False,
                                         [minimo, maximo], None, "coluna ausente"))
            continue
        valores = pd.to_numeric(quadro[coluna], errors="coerce").dropna()
        invalidos = valores[(valores < minimo) | (valores > maximo)]
        resultados.append(_resultado(f"{nome}.range.{coluna}", "range", len(invalidos) == 0,
                                     [minimo, maximo], int(len(invalidos)),
                                     f"{len(valores)} valores numericos avaliados"))
    return resultados


def validar_persistencia(nome: str, quadro: pd.DataFrame) -> list[ResultadoValidacao]:
    """Regras das colunas de persistencia (v0.15), so quando elas existem no snapshot."""
    resultados: list[ResultadoValidacao] = []
    for sinal in SINAIS_PERSISTENCIA:
        colunas = [f"{sinal}_{sufixo}" for sufixo in SUFIXOS_PERSISTENCIA]
        presentes = [coluna for coluna in colunas if coluna in quadro.columns]
        if not presentes:
            continue  # snapshot anterior a v0.15: sem colunas novas, sem regras novas
        ausentes = [coluna for coluna in colunas if coluna not in quadro.columns]
        if ausentes:
            resultados.append(_resultado(f"{nome}.persistencia.{sinal}.schema", "schema", False,
                                         colunas, presentes, f"colunas ausentes: {', '.join(ausentes)}"))
            continue
        classificacao = quadro[colunas[0]].astype("string").fillna("")
        fora_dominio = int((~classificacao.isin(DOMINIO_CLASSIFICACAO)).sum())
        resultados.append(_resultado(f"{nome}.persistencia.{sinal}.dominio", "dominio",
                                     fora_dominio == 0, list(DOMINIO_CLASSIFICACAO), fora_dominio,
                                     f"{len(quadro)} linhas avaliadas"))
        escore = pd.to_numeric(quadro[colunas[1]], errors="coerce")
        fora_faixa = int(((escore < 0) | (escore > 100)).sum())
        resultados.append(_resultado(f"{nome}.persistencia.{sinal}.escore_faixa", "range",
                                     fora_faixa == 0, [0.0, 100.0], fora_faixa,
                                     "escore entre 0 e 100 quando preenchido"))
        insuficiente = classificacao == "dados_insuficientes"
        incoerentes = int((escore.isna() != insuficiente).sum())
        resultados.append(_resultado(f"{nome}.persistencia.{sinal}.escore_nulo", "coerencia",
                                     incoerentes == 0, 0, incoerentes,
                                     "escore nulo somente em dados_insuficientes"))
        cobertura = pd.to_numeric(quadro[colunas[4]], errors="coerce")
        cobertura_ruim = int((cobertura.isna() | (cobertura < 0) | (cobertura > 100)).sum())
        resultados.append(_resultado(f"{nome}.persistencia.{sinal}.cobertura", "range",
                                     cobertura_ruim == 0, [0.0, 100.0], cobertura_ruim,
                                     "cobertura preenchida e entre 0 e 100"))
    return resultados


def validar_tabela(nome: str, quadro: pd.DataFrame, contrato: Mapping[str, Any]) -> list[ResultadoValidacao]:
    """Executa todas as regras declaradas para uma tabela."""
    resultados = [validar_schema(nome, quadro, contrato["colunas"])]
    resultados.extend(validar_null_ratio(nome, quadro, contrato.get("nulos", {})))
    resultados.append(validar_unicidade(nome, quadro, contrato.get("chaves", ())))
    resultados.extend(validar_intervalos(nome, quadro, contrato.get("intervalos", {})))
    resultados.extend(validar_persistencia(nome, quadro))
    return resultados


def validar_gold(tabelas: Mapping[str, pd.DataFrame]) -> dict[str, Any]:
    """Valida as tabelas gold e devolve o relatorio completo."""
    resultados: list[ResultadoValidacao] = []
    detalhes_tabelas: dict[str, Any] = {}
    for nome, contrato in CONTRATOS.items():
        quadro = tabelas.get(nome)
        if quadro is None:
            resultados.append(_resultado(f"{nome}.presenca", "presenca", False, True, False,
                                         "tabela ausente"))
            continue
        resultados_tabela = validar_tabela(nome, quadro, contrato)
        resultados.extend(resultados_tabela)
        detalhes_tabelas[nome] = {"linhas": int(len(quadro)), "colunas": list(quadro.columns)}

    passou = all(resultado.passou for resultado in resultados)
    total = len(resultados)
    aprovados = sum(resultado.passou for resultado in resultados)
    return {
        "gerado_em": datetime.now().astimezone().isoformat(timespec="seconds"),
        "status": "aprovado" if passou else "reprovado",
        "resumo": {"total": total, "aprovados": aprovados, "reprovados": total - aprovados},
        "tabelas": detalhes_tabelas,
        "testes": [asdict(resultado) for resultado in resultados],
    }


def ler_snapshot(caminho: Path) -> pd.DataFrame:
    """Le um snapshot colunar conforme o contrato da copia de contingencia."""
    with caminho.open(encoding="utf-8") as arquivo:
        conteudo = json.load(arquivo)
    colunas = conteudo.get("colunas")
    linhas = conteudo.get("linhas")
    if not isinstance(colunas, list) or not isinstance(linhas, list):
        raise ValueError(f"snapshot invalido: {caminho}")
    if any(not isinstance(linha, list) or len(linha) != len(colunas) for linha in linhas):
        raise ValueError(f"snapshot com quantidade de valores inconsistente: {caminho}")
    return pd.DataFrame(linhas, columns=colunas)


def validar_pasta_snapshot(pasta: Path) -> dict[str, Any]:
    """Carrega os snapshots gold e executa as validacoes."""
    tabelas: dict[str, pd.DataFrame] = {}
    erros: list[str] = []
    for nome in CONTRATOS:
        caminho = pasta / f"{nome}.json"
        if not caminho.exists():
            erros.append(f"arquivo ausente: {caminho}")
            continue
        try:
            tabelas[nome] = ler_snapshot(caminho)
        except (OSError, ValueError, json.JSONDecodeError) as erro:
            erros.append(str(erro))
    relatorio = validar_gold(tabelas)
    if erros:
        relatorio["status"] = "reprovado"
        relatorio["erros_leitura"] = erros
        relatorio["resumo"]["reprovados"] += len(erros)
    return relatorio


def escrever_relatorio(relatorio: Mapping[str, Any], destino: Path) -> None:
    """Grava o relatorio JSON de forma atomica."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    fd, temporario = tempfile.mkstemp(prefix=f".{destino.name}.", suffix=".tmp", dir=destino.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as arquivo:
            json.dump(relatorio, arquivo, ensure_ascii=False, indent=2)
            arquivo.write("\n")
            arquivo.flush()
            os.fsync(arquivo.fileno())
        os.replace(temporario, destino)
    finally:
        if os.path.exists(temporario):
            os.unlink(temporario)


def main() -> int:
    """Valida snapshots e grava o relatorio da execucao."""
    parser = argparse.ArgumentParser(description="Valida os snapshots gold do Radar de Expansao")
    parser.add_argument("--snapshot-dir", type=Path, default=Path(PASTA_SNAPSHOT_PADRAO))
    parser.add_argument("--output", type=Path, default=Path(PASTA_SAIDA_PADRAO) / ARQUIVO_RELATORIO_PADRAO)
    argumentos = parser.parse_args()
    relatorio = validar_pasta_snapshot(argumentos.snapshot_dir)
    escrever_relatorio(relatorio, argumentos.output)
    print(json.dumps(relatorio["resumo"], ensure_ascii=False))
    return 0 if relatorio["status"] == "aprovado" else 1


if __name__ == "__main__":
    raise SystemExit(main())
