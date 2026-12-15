"""Auswertung der Abnahme Phase 4: KI-Jahr gegen Regel-Jahr (gleicher Startwert, gleiche Dürre).

    ../../.venv/bin/python auswertung.py ki.db regeln.db > auswertung.md
"""

import json
import sqlite3
import statistics
import sys
from collections import Counter

STICHTAGE = (1, 60, 91, 120, 151, 181, 240, 270, 300, 361)  # 361 = Neujahr danach


def lesen(pfad):
    db = sqlite3.connect(pfad)
    db.row_factory = sqlite3.Row
    return db


def tag(tick):
    return tick // 24 + 1


def jahreszeit(t):
    return ("Frühling", "Sommer", "Herbst", "Winter")[min(3, (t - 1) % 360 // 90)]


def welt_teil(name, db):
    z = []
    mess = {tag(m["tick"]): json.loads(m["werte"]) for m in db.execute("SELECT * FROM messwerte")}
    bew = list(db.execute("SELECT * FROM bewohner"))
    tote = [b for b in bew if not b["lebendig"]]
    z.append(f"### {name}\n")
    z.append(f"- Überlebt: **{len(bew) - len(tote)} von {len(bew)}**")
    for b in tote:
        z.append(f"  - {b['name']} † Tag {tag(b['todestick'])}: {b['todesursache']}")
    z.append("\n| Tag | Jahreszeit | lebend | Nahrung | Holz | Sättigung Ø | Gesundheit min | krank |")
    z.append("| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |")
    for t in STICHTAGE:
        m = mess.get(t)
        if m:
            z.append(f"| {t} | {jahreszeit(t) if t <= 360 else 'Neujahr'} | {m['lebend']:.0f} | "
                     f"{m['nahrung']:.0f} | {m['holz']:.0f} | {m['saettigung']:.0f} | "
                     f"{m['gesundheit_min']:.0f} | {m['kranke']:.0f} |")
    tiefst = min(mess.items(), key=lambda kv: kv[1]["nahrung"])
    z.append(f"\nTiefster Nahrungsvorrat: {tiefst[1]['nahrung']:.0f} Portionen an Tag {tiefst[0]}.")
    hunger = sum(1 for e in db.execute("SELECT text FROM ereignisse WHERE art='beduerfnis'")
                 if "hungert" in e["text"])
    z.append(f"Meldungen „hungert“: {hunger}.")
    arten = Counter(e["art"] for e in db.execute("SELECT art FROM ereignisse"))
    z.append("Ereignisse: " + ", ".join(f"{a} {n}" for a, n in arten.most_common()) + ".\n")
    return "\n".join(z)


def ki_teil(db):
    z = ["### KI: Kosten und Anfragen\n"]
    rows = list(db.execute("SELECT * FROM ki_anfragen"))
    if not rows:
        return "Keine KI-Anfragen.\n"
    kosten = sum(r["kosten"] for r in rows)
    tage = (max(r["tick"] for r in rows) + 1) / 24
    ok = [r for r in rows if r["erfolg"]]
    dauer = sorted(r["dauer"] for r in ok)
    z.append(f"- Anfragen: **{len(rows)}**, davon fehlgeschlagen {len(rows) - len(ok)} "
             f"({(len(rows) - len(ok)) / len(rows):.1%}); genutzt {sum(r['genutzt'] is not None for r in rows)}")
    z.append(f"- Kosten: **{kosten:.4f} $** für {tage:.0f} Tage → {kosten / tage:.5f} $ je Simulationstag")
    z.append(f"- Tokens: {sum(r['tokens_ein'] for r in rows):,} hinein, {sum(r['tokens_aus'] for r in rows):,} heraus"
             .replace(",", "."))
    z.append(f"- Antwortzeit: Median {statistics.median(dauer):.1f} s, 95 % unter "
             f"{dauer[int(len(dauer) * 0.95)]:.1f} s, längste {dauer[-1]:.1f} s")
    z.append("\n| Zweck | Anfragen | fehlgeschlagen | Kosten $ | Tokens ein Ø |")
    z.append("| --- | ---: | ---: | ---: | ---: |")
    for zweck in sorted({r["zweck"] for r in rows}):
        rs = [r for r in rows if r["zweck"] == zweck]
        z.append(f"| {zweck} | {len(rs)} | {sum(not r['erfolg'] for r in rs)} | "
                 f"{sum(r['kosten'] for r in rs):.4f} | {statistics.mean(r['tokens_ein'] for r in rs):.0f} |")
    fehler = Counter((r["fehler"] or "")[:60] for r in rows if not r["erfolg"])
    if fehler:
        z.append("\nFehlerarten: " + "; ".join(f"{f} ({n}×)" for f, n in fehler.most_common(5)))
    return "\n".join(z) + "\n"


def verhalten_teil(db):
    z = ["### KI: Verhalten\n"]
    plaene = []
    for r in db.execute("SELECT tick, antwort FROM ki_anfragen WHERE zweck='tagesplan' AND erfolg=1"):
        try:
            d = json.loads(r["antwort"][r["antwort"].index("{"):r["antwort"].rindex("}") + 1])
        except (ValueError, TypeError):
            continue
        plaene.append((jahreszeit(tag(r["tick"])), tag(r["tick"]), d))
    z.append("Tagespläne je Jahreszeit (Arbeit laut KI, Anteil „sparsam essen“):\n")
    z.append("| Jahreszeit | Pläne | häufigste Arbeiten | sparsam |")
    z.append("| --- | ---: | --- | ---: |")
    for jz in ("Frühling", "Sommer", "Herbst", "Winter"):
        ps = [d for j, _, d in plaene if j == jz]
        if not ps:
            continue
        arbeiten = Counter(str(d.get("arbeit")).lower() for d in ps).most_common(4)
        sparsam = sum("sparsam" in str(d.get("essen", "")).lower() for d in ps) / len(ps)
        z.append(f"| {jz} | {len(ps)} | {', '.join(f'{a} {n}' for a, n in arbeiten)} | {sparsam:.0%} |")
    duerre = [d for _, t, d in plaene if 91 <= t <= 150]
    vorher = [d for _, t, d in plaene if 31 <= t <= 90]
    if duerre and vorher:
        def anteil(ps):
            return sum("sparsam" in str(d.get("essen", "")).lower() for d in ps) / len(ps)
        z.append(f"\nSparsam essen: Tag 31–90 {anteil(vorher):.0%}, während der Dürre (Tag 91–150) "
                 f"{anteil(duerre):.0%}.")

    gespraeche = list(db.execute("SELECT tick, text, daten FROM ereignisse WHERE art='gespraech'"))
    eindruecke = Counter()
    for g in gespraeche:
        d = json.loads(g["daten"])
        eindruecke.update([d.get("eindruck_a"), d.get("eindruck_b")])
    z.append(f"\nGespräche: **{len(gespraeche)}** ({len(gespraeche) / 360:.1f} je Tag); Eindrücke: "
             + ", ".join(f"{k} {v}" for k, v in eindruecke.most_common()))

    ziele = list(db.execute("SELECT tick, text, daten FROM ereignisse WHERE art='ziel' ORDER BY tick"))
    z.append(f"\nZielwechsel: **{len(ziele)}** (nach Jahreszeit: "
             + ", ".join(f"{k} {v}" for k, v in Counter(jahreszeit(tag(e['tick'])) for e in ziele).items()) + ")")
    for e in ziele[:: max(1, len(ziele) // 8)][:8]:
        vorher = json.loads(e["daten"]).get("vorher", "")
        z.append(f"- Tag {tag(e['tick'])}: {e['text']}" + (f" *(vorher: {vorher})*" if vorher else ""))

    werte = []
    for b in db.execute("SELECT name, beziehungen FROM bewohner"):
        for r in json.loads(b["beziehungen"]).values():
            werte.append((r["zuneigung"], r["vertrauen"]))
    if werte:
        z.append(f"\nBeziehungen: {len(werte)} gerichtete Paare (von 380 möglichen); Zuneigung Ø "
                 f"{statistics.mean(w[0] for w in werte):+.2f}, Vertrauen Ø {statistics.mean(w[1] for w in werte):+.2f}; "
                 f"abgeneigt (< −0,1): {sum(w[0] < -0.1 for w in werte)}, zugeneigt (> 0,1): {sum(w[0] > 0.1 for w in werte)}")
    return "\n".join(z) + "\n"


def beispiele_teil(db):
    z = ["### Beispiele\n"]
    for tick_von, titel in ((0, "Erster Tag"), (95 * 24, "Dürre, Tag 96"), (200 * 24, "Herbst, Tag 201"),
                            (300 * 24, "Winter, Tag 301")):
        r = db.execute("SELECT e.text, b.name FROM erinnerungen e JOIN bewohner b ON b.id = e.bewohner "
                       "WHERE e.art='rueckblick' AND e.tick >= ? ORDER BY e.tick, e.bewohner LIMIT 2",
                       (tick_von,)).fetchall()
        g = db.execute("SELECT text FROM ereignisse WHERE art='gespraech' AND tick >= ? ORDER BY tick LIMIT 1",
                       (tick_von,)).fetchone()
        z.append(f"**{titel}**")
        for x in r:
            z.append(f"- {x['name']}, {x['text']}")
        if g:
            z.append(f"- Gespräch: {g['text']}")
        z.append("")
    return "\n".join(z)


def main():
    ki, regeln = lesen(sys.argv[1]), lesen(sys.argv[2])
    print(welt_teil("Mit KI (Qwen 3.7 Flash)", ki))
    print(welt_teil("Nur Regeln (Vergleich)", regeln))
    print(ki_teil(ki))
    print(verhalten_teil(ki))
    print(beispiele_teil(ki))


if __name__ == "__main__":
    main()
