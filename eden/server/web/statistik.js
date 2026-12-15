// Statistik: kleine Verlaufsdiagramme (SVG) mit gemeinsamer Zeitachse.
// Regeln: eine y-Achse je Diagramm (nie zwei Skalen), Reihenfarben in fester Reihenfolge,
// Text nie in Reihenfarbe, dünne Hilfslinien, Fadenkreuz über alle Diagramme, Tabellenansicht.

const NS = "http://www.w3.org/2000/svg";
// Kategorische Farben für dunklen Hintergrund – geprüft (Farbsehschwäche, Kontrast) gegen #1f1811
const FARBEN = ["#338ced", "#e76624", "#00a888"];
const TAG = 24, TAGE_JAHR = 360, TAGE_ZEIT = 90;
const JAHRESZEITEN = ["Frühling", "Sommer", "Herbst", "Winter"];
const ZAHL = new Intl.NumberFormat("de-DE", { maximumFractionDigits: 0 });

export const DIAGRAMME = [
  { titel: "Bevölkerung", reihen: [["lebend", "lebend"], ["verstorben", "verstorben"]], ganz: true },
  { titel: "Nahrung im Lager", einheit: "Portionen", reihen: [["nahrung", "Nahrung"]] },
  { titel: "Holz und Stein im Lager", reihen: [["holz", "Holz"], ["stein", "Stein"]] },
  { titel: "Zustand im Schnitt (0–100)", max: 100, reihen: [["gesundheit", "Gesundheit"], ["saettigung", "Sättigung"], ["durst", "Durst"]] },
  { titel: "Kranke", reihen: [["kranke", "Kranke"]], ganz: true },
  // Zusammenleben (ab Phase 6.4): Meinungen −1…1 auf 0–100 umgerechnet (50 = neutral)
  { titel: "Zusammenleben (0–100, 50 = neutral)", max: 100, reihen: [["stimmung", "Zuneigung"], ["vertrauen100", "Vertrauen"], ["ungleichheit100", "Ungleichheit der Habe"]] },
  { titel: "Eigene Habe aller Bewohner", reihen: [["habe_nahrung", "Nahrung"], ["habe_holz", "Holz"], ["habe_stein", "Stein"]] },
  { titel: "Dorfregeln und Gruppen", reihen: [["regeln", "Regeln"], ["gruppen", "Gruppen"]], ganz: true },
  // Generationen (ab Phase 8)
  { titel: "Familien", reihen: [["paare", "Paare"], ["kinder", "Kinder unter 14"], ["schwangere", "Schwangere"]], ganz: true },
  { titel: "Alter und Können", reihen: [["alter_schnitt", "Alter im Schnitt"], ["koennen100", "Können im Schnitt (0–100)"]] },
];

// Abgeleitete Reihen (aus den gespeicherten Messwerten)
export function ableiten(p) {
  if (p.zuneigung !== undefined) p.stimmung = Math.round((p.zuneigung + 1) * 50);
  if (p.vertrauen !== undefined) p.vertrauen100 = Math.round((p.vertrauen + 1) * 50);
  if (p.ungleichheit !== undefined) p.ungleichheit100 = Math.round(p.ungleichheit * 100);
  if (p.koennen !== undefined) p.koennen100 = Math.round(p.koennen * 100);
  return p;
}

export function zeitText(tick, lang = true) {
  const tag = Math.floor(tick / TAG), jahr = Math.floor(tag / TAGE_JAHR) + 1, imJahr = (tag % TAGE_JAHR) + 1;
  const zeit = JAHRESZEITEN[Math.floor((imJahr - 1) / TAGE_ZEIT)];
  return lang ? `Tag ${imJahr} · ${zeit} · Jahr ${jahr}` : `T${imJahr} J${jahr}`;
}

function element(name, attribute = {}, eltern = null) {
  const e = document.createElementNS(NS, name);
  for (const [k, v] of Object.entries(attribute)) e.setAttribute(k, v);
  if (eltern) eltern.append(e);
  return e;
}

function schoeneSchritte(max, anzahl = 3) { // runde Achsenwerte: 0, 500, 1000 …
  if (max <= 0) return [0, 1];
  const roh = max / anzahl, groesse = 10 ** Math.floor(Math.log10(roh));
  const schritt = [1, 2, 2.5, 5, 10].map((f) => f * groesse).find((s) => s >= roh);
  const werte = [];
  for (let v = 0; v <= max + schritt * 0.001; v += schritt) werte.push(v);
  if (werte[werte.length - 1] < max) werte.push(werte[werte.length - 1] + schritt);
  return werte;
}

function zeitSchritte(von, bis) { // Ticks auf der Zeitachse, 3–6 Stück
  const tage = (bis - von) / TAG;
  const kandidaten = [1, 2, 5, 10, 30, TAGE_ZEIT, TAGE_JAHR, 2 * TAGE_JAHR, 5 * TAGE_JAHR];
  const schritt = (kandidaten.find((k) => tage / k <= 5) ?? 10 * TAGE_JAHR) * TAG;
  const werte = [];
  for (let t = Math.ceil(von / schritt) * schritt; t <= bis; t += schritt) werte.push(t);
  return { werte, schritt };
}

function achsenText(tick, schritt) {
  const tag = Math.floor(tick / TAG), jahr = Math.floor(tag / TAGE_JAHR) + 1, imJahr = (tag % TAGE_JAHR) + 1;
  if (schritt >= TAGE_JAHR * TAG) return `Jahr ${jahr}`;
  if (schritt >= TAGE_ZEIT * TAG) return `${JAHRESZEITEN[Math.floor((imJahr - 1) / TAGE_ZEIT)].slice(0, 3)}. J${jahr}`;
  return `Tag ${imJahr}`;
}

export class Statistik {
  constructor(behaelter) {
    this.behaelter = behaelter;
    this.punkte = [];
    this.eingriffe = [];
    this.diagramme = DIAGRAMME.map((d) => this.baueDiagramm(d));
    this.tabelle = document.createElement("div");
    this.tabelle.className = "statistik-tabelle";
    this.tabelle.hidden = true;
    behaelter.append(this.tabelle);
    new ResizeObserver(() => this.zeichne()).observe(behaelter);
  }

  baueDiagramm(def) {
    const kasten = document.createElement("figure");
    kasten.className = "diagramm";
    const kopf = document.createElement("figcaption");
    const titel = document.createElement("span");
    titel.className = "diagramm-titel";
    titel.textContent = def.titel;
    kopf.append(titel);
    if (def.reihen.length > 1) { // Legende ab zwei Reihen: Linienstück + Name in Textfarbe
      const legende = document.createElement("span");
      legende.className = "legende";
      def.reihen.forEach(([, name], i) => {
        const eintrag = document.createElement("span");
        const strich = document.createElement("i");
        strich.style.background = FARBEN[i];
        eintrag.append(strich, document.createTextNode(name));
        legende.append(eintrag);
      });
      kopf.append(legende);
    }
    const svg = element("svg", { role: "img", "aria-label": def.titel });
    const tip = document.createElement("div");
    tip.className = "diagramm-tip";
    tip.hidden = true;
    kasten.append(kopf, svg, tip);
    this.behaelter.append(kasten);
    const d = { def, kasten, svg, tip };
    svg.addEventListener("pointermove", (e) => this.zeige(e, d));
    svg.addEventListener("pointerleave", () => this.zeige(null));
    return d;
  }

  setze(punkte, eingriffe) {
    this.punkte = punkte.map(ableiten);
    this.eingriffe = eingriffe;
    this.zeichne();
    if (!this.tabelle.hidden) this.zeichneTabelle();
  }

  tabelleUmschalten() {
    this.tabelle.hidden = !this.tabelle.hidden;
    for (const d of this.diagramme) d.kasten.hidden = !this.tabelle.hidden;
    if (!this.tabelle.hidden) this.zeichneTabelle();
    return !this.tabelle.hidden;
  }

  // --- Zeichnen ------------------------------------------------------------------------

  zeichne() {
    if (!this.tabelle.hidden) return;
    const breite = Math.max(160, this.behaelter.clientWidth);
    for (const d of this.diagramme) this.zeichneDiagramm(d, breite);
  }

  geometrie(breite, hoehe) {
    const rand = { links: 38, rechts: 8, oben: 6, unten: 18 };
    const von = this.punkte[0]?.tick ?? 0, bis = Math.max(von + TAG, this.punkte.at(-1)?.tick ?? TAG);
    const innen = { b: breite - rand.links - rand.rechts, h: hoehe - rand.oben - rand.unten };
    const x = (t) => rand.links + ((t - von) / (bis - von)) * innen.b;
    return { rand, von, bis, innen, x };
  }

  zeichneDiagramm(d, breite) {
    const hoehe = 104, svg = d.svg;
    svg.setAttribute("viewBox", `0 0 ${breite} ${hoehe}`);
    svg.setAttribute("width", breite);
    svg.setAttribute("height", hoehe);
    svg.replaceChildren();
    const { rand, von, bis, innen, x } = this.geometrie(breite, hoehe);
    const max = d.def.max ?? Math.max(1, ...this.punkte.flatMap((p) => d.def.reihen.map(([f]) => p[f] ?? 0)));
    const yWerte = schoeneSchritte(max, d.def.ganz && max < 4 ? Math.max(1, max) : 3);
    const yMax = yWerte.at(-1);
    const y = (v) => rand.oben + innen.h - (v / yMax) * innen.h;
    d.skala = { x, y, rand, innen };

    // Winter als zartes Band (Zeitzusammenhang)
    const ersterWinter = Math.floor(von / (TAGE_JAHR * TAG)) * TAGE_JAHR * TAG + 3 * TAGE_ZEIT * TAG;
    for (let w = ersterWinter; w < bis; w += TAGE_JAHR * TAG) {
      const a = Math.max(von, w), b = Math.min(bis, w + TAGE_ZEIT * TAG);
      if (b > a) element("rect", { x: x(a), y: rand.oben, width: x(b) - x(a), height: innen.h, class: "winter" }, svg);
    }
    // Hilfslinien und Achsentexte (Textfarbe, nicht Reihenfarbe)
    for (const v of yWerte) {
      element("line", { x1: rand.links, x2: breite - rand.rechts, y1: y(v), y2: y(v), class: "gitter" }, svg);
      const t = element("text", { x: rand.links - 5, y: y(v) + 3.5, class: "achse", "text-anchor": "end" }, svg);
      t.textContent = v >= 10000 ? `${ZAHL.format(v / 1000)}k` : ZAHL.format(v);
    }
    const { werte: xWerte, schritt } = zeitSchritte(von, bis);
    for (const t of xWerte) {
      const text = element("text", { x: x(t), y: hoehe - 4, class: "achse", "text-anchor": "middle" }, svg);
      text.textContent = achsenText(t, schritt);
    }
    // Eingriffe als Markierung
    for (const e of this.eingriffe) {
      if (e.tick < von || e.tick > bis) continue;
      const linie = element("line", { x1: x(e.tick), x2: x(e.tick), y1: rand.oben, y2: rand.oben + innen.h, class: "eingriff-linie" }, svg);
      const titel = element("title", {}, linie);
      titel.textContent = `${e.zeit}: ${e.text}`;
    }
    // Linien (2 px), feste Farbreihenfolge
    if (this.punkte.length) {
      d.def.reihen.forEach(([feld], i) => {
        // Ganzzahlige Reihen (Personen) als Treppe – keine Zwischenwerte vortäuschen;
        // Tage ohne Wert (ältere Welten kannten die Reihe noch nicht) werden ausgelassen
        const punkte = this.punkte.filter((p) => p[feld] !== undefined);
        if (!punkte.length) return;
        const pfad = punkte.map((p, j) => {
          const px = x(p.tick).toFixed(1), py = y(p[feld] ?? 0).toFixed(1);
          if (!j) return `M${px},${py}`;
          return d.def.ganz ? `H${px}V${py}` : `L${px},${py}`;
        }).join("");
        element("path", { d: pfad, class: "reihe", stroke: FARBEN[i] }, svg);
      });
    }
    d.fadenkreuz = element("line", { y1: rand.oben, y2: rand.oben + innen.h, class: "fadenkreuz", visibility: "hidden" }, svg);
    d.punktmarken = d.def.reihen.map((_, i) => element("circle", { r: 4, fill: FARBEN[i], class: "marke", visibility: "hidden" }, svg));
  }

  // --- Fadenkreuz und Tooltip ---------------------------------------------------------

  zeige(ereignis, quelle) {
    if (!ereignis || !this.punkte.length) {
      for (const d of this.diagramme) {
        d.tip.hidden = true;
        d.fadenkreuz?.setAttribute("visibility", "hidden");
        d.punktmarken?.forEach((m) => m.setAttribute("visibility", "hidden"));
      }
      return;
    }
    const rahmen = quelle.svg.getBoundingClientRect();
    const px = ereignis.clientX - rahmen.left;
    const { x } = quelle.skala;
    // nächster Messpunkt zur Mausposition
    let bester = this.punkte[0], abstand = Infinity;
    for (const p of this.punkte) {
      const a = Math.abs(x(p.tick) - px);
      if (a < abstand) { abstand = a; bester = p; }
    }
    for (const d of this.diagramme) {
      const sx = d.skala.x(bester.tick);
      d.fadenkreuz.setAttribute("x1", sx); d.fadenkreuz.setAttribute("x2", sx);
      d.fadenkreuz.setAttribute("visibility", "visible");
      d.def.reihen.forEach(([feld], i) => {
        const m = d.punktmarken[i];
        m.setAttribute("cx", sx); m.setAttribute("cy", d.skala.y(bester[feld] ?? 0));
        m.setAttribute("visibility", "visible");
      });
      d.tip.hidden = d !== quelle;
    }
    // Ein Tooltip im berührten Diagramm: Wert zuerst (kräftig), Name dahinter, Linienstück als Schlüssel
    const tip = quelle.tip;
    tip.replaceChildren();
    const kopf = document.createElement("div");
    kopf.className = "tip-zeit";
    kopf.textContent = zeitText(bester.tick);
    tip.append(kopf);
    quelle.def.reihen.forEach(([feld, name], i) => {
      const zeile = document.createElement("div");
      const strich = document.createElement("i");
      strich.style.background = FARBEN[i];
      const wert = document.createElement("b");
      wert.textContent = ZAHL.format(bester[feld] ?? 0);
      zeile.append(strich, wert, document.createTextNode(` ${name}`));
      tip.append(zeile);
    });
    const links = Math.min(px + 12, rahmen.width - 150);
    tip.style.left = `${Math.max(0, links)}px`;
  }

  // --- Tabellenansicht ----------------------------------------------------------------

  zeichneTabelle() {
    const spalten = [["Zeit", null], ...DIAGRAMME.flatMap((d) => d.reihen)];
    const tabelle = document.createElement("table");
    const kopf = tabelle.createTHead().insertRow();
    for (const [, name] of spalten) {
      const th = document.createElement("th");
      th.textContent = name ?? "Zeit";
      kopf.append(th);
    }
    const koerper = tabelle.createTBody();
    for (const p of [...this.punkte].reverse()) {
      const zeile = koerper.insertRow();
      zeile.insertCell().textContent = zeitText(p.tick, false);
      for (const [feld] of spalten.slice(1)) zeile.insertCell().textContent = ZAHL.format(p[feld] ?? 0);
    }
    this.tabelle.replaceChildren(tabelle);
  }
}
