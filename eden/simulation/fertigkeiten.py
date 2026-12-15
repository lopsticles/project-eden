"""Fertigkeiten und Lehren (Phase 8.5).

Jede Arbeit gehört zu einer Fertigkeit (0 bis 1). Sie bestimmt den Ertrag – 0,75- bis 1,25-fach,
0,5 ist der Ertrag, den es vor Phase 8 für alle gab – und wächst mit jeder Arbeitsstunde, je
näher an 1, desto langsamer. An Tagen ohne diese Arbeit lässt sie langsam nach (VERLERNEN_JE_TAG).

Lehren ist eine Möglichkeit, keine Pflicht (Entscheidung 29.11.2026): Wer im Tagesplan jemanden
nennt (`"lehren": "Name"`) und neben ihm dieselbe Arbeit tut, bringt sie ihm bei, solange er sie
selbst besser kann. Der Lernende lernt dann LEHR_FAKTOR-mal so schnell; beide schaffen in dieser
Zeit LEHR_KOSTEN weniger. Ob man lehrt, wen und was, entscheiden die Bewohner – ebenso, ob man sich
dafür verabredet. Erzählen geht weiter über Gespräche.

Startbewohner bringen je nach Alter etwas mit (um 0,5), Neugeborene beginnen bei 0. Welten von vor
Phase 8.5 (ohne Fertigkeiten) rechnen mit 0,5 – so bleibt ihr Verlauf gleich.
"""

from __future__ import annotations

import math
import random
from typing import Any

from eden.simulation import kalender
from eden.simulation.modell import Bewohner, Welt

FERTIGKEIT = {"säen": "feld", "ernten": "feld", "holzen": "holz", "sammeln": "sammeln", "steine": "stein",
              "werkzeug": "werkzeug", "bauen": "bauen"}
NAMEN = {"feld": "Feldarbeit", "holz": "Holzfällen", "sammeln": "Sammeln", "stein": "Steinbruch",
         "werkzeug": "Werkzeug", "bauen": "Bauen"}
ALLE = tuple(NAMEN)
OHNE = 0.5  # Welten ohne Fertigkeiten
UEBUNG_JE_STUNDE = 0.001  # Anteil des Abstands zu 1, der je Arbeitsstunde dazukommt
# Je Tag ohne diese Arbeit geht so viel vom Wert verloren (Dez. 2026, Wunsch des Nutzers: Fertigkeiten
# sollen langsam auch sinken) – ohne Übung etwa 30 % im Jahr (0,999^360 ≈ 0,70).
VERLERNEN_JE_TAG = 0.001
LEHR_FAKTOR = 3.0
LEHR_KOSTEN = 0.25
LEHR_NAH = 3.0  # Felder
START_SCHNITT, START_JE_JAHR, START_STREUUNG = 0.5, 0.01, 0.05  # um 0,5, je Lebensjahr über 28 mehr (Streuung bis Dez. 2026: 0,15)

FELD_TEXT = '"lehren": "Name oder null"'


def wert(b: Bewohner, fertigkeit: str) -> float:
    if not b.fertigkeiten:
        return OHNE
    return float(b.fertigkeiten.get(fertigkeit, 0.0))


def faktor(b: Bewohner, arbeit: str) -> float:
    f = FERTIGKEIT.get(arbeit)
    return 1.0 if f is None else 0.75 + 0.5 * wert(b, f)


def startwerte(welt: Welt, startwert: int) -> None:
    """Für die Startbewohner – mit eigenem Zufall, damit die übrige Startwelt gleich bleibt."""
    zufall = random.Random(f"fertigkeiten:{startwert}")
    for b in sorted(welt.bewohner.values(), key=lambda x: x.id):
        basis = START_SCHNITT + START_JE_JAHR * (kalender.alter(welt, b.geburtstick) - 28)
        b.fertigkeiten = {f: round(min(0.9, max(0.05, basis + zufall.uniform(-START_STREUUNG, START_STREUUNG))), 3)
                          for f in ALLE}


def neugeboren() -> dict[str, float]:
    return dict.fromkeys(ALLE, 0.0)


# --- Lehren ----------------------------------------------------------------------------------


def _gleiche(a: str | None, b: str | None) -> bool:
    return a is not None and FERTIGKEIT.get(a) is not None and FERTIGKEIT.get(a) == FERTIGKEIT.get(b)


def lehrer(welt: Welt, b: Bewohner, arbeit: str) -> Bewohner | None:
    """Wer bringt `b` gerade diese Arbeit bei? (hat ihn im Plan, tut dasselbe, nah, kann es besser)"""
    f = FERTIGKEIT.get(arbeit)
    if f is None:
        return None
    for x in sorted(welt.bewohner.values(), key=lambda x: x.id):
        if (x.id != b.id and x.lebendig and x.plan.get("lehren") == b.id and _gleiche(x.taetigkeit, arbeit)
                and wert(x, f) > wert(b, f) and math.dist((x.x, x.y), (b.x, b.y)) <= LEHR_NAH):
            return x
    return None


def schueler(welt: Welt, b: Bewohner, arbeit: str) -> Bewohner | None:
    """Wem bringt `b` gerade etwas bei?"""
    wen = welt.bewohner.get(b.plan.get("lehren")) if b.plan.get("lehren") is not None else None
    f = FERTIGKEIT.get(arbeit)
    if (wen is None or f is None or not wen.lebendig or not _gleiche(wen.taetigkeit, arbeit)
            or wert(b, f) <= wert(wen, f) or math.dist((wen.x, wen.y), (b.x, b.y)) > LEHR_NAH):
        return None
    return wen


def arbeiten(welt: Welt, b: Bewohner, arbeit: str, stunden: float) -> float:
    """Eine Arbeitsstunde: Faktor für den Ertrag – und die Übung (mit Lehrer schneller)."""
    f = FERTIGKEIT.get(arbeit)
    if f is None:
        return 1.0
    ertrag = faktor(b, arbeit)
    von = lehrer(welt, b, arbeit)
    if von is not None or schueler(welt, b, arbeit) is not None:
        ertrag *= 1 - LEHR_KOSTEN
    if b.fertigkeiten:  # ältere Welten ohne Fertigkeiten lernen nicht (gleicher Verlauf)
        rate = UEBUNG_JE_STUNDE * (LEHR_FAKTOR if von is not None else 1.0) * stunden
        b.fertigkeiten[f] = round(min(1.0, wert(b, f) + rate * (1 - wert(b, f))), 4)
    return ertrag


def verlernen(b: Bewohner, geuebt: set[str]) -> None:
    """Einmal am Tag: was heute nicht geübt wurde, lässt etwas nach (ältere Welten ohne Fertigkeiten nicht)."""
    for f, w in b.fertigkeiten.items():
        if f not in geuebt and w > 0:
            b.fertigkeiten[f] = round(w * (1 - VERLERNEN_JE_TAG), 4)


# --- Prompt ----------------------------------------------------------------------------------


def stufe(w: float) -> str:
    return "Anfänger" if w < 0.25 else "etwas geübt" if w < 0.5 else "geübt" if w < 0.75 else "erfahren"


def text(welt: Welt, b: Bewohner) -> str:
    if not b.fertigkeiten:
        return ""
    eigene = ", ".join(f"{NAMEN[f]} {stufe(wert(b, f))}" for f in ALLE)
    lebende = [x for x in welt.bewohner.values() if x.lebendig and x.fertigkeiten]
    beste = []
    for f in ALLE:
        x = max(lebende, key=lambda x: (wert(x, f), -x.id), default=None)
        if x is not None:
            beste.append(f"{NAMEN[f]}: {x.name}")
    return (f"Was du kannst: {eigene}. Wer im Dorf es am besten kann – {'; '.join(beste)}.\n"
            "Lehren (\"lehren\": Name, oder null): Arbeitet jemand neben dir an derselben Arbeit, die du besser "
            f"kannst, bringst du sie ihm bei – er lernt {LEHR_FAKTOR:.0f}-mal so schnell, ihr schafft beide "
            f"ein Viertel weniger.")


def lehren_pruefen(welt: Welt, b: Bewohner, roh: Any) -> tuple[int | None, str]:
    name = str(roh or "").strip().lower()
    if name in ("", "null", "none", "niemand", "niemanden"):
        return None, ""
    wen = next((x.id for x in sorted(welt.bewohner.values(), key=lambda x: x.id)
                if x.lebendig and x.id != b.id and x.name.lower() == name), None)
    if wen is None:
        return None, f"Ich wollte „{roh}“ etwas beibringen, aber die Person gibt es nicht."
    return wen, ""
