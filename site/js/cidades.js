// O "onde": a lista do topo, as 5 colunas (com as frases "Por que" e "Atenção" tiradas das notas)
// e a faixa "Por que não", com as cidades do topo do ranking que ficaram de fora.

import { decimal, htmlSeguro, inteiro } from "./formato.js";

const DASHBOARD = "https://radar-expansao.streamlit.app";
const fichaUrl = (id) => `${DASHBOARD}/municipio?municipio=${encodeURIComponent(id)}`;
const fmt = (v, casas = 1) => new Intl.NumberFormat("pt-BR", { maximumFractionDigits: casas }).format(v);
const dois = (n) => String(n).padStart(2, "0");
const ordinalF = (n) => `${inteiro(n)}ª`;
const ordinalM = (n) => `${inteiro(n)}º`;
const juntar = (itens) => (itens.length > 1 ? `${itens.slice(0, -1).join(", ")} e ${itens.at(-1)}` : itens[0] ?? "");

/** 1588983 -> "1,59 milhão"; 6731133 -> "6,73 milhões"; 698917 -> "699 mil". */
export function populacao(v) {
  if (v == null) return "—";
  if (v >= 1e6) {
    const m = v / 1e6;
    return `${new Intl.NumberFormat("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(m)} ${m < 2 ? "milhão" : "milhões"}`;
  }
  return `${inteiro(Math.round(v / 1000))} mil`;
}
const deHabitantes = (v) => (v >= 1e6 ? `${populacao(v)} de habitantes` : `${populacao(v)} habitantes`);
const dePessoas = (v) => (v >= 1e6 ? `${populacao(v)} de pessoas` : `${populacao(v)} pessoas`);

// ---- lista do topo --------------------------------------------------------------------------------
export function preencherLista(el, recomendadas) {
  el.innerHTML = recomendadas.map((c, i) => `<li>
      <b>${dois(i + 1)}</b><strong>${htmlSeguro(c.municipio_nome)}</strong>
      <span class="uf mono">${htmlSeguro(c.uf_sigla)}</span><span class="nota mono">${decimal(c.nota_final, 1)}</span>
    </li>`).join("");
}

// ---- frases dos cards -------------------------------------------------------------------------------
// Critérios do prd (riqueza agrupa nível e tendência). Mercado formal (peso 5%) não vira "ponto forte".
const GRUPOS = ["mercado", "poder_compra", "espaco_competitivo", "crescimento", "riqueza", "mercado_formal"];
const FORTES = GRUPOS.filter((g) => g !== "mercado_formal");

function fortes(g, c, m, ctx) {
  const renda = `R$ ${inteiro(m.renda_dom_per_capita)} por pessoa`;
  switch (g) {
    case "mercado":
      return ctx.maior("populacao", c) ? `O maior mercado da lista (${populacao(m.populacao)})`
        : `${c.nota_mercado >= 80 ? "Mercado grande" : "Bom mercado"} (${dePessoas(m.populacao)})`;
    case "poder_compra": {
      if (ctx.maior("renda_dom_per_capita", c)) return `A maior renda da lista (${renda})`;
      // "entre as X% maiores do Brasil" só na primeira cidade em que aparece, para não repetir nos 5 cards
      const topo = ctx.percentualBrasil(m.renda_dom_per_capita);
      const mostra = topo != null && topo <= 5 && !ctx.jaDisse;
      if (mostra) ctx.jaDisse = true;
      return `Renda alta (${renda}${mostra ? `, entre as ${topo}% maiores do Brasil` : ""})`;
    }
    case "espaco_competitivo":
      return `Pouca concorrência (${fmt(m.academias_por_10mil_hab)} academias por 10 mil pessoas)`;
    case "crescimento":
      return `População crescendo${c.nota_crescimento >= 90 ? " rápido" : ""} (+${fmt(m.crescimento_pop_aa * 100)}% ao ano)`;
    case "riqueza":
      return "Economia forte";
    default:
      return "Salários formais altos";
  }
}

function fraco(g, c, m, ctx) {
  switch (g) {
    case "mercado": return `Cidade menor (${dePessoas(m.populacao)}).`;
    case "poder_compra": return `Renda mais apertada (R$ ${inteiro(m.renda_dom_per_capita)} por pessoa).`;
    case "espaco_competitivo":
      if (ctx.maior("academias_qtd", c)) return `Concorrência alta: ${inteiro(m.academias_qtd)} academias.`;
      return c.nota_espaco_competitivo < 50 ? "Concorrência acima da média." : "Concorrência perto da média.";
    case "crescimento": return `População crescendo pouco (+${fmt(m.crescimento_pop_aa * 100)}% ao ano).`;
    case "riqueza":
      return (c.nota_riqueza_tendencia ?? 0) < (c.nota_riqueza_nivel ?? 0)
        ? "Economia local crescendo devagar." : "PIB por pessoa abaixo da média.";
    default: return "Poucos empregos formais bem pagos.";
  }
}

const minuscula = (t) => t.charAt(0).toLowerCase() + t.slice(1);

/**
 * Por que: os 2 critérios com nota mais alta (a 2ª frase só se a nota passar de 60).
 * Atenção: entre as notas abaixo de 50, a que mais pesa na nota final; se não houver,
 * o critério de maior peso em que a cidade é a última da lista.
 */
function frasesCidade(c, m, ctx, pesos) {
  const nota = (g) => c[`nota_${g}`];
  const ordem = FORTES.filter((g) => nota(g) != null).sort((a, b) => nota(b) - nota(a));
  const usados = ordem.slice(0, 2).filter((g, i) => i === 0 || nota(g) >= 60);
  const porque = `${usados.map((g, i) => (i ? minuscula(fortes(g, c, m, ctx)) : fortes(g, c, m, ctx))).join(" e ")}.`;

  const disponiveis = GRUPOS.filter((g) => nota(g) != null && !usados.includes(g));
  let alvo = disponiveis.filter((g) => nota(g) < 50).sort((a, b) => (50 - nota(b)) * pesos[b] - (50 - nota(a)) * pesos[a])[0];
  if (!alvo) {
    alvo = disponiveis.filter((g) => ctx.lista.every((o) => o === c || (o[`nota_${g}`] ?? 0) >= nota(g)))
      .sort((a, b) => pesos[b] - pesos[a])[0]
      ?? [...disponiveis].sort((a, b) => nota(a) - nota(b))[0];
  }
  return { porque, atencao: alvo ? fraco(alvo, c, m, ctx) : null };
}

function contexto(recomendadas, indicadores) {
  const porId = new Map(indicadores.map((m) => [m.municipio_id, m]));
  const rendas = indicadores.map((m) => m.renda_dom_per_capita).filter((v) => v != null);
  return {
    lista: recomendadas,
    porId,
    /** a cidade tem o maior valor da coluna entre as recomendadas */
    maior(coluna, c) {
      const valores = recomendadas.map((o) => porId.get(o.municipio_id)?.[coluna] ?? -Infinity);
      return (porId.get(c.municipio_id)?.[coluna] ?? -Infinity) === Math.max(...valores);
    },
    /** em que % mais alto do Brasil (todos os municípios) a renda está, arredondado para cima */
    percentualBrasil(v) {
      if (v == null || !rendas.length) return null;
      return Math.max(1, Math.ceil((100 * rendas.filter((r) => r >= v).length) / rendas.length));
    },
  };
}

// ---- colunas ---------------------------------------------------------------------------------------
export function preencherColunas(el, recomendadas, universo, criterios, indicadores) {
  const pesos = Object.fromEntries(GRUPOS.map((g) => [g, criterios.filter((k) => k.grupo === g).reduce((s, k) => s + k.peso, 0)]));
  const ctx = indicadores ? contexto(recomendadas, indicadores) : null;
  el.innerHTML = recomendadas.map((c, i) => {
    const m = ctx?.porId.get(c.municipio_id);
    const f = m ? frasesCidade(c, m, ctx, pesos) : null;
    return `<li class="coluna surge" style="--i:${i}">
      <i class="ponto"></i>
      <div class="coluna__num" aria-hidden="true">${i + 1}</div>
      <div class="coluna__nome"><h3><span class="sr">${i + 1}ª · </span>${htmlSeguro(c.municipio_nome)}</h3><span class="uf mono">${htmlSeguro(c.uf_sigla)}</span></div>
      <div class="coluna__nota" data-contar="${c.nota_final}">${decimal(c.nota_final, 1)}</div>
      <span class="coluna__legenda mono">de 100 · ${ordinalF(c.posicao_brasil)} entre ${inteiro(universo)}</span>
      <p class="coluna__pop">${deHabitantes(m?.populacao ?? c.populacao)}</p>
      ${f ? `<div class="coluna__bloco"><span class="mono">Por que</span><p>${htmlSeguro(f.porque)}</p></div>` : ""}
      ${f?.atencao ? `<div class="coluna__bloco coluna__bloco--atencao"><span class="mono"><i class="estado atencao"></i> Atenção</span><p>${htmlSeguro(f.atencao)}</p></div>` : ""}
      <a class="coluna__link mono" href="${fichaUrl(c.municipio_id)}" target="_blank" rel="noopener">Ver a ficha completa ↗</a>
    </li>`;
  }).join("");
}

// ---- por que não as óbvias --------------------------------------------------------------------------
/** Cidades acima da última recomendada no ranking geral que não entraram, e o motivo de cada uma. */
export function cidadesDeFora(ranking, recomendadas, indicadores, travaRenda) {
  if (!recomendadas.length) return [];
  const ultima = Math.max(...recomendadas.map((c) => c.posicao_brasil));
  const porId = new Map((indicadores ?? []).map((m) => [m.municipio_id, m]));
  return ranking.filter((r) => !r.recomendado_top5 && r.posicao_brasil < ultima)
    .sort((a, b) => a.posicao_brasil - b.posicao_brasil)
    .map((r) => {
      const renda = porId.get(r.municipio_id)?.renda_dom_per_capita;
      if (r.elegivel_recomendacao === false) {
        return { ...r, motivo: "renda", detalhe: renda != null ? `Renda de R$ ${inteiro(renda)} por pessoa, abaixo do mínimo.` : "Renda abaixo do mínimo da lista." };
      }
      const vizinha = recomendadas.find((c) => c.regiao_imediata_id === r.regiao_imediata_id);
      return { ...r, motivo: "regiao", detalhe: vizinha ? `Fica na mesma região de ${vizinha.municipio_nome}: as duas unidades disputariam o mesmo público.` : "Fica na mesma região de uma cidade já escolhida." };
    });
}

export function textosFora(fora, travaRenda) {
  const nomes = fora.map((c) => c.municipio_nome);
  const titulo = nomes.length <= 3 ? `Por que não ${juntar(nomes)}?` : `Por que não ${nomes.slice(0, 2).join(", ")} e outras ${nomes.length - 2}?`;
  const um = fora.length === 1;
  const lugares = `${juntar(fora.map((c) => ordinalM(c.posicao_brasil)))} lugar`;
  const abre = `${um ? "Ela está" : "Elas estão"} em ${lugares} no ranking geral, mas não ${um ? "entra" : "entram"} na lista: `;
  const metade = travaRenda === 50 ? "na metade de baixo das cidades avaliadas" : "abaixo do mínimo exigido pela lista";
  let texto;
  if (fora.every((c) => c.motivo === "renda")) {
    texto = `${abre}a renda por pessoa está ${metade}. Para uma academia de padrão intermediário a alto, cidade grande com renda baixa é armadilha.`;
  } else if (fora.every((c) => c.motivo === "regiao")) {
    texto = `${abre}${um ? "fica" : "ficam"} na mesma região de uma cidade já escolhida, e as duas unidades disputariam o mesmo público.`;
  } else {
    texto = `${abre}umas têm renda por pessoa ${metade}, outras ficam na mesma região de uma cidade já escolhida.`;
  }
  return { titulo, texto };
}

/** Faixa do ranking: SVG horizontal (computador) e lista vertical (celular), dos mesmos dados. */
export function faixaHtml(recomendadas, fora, universo) {
  const ultima = Math.max(...recomendadas.map((c) => c.posicao_brasil));
  const porPos = new Map([...recomendadas.map((c) => [c.posicao_brasil, { ...c, escolhida: true }]), ...fora.map((c) => [c.posicao_brasil, c])]);
  const posicoes = Array.from({ length: ultima }, (_, i) => porPos.get(i + 1)).filter(Boolean);

  // --- horizontal
  const W = 1328, Y = 110, X0 = 85, X1 = 1085;
  const passo = posicoes.length > 1 ? (X1 - X0) / (posicoes.length - 1) : 0;
  const larguraTexto = (t, px) => t.length * px * 0.68;
  const cols = Math.max(1, fora.length);
  const larguraCol = W / cols;
  const quebrar = (t, px, max) => {
    const linhas = []; let atual = "";
    for (const p of t.split(" ")) {
      const tenta = atual ? `${atual} ${p}` : p;
      if (larguraTexto(tenta, px) > max && atual) { linhas.push(atual); atual = p; } else atual = tenta;
    }
    return [...linhas, atual];
  };
  let nos = "", nomes = "", ordinais = "", ligacoes = "", detalhes = "", alturaMax = 0;
  // nomes em cima dos pontos: só sobe um nome (2ª altura) se ele encostar no nome escolhido anterior
  const alturaNome = new Map();
  let anterior = null;
  posicoes.forEach((c, i) => {
    if (!c.escolhida) return;
    const x = X0 + i * passo, w = larguraTexto(c.municipio_nome.toUpperCase(), 12);
    const bate = anterior && anterior.y === 58 && x - anterior.x < (w + anterior.w) / 2 + 16;
    const y = bate ? 30 : 58;
    alturaNome.set(c.posicao_brasil, y);
    anterior = { x, w, y };
  });
  let j = 0;
  posicoes.forEach((c, i) => {
    const x = X0 + i * passo;
    ordinais += `<text x="${x}" y="${Y + 45}" class="faixa__ordinal">${ordinalM(c.posicao_brasil)}</text>`;
    if (c.escolhida) {
      nos += `<g class="faixa__no" transform="translate(${x} ${Y})"><circle r="25" class="a3"/><circle r="16" class="a2"/><circle r="8" class="brilho"/><circle r="6"/></g>`;
      const y = alturaNome.get(c.posicao_brasil);
      nomes += `<text x="${x}" y="${y}" class="faixa__nome">${htmlSeguro(c.municipio_nome.toUpperCase())}</text>`;
    } else {
      nos += `<g class="faixa__fora" transform="translate(${x} ${Y})"><circle r="17"/><path d="M-12 12 12-12"/></g>`;
      const tx = Math.round((j + 1) * larguraCol - 24);
      const linhas = quebrar(c.detalhe.toUpperCase(), 12, larguraCol - 60);
      ligacoes += `<path d="M${x} ${Y + 22}V${Y + 70 + j * 12}H${tx}V${Y + 112}"/>`;
      detalhes += `<text x="${tx}" y="${Y + 140}" class="faixa__fora-nome">${htmlSeguro(`${c.municipio_nome} · ${c.uf_sigla}`.toUpperCase())}</text>`
        + `<text x="${tx}" y="${Y + 166}" class="faixa__fora-txt">${ordinalM(c.posicao_brasil)} NO RANKING</text>`
        + linhas.map((l, n) => `<text x="${tx}" y="${Y + 190 + n * 22}" class="faixa__fora-txt">${htmlSeguro(l)}</text>`).join("");
      alturaMax = Math.max(alturaMax, Y + 190 + (linhas.length - 1) * 22);
      j++;
    }
  });
  const cauda = [[X1 + 60, 4], [X1 + 98, 3], [X1 + 132, 2], [X1 + 160, 1.5]].map(([x, r]) => `<circle cx="${x}" cy="${Y}" r="${r}"/>`).join("");
  const H = Math.max(alturaMax + 24, Y + 70);
  const svg = `<svg class="faixa__svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="Ranking geral: as ${recomendadas.length} cidades escolhidas e as que ficaram de fora">
    <defs><linearGradient id="faixa-linha"><stop stop-color="#C4F03B"/><stop offset=".7" stop-color="#C4F03B" stop-opacity=".45"/><stop offset="1" stop-color="#8A929B" stop-opacity=".15"/></linearGradient>
    <filter id="faixa-brilho" x="-200%" y="-200%" width="500%" height="500%"><feGaussianBlur stdDeviation="6"/></filter></defs>
    <line x1="${X0 - 30}" y1="${Y}" x2="${W - 50}" y2="${Y}" stroke="url(#faixa-linha)"/>
    <g class="faixa__ligacoes">${ligacoes}</g>${nos}<g class="faixa__cauda">${cauda}</g>
    ${nomes}${ordinais}<text x="${W - 58}" y="${Y + 45}" class="faixa__ordinal faixa__total">${inteiro(universo)}</text>${detalhes}
  </svg>`;

  // --- vertical
  const itens = posicoes.map((c) => c.escolhida
    ? `<li class="faixa__item faixa__item--escolhida"><i class="ponto"></i><span class="mono">${ordinalM(c.posicao_brasil)} · ${htmlSeguro(c.municipio_nome)}</span></li>`
    : `<li class="faixa__item faixa__item--fora"><i class="faixa__x" aria-hidden="true"></i><span class="mono">${ordinalM(c.posicao_brasil)} · ${htmlSeguro(c.municipio_nome)} · ${htmlSeguro(c.uf_sigla)}</span><p>${htmlSeguro(c.detalhe)}</p></li>`).join("");
  const lista = `<ol class="faixa__lista">${itens}<li class="faixa__item faixa__item--total"><span class="mono">${inteiro(universo)}</span></li></ol>`;
  return svg + lista;
}
