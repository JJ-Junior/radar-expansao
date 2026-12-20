// Pitch em vídeo: modal (<dialog>) com o vídeo legendado, aberto pelos botões [data-abrir-pitch] ou pelo endereço #pitch.
// O vídeo só carrega ao abrir (o src entra no clique). Fecha com X, Esc ou clique fora; ao fechar, pausa e devolve o foco.

export function criarPitch() {
  const modal = document.getElementById("pitch-modal");
  const video = document.getElementById("pitch-video");
  if (!modal || !video || typeof modal.showModal !== "function") return;
  let origem = null;
  let pedidoPlay = null;

  function abrir({ tocar = false } = {}) {
    if (!video.getAttribute("src")) { video.src = video.dataset.src; video.preload = "metadata"; }
    if (!modal.open) modal.showModal();
    if (tocar) pedidoPlay = video.play().catch(() => {});   // o clique é gesto do usuário; se o navegador barrar, fica o play manual
    else video.focus({ preventScroll: true });
  }
  const fechar = () => { video.pause(); modal.close(); };

  document.querySelectorAll("[data-abrir-pitch]").forEach((b) =>
    b.addEventListener("click", () => { origem = b; abrir({ tocar: true }); }));
  modal.querySelector("[data-fechar]")?.addEventListener("click", fechar);
  modal.addEventListener("cancel", () => video.pause());
  modal.addEventListener("click", (e) => { if (e.target === modal) fechar(); });
  modal.addEventListener("close", () => {
    video.pause();
    pedidoPlay?.then(() => { if (!modal.open) video.pause(); });
    if (location.hash === "#pitch") history.replaceState(history.state, "", location.pathname + location.search);
    origem?.focus({ preventScroll: true });
  });
  video.addEventListener("contextmenu", (e) => e.preventDefault());   // sem "salvar vídeo como"

  const peloEndereco = () => { if (location.hash === "#pitch") abrir(); };
  window.addEventListener("hashchange", peloEndereco);
  peloEndereco();
}
