// O "quando": veredito do semáforo, os 3 mostradores (juros, inflação, dólar) e os textos que mudam com eles.
// Regras do semáforo no spec.md 5.1; aqui só se lê o resultado da gold (momento_atual).

import { dataCurta, htmlSeguro, mesPorExtenso, paraData } from "./formato.js";

/** Textos que mudam com a recomendação (copy-site.md, seções 1 e 2). */
export const VEREDITOS = {
  "Esperar": { palavra: "Esperar", estado: "ruim", hero: "Ainda não é a hora.", quando: "Segure o caixa por enquanto.", botao: "Por que esperar?" },
  "Expandir com cautela": { palavra: "Cautela", estado: "atencao", hero: "Dá para começar, com cautela.", quando: "Dá para começar, devagar.", botao: "Por que com cautela?" },
  "Expandir agora": { palavra: "Expandir", estado: "bom", hero: "E a hora é agora.", quando: "O cenário está a favor.", botao: "Por que agora?" },
};
export const veredito = (agora) => VEREDITOS[agora?.recomendacao] ?? VEREDITOS["Esperar"];

const ESTADOS = {
  verde: { classe: "bom", texto: "Favorável" },
  amarelo: { classe: "atencao", texto: "Neutro" },
  vermelho: { classe: "ruim", texto: "Desfavorável" },
};
const estado = (sinal) => ESTADOS[sinal] ?? ESTADOS.amarelo;
export const favoraveis = (agora) =>
  [agora?.sinal_juros, agora?.sinal_inflacao, agora?.sinal_cambio].filter((s) => s === "verde").length;

const fmt = (v, min = 0, max = 2) =>
  new Intl.NumberFormat("pt-BR", { minimumFractionDigits: min, maximumFractionDigits: max }).format(v);
const pct = (v, casas = 2) => `${fmt(v, casas, casas)}%`;
/** "2026-12-18" -> "18/12" (dia/mês da referência da série); vazio se não houver data. */
const diaMes = (iso) => (iso ? dataCurta(iso).slice(0, 5) : "");
const comSinal = (v, casas = 1) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${fmt(Math.abs(v), casas, casas)}%`;
const reais = (v) => `R$ ${fmt(v, 2, 2)}`;

function ultimoValor(macro, coluna) {
  for (let i = macro.length - 1; i >= 0; i--) if (macro[i][coluna] != null) return macro[i][coluna];
  return null;
}

/** Os 3 sinais, com valor, faixa histórica (mín. e máx. da série mensal) e frases de negócio por estado. */
function montarSinais(agora, macro, parametro) {
  const teto = parametro("semaforo_teto_ipca_pct", 4.5);
  const janela = agora.janela_dias ?? parametro("semaforo_janela_dias", 30);
  const varSelic = agora.selic_var_12m_pp;
  const pontos = (v) => `${fmt(Math.abs(v))} ${Math.abs(v) < 2 ? "ponto" : "pontos"}`;
  const ipca = agora.ipca_12m ?? ultimoValor(macro, "ipca_12m");
  return [
    {
      nome: "Juros", serie: "selic_meta", sinal: agora.sinal_juros,
      valor: agora.selic_meta ?? ultimoValor(macro, "selic_meta"), texto: (v) => pct(v), limite: (v) => `${fmt(v)}%`, legenda: "Selic ao ano",
      detalhe: varSelic == null ? "Selic ao ano" :
        `Selic ao ano · ${varSelic < 0 ? `caiu ${pontos(varSelic)}` : varSelic > 0 ? `subiu ${pontos(varSelic)}` : "estável"} em 12 meses`,
      frases: {
        verde: "Financiar a abertura está ficando mais barato.",
        amarelo: "O custo de financiar a abertura está parado.",
        vermelho: "Financiar a abertura está ficando mais caro.",
      },
    },
    {
      nome: "Inflação", serie: "ipca_12m", sinal: agora.sinal_inflacao,
      valor: ipca, texto: (v) => pct(v), limite: (v) => `${fmt(v)}%`, legenda: "IPCA em 12 meses", marca: { valor: teto, texto: `teto ${fmt(teto, 0, 1)}%` },
      detalhe: ipca == null ? "IPCA em 12 meses" :
        `IPCA em 12 meses · ${ipca > teto ? "acima do" : "dentro do"} teto de ${fmt(teto, 0, 1)}%` +
        (agora.ipca_desacelerando == null ? "" : agora.ipca_desacelerando ? " e desacelerando" : " e sem desacelerar"),
      frases: {
        verde: "A renda do aluno respira e os custos sobem menos.",
        amarelo: "Inflação no limite: aluguel, energia e folha pedem atenção.",
        vermelho: "Aperta a renda do aluno e sobe aluguel, energia e folha.",
      },
    },
    {
      nome: "Dólar", serie: "dolar_medio", sinal: agora.sinal_cambio,
      // o dólar nunca aparece solto: sempre "média de 30 dias até dd/mm" e "último fechamento R$ X em dd/mm"
      valor: agora.dolar_media_janela ?? ultimoValor(macro, "dolar_medio"), texto: reais, limite: reais,
      legenda: `Média de ${janela} dias`, sublegenda: diaMes(agora.ref_cambio) ? `até ${diaMes(agora.ref_cambio)}` : "",
      detalhe: [`Média de ${janela} dias${diaMes(agora.ref_cambio) ? ` até ${diaMes(agora.ref_cambio)}` : ""}`,
        agora.dolar_ultimo != null && `último fechamento ${reais(agora.dolar_ultimo)}${diaMes(agora.ref_cambio) ? ` em ${diaMes(agora.ref_cambio)}` : ""}`,
        agora.dolar_var_12m_pct != null && `${comSinal(agora.dolar_var_12m_pct)} em 12 meses`,
        agora.dolar_var_janela_pct != null && `${comSinal(agora.dolar_var_janela_pct)} no último mês`].filter(Boolean).join(" · "),
      frases: {
        verde: "Esteiras e aparelhos importados ficam mais em conta.",
        amarelo: "Esteiras e aparelhos importados estão estáveis, mas vale acompanhar.",
        vermelho: "Esteiras e aparelhos de musculação são, em boa parte, importados.",
      },
    },
  ].map((s) => {
    const serie = macro.map((m) => m[s.serie]).filter((v) => v != null);
    if (s.valor != null) serie.push(s.valor);
    return { ...s, min: Math.min(...serie), max: Math.max(...serie), desde: macro[0]?.mes?.slice(0, 4) };
  });
}

// ---- mostrador (SVG) ---------------------------------------------------------------------------
const A0 = -130, A1 = 130, MARCAS = 45, CX = 130, CY = 128;
const ponto = (r, graus) => {
  const a = (graus * Math.PI) / 180;
  return [CX + r * Math.sin(a), CY - r * Math.cos(a)].map((n) => n.toFixed(1));
};
const angulo = (s, v) => A0 + (A1 - A0) * Math.max(0, Math.min(1, (v - s.min) / ((s.max - s.min) || 1)));

function mostradorSvg(s) {
  const alvo = s.valor == null ? A0 : angulo(s, s.valor);
  let base = "", acesas = "", n = 0;
  for (let i = 0; i < MARCAS; i++) {
    const a = A0 + (i * (A1 - A0)) / (MARCAS - 1);
    const [x1, y1] = ponto(104, a), [x2, y2] = ponto(118, a);
    const linha = `x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}"`;
    base += `<line ${linha}/>`;
    if (a <= alvo + 0.01) acesas += `<line ${linha} style="--i:${n++}"/>`;
  }
  const [xa, ya] = ponto(132, A0), [xb, yb] = ponto(132, A1);
  let marca = "";
  if (s.marca && s.marca.valor > s.min && s.marca.valor < s.max) {
    const a = angulo(s, s.marca.valor);
    const [m1x, m1y] = ponto(123, a), [m2x, m2y] = ponto(133, a), [tx, ty] = ponto(140, a);
    const ancora = a < -25 ? "end" : a > 25 ? "start" : "middle";
    // nas laterais o rótulo vai em duas linhas ("teto" / "4,5%"), para não sair do cartão no celular
    const [l1, ...resto] = s.marca.texto.split(" ");
    const rotulo = ancora === "middle" || !resto.length ? s.marca.texto
      : `<tspan x="${tx}" dy="-0.6em">${l1}</tspan><tspan x="${tx}" dy="1.2em">${resto.join(" ")}</tspan>`;
    marca = `<line class="mostrador__marca" x1="${m1x}" y1="${m1y}" x2="${m2x}" y2="${m2y}"/>
      <text class="mostrador__marca-txt" x="${tx}" y="${ty}" text-anchor="${ancora}" dominant-baseline="middle">${rotulo}</text>`;
  }
  return `<svg class="mostrador__arco" viewBox="-30 -24 320 284" aria-hidden="true">
    <g class="mostrador__base">${base}</g>
    <g class="mostrador__acesas">${acesas}</g>
    ${marca}
    <g class="mostrador__ponteiro" style="--a:${alvo.toFixed(1)}deg"><circle cx="${CX}" cy="${CY}" r="116" fill="none"/><circle class="ponta" cx="${CX}" cy="${CY - 111}" r="4.5"/></g>
    <text class="mostrador__limite" x="${xa}" y="${+ya + 16}" text-anchor="middle">${s.limite(s.min)}</text>
    <text class="mostrador__limite" x="${xb}" y="${+yb + 16}" text-anchor="middle">${s.limite(s.max)}</text>
  </svg>`;
}

function mostradorHtml(s) {
  const e = estado(s.sinal);
  const faixa = `de ${s.texto(s.min)} a ${s.texto(s.max)} desde ${s.desde}`;
  return `<article class="mostrador ${e.classe} surge" aria-label="${htmlSeguro(`${s.nome}: ${s.valor == null ? "sem dado" : `${s.texto(s.valor)} (${[s.legenda, s.sublegenda].filter(Boolean).join(" ").toLowerCase()})`}, ${e.texto}`)}">
    <div class="mostrador__topo mono"><span>${s.nome}</span><span class="mostrador__faixa" title="Faixa do mostrador: ${htmlSeguro(faixa)}">desde ${htmlSeguro(s.desde ?? "")}</span></div>
    <div class="mostrador__disco">
      ${mostradorSvg(s)}
      <p class="mostrador__valor"><span data-contar="${s.valor ?? ""}">${s.valor == null ? "—" : s.texto(s.valor)}</span><small class="mono">${s.legenda}${s.sublegenda ? `<br>${htmlSeguro(s.sublegenda)}` : ""}</small></p>
    </div>
    <p class="mostrador__estado mono"><i class="estado ${e.classe}"></i> ${e.texto}</p>
    <p class="mostrador__detalhe mono">${htmlSeguro(s.detalhe)}</p>
    <p class="mostrador__frase">${htmlSeguro(s.frases[s.sinal] ?? s.frases.amarelo)}</p>
  </article>`;
}

/** Linha de batimento com uma batida por sinal, na cor do estado de cada um. */
function batimentos(sinais) {
  const cor = { bom: "var(--bom)", atencao: "var(--atencao)", ruim: "var(--ruim)" };
  const batida = (x0) => `M${x0} 27h45l10-4 10 15 11-33 11 28 9-6h39`;
  return `<path class="batimento__linha" d="M0 27H760"/>` + sinais.map((s, i) => {
    const c = cor[estado(s.sinal).classe];
    return `<path class="batimento__batida" pathLength="1" style="--c:${c};--i:${i}" d="${batida(60 + i * 225)}"/>`;
  }).join("");
}

/** Frase "o que muda o jogo", tirada da pontuação (verde +1, amarelo 0, vermelho −1; ≥ +2 agora, 0 a +1 cautela). */
function fraseVira(agora) {
  const p = agora.pontuacao ?? 0;
  if (agora.recomendacao === "Expandir agora") {
    return p - 1 <= 1 ? "Se um sinal piorar, a recomendação volta para Expandir com cautela."
      : "Mesmo com um sinal piorando, a recomendação continua em Expandir agora.";
  }
  if (agora.recomendacao === "Expandir com cautela") {
    return 2 - p <= 1 ? "Basta mais um sinal melhorar para a recomendação virar Expandir agora."
      : "Se dois sinais melhorarem, a recomendação vira Expandir agora.";
  }
  const falta = -p;
  if (falta <= 1) return "Basta um sinal sair do vermelho para a recomendação virar Expandir com cautela.";
  if (falta === 2) return "Dois sinais precisam sair do vermelho (ou um virar favorável) para a recomendação virar Expandir com cautela.";
  return "Os três sinais precisam sair do vermelho para a recomendação virar Expandir com cautela.";
}

function fraseFontes(agora) {
  const juros = agora.ref_juros && dataCurta(agora.ref_juros);
  const cambio = agora.ref_cambio && dataCurta(agora.ref_cambio);
  const ipca = agora.ref_inflacao && mesPorExtenso(paraData(agora.ref_inflacao)).replace(" de ", "/");
  const partes = juros === cambio ? [juros && `${juros} (dólar e Selic)`] : [cambio && `${cambio} (dólar)`, juros && `${juros} (Selic)`];
  if (ipca) partes.push(`${ipca} (IPCA)`);
  const lista = partes.filter(Boolean);
  const texto = lista.length > 1 ? `${lista.slice(0, -1).join(", ")} e ${lista.at(-1)}` : lista[0];
  return `${texto ? `Dados até ${texto}. ` : ""}Fontes: Banco Central e IBGE.`;
}

/** Preenche a seção Quando. Devolve os sinais (o main usa nos contadores). */
export function preencherQuando(raiz, agora, macro, parametro) {
  const v = veredito(agora);
  const sinais = montarSinais(agora, macro, parametro);
  const campo = (nome) => raiz.querySelector(`[data-campo="${nome}"]`);
  campo("quando-titulo").textContent = v.quando;
  campo("veredito").textContent = v.palavra;
  campo("veredito-estado").className = `estado ${v.estado}`;
  campo("batimentos").innerHTML = batimentos(sinais);
  campo("favoraveis").textContent = `${favoraveis(agora)} de 3 sinais favoráveis`;
  campo("mostradores").innerHTML = sinais.map(mostradorHtml).join("");
  campo("vira").textContent = fraseVira(agora);
  campo("quando-fontes").textContent = fraseFontes(agora);
  return sinais;
}
