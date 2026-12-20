// Ponto de entrada: carrega os dados de site/dados/ e preenche a página.
// Todo nome de cidade, número e veredito vem dos dados; o HTML só traz o texto fixo.

import { carregarIndicadores, carregarMalhaUfs, carregarNucleo } from "./dados.js";
import { dataCurta, decimal, htmlSeguro, inteiro } from "./formato.js";
import { cidadesDeFora, faixaHtml, preencherColunas, preencherLista, textosFora } from "./cidades.js";
import { desenharMapa } from "./mapa.js";
import { contar, iniciarTopo, surgir } from "./movimento.js";
import { criarPitch } from "./pitch.js";
import { favoraveis, preencherQuando, veredito } from "./sinais.js";

const $ = (sel, raiz = document) => raiz.querySelector(sel);
const campos = (nome) => document.querySelectorAll(`[data-campo="${nome}"]`);
const preencher = (nome, texto) => campos(nome).forEach((el) => { el.textContent = texto; });

/** Textos do site para os critérios (o ranking_criterio.json traz a descrição técnica, sem acento). */
const CRITERIOS = {
  mercado: ["Tamanho de mercado", "quantas pessoas moram na cidade"],
  poder_compra: ["Poder de compra", "renda por pessoa: quem consegue pagar a mensalidade"],
  espaco_competitivo: ["Espaço competitivo", "quanto menos academias por habitante, melhor"],
  crescimento: ["Crescimento", "população crescendo traz alunos novos"],
  riqueza: ["Riqueza local", "PIB por pessoa e se ele está crescendo"],
  mercado_formal: ["Mercado formal", "salário dos empregos com carteira"],
};

function avisar(texto) {
  const aviso = $("#aviso");
  aviso.textContent = texto;
  aviso.hidden = false;
}

function preencherTopo(d) {
  const v = veredito(d.agora);
  const data = dataCurta(d.meta.gerado_em);
  const n = favoraveis(d.agora);
  const estado = `<i class="estado ${v.estado}"></i>`;
  preencher("universo", inteiro(d.ranking.length));
  preencher("hero-rotulo", `Radar de Expansão · rede de academias · dados de ${data}`);
  preencher("hero-titulo-2", v.hero);
  preencher("botao-quando", v.botao);
  preencher("trilho-universo", `${inteiro(d.ranking.length)} cidades avaliadas`);
  preencher("trilho-escolhidas", `${d.recomendadas.length} escolhidas`);
  $('[data-campo="selo"]').innerHTML = `${estado} ${htmlSeguro(d.agora?.recomendacao ?? "Esperar")} · ${n} de 3 sinais favoráveis`;
  $('[data-campo="leitura"]').innerHTML = `${estado} ${htmlSeguro(v.palavra)} <em>· dados ${data}</em>`;
  preencherLista($('[data-campo="lista"]'), d.recomendadas);
  if (d.meta.desatualizado) avisar("Os dados têm mais de 45 dias: a atualização automática pode ter parado.");
}

function preencherCriterios(el, criterios) {
  const grupos = [];
  for (const c of criterios) {
    const g = grupos.find((x) => x.grupo === c.grupo);
    if (g) g.peso += c.peso; else grupos.push({ grupo: c.grupo, peso: c.peso, descricao: c.descricao });
  }
  const maior = Math.max(...grupos.map((g) => g.peso));
  el.innerHTML = grupos.map((g, i) => {
    const [nome, texto] = CRITERIOS[g.grupo] ?? [g.grupo, g.descricao ?? ""];
    return `<li class="criterio surge" style="--i:${i}">
      <span class="criterio__peso" data-contar="${Math.round(g.peso * 100)}">${Math.round(g.peso * 100)}%</span>
      <div><div class="criterio__trilha"><div class="criterio__barra" style="--w:${((100 * g.peso) / maior).toFixed(1)}%;--o:${(1 - i * 0.12).toFixed(2)}"></div></div>
      <h3>${htmlSeguro(nome)}</h3><p>${htmlSeguro(texto)}</p></div>
    </li>`;
  }).join("");
  el.querySelectorAll("[data-contar]").forEach((s) => contar(s, +s.dataset.contar, (x) => `${Math.round(x)}%`));
}

function preencherNumeros(el, meta) {
  const camadas = Object.values(meta.camadas ?? {}).filter(Boolean);
  const tabelas = camadas.reduce((s, c) => s + c.length, 0);
  const gold = (meta.camadas?.gold ?? []).reduce((s, t) => s + (t.linhas ?? 0), 0);
  el.innerHTML = [
    tabelas && `${inteiro(tabelas)} tabelas`,
    gold && `${inteiro(gold)} linhas na camada gold`,
    `atualizado em ${dataCurta(meta.gerado_em)}`,
  ].filter(Boolean).map((t) => `<li>${t}</li>`).join("");
}

function preencherOnde(d, indicadores) {
  const colunas = $('[data-campo="colunas"]');
  preencherColunas(colunas, d.recomendadas, d.ranking.length, d.criterios, indicadores);
  colunas.querySelectorAll("[data-contar]").forEach((el) => contar(el, +el.dataset.contar, (x) => decimal(x, 1)));

  const trava = d.parametro("nota_minima_poder_compra", 50);
  const fora = cidadesDeFora(d.ranking, d.recomendadas, indicadores, trava);
  const secao = $("#fora");
  if (fora.length) {
    const { titulo, texto } = textosFora(fora, trava);
    preencher("fora-titulo", titulo);
    preencher("fora-texto", texto);
    $('[data-campo="faixa"]').innerHTML = faixaHtml(d.recomendadas, fora, d.ranking.length);
    secao.hidden = false;
  }
  surgir();
}

async function iniciar() {
  iniciarTopo();
  criarPitch();
  surgir();
  // as três cargas começam juntas; o topo não espera o arquivo grande de indicadores
  const indicadores = carregarIndicadores().catch(() => null);
  const malha = carregarMalhaUfs().catch(() => null);
  let d;
  try {
    d = await carregarNucleo();
  } catch (erro) {
    console.error(erro);
    avisar("Não foi possível carregar os dados agora. Tente recarregar a página.");
    return;
  }
  document.documentElement.classList.add("com-dados");
  preencherTopo(d);

  const mapa = desenharMapa($("#mapa-dados"), d.recomendadas, {
    obstaculos: [".hero__titulo", ".hero__sub", ".selo", ".hero__acoes", ".lista"],
    // áreas esmaecidas pela máscara do mapa (computador: borda esquerda e base; celular: só a base)
    zonasApagadas: (compacto) => compacto ? [{ x0: 0, x1: 1080, y0: 1010, y1: 1111 }]
      : [{ x0: 0, x1: 190, y0: 0, y1: 1111 }, { x0: 0, x1: 1080, y0: 960, y1: 1111 }],
  });
  malha.then((topo) => topo && mapa.contornos(topo));
  document.fonts?.ready.then(() => mapa.refazer());

  const sinais = preencherQuando($("#quando"), d.agora, d.macro, d.parametro);
  document.querySelectorAll(".mostrador [data-contar]").forEach((el, i) => {
    const s = sinais[i];
    if (s?.valor != null) contar(el, s.valor, s.texto, { de: s.min });
  });
  preencherCriterios($('[data-campo="criterios"]'), d.criterios);
  preencherNumeros($('[data-campo="numeros"]'), d.meta);
  surgir();

  preencherOnde(d, await indicadores);
}

iniciar();
