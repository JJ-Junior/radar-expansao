// Mapa do topo: a foto do Brasil à noite (img/brasil-noite.jpg) com uma camada SVG por cima, desenhada aqui
// a partir dos dados: contorno das UFs e as cidades recomendadas, com o nome posicionado sozinho.
//
// A foto foi recortada na mesma projeção usada aqui (equirretangular com a longitude encolhida por cos(-15°),
// 1000 px de largura útil + 40 px de margem, a partir da malha de UFs do IBGE): por isso os pontos caem
// exatamente sobre as luzes. Se trocar a foto, refaça estas constantes junto.

import { htmlSeguro } from "./formato.js";

const W = 1080, H = 1111, MARGEM = 40;
const K = Math.cos((-15 * Math.PI) / 180);
const MIN_X = -71.46238018409203;   // menor longitude × K da malha de UFs
const MAX_Y = 5.2718;               // maior latitude
const ESCALA = 26.423183422665378;  // px por grau
export const projetar = (lon, lat) => [MARGEM + (lon * K - MIN_X) * ESCALA, MARGEM + (MAX_Y - lat) * ESCALA];

/** Centro e volta da varredura do radar (iguais aos do CSS: .radar em left 49%, top 50%, animação de 22 s). */
const CENTRO = [0.49 * W, 0.5 * H];
const VOLTA = 22;
const BORDA_VARREDURA = 51;   // graus: borda clara do gradiente cônico (from -27deg + 78deg)

const NS = "http://www.w3.org/2000/svg";

// ---- contorno das UFs (TopoJSON do IBGE, decodificado à mão: não precisa de biblioteca) ----------
function caminhosUfs(topo) {
  const t = topo.transform;
  const arcos = topo.arcs.map((arco) => {
    let x = 0, y = 0;
    return arco.map(([dx, dy]) => {
      if (t) { x += dx; y += dy; return projetar(x * t.scale[0] + t.translate[0], y * t.scale[1] + t.translate[1]); }
      return projetar(dx, dy);
    });
  });
  const arco = (i) => (i >= 0 ? arcos[i] : [...arcos[~i]].reverse());
  const anel = (indices) => indices.flatMap((i, n) => (n ? arco(i).slice(1) : arco(i)));
  const objeto = topo.objects[Object.keys(topo.objects)[0]];
  const d = [];
  for (const g of objeto.geometries) {
    const poligonos = g.type === "Polygon" ? [g.arcs] : g.type === "MultiPolygon" ? g.arcs : [];
    for (const p of poligonos) for (const a of p) d.push(`M${anel(a).map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join("L")}Z`);
  }
  return d.join("");
}

// ---- rótulos: escolhe, para cada cidade, a primeira posição livre ---------------------------------
const CANDIDATOS = [[1, 0, "start"], [-1, 0, "end"], [0.75, -1, "start"], [-0.75, -1, "end"], [0.75, 1, "start"], [-0.75, 1, "end"], [0, -1.35, "middle"], [0, 1.5, "middle"]];

function sobreposicao(a, b) {
  const x = Math.max(0, Math.min(a.x1, b.x1) - Math.max(a.x0, b.x0));
  const y = Math.max(0, Math.min(a.y1, b.y1) - Math.max(a.y0, b.y0));
  return x * y;
}

function caixaRotulo(px, py, [dx, dy, ancora], tam, compacto, numTxt, nomeTxt) {
  const s = tam / 14;
  const larguraNum = numTxt.length * tam * 1.07 * 0.68;
  const larguraNome = compacto ? 0 : nomeTxt.length * tam * 0.76;
  const w = Math.max(larguraNum, larguraNome);
  const ox = px + dx * 24 * s, oy = py + dy * 26 * s;
  const x0 = ancora === "start" ? ox : ancora === "end" ? ox - w : ox - w / 2;
  const topo = compacto ? oy - 9 * s : oy - 16 * s;
  const base = compacto ? oy + 7 * s : oy + 19 * s;
  return { x0: x0 - 4, x1: x0 + w + 4, y0: topo - 3, y1: base + 3, ox, oy, ancora };
}

/** Retângulos (em unidades do SVG) de elementos da página que ficam por cima do mapa. */
function obstaculos(svg, seletores) {
  const m = svg.getBoundingClientRect();
  if (!m.width) return [];
  const fx = W / m.width, fy = H / m.height;
  return seletores.flatMap((sel) => [...document.querySelectorAll(sel)]).map((el) => {
    const r = el.getBoundingClientRect();
    return { x0: (r.left - m.left) * fx, x1: (r.right - m.left) * fx, y0: (r.top - m.top) * fy, y1: (r.bottom - m.top) * fy };
  }).filter((o) => o.x1 > 0 && o.x0 < W && o.y1 > 0 && o.y0 < H);
}

function posicionarRotulos(svg, cidades, opcoes) {
  const largura = svg.getBoundingClientRect().width || W;
  const fator = largura / W;
  const compacto = largura < 560;                    // celular: só o número; o nome está na lista logo abaixo
  const tam = Math.max(14, (compacto ? 13 : 10.5) / fator);
  const s = tam / 14;
  const livres = [
    ...cidades.map(([x, y]) => ({ x0: x - 13 * s, x1: x + 13 * s, y0: y - 13 * s, y1: y + 13 * s })),
    ...obstaculos(svg, opcoes.obstaculos ?? []),
    ...(opcoes.zonasApagadas?.(compacto) ?? []),
  ];
  const fora = (c) => Math.max(0, 12 - c.x0) + Math.max(0, c.x1 - (W - 12)) + Math.max(0, 12 - c.y0) + Math.max(0, c.y1 - (H - 12));
  const ocupadas = [];
  svg.querySelector(".rotulos")?.remove();
  const g = document.createElementNS(NS, "g");
  g.setAttribute("class", "rotulos");
  cidades.forEach(([px, py, numTxt, nomeTxt]) => {
    let melhor = null;
    for (const cand of CANDIDATOS) {
      const c = caixaRotulo(px, py, cand, tam, compacto, numTxt, nomeTxt);
      const custo = fora(c) * 1000 + [...livres, ...ocupadas].reduce((soma, o) => soma + sobreposicao(c, o), 0);
      if (!melhor || custo < melhor.custo) melhor = { ...c, custo };
      if (custo === 0) break;
    }
    ocupadas.push(melhor);
    const yNum = compacto ? melhor.oy + 6 * s : melhor.oy - 2 * s;
    g.insertAdjacentHTML("beforeend",
      `<text x="${melhor.ox.toFixed(1)}" y="${yNum.toFixed(1)}" text-anchor="${melhor.ancora}" class="rotulo-num" style="font-size:${(tam * 1.07).toFixed(1)}px">${numTxt}</text>` +
      (compacto ? "" : `<text x="${melhor.ox.toFixed(1)}" y="${(melhor.oy + 15 * s).toFixed(1)}" text-anchor="${melhor.ancora}" class="rotulo-nome" style="font-size:${tam.toFixed(1)}px">${htmlSeguro(nomeTxt)}</text>`));
  });
  svg.appendChild(g);
}

/** Atraso (negativo) para o ponto acender no instante em que a borda da varredura passa por ele. */
function atrasoVarredura(x, y) {
  const graus = (Math.atan2(x - CENTRO[0], CENTRO[1] - y) * 180) / Math.PI;
  const fase = ((((graus - BORDA_VARREDURA) % 360) + 360) % 360) / 360;
  return `${(fase * VOLTA - VOLTA).toFixed(2)}s`;
}

/**
 * Desenha as cidades recomendadas no SVG do mapa. `opcoes.obstaculos`: seletores CSS de caixas que ficam
 * por cima do mapa (os rótulos fogem delas); `opcoes.zonasApagadas(compacto)`: áreas esmaecidas pela máscara.
 */
export function desenharMapa(svg, recomendadas, opcoes = {}) {
  const cidades = recomendadas.filter((c) => c.longitude != null && c.latitude != null).map((c, i) => {
    const [x, y] = projetar(c.longitude, c.latitude);
    return [x, y, String(i + 1).padStart(2, "0"), `${c.municipio_nome} · ${c.uf_sigla}`.toUpperCase()];
  });
  svg.innerHTML = `<g class="ufs"></g>` + cidades.map(([x, y], i) => `
    <g class="cidade${i === 0 ? " cidade--primeira" : ""}" transform="translate(${x.toFixed(1)} ${y.toFixed(1)})">
      <circle r="34" class="anel3"/><circle r="20" class="anel2"/>
      <circle r="11" class="toque" style="animation-delay:${atrasoVarredura(x, y)}"/>
      ${i === 0 ? '<circle r="16" class="pulso"/>' : ""}
      <circle r="11" class="halo"/><circle r="5.5" class="nucleo"/>
    </g>`).join("");

  const refazer = () => posicionarRotulos(svg, cidades, opcoes);
  refazer();
  document.fonts?.ready.then(refazer);
  let espera;
  window.addEventListener("resize", () => { clearTimeout(espera); espera = setTimeout(refazer, 150); });
  return {
    contornos(topo) { svg.querySelector(".ufs").innerHTML = `<path d="${caminhosUfs(topo)}"/>`; },
    refazer,
  };
}
