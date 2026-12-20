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
# RADAR DE EXPANSAO - ETAPA 7: DADOS DO SITE DE APOIO E COPIA DO DASHBOARD
# =============================================================================
#
# OBJETIVO: gerar os JSON que o site de apoio le e que o dashboard usa como
#           copia de contingencia quando a API da gold nao responde
#           (contrato em site/dados/README.md).
# ENTRADA:  tabelas gold.* do Supabase autohospedado via Docker (conexao pelo
#           .env, incluindo DB_SSLMODE) + contagem de linhas das camadas
#           bronze, silver e gold
# SAIDA:    site/dados/*.json, site/img/previa.jpg, output/qualidade.json e
#           output/parquet/ (substitui os arquivos a cada execucao)
#
# =============================================================================
# NOVIDADES DESTA ETAPA (vs o que voce ja aprendeu no curso)
# =============================================================================
#
# JA APRENDIDO:
#   - pandas.read_sql com SQLAlchemy e credenciais no .env
#   - gravar JSON com o modulo json
#
# NOVIDADES:
#   1. JSON colunar            -> {"colunas": [...], "linhas": [[...]]}: os nomes
#                                 das colunas aparecem uma vez so; arquivo menor
#   2. df.to_json(orient="split") -> o pandas ja entrega colunas + linhas e troca
#                                 NaN por null (o JSON nao aceita NaN)
#   3. Decimal -> float        -> o Postgres devolve numeric como Decimal, que o
#                                 JSON nao conhece; vira numero comum antes
#   4. information_schema      -> catalogo do Postgres para listar as tabelas de
#                                 cada camada e contar as linhas
#   5. site estatico           -> o navegador le arquivos prontos e o dashboard
#                                 abre mesmo sem segredo; nenhuma credencial do
#                                 banco vai para os arquivos
#
# INSTALACAO: pip install -r requirements.txt
# COMO RODAR: python -m src.exportacao.exportar_site
#
# =============================================================================

# ============================== CONFIG ==============================
SCHEMA_GOLD = "gold"
TABELAS = [                   # arquivo site/dados/<tabela>.json  <-  gold.<tabela>
    "indicadores_municipio",
    "ranking_expansao",
    "ranking_criterio",
    "parametro_ranking",
    "contexto_macro",
    "momento_expansao",
    "momento_atual",          # semaforo de hoje (janela movel ate o ultimo fechamento)
]
ORDEM = {                     # ordenacao das linhas em cada arquivo
    "indicadores_municipio": "municipio_id",
    "ranking_expansao": "posicao_brasil",
    "ranking_criterio": "ordem",
    "parametro_ranking": "parametro",
    "contexto_macro": "mes",
    "momento_expansao": "mes",
    "momento_atual": "momento_id",
}
CAMADAS = ["bronze", "silver", "gold"]   # contagem de linhas (meta.json)
POPULACAO_MINIMA = 50_000                # so informativo no meta.json (o corte vale na gold)
ANO_CENSO = 2022
CASAS_DECIMAIS = 6
PASTA_PARQUET_RELATIVA = "output/parquet"
ARQUIVO_QUALIDADE_RELATIVO = "output/qualidade.json"
# ====================================================================

import json
import os
import shutil
import sys
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pandas as pd

from src.transformacao.qualidade import escrever_relatorio, validar_gold

RAIZ = Path(__file__).resolve().parents[2]
PASTA_SAIDA = RAIZ / "site" / "dados"
PASTA_PARQUET = RAIZ / PASTA_PARQUET_RELATIVA
ARQUIVO_QUALIDADE = RAIZ / ARQUIVO_QUALIDADE_RELATIVO


def conectar_banco() -> Any:
    """Cria a engine do SQLAlchemy com as variaveis do .env (Supabase autohospedado via Docker)."""
    from dotenv import load_dotenv
    from sqlalchemy import create_engine
    from sqlalchemy.engine import URL

    load_dotenv(RAIZ / ".env")  # credenciais vem do .env, nunca do codigo
    faltando = [v for v in ["DB_HOST", "DB_PORT", "DB_NAME", "DB_USER", "DB_PASSWORD"] if not os.getenv(v)]
    if faltando:
        sys.exit(f"Variaveis ausentes no .env: {', '.join(faltando)}")
    url = URL.create("postgresql+psycopg2", username=os.getenv("DB_USER"), password=os.getenv("DB_PASSWORD"),
                     host=os.getenv("DB_HOST"), port=int(os.getenv("DB_PORT")), database=os.getenv("DB_NAME"),
                     query={"sslmode": os.getenv("DB_SSLMODE") or "require"})  # require | verify-full | disable
    return create_engine(url)


def contar_camadas(engine: Any) -> dict[str, list[dict[str, Any]] | None]:
    """Tabelas e quantidade de linhas de cada camada (bronze, silver, gold)."""
    from sqlalchemy import text

    resultado = {}
    with engine.connect() as conexao:
        for camada in CAMADAS:
            tabelas = conexao.execute(text(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = :schema AND table_type = 'BASE TABLE' ORDER BY table_name"
            ), {"schema": camada}).scalars().all()
            # nomes vem do catalogo do proprio banco, por isso podem entrar na consulta
            resultado[camada] = [
                {"tabela": f"{camada}.{t}",
                 "linhas": conexao.execute(text(f'SELECT count(*) FROM "{camada}"."{t}"')).scalar()}
                for t in tabelas
            ] or None
    return resultado


def maior_ano(df: pd.DataFrame, coluna: str) -> int | None:
    """Maior valor de uma coluna de ano, ou None se a coluna nao existe ou esta vazia."""
    if coluna not in df or df[coluna].dropna().empty:
        return None
    return int(df[coluna].max())


def ler_gold() -> dict[str, Any]:
    """Le as tabelas gold.* e os metadados que o dashboard mostra."""
    engine = conectar_banco()
    try:
        tabelas = {t: pd.read_sql(f"SELECT * FROM {SCHEMA_GOLD}.{t} ORDER BY {ORDEM[t]}", engine) for t in TABELAS}
        ind, macro, criterios = tabelas["indicadores_municipio"], tabelas["contexto_macro"], tabelas["ranking_criterio"]
        com_selic = macro.dropna(subset=["selic_meta"])
        ultimo_mes = pd.to_datetime(com_selic["mes"]).max() if len(com_selic) else None
        return {
            "gerado_em": datetime.now().astimezone().isoformat(timespec="seconds"),
            "periodos": {
                "populacao": maior_ano(ind, "populacao_ano"),
                "censo": ANO_CENSO,
                "pib": maior_ano(ind, "pib_ano"),
                "academias": maior_ano(ind, "academias_ano"),
                "salario": maior_ano(ind, "salario_ano"),
                "macro_ate": f"{ultimo_mes:%Y-%m}" if ultimo_mes is not None else None,
            },
            "versao_pesos": str(criterios["versao_pesos"].iloc[0]) if len(criterios) else None,
            "populacao_minima_universo": POPULACAO_MINIMA,
            "camadas": contar_camadas(engine),
            "tabelas": tabelas,
        }
    finally:
        engine.dispose()


def separar_aviso_estimativa(tabelas: dict[str, pd.DataFrame]) -> str | None:
    """O aviso de estimativa e o mesmo texto em todas as linhas: vai uma vez para o meta.json.

    Na tabela fica so verdadeiro/falso (a linha tem estimativa), o que corta ~1 MB do arquivo.
    """
    ind = tabelas["indicadores_municipio"]
    if "estimativa" not in ind:
        return None
    textos = ind["estimativa"].dropna().astype(str).str.strip()
    textos = textos[textos != ""]
    ind["estimativa"] = ind["estimativa"].notna() & (ind["estimativa"].astype(str).str.strip() != "")
    return textos.mode().iloc[0] if len(textos) else None


def preparar(df: pd.DataFrame) -> pd.DataFrame:
    """Decimal vira float; texto sem espaco no fim; datas em ISO; 'mes' vira AAAA-MM-DD (o contrato pede data sem hora)."""
    df = df.copy()
    for coluna in df.columns:
        if coluna == "mes":
            df[coluna] = pd.to_datetime(df[coluna]).dt.strftime("%Y-%m-%d")
        elif pd.api.types.is_datetime64_any_dtype(df[coluna]):
            df[coluna] = df[coluna].map(lambda v: v.isoformat() if pd.notna(v) else None)
        elif df[coluna].dtype == object and df[coluna].map(lambda v: isinstance(v, date)).any():
            # colunas date do Postgres (ref_cambio, dolar_ultimo_data...) chegam como datetime.date
            df[coluna] = df[coluna].map(lambda v: v.isoformat() if isinstance(v, date) else None)
        elif df[coluna].dtype == object and df[coluna].map(lambda v: isinstance(v, Decimal)).any():
            df[coluna] = df[coluna].map(lambda v: float(v) if isinstance(v, Decimal) else v)
        elif df[coluna].dtype == object or pd.api.types.is_string_dtype(df[coluna]):
            # colunas char(2) do Postgres vem com espaco no fim ("N "); o dashboard compara siglas exatas
            df[coluna] = df[coluna].map(lambda v: v.rstrip() if isinstance(v, str) else v)
    return df


def gravar_tabela(nome: str, df: pd.DataFrame, gerado_em: str) -> int:
    """Grava site/dados/<nome>.json no formato colunar do contrato; devolve o numero de linhas."""
    dividido = json.loads(preparar(df).to_json(orient="split", index=False, double_precision=CASAS_DECIMAIS,
                                               force_ascii=False))
    conteudo = {"tabela": f"{SCHEMA_GOLD}.{nome}", "gerado_em": gerado_em, "colunas": dividido["columns"]}
    # uma linha por registro: arquivo compacto e diff do git legivel
    corpo = ",\n".join(json.dumps(ln, ensure_ascii=False, separators=(",", ":")) for ln in dividido["data"])
    texto = json.dumps(conteudo, ensure_ascii=False)[:-1] + ',"linhas":[\n' + corpo + "\n]}\n"
    caminho = PASTA_SAIDA / f"{nome}.json"
    caminho.write_text(texto, encoding="utf-8")
    print(f"  {caminho.relative_to(RAIZ)}: {len(df)} linhas ({caminho.stat().st_size / 1024:,.0f} KB)")
    return len(df)


def _coluna_temporal(df: pd.DataFrame) -> str | None:
    """Escolhe a melhor coluna temporal para particionamento."""
    for coluna in ("mes", "calculado_em", "atualizado_em"):
        if coluna in df.columns:
            return coluna
    return None


def exportar_parquet(tabelas: dict[str, pd.DataFrame]) -> dict[str, int]:
    """Exporta cada tabela em Parquet Snappy com particoes ano/mes."""
    try:
        import pyarrow  # noqa: F401
    except ImportError as erro:
        raise RuntimeError("Parquet exige pyarrow; instale requirements.txt antes da exportacao.") from erro

    if PASTA_PARQUET.exists():
        shutil.rmtree(PASTA_PARQUET)
    gravados: dict[str, int] = {}
    for nome, quadro in tabelas.items():
        preparado = preparar(quadro)
        coluna = _coluna_temporal(preparado)
        if coluna is None:
            particoes = [("sem_data", "sem_data", preparado)]
        else:
            datas = pd.to_datetime(preparado[coluna], errors="coerce")
            preparado = preparado.assign(
                _particao_ano=datas.dt.strftime("%Y").fillna("sem_data"),
                _particao_mes=datas.dt.strftime("%m").fillna("sem_data"),
            )
            particoes = [
                (str(ano), str(mes), grupo.drop(columns=["_particao_ano", "_particao_mes"]))
                for (ano, mes), grupo in preparado.groupby(["_particao_ano", "_particao_mes"], sort=True)
            ]
        quantidade_arquivos = 0
        for ano, mes, grupo in particoes:
            caminho = PASTA_PARQUET / nome / f"ano={ano}" / f"mes={mes}" / "dados.parquet"
            caminho.parent.mkdir(parents=True, exist_ok=True)
            grupo.to_parquet(caminho, engine="pyarrow", compression="snappy", index=False)
            quantidade_arquivos += 1
        gravados[nome] = quantidade_arquivos
    return gravados


def conferir(tabelas: dict[str, pd.DataFrame]) -> None:
    """Checagens do prd.md (secao 9) antes de publicar."""
    pesos = tabelas["ranking_criterio"]["peso"].astype(float).sum()
    assert abs(pesos - 1) < 1e-6, f"soma dos pesos = {pesos}"
    ranking = tabelas["ranking_expansao"]
    assert ranking["nota_final"].notna().all(), "ha municipio do universo sem nota final"
    notas = ranking.filter(like="nota_").astype(float)
    assert ((notas.isna()) | ((notas >= 0) & (notas <= 100))).all().all(), "ha nota fora de 0-100"
    quantidade = tabelas["parametro_ranking"].set_index("parametro")["valor"].astype(float).get("unidades_recomendadas")
    recomendadas = int(ranking["recomendado_top5"].sum())
    assert quantidade is None or recomendadas == int(quantidade), f"{recomendadas} recomendadas, esperado {quantidade}"
    assert len(tabelas["momento_atual"]) == 1, "gold.momento_atual deve ter exatamente uma linha"


def main() -> None:
    print("Exportando os dados do site (e da copia do dashboard) a partir da camada gold ...")
    dados = ler_gold()
    relatorio = validar_gold(dados["tabelas"])
    escrever_relatorio(relatorio, ARQUIVO_QUALIDADE)
    if relatorio["status"] != "aprovado":
        raise RuntimeError(f"qualidade reprovada; consulte {ARQUIVO_QUALIDADE.relative_to(RAIZ)}")
    conferir(dados["tabelas"])
    aviso_estimativa = separar_aviso_estimativa(dados["tabelas"])
    parquet = exportar_parquet(dados["tabelas"])
    PASTA_SAIDA.mkdir(parents=True, exist_ok=True)
    print("Gravando:")
    exportado = {nome: gravar_tabela(nome, df, dados["gerado_em"]) for nome, df in dados["tabelas"].items()}

    meta = {
        "gerado_em": dados["gerado_em"],
        "fonte": "gold",
        "eh_previa": False,
        "versao_pesos": dados["versao_pesos"],
        "populacao_minima_universo": dados["populacao_minima_universo"],
        "periodos": dados["periodos"],
        "camadas": dados["camadas"],
        "aviso_estimativa": aviso_estimativa,
        "exportado": exportado,
        "parquet": parquet,
    }
    (PASTA_SAIDA / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("  site/dados/meta.json")

    # a imagem de previa do link (site/img/previa.jpg) mostra o momento e as recomendadas: refaz junto
    from src.exportacao.gerar_previa import gerar as gerar_previa
    try:
        gerar_previa()
    except Exception as erro:  # sem navegador na maquina: os dados ficam prontos mesmo assim
        print(f"  aviso: previa do link nao foi gerada ({erro}); rode python -m src.exportacao.gerar_previa depois")
    print("Pronto.")


if __name__ == "__main__":
    main()

