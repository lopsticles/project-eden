// PROJECT EDEN – Kommandozentrale im Browser.
// Holt die Karte einmal über die API und bekommt danach alles live über /api/live.

import { Karte } from "./karte.js";
import { zeigeAktivitaeten, zeigeVergleich } from "./dorf.js";
import { Statistik, zeitText } from "./statistik.js";

const $ = (id) => document.getElementById(id);
const karte = new Karte($("karte"));
const BEDARF = { saettigung: "Sättigung", durst: "Durst", energie: "Energie", gesundheit: "Gesundheit" };
const ZUEGE = { offenheit: "Offenheit", vertraeglichkeit: "Verträglichkeit", fleiss: "Fleiß", risikofreude: "Risikofreude" };
const TAETIGKEIT = {
  frei: "hat frei", unterwegs: "unterwegs", trinken: "trinkt", essen: "isst", schlafen: "schläft",
  ruhen: "ruht", verweilen: "verweilt", umherstreifen: "streift umher", "säen": "sät", ernten: "erntet", holzen: "holzt", sammeln: "sammelt",
  steine: "bricht Steine", reden: "redet", besuchen: "besucht jemanden", tauschen: "will tauschen", versammlung: "auf der Versammlung", bauen: "baut", werkzeug: "macht Werkzeug", einbrechen: "bricht ein", spielen: "spielt", musizieren: "singt", tanzen: "tanzt", am_feuer: "sitzt am Feuer", feiern: "feiert", handwerk: "bastelt", tot: "–",
};
// Filter fürs Protokoll: Name → Ereignisarten (leer = alle)
const KATEGORIEN = {
  Alle: [],
  "Leben & Tod": ["tod", "geburtstag", "geburt"],
  Familie: ["partnerschaft", "schwanger", "geburt"],
  "Gespräche & Meinungen": ["gespraech", "meinung"],
  Ziele: ["ziel"],
  Austausch: ["nehmen", "ablegen", "geben", "tausch", "heimlich", "aufbewahren"],
  Gemeinschaft: ["versammlung", "regel", "amt", "begegnung", "einzug", "wettspiel"],
  "Feuer & Feste": ["geschichte", "fest"],
  "Entdecken & Schenken": ["entdeckung", "handwerk", "geschenk"],
  Gesundheit: ["krankheit", "unfall", "beduerfnis"],
  Bauen: ["bau", "einbruch", "werkzeug"],
  Wirtschaft: ["feld", "ernte", "vorrat"],
  Eingriffe: ["eingriff", "lage"],
  Kalender: ["jahreszeit", "neues_jahr", "welt_erschaffen"],
};
const ZAHL = new Intl.NumberFormat("de-DE", { maximumFractionDigits: 0 });
const ARBEIT = { "säen": "säen", ernten: "ernten", holzen: "Holz schlagen", sammeln: "sammeln", steine: "Steine brechen", keine: "nicht arbeiten",
  gehen: "zu einem Ort gehen", aufsuchen: "jemanden aufsuchen", umherstreifen: "umherstreifen", ausruhen: "ausruhen", nichts: "frei sein",
  bauen: "bauen", werkzeug: "Werkzeug herstellen", handwerk: "Handwerk" };
const ZWECK = { tagesplan: "Tagespläne", gespraech: "Gespräche", rueckblick: "Rückblicke", anlass: "Anlässe", tausch: "Tauschangebote", versammlung: "Versammlungen", erzaehlen: "Erzählen", fest: "Feste", test: "Tests" };
const KEINE_KI = "regeln";
// Dollar: kleine Beträge mit mehr Stellen (0,0051 $), große mit zwei
const dollar = (w) => `${(w ?? 0).toLocaleString("de-DE", { minimumFractionDigits: w >= 1 ? 2 : 4, maximumFractionDigits: w >= 1 ? 2 : 4 })} $`;
const vorzeichen = (w) => `${w > 0 ? "+" : w < 0 ? "−" : "±"}${Math.abs(w).toFixed(2).replace(".", ",")}`;
// Tempo: ab 0,5 als „N×“ (Stunden je Sekunde), darunter als „1 Tag je …“
function tempoText(t) {
  if (t === 0) return "maximal";
  if (t >= 0.5) return `${t}×`;
  const sekunden = Math.round(24 / t);
  return sekunden >= 3600 ? `1 Tag/${+(sekunden / 3600).toFixed(1)} Std.` : `1 Tag/${Math.round(sekunden / 60)} Min.`;
}
const SEITE = 50; // Ereignisse pro Nachladen
const MAX_EREIGNISSE = 1000;

let letzterTakt = null;
let orteNachId = new Map();
let kategorie = "Alle";
let aeltesteId = null; // für „Ältere laden“
let profilDaten = null; // zuletzt geladenes Profil (Persönlichkeit, Erlebnisse …)
let profilGezeigt = null; // welches Profil-Objekt schon gezeichnet ist (spart Arbeit je Takt)

const escape = (t) => String(t).replace(/[&<>"]/g, (z) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[z]);
const balkenFarbe = (w) => (w > 60 ? "var(--gut)" : w > 25 ? "var(--mittel)" : "var(--schlecht)");
const balken = (name, wert, max = 100, text = Math.round(wert), farbe = balkenFarbe((wert / max) * 100)) => `
  <div class="bedarf"><div class="beschriftung"><span>${name}</span><span>${text}</span></div>
  <div class="balken"><div style="width:${(wert / max) * 100}%;background:${farbe}"></div></div></div>`;

// Richtung der letzten Änderung eines Werts: grün ▲ gestiegen, rot ▼ gesunken, sonst nichts
const pfeil = (r) => (r > 0 ? ' <span class="pfeil hoch" title="zuletzt gestiegen">▲</span>'
  : r < 0 ? ' <span class="pfeil runter" title="zuletzt gesunken">▼</span>' : ' <span class="pfeil"></span>');

// --- Obere Leiste --------------------------------------------------------------------------

function zeigeStatus(takt) {
  const s = takt.status;
  $("weltname").textContent = s.name;
  $("karten-status").textContent = s.pausiert ? "Pause" : "Live";
  zeigeAktivitaeten(takt.bewohner, (id) => waehleAus(id, true));
  $("datum").textContent = `Tag ${s.tag_im_jahr} · ${s.jahreszeit} · Jahr ${s.jahr}`;
  $("uhr").textContent = `${String(s.stunde).padStart(2, "0")}:00`;
  $("wetter").textContent = s.wetter ? s.wetter.art + " · " + s.wetter.grad + " °C" : "";
  $("tageszeit-symbol").textContent = s.stunde >= 21 || s.stunde < 6 ? "☾" : "☀";
  $("bevoelkerung").textContent = s.verstorben ? `${s.lebend} (${s.verstorben} †)` : s.lebend;
  for (const ware of ["nahrung", "holz", "stein"]) $(ware).textContent = ZAHL.format(takt.lager[ware] ?? 0);
  const tempo = tempoText(s.tempo);
  $("laufstatus").textContent = !s.pausiert ? `läuft · ${tempo}`
    : s.pause_grund ? `⚠ angehalten: Limit erreicht · ${tempo}` : `pausiert · ${tempo}`;
  $("laufstatus").title = s.pause_grund
    ? `Von selbst angehalten: ${s.pause_grund}\nLimit beheben, dann mit ▶ weiter.` : "";
  $("knopf-lauf").textContent = s.pausiert ? "▶" : "⏸";
  $("knopf-lauf").title = s.pausiert ? "Weiter (Leertaste)" : "Pause (Leertaste)";
  const stufe = tempoStufe(s);
  // Ohne Berechtigung bleiben die Knöpfe klickbar – dann wird nach dem Schlüssel gefragt.
  $("langsamer").disabled = stufe <= 0;
  $("schneller").disabled = stufe >= s.tempi.length - 1;
  for (const k of document.querySelectorAll(".eingriff")) {
    k.disabled = k.dataset.art === "regen" && !s.lage?.duerre;
  }
  const duerre = s.lage?.duerre;
  $("lage").hidden = !duerre;
  if (duerre) {
    const rest = Math.max(0, Math.round((duerre.bis - s.tick) / 24));
    $("lage").textContent = `☀ Dürre ${Math.round(duerre.staerke * 100)} % · noch ${rest} Tage`;
  }
}

// --- Bewohnerliste -------------------------------------------------------------------------

const SORTIERUNG = {
  name: (a, b) => a.name.localeCompare(b.name, "de"),
  alter: (a, b) => b.alter - a.alter,
  gesundheit: (a, b) => a.beduerfnisse.gesundheit - b.beduerfnisse.gesundheit,
  taetigkeit: (a, b) => a.taetigkeit.localeCompare(b.taetigkeit, "de"),
};

function zeigeListe() {
  if (!letzterTakt) return;
  const sortierung = SORTIERUNG[$("sortierung").value];
  const suche = $("suche").value.trim().toLocaleLowerCase("de");
  const liste = letzterTakt.bewohner.filter((b) => b.name.toLocaleLowerCase("de").includes(suche))
    .sort((a, b) => (b.lebendig - a.lebendig) || sortierung(a, b));
  $("liste-zahl").textContent = suche ? liste.length : letzterTakt.status.lebend;
  $("kein-treffer").hidden = liste.length > 0;
  const fokus = document.activeElement?.closest("#bewohnerliste li")?.dataset.id;
  $("bewohnerliste").innerHTML = liste.map((b) => `
    <li data-id="${b.id}" role="button" tabindex="0" class="${b.lebendig ? "" : "tot"}">
      <span class="punkt-farbe" aria-hidden="true" style="--farbe:${karte.farbeVon(b.id)}">${escape(b.name.slice(0, 1))}</span>
      <span>${escape(b.name)}${b.lebendig ? "" : " †"}
        <span class="unter">${b.alter} J. · ${escape(b.lebendig ? (TAETIGKEIT[b.taetigkeit] ?? b.taetigkeit) : b.zustand)}</span></span>
      <span class="mini">${b.lebendig ? `<div class="balken" title="Gesundheit ${Math.round(b.beduerfnisse.gesundheit)}"><div style="width:${b.beduerfnisse.gesundheit}%;background:${balkenFarbe(b.beduerfnisse.gesundheit)}"></div></div>` : ""}</span>
    </li>`).join("");
  if (fokus) $("bewohnerliste").querySelector(`li[data-id="${fokus}"]`)?.focus({ preventScroll: true });
}

$("suche").addEventListener("input", zeigeListe);
$("bewohnerliste").addEventListener("keydown", (e) => {
  if (e.key === "Enter" || e.key === " ") {
    e.stopPropagation();
    e.preventDefault();
    e.target.click();
  }
});
$("bewohnerliste").addEventListener("click", (e) => {
  const li = e.target.closest("li[data-id]");
  if (li) waehleAus(Number(li.dataset.id), true);
});
$("sortierung").addEventListener("change", zeigeListe);

// --- Profil --------------------------------------------------------------------------------

async function ladeProfil(id) {
  const antwort = await fetch(`api/bewohner/${id}?ereignisse=50`);
  if (!antwort.ok || karte.ausgewaehlt !== id) return;
  profilDaten = await antwort.json();
  zeigeProfil();
}

function zeigeProfil() {
  const id = karte.ausgewaehlt;
  $("liste-ansicht").hidden = id !== null;
  $("profil-ansicht").hidden = id === null;
  if (id === null) return zeigeListe();
  // Laufende Werte aus dem Live-Takt, feste Angaben aus dem geladenen Profil
  const b = letzterTakt?.bewohner.find((x) => x.id === id);
  if (!b) return;
  const p = profilDaten?.id === id ? profilDaten : null;
  $("profil-name").textContent = b.name + (b.lebendig ? "" : " †");
  $("profil-unterzeile").textContent = `${b.geschlecht === "w" ? "Bewohnerin" : "Bewohner"}, ${b.alter} Jahre`;
  $("profil-farbe").style.background = karte.farbeVon(b.id);
  const ziel = b.ziel && b.taetigkeit === "unterwegs" ? ` → ${orteNachId.get(b.ziel)?.name ?? ""}` : "";
  const bau = b.taetigkeit !== "unterwegs" && letzterTakt.bauten?.[b.ziel];
  const an = bau ? ` (${karte.imHaus(b) ? "in" : "an"}: ${bau.name})` : "";
  $("profil-taetigkeit").textContent = (TAETIGKEIT[b.taetigkeit] ?? b.taetigkeit) + ziel + an;
  $("profil-schlafplatz").textContent = letzterTakt.bauten?.[b.schlafplatz]?.name ?? "Lagerfeuer";
  $("profil-zustand").textContent = b.zustand;
  $("profil-habe").textContent = (Object.keys(b.habe ?? {}).length ? habeText(b.habe) : "nichts")
    + (b.schaetze?.length ? ` · Schätze: ${b.schaetze.join(", ")}` : "");
  $("profil-beduerfnisse").innerHTML = b.lebendig
    ? Object.entries(BEDARF).map(([k, name]) => balken(name, b.beduerfnisse[k])).join("") : "";
  $("profil-krankheit").textContent = !b.lebendig ? "–" : b.krankheit > 0 ? `Schwere ${Math.round(b.krankheit)}` : "keine";
  if (!p || p === profilGezeigt) return;
  profilGezeigt = p;
  $("profil-persoenlichkeit").innerHTML = Object.entries(ZUEGE)
    .map(([k, name]) => balken(name, p.persoenlichkeit[k], 1, p.persoenlichkeit[k].toFixed(2) + pfeil(p.richtung?.persoenlichkeit?.[k]), "var(--gold)")).join("");
  $("profil-konstitution").textContent = `${p.konstitution.toFixed(2)} ${p.konstitution >= 1.1 ? "(robust)" : p.konstitution <= 0.9 ? "(zart)" : ""}`;
  $("profil-geboren").textContent = p.geboren;
  $("profil-tod-zeile").hidden = !p.todeszeit;
  $("profil-tod").textContent = p.todeszeit ? `${p.todeszeit} – ${p.todesursache}` : "";
  $("profil-amt-zeile").hidden = !p.aemter?.length;
  $("profil-amt").textContent = (p.aemter ?? []).join(", ");
  $("profil-ansehen-zeile").hidden = !p.ansehen;
  $("profil-ansehen").textContent = p.ansehen
    ? `${p.ansehen.split(" – ")[0]} (${vorzeichen(p.ansehen_wert)})` : "";
  zeigeDenken(p);
  zeigeFamilie(p);
  fuelleListe($("profil-ereignisse"), [...p.ereignisse].reverse(), false);
}

function zeigeFamilie(p) {
  const f = p.familie;
  const leute = (liste) => liste.map((x) => `<a href="#" data-id="${x.id}">${escape(x.name)}</a>`
    + `<span class="leise"> (${x.alter}${x.lebendig ? "" : " †"})</span>`).join(", ");
  const zeilen = [];
  if (f.partner.length) zeilen.push(`<div class="zeile"><span class="leise">Partnerschaft</span> <span>${leute(f.partner)}</span></div>`);
  if (f.eltern.length) zeilen.push(`<div class="zeile"><span class="leise">Eltern</span> <span>${leute(f.eltern)}</span></div>`);
  if (f.kinder.length) zeilen.push(`<div class="zeile"><span class="leise">Kinder</span> <span>${leute(f.kinder)}</span></div>`);
  if (f.schwanger) zeilen.push(`<div class="zeile"><span class="leise">Schwanger</span> <span>${escape(f.schwanger)}</span></div>`);
  if (f.kinderwunsch !== null) zeilen.push(`<div class="zeile"><span class="leise">Kinderwunsch</span> <span>${f.kinderwunsch ? "ja" : "nein"}</span></div>`);
  $("profil-familie").innerHTML = zeilen.join("") || `<div class="leise">keine Familie im Dorf</div>`;
  $("profil-familie").querySelectorAll("a[data-id]").forEach((a) => a.addEventListener("click", (e) => {
    e.preventDefault();
    waehleAus(Number(a.dataset.id), true);
  }));
  const namen = p.fertigkeit_namen, werte = p.fertigkeiten;
  $("profil-fertigkeiten-bereich").hidden = !Object.keys(werte).length;
  $("profil-fertigkeiten").innerHTML = Object.entries(namen)
    .map(([k, name]) => balken(name, werte[k] ?? 0, 1, (werte[k] ?? 0).toFixed(2) + pfeil(p.richtung?.fertigkeiten?.[k]), "var(--gold)")).join("");
}

function zeigeDenken(p) {
  const zeilen = [];
  if (p.plan?.gedanke) zeilen.push(`<blockquote class="gedanke">„${escape(p.plan.gedanke)}“</blockquote>`);
  if (p.ziel_text) zeilen.push(`<div class="zeile"><span class="leise">Ziel</span> <span>${escape(p.ziel_text)}</span></div>`);
  if (p.plan) {
    if (p.plan.vorhaben) zeilen.push(`<div class="zeile"><span class="leise">Vorhaben</span> <span>${escape(p.plan.vorhaben)}</span></div>`);
    const tun = p.plan.tun ?? p.plan.arbeit;
    const heute = [tun ? (ARBEIT[tun] ?? escape(tun)) + (p.plan.wo ? ` (${escape(p.plan.wo)})` : "") : "arbeitet, wo es nötig ist"];
    if (p.plan.von != null && p.plan.bis != null) heute.push(`${p.plan.von}–${p.plan.bis} Uhr`);
    if (p.plan.ertrag === "behalten") heute.push("behält, was er erarbeitet");
    if (p.plan.austausch) heute.push(`${escape(p.plan.austausch)} <span class="leise">(${escape(p.plan.austausch_stand ?? "")})</span>`);
    if (p.plan.abgelehnt) heute.push(`<span class="leise">(${escape(p.plan.abgelehnt)})</span>`);
    if (p.plan.essen === "sparsam") heute.push("isst sparsam");
    if (p.plan.treffen) heute.push(`will ${escape(p.plan.treffen)} treffen${p.plan.getroffen ? " ✓" : ""}`);
    zeilen.push(`<div class="zeile"><span class="leise">Heute</span> <span>${heute.join(" · ")}</span></div>`);
  }
  if (p.rueckblicke.length) {
    const [neu, ...alt] = p.rueckblicke;
    zeilen.push(`<div class="rueckblick"><span class="leise">Rückblick ${escape(neu.zeit)}</span><br>${escape(neu.text)}</div>`);
    if (alt.length) zeilen.push(`<details class="rueckblick"><summary class="leise">frühere Rückblicke</summary>${alt
      .map((r) => `<p><span class="leise">${escape(r.zeit)}</span><br>${escape(r.text)}</p>`).join("")}</details>`);
  }
  if (p.beziehungen.length) {
    zeilen.push(`<div class="leise unterkopf">Meinungen über andere</div><ul class="beziehungen">${p.beziehungen.map((r) => `
      <li data-id="${r.id}" title="${escape(r.text)}">
        <span>${escape(r.name)}</span>
        <span class="werte"><span class="${r.zuneigung >= 0 ? "plus" : "minus"}" title="Zuneigung">♥ ${vorzeichen(r.zuneigung)}</span>
          <span class="${r.vertrauen >= 0 ? "plus" : "minus"}" title="Vertrauen">⚖ ${vorzeichen(r.vertrauen)}</span></span>
        ${r.notiz ? `<span class="notiz">${escape(r.notiz)}</span>` : ""}
      </li>`).join("")}</ul>`);
  }
  $("profil-denken").innerHTML = zeilen.join("");
  $("profil-denken-bereich").hidden = !zeilen.length;
  const ki = p.ki;
  $("profil-modell").textContent = ki.wirksam === KEINE_KI ? "feste Regeln" : ki.wirksam;
  $("profil-modell").title = ki.modell ? "eigens zugewiesen" : "Standardmodell der Welt";
  $("profil-ki-kosten").textContent = ki.anfragen ? `${ki.anfragen} Anfragen · ${dollar(ki.kosten)}` : "keine Anfragen";
  if (document.activeElement !== $("modell-eingabe")) $("modell-eingabe").value = ki.modell ?? "";
  $("modell-form").hidden = !p.lebendig;
}

$("profil-denken").addEventListener("click", (e) => {
  const li = e.target.closest("li[data-id]");
  if (li) waehleAus(Number(li.dataset.id), true);
});

$("modell-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const id = karte.ausgewaehlt;
  if (id === null) return;
  const antwort = await senden(`api/bewohner/${id}/modell`, { modell: $("modell-eingabe").value.trim() || null });
  $("modell-fehler").hidden = !!antwort?.ok;
  if (antwort?.ok) {
    $("modell-eingabe").blur();
    zeigeMeldung(`Modell übernommen – gilt ab der nächsten Anfrage.`);
    ladeProfil(id);
    ladeKi();
  } else if (antwort) {
    const fehler = await antwort.json().catch(() => ({}));
    $("modell-fehler").textContent = typeof fehler.detail === "string" ? fehler.detail : "Modell nicht möglich.";
  }
});

$("zurueck").addEventListener("click", () => waehleAus(null));

function waehleAus(id, zentrieren = false) {
  karte.ausgewaehlt = id;
  profilDaten = profilGezeigt = null;
  for (const feld of ["profil-persoenlichkeit", "profil-ereignisse", "profil-denken"]) $(feld).replaceChildren();
  $("modell-fehler").hidden = true;
  if (id !== null) {
    ladeProfil(id);
    if (zentrieren) karte.zentriereAuf(id);
  }
  zeigeProfil();
  if (id !== null) {
    document.querySelector(".links").scrollTop = 0;
    $("zurueck").focus({ preventScroll: true });
    if (matchMedia("(max-width: 900px)").matches) $("profil-ansicht").scrollIntoView({ block: "start" });
  }
  if ($("nur-auswahl").checked) ladeProtokoll();
}

// --- Ereignisprotokoll ---------------------------------------------------------------------

function passtZumFilter(e) {
  const arten = KATEGORIEN[kategorie];
  if (arten.length && !arten.includes(e.art)) return false;
  if ($("nur-auswahl").checked && karte.ausgewaehlt !== null && !e.beteiligte.includes(karte.ausgewaehlt)) return false;
  return true;
}

async function rueckblick() {
  const tage = $("zeitraum").value;
  $("szenen").replaceChildren();
  $("bilanz").textContent = "Lädt …";
  try {
    const r = await fetch("api/rueckblick?tage=" + tage);
    if (!r.ok) throw new Error();
    const d = await r.json();
    if ($("zeitraum").value !== tage) return;
    $("bilanz").textContent = "Seit " + d.seit + " · " + d.bilanz;
    $("szenen").replaceChildren(...d.szenen.map(e => eintragElement(e, true)));
    if (!d.szenen.length) $("szenen").textContent = "Noch keine besonderen Ereignisse.";
  } catch {
    $("bilanz").textContent = "Rückblick gerade nicht verfügbar.";
  }
}
$("rueckblick").ontoggle = () => { if ($("rueckblick").open) rueckblick(); };
$("zeitraum").onchange = rueckblick;
$("szenen").onclick = e => {
  const li = e.target.closest("li[data-bewohner]");
  if (li) waehleAus(Number(li.dataset.bewohner), true);
};

function eintragElement(e, klickbar) {
  const li = document.createElement("li");
  li.className = `art-${e.art}` + (klickbar && e.beteiligte.length ? " klickbar" : "");
  li.dataset.id = e.id;
  if (e.beteiligte.length) li.dataset.bewohner = e.beteiligte[0];
  const wann = document.createElement("span");
  wann.className = "wann";
  wann.textContent = e.zeit;
  li.append(wann, e.text);
  const beziehung = beziehungZeile(e);
  if (beziehung) li.append(beziehung);
  return li;
}

// Gespräch: wie es Zuneigung und Vertrauen je Richtung verschoben hat (nur was sich änderte)
function beziehungZeile(e) {
  const teile = (e.daten?.beziehung ?? []).flatMap((r) => {
    const werte = [["Zuneigung", r.zuneigung], ["Vertrauen", r.vertrauen]].filter(([, w]) => Math.abs(w) >= 0.005);
    if (!werte.length) return [];
    return [`${escape(r.von_name)} → ${escape(r.ueber_name)}: ` + werte.map(([name, w]) =>
      `<span class="${w > 0 ? "gut" : "schlecht"}">${name} ${vorzeichen(w)}</span>`).join(", ")];
  });
  if (!teile.length) return null;
  const div = document.createElement("div");
  div.className = "beziehung-aenderung";
  div.innerHTML = teile.join(" · ");
  return div;
}

function fuelleListe(ol, eintraege, klickbar = true) { // neueste zuerst übergeben
  ol.replaceChildren(...eintraege.map((e) => eintragElement(e, klickbar)));
  if (!eintraege.length) ol.innerHTML = '<li class="leer">Keine Ereignisse.</li>';
}

function protokollParameter() {
  const p = new URLSearchParams({ letzte: SEITE });
  for (const art of KATEGORIEN[kategorie]) p.append("art", art);
  if ($("nur-auswahl").checked && karte.ausgewaehlt !== null) p.set("bewohner", karte.ausgewaehlt);
  return p;
}

async function ladeProtokoll() {
  const liste = await fetch(`api/protokoll?${protokollParameter()}`).then((r) => r.json());
  fuelleListe($("ereignisse"), [...liste].reverse());
  aeltesteId = liste.length ? liste[0].id : null;
  $("aeltere").hidden = liste.length < SEITE;
}

async function ladeAeltere() {
  if (aeltesteId === null) return;
  const p = protokollParameter();
  p.set("vor_id", aeltesteId);
  const liste = await fetch(`api/protokoll?${p}`).then((r) => r.json());
  const ol = $("ereignisse");
  ol.querySelector(".leer")?.remove();
  for (const e of [...liste].reverse()) ol.append(eintragElement(e, true));
  if (liste.length) aeltesteId = liste[0].id;
  $("aeltere").hidden = liste.length < SEITE;
}

function neueEreignisse(liste) {
  const ol = $("ereignisse");
  const passend = liste.filter(passtZumFilter);
  if (passend.length) ol.querySelector(".leer")?.remove();
  for (const e of passend) ol.prepend(eintragElement(e, true));
  while (ol.children.length > MAX_EREIGNISSE) ol.lastChild.remove();
  // Erlebnisse des ausgewählten Bewohners aktuell halten
  if (karte.ausgewaehlt !== null && liste.some((e) => e.beteiligte.includes(karte.ausgewaehlt))) ladeProfil(karte.ausgewaehlt);
}

for (const k of Object.keys(KATEGORIEN)) $("filter").add(new Option(k === "Alle" ? "Alle Ereignisse" : k, k));
$("filter").addEventListener("change", () => {
  kategorie = $("filter").value;
  ladeProtokoll();
});
$("nur-auswahl").addEventListener("change", ladeProtokoll);
$("aeltere").addEventListener("click", ladeAeltere);
$("ereignisse").addEventListener("click", (e) => {
  const li = e.target.closest("li[data-bewohner]");
  if (li) waehleAus(Number(li.dataset.bewohner), true);
});

// --- Steuerung und Zugangsschlüssel -------------------------------------------------------

let rechte = { darf_steuern: false, schluessel_noetig: false };

function gespeicherterSchluessel() {
  try { return localStorage.getItem("eden-schluessel") ?? ""; } catch { return ""; }
}
function schluesselMerken(wert) {
  try { wert ? localStorage.setItem("eden-schluessel", wert) : localStorage.removeItem("eden-schluessel"); } catch { /* privat */ }
}

async function ladeRechte() {
  rechte = await fetch("api/rechte", { headers: { "X-Eden-Schluessel": gespeicherterSchluessel() } }).then((r) => r.json());
  $("schloss").textContent = rechte.darf_steuern ? "🔓" : "🔒";
  $("schloss").classList.toggle("offen", rechte.darf_steuern);
  $("schloss").title = rechte.darf_steuern
    ? (rechte.schluessel_noetig ? "Steuern freigeschaltet – klicken zum Abmelden" : "Steuern erlaubt")
    : "Nur Zuschauen – klicken, um mit Zugangsschlüssel freizuschalten";
  if (letzterTakt) zeigeStatus(letzterTakt);
}

function fragNachSchluessel(falsch = false) {
  return new Promise((fertig) => {
    const dialog = $("schluessel-dialog");
    $("schluessel-fehler").hidden = !falsch;
    $("schluessel-eingabe").value = "";
    dialog.onclose = () => fertig(dialog.returnValue === "ok" ? $("schluessel-eingabe").value.trim() : null);
    dialog.showModal();
  });
}

async function senden(pfad, daten) { // POST mit Schlüssel; fragt bei Bedarf danach
  for (let versuch = 0; versuch < 3; versuch++) {
    const antwort = await fetch(pfad, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Eden-Schluessel": gespeicherterSchluessel() },
      body: JSON.stringify(daten),
    });
    if (antwort.status !== 401) return antwort;
    const neu = await fragNachSchluessel(versuch > 0 || !!gespeicherterSchluessel());
    if (neu === null) return antwort;
    schluesselMerken(neu);
    await ladeRechte();
  }
  return null;
}

function tempoStufe(s) {
  const i = s.tempi.indexOf(s.tempo);
  return i >= 0 ? i : s.tempi.findIndex((t) => t === 0 || t > s.tempo);
}

async function steuere(daten) {
  const antwort = await senden("api/steuerung", daten);
  if (antwort?.ok) zeigeStatus({ ...letzterTakt, status: await antwort.json() });
}

$("knopf-lauf").addEventListener("click", () => steuere({ aktion: letzterTakt?.status.pausiert ? "weiter" : "pause" }));
for (const [knopf, richtung] of [["langsamer", -1], ["schneller", 1]]) {
  $(knopf).addEventListener("click", () => {
    const s = letzterTakt?.status;
    if (!s) return;
    const stufe = Math.min(s.tempi.length - 1, Math.max(0, tempoStufe(s) + richtung));
    steuere({ aktion: "tempo", tempo: s.tempi[stufe] });
  });
}
$("schloss").addEventListener("click", async () => {
  if (rechte.darf_steuern && rechte.schluessel_noetig && gespeicherterSchluessel()) {
    schluesselMerken(""); // abmelden
  } else if (!rechte.darf_steuern) {
    const neu = await fragNachSchluessel();
    if (neu !== null) schluesselMerken(neu);
  }
  await ladeRechte();
  if (!rechte.darf_steuern && gespeicherterSchluessel()) { schluesselMerken(""); fragNachSchluessel(true); }
});
// Leertaste = Pause/Weiter – auch wenn gerade ein anderer Knopf den Fokus hat (der Browser
// würde sonst diesen Knopf auslösen, z. B. „schneller“).
window.addEventListener("keydown", (e) => {
  if (e.code !== "Space" || e.repeat || e.target.closest("input, select, textarea, dialog, summary, #aktivitaeten, .karte-rahmen")) return;
  e.preventDefault();
  document.activeElement?.blur?.();
  $("knopf-lauf").click();
});

// --- God Mode: Eingriffe -------------------------------------------------------------------

const prozent = (w) => `${Math.round(w * 100)} %`;
const tage = (w) => `${w} Tage`;
const ANZEIGEFORMAT = { tage, staerke: prozent, anteil: prozent };
const regler = (name, beschriftung, min, max, schritt, wert) => `
  <label>${beschriftung} <output data-fuer="${name}">${ANZEIGEFORMAT[name](wert)}</output>
    <input type="range" name="${name}" min="${min}" max="${max}" step="${schritt}" value="${wert}">
  </label>`;
const menge = (name, beschriftung) => `<label>${beschriftung}<input type="number" name="${name}" value="0" step="50"></label>`;

const EINGRIFFE = {
  duerre: {
    titel: "Trockenheit",
    text: "Die Felder wachsen kaum noch, im Wald gibt es weniger zu sammeln, und die Hitze macht durstig. Die Dürre endet von selbst.",
    felder: () => regler("tage", "Dauer", 5, 180, 5, 60) + regler("staerke", "Stärke", 0.1, 1, 0.05, 0.7),
  },
  regen: { titel: "Regen", text: "Beendet die Dürre sofort.", felder: () => "" },
  seuche: {
    titel: "Krankheit",
    text: "Ein Teil des Dorfes erkrankt auf einen Schlag schwer. Gut Versorgte erholen sich, Hungernde nicht.",
    felder: () => regler("anteil", "Anteil der Erkrankten", 0.05, 1, 0.05, 0.5),
  },
  vorrat: {
    titel: "Neue Ressourcen",
    text: "Eine Lieferung ins Lager – oder mit Minus ein Verlust (Diebstahl, Feuer, Fäulnis).",
    felder: () => menge("nahrung", "Nahrung (Portionen)") + menge("holz", "Holz") + menge("stein", "Stein"),
  },
};

$("eingriff-felder").addEventListener("input", (e) => { // Reglerwerte live anzeigen
  if (e.target.type !== "range") return;
  const anzeige = $("eingriff-felder").querySelector(`output[data-fuer="${e.target.name}"]`);
  if (anzeige) anzeige.textContent = ANZEIGEFORMAT[e.target.name](Number(e.target.value));
});

let offenerEingriff = null;
for (const knopf of document.querySelectorAll(".eingriff")) {
  knopf.addEventListener("click", () => {
    const art = knopf.dataset.art, e = EINGRIFFE[art];
    offenerEingriff = art;
    $("eingriff-titel").textContent = e.titel;
    $("eingriff-text").textContent = e.text;
    $("eingriff-felder").innerHTML = e.felder();
    $("eingriff-fehler").hidden = true;
    $("eingriff-dialog").showModal();
  });
}

$("eingriff-form").addEventListener("submit", async (ereignis) => {
  if (ereignis.submitter?.value !== "ausfuehren") return; // Abbrechen schließt einfach
  ereignis.preventDefault();
  const daten = { art: offenerEingriff };
  for (const [name, wert] of new FormData($("eingriff-form"))) daten[name] = Number(wert);
  const antwort = await senden("api/eingriff", daten);
  if (antwort?.ok) {
    $("eingriff-dialog").close();
    zeigeMeldung((await antwort.json()).text);
  } else if (antwort) {
    const fehler = await antwort.json().catch(() => ({}));
    $("eingriff-fehler").textContent = typeof fehler.detail === "string" ? fehler.detail : "Eingriff nicht möglich.";
    $("eingriff-fehler").hidden = false;
  }
});

let meldungZeit = null;
function zeigeMeldung(text) {
  $("meldung").textContent = text;
  $("meldung").hidden = false;
  clearTimeout(meldungZeit);
  meldungZeit = setTimeout(() => { $("meldung").hidden = true; }, 5000);
}

// --- Reiter und Statistik -------------------------------------------------------------------

const statistik = new Statistik($("statistik"));
let statistikGeladen = 0; // Zeitpunkt (ms) des letzten Ladens
let statistikTag = -1; // Simulationstag beim letzten Laden

function zeigeReiter(name) {
  for (const r of ["ereignisse", "statistik", "gesellschaft", "ki"]) {
    $(`reiter-${r}`).setAttribute("aria-selected", String(r === name));
    $(`ansicht-${r}`).hidden = r !== name;
  }
  if (name === "statistik") ladeStatistik(true);
  if (name === "ki") ladeKi();
  if (name === "gesellschaft") ladeGesellschaft();
}
$("reiter-ereignisse").addEventListener("click", () => zeigeReiter("ereignisse"));
$("reiter-statistik").addEventListener("click", () => zeigeReiter("statistik"));
$("reiter-ki").addEventListener("click", () => zeigeReiter("ki"));
$("reiter-gesellschaft").addEventListener("click", () => zeigeReiter("gesellschaft"));
$("statistik-tabelle").addEventListener("click", () => {
  $("statistik-tabelle").textContent = statistik.tabelleUmschalten() ? "Diagramme" : "Tabelle";
});

async function ladeStatistik(sofort = false) {
  if ($("ansicht-statistik").hidden) return;
  const tag = Math.floor((letzterTakt?.status.tick ?? 0) / 24);
  // höchstens alle 2 s und nur, wenn ein neuer Tag begonnen hat (oder sofort beim Öffnen)
  if (!sofort && (tag === statistikTag || performance.now() - statistikGeladen < 2000)) return;
  statistikGeladen = performance.now();
  statistikTag = tag;
  const daten = await fetch("api/statistik").then((r) => r.json());
  statistik.setze(daten.punkte, daten.eingriffe);
  $("statistik-hinweis").textContent = daten.ausgeduennt
    ? `${daten.punkte.length} Punkte (ausgedünnt)` : `${daten.punkte.length} Tage`;
}

// --- KI: Kosten und Modelle ---------------------------------------------------------------

let kiGeladen = 0;

async function ladeKi() {
  kiGeladen = performance.now();
  const k = await fetch("api/ki").then((r) => r.json()).catch(() => null);
  if (!k) return;
  // Leiste: nur, wenn KI läuft oder schon Geld ausgegeben wurde
  $("ki-kosten").hidden = !k.aktiv && !k.gesamt.anfragen;
  $("ki-kosten").textContent = `💬 ${dollar(k.ausgegeben)}` + (k.je_echte_stunde != null ? ` · ≈ ${dollar(k.je_echte_stunde)}/Std.` : "");
  const vorschlaege = new Set([KEINE_KI, k.standard, ...Object.keys(k.modelle), ...k.anbieter.filter((a) => a === "test")]);
  $("modell-vorschlaege").innerHTML = [...vorschlaege].map((m) => `<option value="${escape(m)}">`).join("");
  if ($("ansicht-ki").hidden) return;
  // Eingabefelder nur nachführen, solange niemand darin tippt
  if (!$("budget-form").contains(document.activeElement)) {
    $("budget-gesamt").value = k.budget;
    $("budget-monat").value = k.budget_monat ?? "";
  }
  const anteil = k.budget ? Math.min(1, k.ausgegeben / k.budget) : 0;
  const zeile = (name, wert, titel = "") => `<div class="zeile" title="${escape(titel)}"><span class="leise">${name}</span> <span>${wert}</span></div>`;
  const jahr = k.je_simtag * 360;
  $("ki").innerHTML = `
    <h3>Budget</h3>
    ${balken(`${dollar(k.ausgegeben)} von ${dollar(k.budget)}`, anteil, 1, `noch ${dollar(k.verbleibend)}`, anteil > 0.9 ? "var(--schlecht)" : anteil > 0.6 ? "var(--mittel)" : "var(--gold)")}
    ${k.verbleibend <= 0 ? '<p class="fehler">Budget erschöpft – die Bewohner denken wieder nach Regeln.</p>' : ""}
    ${k.budget_monat ? (() => {
      const m = Math.min(1, k.ausgegeben_monat / k.budget_monat);
      return balken(`Monat ${escape(k.monat)}: ${dollar(k.ausgegeben_monat)} von ${dollar(k.budget_monat)}`, m, 1,
        `noch ${dollar(Math.max(0, k.budget_monat - k.ausgegeben_monat))}`, m > 0.9 ? "var(--schlecht)" : m > 0.6 ? "var(--mittel)" : "var(--gold)")
        + (m >= 1 ? '<p class="fehler">Monatslimit erreicht – bis zum Monatswechsel denken die Bewohner nach Regeln.</p>' : "");
    })() : ""}
    <h3>Kosten</h3>
    ${zeile("je Simulationstag", dollar(k.je_simtag), `Schnitt der letzten ${k.tage} Tage`)}
    ${zeile("je Simulationsjahr", `≈ ${dollar(jahr)}`, "Hochrechnung: 360 Tage")}
    ${zeile("je echter Stunde", k.je_echte_stunde != null ? `≈ ${dollar(k.je_echte_stunde)}` : "– (pausiert/maximal)", `beim Tempo ${tempoText(letzterTakt?.status.tempo ?? 0)}`)}
    ${zeile("letzte echte Stunde", `${dollar(k.letzte_echte_stunde.kosten)} · ${k.letzte_echte_stunde.anfragen} Anfragen`, "gemessen")}
    <h3>Anfragen</h3>
    ${zeile("insgesamt", `${ZAHL.format(k.gesamt.anfragen)}${k.gesamt.fehlgeschlagen ? ` (${k.gesamt.fehlgeschlagen} fehlgeschlagen)` : ""}`)}
    ${Object.entries(k.zwecke).map(([z, w]) => zeile(ZWECK[z] ?? z, `${ZAHL.format(w.anfragen)} · ${dollar(w.kosten)}`)).join("")}
    <h3>Modelle</h3>
    ${zeile("Standard", escape(k.standard === KEINE_KI ? "feste Regeln" : k.standard))}
    ${zeile("Rückfallmodell", k.rueckfall ? escape(k.rueckfall) : "keins",
      k.rueckfall ? `seit dem Start ${ZAHL.format(k.rueckfaelle)}-mal eingesprungen` : "fällt ein Modell aus, gelten Regeln")}
    ${Object.entries(k.modelle).map(([m, n]) => zeile(escape(m === KEINE_KI ? "feste Regeln" : m), `${n} Bewohner`)
      + `<p class="leise klein modell-namen">${escape((k.modell_bewohner?.[m] ?? []).join(", "))}</p>`).join("")}
    <p class="leise klein">Das Modell eines Bewohners lässt sich in seinem Profil ändern.</p>`;
}

$("ki-kosten").addEventListener("click", () => zeigeReiter("ki"));

$("budget-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const zahl = (id) => { const t = $(id).value.trim().replace(",", "."); return t === "" ? 0 : Number(t); };
  const daten = { budget_usd: zahl("budget-gesamt"), budget_monat_usd: zahl("budget-monat") };
  if (![daten.budget_usd, daten.budget_monat_usd].every((x) => Number.isFinite(x) && x >= 0)) {
    $("budget-fehler").textContent = "Bitte Beträge ab 0 eingeben (leer = kein Monatslimit).";
    $("budget-fehler").hidden = false;
    return;
  }
  const antwort = await senden("api/ki/budget", daten);
  $("budget-fehler").hidden = !!antwort?.ok;
  if (antwort?.ok) {
    document.activeElement?.blur();
    zeigeMeldung(`Budget übernommen: ${dollar(daten.budget_usd)} gesamt, ` +
      (daten.budget_monat_usd ? `${dollar(daten.budget_monat_usd)} je Monat.` : "ohne Monatslimit."));
    ladeKi();
  } else if (antwort) {
    const fehler = await antwort.json().catch(() => ({}));
    $("budget-fehler").textContent = typeof fehler.detail === "string" ? fehler.detail : "Budget nicht möglich.";
  }
});

// --- Gesellschaft: Regeln, Versammlungen, Beziehungsnetz, Ansehen und Habe -----------------

let gesellschaftGeladen = 0;
const WAREN = { nahrung: "Nahrung", holz: "Holz", stein: "Stein", werkzeug: "Werkzeug" };
const habeText = (h) => Object.entries(h ?? {}).map(([w, m]) => `${m.toLocaleString("de-DE", { maximumFractionDigits: m < 10 ? 1 : 0 })} ${WAREN[w] ?? w}`).join(", ") || "–";
const STAND = { angekuendigt: "angekündigt", laeuft: "läuft", beendet: "beendet", ausgefallen: "fiel aus", abgesagt: "abgesagt" };

function netzSvg(g) {
  // Bewohner im Kreis, Linien = Meinung beider Seiten im Schnitt (grün mögen, rot nicht mögen)
  const n = g.bewohner.length, r = 110, m = 130;
  const ordnung = [...g.bewohner].sort((a, b) => a.id - b.id);
  const pos = new Map(ordnung.map((b, i) => [b.id, [m + r * Math.cos((2 * Math.PI * i) / n - Math.PI / 2), m + r * Math.sin((2 * Math.PI * i) / n - Math.PI / 2)]]));
  const paare = new Map();
  for (const k of g.netz) {
    const schluessel = k.von < k.zu ? `${k.von}-${k.zu}` : `${k.zu}-${k.von}`;
    const p = paare.get(schluessel) ?? { a: Math.min(k.von, k.zu), b: Math.max(k.von, k.zu), summe: 0, anzahl: 0 };
    p.summe += k.zuneigung; p.anzahl += 1; paare.set(schluessel, p);
  }
  const linien = [...paare.values()].map((p) => ({ ...p, wert: p.summe / 2 })) // fehlende Seite zählt als neutral
    .filter((p) => Math.abs(p.wert) >= 0.1 && pos.has(p.a) && pos.has(p.b))
    .map((p) => {
      const [x1, y1] = pos.get(p.a), [x2, y2] = pos.get(p.b);
      const farbe = p.wert > 0 ? "var(--gut)" : "var(--schlecht)";
      return `<line x1="${x1.toFixed(1)}" y1="${y1.toFixed(1)}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}" stroke="${farbe}" stroke-opacity="${Math.min(1, 0.25 + Math.abs(p.wert)).toFixed(2)}" stroke-width="${(1 + 2.5 * Math.abs(p.wert)).toFixed(1)}"/>`;
    }).join("");
  const herzen = paarListe().filter(([a, b]) => pos.has(a.id) && pos.has(b.id)).map(([a, b]) => {
    const [x1, y1] = pos.get(a.id), [x2, y2] = pos.get(b.id);
    const linie = `x1="${x1.toFixed(1)}" y1="${y1.toFixed(1)}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}"`;
    return `<g><title>${escape(a.name)} und ${escape(b.name)}: Partnerschaft</title><line class="netz-paar-grund" ${linie}/><line class="netz-paar" ${linie}/></g>`;
  }).join("");
  const punkte = ordnung.map((b) => {
    const [x, y] = pos.get(b.id);
    const ax = x > m + 1 ? "start" : x < m - 1 ? "end" : "middle", dx = ax === "start" ? 8 : ax === "end" ? -8 : 0;
    return `<g class="netz-punkt" data-id="${b.id}"><circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="6" fill="${karte.farbeVon(b.id)}"/>
      <text x="${(x + dx).toFixed(1)}" y="${(y + (y > m ? 14 : -9)).toFixed(1)}" text-anchor="${ax}" class="netz-name">${escape(b.name)}</text><title>${escape(b.name)}: Ansehen ${vorzeichen(b.zuneigung)}</title></g>`;
  }).join("");
  return `<svg class="netz" viewBox="-40 -10 340 280" role="img" aria-label="Netz der Beziehungen">${linien}${herzen}${punkte}</svg>
    <p class="leise klein">Linie = was zwei voneinander halten (Schnitt beider Seiten): <span style="color:var(--gut)">mögen sich</span>, <span style="color:var(--schlecht)">mögen sich nicht</span>; dicker = stärker. <span class="paar-zeichen">- - -</span> Partnerschaft.</p>`;
}

function paarListe() {
  // Partnerschaften der Lebenden aus dem letzten Takt, jedes Paar einmal: [[a, b], …]
  const lebende = new Map((letzterTakt?.bewohner ?? []).filter((b) => b.lebendig).map((b) => [b.id, b]));
  const paare = [];
  for (const a of lebende.values()) for (const id of a.partner ?? []) {
    const b = lebende.get(id);
    if (b && a.id < b.id) paare.push([a, b]);
  }
  return paare.sort(([a1, b1], [a2, b2]) => a1.id - a2.id || b1.id - b2.id);
}

function paareHtml() {
  const paare = paarListe();
  const schwanger = (letzterTakt?.bewohner ?? []).filter((b) => b.lebendig && b.schwanger);
  const name = (b) => `<span class="link" data-id="${b.id}">${escape(b.name)}</span>`;
  return `<div class="zeile"><span class="leise">Paare</span> <span>${paare.length ? paare.map(([a, b]) => `<span class="paar">${name(a)} ♥ ${name(b)}</span>`).join("") : "keine"}</span></div>`
    + (schwanger.length ? `<div class="zeile"><span class="leise">Schwanger</span> <span>${schwanger.map(name).join(", ")}</span></div>` : "");
}

function gebaeudeHtml() {
  const bauten = Object.entries(letzterTakt?.bauten ?? {});
  if (!bauten.length) return '<p class="leise">Noch keine.</p>';
  const name = (id) => letzterTakt.bewohner.find((b) => b.id === id)?.name ?? "?";
  return `<ul class="gebaeude">${bauten.map(([id, o]) => {
    const schlaefer = letzterTakt.bewohner.filter((b) => b.lebendig && b.schlafplatz === Number(id)).map((b) => b.name);
    const vorrat = Object.keys(o.vorrat).length ? habeText(o.vorrat) : "";
    return `<li><b>${escape(o.name)}</b> <span class="leise">${escape(o.art)} · ${o.fortschritt < 1 ? `im Bau ${Math.floor(o.fortschritt * 100)} %` : "fertig"}</span>
      <div class="leise">${o.besitzer.length ? `gehört ${escape(o.besitzer.map(name).join(", "))}` : "gehört allen"}${o.verschlossen ? " · verschlossen" : ""}</div>
      ${schlaefer.length ? `<div class="leise">Schlafplatz von ${escape(schlaefer.join(", "))}</div>` : ""}
      ${vorrat ? `<div class="leise">Vorrat: ${vorrat}</div>` : ""}</li>`;
  }).join("")}</ul>`;
}

// Beliebtheit: was die anderen im Schnitt von jemandem halten (Zuneigung −1…1)
let beliebtheitVerlauf = []; // Messwerte je Tag mit ansehen_<id>, nur bei neuem Tag neu geholt
let beliebtheitTag = -1;

function beliebtheitJetztSvg(g) {
  const reihen = g.bewohner.filter((b) => b.kennen);
  if (!reihen.length) return "";
  const zeile = 18, oben = 4, breite = 340, mitte = 210, halb = 120, links = mitte - halb;
  const hoehe = oben + reihen.length * zeile + 16;
  const balken = reihen.map((b, i) => {
    const y = oben + i * zeile, w = Math.abs(b.zuneigung) * halb;
    const x = b.zuneigung < 0 ? mitte - w : mitte;
    const klasse = b.zuneigung > 0.1 ? "gut" : b.zuneigung < -0.1 ? "schlecht" : "neutral";
    return `<g class="beliebt-zeile" data-id="${b.id}"><rect class="treffer" x="0" y="${y}" width="${breite}" height="${zeile}"/>
      <text x="${links - 8}" y="${y + 13}" text-anchor="end" class="beliebt-name">${escape(b.name)}</text>
      <rect class="${klasse}" x="${x.toFixed(1)}" y="${y + 4}" width="${Math.max(1, w).toFixed(1)}" height="${zeile - 8}" rx="2"/>
      <text x="${b.zuneigung < 0 ? mitte + 6 : mitte - 6}" y="${y + 13}" text-anchor="${b.zuneigung < 0 ? "start" : "end"}" class="beliebt-wert">${vorzeichen(b.zuneigung)}</text>
      <title>${escape(b.name)}: Zuneigung ${vorzeichen(b.zuneigung)}, Vertrauen ${vorzeichen(b.vertrauen)} (Schnitt von ${b.kennen} Meinungen)</title></g>`;
  }).join("");
  const unten = oben + reihen.length * zeile;
  const achse = [-1, -0.5, 0, 0.5, 1].map((v) => `<line class="gitter${v === 0 ? " null" : ""}" x1="${mitte + v * halb}" x2="${mitte + v * halb}" y1="${oben}" y2="${unten}"/>
    <text class="achse" x="${mitte + v * halb}" y="${unten + 12}" text-anchor="middle">${v === 0 ? "0" : vorzeichen(v).replace(",00", "").replace(",50", ",5")}</text>`).join("");
  return `<svg class="beliebt" viewBox="0 0 ${breite} ${hoehe}" role="img" aria-label="Beliebtheit jetzt">${achse}${balken}</svg>`;
}

function beliebtheitVerlaufSvg(g) {
  const punkte = beliebtheitVerlauf.filter((p) => Object.keys(p).some((k) => k.startsWith("ansehen_")));
  if (punkte.length < 2) return '<p class="leise klein">Der Verlauf wird ab dieser Version täglich um Mitternacht aufgezeichnet; nach dem zweiten Tag erscheint hier das Diagramm.</p>';
  const breite = 340, hoehe = 160, rand = { l: 30, r: 8, o: 6, u: 18 };
  const von = punkte[0].tick, bis = Math.max(von + 24, punkte.at(-1).tick);
  const x = (t) => rand.l + ((t - von) / (bis - von)) * (breite - rand.l - rand.r);
  const y = (v) => rand.o + ((1 - v) / 2) * (hoehe - rand.o - rand.u);
  const namen = new Map((letzterTakt?.bewohner ?? []).map((b) => [b.id, b.name]));
  for (const b of g.bewohner) namen.set(b.id, b.name);
  const ids = [...new Set(punkte.flatMap((p) => Object.keys(p).filter((k) => k.startsWith("ansehen_")).map((k) => Number(k.slice(8)))))];
  const gitter = [-1, -0.5, 0, 0.5, 1].map((v) => `<line class="gitter${v === 0 ? " null" : ""}" x1="${rand.l}" x2="${breite - rand.r}" y1="${y(v)}" y2="${y(v)}"/>
    <text class="achse" x="${rand.l - 4}" y="${y(v) + 3.5}" text-anchor="end">${v === 0 ? "0" : vorzeichen(v).replace(",00", "").replace(",50", ",5")}</text>`).join("");
  const tage = [von, bis].map((t, i) => `<text class="achse" x="${x(t)}" y="${hoehe - 4}" text-anchor="${i ? "end" : "start"}">${escape(zeitText(t, false))}</text>`).join("");
  ids.sort((a, b) => (a === karte.ausgewaehlt) - (b === karte.ausgewaehlt)); // ausgewählte zuletzt = oben
  const linien = ids.map((id) => {
    const mit = punkte.filter((p) => p[`ansehen_${id}`] !== undefined);
    if (!mit.length) return "";
    const d = mit.map((p, j) => `${j ? "L" : "M"}${x(p.tick).toFixed(1)},${y(p[`ansehen_${id}`]).toFixed(1)}`).join("");
    const letzt = mit.at(-1), wert = letzt[`ansehen_${id}`];
    const name = namen.get(id) ?? `#${id}`;
    const gewaehlt = karte.ausgewaehlt === id ? " gewaehlt" : "";
    return `<g class="verlauf-linie${gewaehlt}" data-id="${id}"><path class="treffer" d="${d}"/><path class="linie" d="${d}"/>
      <text class="verlauf-name" x="${(x(letzt.tick) - 4).toFixed(1)}" y="${(y(wert) + (wert > 0.6 ? 14 : -6)).toFixed(1)}" text-anchor="end">${escape(name)} ${vorzeichen(wert)}</text>
      <title>${escape(name)}: zuletzt ${vorzeichen(wert)}</title></g>`;
  }).join("");
  return `<svg class="verlauf" viewBox="0 0 ${breite} ${hoehe}" role="img" aria-label="Beliebtheit im Verlauf">${gitter}${tage}${linien}</svg>
    <p class="leise klein">Eine Linie je Bewohner; mit der Maus darüber oder in der Karte ausgewählt wird sie hervorgehoben.</p>`;
}

async function ladeBeliebtheitVerlauf() {
  const tag = Math.floor((letzterTakt?.tick ?? 0) / 24);
  if (tag === beliebtheitTag) return;
  const daten = await fetch("api/statistik").then((r) => r.json()).catch(() => null);
  if (!daten) return;
  beliebtheitTag = tag;
  beliebtheitVerlauf = daten.punkte;
}

// Einklappbare Abschnitte: was zu ist, bleibt zu (auch über das Neuzeichnen und Neuladen hinweg)
const ZU_SCHLUESSEL = "eden-zugeklappt";
const zugeklappt = new Set((() => { try { return JSON.parse(localStorage.getItem(ZU_SCHLUESSEL)) ?? []; } catch { return []; } })());
const aufgeklappt = new Set(); // einzelne Versammlungen, die gerade offen sind (nur bis zum Neuladen)

function abschnitt(schluessel, titel, inhalt) {
  return `<details class="abschnitt" data-abschnitt="${schluessel}" ${zugeklappt.has(schluessel) ? "" : "open"}>
    <summary><h3>${titel}</h3></summary>${inhalt}</details>`;
}

function merkeKlappen(wurzel) {
  for (const d of wurzel.querySelectorAll("details[data-abschnitt], details[data-offen]")) {
    d.addEventListener("toggle", () => {
      if (d.dataset.abschnitt) {
        d.open ? zugeklappt.delete(d.dataset.abschnitt) : zugeklappt.add(d.dataset.abschnitt);
        try { localStorage.setItem(ZU_SCHLUESSEL, JSON.stringify([...zugeklappt])); } catch { /* privat */ }
      } else {
        d.open ? aufgeklappt.add(d.dataset.offen) : aufgeklappt.delete(d.dataset.offen);
      }
    });
  }
}

// Die Abschnitte im Profil stehen fest im HTML: gemerkten Zustand einmal übernehmen
for (const d of $("profil-ansicht").querySelectorAll("details[data-abschnitt]")) d.open = !zugeklappt.has(d.dataset.abschnitt);
merkeKlappen($("profil-ansicht"));

async function ladeGesellschaft() {
  gesellschaftGeladen = performance.now();
  if ($("ansicht-gesellschaft").hidden) return;
  const [g, r] = await Promise.all([fetch("api/gesellschaft").then((x) => x.json()), fetch("api/regeln").then((x) => x.json()),
    ladeBeliebtheitVerlauf()]).catch(() => [null, null]);
  if (!g || !r) return;
  zeigeVergleich(g, karte.ausgewaehlt);
  const aktiv = r.regeln.filter((x) => !x.aufgehoben), alt = r.regeln.filter((x) => x.aufgehoben);
  const zeile = (name, wert, titel = "") => `<div class="zeile" title="${escape(titel)}"><span class="leise">${name}</span> <span>${wert}</span></div>`;
  const versammlungen = [...r.versammlungen].reverse().map((v) => `
    <details class="versammlung" data-offen="v${v.id}" ${aufgeklappt.has(`v${v.id}`) ? "open" : ""}><summary><b>${escape(v.anliegen)}</b><br><span class="leise">${escape(v.beginn)} · ${escape(v.ort)} · ${escape(v.einberufer)} · ${STAND[v.stand] ?? v.stand}${v.teilnehmer.length ? ` · ${v.teilnehmer.length} da` : ""}</span></summary>
      ${v.reden.map((x) => `<p><b>${escape(x.name)}:</b> „${escape(x.text)}“</p>`).join("")}
      ${v.ergebnis ? `<p class="leise">${escape(v.ergebnis)}</p>` : ""}</details>`).join("");
  $("gesellschaft").innerHTML = `
    ${abschnitt("regeln", `Dorfregeln <span class="leise">${aktiv.length || ""}</span>`, `
    ${aktiv.length ? `<ol class="regeln">${aktiv.map((x) => `<li value="${x.id}">${escape(x.text)} <span class="leise">– seit ${escape(x.seit)}${x.von ? `, von ${escape(x.von)}` : ""}</span></li>`).join("")}</ol>` : '<p class="leise">Noch keine. Jeder kann eine Versammlung einberufen und eine vorschlagen.</p>'}
    ${alt.length ? `<details><summary class="leise">${alt.length} aufgehoben</summary><ol class="regeln alt">${alt.map((x) => `<li value="${x.id}">${escape(x.text)} <span class="leise">– bis ${escape(x.aufgehoben)}</span></li>`).join("")}</ol></details>` : ""}`)}
    ${abschnitt("aemter", `Ämter <span class="leise">${g.aemter?.length || ""}</span>`, g.aemter?.length
      ? `<ul class="aemter">${g.aemter.map((a) => `<li data-id="${a.wer}"><b>${escape(a.amt)}</b>: ${escape(a.name)} <span class="leise">– seit ${escape(a.seit)}</span></li>`).join("")}</ul>`
      : `<p class="leise">Noch keine. Eine Versammlung kann Ämter vergeben, höchstens ${g.aemter_max ?? 6}.</p>`)}
    ${abschnitt("versammlungen", `Versammlungen <span class="leise">${r.versammlungen.length || ""}</span>`,
      versammlungen || '<p class="leise">Noch keine.</p>')}
    ${abschnitt("gebaeude", "Gebäude", gebaeudeHtml())}
    ${abschnitt("beziehungen", "Beziehungen", `
    ${netzSvg(g)}
    ${paareHtml()}
    ${zeile("Gruppen", g.gruppen.length ? g.gruppen.map((x) => x.length).join(", ") + " Personen" : "keine", "Wer sich gegenseitig mag (beide > 0,2), zusammenhängend")}`)}
    ${abschnitt("beliebtheit", "Beliebtheit", `
    <p class="leise klein">Was die anderen im Schnitt von jemandem halten (Zuneigung, −1 bis +1). Die Bewohner selbst sehen das nicht.</p>
    ${beliebtheitJetztSvg(g)}
    <h4>Im Verlauf</h4>
    ${beliebtheitVerlaufSvg(g)}`)}
    ${abschnitt("habe", "Ansehen und Habe", `
    ${zeile("Ungleichheit der Habe", g.ungleichheit.toLocaleString("de-DE", { maximumFractionDigits: 2 }), "Gini: 0 = alle gleich, 1 = einer hat alles")}
    ${zeile("Gemeinsames Lager", habeText(g.lager))}
    <table class="ansehen"><thead><tr><th>Name</th><th title="Was die anderen im Schnitt von ihm halten">Ansehen</th><th>Vertrauen</th><th>Habe</th><th title="Gruppe">Gr.</th></tr></thead><tbody>
    ${g.bewohner.map((b) => `<tr data-id="${b.id}"><td>${escape(b.name)}</td><td class="${b.zuneigung > 0.1 ? "gut" : b.zuneigung < -0.1 ? "schlecht" : ""}">${b.kennen ? vorzeichen(b.zuneigung) : "–"}</td><td>${b.kennen ? vorzeichen(b.vertrauen) : "–"}</td><td>${habeText(b.habe)}</td><td>${b.gruppe ?? ""}</td></tr>`).join("")}
    </tbody></table>`)}`;
  merkeKlappen($("gesellschaft"));
  for (const e of $("gesellschaft").querySelectorAll("[data-id]")) e.addEventListener("click", () => waehleAus(Number(e.dataset.id), true));
  // Berührte Linie nach vorn, sonst verdecken die anderen sie; die ausgewählte bleibt danach oben
  for (const e of $("gesellschaft").querySelectorAll(".verlauf-linie")) e.addEventListener("pointerenter", () => e.parentNode.insertBefore(e, e.parentNode.querySelector(".verlauf-linie.gewaehlt:not(:hover)")));
}

// --- Verbindung ----------------------------------------------------------------------------

function verbinden(wartezeit = 500) {
  const ws = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/api/live`);
  ws.onopen = () => { $("verbindung").classList.add("verbunden"); wartezeit = 500; ladeRechte(); };
  ws.onmessage = (nachricht) => {
    const takt = JSON.parse(nachricht.data);
    const einstieg = !letzterTakt;
    letzterTakt = takt;
    karte.aktualisiere(takt);
    if (einstieg) karte.dorfZeigen();
    for (const [id, o] of karte.bauten) orteNachId.set(id, { ...o, id }); // neu gebaute Orte kennen
    zeigeStatus(takt);
    if (takt.typ === "hallo") ladeProtokoll();
    else neueEreignisse(takt.ereignisse);
    if (karte.ausgewaehlt !== null) zeigeProfil();
    else zeigeListe();
    ladeStatistik(takt.ereignisse?.some((e) => e.art === "eingriff"));
    if (performance.now() - kiGeladen > ($("ansicht-ki").hidden ? 10000 : 3000)) ladeKi();
    if (!$("ansicht-gesellschaft").hidden && (performance.now() - gesellschaftGeladen > 5000
        || takt.ereignisse?.some((e) => ["versammlung", "regel", "bau"].includes(e.art)))) ladeGesellschaft();
  };
  ws.onclose = () => { // automatisch neu verbinden (z. B. nach Neustart des Servers)
    $("verbindung").classList.remove("verbunden");
    $("karten-status").textContent = "Getrennt";
    setTimeout(() => verbinden(Math.min(wartezeit * 2, 10000)), wartezeit);
  };
}

// --- Maus auf der Karte ----------------------------------------------------------------------

function mausPosition(ereignis) {
  const r = karte.canvas.getBoundingClientRect();
  return [ereignis.clientX - r.left, ereignis.clientY - r.top];
}

// Ziehen = verschieben; ein Klick ohne Ziehen wählt aus.
let ziehen = null;
karte.canvas.addEventListener("pointerdown", (e) => {
  if (!e.isPrimary || e.button !== 0) return;
  karte.canvas.setPointerCapture(e.pointerId);
  ziehen = { x: e.clientX, y: e.clientY, bewegt: false };
});
karte.canvas.addEventListener("pointercancel", () => { ziehen = null; });
$("nah").onclick = () => karte.zoomen(1.3, karte.breite / 2, karte.hoehe / 2);
$("fern").onclick = () => karte.zoomen(1 / 1.3, karte.breite / 2, karte.hoehe / 2);
$("alles").onclick = () => karte.ansichtZuruecksetzen();
$("dorf").onclick = () => karte.dorfZeigen();
$("ostufer").onclick = () => karte.ostuferZeigen();
karte.canvas.addEventListener("wheel", (e) => {
  e.preventDefault();
  const [x, y] = mausPosition(e);
  karte.zoomen(e.deltaY < 0 ? 1.2 : 1 / 1.2, x, y);
}, { passive: false });
karte.canvas.addEventListener("dblclick", () => karte.ansichtZuruecksetzen());

karte.canvas.addEventListener("pointermove", (e) => {
  if (!e.isPrimary) return;
  if (ziehen && e.buttons === 1) {
    const dx = e.clientX - ziehen.x, dy = e.clientY - ziehen.y;
    if (ziehen.bewegt || Math.hypot(dx, dy) > 4) {
      ziehen.bewegt = true;
      karte.verschieben(dx, dy);
      ziehen.x = e.clientX; ziehen.y = e.clientY;
      karte.canvas.style.cursor = "grabbing";
      $("tooltip").hidden = true;
      return;
    }
  }
  const [x, y] = mausPosition(e);
  karte.ueber = karte.bewohnerBei(x, y);
  const tip = $("tooltip");
  const b = letzterTakt?.bewohner.find((b) => b.id === karte.ueber);
  const bau = b ? null : karte.bauten.get(karte.gebaeudeBei(x, y));
  tip.hidden = !b && !bau;
  if (bau) {
    tip.textContent = `${bau.name} · ${bau.art}` + (bau.fortschritt < 1 ? ` · im Bau ${Math.floor(bau.fortschritt * 100)} %` : "")
      + (bau.verschlossen ? " · verschlossen" : "");
  }
  if (b) {
    tip.textContent = `${b.name} · ${TAETIGKEIT[b.taetigkeit] ?? b.taetigkeit}`;
    if (b.gedanke) {
      const gedanke = document.createElement("div");
      gedanke.className = "tooltip-gedanke";
      gedanke.textContent = `„${b.gedanke}“`;
      tip.append(gedanke);
    }
  }
  if (b || bau) {
    const rahmen = karte.canvas.parentElement.getBoundingClientRect();
    tip.style.left = `${e.clientX - rahmen.left + 14}px`;
    tip.style.top = `${e.clientY - rahmen.top + 10}px`;
  }
  karte.canvas.style.cursor = b ? "pointer" : "grab";
});
karte.canvas.addEventListener("mouseleave", () => { karte.ueber = null; $("tooltip").hidden = true; });
karte.canvas.addEventListener("click", (e) => {
  if (ziehen?.bewegt) return;
  waehleAus(karte.bewohnerBei(...mausPosition(e)));
});
new ResizeObserver(() => karte.groesseAnpassen()).observe(karte.canvas.parentElement);
window.addEventListener("keydown", (e) => { if (e.key === "Escape") waehleAus(null); });

// --- Start ---------------------------------------------------------------------------------

async function start() {
  const daten = await fetch("api/karte").then((r) => r.json());
  orteNachId = new Map(daten.orte.map((o) => [o.id, o]));
  karte.setzeKarte(daten);
  await ladeRechte();
  verbinden();
  // Link zur 3D-Ansicht nur zeigen, wenn sie auf diesem Server gebaut vorliegt
  fetch("3d/", { method: "HEAD" })
    .then((r) => { if (r.ok) document.getElementById("zu-3d").hidden = false; })
    .catch(() => {});
  const malen = (zeit) => { karte.zeichne(zeit); requestAnimationFrame(malen); };
  requestAnimationFrame(malen);
}

start();
