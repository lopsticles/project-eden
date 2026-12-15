// Aus dem laufenden Takt, ohne zusätzliche Serverabfragen.
const $ = (id) => document.getElementById(id);
const gruppen = [
  ["Begegnungen", ["reden", "besuchen", "tauschen", "versammlung", "am_feuer", "feiern", "spielen", "musizieren", "tanzen"]],
  ["Arbeit", ["säen", "ernten", "holzen", "sammeln", "steine", "bauen", "werkzeug", "handwerk"]],
  ["Unterwegs", ["unterwegs", "umherstreifen"]],
  ["Nachtruhe", ["schlafen"]],
  ["Alltag", []],
];

export function zeigeAktivitaeten(liste, auswaehlen) {
  const box = $("aktivitaeten");
  const personen = gruppen.map(() => []);
  for (const b of liste) {
    if (!b.lebendig) continue;
    const index = gruppen.findIndex(([, arten]) => arten.includes(b.taetigkeit));
    personen.at(index).push(b);
  }
  if (!box.childElementCount) {
    for (const [titel] of gruppen) {
      const knopf = document.createElement("button");
      knopf.type = "button";
      knopf.append(document.createElement("b"), titel);
      box.append(knopf);
    }
  }
  for (const [i, knopf] of Array.from(box.children).entries()) {
    const gruppe = personen[i];
    knopf.hidden = !gruppe.length;
    knopf.firstChild.textContent = gruppe.length;
    knopf.title = gruppe.map(b => b.name).join(", ");
    knopf.onclick = () => {
      const pos = gruppe.findIndex(b => b.id === Number(knopf.dataset.zuletzt));
      const b = gruppe[(pos + 1) % gruppe.length];
      knopf.dataset.zuletzt = b.id;
      auswaehlen(b.id);
    };
  }
}

const zahl = new Intl.NumberFormat("de-DE", { signDisplay: "exceptZero", maximumFractionDigits: 3 });

function perspektive(von, zu, kante) {
  const karte = document.createElement("div");
  const titel = document.createElement("strong");
  titel.textContent = von + " → " + zu;
  karte.append(titel);
  if (!kante) {
    karte.append(document.createElement("br"), "Noch keine Einschätzung");
    return karte;
  }
  for (const [name, wert] of [["Vertrauen", kante.vertrauen], ["Zuneigung", kante.zuneigung]]) {
    const zeile = document.createElement("div");
    const skala = document.createElement("span");
    const balken = document.createElement("i");
    balken.style.width = Math.min(50, Math.abs(wert) * 50) + "%";
    if (wert < 0) balken.className = "negativ";
    skala.append(balken);
    zeile.append(name, skala, zahl.format(wert));
    karte.append(zeile);
  }
  return karte;
}

export function zeigeVergleich(g, auswahl) {
  const a = $("person-a"), b = $("person-b");
  $("vergleich").hidden = g.bewohner.length < 2;
  if ($("vergleich").hidden) return;
  const namen = new Map(g.bewohner.map(p => [String(p.id), p.name]));
  const kanten = new Map(g.netz.map(k => [k.von + "/" + k.zu, k]));
  // Zum Einstieg ein Paar mit beidseitigen Werten und unterschiedlichem Vertrauen.
  let paar = null, abstand = -1;
  for (const k of g.netz) {
    const andere = kanten.get(k.zu + "/" + k.von);
    if (!andere || (auswahl !== null && k.von !== auswahl)) continue;
    const d = Math.abs(k.vertrauen - andere.vertrauen);
    if (d > abstand) { abstand = d; paar = k; }
  }
  const stand = JSON.stringify([...namen]);
  if (stand !== a.dataset.stand) {
    const altA = a.value, altB = b.value;
    for (const feld of [a, b]) feld.replaceChildren(...Array.from(namen, ([id, name]) => new Option(name, id)));
    a.dataset.stand = stand;
    a.value = namen.has(altA) ? altA : String(paar?.von ?? auswahl ?? g.bewohner[0].id);
    if (!a.value) a.selectedIndex = 0;
    b.value = namen.has(altB) ? altB : String(paar?.zu ?? g.bewohner[1].id);
  }
  function zeigen(gewechselt) {
    if (a.value === b.value || !b.value) {
      const feld = gewechselt === b ? a : b;
      feld.value = [...namen.keys()].find(id => id !== gewechselt.value);
    }
    const sicht = (x, y) => perspektive(namen.get(x.value), namen.get(y.value), kanten.get(x.value + "/" + y.value));
    $("stimmen").replaceChildren(sicht(a, b), sicht(b, a));
  }
  a.onchange = () => zeigen(a);
  b.onchange = () => zeigen(b);
  zeigen(a);
}
