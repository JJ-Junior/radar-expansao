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
# RADAR DE EXPANSAO - BAIRROS SOB DEMANDA: DADOS DO IBGE DE UM MUNICIPIO
# =============================================================================
#
# OBJETIVO: baixar e carregar o que o IBGE tem por setor censitario de um
#           municipio: populacao, faixa de 20 a 59 anos, renda do responsavel,
#           contorno dos setores e os enderecos do CNEFE 2022.
# ENTRADA:  FTP do Censo 2022 (agregados nacionais por setor, CNEFE por
#           municipio), WFS de setores, SIDRA (populacao oficial), Localidades
# SAIDA:    DataFrames de setores e enderecos + GeoJSON dos setores + meta
#
# =============================================================================
# NOVIDADES DESTA ETAPA (vs o que voce ja aprendeu no curso)
# =============================================================================
#
# JA APRENDIDO:
#   - pandas.read_csv com chunksize e usecols
#   - requisicoes HTTP com tentativas
#
# NOVIDADES:
#   1. WFS em paginas (2.000 feicoes por vez) com filtro CQL por municipio
#   2. setor "final": enderecos do CNEFE com codigo de setor preliminar vao
#      para o setor da malha que contem o ponto
#
# COMO RODAR: nao roda sozinho; e chamado por src/bairros/processar.py
# =============================================================================

# ============================== CONFIG ==============================
TAMANHO_PAGINA_WFS = 2000
TENTATIVAS = 5
ESPERA_SEGUNDOS = 15
LINHAS_POR_BLOCO = 200_000
COLUNAS_CNEFE = ["COD_SETOR", "CEP", "DSC_LOCALIDADE", "NOM_TITULO_SEGLOGR", "NOM_SEGLOGR", "NUM_ENDERECO",
                 "LATITUDE", "LONGITUDE", "COD_ESPECIE"] + [f"{p}{i}" for i in range(1, 6)
                                                            for p in ("NOM_COMP_ELEM", "VAL_COMP_ELEM")]
COLUNAS_CATEGORIA = ["cd_setor", "quadra", "cep", "localidade", "titulo_logr", "nome_logr", "numero", "especie"]
# ====================================================================

import hashlib
import io
import json
import os
import re
import time
import urllib.error
import urllib.request
import zipfile
from typing import Any

import pandas as pd
from pandas.api.types import union_categoricals

from src.bairros import config as C
from src.bairros.geo import centroide, localizar, poligonos


def _get(url: str, timeout: int = 300) -> bytes:
    for tentativa in range(TENTATIVAS):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": C.USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except (urllib.error.URLError, OSError, TimeoutError) as exc:
            if tentativa == TENTATIVAS - 1:
                raise RuntimeError(f"falha ao baixar {url.split('?')[0]}: {exc}") from exc
            time.sleep(ESPERA_SEGUNDOS)


def _salvar(url: str, destino: str) -> None:
    """Baixa atomicamente e reaproveita apenas cache com checksum valido."""
    checksum = destino + ".sha256"
    if os.path.exists(destino) and os.path.exists(checksum):
        with open(checksum, encoding="ascii") as f:
            esperado = f.read().strip()
        with open(destino, "rb") as f:
            atual = hashlib.sha256(f.read()).hexdigest()
        if esperado == atual:
            return
    dados = _get(url)
    if not dados:
        raise RuntimeError(f"resposta vazia ao baixar {url.split('?')[0]}")
    if destino.endswith(".zip") and not zipfile.is_zipfile(io.BytesIO(dados)):
        raise RuntimeError(f"arquivo ZIP invalido recebido de {url.split('?')[0]}")
    digest = hashlib.sha256(dados).hexdigest()
    with open(destino + ".parcial", "wb") as f:
        f.write(dados)
    os.replace(destino + ".parcial", destino)
    with open(checksum + ".parcial", "w", encoding="ascii") as f:
        f.write(digest + "\n")
    os.replace(checksum + ".parcial", checksum)


def baixar(cod: str, p: dict[str, str]) -> dict[str, Any]:
    """Baixa (ou reaproveita do cache) os arquivos do IBGE do municipio. Devolve o meta."""
    for chave, url in C.AGREGADOS.items():
        _salvar(url, C.arquivo_agregado(p, chave))
    meta_path = os.path.join(p["cache"], "meta.json")
    pasta_uf = C.CNEFE_MUN + f"{cod[:2]}_{C.UFS[cod[:2]]}/"
    meta = None
    if os.path.exists(meta_path):
        try:
            with open(meta_path, encoding="utf-8") as f:
                candidata = json.load(f)
            nome_zip = candidata.get("cnefe_zip", "")
            if (candidata.get("codigo") == cod and candidata.get("cnefe_url") == pasta_uf and
                    re.fullmatch(rf"{cod}_[A-Za-z0-9_.-]+\.zip", nome_zip)):
                meta = candidata
        except (OSError, ValueError, TypeError):
            meta = None
    if meta is None:
        loc = json.loads(_get(C.LOCALIDADES_MUN.format(cod=cod)))
        if not loc:
            raise RuntimeError(f"municipio {cod} inexistente no IBGE")
        sid = json.loads(_get(C.SIDRA_POP.format(cod=cod)))
        nomes = set(re.findall(rf'href="({cod}_[^"]+\.zip)"', _get(pasta_uf).decode("latin-1")))
        if len(nomes) != 1:
            raise RuntimeError(f"CNEFE de {cod} nao encontrado")
        meta = {"codigo": cod, "nome": loc["nome"], "uf": C.UFS[cod[:2]], "pop_oficial_2022": int(sid[1]["V"]),
                "cnefe_zip": nomes.pop(), "cnefe_url": pasta_uf}
    if not re.fullmatch(rf"{cod}_[A-Za-z0-9_.-]+\.zip", meta["cnefe_zip"]):
        raise RuntimeError(f"nome de CNEFE invalido para {cod}")
    # CNEFE (grande) vai para tmp; o worker apaga depois do pedido
    cnefe = os.path.join(p["tmp"], meta["cnefe_zip"])
    _salvar(meta["cnefe_url"] + meta["cnefe_zip"], cnefe)
    geo_path = os.path.join(p["cache"], "setores_2022.geojson")
    geo_valido = False
    if os.path.exists(geo_path):
        try:
            with open(geo_path, encoding="utf-8") as f:
                existente = json.load(f)
            features = existente.get("features", [])
            geo_valido = bool(features) and all(
                isinstance(item, dict) and item.get("geometry") and item.get("properties", {}).get("cd_setor")
                for item in features
            )
        except (AttributeError, OSError, ValueError, TypeError):
            geo_valido = False
    if not geo_valido:
        feats, inicio = [], 0
        while True:
            url = (C.WFS_SETORES + f"&CQL_FILTER=cd_mun=%27{cod}%27&sortBy=cd_setor"
                   f"&count={TAMANHO_PAGINA_WFS}&startIndex={inicio}")
            lote = json.loads(_get(url))["features"]
            feats += [{"type": "Feature", "geometry": f["geometry"],
                       "properties": {"cd_setor": f["properties"]["cd_setor"]}} for f in lote]
            if len(lote) < TAMANHO_PAGINA_WFS:
                break
            inicio += TAMANHO_PAGINA_WFS
        if not feats:
            raise RuntimeError(f"WFS sem setores para {cod}")
        with open(geo_path + ".parcial", "w", encoding="utf-8") as f:
            json.dump({"type": "FeatureCollection", "features": feats}, f)
        os.replace(geo_path + ".parcial", geo_path)
    with open(geo_path, encoding="utf-8") as f:
        meta["setores_malha"] = len(json.load(f)["features"])
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    meta["cnefe_path"], meta["geo_path"] = cnefe, geo_path
    return meta


def _ler_zip_csv(caminho: str, filtro_col: str, prefixo: str,
                 colunas: list[str] | None = None) -> pd.DataFrame:
    with zipfile.ZipFile(caminho) as z, z.open(z.namelist()[0]) as f:
        blocos = pd.read_csv(io.TextIOWrapper(f, encoding="latin-1"), sep=";", dtype=str,
                             chunksize=LINHAS_POR_BLOCO, usecols=colunas)
        partes = [b[b[filtro_col].str.startswith(prefixo, na=False)] for b in blocos]
    return pd.concat(partes) if partes else pd.DataFrame(columns=colunas or [])


def _num(s: Any, decimal: str = ",") -> Any:
    s = s.astype(str).str.strip()
    if decimal == ",":
        s = s.str.replace(".", "", regex=False).str.replace(",", ".", regex=False)
    return pd.to_numeric(s, errors="coerce")



def _bloco_cnefe(cn: pd.DataFrame) -> pd.DataFrame:
    """Bloco do CNEFE reduzido as colunas usadas; a quadra sai do complemento "QUADRA"."""
    quadra = pd.Series("", index=cn.index)
    for i in range(5, 0, -1):
        eh = cn[f"NOM_COMP_ELEM{i}"].fillna("").str.strip().str.upper() == "QUADRA"
        quadra = quadra.where(~eh, cn[f"VAL_COMP_ELEM{i}"].fillna("").str.strip())
    return pd.DataFrame({
        "cd_setor": cn["COD_SETOR"].str[:15], "quadra": quadra, "cep": cn["CEP"].fillna(""),
        "localidade": cn["DSC_LOCALIDADE"].fillna("").str.strip(), "titulo_logr": cn["NOM_TITULO_SEGLOGR"].fillna(""),
        "nome_logr": cn["NOM_SEGLOGR"].fillna(""), "numero": cn["NUM_ENDERECO"].fillna(""),
        "lat": pd.to_numeric(cn["LATITUDE"], errors="coerce"), "lon": pd.to_numeric(cn["LONGITUDE"], errors="coerce"),
        "especie": cn["COD_ESPECIE"].fillna(""),
    })

def _ler_cnefe(caminho: str) -> pd.DataFrame:
    partes = []
    with zipfile.ZipFile(caminho) as z, z.open(z.namelist()[0]) as f:
        for cn in pd.read_csv(io.TextIOWrapper(f, encoding="utf-8", errors="replace"), sep=";", dtype=str,
                              usecols=COLUNAS_CNEFE, chunksize=LINHAS_POR_BLOCO):
            b = _bloco_cnefe(cn)
            for c in COLUNAS_CATEGORIA:  # cada bloco ja vira categoria: nunca ha milhoes de textos de uma vez
                b[c] = b[c].astype("category")
            partes.append(b)
    end = pd.DataFrame({c: union_categoricals([p[c] for p in partes], ignore_order=True) if c in COLUNAS_CATEGORIA
                        else pd.concat([p[c] for p in partes], ignore_index=True).to_numpy()
                        for c in partes[0].columns})
    del partes
    return end


def carregar(cod: str, p: dict[str, str], meta: dict[str, Any]) -> tuple[
    pd.DataFrame, pd.DataFrame, dict[str, Any], dict[str, float], dict[str, Any]]:
    """Setores (Censo 2022) e enderecos (CNEFE) do municipio, com conferencias."""
    conf = {}
    bas = _ler_zip_csv(C.arquivo_agregado(p, "basico"), "CD_MUN", cod)
    bas = bas[bas["CD_MUN"] == cod]
    st = pd.DataFrame({
        "cd_setor": bas["CD_SETOR"], "situacao": bas["SITUACAO"], "area_km2": _num(bas["AREA_KM2"]),
        "cd_dist": bas["CD_DIST"], "nm_dist": bas["NM_DIST"], "cd_subdist": bas["CD_SUBDIST"],
        "nm_subdist": bas["NM_SUBDIST"].replace(".", None), "cd_bairro": bas["CD_BAIRRO"].replace(".", None),
        "nm_bairro": bas["NM_BAIRRO"].replace(".", None), "pop": _num(bas["v0001"]),
        "dom_ocupados": _num(bas["v0007"]),
    })
    dom_particulares = int(_num(bas["v0003"]).sum())
    del bas
    dem = _ler_zip_csv(C.arquivo_agregado(p, "demografia"), "CD_setor", cod,
                       ["CD_setor", "V01035", "V01036", "V01037", "V01038", "V01039"]).set_index("CD_setor")
    idade = sum(_num(dem[c], ".").fillna(0) for c in ["V01035", "V01036", "V01037", "V01038", "V01039"])
    st["pop_20_59"] = st["cd_setor"].map(idade)
    ren = _ler_zip_csv(C.arquivo_agregado(p, "renda"), "CD_SETOR", cod,
                       ["CD_SETOR", "V06001", "V06004"]).set_index("CD_SETOR")
    st["responsaveis"] = st["cd_setor"].map(_num(ren["V06001"], "."))
    st["renda_media_resp"] = st["cd_setor"].map(_num(ren["V06004"], "."))
    rb = _ler_zip_csv(C.arquivo_agregado(p, "renda_bairro"), "CD_BAIRRO", cod, ["CD_BAIRRO", "V06004"])
    renda_bairro = dict(zip(rb["CD_BAIRRO"], _num(rb["V06004"])))

    with open(meta["geo_path"], encoding="utf-8") as f:
        geo = json.load(f)
    cent = {ft["properties"]["cd_setor"]: centroide(ft["geometry"]) for ft in geo["features"] if ft["geometry"]}
    st["lon"] = st["cd_setor"].map(lambda s: (cent.get(s) or (None, None))[0])
    st["lat"] = st["cd_setor"].map(lambda s: (cent.get(s) or (None, None))[1])
    conf.update({"setores": int(len(st)), "pop_setores": int(st["pop"].sum()),
                 "pop_oficial": meta["pop_oficial_2022"], "dom_particulares_censo": dom_particulares})

    end = _ler_cnefe(meta["cnefe_path"])
    end = end[end["lat"].notna()].reset_index(drop=True)
    conf["cnefe_enderecos"] = int(len(end))
    conf["cnefe_domicilios_particulares"] = int((end["especie"] == "1").sum())

    grade = poligonos(geo, "cd_setor")
    validos = set(st["cd_setor"])
    final = end["cd_setor"].astype(object).where(end["cd_setor"].isin(validos))
    fora = final.isna()
    final.loc[fora] = [localizar(lo, la, grade) for lo, la in zip(end.loc[fora, "lon"], end.loc[fora, "lat"])]
    end["cd_setor_final"] = final.fillna("").astype("category")
    del final
    conf["cnefe_reatribuidos"] = int(fora.sum())
    conf["cnefe_sem_setor"] = int((end["cd_setor_final"] == "").sum())
    return st, end, geo, renda_bairro, conf
