// Telefonens yta (MV1): den synliga delen av fönstret. När tangentbordet fälls upp krymper bara den (visualViewport),
// inte sidan, så utan det här hamnar orderfältet under tangenterna. Skärmen följer den synliga ytan, och flikarna viker
// undan medan kaptenen skriver.

/** Mindre än den här andelen av sidans höjd är synlig: tangentbordet är uppe. */
const TANGENTBORD = 0.8;

/** Låt `el` fylla den synliga ytan. Slutar av sig själv när elementet tagits ur sidan. */
export function foljYtan(el: HTMLElement, w: Window = window): () => void {
  const v = w.visualViewport;
  let stod = false;
  const sluta = () => {
    v?.removeEventListener("resize", stall);
    v?.removeEventListener("scroll", stall);
  };
  function stall(): void {
    if (stod && !el.isConnected) {
      sluta();
      return;
    }
    stod = el.isConnected;
    if (!v || v.scale > 1.01) return;            // nypt sidan större: rör inte ytan
    el.style.setProperty("--yta-hojd", `${Math.round(v.height)}px`);
    el.style.setProperty("--yta-topp", `${Math.round(v.offsetTop)}px`);
    el.classList.toggle("skriver", v.height < w.innerHeight * TANGENTBORD);
  }
  v?.addEventListener("resize", stall);
  v?.addEventListener("scroll", stall);
  stall();
  return stall;
}
