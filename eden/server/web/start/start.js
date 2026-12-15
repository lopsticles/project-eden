// Startseite (Launcher, Phase 10.3): Welt wählen, Modell einstellen, starten.
const $ = (id) => document.getElementById(id);
const escape = (t) => String(t ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);

let zustand = null;
let lokaleServer = []; // [{name, adresse, erreichbar, modelle}]

async function api(pfad, daten) {
  const antwort = await fetch(`/api/start/${pfad}`, daten === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(daten),
  });
  const inhalt = await antwort.json().catch(() => ({}));
  if (!antwort.ok) {
    const d = inhalt.detail;
    throw new Error(Array.isArray(d) ? d.map((x) => x.msg).join("; ") : d || `Fehler ${antwort.status}`);
  }
  return inhalt;
}

const weg = () => document.querySelector('input[name="weg"]:checked')?.value ?? "regeln";
const weltWahl = () => document.querySelector('input[name="welt"]:checked')?.value ?? "neu";

function meldung(text, art = "") {
  const m = $("meldung");
  m.hidden = !text;
  m.textContent = text;
  m.className = `meldung ${art}`;
}

// --- 1. Welt ------------------------------------------------------------------------------------

function zeigeWelten() {
  const liste = $("welten");
  const neu = `<label class="wahl"><input type="radio" name="welt" value="neu" checked>
    <b>Neue Welt</b><span>Ein frisches Dorf im ersten Frühling.</span></label>`;
  liste.innerHTML = neu + zustand.welten.map((w) => `<label class="wahl"><input type="radio" name="welt" value="${escape(w.datei)}">
    <b>${escape(w.name)} fortsetzen</b><span>${escape(w.zeit)} · ${w.lebend} Bewohner${w.verstorben ? `, ${w.verstorben} verstorben` : ""} · Startwert ${w.startwert}</span></label>`).join("");
  for (const r of liste.querySelectorAll("input")) r.addEventListener("change", () => { $("neu-felder").hidden = weltWahl() !== "neu"; });
}

// --- 2. Modell ----------------------------------------------------------------------------------

function lokaleModelle() {
  return lokaleServer.filter((s) => s.erreichbar).flatMap((s) => s.modelle.map((m) => ({ server: s, modell: m })));
}

async function lokalSuchen(adresse = "") {
  $("lokal-suche").hidden = false;
  $("lokal-suche").textContent = "Suche lokale Modelle …";
  $("lokal-hilfe").hidden = true;
  try {
    lokaleServer = await api("lokal", { adresse, schluessel: $("lokal-schluessel").value });
  } catch (e) {
    lokaleServer = [];
  }
  const modelle = lokaleModelle();
  const auswahl = $("lokal-modell");
  const bisher = zustand.bisher.standard.startsWith("lokal:") ? zustand.bisher.standard.slice(6) : "";
  auswahl.innerHTML = modelle.map(({ server, modell }, i) =>
    `<option value="${i}" ${modell === bisher ? "selected" : ""}>${escape(modell)} (${escape(server.name)})</option>`).join("");
  const erreichbar = lokaleServer.filter((s) => s.erreichbar).map((s) => s.name);
  $("lokal-suche").textContent = modelle.length
    ? `Gefunden: ${modelle.length} Modell${modelle.length === 1 ? "" : "e"} bei ${erreichbar.join(", ")}.`
    : erreichbar.length ? `${erreichbar.join(", ")} läuft, hat aber noch kein Modell geladen.` : "Kein lokaler Modell-Server gefunden.";
  $("lokal-hilfe").hidden = modelle.length > 0;
  zeigeRueckfall();
}

function lokaleWahl() {
  const gewaehlt = lokaleModelle()[Number($("lokal-modell").value)];
  return gewaehlt ? { weg: "lokal", modell: gewaehlt.modell, adresse: gewaehlt.server.adresse,
    lokal_schluessel: $("lokal-schluessel").value } : { weg: "lokal", modell: "" };
}

function hauptWahl() {
  if (weg() === "lokal") return lokaleWahl();
  if (weg() === "openrouter") return { weg: "openrouter", modell: $("or-modell").value.trim() };
  return { weg: "regeln" };
}

function wegGeaendert() {
  const w = weg();
  $("lokal-felder").hidden = w !== "lokal";
  $("openrouter-felder").hidden = w !== "openrouter";
  $("test-zeile").hidden = w === "regeln";
  $("test-ergebnis").textContent = "";
  $("rueckfall-karte").hidden = w === "regeln";
  $("tempo-nr").textContent = w === "regeln" ? "3" : "4";
  if (w === "lokal" && !lokaleServer.length) lokalSuchen(zustand.bisher.lokal_adresse || "");
  zeigeRueckfall();
  tempoHinweis();
}

// --- 3. Rückfall --------------------------------------------------------------------------------

function zeigeRueckfall() {
  const sel = $("rueckfall");
  const bisher = zustand.bisher.rueckfall;
  const optionen = [`<option value="regeln">Feste Regeln (kein Rückfallmodell)</option>`];
  if (weg() !== "openrouter") optionen.push(`<option value="openrouter">Über das Internet (OpenRouter)</option>`);
  if (weg() !== "lokal") lokaleModelle().forEach(({ server, modell }, i) =>
    optionen.push(`<option value="lokal-${i}" ${bisher === `lokal:${modell}` ? "selected" : ""}>Auf diesem PC: ${escape(modell)} (${escape(server.name)})</option>`));
  const alt = sel.value;
  sel.innerHTML = optionen.join("");
  if (alt && [...sel.options].some((o) => o.value === alt)) sel.value = alt;
  else if (bisher.startsWith("openrouter:") && weg() !== "openrouter") {
    sel.value = "openrouter";
    $("rueckfall-or-modell").value = bisher.slice(11);
  }
  rueckfallGeaendert();
}

function rueckfallGeaendert() {
  const v = $("rueckfall").value;
  $("rueckfall-or-feld").hidden = v !== "openrouter";
  // Für einen OpenRouter-Rückfall braucht es Schlüssel und Monatslimit
  if (v === "openrouter" && weg() !== "openrouter") $("openrouter-felder").hidden = false;
  else if (weg() !== "openrouter") $("openrouter-felder").hidden = true;
  $("or-modell").closest("label").hidden = weg() !== "openrouter";
}

function rueckfallWahl() {
  const v = $("rueckfall").value;
  if (weg() === "regeln" || v === "regeln") return null;
  if (v === "openrouter") return { weg: "openrouter", modell: $("rueckfall-or-modell").value.trim() };
  const gewaehlt = lokaleModelle()[Number(v.slice(6))];
  return gewaehlt ? { weg: "lokal", modell: gewaehlt.modell, adresse: gewaehlt.server.adresse,
    lokal_schluessel: $("lokal-schluessel").value } : null;
}

// --- 4. Tempo -----------------------------------------------------------------------------------

function tempoHinweis() {
  const w = weg(), t = Number($("tempo").value);
  const texte = {
    regeln: "Ohne KI geht auch ein hohes Tempo.",
    lokal: t > 3 ? "Für eine Grafikkarte ist das viel: Wird es zäh, langsamer stellen oder weniger Bewohner wählen. Erprobt: 3 Tage je Stunde mit 12 Bewohnern."
      : "Erprobt mit 12 Bewohnern auf einer Grafikkarte mit 12 GB.",
    openrouter: `Jeder Simulationstag kostet Geld – je schneller, desto schneller ist das Monatslimit erreicht.`,
  };
  $("tempo-hinweis").textContent = texte[w];
}

// --- Testen und Starten -------------------------------------------------------------------------

async function testen() {
  const knopf = $("testen"), ergebnis = $("test-ergebnis");
  knopf.disabled = true;
  ergebnis.className = "leise";
  ergebnis.textContent = "Frage das Modell … (lokal kann das beim ersten Mal eine Weile dauern)";
  try {
    const r = await api("test", { modell: hauptWahl(), openrouter_schluessel: $("or-schluessel").value });
    ergebnis.className = r.ok ? "ok" : "fehler";
    ergebnis.textContent = r.ok ? `✓ Antwortet${r.sekunden != null ? ` in ${r.sekunden} s` : ""}: ${r.meldung}` : `✗ ${r.meldung}`;
  } catch (e) {
    ergebnis.className = "fehler";
    ergebnis.textContent = `✗ ${e.message}`;
  } finally {
    knopf.disabled = false;
  }
}

async function starten(ereignis) {
  ereignis.preventDefault();
  const knopf = $("los");
  knopf.disabled = true;
  meldung("Die Welt wird vorbereitet …");
  try {
    const startwert = Number($("startwert").value);
    const r = await api("los", {
      welt: weltWahl(), name: $("name").value, bewohner: Number($("bewohner").value),
      startwert: Number.isFinite(startwert) && startwert > 0 ? startwert : null,
      haupt: hauptWahl(), rueckfall: rueckfallWahl(), openrouter_schluessel: $("or-schluessel").value,
      monatslimit: Number($("monatslimit").value) || 0, tage_je_stunde: Number($("tempo").value),
    });
    meldung("Die Welt läuft – einen Moment …", "ok");
    location.href = r.weiter;
  } catch (e) {
    meldung(e.message, "fehler");
    knopf.disabled = false;
  }
}

async function laden() {
  zustand = await api("zustand");
  if (zustand.laeuft) {
    $("laeuft").hidden = false;
    $("laeuft-name").textContent = zustand.laeuft.name ?? zustand.laeuft.datei;
    $("laeuft-zeit").textContent = zustand.laeuft.zeit ? `(${zustand.laeuft.zeit})` : "";
    $("formular").hidden = true;
    $("programm").hidden = !zustand.programm_3d;
  }
  zeigeWelten();
  $("startwert").value = zustand.zufall;
  $("or-vorschlaege").innerHTML = zustand.openrouter_vorschlaege.map((m) => `<option value="${escape(m)}">`).join("");
  const b = zustand.bisher;
  if (b.openrouter_schluessel) $("or-schluessel").placeholder = "gespeichert – leer lassen, um ihn zu behalten";
  if (b.standard.startsWith("openrouter:")) $("or-modell").value = b.standard.slice(11);
  $("monatslimit").value = b.monatslimit;
  if (b.lokal_adresse && !/localhost|127\.0\.0\.1/.test(b.lokal_adresse)) $("lokal-adresse").value = b.lokal_adresse;
  const tempo = [...$("tempo").options].find((o) => Number(o.value) === Number(b.tage_je_stunde));
  $("tempo").value = tempo ? tempo.value : "3";
  const bisherWeg = b.standard.startsWith("lokal:") ? "lokal" : b.standard.startsWith("openrouter:") ? "openrouter" : "regeln";
  document.querySelector(`input[name="weg"][value="${bisherWeg}"]`).checked = true;
  wegGeaendert();
}

$("bewohner").addEventListener("input", () => { $("bewohner-zahl").textContent = $("bewohner").value; });
$("wuerfeln").addEventListener("click", () => { $("startwert").value = 10000 + Math.floor(Math.random() * 90000); });
for (const r of document.querySelectorAll('input[name="weg"]')) r.addEventListener("change", wegGeaendert);
$("lokal-erneut").addEventListener("click", () => lokalSuchen($("lokal-adresse").value));
$("lokal-suchen").addEventListener("click", () => lokalSuchen($("lokal-adresse").value));
$("lokal-modell").addEventListener("change", () => { $("test-ergebnis").textContent = ""; });
$("rueckfall").addEventListener("change", rueckfallGeaendert);
$("tempo").addEventListener("change", tempoHinweis);
$("testen").addEventListener("click", testen);
$("formular").addEventListener("submit", starten);
$("programm").addEventListener("click", async () => {
  try {
    await api("programm", {});
    $("programm").textContent = "3D-Programm startet …";
  } catch (e) {
    $("programm").textContent = e.message;
  }
});
$("anhalten").addEventListener("click", async () => {
  $("anhalten").disabled = true;
  await api("anhalten", {});
  location.reload();
});
laden().catch((e) => meldung(`Startseite konnte nicht laden: ${e.message}`, "fehler"));
