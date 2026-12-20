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
# RADAR DE EXPANSAO - ETAPA 7: DASHBOARD (CAMADA DE DADOS)
# =============================================================================
#
# OBJETIVO: unico lugar do app que busca dados. Le as 6 tabelas da camada gold
#           pela API REST do Supabase (somente leitura); se a API falhar ou
#           faltar segredo, usa a copia de contingencia em src/app/dados_snapshot/*.json.
# ENTRADA:  API REST do Supabase, schema gold (headers apikey + Authorization +
#           Accept-Profile) ou os JSON exportados da gold em src/app/dados_snapshot/
# SAIDA:    DataFrames em memoria (cache de 10 minutos); nao grava nada
#
# =============================================================================
# NOVIDADES DESTA ETAPA (vs o que voce ja aprendeu no curso)
# =============================================================================
#
# JA APRENDIDO:
#   - requests.get com timeout, try/except e novas tentativas
#   - python-dotenv para ler o .env; pandas.DataFrame
#
# NOVIDADES:
#   1. API REST do Supabase (PostgREST) -> cada tabela vira um endereco
#      /rest/v1/<tabela>; filtros e ordem vao na URL (order=, limit=, offset=)
#   2. paginacao            -> a API devolve no maximo 1000 linhas por chamada;
#                              o laco pede de 1000 em 1000 ate acabar
#   3. st.secrets           -> segredos do Streamlit Cloud; fora dele, cai no
#                              .env (os nomes das variaveis sao os mesmos)
#   4. st.cache_data(ttl)   -> guarda o resultado por 10 minutos: trocar de
#                              pagina nao chama a API de novo
#   5. fallback             -> sem API, o app continua de pe com a copia da gold
#                              e avisa na tela de quando sao os dados
#   6. TopoJSON -> GeoJSON  -> a malha dos municipios vem em arcos compartilhados;
#                              o app junta os arcos de cada contorno para o mapa
#   7. sentinela de idade   -> compara a data de calculo da gold com o limite de
#                              parametro_ranking e alerta mesmo com a API viva
#
# INSTALACAO: pip install -r requirements.txt
# COMO RODAR: nao roda sozinho; e importado pelas paginas do dashboard
#             (streamlit run src/app/app.py)
#
# =============================================================================

# ============================== CONFIG ==============================
# Tabela da gold -> coluna usada na ordem (a API nao garante ordem sem ela).
TABELAS_GOLD = {
    "ranking_expansao": "posicao_brasil",
    "indicadores_municipio": "municipio_id",
    "ranking_criterio": "ordem",
    "parametro_ranking": "parametro",
    "contexto_macro": "mes",
    "momento_expansao": "mes",
}
# Tabelas que podem ainda nao existir na copia de contingencia (o app segue sem elas).
TABELAS_OPCIONAIS = {"momento_atual": "ref_cambio"}
SEGREDOS = ("SUPABASE_URL", "SUPABASE_ANON_KEY", "SUPABASE_CHAVE_LEITURA")
LINHAS_POR_CHAMADA = 1000      # limite de linhas por resposta da API
TIMEOUT_SEGUNDOS = 10
TENTATIVAS = 2
INTERVALO_MINIMO_API_SEGUNDOS = 0.2
VALIDADE_CACHE_SEGUNDOS = 600  # 10 minutos
IDADE_MAXIMA_GOLD_DIAS_PADRAO = 3  # usado so se parametro_ranking nao trouxer idade_maxima_gold_dias
# ====================================================================

import json
import os
import threading
import time
from pathlib import Path
from typing import Any, Mapping

import pandas as pd
import requests
import streamlit as st
from dotenv import load_dotenv

import formato as fmt

RAIZ = Path(__file__).resolve().parents[2]
PASTA_SNAPSHOT = Path(__file__).resolve().parent / "dados_snapshot"
_RATE_LOCK = threading.Lock()
_ULTIMA_REQUISICAO = 0.0

COLUNAS_MINIMAS = {
    "ranking_expansao": {"municipio_id", "nota_final", "posicao_brasil"},
    "indicadores_municipio": {"municipio_id", "municipio_nome"},
    "ranking_criterio": {"criterio", "peso"},
    "parametro_ranking": {"parametro", "valor"},
    "contexto_macro": {"mes"},
    "momento_expansao": {"mes", "recomendacao"},
    "momento_atual": {"momento_id", "recomendacao"},
}

load_dotenv(RAIZ / ".env")  # credenciais vem do .env, nunca do codigo



def ler_segredo(nome: str) -> str:
    """Le um segredo do st.secrets (nuvem) ou da variavel de ambiente (.env)."""
    valor = ""
    try:
        if nome in st.secrets:
            valor = str(st.secrets[nome])
    except Exception:  # sem secrets.toml o Streamlit levanta erro; segue para o .env
        valor = ""
    valor = (valor or os.getenv(nome, "")).strip()
    return "" if (not valor or "<" in valor) else valor  # "<url-da-api>" e marcador


def _esperar_api() -> None:
    """Mantem uma cadencia minima entre as chamadas paginadas."""
    global _ULTIMA_REQUISICAO
    with _RATE_LOCK:
        agora = time.monotonic()
        espera = INTERVALO_MINIMO_API_SEGUNDOS - (agora - _ULTIMA_REQUISICAO)
        if espera > 0:
            time.sleep(espera)
        _ULTIMA_REQUISICAO = time.monotonic()


def _validar_lote(tabela: str, lote: Any) -> list[dict[str, Any]]:
    """Valida formato e colunas minimas de um lote REST."""
    if not isinstance(lote, list) or any(not isinstance(linha, dict) for linha in lote):
        raise ValueError(f"gold.{tabela} devolveu lista de objetos invalida")
    if lote:
        ausentes = COLUNAS_MINIMAS[tabela] - set(lote[0])
        if ausentes:
            raise ValueError(f"gold.{tabela} sem colunas obrigatorias: {', '.join(sorted(ausentes))}")
    return lote


def buscar_tabela_api(tabela: str, ordem: str, url: str, cabecalhos: Mapping[str, str]) -> pd.DataFrame:
    """Busca uma tabela inteira da gold pela API REST, de 1000 em 1000 linhas."""
    linhas: list[dict[str, Any]] = []
    deslocamento = 0
    while True:
        parametros = {
            "select": "*",
            "order": f"{ordem}.asc",
            "limit": LINHAS_POR_CHAMADA,
            "offset": deslocamento,
        }
        resposta: requests.Response | None = None
        for tentativa in range(1, TENTATIVAS + 1):
            try:
                _esperar_api()
                resposta = requests.get(
                    f"{url}/rest/v1/{tabela}",
                    params=parametros,
                    headers=cabecalhos,
                    timeout=TIMEOUT_SEGUNDOS,
                )
                resposta.raise_for_status()
                lote = _validar_lote(tabela, resposta.json())
                break
            except (requests.RequestException, ValueError):
                if tentativa == TENTATIVAS:
                    raise
                espera = 1.0
                if resposta is not None and resposta.status_code == 429:
                    try:
                        espera = min(float(resposta.headers.get("Retry-After", "1")), 300.0)
                    except ValueError:
                        espera = 1.0
                time.sleep(espera)
        if lote is None:
            raise ValueError(f"gold.{tabela} nao devolveu dados")
        linhas.extend(lote)
        if len(lote) < LINHAS_POR_CHAMADA:
            break
        deslocamento += LINHAS_POR_CHAMADA
    if not linhas:
        raise ValueError(f"gold.{tabela} veio vazia")
    return pd.DataFrame(linhas)


def ler_json_colunar(caminho: Path) -> pd.DataFrame:
    """Le e valida um JSON no formato {colunas, linhas} da copia de contingencia."""
    conteudo = json.loads(caminho.read_text(encoding="utf-8"))
    colunas = conteudo.get("colunas")
    linhas = conteudo.get("linhas")
    if not isinstance(colunas, list) or not isinstance(linhas, list):
        raise ValueError(f"snapshot invalido: {caminho}")
    if any(not isinstance(linha, list) or len(linha) != len(colunas) for linha in linhas):
        raise ValueError(f"snapshot com quantidade de valores inconsistente: {caminho}")
    quadro = pd.DataFrame(linhas, columns=colunas)
    ausentes = COLUNAS_MINIMAS.get(caminho.stem, set()) - set(quadro.columns)
    if ausentes:
        raise ValueError(f"snapshot {caminho.name} sem colunas obrigatorias: {', '.join(sorted(ausentes))}")
    return quadro




def ler_meta_snapshot() -> dict:
    """Le src/app/dados_snapshot/meta.json (data da exportacao e contagem das camadas)."""
    caminho = PASTA_SNAPSHOT / "meta.json"
    return json.loads(caminho.read_text(encoding="utf-8")) if caminho.exists() else {}


def preparar(tabelas: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Acerta tipos vindos da API ou do JSON (texto, datas e listas)."""
    for nome in ("ranking_expansao", "indicadores_municipio"):
        df = tabelas[nome]
        df["regiao_sigla"] = df["regiao_sigla"].astype(str).str.strip()  # char(2): "N "
        df["municipio_id"] = df["municipio_id"].astype(int)
    ranking = tabelas["ranking_expansao"]
    ranking["criterios_ausentes"] = ranking["criterios_ausentes"].apply(
        lambda v: list(v) if isinstance(v, (list, tuple)) else []
    )
    for coluna in ("recomendado_top5", "dados_incompletos", "verificar_concorrencia",
                   "elegivel_recomendacao"):
        ranking[coluna] = ranking[coluna].fillna(False).astype(bool)
    for nome in ("contexto_macro", "momento_expansao"):
        tabelas[nome]["mes"] = pd.to_datetime(tabelas[nome]["mes"])
        for coluna in ("ref_juros", "ref_cambio", "ref_inflacao", "selic_ultima_data", "dolar_ultimo_data"):
            if coluna in tabelas[nome].columns:
                tabelas[nome][coluna] = pd.to_datetime(tabelas[nome][coluna], errors="coerce")
        if "mes_parcial" in tabelas[nome].columns:
            tabelas[nome]["mes_parcial"] = tabelas[nome]["mes_parcial"].fillna(False).astype(bool)
    atual = tabelas.get("momento_atual")
    if atual is not None and not atual.empty:
        for coluna in ("mes", "ref_juros", "ref_cambio", "ref_inflacao"):
            if coluna in atual.columns:
                atual[coluna] = pd.to_datetime(atual[coluna])
    tabelas["parametro_ranking"]["valor"] = pd.to_numeric(tabelas["parametro_ranking"]["valor"])
    return tabelas


def idade_da_gold(gerado_em: Any, tabelas: dict[str, pd.DataFrame]) -> dict:
    """Idade da gold em dias e se passou do limite (sentinela de frescor, spec 9.1).

    Vale nos dois caminhos (API e copia): pipeline parado serve dado velho sem
    erro de leitura. O job diario recalcula a gold mesmo sem dado novo, entao
    'sem_novidade' legitimo nao dispara o alerta.
    """
    limite = float(IDADE_MAXIMA_GOLD_DIAS_PADRAO)
    parametros = tabelas.get("parametro_ranking")
    if parametros is not None and not parametros.empty:
        linha = parametros.loc[parametros["parametro"] == "idade_maxima_gold_dias", "valor"]
        if not linha.empty:
            limite = float(linha.iloc[0])
    idade = None
    try:
        instante = pd.Timestamp(gerado_em)
        if pd.isna(instante):
            raise ValueError("sem data de calculo")
        if instante.tzinfo is None:  # data sem fuso: assume UTC (padrao do banco)
            instante = instante.tz_localize("UTC")
        idade = (pd.Timestamp.now(tz="UTC") - instante).total_seconds() / 86400.0
    except (ValueError, TypeError):
        idade = None  # sem data nao da para medir; o aviso de fonte ja cobre a copia
    return {"idade_dias": idade, "idade_maxima_dias": limite,
            "alerta_idade": idade is not None and idade > limite}


@st.cache_data(ttl=VALIDADE_CACHE_SEGUNDOS, show_spinner="Lendo a camada gold...")
def carregar_gold() -> dict:
    """Devolve as 6 tabelas da gold + de onde vieram (API ou copia de contingencia)."""
    segredos = {nome: ler_segredo(nome) for nome in SEGREDOS}
    motivo = ""
    if all(segredos.values()):
        url = segredos["SUPABASE_URL"].rstrip("/")
        cabecalhos = {
            "apikey": segredos["SUPABASE_ANON_KEY"],
            "Authorization": f"Bearer {segredos['SUPABASE_CHAVE_LEITURA']}",
            "Accept-Profile": "gold",
        }
        try:
            tabelas = {t: buscar_tabela_api(t, o, url, cabecalhos) for t, o in TABELAS_GOLD.items()}
            for t, o in TABELAS_OPCIONAIS.items():
                try:
                    tabelas[t] = buscar_tabela_api(t, o, url, cabecalhos)
                except (requests.RequestException, ValueError, KeyError, TypeError):  # tabela opcional ausente nao derruba a leitura
                    tabelas[t] = pd.DataFrame()
            tabelas = preparar(tabelas)
            gerado_em = tabelas["ranking_expansao"]["calculado_em"].max()
            return {
                "tabelas": tabelas,
                "fonte": "api",
                "gerado_em": gerado_em,
                "motivo": "",
                **idade_da_gold(gerado_em, tabelas),
            }
        except (requests.RequestException, ValueError, KeyError, TypeError) as erro:  # falha da API -> copia de contingencia
            codigo = getattr(getattr(erro, "response", None), "status_code", None)
            motivo = f"a API da gold não respondeu (HTTP {codigo})" if codigo else \
                "a API da gold não respondeu"
    else:
        motivo = "os segredos da API não estão configurados"

    tabelas = {t: ler_json_colunar(PASTA_SNAPSHOT / f"{t}.json") for t in TABELAS_GOLD}
    for t in TABELAS_OPCIONAIS:
        caminho = PASTA_SNAPSHOT / f"{t}.json"
        tabelas[t] = ler_json_colunar(caminho) if caminho.exists() else pd.DataFrame()
    tabelas = preparar(tabelas)
    gerado_em = ler_meta_snapshot().get("gerado_em")
    return {
        "tabelas": tabelas,
        "fonte": "snapshot",
        "gerado_em": gerado_em,
        "motivo": motivo,
        **idade_da_gold(gerado_em, tabelas),
    }


@st.cache_data(ttl=VALIDADE_CACHE_SEGUNDOS)
def carregar_territorio() -> pd.DataFrame:
    """Centro de cada municipio (referencia do IBGE usada so para o mapa)."""
    return ler_json_colunar(PASTA_SNAPSHOT / "territorio.json")


@st.cache_data
def contornos_ufs() -> tuple[list, list]:
    """Divisas das UFs (malha do IBGE em TopoJSON) como listas de longitude e latitude.

    Cada arco da malha vira uma linha; None separa uma linha da outra. Assim o
    mapa nao depende de servidor de mapas na internet.
    """
    malha = json.loads((PASTA_SNAPSHOT / "malha" / "ufs.topo.json").read_text(encoding="utf-8"))
    (escala_x, escala_y), (origem_x, origem_y) = malha["transform"]["scale"],         malha["transform"]["translate"]
    longitudes: list = []
    latitudes: list = []
    for arco in malha["arcs"]:
        x = y = 0
        for dx, dy in arco:  # coordenadas quantizadas e em diferenca (delta)
            x, y = x + dx, y + dy
            longitudes.append(round(x * escala_x + origem_x, 4))
            latitudes.append(round(y * escala_y + origem_y, 4))
        longitudes.append(None)
        latitudes.append(None)
    return longitudes, latitudes


def _anel(indices: list, arcos: list) -> list:
    """Junta os arcos de um anel; indice negativo (~i) = arco i de tras para frente."""
    anel: list = []
    for i in indices:
        pontos = arcos[i] if i >= 0 else arcos[~i][::-1]
        anel.extend(pontos if not anel else pontos[1:])
    return anel


def _orientar(anel: list, horario: bool) -> list:
    """Poe o anel no sentido pedido (o mapa do plotly espera borda externa no sentido horario)."""
    area = sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(anel, anel[1:] + anel[:1]))
    return anel[::-1] if (area < 0) != horario else anel


@st.cache_data
def malha_municipios_uf(uf: int) -> dict | None:
    """Contorno dos municipios de uma UF: {municipio_id: geometria GeoJSON}.

    Le src/app/dados_snapshot/malha/municipios/<uf>.topo.json (TopoJSON do IBGE). Devolve None
    se o arquivo nao existir: o simulador volta a desenhar pontos.
    """
    caminho = PASTA_SNAPSHOT / "malha" / "municipios" / f"{uf}.topo.json"
    if not caminho.exists():
        return None
    malha = json.loads(caminho.read_text(encoding="utf-8"))
    (escala_x, escala_y), (origem_x, origem_y) = malha["transform"]["scale"], malha["transform"]["translate"]
    arcos = []
    for arco in malha["arcs"]:
        x = y = 0
        pontos = []
        for dx, dy in arco:  # coordenadas quantizadas e em diferenca (delta)
            x, y = x + dx, y + dy
            pontos.append((round(x * escala_x + origem_x, 4), round(y * escala_y + origem_y, 4)))
        arcos.append(pontos)
    geometrias = {}
    for g in malha["objects"]["municipios"]["geometries"]:
        poligonos = [g["arcs"]] if g["type"] == "Polygon" else g["arcs"]
        coordenadas = [
            [_orientar(_anel(anel, arcos), horario=(n == 0)) for n, anel in enumerate(poligono)]
            for poligono in poligonos
        ]
        geometrias[int(g["id"])] = {"type": "MultiPolygon", "coordinates": coordenadas}
    return geometrias


def tabela(nome: str) -> pd.DataFrame:
    """Atalho: uma tabela da gold ja carregada (copia, para a pagina poder mexer)."""
    return carregar_gold()["tabelas"][nome].copy()


def parametro(nome: str, padrao: float) -> float:
    """Valor de gold.parametro_ranking (trava de renda, quantidade recomendada)."""
    df = carregar_gold()["tabelas"]["parametro_ranking"]
    linha = df.loc[df["parametro"] == nome, "valor"]
    return float(linha.iloc[0]) if not linha.empty else padrao


def ranking_completo() -> pd.DataFrame:
    """Ranking da gold + nome da regiao + centro do municipio (para o mapa)."""
    ranking = tabela("ranking_expansao")
    ranking["regiao_nome"] = ranking["regiao_sigla"].map(fmt.REGIOES)
    # A gold traz latitude/longitude (spec 3.3); a copia antiga ainda nao: completa pelo territorio.
    colunas = ["municipio_id", "regiao_intermediaria_nome"] + [
        c for c in ("longitude", "latitude") if c not in ranking.columns
    ]
    territorio = carregar_territorio()[colunas]
    ranking = ranking.merge(territorio, on="municipio_id", how="left")
    ranking[["latitude", "longitude"]] = ranking[["latitude", "longitude"]].apply(
        pd.to_numeric, errors="coerce")
    return ranking.sort_values("posicao_brasil")


def municipios_completos() -> pd.DataFrame:
    """Todos os municipios (indicadores da gold) + notas do ranking quando a cidade esta no universo."""
    indicadores = tabela("indicadores_municipio")
    indicadores["regiao_nome"] = indicadores["regiao_sigla"].map(fmt.REGIOES)
    if "latitude" not in indicadores.columns:  # copia antiga, sem coordenadas na gold
        indicadores = indicadores.merge(
            carregar_territorio()[["municipio_id", "latitude", "longitude"]], on="municipio_id", how="left")
    notas = [c for c in tabela("ranking_expansao").columns if c.startswith(("nota_", "posicao_"))]
    ranking = tabela("ranking_expansao")[
        ["municipio_id", *notas, "recomendado_top5", "ordem_recomendacao", "dados_incompletos",
         "verificar_concorrencia", "elegivel_recomendacao"]
    ]
    completos = indicadores.merge(ranking, on="municipio_id", how="left")
    completos["no_universo"] = completos["nota_final"].notna()
    for coluna in ("latitude", "longitude"):
        completos[coluna] = pd.to_numeric(completos[coluna], errors="coerce")
    return completos


def semaforo_atual() -> dict:
    """Semaforo exibido: gold.momento_atual (janela movel ate o ultimo fechamento) ou,
    se a tabela ainda nao existir, o ultimo mes fechado de gold.momento_expansao."""
    atual = carregar_gold()["tabelas"].get("momento_atual")
    if atual is not None and not atual.empty:
        linha = atual.iloc[0].to_dict()
        linha["tipo"] = "atual"
        return linha
    historico = tabela("momento_expansao").sort_values("mes")
    if "mes_parcial" in historico.columns:
        historico = historico[~historico["mes_parcial"]]
    linha = historico.iloc[-1].to_dict()
    linha["tipo"] = "mes_fechado"
    return linha


def ultimos_fechamentos() -> dict:
    """Ultimo fechamento diario do dolar: colunas dolar_ultimo/_data da gold ou, na copia
    antiga, o valor gravado na exportacao (src/app/dados_snapshot/meta.json)."""
    macro = tabela("contexto_macro")
    if {"dolar_ultimo", "dolar_ultimo_data"} <= set(macro.columns):  # gold v0.13 em diante
        com_dado = macro.dropna(subset=["dolar_ultimo", "dolar_ultimo_data"])
        if not com_dado.empty:
            ultima = com_dado.sort_values("mes").iloc[-1]
            return {"dolar_venda": {"data": str(ultima["dolar_ultimo_data"])[:10],
                                    "valor": float(ultima["dolar_ultimo"])}}
    return ler_meta_snapshot().get("ultimos_fechamentos") or {}


def recomendadas() -> pd.DataFrame:
    """As unidades recomendadas, na ordem da gold."""
    ranking = ranking_completo()
    return ranking[ranking["recomendado_top5"]].sort_values("ordem_recomendacao")


def motivo_fora_da_lista(linha: pd.Series, lista: pd.DataFrame) -> str:
    """Explica (sem recalcular) por que uma cidade nao esta entre as recomendadas."""
    if linha["recomendado_top5"]:
        return ""
    if not linha["elegivel_recomendacao"]:
        trava = parametro("nota_minima_poder_compra", 50)
        return (f"poder de compra {fmt.numero(linha['nota_poder_compra'])}, abaixo da trava "
                f"de renda ({fmt.numero(trava)})")
    mesma = lista[lista["regiao_imediata_id"] == linha["regiao_imediata_id"]]
    if not mesma.empty:
        return f"mesma região imediata de {mesma.iloc[0]['municipio_nome']}, que já está na lista"
    return f"vem depois da {len(lista)}ª recomendada no ranking"
