"""Vergleich der ersten 90 Tage: Abnahme 7.5 (vorher, Stand 200798d) und nach den Neutralitäts-Änderungen (094b3b7).

    ../../.venv/bin/python -I vergleich.py ../abnahme-0.3/jahr/welt.db lauf/welt.db > vergleich.md

Gemessen wird, wie sich Beziehungen und Gespräche entwickeln – nicht, ob das Ergebnis „gut“ ist.
"""

import json
import re
import sqlite3
import sys
import zlib
from collections import Counter

TAGE = 90
ENDE = TAGE * 24
STICHTAGE = (15, 30, 45, 60, 75, 90)


def json_aus(text):
    try:
        return json.loads(text[text.index("{"):text.rindex("}") + 1])
    except (ValueError, AttributeError):
        return None


def anteile(z: Counter, schluessel) -> str:
    n = sum(z.values()) or 1
    return " · ".join(f"{k} {100 * z[k] / n:.0f} %" for k in schluessel) + f" (n = {sum(z.values())})"


def auswerten(pfad):
    db = sqlite3.connect(f"file:{pfad}?mode=ro", uri=True)
    r = {}
    werte = {t // 24 + 1: json.loads(w) for t, w in db.execute("SELECT tick, werte FROM messwerte WHERE tick < ?", (ENDE,))}
    r["verlauf"] = {d: (werte[d]["zuneigung"], werte[d]["vertrauen"]) for d in STICHTAGE if d in werte}
    eindruck, vertrauen, abend, eroeffnung = Counter(), Counter(), Counter(), Counter()
    zeilen = Counter()
    for zweck, anfrage, antwort in db.execute(
            "SELECT zweck, anfrage, antwort FROM ki_anfragen WHERE erfolg = 1 AND tick < ? "
            "AND zweck IN ('gespraech', 'rueckblick', 'tagesplan')", (ENDE,)):
        d = json_aus(antwort or "")
        nutzer = json.loads(zlib.decompress(anfrage))[-1]["content"]
        for zeile in nutzer.split("\n"):
            if re.match(r"- \((heute|gestern|vor \d+ Tagen)\) ", zeile):
                zeilen["Rückblick" if ") Rückblick:" in zeile else "anderes"] += 1
        if not d:
            continue
        if zweck == "gespraech" and "eindruck" in d:
            eindruck[str(d["eindruck"])] += 1
            vertrauen[str(d.get("vertrauen"))] += 1
        elif zweck == "gespraech" and "sagen" in d and "antwort" not in d:
            eroeffnung["geschwiegen" if d["sagen"] in (None, "", "null") else "gesprochen"] += 1
        elif zweck == "rueckblick":
            for m in d.get("meinungen") or []:
                if isinstance(m, dict):
                    abend[str(m.get("zuneigung"))] += 1
    r["eindruck"] = anteile(eindruck, ("freundlich", "neutral", "unfreundlich"))
    r["vertrauen"] = anteile(vertrauen, ("mehr", "gleich", "weniger"))
    r["abend"] = anteile(abend, ("mehr", "gleich", "weniger"))
    r["eroeffnung"] = anteile(eroeffnung, ("gesprochen", "geschwiegen"))
    r["rueckblick_zeilen"] = f"{100 * zeilen['Rückblick'] / (sum(zeilen.values()) or 1):.0f} %"
    r["gespraeche"] = db.execute("SELECT COUNT(*) FROM ereignisse WHERE art = 'gespraech' AND tick < ?", (ENDE,)).fetchone()[0]
    r["verschlossen"] = db.execute("SELECT COUNT(*) FROM erinnerungen WHERE tick < ? AND text LIKE 'Ich wollte%verschlossen%'",
                                   (ENDE,)).fetchone()[0]
    r["kosten"], r["anfragen"] = db.execute("SELECT SUM(kosten), COUNT(*) FROM ki_anfragen WHERE tick < ?", (ENDE,)).fetchone()
    r["lebend"] = werte[max(werte)]["lebend"]
    return r


def main():
    vorher, nachher = auswerten(sys.argv[1]), auswerten(sys.argv[2])
    print(f"# Vergleich der ersten {TAGE} Tage\n")
    print("Vorher: Abnahme 7.5 (Stand 200798d) · Nachher: nach den Neutralitäts-Änderungen (094b3b7). "
          "Gleicher Startwert, gleiches Modell, gleicher Leitsatz.\n")
    print("## Zuneigung und Vertrauen im Schnitt aller Paare (−1 … 1)\n")
    print("| Tag | Zuneigung vorher | nachher | Vertrauen vorher | nachher |\n| ---: | ---: | ---: | ---: | ---: |")
    for d in STICHTAGE:
        a, b = vorher["verlauf"].get(d, (None, None)), nachher["verlauf"].get(d, (None, None))
        print(f"| {d} | {a[0]} | {b[0]} | {a[1]} | {b[1]} |")
    print("\n## Gespräche und Rückblicke\n")
    print("| | vorher | nachher |\n| --- | --- | --- |")
    for k, name in (("gespraeche", "Gespräche"), ("eroeffnung", "Eröffnung"), ("eindruck", "Eindruck nach Gespräch"),
                    ("vertrauen", "Vertrauen nach Gespräch"), ("abend", "Abendmeinungen (Zuneigung)"),
                    ("rueckblick_zeilen", "Rückblicke unter den Erinnerungszeilen"),
                    ("verschlossen", "Erinnerungen „verschlossen“"), ("lebend", "Lebend am Ende"),
                    ("anfragen", "Anfragen")):
        print(f"| {name} | {vorher[k]} | {nachher[k]} |")
    print(f"| Kosten | {vorher['kosten']:.2f} $ | {nachher['kosten']:.2f} $ |")


if __name__ == "__main__":
    main()
