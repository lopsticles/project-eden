"""Gedächtnis der Bewohner: Erinnerungen entstehen aus Ereignissen und werden für KI-Anfragen
nach Frische, Wichtigkeit und Bezug zur Lage ausgewählt.

- Wer an einem Ereignis beteiligt ist, erinnert sich daran.
- Was das ganze Dorf betrifft (Tod, Dürre, Ernte, leeres Lager …), merken sich alle Lebenden.
- Was man sehen kann (Unfall, nehmen, geben, tauschen …), merkt sich auch, wer wach und in
  Sichtweite war („Ich sah: …“). Wer heimlich nimmt, wird nur aus der Nähe gesehen – und der
  Bestohlene weiß es nur, wenn er es selbst sieht.
- Jeder hat ein Arbeitsgedächtnis der letzten ARBEITSGEDAECHTNIS Erinnerungen; alles bleibt in
  der Datenbank. Älteres Wichtiges tragen die abendlichen Rückblicke weiter (rueckblick.py).
"""

from __future__ import annotations

import math
import re
from collections.abc import Iterable

from eden.simulation.modell import Bewohner, Ereignis, Erinnerung, Welt

ARBEITSGEDAECHTNIS = 200
FRISCHE_JE_STUNDE = 0.995  # wie schnell Erinnerungen „verblassen“ (für die Auswahl)
# Eigene Rückblicke deuten das Erlebte; ohne Grenze verdrängen sie es aus den Anfragen
# (Abnahme 7.5: 55 % aller Erinnerungszeilen) und verstärken jede Stimmung, in welche Richtung auch immer.
RUECKBLICKE_MAX = 2
# Was die KI im Rückblick behalten hat (rueckblick.py) – mit ihrer eigenen Wichtigkeit
BEHALTEN = "behalten"

# Wichtigkeit 1–10 je Ereignisart; Feinheiten über Textmuster
WICHTIGKEIT = {
    "geburtstag": 2, "jahreszeit": 1, "neues_jahr": 3, "welt_erschaffen": 5,
    "beduerfnis": 4, "krankheit": 5, "unfall": 8, "tod": 7,
    "feld": 3, "ernte": 5, "vorrat": 7, "eingriff": 8, "lage": 6, "ziel": 6,
    "partnerschaft": 6, "schwanger": 6, "geburt": 7,  # angenommen, abgelehnt, beendet – gleich gewichtet
    "geschichte": 5, "fest": 6, "entdeckung": 7, "handwerk": 3, "geschenk": 6, "amt": 6,
}
MUSTER = (  # (Art, Textteil, Wichtigkeit) – übersteuert die Tabelle
    ("beduerfnis", "hungert", 6), ("beduerfnis", "verdurstet beinahe", 8),
    ("beduerfnis", "schwer krank", 7), ("krankheit", "wieder gesund", 3),
)
DORFWEIT = {"tod", "geburt", "ernte", "vorrat", "eingriff", "lage", "neues_jahr", "welt_erschaffen", "versammlung", "regel", "amt"}
GESEHEN = {"unfall", "nehmen", "ablegen", "geben", "tausch", "heimlich", "einbruch", "partnerschaft", "geschenk"}  # Zeugen merken es sich
SICHTWEITE = 8.0  # Felder
SICHTWEITE_HEIMLICH = 3.0


def zeugen(welt: Welt, ereignis: Ereignis) -> list[Bewohner]:
    """Wer hat es gesehen, ohne (offen) beteiligt zu sein? Wach und nah am Handelnden."""
    if ereignis.art not in GESEHEN or not ereignis.beteiligte:
        return []
    handelnder = welt.bewohner.get(ereignis.beteiligte[0])
    if handelnder is None:
        return []
    heimlich = ereignis.art == "heimlich" or bool(ereignis.daten.get("heimlich"))
    weite = SICHTWEITE_HEIMLICH if heimlich else SICHTWEITE
    return [b for b in sorted(welt.bewohner.values(), key=lambda x: x.id)
            if b.lebendig and b.id != handelnder.id and (heimlich or b.id not in ereignis.beteiligte)
            and b.taetigkeit != "schlafen" and math.dist((b.x, b.y), (handelnder.x, handelnder.y)) <= weite]


def wichtigkeit(ereignis: Ereignis) -> int:
    for art, teil, wert in MUSTER:
        if ereignis.art == art and teil in ereignis.text:
            return wert
    return WICHTIGKEIT.get(ereignis.art, 3)


def merken(welt: Welt, bewohner: Bewohner, erinnerung: Erinnerung) -> None:
    bewohner.gedaechtnis.append(erinnerung)
    if len(bewohner.gedaechtnis) > ARBEITSGEDAECHTNIS:
        del bewohner.gedaechtnis[0]
    welt.neue_erinnerungen.append((bewohner.id, erinnerung))


def aus_ereignis(welt: Welt, ereignis: Ereignis) -> None:
    """Wer erinnert sich an dieses Ereignis? (wird bei jedem Ereignis aufgerufen)"""
    if ereignis.art in ("jahreszeit", "gespraech", "modell", "meinung"):
        return  # zu alltäglich, aus eigener Sicht erinnert (gespraeche.py, rueckblick.py) bzw. nicht erlebt
    if ereignis.art in DORFWEIT:
        betroffen: Iterable[Bewohner] = (b for b in welt.bewohner.values() if b.lebendig)
    elif ereignis.art == "heimlich":  # nur der Handelnde weiß es sicher
        betroffen = (welt.bewohner[i] for i in ereignis.beteiligte[:1] if i in welt.bewohner)
    else:
        betroffen = (welt.bewohner[i] for i in ereignis.beteiligte if i in welt.bewohner)
    wert = wichtigkeit(ereignis)
    for b in betroffen:
        if not b.lebendig:
            continue
        persoenlich = b.id in ereignis.beteiligte
        merken(welt, b, Erinnerung(
            tick=ereignis.tick, art=ereignis.art, text=ereignis.text,
            wichtigkeit=min(10, wert + (1 if persoenlich and ereignis.art in DORFWEIT else 0)),
            beteiligte=tuple(ereignis.beteiligte),
        ))
    for b in zeugen(welt, ereignis):
        merken(welt, b, Erinnerung(tick=ereignis.tick, art="gesehen", text=f"Ich sah: {ereignis.text}",
                                   wichtigkeit=max(1, wert - 1), beteiligte=tuple(ereignis.beteiligte)))


# --- Was im Gedächtnis bleibt ------------------------------------------------------------------
#
# Bis Dezember 2026 legte die Welt fest, was jemand behält: jedes Erlebnis, dazu jeden Morgen
# „Ich dachte …“ und „Ich hatte vor …“. Seitdem ist alles Erlebte zunächst nur Wahrnehmung des Tages;
# im Abend-Rückblick wählt die KI selbst, was sie davon behält und wie wichtig es ihr ist (BEHALTEN).
# Was sie nicht wählt, kommt in späteren Anfragen nicht mehr vor (es bleibt in der Datenbank).
# Wer ohne KI lebt oder keinen Rückblick hatte, behält alles wie bisher.


def letzter_rueckblick(welt: Welt, b: Bewohner) -> int | None:
    """Tick des letzten Rückblicks, in dem die KI wählen konnte – None, wenn es keinen gab."""
    ab = welt.aufzeichnungen.get("behalten_ab")
    if ab is None:
        return None
    return next((e.tick for e in reversed(b.gedaechtnis) if e.art == "rueckblick" and e.tick >= ab), None)


def im_gedaechtnis(welt: Welt, b: Bewohner, erinnerungen: Iterable[Erinnerung]) -> list[Erinnerung]:
    """Was davon noch im Gedächtnis ist: Behaltenes, Rückblicke und alles seit dem letzten Rückblick
    (und alles von vor der Umstellung)."""
    ab = welt.aufzeichnungen.get("behalten_ab")
    letzter = letzter_rueckblick(welt, b)
    if ab is None or letzter is None:
        return list(erinnerungen)
    return [e for e in erinnerungen
            if e.art in (BEHALTEN, "rueckblick") or e.tick < ab or e.tick >= letzter]


def seit_rueckblick(welt: Welt, b: Bewohner) -> list[Erinnerung]:
    """Das Erlebte seit dem letzten Rückblick (ohne Rückblicke und Behaltenes) – für den nächsten.
    Ohne früheren Rückblick: der heutige Tag."""
    letzter = letzter_rueckblick(welt, b)
    beginn = welt.tick // welt.ticks_pro_tag * welt.ticks_pro_tag if letzter is None else letzter
    # Ein verpasster Rückblick: höchstens zwei Tage zurück
    beginn = max(beginn, welt.tick - 2 * welt.ticks_pro_tag)
    return [e for e in b.gedaechtnis if e.tick >= beginn and e.art not in ("rueckblick", BEHALTEN)]


# --- Auswahl für eine KI-Anfrage ---------------------------------------------------------------

def _woerter(text: str) -> set[str]:
    return {w for w in re.findall(r"\w+", text.lower()) if len(w) > 3}


def auswaehlen(welt: Welt, bewohner: Bewohner, stichworte: Iterable[str] = (),
               anzahl: int = 12, kandidaten: Iterable[Erinnerung] | None = None) -> list[Erinnerung]:
    """Die passendsten Erinnerungen – nach Frische, Wichtigkeit und Bezug zu den Stichworten.

    `kandidaten` schränkt die Auswahl ein (Standard: das ganze Arbeitsgedächtnis).

    Ergebnis in zeitlicher Reihenfolge (alt → neu), damit es sich wie eine Erzählung liest.
    """
    gesucht = set().union(*(_woerter(s) for s in stichworte)) if stichworte else set()

    def punkte(e: Erinnerung) -> float:
        stunden = max(0, welt.tick - e.tick) * 24 / welt.ticks_pro_tag
        frische = FRISCHE_JE_STUNDE ** stunden
        bezug = len(gesucht & _woerter(e.text)) / len(gesucht) if gesucht else 0.0
        return frische + e.wichtigkeit / 10 + bezug

    beste: list[Erinnerung] = []
    rueckblicke = 0
    vorrat = bewohner.gedaechtnis if kandidaten is None else kandidaten
    for e in sorted(im_gedaechtnis(welt, bewohner, vorrat), key=lambda e: (-punkte(e), -e.tick)):
        if len(beste) == anzahl:
            break
        if e.art == "rueckblick":
            if rueckblicke == RUECKBLICKE_MAX:
                continue
            rueckblicke += 1
        beste.append(e)
    return sorted(beste, key=lambda e: e.tick)


def tageszeit(stunde: int) -> str:
    """Grob, wie man sich an eine Uhrzeit erinnert (die Dorfregeln unterscheiden Tag und Nacht)."""
    if stunde < 5 or stunde >= 22:
        return "nachts"
    if stunde < 8:
        return "früh morgens"
    if stunde < 12:
        return "vormittags"
    if stunde < 14:
        return "mittags"
    if stunde < 18:
        return "nachmittags"
    return "abends"


def als_text(welt: Welt, erinnerungen: Iterable[Erinnerung]) -> str:
    """Für den Prompt: eine Zeile je Erinnerung mit „vor … Tagen“ und Tageszeit. Die Tage zählen
    nach dem Kalender (gestern = am Vortag), nicht nach vollen 24 Stunden."""
    heute = welt.tick // welt.ticks_pro_tag
    zeilen = []
    for e in erinnerungen:
        tage = heute - e.tick // welt.ticks_pro_tag
        wann = "heute" if tage == 0 else "gestern" if tage == 1 else f"vor {tage} Tagen"
        stunde = e.tick % welt.ticks_pro_tag * 24 // welt.ticks_pro_tag
        zeilen.append(f"- ({wann}, {tageszeit(stunde)}) {e.text}")
    return "\n".join(zeilen)


def frische(e: Erinnerung, tick: int, ticks_pro_tag: int) -> float:  # für Tests/Anzeige
    return math.pow(FRISCHE_JE_STUNDE, max(0, tick - e.tick) * 24 / ticks_pro_tag)
