// Kartenzeichnung auf Canvas: Gelände (einmal vorgezeichnet), Felder, Orte, Bewohner,
// Tageslicht. Koordinaten der Welt: 1 Einheit = 1 Feld; (12.4, 30.9) liegt auf Feld (12, 30).

const GEHEN = 0.56 / 1000; // Felder je ms – normales Gehtempo (1,4 m/s bei 2,5 m je Feld, wie 3D)
const KACHEL = 16; // Auflösung des vorgezeichneten Geländes (Pixel pro Feld)

// Kleine, wiederholbare Zufallszahl je Feld (für Farbvariation, Bäume, Steine).
function rausch(x, y, n = 0) {
  let h = (x * 374761393 + y * 668265263 + n * 2147483647) | 0;
  h = Math.imul(h ^ (h >>> 13), 1274126177);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967295;
}

function farbe(r, g, b, v = 0) {
  const f = 1 + v;
  return `rgb(${Math.min(255, r * f) | 0},${Math.min(255, g * f) | 0},${Math.min(255, b * f) | 0})`;
}

// --- Gelände -------------------------------------------------------------------------

function zeichneFeld(g, zeichen, x, y, saison) {
  const px = x * KACHEL, py = y * KACHEL, v = (rausch(x, y) - 0.5) * 0.12;
  const k = KACHEL;
  switch (zeichen) {
    case "~": {
      g.fillStyle = farbe(52, 135, 155, v * 0.5);
      g.fillRect(px, py, k, k);
      g.fillStyle = "rgba(255,255,255,0.10)";
      g.fillRect(px + rausch(x, y, 1) * 10, py + 4 + rausch(x, y, 2) * 8, 5, 1.5);
      break;
    }
    case "=": {
      g.fillStyle = "#3f7fb0";
      g.fillRect(px, py, k, k);
      g.fillStyle = "#b88750";
      g.fillRect(px, py + 2, k, k - 4);
      g.fillStyle = "#5e4428";
      for (let i = 2; i < k; i += 4) g.fillRect(px + i, py + 2, 1, k - 4);
      for (const y0 of [py + 1, py + k - 3]) {
        g.fillStyle = "#573827"; g.fillRect(px, y0, k, 2);
        g.fillStyle = "#f4ce90"; g.fillRect(px, y0, k, 0.8);
      }
      break;
    }
    case ":": {
      g.fillStyle = farbe(184, 155, 106, v);
      g.fillRect(px, py, k, k);
      g.fillStyle = "rgba(90,70,40,0.35)";
      for (let i = 0; i < 3; i++) g.fillRect(px + rausch(x, y, i) * 14, py + rausch(x, y, i + 5) * 14, 2, 2);
      break;
    }
    case "#": {
      g.fillStyle = farbe(160, 150, 132, v);
      g.fillRect(px, py, k, k);
      g.strokeStyle = "rgba(70,60,45,0.45)";
      g.lineWidth = 1;
      g.strokeRect(px + 0.5, py + 0.5, k / 2, k / 2);
      g.strokeRect(px + k / 2 + 0.5, py + k / 2 + 0.5, k / 2 - 1, k / 2 - 1);
      break;
    }
    case "^": {
      g.fillStyle = farbe(138, 134, 126, v);
      g.fillRect(px, py, k, k);
      g.fillStyle = "rgba(255,255,255,0.18)";
      g.beginPath();
      g.moveTo(px + 3, py + 12); g.lineTo(px + 8, py + 3 + rausch(x, y) * 3); g.lineTo(px + 13, py + 12);
      g.fill();
      g.fillStyle = "rgba(40,38,35,0.35)";
      g.fillRect(px + 8, py + 6, 1, 6);
      break;
    }
    case '"':
      break; // Felder werden laufend je nach Saat und Jahreszeit gezeichnet
    default: { // Wiese und Waldboden
      const wald = zeichen === "T";
      const licht = 0.036 * Math.sin(x * 0.4 + y * 0.25) + 0.035 * Math.cos(x * 0.12 - y * 0.52);
      const farben = {
        Winter: [[133, 159, 163], [212, 227, 231]],
        Herbst: [[107, 81, 46], [182, 152, 79]],
        Sommer: [[40, 82, 54], [114, 152, 66]],
      }[saison] ?? [[52, 95, 62], [139, 173, 97]];
      g.fillStyle = farbe(...farben[wald ? 0 : 1], v * 0.35 + licht);
      g.fillRect(px, py, k, k);
      if (!wald) {
        const fx = px + 2 + rausch(x, y, 3) * 11, fy = py + 4 + rausch(x, y, 4) * 10;
        g.fillStyle = "rgba(45,90,35,0.32)";
        g.beginPath();
        g.moveTo(fx, fy); g.lineTo(fx - 2, fy - 3); g.lineTo(fx + 1, fy - 1);
        g.lineTo(fx + 2, fy - 4); g.lineTo(fx + 2, fy); g.fill();
        if (saison === "Frühling" && rausch(x, y, 12) < 0.075) {
          g.fillStyle = rausch(x, y, 13) < 0.5 ? "#ffe596" : "#fcf3dc";
          g.fillRect(fx, fy - 4, 1.8, 1.8);
          g.fillRect(fx + 4, fy - 2, 1.4, 1.4);
        }
      }
    }
  }
}

function zeichneBaum(g, x, y, saison) {
  const cx = x * KACHEL + 8 + (rausch(x, y, 7) - 0.5) * 6;
  const cy = y * KACHEL + 8 + (rausch(x, y, 8) - 0.5) * 6;
  const r = 6 + rausch(x, y, 9) * 3;
  g.fillStyle = "rgba(0,0,0,0.25)";
  g.beginPath(); g.ellipse(cx + 2, cy + 3, r, r * 0.7, 0, 0, Math.PI * 2); g.fill();
  const ton = (rausch(x, y, 10) - 0.5) * 0.35;
  if (rausch(x, y, 14) < 0.46) {
    g.fillStyle = "#563f25";
    g.fillRect(cx - 1, cy, 2, r);
    for (let i = 0; i < 3; i++) {
      const b = r * (0.9 - i * 0.16), boden = cy + r * (0.6 - i * 0.46);
      g.fillStyle = saison === "Winter" && i > 0 ? farbe(163, 189, 201, ton)
        : farbe(30 + i * 10, 78 + i * 18, 60 + i * 7, ton);
      g.beginPath(); g.moveTo(cx - b, boden); g.lineTo(cx, boden - b * 1.65);
      g.lineTo(cx + b, boden); g.lineTo(cx, boden + 1); g.fill();
    }
  } else {
    for (const [dx, dy, radius, rot, gruen, blau] of [
      [0, 0, 1, 32, 73, 43], [0.24, -0.15, 0.7, 52, 98, 48],
      [-0.38, -0.15, 0.56, 70, 116, 56], [-0.1, -0.55, 0.51, 96, 142, 64],
    ]) {
      g.fillStyle = saison === "Herbst" ? farbe(60 + gruen, gruen * (0.5 + rausch(x, y, 3) * 0.62), 33, ton)
        : saison === "Winter" ? farbe(rot + 76, gruen + 52, blau + 119, ton)
        : farbe(rot, gruen, blau, ton);
      g.beginPath(); g.arc(cx + dx * r, cy + dy * r, r * radius, 0, Math.PI * 2); g.fill();
    }
  }
}

export function gelaendeVorzeichnen(zeilen, saison = "Frühling") {
  const hoehe = zeilen.length, breite = zeilen[0].length;
  const c = document.createElement("canvas");
  c.width = breite * KACHEL; c.height = hoehe * KACHEL;
  const g = c.getContext("2d");
  for (let y = 0; y < hoehe; y++) for (let x = 0; x < breite; x++) zeichneFeld(g, zeilen[y][x], x, y, saison);
  // Flachwasser und schmale Sandbänke folgen der tatsächlichen Uferlinie.
  zeilen.forEach((zeile, y) => [...zeile].forEach((z, x) => {
    if (z !== "~") return;
    for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
      const nachbar = zeilen[y + dy]?.[x + dx];
      if (!nachbar || nachbar === "~" || nachbar === "=") continue;
      const k = KACHEL;
      g.save();
      g.translate((x + 0.5) * k, (y + 0.5) * k);
      g.rotate(Math.atan2(dy, dx));
      g.fillStyle = "#76d5bc80"; g.fillRect(k / 2 - 4, -k / 2, 4, k);
      g.fillStyle = "#ecdb9fcc"; g.fillRect(k / 2 - 1, -k / 2, 2, k);
      g.restore();
    }
  }));
  // Bäume zuletzt, damit Kronen über Nachbarfelder ragen dürfen
  for (let y = 0; y < hoehe; y++) for (let x = 0; x < breite; x++) if (zeilen[y][x] === "T") zeichneBaum(g, x, y, saison);
  return c;
}

// --- Felder (ändern sich mit Saat, Wachstum, Ernte, Jahreszeit) --------------------------

export function feldKacheln(zeilen, orte) {
  // Jede Feld-Kachel gehört zum nächstgelegenen Feld-Ort.
  const felder = orte.filter((o) => o.art === "feld");
  const kacheln = [];
  zeilen.forEach((zeile, y) => [...zeile].forEach((z, x) => {
    if (z !== '"' || !felder.length) return;
    let bestes = felder[0], abstand = Infinity;
    for (const f of felder) {
      const d = (f.x - x) ** 2 + (f.y - y) ** 2;
      if (d < abstand) { abstand = d; bestes = f; }
    }
    kacheln.push({ x, y, feld: bestes.id });
  }));
  return kacheln;
}

const VOLLER_ERTRAG = 3500;

function feldFarbe(jahreszeit, zustand, x, y) {
  const aussaat = (zustand?.aussaat ?? 0) / 100, ertrag = (zustand?.ertrag ?? 0) / VOLLER_ERTRAG;
  const v = (rausch(x, y, 3) - 0.5) * 0.08;
  if (jahreszeit === "Winter") return farbe(132, 118, 98, v);
  if (jahreszeit === "Frühling") {
    // Reihe für Reihe bestellt: der bestellte Anteil zeigt junge Saat
    return rausch(x, y, 4) < aussaat ? farbe(112, 140, 58, v) : farbe(118, 86, 52, v);
  }
  if (jahreszeit === "Sommer") {
    const t = Math.min(1, ertrag);
    return farbe(96 + 90 * t, 150 + 30 * t, 50, v);
  }
  return ertrag > 0.02 ? farbe(214, 172, 70, v) : farbe(178, 150, 96, v); // Herbst: reif / Stoppeln
}

// --- Orte --------------------------------------------------------------------------------

const ORT_SYMBOL_GROESSE = 0.75; // Radius in Feldern

function zeichneOrt(g, o, s, stunde, zeit) {
  const cx = (o.x + 0.5) * s, cy = (o.y + 0.5) * s, r = s * ORT_SYMBOL_GROESSE;
  g.save();
  switch (o.art) {
    case "ostufer":
      g.translate(cx, cy); g.scale(r, r);
      for (const seite of [-1, 1]) {
        g.save(); g.translate(1.17 * seite, -1.17 * seite); g.rotate(Math.PI / 4);
        g.fillStyle = "#573827"; g.fillRect(-0.56, -0.14, 1.12, 0.34);
        g.fillStyle = "#bd8851"; g.fillRect(-0.52, -0.13, 1.04, 0.17);
        g.fillStyle = "#ffe68a";
        for (const x of [-0.23, 0.1, 0.36]) g.fillRect(x, -0.44 * seite, 0.12, 0.12);
        g.restore();
      }
      g.fillStyle = "#41352955";
      g.beginPath(); g.ellipse(0.15, 0.67, 1, 0.32, 0, 0, Math.PI * 2); g.fill();
      g.fillStyle = "#523421"; g.fillRect(-0.15, -1.32, 0.3, 2.08);
      g.fillStyle = "#c7995d"; g.fillRect(-0.1, -1.32, 0.08, 2.04);
      g.fillStyle = "#392f29"; g.fillRect(-0.25, -1.78, 0.5, 0.54);
      g.fillStyle = dunkelheit(stunde) ? "#fff6af" : "#df993f";
      g.fillRect(-0.17, -1.71, 0.34, 0.39);
      g.fillStyle = "#392f29";
      g.beginPath(); g.moveTo(-0.37, -1.76); g.lineTo(0, -2.05); g.lineTo(0.37, -1.76); g.fill();
      for (const [richtung, y] of [[1, -1.12], [-1, -0.5]]) {
        g.save(); g.scale(richtung, 1);
        g.strokeStyle = "#593923"; g.lineWidth = 0.1; g.fillStyle = "#ffda88";
        g.beginPath(); g.moveTo(-0.67, y); g.lineTo(0.8, y); g.lineTo(1.1, y + 0.25);
        g.lineTo(0.8, y + 0.5); g.lineTo(-0.67, y + 0.5); g.closePath();
        g.fill(); g.stroke(); g.restore();
      }
      break;
    case "brunnen":
      g.translate(cx, cy); g.scale(r, r);
      for (const [y, radius, farbton] of [[0.21, 0.93, "#574e40"], [0, 0.95, "#ebe1bf"],
        [0, 0.76, "#625541"], [0.04, 0.66, "#387e89"], [0.12, 0.47, "#68b4b1"]]) {
        g.fillStyle = farbton;
        g.beginPath(); g.ellipse(0, y, radius, radius * 0.66, 0, 0, Math.PI * 2); g.fill();
      }
      g.fillStyle = "#674c32";
      for (const x of [-0.87, 0.73]) g.fillRect(x, -0.84, 0.14, 0.96);
      g.fillRect(-0.88, -0.88, 1.76, 0.16);
      g.fillStyle = "#bb8b4f"; g.fillRect(0, -0.77, 0.065, 0.79);
      g.fillRect(-0.16, -0.25, 0.38, 0.32);
      break;
    case "lager":
      g.translate(cx, cy); g.scale(r, r);
      g.fillStyle = "#41352955"; g.fillRect(-1.06, -0.63, 2.64, 1.54);
      g.fillStyle = "#67442e"; g.fillRect(-1.23, -0.72, 2.46, 1.48);
      g.fillStyle = "#f4d394"; g.fillRect(-1.1, -0.2, 2.2, 0.83);
      g.fillStyle = "#66412c"; g.fillRect(-0.36, -0.08, 0.72, 0.81);
      for (const x of [-0.97, 0.54]) {
        g.fillRect(x, 0.04, 0.43, 0.4);
        g.fillStyle = "#ffd76c"; g.fillRect(x + 0.07, 0.1, 0.29, 0.24);
        g.fillStyle = "#66412c";
      }
      g.fillRect(0.62, -1.65, 0.32, 0.7);
      for (let i = 0; i < 5; i++) {
        g.fillStyle = ["#6e3327", "#ae5134", "#bc6039", "#ce7742", "#e59658"][i];
        g.fillRect(-1.43 + i * 0.06, -0.33 - i * 0.255, 2.86 - i * 0.12, 0.29);
      }
      g.fillStyle = "#ffb061"; g.fillRect(-1.2, -1.41, 2.4, 0.1);
      break;
    case "schlafplatz": {
      const flacker = 0.85 + 0.15 * Math.sin(zeit / 90) * Math.sin(zeit / 37);
      g.fillStyle = "#4a3a2a"; g.fillRect(cx - r * 0.8, cy + r * 0.35, r * 1.6, r * 0.3);
      g.fillStyle = `rgba(255,${140 + 40 * flacker | 0},40,0.95)`;
      g.beginPath(); g.moveTo(cx - r * 0.5, cy + r * 0.4); g.quadraticCurveTo(cx, cy - r * 1.1 * flacker, cx + r * 0.5, cy + r * 0.4); g.fill();
      g.fillStyle = "rgba(255,230,120,0.9)";
      g.beginPath(); g.moveTo(cx - r * 0.25, cy + r * 0.4); g.quadraticCurveTo(cx, cy - r * 0.4 * flacker, cx + r * 0.25, cy + r * 0.4); g.fill();
      break;
    }
    case "holzplatz":
      g.fillStyle = "#6b4a2b";
      for (let i = 0; i < 3; i++) g.fillRect(cx - r, cy - r * 0.5 + i * r * 0.4, r * 2, r * 0.32);
      g.fillStyle = "#c9a26b";
      for (let i = 0; i < 3; i++) { g.beginPath(); g.arc(cx + r, cy - r * 0.34 + i * r * 0.4, r * 0.16, 0, Math.PI * 2); g.fill(); }
      break;
    case "steinbruch":
      g.translate(cx, cy); g.scale(r, r);
      g.fillStyle = "#3e342c61";
      g.beginPath(); g.ellipse(0, 0.56, 1.46, 0.42, 0, 0, Math.PI * 2); g.fill();
      for (const [x, y, f] of [[0.32, 0.15, 1.15], [-0.71, 0.48, 0.86], [0.72, 0.7, 0.61]]) {
        g.save(); g.translate(x, y); g.scale(f, f);
        g.fillStyle = "#55595e"; g.strokeStyle = "#414548"; g.lineWidth = 0.085;
        g.beginPath(); g.moveTo(-0.74, 0); g.lineTo(-0.73, -0.75); g.lineTo(-0.25, -1.16);
        g.lineTo(0.61, -1); g.lineTo(0.7, -0.3); g.lineTo(0.36, 0.14); g.closePath(); g.fill(); g.stroke();
        g.fillStyle = "#d1cec0"; g.beginPath(); g.moveTo(-0.73, -0.75); g.lineTo(-0.25, -1.16);
        g.lineTo(0.61, -1); g.lineTo(0.29, -0.63); g.closePath(); g.fill();
        g.fillStyle = "#929699"; g.beginPath(); g.moveTo(-0.73, -0.75); g.lineTo(0.29, -0.63);
        g.lineTo(0.36, 0.14); g.lineTo(-0.74, 0); g.closePath(); g.fill();
        g.restore();
      }
      break;
    default:
      g.restore();
      return;
  }
  g.restore();
}

function zeichneSchild(g, text, cx, cy, s, zoom, schilder) {
  const groesse = 12 / zoom; // immer 12 Pixel auf dem Bildschirm
  g.save();
  g.font = `600 ${groesse}px Georgia, serif`;
  const breite = g.measureText(text).width + groesse * 0.8;
  let y = cy + s * 0.96;
  const hoehe = groesse * 1.6;
  for (let i = 0; i < 3; i++) {
    if (!schilder.some(q => Math.abs(q.cx - cx) < (q.breite + breite) / 2 && Math.abs(q.y - y) < hoehe)) break;
    if (i === 2) { g.restore(); return; }
    y += hoehe + 1;
  }
  schilder.push({cx, y, breite});
  g.fillStyle = "rgba(15,35,30,0.89)";
  g.strokeStyle = "rgba(217,180,90,0.7)";
  g.lineWidth = 1 / zoom;
  g.beginPath(); g.roundRect(cx - breite / 2, y, breite, groesse * 1.4, groesse * 0.3); g.fill(); g.stroke();
  g.fillStyle = "#f0d78c"; g.textAlign = "center"; g.textBaseline = "middle";
  g.fillText(text, cx, y + groesse * 0.72);
  g.restore();
}

function zeichneFeldKachel(g, k, s, jahreszeit, zustand) {
  g.fillStyle = feldFarbe(jahreszeit, zustand, k.x, k.y);
  g.fillRect(k.x * s, k.y * s, s + 0.5, s + 0.5);
  // Furchen: drei Reihen je Feld
  g.fillStyle = jahreszeit === "Winter" ? "rgba(255,255,255,0.15)" : "rgba(60,40,20,0.28)";
  for (let i = 0; i < 3; i++) g.fillRect(k.x * s, k.y * s + (i + 0.5) * s / 3, s + 0.5, Math.max(1, s * 0.07));
  if (jahreszeit === "Frühling" && rausch(k.x, k.y, 4) < (zustand?.aussaat ?? 0) / 100) {
    g.fillStyle = "rgba(150,200,80,0.9)"; // aufgehende Saat entlang der Reihen
    for (let i = 0; i < 3; i++) for (let j = 0; j < 4; j++) {
      g.fillRect(k.x * s + (j + 0.3) * s / 4, k.y * s + (i + 0.3) * s / 3, Math.max(1, s * 0.1), Math.max(1, s * 0.1));
    }
  }
}

// --- Gebäude -------------------------------------------------------------------------------

export const WOHNBAU = new Set(["hütte", "haus"]);
const DACH = { "hütte": "#8a6a3a", haus: "#9c3b2a", scheune: "#6e4a2c", werkstatt: "#5d6470", unterstand: "#7d6a45" };

function zeichneGebaeude(g, o, s, winter) {
  const f = o.flaeche, x = f.x * s, y = f.y * s, b = f.breite * s, h = f.hoehe * s, k = s * 0.1;
  const p = o.fortschritt ?? 1;
  g.save();
  g.fillStyle = "rgba(0,0,0,0.28)";
  if (p >= 1) g.fillRect(x + k * 2.5, y + k * 2.5, b - k, h - k);
  if (p < 1) { // Baustelle: Grundriss, gefüllt so weit wie gebaut, dazu Balken
    g.fillStyle = "rgba(150,120,80,0.45)"; g.fillRect(x + k, y + k, b - 2 * k, h - 2 * k);
    g.fillStyle = "#b9975f"; g.fillRect(x + k, y + h - k - (h - 2 * k) * p, b - 2 * k, (h - 2 * k) * p);
    g.strokeStyle = "#5e4428"; g.lineWidth = Math.max(1, s * 0.12); g.setLineDash([s * 0.35, s * 0.2]);
    g.strokeRect(x + k, y + k, b - 2 * k, h - 2 * k);
  } else if (o.art === "unterstand") { // offenes Dach auf Pfosten
    g.fillStyle = DACH.unterstand; g.globalAlpha = 0.85; g.fillRect(x + k, y + k, b - 2 * k, h - 2 * k);
    g.globalAlpha = 1; g.fillStyle = "#3f2c18";
    for (const [px, py] of [[x + k, y + k], [x + b - 3 * k, y + k], [x + k, y + h - 3 * k], [x + b - 3 * k, y + h - 3 * k]]) {
      g.fillRect(px, py, 2 * k, 2 * k);
    }
  } else { // Satteldach von oben: zwei Dachhälften und First
    g.fillStyle = winter ? "#d9e7ee" : DACH[o.art] ?? DACH.haus; g.fillRect(x + k, y + k, b - 2 * k, h - 2 * k);
    g.fillStyle = "rgba(0,0,0,0.22)"; g.fillRect(x + k, y + h / 2, b - 2 * k, h / 2 - k);
    g.strokeStyle = "#2a1f14"; g.lineWidth = Math.max(1, s * 0.08);
    g.strokeRect(x + k, y + k, b - 2 * k, h - 2 * k);
    g.beginPath(); g.moveTo(x + k, y + h / 2); g.lineTo(x + b - k, y + h / 2); g.stroke();
  }
  g.setLineDash([]);
  if (o.art !== "unterstand") { // Tür an der Seite, zu der sie zeigt; verschlossen: Schloss-Punkt
    const t = s * 0.7, d = s * 0.22;
    const [tx, ty, tb, th] = {
      n: [x + b / 2 - t / 2, y, t, d], s: [x + b / 2 - t / 2, y + h - d, t, d],
      w: [x, y + h / 2 - t / 2, d, t], o: [x + b - d, y + h / 2 - t / 2, d, t],
    }[o.tuer] ?? [x + b / 2 - t / 2, y + h - d, t, d];
    g.fillStyle = "#3a2614"; g.fillRect(tx, ty, tb, th);
    if (o.verschlossen) {
      g.fillStyle = "#f0d78c"; g.beginPath(); g.arc(tx + tb / 2, ty + th / 2, s * 0.13, 0, Math.PI * 2); g.fill();
    }
  }
  g.restore();
}

// --- Tageslicht ----------------------------------------------------------------------------

function dunkelheit(stunde) {
  if (stunde >= 22 || stunde < 5) return 0.58;
  if (stunde >= 20) return 0.2 + (stunde - 20) * 0.19; // Abenddämmerung
  if (stunde < 7) return 0.58 - (stunde - 4) * 0.19; // Morgendämmerung
  return 0;
}

const JAHRESZEIT_TOENUNG = {
  Frühling: null,
  Sommer: "rgba(255,230,140,0.05)",
  Herbst: "rgba(200,110,30,0.10)",
  Winter: "rgba(225,235,255,0.22)",
};

// --- Die Karte als Ganzes ------------------------------------------------------------------

// Abstand vom Arbeitsort in Feldern (innen, Zuschlag für jeden zweiten) – 3D-Werte / 2,5 m je Feld
const ARBEITSRING = { holzen: [1.04, 0.4], steine: [0.96, 0.4], sammeln: [1.8, 0.8], werkzeug: [0.96, 0.4] };

export class Karte {
  constructor(canvas) {
    this.canvas = canvas;
    this.g = canvas.getContext("2d");
    this.licht = document.createElement("canvas");
    this.daten = null; // {zeilen, orte}
    this.bewohner = new Map(); // id → {von:{x,y}, nach:{x,y}, seit, daten}
    this.felder = {};
    this.bauten = new Map(); // id → Gebäude aus dem Live-Takt
    this.status = null;
    this.ausgewaehlt = null;
    this.ueber = null;
    this.letzterTakt = null; // performance.now() des letzten Takts (Abstand bei „maximal“)
    this.taktAbstand = 200; // ms, gemessen
    this.farben = new Map();
    this.zoom = 1; // 1 = ganze Karte sichtbar
    this.versatz = { x: 0, y: 0 }; // Bildschirm-Pixel
  }

  setzeKarte(karte) {
    this.daten = karte;
    this.gelaende = gelaendeVorzeichnen(karte.zeilen, this.status?.jahreszeit);
    this.feldkacheln = feldKacheln(karte.zeilen, karte.orte);
    this.groesseAnpassen();
    this.ansichtZuruecksetzen();
  }

  farbeVon(id) {
    if (!this.farben.has(id)) {
      const ton = (id * 137.508) % 360; // goldener Winkel: gut unterscheidbare Farben
      this.farben.set(id, `hsl(${ton}, 55%, 55%)`);
    }
    return this.farben.get(id);
  }

  // Wer tut gerade am selben Ort dasselbe? Platz nach ID – stabil, solange dieselben dort sind
  // (wie _raenge in der 3D-Ansicht, godot/welt/bewohner.gd).
  raenge(liste) {
    const gruppen = new Map();
    for (const b of liste) {
      if (b.lebendig === false || b.ziel === null || b.ziel === undefined) continue;
      const k = `${b.ziel}|${b.taetigkeit}`;
      if (!gruppen.has(k)) gruppen.set(k, []);
      gruppen.get(k).push(b.id);
    }
    this.rang = new Map();
    for (const ids of gruppen.values()) {
      ids.sort((a, b) => a - b);
      ids.forEach((id, i) => this.rang.set(id, [i, ids.length]));
    }
  }

  begehbar(x, y) {
    const zeile = this.daten?.zeilen[Math.floor(y)];
    return zeile === undefined || ".T:#^".includes(zeile[Math.floor(x)] ?? "~");
  }

  // Nur für die Darstellung, wie in der 3D-Ansicht: Arbeitende verteilen sich über die Zellen ihres
  // Feldes, um Holzplatz und Steinbruch steht jeder an seinem Platz im Kreis, Versammelte im Kreis
  // um den Ort, Trinkende am Brunnenrand, Schlafende ums Lagerfeuer. Die Simulation bleibt unberührt.
  dargestelltePosition(b) {
    const o = this.daten?.orte.find((x) => x.id === b.ziel);
    const w = b.id * 2.39996; // goldener Winkel
    const [platz, anzahl] = this.rang?.get(b.id) ?? [0, 1];
    if (o) {
      const mx = o.x + 0.5, my = o.y + 0.5;
      const kreis = (r, winkel = w) => ({ x: mx + Math.cos(winkel) * r, y: my + Math.sin(winkel) * r });
      if ((b.taetigkeit === "schlafen" || b.taetigkeit === "ruhen") && o.art === "schlafplatz")
        return kreis(1.1 + rausch(b.id, 0, 11) * 0.8);
      if (b.taetigkeit === "versammlung") return kreis(1.3 + (b.id % 2) * 0.45);
      if (b.taetigkeit === "verweilen" && o.art === "ostufer")
        return kreis(1.15, platz / anzahl * 2 * Math.PI + 0.25);
      if (b.taetigkeit === "trinken" && o.art === "brunnen") return kreis(0.7 + (b.id % 3) * 0.18);
      if (b.taetigkeit !== "unterwegs" && o.art === "feld") {
        const zellen = (this.feldkacheln ?? []).filter((k) => k.feld === o.id)
          .sort((a, c) => a.y - c.y || a.x - c.x);
        if (zellen.length) {
          // Versetzte Reihen statt senkrechter Schlangen bei geraden Gruppengrößen.
          const z = zellen[Math.floor((platz + 0.15 + 0.7 * rausch(platz, o.id)) / anzahl * zellen.length)];
          return { x: z.x + 0.5 + ((b.id * 0.618) % 1 - 0.5) * 0.7, y: z.y + 0.5 + ((b.id * 0.382) % 1 - 0.5) * 0.7 };
        }
      }
      const ring = ARBEITSRING[b.taetigkeit];
      if (ring && (o.art === "holzplatz" || o.art === "steinbruch")) {
        let [innen, zuschlag] = ring;
        if (o.art === "steinbruch") { innen += 0.4; zuschlag += 0.08; } // die Felsen in der Mitte sind groß
        let winkel = (platz + 0.5) / anzahl * 2 * Math.PI + (o.art === "steinbruch" ? 0.7 : 0.2);
        const r = innen + (platz % 2) * zuschlag;
        let p = kreis(r, winkel);
        for (let v = 0; v < 12 && !this.begehbar(p.x, p.y); v++) { winkel += Math.PI / 6; p = kreis(r, winkel); }
        return p;
      }
    }
    const streu = b.taetigkeit === "unterwegs" ? 0.12 : 0.36;
    return { x: b.x + Math.cos(w) * streu, y: b.y + Math.sin(w) * streu };
  }

  // Auch Besucher und Arbeitende konkurrieren um denselben Platz.
  freierPlatz(b, belegt) {
    const p = this.dargestelltePosition(b);
    if (!b.lebendig || this.imHaus(b) || !this.daten) return p;
    const bauten = [...this.bauten.values()].map(o => o.flaeche);
    const hindernisse = this.daten.orte.filter(o => ["brunnen", "schlafplatz", "lager", "ostufer"].includes(o.art));
    for (let i = 0; i < 180; i++) {
      const w = (b.id + i) * 2.399963, r = Math.sqrt(i) * 0.48;
      const x = p.x + Math.cos(w) * r, y = p.y + Math.sin(w) * r;
      const feld = this.daten.zeilen[Math.floor(y)]?.[Math.floor(x)];
      if (!feld || feld === "~") continue;
      if (bauten.some(f => f && x > f.x - 0.25 && x < f.x + f.breite + 0.25
          && y > f.y - 0.25 && y < f.y + f.hoehe + 0.25)) continue;
      if (hindernisse.some(o => Math.hypot(x - o.x - 0.5, y - o.y - 0.5) < 1.06)) continue;
      if (belegt.some(q => ((x - q.x) / 0.91) ** 2 + ((y - q.y) / 1.2) ** 2 < 1)) continue;
      belegt.push({x, y});
      return {x, y};
    }
    return p;
  }

  // Ein Takt ist eine Simulationsstunde (beim Tempo 1 Tag/Std. 150 s). Die Figuren gleiten bis
  // zum nächsten Takt – bei langsamem Tempo im normalen Schritt und irgendwann während der Stunde
  // losgehend, damit nicht alle zugleich springen (wie in der 3D-Ansicht, figur.gd).
  aktualisiere(takt) {
    const jetzt = performance.now();
    if (this.letzterTakt !== null) this.taktAbstand = jetzt - this.letzterTakt;
    this.letzterTakt = jetzt;
    const tempo = takt.status?.tempo ?? 0;
    const dauer = Math.min(900000, Math.max(120, (tempo > 0 ? 1000 / tempo : this.taktAbstand) * 1.05));
    if (this.daten && this.status?.jahreszeit !== takt.status.jahreszeit)
      this.gelaende = gelaendeVorzeichnen(this.daten.zeilen, takt.status.jahreszeit);
    this.status = takt.status;
    if (takt.felder) this.felder = takt.felder;
    if (takt.bauten) this.bauten = new Map(Object.entries(takt.bauten).map(([id, o]) => [Number(id), o]));
    const gesehen = new Set();
    this.raenge(takt.bewohner);
    const belegt = [];
    for (const b of [...takt.bewohner].sort((a, b) => a.id - b.id)) {
      gesehen.add(b.id);
      const ziel = this.freierPlatz(b, belegt);
      const alt = this.bewohner.get(b.id);
      if (alt && Math.hypot(ziel.x - alt.nach.x, ziel.y - alt.nach.y) < 0.05) {
        alt.daten = b; // gleiches Ziel (Takt ohne Bewegung, z. B. neue Rede): Gang nicht neu ansetzen
        continue;
      }
      const pos = alt ? this.position(alt, jetzt) : ziel;
      const d = Math.hypot(ziel.x - pos.x, ziel.y - pos.y);
      if (!alt || d > 12) { // neu oder zu weit: nicht über die Karte gleiten
        this.bewohner.set(b.id, { von: ziel, nach: ziel, seit: jetzt, dauer: 1, daten: b });
        continue;
      }
      let seit = jetzt, laufzeit = dauer;
      if (dauer > 2000) {
        const tempoGehen = Math.max(GEHEN, d / (dauer * 0.7)); // Felder je ms
        laufzeit = d / tempoGehen;
        seit = jetzt + Math.random() * Math.max(dauer * 0.9 - laufzeit, 0);
      }
      this.bewohner.set(b.id, { von: pos, nach: ziel, seit, dauer: Math.max(laufzeit, 1), daten: b });
    }
    for (const id of [...this.bewohner.keys()]) if (!gesehen.has(id)) this.bewohner.delete(id);
  }

  // Wer in einer fertigen Hütte oder einem Haus schläft, ist drinnen und nicht zu sehen.
  imHaus(b) {
    const o = this.bauten.get(b.ziel);
    return b.lebendig && b.taetigkeit === "schlafen" && o !== undefined && WOHNBAU.has(o.art)
      && o.fortschritt >= 1 && Math.hypot(b.x - (o.flaeche.x + o.flaeche.breite / 2), b.y - (o.flaeche.y + o.flaeche.hoehe / 2)) < 4;
  }

  // Bildschirmposition → Gebäude unter dem Mauszeiger (oder null)
  gebaeudeBei(px, py) {
    const s = this.feldgroesse;
    const wx = (px - this.versatz.x) / this.zoom / s, wy = (py - this.versatz.y) / this.zoom / s;
    for (const [id, { flaeche: f }] of this.bauten) {
      if (wx >= f.x && wx < f.x + f.breite && wy >= f.y && wy < f.y + f.hoehe) return id;
    }
    return null;
  }

  position(eintrag, jetzt) {
    const t = Math.min(1, Math.max(0, (jetzt - eintrag.seit) / eintrag.dauer));
    return { x: eintrag.von.x + (eintrag.nach.x - eintrag.von.x) * t, y: eintrag.von.y + (eintrag.nach.y - eintrag.von.y) * t };
  }

  // --- Ansicht: Größe, Zoom, Verschieben ---------------------------------------------------

  groesseAnpassen() {
    if (!this.daten) return;
    const mitteX = (this.breite / 2 - this.versatz.x) / this.feldgroesse;
    const mitteY = (this.hoehe / 2 - this.versatz.y) / this.feldgroesse;
    const rahmen = this.canvas.parentElement.getBoundingClientRect();
    this.breite = Math.floor(rahmen.width);
    this.hoehe = Math.floor(rahmen.height);
    const b = this.daten.zeilen[0].length, h = this.daten.zeilen.length;
    this.feldgroesse = Math.max(4, Math.min(this.breite / b, this.hoehe / h)); // ganze Karte bei Zoom 1
    this.dpr = window.devicePixelRatio || 1;
    for (const c of [this.canvas, this.licht]) { c.width = this.breite * this.dpr; c.height = this.hoehe * this.dpr; }
    this.canvas.style.width = `${this.breite}px`; this.canvas.style.height = `${this.hoehe}px`;
    if (Number.isFinite(mitteX) && Number.isFinite(mitteY)) {
      this.versatz.x = this.breite / 2 - mitteX * this.feldgroesse;
      this.versatz.y = this.hoehe / 2 - mitteY * this.feldgroesse;
    }
    this.begrenzen();
  }

  dorfZeigen() {
    if (!this.daten) return;
    const punkte = this.daten.orte.filter(o => ["lager", "brunnen", "schlafplatz"].includes(o.art));
    if (this.daten.orte.some(o => o.art === "ostufer")) {
      punkte.push(...this.daten.orte.filter(o => ["ostufer", "steinbruch"].includes(o.art)));
    }
    for (const e of this.bewohner.values()) if (e.daten.lebendig) punkte.push(e.nach);
    this.ausschnittZeigen(punkte);
  }

  ostuferZeigen() {
    if (!this.daten) return;
    const punkte = [];
    this.daten.zeilen.forEach((zeile, y) => {
      const x = zeile.indexOf("=");
      if (x >= 0) punkte.push({ x, y });
    });
    const ost = this.daten.orte.find(o => o.art === "ostufer");
    if (ost) {
      punkte.push({ x: ost.x + 9, y: ost.y + 7 });
    } else if (punkte.length) {
      // Auch alte Welten mit nur einer Brücke haben ein rechtes Ufer.
      punkte.push({ x: this.daten.zeilen[0].length - 1, y: punkte[0].y });
    }
    this.ausschnittZeigen(punkte);
  }

  ausschnittZeigen(punkte) {
    if (!punkte.length) return this.ansichtZuruecksetzen();
    const x = punkte.map(p => p.x), y = punkte.map(p => p.y);
    const breite = Math.max(30, Math.max(...x) - Math.min(...x) + 10);
    const hoehe = Math.max(25, Math.max(...y) - Math.min(...y) + 12);
    this.zoom = Math.max(1, Math.min(3, this.breite / breite / this.feldgroesse,
      this.hoehe / hoehe / this.feldgroesse));
    this.versatz.x = this.breite / 2 - (Math.min(...x) + Math.max(...x)) / 2 * this.feldgroesse * this.zoom;
    this.versatz.y = this.hoehe / 2 - (Math.min(...y) + Math.max(...y)) / 2 * this.feldgroesse * this.zoom;
    this.begrenzen();
  }

  ansichtZuruecksetzen() {
    this.zoom = 1;
    const welt = this.weltGroesse();
    this.versatz = { x: (this.breite - welt.b) / 2, y: (this.hoehe - welt.h) / 2 };
  }

  weltGroesse() {
    return { b: this.daten.zeilen[0].length * this.feldgroesse, h: this.daten.zeilen.length * this.feldgroesse };
  }

  begrenzen() { // Karte nicht ganz aus dem Bild schieben
    if (!this.daten) return;
    const welt = this.weltGroesse(), z = this.zoom;
    const rand = 60;
    const minX = Math.min((this.breite - welt.b * z) / 2, this.breite - welt.b * z - rand);
    const maxX = Math.max((this.breite - welt.b * z) / 2, rand);
    const minY = Math.min((this.hoehe - welt.h * z) / 2, this.hoehe - welt.h * z - rand);
    const maxY = Math.max((this.hoehe - welt.h * z) / 2, rand);
    this.versatz.x = Math.min(maxX, Math.max(minX, this.versatz.x));
    this.versatz.y = Math.min(maxY, Math.max(minY, this.versatz.y));
  }

  zoomen(faktor, px, py) { // um den Punkt (px, py) auf dem Bildschirm
    const neu = Math.min(5, Math.max(1, this.zoom * faktor));
    this.versatz.x = px - (px - this.versatz.x) * (neu / this.zoom);
    this.versatz.y = py - (py - this.versatz.y) * (neu / this.zoom);
    this.zoom = neu;
    this.begrenzen();
  }

  zentriereAuf(id, mindestZoom = 2.5) { // Ansicht auf einen Bewohner richten
    const e = this.bewohner.get(id);
    if (!e) return;
    const p = this.position(e, performance.now()), s = this.feldgroesse;
    this.zoom = Math.max(this.zoom, mindestZoom);
    this.versatz.x = this.breite / 2 - p.x * s * this.zoom;
    this.versatz.y = this.hoehe / 2 - p.y * s * this.zoom;
    this.begrenzen();
  }

  verschieben(dx, dy) {
    this.versatz.x += dx; this.versatz.y += dy;
    this.begrenzen();
  }

  // Bildschirmposition → Bewohner unter dem Mauszeiger (oder null)
  bewohnerBei(px, py) {
    const s = this.feldgroesse, jetzt = performance.now();
    const wx = (px - this.versatz.x) / this.zoom, wy = (py - this.versatz.y) / this.zoom;
    let bester = null, abstand = (Math.max(s * 0.7, 8 / this.zoom)) ** 2;
    for (const [id, e] of this.bewohner) {
      if (!e.daten.lebendig || this.imHaus(e.daten)) continue;
      const p = this.position(e, jetzt);
      const d = (p.x * s - wx) ** 2 + (p.y * s - wy) ** 2;
      if (d < abstand) { abstand = d; bester = id; }
    }
    return bester;
  }

  // --- Zeichnen ------------------------------------------------------------------------------

  zeichne(zeit) {
    if (!this.daten || !this.status) return;
    const g = this.g, s = this.feldgroesse, z = this.zoom, dpr = this.dpr;
    const welt = this.weltGroesse();
    const { jahreszeit, wetter } = this.status;
    const halb = (wetter?.tageslicht ?? 14) / 2;
    const stunde = 13 + Math.max(-1.3, Math.min(1.3, (this.status.stunde - 13) / halb)) * 7;

    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.fillStyle = "#112722";
    g.fillRect(0, 0, this.breite, this.hoehe);
    g.setTransform(dpr * z, 0, 0, dpr * z, dpr * this.versatz.x, dpr * this.versatz.y);

    g.imageSmoothingEnabled = z * s < KACHEL * 1.5; // nah dran: scharfe Kacheln
    g.drawImage(this.gelaende, 0, 0, welt.b, welt.h);
    for (const k of this.feldkacheln) zeichneFeldKachel(g, k, s, jahreszeit, this.felder[k.feld]);

    const toenung = JAHRESZEIT_TOENUNG[jahreszeit];
    if (toenung) { g.fillStyle = toenung; g.fillRect(0, 0, welt.b, welt.h); }

    for (const o of this.bauten.values()) zeichneGebaeude(g, o, s, jahreszeit === "Winter");
    for (const o of this.daten.orte) zeichneOrt(g, o, s, stunde, zeit);
    this.zeichneBewohner(g, s, zeit);
    this.zeichneLicht(welt, stunde, zeit);
    this.zeichneWetter(zeit);

    const schilder = [];
    // Namensschilder über allem, ab genügend Vergrößerung
    if (s * z >= 9) {
      for (const [id, o] of this.daten.orte.map((o) => [o.id, o])) {
        if (s * z < 13 && !["brunnen", "ostufer", "steinbruch"].includes(o.art)) continue;
        if (o.art !== "feld" && !this.bauten.has(id)) zeichneSchild(g, o.name, (o.x + 0.5) * s, (o.y + 0.5) * s, s, z, schilder);
      }
    }
    if (s * z >= 13) {
      for (const o of this.bauten.values()) {
        const f = o.flaeche, zusatz = o.fortschritt < 1 ? ` · im Bau ${Math.floor(o.fortschritt * 100)} %` : "";
        zeichneSchild(g, o.name + zusatz, (f.x + f.breite / 2) * s, (f.y + f.hoehe - 0.8) * s, s, z, schilder);
      }
    }
  }

  zeichneBewohner(g, s, zeit) {
    const jetzt = performance.now(), r = Math.max(4 / this.zoom, s * 0.42);
    const reihenfolge = [...this.bewohner].sort((a, b) => a[1].nach.y - b[1].nach.y); // hinten zuerst
    for (const [id, e] of reihenfolge) {
      const b = e.daten;
      if (!b.lebendig) { this.zeichneGrab(g, e.nach.x * s, e.nach.y * s, r, id === this.ausgewaehlt, zeit); continue; }
      if (this.imHaus(b) && id !== this.ausgewaehlt) continue;
      const p = this.position(e, jetzt), cx = p.x * s, cy = p.y * s;
      const schlaeft = b.taetigkeit === "schlafen" || b.taetigkeit === "ruhen";
      g.save();
      g.globalAlpha = schlaeft ? 0.75 : 1;
      if (id === this.ausgewaehlt) { // goldener Ring wie im Zielbild
        const puls = 1 + 0.12 * Math.sin(zeit / 250);
        g.strokeStyle = "#f0d78c"; g.lineWidth = Math.max(1.5, r * 0.25);
        g.shadowColor = "#f0d78c"; g.shadowBlur = 10;
        g.beginPath(); g.ellipse(cx, cy + r * 0.6, r * 1.7 * puls, r * 0.95 * puls, 0, 0, Math.PI * 2); g.stroke();
        g.shadowBlur = 0;
      }
      g.fillStyle = "rgba(0,0,0,0.3)";
      g.beginPath(); g.ellipse(cx + r * 0.15, cy + r * 0.85, r * 0.9, r * 0.4, 0, 0, Math.PI * 2); g.fill();
      g.save();
      g.translate(cx, cy); g.scale(r, r);
      const tanzt = ["feiern", "tanzen", "spielen"].includes(b.taetigkeit);
      const takt = zeit / 225 + id;
      if (tanzt) { g.translate(0.13 * Math.sin(takt), -0.26 * Math.abs(Math.cos(takt))); g.rotate(Math.sin(takt) * 0.17); }
      if (b.taetigkeit === "musizieren") {
        g.fillStyle = "#ffda88"; g.font = "bold 1.5px sans-serif";
        g.fillText("♪", 0.6, -1.6 + Math.sin(takt) * 0.25);
      }
      if (["handwerk", "bauen", "holzen", "steine", "ernten", "säen"].includes(b.taetigkeit))
        g.rotate(0.15 * Math.sin(takt * 1.6));
      const bewegt = jetzt >= e.seit && jetzt < e.seit + e.dauer;
      const schritt = bewegt ? Math.sin(zeit / 130 + id) * 0.18 : 0;
      g.fillStyle = "#382d23";
      g.fillRect(-0.55, 0.42 + schritt, 0.42, 0.65);
      g.fillRect(0.13, 0.42 - schritt, 0.42, 0.65);
      g.translate(0, schlaeft ? 0.12 : Math.abs(schritt) * -0.6);
      g.strokeStyle = id === this.ueber ? "#fff" : "#382d23"; g.lineWidth = 0.13;
      g.fillStyle = this.farbeVon(id);
      g.beginPath(); g.roundRect(-0.73, -0.43, 1.46, 1.21, [0.55, 0.55, 0.2, 0.2]); g.fill(); g.stroke();
      g.fillStyle = "#31221966"; g.fillRect(-0.66, 0.36, 1.32, 0.15);
      g.fillStyle = ["#edb981", "#f7cda1", "#c98f64", "#eab08c"][id % 4];
      g.beginPath(); g.arc(0, -0.79, 0.63, 0, Math.PI * 2); g.fill(); g.stroke();
      g.fillStyle = b.alter >= 60 ? "#c9c4b8" : ["#573829", "#d4974b", "#452f28", "#a24f2e"][id % 4];
      g.beginPath(); g.arc(0, -0.82, 0.65, Math.PI * 0.95, Math.PI * 2.06);
      g.lineTo(0.22, -1.06); g.lineTo(-0.05, -0.84); g.fill(); g.stroke();
      g.fillStyle = "#382d23";
      for (const x of [-0.28, 0.16]) g.fillRect(x, -0.71, 0.13, schlaeft ? 0.065 : 0.19);
      g.restore();
      if (b.krankheit > 0) {
        g.strokeStyle = "rgba(140,200,90,0.9)"; g.lineWidth = Math.max(1, r * 0.25);
        g.beginPath(); g.arc(cx, cy, r * 1.35, 0, Math.PI * 2); g.stroke();
      }
      if (b.taetigkeit === "reden") { // Sprechblase
        const bx = cx + r * 0.9, by = cy - r * 2.2, bw = r * 1.8, bh = r * 1.2;
        g.fillStyle = "rgba(255,255,255,0.92)"; g.strokeStyle = "#2a1f14"; g.lineWidth = Math.max(0.8, r * 0.12);
        g.beginPath(); g.roundRect(bx - bw / 2, by - bh / 2, bw, bh, bh * 0.4); g.fill(); g.stroke();
        g.beginPath(); g.moveTo(bx - bw * 0.2, by + bh / 2); g.lineTo(bx - bw * 0.35, by + bh); g.lineTo(bx, by + bh / 2); g.fill();
        g.fillStyle = "#2a1f14";
        for (let i = -1; i <= 1; i++) { g.beginPath(); g.arc(bx + i * bw * 0.25, by, r * 0.11, 0, Math.PI * 2); g.fill(); }
      }
      if (schlaeft && s * this.zoom >= 8) {
        g.fillStyle = "#cfe0ff"; g.font = `bold ${r * 1.4}px sans-serif`;
        g.fillText("z", cx + r * 0.7, cy - r * 1.5 - r * 0.3 * Math.sin(zeit / 400 + id));
      }
      g.restore();
    }
  }

  zeichneGrab(g, cx, cy, r, ausgewaehlt, zeit) { // kleines Grabkreuz, wo jemand starb
    g.save();
    if (ausgewaehlt) {
      g.strokeStyle = "#f0d78c"; g.lineWidth = Math.max(1.5, r * 0.25);
      g.beginPath(); g.ellipse(cx, cy + r * 0.6, r * 1.6, r * 0.9, 0, 0, Math.PI * 2); g.stroke();
    }
    g.fillStyle = "rgba(60,45,30,0.6)";
    g.beginPath(); g.ellipse(cx, cy + r * 0.7, r * 0.9, r * 0.35, 0, 0, Math.PI * 2); g.fill();
    g.fillStyle = "#c8c0b0"; g.strokeStyle = "#4a4035"; g.lineWidth = Math.max(0.8, r * 0.12);
    const b = r * 0.28;
    g.beginPath();
    g.rect(cx - b / 2, cy - r * 1.1, b, r * 1.8);
    g.rect(cx - r * 0.55, cy - r * 0.6, r * 1.1, b);
    g.fill(); g.stroke();
    g.restore();
  }

  zeichneWetter(zeit) {
    const w = this.status.wetter;
    if (!w || w.art === "Klar") return;
    const g = this.g, b = this.breite, h = this.hoehe;
    g.save();
    g.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
    g.fillStyle = { Nebel: "#d0e1e553", Regen: "#2037513e", Schnee: "#e1eff722",
      Bewölkt: "#36435422", Dürre: "#df982c2e" }[w.art] ?? "transparent";
    g.fillRect(0, 0, b, h);
    const schnee = w.art === "Schnee";
    if (schnee || w.art === "Regen") {
      g.strokeStyle = schnee ? "#ffffffdb" : "#b7dffc80";
      g.lineWidth = schnee ? 2.4 : 1;
      g.lineCap = "round";
      g.beginPath();
      for (let i = 0; i < Math.min(780, b * h / 1200); i++) {
        const t = zeit * (0.7 + rausch(i, 1) * 0.6);
        const x = (rausch(i, 2) * b + t * w.wind * (schnee ? 0.025 : 0.13)
          + (schnee ? 10 * Math.sin(i + t / 700) : 0) + b) % b;
        const y = (rausch(i, 3) * h + t * (schnee ? 0.044 : 0.52)) % h;
        g.moveTo(x, y); g.lineTo(x + (schnee ? 0 : 3 * w.wind), y + (schnee ? 0.9 : 11));
      }
      g.stroke();
    }
    g.restore();
  }

  zeichneLicht(welt, stunde, zeit) {
    const d = dunkelheit(stunde), g = this.g, s = this.feldgroesse;
    if (stunde >= 18 && stunde < 21) { g.fillStyle = "rgba(255,150,60,0.10)"; g.fillRect(0, 0, welt.b, welt.h); }
    if (d <= 0) return;
    const l = this.licht.getContext("2d");
    l.setTransform(1, 0, 0, 1, 0, 0);
    l.globalCompositeOperation = "source-over";
    l.clearRect(0, 0, this.licht.width, this.licht.height);
    l.setTransform(g.getTransform()); // gleiche Ansicht wie die Karte
    l.fillStyle = `rgba(8,12,35,${d})`;
    l.fillRect(0, 0, welt.b, welt.h);
    l.globalCompositeOperation = "destination-out"; // Lichtkreise ausstanzen
    const lichter = this.daten.orte.filter(o => ["schlafplatz", "ostufer"].includes(o.art)).map(o => {
      const laterne = o.art === "ostufer";
      return { cx: (o.x + 0.5) * s, cy: (o.y + 0.5 - (laterne ? ORT_SYMBOL_GROESSE : 0)) * s,
        rad: s * (laterne ? 2.7 : 4.5 + 0.3 * Math.sin(zeit / 120)) };
    });
    for (const { cx, cy, rad } of lichter) {
      const verlauf = l.createRadialGradient(cx, cy, 0, cx, cy, rad);
      verlauf.addColorStop(0, "rgba(0,0,0,0.95)"); verlauf.addColorStop(1, "rgba(0,0,0,0)");
      l.fillStyle = verlauf; l.fillRect(cx - rad, cy - rad, rad * 2, rad * 2);
    }
    g.save();
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.drawImage(this.licht, 0, 0);
    g.restore();
    // Licht an der Tür, wo jemand drinnen schläft
    const bewohnt = new Set([...this.bewohner.values()].filter((e) => this.imHaus(e.daten)).map((e) => e.daten.ziel));
    for (const id of bewohnt) {
      const f = this.bauten.get(id).flaeche, cx = (f.x + f.breite / 2) * s, cy = (f.y + f.hoehe / 2) * s, rad = s * 2.2;
      const v = g.createRadialGradient(cx, cy, 0, cx, cy, rad);
      v.addColorStop(0, `rgba(255,190,90,${0.6 * d})`); v.addColorStop(1, "rgba(255,190,90,0)");
      g.fillStyle = v; g.fillRect(cx - rad, cy - rad, rad * 2, rad * 2);
    }
    for (const { cx, cy, rad } of lichter) {
      const v = g.createRadialGradient(cx, cy, 0, cx, cy, rad);
      v.addColorStop(0, `rgba(255,150,50,${0.25 * d})`); v.addColorStop(1, "rgba(255,150,50,0)");
      g.fillStyle = v; g.fillRect(cx - rad, cy - rad, rad * 2, rad * 2);
    }
  }
}
