"""Charakter und Berufe entstehen aus Taten (Dezember 2026).

Bis dahin wurden Offenheit, Verträglichkeit, Fleiß und Risikofreude beim Erschaffen gewürfelt
(0 bis 1) und blieben ein Leben lang gleich. Jetzt starten alle fast gleich (0,5 ± 0,05,
erschaffung.py) und verschieben sich langsam nach dem, was jemand tatsächlich tut – gemessen von
der Welt, nicht vom Modell behauptet:

- Fleiß:           Anteil der wachen Stunden, in denen man gearbeitet hat
- Verträglichkeit: Geben, Tauschen, Lehren gegen heimliches Nehmen und Einbrechen
- Offenheit:       mit wie vielen verschiedenen Leuten man gesprochen hat
- Risikofreude:    Einbrechen, heimliches Nehmen, Arbeiten trotz Krankheit

Gezählt wird von PRUEF_STUNDE bis PRUEF_STUNDE. Dann vergleicht die Welt jeden mit dem Median
der anderen (nicht dem Mittel: ein Einbruch soll nicht alle Unbeteiligten „verträglicher“ machen): Wer mehr tat, rückt einen kleinen Schritt Richtung 1, wer weniger tat, Richtung 0;
wer genau im Schnitt liegt oder an diesem Tag gar nicht wach war, bleibt. Der Vergleich mit den
anderen verhindert, dass Grenzen der Welt (z. B. höchstens ein Gespräch am Tag) alle zugleich in
eine Richtung schieben – Unterschiede entstehen nur aus unterschiedlichem Tun.

Berufe: Arbeitsstunden je Fertigkeit klingen langsam ab (ABKLINGEN je Tag, etwa ein Monat
Gedächtnis). Wer dabei mindestens BERUF_ANTEIL seiner Arbeit in einem Bereich hat und genug
arbeitet (BERUF_STUNDEN), gilt im Dorf als Holzfäller, Bäuerin … – niemand wählt das, und es
verschwindet wieder, wenn man anderes tut. Gespeichert in `welt.aufzeichnungen["charakter"]`.
"""

from __future__ import annotations

import random
import statistics
from typing import Any

from eden.simulation import fertigkeiten, kalender
from eden.simulation.modell import ZUEGE, Bewohner, Welt

PRUEF_STUNDE = 4  # vor den Morgenplänen (05:00)
SCHRITT = 0.005  # je Tag Richtung 0 oder 1 (Anteil des Abstands): nach ~140 Tagen halb so weit
MIN_WACH = 4  # Stunden: wer weniger wach war, wird an diesem Tag nicht verglichen
ABKLINGEN = 0.97  # Arbeitsstunden je Bereich – Gewicht von gestern
BERUF_ANTEIL = 0.5
BERUF_STUNDEN = 120.0  # abgeklungene Summe: bei 8 Std. Arbeit am Tag nach gut zwei Wochen
GUT = {"geben": 1, "tausch": 1, "geschenk": 1}
SCHLECHT = {"heimlich": 1, "einbruch": 1}
ARBEIT = set(fertigkeiten.FERTIGKEIT)
BERUF = {  # Fertigkeit → (männlich, weiblich)
    "feld": ("Bauer", "Bäuerin"), "holz": ("Holzfäller", "Holzfällerin"), "sammeln": ("Sammler", "Sammlerin"),
    "stein": ("Steinbrecher", "Steinbrecherin"), "werkzeug": ("Werkzeugmacher", "Werkzeugmacherin"),
    "bauen": ("Baumeister", "Baumeisterin"),
}


def _daten(welt: Welt) -> dict[str, Any]:
    return welt.aufzeichnungen.setdefault("charakter", {})


def _eintrag(welt: Welt, b: Bewohner) -> dict[str, Any]:
    return _daten(welt).setdefault(str(b.id), {"heute": {}, "arbeit": {}})


def _zaehlen(heute: dict[str, Any], was: str, menge: float = 1.0) -> None:
    heute[was] = heute.get(was, 0.0) + menge


def system_charakter(welt: Welt, zufall: random.Random) -> None:
    """Jede Stunde zählen, einmal am Tag auswerten."""
    stunde = kalender.zeitpunkt(welt.tick, welt.ticks_pro_tag).stunde
    if stunde == PRUEF_STUNDE:
        auswerten(welt)
    for e in welt.neue_ereignisse:
        if e.tick != welt.tick or not e.beteiligte:
            continue
        b = welt.bewohner.get(e.beteiligte[0])
        if b is None:
            continue
        if e.art in GUT:
            _zaehlen(_eintrag(welt, b)["heute"], "gut", GUT[e.art])
        elif e.art in SCHLECHT:
            heute = _eintrag(welt, b)["heute"]
            _zaehlen(heute, "schlecht", SCHLECHT[e.art])
            _zaehlen(heute, "riskant")
        elif e.art == "gespraech":
            for i, x in enumerate(e.beteiligte[:2]):
                anderer = e.beteiligte[1 - i] if len(e.beteiligte) > 1 else None
                if anderer is not None and x in welt.bewohner:
                    heute = _eintrag(welt, welt.bewohner[x])["heute"]
                    heute["mit"] = sorted(set(heute.get("mit", [])) | {anderer})
    for b in sorted(welt.bewohner.values(), key=lambda x: x.id):
        if not b.lebendig or b.taetigkeit == "schlafen":
            continue
        heute = _eintrag(welt, b)["heute"]
        _zaehlen(heute, "wach")
        if b.taetigkeit in ARBEIT:
            _zaehlen(heute, "arbeit")
            bereich = fertigkeiten.FERTIGKEIT[b.taetigkeit]
            heute.setdefault("bereiche", {})
            _zaehlen(heute["bereiche"], bereich)
            if b.krankheit > 0:
                _zaehlen(heute, "riskant")
            if fertigkeiten.schueler(welt, b, b.taetigkeit) is not None:
                _zaehlen(heute, "gut", 1 / 4)  # vier Stunden Lehren zählen wie eine Gabe
        elif b.taetigkeit == "einbrechen":
            _zaehlen(heute, "riskant")


def _werte(heute: dict[str, Any]) -> dict[str, float]:
    wach = heute.get("wach", 0.0)
    return {
        "fleiss": heute.get("arbeit", 0.0) / wach if wach else 0.0,
        "vertraeglichkeit": heute.get("gut", 0.0) - 2 * heute.get("schlecht", 0.0),
        "offenheit": float(len(heute.get("mit", []))),
        "risikofreude": heute.get("riskant", 0.0),
    }


def auswerten(welt: Welt) -> None:
    daten = _daten(welt)
    lebende = [b for b in sorted(welt.bewohner.values(), key=lambda x: x.id) if b.lebendig]
    gemessen = {b.id: _werte(_eintrag(welt, b)["heute"]) for b in lebende
                if _eintrag(welt, b)["heute"].get("wach", 0) >= MIN_WACH}
    for b in lebende:
        e = _eintrag(welt, b)
        vorher = dict(b.persoenlichkeit)
        if b.id in gemessen and len(gemessen) > 1:
            for zug in ZUEGE:
                schnitt = statistics.median(w[zug] for i, w in gemessen.items() if i != b.id)
                mein = gemessen[b.id][zug]
                alt = b.persoenlichkeit.get(zug, 0.5)
                if mein > schnitt + 1e-9:
                    b.persoenlichkeit[zug] = round(alt + SCHRITT * (1 - alt), 4)
                elif mein < schnitt - 1e-9:
                    b.persoenlichkeit[zug] = round(alt - SCHRITT * alt, 4)
        f_vorher = e.get("f_stand", dict(b.fertigkeiten))  # Stand der letzten Auswertung
        fertigkeiten.verlernen(b, set(e["heute"].get("bereiche", {})))
        _richtung_merken(e, "p", vorher, b.persoenlichkeit)
        _richtung_merken(e, "f", f_vorher, b.fertigkeiten)
        e["f_stand"] = dict(b.fertigkeiten)
        bereiche = e["heute"].get("bereiche", {})
        e["arbeit"] = {f: round(e["arbeit"].get(f, 0.0) * ABKLINGEN + bereiche.get(f, 0.0), 3)
                       for f in fertigkeiten.ALLE if e["arbeit"].get(f, 0.0) * ABKLINGEN + bereiche.get(f, 0.0) >= 0.01}
        e["heute"] = {}
    for schluessel in [k for k in daten if int(k) not in welt.bewohner or not welt.bewohner[int(k)].lebendig]:
        del daten[schluessel]


def _richtung_merken(e: dict[str, Any], art: str, vorher: dict[str, float], jetzt: dict[str, float]) -> None:
    """Richtung der letzten Änderung je Wert (+1/−1) – bleibt, bis sich der Wert wieder ändert."""
    richtung = e.setdefault("richtung", {}).setdefault(art, {})
    for k, wert in jetzt.items():
        alt = vorher.get(k, wert)
        if wert > alt + 1e-9:
            richtung[k] = 1
        elif wert < alt - 1e-9:
            richtung[k] = -1


def richtungen(welt: Welt, b: Bewohner) -> dict[str, dict[str, int]]:
    """Für die Anzeige: {"persoenlichkeit": {zug: ±1}, "fertigkeiten": {fertigkeit: ±1}} – nur Werte,
    die sich seit dem Einspielen (Dez. 2026) schon einmal geändert haben."""
    r = _daten(welt).get(str(b.id), {}).get("richtung", {})
    return {"persoenlichkeit": dict(r.get("p", {})), "fertigkeiten": dict(r.get("f", {}))}


# --- Berufe ------------------------------------------------------------------------------------


def beruf(welt: Welt, b: Bewohner) -> str | None:
    """„Holzfällerin“ – oder None, wenn man keinem Bereich überwiegend nachgeht."""
    arbeit = _daten(welt).get(str(b.id), {}).get("arbeit", {})
    summe = sum(arbeit.values())
    if summe < BERUF_STUNDEN:
        return None
    bereich, stunden = max(sorted(arbeit.items()), key=lambda t: t[1])
    if stunden < BERUF_ANTEIL * summe:
        return None
    m, w = BERUF[bereich]
    return w if b.geschlecht == "w" else m


def beruf_text(welt: Welt, b: Bewohner) -> str:
    """Für den Bewohner selbst: „Im Dorf giltst du als Holzfäller (weil du das meist tust).“"""
    eigener = beruf(welt, b)
    return f"Im Dorf giltst du als {eigener} – weil du das in letzter Zeit meist getan hast." if eigener else ""


def berufe_text(welt: Welt, b: Bewohner) -> str:
    """Was man im Dorf übereinander weiß: „Berufe im Dorf: Odo Holzfäller; Lioba Bäuerin.“"""
    teile = [f"{x.name} {name}" for x in sorted(welt.bewohner.values(), key=lambda x: x.id)
             if x.lebendig and x.id != b.id and (name := beruf(welt, x))]
    return f"Berufe im Dorf (wer was meist tut): {'; '.join(teile)}." if teile else ""
