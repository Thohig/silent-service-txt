// Översiktens paneler och vyernas ord i klienten (Ö5, kaptenens beslut 2026-12-20: översikten är centralen, panelerna
// förstoras med Tab). Texterna ersätter terminalens (ord.json befal.vyer, handbok.vyer och tangenterna), som verkstaden
// i ui/ behåller. Bara text och namn: modulen importerar inga vyer.

/** Panelernas rubriker i den förstorade panelen. */
export const PANELRUBRIK: Record<string, string> = { instrument: "INSTRUMENTEN", "sjökort": "SJÖKORT", sonar: "SONAR",
  "ubåt": "UBÅTEN" };

/** Översiktens panel (data-panel) → den panel ett klick förstorar. Kontakterna och lägesraderna förstorar inget. */
export const KLICKPANEL: Record<string, string> = { INSTRUMENTEN: "instrument", "SJÖKORT": "sjökort", VATTENFALL: "sonar",
  DJUP: "ubåt", SYSTEM: "ubåt" };

/** Klientens egna ord utöver ui/views.py (ord.json vyer): instrumenten finns bara här, och verkstadens hytt är
 *  avdelningarna (R1). Orden central,
 *  centralen och centralposten är översikten (ord.json ger dem namnet central). */
export const PANELORD: Record<string, string> = { instrument: "instrument", instrumenten: "instrument",
  instrumentet: "instrument", "mätarna": "instrument", "mätartavlan": "instrument",
  avdelningarna: "avdelningarna", avdelningen: "avdelningarna", hytt: "avdelningarna", hytten: "avdelningarna",
  kajuta: "avdelningarna", kajutan: "avdelningarna" };

/** Raden i loggen när kaptenen tar befälet och hjälpen om vyerna (ersätter ord.json befal.vyer, terminalens). */
export const VYRAD = "Översikten är centralen: instrumenten, sjökortet, sonar och ubåten. Tab förstorar panelerna i tur "
  + "och ordning (också ett klick eller ordet: instrument, sjökort, sonar, ubåt), Esc tillbaka. Ni kan gå i båten: med tom "
  + "orderrad ← → till nästa avdelning, ↑ till tornet (utsikten), ↓ eller Esc till centralen; också gå radiohytten, gå 4 eller "
  + "ett klick på båten överst. I världen öppnar världskartan kartan över haven och våra andra båtar. Pilarna ↑ ↓ hämtar tidigare order när raden har text.";

/** Handbokens rader om vyerna och tangenterna (ersätter ord.json handbok.vyer och tangenterna Tab och Esc). */
export const HANDBOK_VYER: [string, string] = ["Vyer", "central (översikten) · instrument · sjökort · sonar · ubåt · "
  + "utsikt (tornet) · avdelningarna (hytt) · världskartan (i världen) · logg (loggboken) · telegram"];
export const HANDBOK_TANGENTER: Record<string, string> = {
  Tab: "förstora nästa panel i översikten (instrumenten, sjökortet, sonar, ubåten)",
  Esc: "till centralen, översikten (från loggboken till vyn under den)",
  "← → ↑ ↓": "gå i båten med tom orderrad: en avdelning förut eller akterut, upp till tornet, ned till centralen. Med text "
    + "i raden (ett mellanslag räcker) hämtar ↑ ↓ tidigare order",
  PageUp: "bläddra bakåt i loggen (PageDown framåt); ordet logg öppnar loggboken, telegram bara remsorna",
};

/** Raden i loggen om loggboken när kaptenen tar befälet (Ö6; ersätter ord.json befal.loggbok, terminalens lager). */
export const LOGGRAD = "Loggboken öppnas med logg (telegram: bara remsorna) i vilken vy som helst; PageUp och PageDown "
  + "bläddrar, Esc tillbaka till vyn.";
