// Översikten (GR1) i riktiga fönster: förslaget byter aldrig layout, och det som inte ryms i höger spalt klipps mellan hela rader, med faran
// först och antalet som inte syns. Uppdraget går i workern med tiden stilla (&stilla); skadorna läggs in i sändningen.
import { expect, type Page, test } from "@playwright/test";
import { FEJK, fejkvarld } from "./fejkvarld";
import { DOD_SERVER, felPaSidan } from "./hjalp";

type Rad = { __c: string; f: Record<string, unknown> };
type Fonster = Window & { k114Stega(n: number): void; __skador?: boolean; __kontakter?: number };

async function konvojen(page: Page) {
  await page.addInitScript(() => {
    const W = window.Worker, f = window as unknown as Fonster;
    window.Worker = class extends W {
      private fn: ((e: MessageEvent) => void) | null = null;
      override set onmessage(fn: ((e: MessageEvent) => void) | null) {
        this.fn = fn;
        super.onmessage = (e: MessageEvent) => {
          let d = e.data as { typ: string; data: string };
          if (d.typ === "msg" && (f.__skador || f.__kontakter)) {
            const m = JSON.parse(d.data) as { push?: { views?: Record<string, { f: { items: Rad[] } }> } };
            const system = m.push?.views?.["systems"]?.f.items ?? [], ov = m.push?.views?.["overview"]?.f;
            if (f.__skador) for (const i of system) {
              if (i.__c.endsWith("Compartment") && [1, 6].includes(i.f["no"] as number)) Object.assign(i.f, { state: "fara", note: "läcka, 8,4 t" });
              else if (i.__c.endsWith("Gauge") && i.f["panel"] !== "SAMBAND" && i.f["panel"] !== "SONAR") {
                Object.assign(i.f, { state: ["Radio", "Roder", "Vatten"].includes(i.f["label"] as string) ? "fara" : "varning", text: "utslagen, lagas" });
              }
            }
            const forst = ov?.items.find((i) => i.__c.endsWith("ContactRow"));
            if (f.__kontakter && ov && forst) {
              ov.items = [...ov.items.filter((i) => i.__c.endsWith("Line")), ...Array.from({ length: f.__kontakter }, (_, i) => ({ ...forst, f: { ...forst.f, designation: `S-${i + 1}` } }))];
            }
            d = { ...d, data: JSON.stringify(m) };
          }
          this.fn?.(new MessageEvent("message", { data: d }));
        };
      }
      override get onmessage() { return this.fn; }
    };
  });
  await page.goto(`/?scenario=konvoj-kort&seed=4&stilla&server=${encodeURIComponent(DOD_SERVER)}`);
  await expect(page.locator(".fjarrskrivare .orderhuvud")).toContainText("ШИФРОГРАММА", { timeout: 180_000 });
  const rad = page.getByRole("textbox", { name: "Order" });
  await rad.press("Enter");
  await expect(page.locator(".fjarrskrivare")).toContainText("Tryck Enter för att ta befälet.", { timeout: 120_000 });
  await rad.press("Enter");
  await expect(page.locator(".fjarrskrivare")).toHaveCount(0);
  const stega = async (n: number) => {
    await page.evaluate((n) => (window as unknown as Fonster).k114Stega(n), n);
    await page.waitForTimeout(400);
  };
  return { rad, stega };
}

/** Rader i rutan som bara syns till en del. */
const halva = (page: Page, ruta: string, rader: string) => page.locator(ruta).evaluate((e, rader) => {
  const r = e.getBoundingClientRect(), topp = e.querySelector("thead")?.getBoundingClientRect().bottom ?? r.top;
  return [...e.querySelectorAll(rader)].map((x) => [x.getBoundingClientRect(), x.textContent] as const)
    .filter(([b]) => b.height && b.top < r.bottom - 2 && b.bottom > topp + 2 && (b.top < topp - 2 || b.bottom > r.bottom + 2)).map(([, t]) => t);
}, rader);
const RUTOR = [[".kontaktruta", "tbody tr"], [".lagesrader", ".lage"], [".larmrader", ".instr, .lugnt"]] as const;

test("förslaget kommer och går utan att panelerna byter plats", async ({ page }) => {
  test.setTimeout(240_000);
  await page.setViewportSize({ width: 1600, height: 960 });
  const fel = felPaSidan(page), { rad, stega } = await konvojen(page);
  const forslag = page.locator(".orderrad").getByRole("button", { name: "nej" }), o = page.locator(".oversikt");
  await rad.fill("periskop");
  await rad.press("Enter");
  for (let i = 0; i < 20 && !(await forslag.isVisible()); i++) await stega(15);
  await expect(forslag).toBeVisible();
  // strax över och under gränsen (STOR_HOJD_PX): läget är detsamma med förslaget och utan
  const lagen = async () => {
    const ut: boolean[] = [];
    for (const height of [860, 929, 930, 960]) {
      await page.setViewportSize({ width: 1600, height });
      await page.waitForTimeout(250);
      ut.push(await o.evaluate((e) => e.classList.contains("stor")));
    }
    return ut;
  };
  const med = await o.evaluate((e) => e.clientHeight);
  expect(await lagen()).toEqual([false, false, true, true]);
  await rad.fill("nej");
  await rad.press("Enter");
  await stega(1);
  await expect(forslag).toBeHidden();
  expect(await o.evaluate((e) => e.clientHeight)).toBeGreaterThan(med + 20);
  expect(await lagen()).toEqual([false, false, true, true]);
  expect(fel).toEqual([]);
});

test("många skador: all fara syns, resten räknas, och ingen rad är halv", async ({ page }) => {
  test.setTimeout(240_000);
  await page.setViewportSize({ width: 1600, height: 1000 });
  const fel = felPaSidan(page), { stega } = await konvojen(page);
  await page.evaluate(() => { const f = window as unknown as Fonster; f.__skador = true; f.__kontakter = 5; });
  await stega(1);
  for (const [width, height] of [[1600, 860], [1600, 930], [1600, 1000], [1280, 800], [1100, 700], [900, 700]] as const) {
    await page.setViewportSize({ width, height });
    await page.waitForTimeout(300);
    const namn = `${width} × ${height}`, syns = await page.locator(".larmrader").evaluate((e) => {
      const r = e.getBoundingClientRect();
      return [...e.querySelectorAll(".t-fara, .t-varning")].filter((x) => x.classList.contains("instr"))
        .map((x) => [x.classList.contains("t-fara"), x.getBoundingClientRect().bottom <= r.bottom + 2] as const);
    });
    expect(syns.filter(([fara]) => fara).length, namn).toBe(5);
    if (width > 900) expect(syns.filter(([fara, s]) => fara && !s), namn).toEqual([]);
    const dolda = syns.filter(([, s]) => !s).length;
    await expect(page.locator(".larmrubrik .rest"), namn).toHaveText(dolda ? `${dolda} till, rulla` : "");
    for (const [ruta, rader] of RUTOR) expect(await halva(page, ruta, rader), `${namn} ${ruta}`).toEqual([]);
  }
  expect(fel).toEqual([]);
});

test("kontakterna rullar i hela rader, och knapparna som fällts ut stannar när ytan krymper", async ({ page }) => {
  test.setTimeout(240_000);
  await page.setViewportSize({ width: 1280, height: 800 });
  const fel = felPaSidan(page), { stega } = await konvojen(page), ruta = page.locator(".kontaktruta");
  await page.evaluate(() => { (window as unknown as Fonster).__kontakter = 14; });
  await stega(1);
  await ruta.hover();
  await page.mouse.wheel(0, 35);
  await expect.poll(() => ruta.evaluate((e) => e.scrollTop)).toBeGreaterThan(0);
  await page.waitForTimeout(300);
  const topp = await ruta.evaluate((e) => e.scrollTop);
  expect(await halva(page, ...RUTOR[0])).toEqual([]);
  await stega(1);
  expect(await ruta.evaluate((e) => e.scrollTop)).toBe(topp);        // sändningen rullar inte tillbaka
  expect(await halva(page, ...RUTOR[0])).toEqual([]);
  await page.setViewportSize({ width: 900, height: 700 });
  const sist = page.locator(".kontaktruta tbody tr:not(.utfalld)").last();
  await sist.scrollIntoViewIfNeeded();
  await page.waitForTimeout(300);
  await sist.click({ position: { x: 20, y: 8 } });
  const knapp = page.locator("tr.utfalld").getByRole("button", { name: "Lösning" });
  await expect(knapp).toBeInViewport({ ratio: 0.9 });
  await page.evaluate(() => { (window as unknown as Fonster).__skador = true; });
  await stega(1);
  await expect(page.locator(".ovtavla.platt")).toBeVisible();
  await expect(knapp).toBeInViewport({ ratio: 0.9 });
  expect(fel).toEqual([]);
});

test("klassningen ligger aldrig på vattenfallets spår, också i ett lågt fönster", async ({ page }) => {
  await page.setViewportSize({ width: 1024, height: 768 });
  const { stega } = await konvojen(page);
  await stega(60);
  const fall = page.locator(".oversikt [data-panel=VATTENFALL]");
  await expect(fall.locator("td.klass").first()).toBeVisible();
  for (const [width, height, syns] of [[1024, 768, true], [1024, 700, false], [1024, 640, false], [1280, 640, false], [1280, 720, true]] as const) {
    await page.setViewportSize({ width, height });
    await page.waitForTimeout(300);
    // en ensam kontakt med lång klassning: är de flera tar vattenfallet själv bort raderna när de inte ryms
    const m = await fall.evaluate((e) => {
      const b = (x: Element) => x.getBoundingClientRect();
      e.querySelector(".sonarrader")!.innerHTML = `<tr><td class="namn">S-1</td><td class="klass">ytfartyg, en skruv, trolig jagare av en okänd klass, amerikansk, i en grupp på tre fartyg (god)</td></tr>`;
      const rad = b(e.querySelector("td.klass")!);
      return { spar: b(e.querySelector(".sonarskarm svg")!).bottom, rad: rad.height ? rad.top : null };
    });
    expect(m.rad !== null, `raden vid ${width}×${height}`).toBe(syns);
    if (m.rad !== null) expect(m.spar, `${width}×${height}`).toBeLessThanOrEqual(m.rad + 1);
  }
});

test("instrumentbandets avläsningar ryms i breda fönster, på båda språken", async ({ page }) => {
  let ned = false;
  await fejkvarld(page, (v) => Object.assign(v["status"].f, { captain_at: "central", pitch: ned ? 13.2 : -13.2, depth: 100, ordered_depth: 200, propulsion: "electric",
    changing: { __t: ["course", "depth", "speed"] }, plane_load: 0.35 }), false);
  for (const sprak of ["sv", "en"]) for (const width of [1440, 1600, 1920]) for (ned of [false, true]) {
    await page.setViewportSize({ width, height: 1000 });
    await page.goto(`/?sprak=${sprak}&server=${encodeURIComponent(FEJK)}&omrade=norska`);
    const a = page.locator(".instrumentband.stor .bandmatare .avlasning");
    await expect(a).toHaveCount(11);
    await expect(a.nth(6)).toContainText(sprak === "sv" ? (ned ? "13,2° förlig" : "13,2° akterlig") : ned ? "13.2° bow down" : "13.2° stern down");
    // telegrafens namn kortas med … i sin egen ruta, så att avläsningen aldrig blir för bred: namnen prövas också
    expect(await a.evaluateAll((l) => l.filter((e) => [e, e.querySelector(".namn")!].some((x) => x.scrollWidth > x.clientWidth + 1 && x.clientWidth > 0))
      .map((e) => e.textContent)), `${sprak} ${width}`).toEqual([]);
  }
});
