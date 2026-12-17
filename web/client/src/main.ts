// K-114 i webbläsaren, flerspel (M1). Startpunkten: bygger sidan och ansluter.
export const VERSION = "0.1.0";

export function start(root: HTMLElement): void {
  root.textContent = "";
  const p = document.createElement("p");
  p.className = "laddar";
  p.textContent = `K-114 klient ${VERSION}`;
  root.append(p);
}

const root = typeof document !== "undefined" ? document.getElementById("app") : null;
if (root) start(root);
