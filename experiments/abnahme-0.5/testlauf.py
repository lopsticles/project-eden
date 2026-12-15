"""Abnahme Phase 8 ohne Kosten: 20 Bewohner mit dem Test-Modell, 3 Jahre, danach Nachspiel.

    ../../.venv/bin/python -I testlauf.py lauf/welt.db [Tage] > ergebnis.md

Das Test-Modell antwortet fest; damit Familien entstehen, schlägt es eine Partnerschaft vor, sobald
es keine hat, wünscht sich ein Kind, sobald es angeboten wird, und wählt Namen. Geprüft wird, ob die
Mechanik über lange Zeit trägt (Partnerschaft, Schwangerschaft, Geburt, Aufwachsen, Fertigkeiten,
Nachspiel) – nicht, was echte KI-Bewohner daraus machen.
"""

import json
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from eden.config import DEFAULTS
from eden.gateway.anbieter import TestModell, testantwort
from eden.ki_einrichtung import einrichten
from eden.nachspiel import nachspielen
from eden.simulation import kalender
from eden.simulation.erschaffung import neue_welt
from eden.simulation.schleife import Simulation
from eden.speicher import ereignisse_lesen, laden, speichern

TAGE = 3 * 360
NAMEN = ("Alrik", "Berta", "Cedric", "Agnes", "Otto", "Emma")


def antwort(a):
    d = testantwort(a)
    if a.zweck == "tagesplan":
        text = a.nachrichten[-1]["content"]
        namen = [n for n in NAMEN if n in text]
        if '"partnerschaft"' in text and "Du lebst in einer Partnerschaft" not in text:
            d["partnerschaft"] = {"art": "vorschlagen", "wen": namen[(a.bewohner or 0) % len(namen)]}
        if '"kind"' in text:
            d["kind"] = True
        if '"kindname"' in text:
            d["kindname"] = {"w": "Klara", "m": "Jakob"}
        if '"lehren"' in text:
            d["lehren"] = namen[((a.bewohner or 0) + 1) % len(namen)]
    return json.dumps(d, ensure_ascii=False)


def main():
    pfad = Path(sys.argv[1])
    tage = int(sys.argv[2]) if len(sys.argv) > 2 else TAGE
    pfad.parent.mkdir(parents=True, exist_ok=True)
    for alt in [*pfad.parent.glob(pfad.name + "*"), *pfad.parent.glob("nachspiel.db*")]:
        alt.unlink()  # auch ein altes Nachspiel – sonst hängt das neue daran an
    w = neue_welt(DEFAULTS["welt"])
    config = {**DEFAULTS, "ki": {**DEFAULTS["ki"], "standard": "test", "warten_s": 1.0},
              "anbieter": {"test": {"art": "test"}}}
    speichern(w, pfad)
    systeme, gateway, d = einrichten(w, config, pfad)
    gateway.anbieter["test"] = TestModell(antworten=antwort)
    beginn = time.time()
    koennen_vorher = {b.id: dict(b.fertigkeiten) for b in w.bewohner.values()}
    Simulation(w, systeme).laufen(tage * w.ticks_pro_tag, pfad)
    d.abschliessen(w)
    speichern(w, pfad)
    gateway.schliessen()
    dauer = time.time() - beginn
    w = laden(pfad)
    arten = Counter(e.art for e in ereignisse_lesen(pfad))
    stand = Counter(e.daten.get("stand") for e in ereignisse_lesen(pfad) if e.art == "partnerschaft")
    kinder = [b for b in w.bewohner.values() if b.eltern]
    gewachsen = sum(b.fertigkeiten[f] > koennen_vorher[b.id][f] for b in w.bewohner.values()
                    if b.id in koennen_vorher for f in b.fertigkeiten)
    bericht = nachspielen(pfad, pfad.with_name("nachspiel.db"))
    print(f"# Testlauf Phase 8 – {tage} Tage, Test-Modell\n")
    print(f"- Laufzeit: {dauer:.0f} s, Kosten 0 $, {w.lebensjahre} Lebensjahre je Simulationsjahr")
    print(f"- Partnerschaft: {dict(stand)}")
    print(f"- Schwangerschaften: {arten['schwanger']}, Geburten: {arten['geburt']}, Tode: {arten['tod']}")
    print(f"- Lebend am Ende: {sum(b.lebendig for b in w.bewohner.values())} "
          f"(davon Kinder: {sum(b.lebendig for b in kinder)})")
    for k in kinder:
        print(f"  - {k.name} ({k.geschlecht}), {kalender.alter(w, k.geburtstick)} Jahre, Eltern {k.eltern}, "
              f"{'lebt' if k.lebendig else 'tot'}, Sättigung {k.beduerfnisse['saettigung']:.0f}, "
              f"Gesundheit {k.beduerfnisse['gesundheit']:.0f}")
    print(f"- Fertigkeiten der Startbewohner, die gewachsen sind: {gewachsen}")
    ki_kinder: Counter = Counter()
    import sqlite3
    db = sqlite3.connect(pfad)
    ids = {k.id for k in kinder}
    for zweck, bewohner, tick in db.execute("SELECT zweck, bewohner, tick FROM ki_anfragen"):
        if bewohner in ids:
            ki_kinder[(bewohner, zweck)] += 1
    db.close()
    denkende = sorted({b for b, _ in ki_kinder})
    print(f"- Kinder, die schon mit KI denken: {len(denkende)}; Anfragen je Zweck: "
          f"{dict(Counter(z for (_, z), n in ki_kinder.items() for _ in range(n)))}")
    abgelehnt = sum(1 for k in kinder for e in k.gedaechtnis if "noch zu jung" in e.text)
    print(f"- „noch zu jung“ im Gedächtnis der Kinder: {abgelehnt}")
    print(f"- Nachspiel: {'identisch' if bericht.identisch else 'ABWEICHUNG ' + str(bericht.unterschiede[:3])}")


if __name__ == "__main__":
    main()
