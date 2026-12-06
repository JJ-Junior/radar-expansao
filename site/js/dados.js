// Carrega os JSONs de site/dados/ (contrato em site/dados/README.md)
// e monta o "estado" que todas as seções usam.

const PASTA = "dados";
const MAX_LINHAS_TABELA = 100_000;
const META_MAX_IDADE_DIAS = 45;
/** Versão do site (hash do commit, gravada pelo atualizar.sh no index.html): vai na URL dos JSONs para furar o cache. */
export const VERSAO = document.querySelector('meta[name="radar-versao"]')?.content ?? "";
export const comVersao = (url) => (VERSAO ? `${url}?v=${encodeURIComponent(VERSAO)}` : url);

async function buscarJson(caminho) {
  const resposta = await fetch(comVersao(`${PASTA}/${caminho}`));
  if (!resposta.ok) throw new Error(`Não foi possível carregar ${caminho} (HTTP ${resposta.status})`);
  return resposta.json();
}

function validarTabela(tabela, caminho = "tabela") {
  if (!tabela || !Array.isArray(tabela.colunas) || !Array.isArray(tabela.linhas)) {
    throw new Error(`Formato inválido em ${caminho}`);
  }
  if (tabela.colunas.length === 0 || tabela.colunas.some((c) =>
    typeof c !== "string" || !/^[A-Za-z][A-Za-z0-9_]*$/.test(c) ||
    ["__proto__", "constructor", "prototype"].includes(c))) {
    throw new Error(`Colunas inválidas em ${caminho}`);
  }
  if (new Set(tabela.colunas).size !== tabela.colunas.length || tabela.linhas.length > MAX_LINHAS_TABELA) {
    throw new Error(`Tabela inconsistente em ${caminho}`);
  }
  for (const linha of tabela.linhas) {
    if (!Array.isArray(linha) || linha.length !== tabela.colunas.length ||
        linha.some((valor) => valor !== null && !["string", "number", "boolean"].includes(typeof valor))) {
      throw new Error(`Linha inválida em ${caminho}`);
    }
  }
  return tabela;
}

function validarMeta(meta) {
  const instante = Date.parse(meta?.gerado_em ?? "");
  if (!meta || meta.fonte !== "gold" || !Number.isFinite(instante)) {
    throw new Error("Metadados do site inválidos");
  }
  const idadeDias = Math.max(0, (Date.now() - instante) / 86_400_000);
  return { ...meta, desatualizado: idadeDias > META_MAX_IDADE_DIAS, idade_dias: idadeDias };
}

/** Formato colunar {colunas, linhas} -> lista de objetos. */
export function paraObjetos(tabela, caminho = "tabela") {
  const { colunas, linhas } = validarTabela(tabela, caminho);
  // texto sem espaço nas pontas (siglas char(2) do banco podem vir como "N ")
  const limpo = (v) => (typeof v === "string" ? v.trim() : v);
  return linhas.map((linha) => Object.fromEntries(colunas.map((c, j) => [c, limpo(linha[j])])));
}

/** Tabelas da gold + território do IBGE. */
function opcional(caminho) {
  return buscarJson(caminho).catch((erro) => {
    if (erro.message.includes("HTTP 404")) return null;
    throw erro;
  });
}

export async function carregarDados() {
  const [meta, indicadores, ranking, criteriosBrutos, parametros, macro, momento, agoraBrutos, territorio] = await Promise.all([
    buscarJson("meta.json").then(validarMeta),
    buscarJson("indicadores_municipio.json").then((t) => paraObjetos(t, "indicadores_municipio.json")),
    buscarJson("ranking_expansao.json").then((t) => paraObjetos(t, "ranking_expansao.json")),
    buscarJson("ranking_criterio.json").then((t) => paraObjetos(t, "ranking_criterio.json")),
    opcional("parametro_ranking.json").then((t) => t ? paraObjetos(t, "parametro_ranking.json") : []),
    buscarJson("contexto_macro.json").then((t) => paraObjetos(t, "contexto_macro.json")),
    buscarJson("momento_expansao.json").then((t) => paraObjetos(t, "momento_expansao.json")),
    opcional("momento_atual.json").then((t) => t ? paraObjetos(t, "momento_atual.json") : []),
    buscarJson("territorio.json").then((t) => paraObjetos(t, "territorio.json")),
  ]);
  const agoraLista = agoraBrutos;
  const criterios = [...criteriosBrutos].sort((a, b) => (a.ordem ?? 0) - (b.ordem ?? 0));
  // as 5 unidades recomendadas, na ordem da recomendação
  const recomendadas = ranking.filter((r) => r.recomendado_top5).sort((a, b) => a.ordem_recomendacao - b.ordem_recomendacao);

  // Um registro por município: indicadores + território + linha do ranking (quando está no universo)
  const porId = new Map();
  const territorioPorId = new Map(territorio.map((t) => [t.municipio_id, t]));
  for (const m of indicadores) {
    const t = territorioPorId.get(m.municipio_id) ?? {};
    porId.set(m.municipio_id, {
      ...m,
      uf_id: Math.floor(m.municipio_id / 100000),
      regiao_id: Math.floor(m.municipio_id / 1000000),
      regiao_intermediaria_id: t.regiao_intermediaria_id ?? null,
      regiao_intermediaria_nome: t.regiao_intermediaria_nome ?? null,
      regiao_imediata_id: t.regiao_imediata_id ?? null,
      regiao_imediata_nome: t.regiao_imediata_nome ?? null,
      // centroide oficial da gold (IBGE, Malhas v4); o do territorio.json fica de reserva
      longitude: m.longitude ?? t.longitude ?? null,
      latitude: m.latitude ?? t.latitude ?? null,
      ranking: null,
    });
  }
  for (const r of ranking) {
    const m = porId.get(r.municipio_id);
    if (m) m.ranking = r;
  }

  const ufs = [...new Set(indicadores.map((m) => m.uf_sigla))].sort();
  // cidades do universo, já na ordem do ranking
  const universo = ranking.map((r) => porId.get(r.municipio_id)).filter(Boolean);
  const agora = agoraLista[0] ?? null;
  return { meta, indicadores, ranking, criterios, parametros, recomendadas, macro, momento, agora, porId, ufs, universo };
}

/** Malhas do IBGE (TopoJSON): carregadas à parte, sem travar o resto da página. */
export async function carregarMalhas(camadas = ["regioes", "ufs", "intermediarias", "imediatas"]) {
  const topos = await Promise.all(camadas.map((c) => buscarJson(`malha/${c}.topo.json`).then((topo) => {
    if (!topo || typeof topo !== "object" || !topo.objects) throw new Error(`Malha inválida: ${c}`);
    return topo;
  })));
  return Object.fromEntries(camadas.map((c, i) => [c, topos[i]]));
}
