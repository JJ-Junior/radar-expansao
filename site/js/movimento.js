// Movimento da página, sem biblioteca: entradas na rolagem, números contando e o menu do topo.
// Com "reduzir movimento" ligado no sistema, tudo aparece pronto e parado.

export const REDUZIR = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

let observador = null;
const acoes = new WeakMap();

function observar() {
  if (observador) return observador;
  observador = new IntersectionObserver((entradas) => {
    for (const e of entradas) {
      if (!e.isIntersecting) continue;
      observador.unobserve(e.target);
      e.target.classList.add("visivel");
      acoes.get(e.target)?.forEach((fn) => fn());
    }
  }, { rootMargin: "0px 0px -12% 0px", threshold: 0.12 });
  return observador;
}

/** Roda `fn` (uma vez) quando o elemento entra na tela e marca o elemento com .visivel. */
export function quandoVisivel(el, fn) {
  if (!el) return;
  if (REDUZIR || !("IntersectionObserver" in window)) { el.classList.add("visivel"); fn?.(); return; }
  if (fn) acoes.set(el, [...(acoes.get(el) ?? []), fn]);
  observar().observe(el);
}

/** Todos os .surge ainda não observados. Chamar de novo depois de pôr conteúdo novo na página. */
export function surgir(raiz = document) {
  raiz.querySelectorAll(".surge:not([data-surge])").forEach((el) => { el.dataset.surge = ""; quandoVisivel(el); });
}

/**
 * Conta de 0 (ou `de`) até `alvo` quando o elemento aparece, escrevendo com `formatar`.
 * Até lá o texto fica com o valor final (leitor de tela, busca e impressão leem o número certo);
 * a contagem só volta ao início no instante em que a seção aparece.
 */
export function contar(el, alvo, formatar, { de = 0, duracao = 1300 } = {}) {
  if (!el || alvo == null || !Number.isFinite(+alvo)) return;
  const final = formatar(+alvo);
  el.textContent = final;
  if (REDUZIR) return;
  quandoVisivel(el, () => {
    el.textContent = formatar(de);
    const inicio = performance.now();
    const passo = (agora) => {
      const t = Math.min(1, (agora - inicio) / duracao);
      const suave = 1 - Math.pow(1 - t, 3);
      el.textContent = t < 1 ? formatar(de + (alvo - de) * suave) : final;
      if (t < 1) requestAnimationFrame(passo);
    };
    requestAnimationFrame(passo);
  });
}

/** Topo: fundo sólido depois de rolar um pouco; botão do menu no celular. */
export function iniciarTopo() {
  const topo = document.getElementById("topo");
  const botao = topo?.querySelector(".topo__abrir");
  const menu = document.getElementById("menu");
  if (!topo) return;
  const aoRolar = () => topo.classList.toggle("topo--solido", window.scrollY > 24);
  aoRolar();
  window.addEventListener("scroll", aoRolar, { passive: true });
  const fechar = () => { topo.classList.remove("topo--aberto"); botao?.setAttribute("aria-expanded", "false"); };
  botao?.addEventListener("click", () => {
    const aberto = topo.classList.toggle("topo--aberto");
    botao.setAttribute("aria-expanded", String(aberto));
    botao.setAttribute("aria-label", aberto ? "Fechar o menu" : "Abrir o menu");
  });
  menu?.addEventListener("click", (e) => { if (e.target.closest("a")) fechar(); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") fechar(); });
}
