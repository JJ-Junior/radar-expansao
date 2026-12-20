// Carrega os JSONs de site/dados/ (contrato em site/dados/README.md).
// O site não calcula nota nem escolhe cidade: só lê a camada gold.

const PASTA = "dados";
const MAX_LINHAS_TABELA = 100_000;
const META_MAX_IDADE_DIAS = 45;
/** Versão do site (hash do commit, gravada pelo atualizar.sh no index.html): vai na URL dos JSONs para furar o cache. */
export const VERSAO = document.querySelector('meta[name="radar-versao"]')?.content ?? "";
export const comVersao = (url) => (VERSAO && !VERSAO.startsWith("__") ? `${url}?v=${encodeURIComponent(VERSAO)}` : url);

async function buscarJson(caminho) {
  const resposta = await fetch(comVersao(`${PASTA}/${caminho}`));
  if (!resposta.ok) throw new Error(`Não foi possível carregar ${caminho} (HTTP ${resposta.status})`);
  return resposta.json();
}

function validarTabela(tabela, caminho) {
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
  if (!meta || meta.fonte !== "gold" || !Number.isFinite(instante)) throw new Error("Metadados do site inválidos");
  const idadeDias = Math.max(0, (Date.now() - instante) / 86_400_000);
  return { ...meta, desatualizado: idadeDias > META_MAX_IDADE_DIAS };
}

/** Formato colunar {colunas, linhas} -> lista de objetos (texto sem espaço nas pontas). */
export function paraObjetos(tabela, caminho = "tabela") {
  const { colunas, linhas } = validarTabela(tabela, caminho);
  const limpo = (v) => (typeof v === "string" ? v.trim() : v);
  return linhas.map((linha) => Object.fromEntries(colunas.map((c, j) => [c, limpo(linha[j])])));
}

const tabela = (nome) => buscarJson(`${nome}.json`).then((t) => paraObjetos(t, `${nome}.json`));
const opcional = (nome) => tabela(nome).catch((erro) => {
  if (erro.message.includes("HTTP 404")) return [];
  throw erro;
});

/** O que o topo da página precisa: ranking, critérios, parâmetros, momento econômico e metadados. */
export async function carregarNucleo() {
  const [meta, ranking, criterios, parametros, macro, momento, atual] = await Promise.all([
    buscarJson("meta.json").then(validarMeta),
    tabela("ranking_expansao"),
    tabela("ranking_criterio"),
    opcional("parametro_ranking"),
    tabela("contexto_macro"),
    tabela("momento_expansao"),
    opcional("momento_atual"),
  ]);
  const recomendadas = ranking.filter((r) => r.recomendado_top5)
    .sort((a, b) => a.ordem_recomendacao - b.ordem_recomendacao);
  const parametro = (nome, padrao) => parametros.find((p) => p.parametro === nome)?.valor ?? padrao;
  return {
    meta, ranking, recomendadas, parametro, macro,
    criterios: [...criterios].sort((a, b) => (a.ordem ?? 0) - (b.ordem ?? 0)),
    // semáforo de hoje; se o arquivo faltar, o último mês avaliado
    agora: atual[0] ?? momento.at(-1) ?? null,
  };
}

/** Indicadores de todos os municípios (renda, academias, crescimento): só para as frases dos cards. */
export const carregarIndicadores = () => tabela("indicadores_municipio");

/** Malha das UFs (TopoJSON do IBGE) para os contornos do mapa. */
export const carregarMalhaUfs = () => buscarJson("malha/ufs.topo.json");
