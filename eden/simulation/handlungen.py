"""Freies Handeln (Phase 6.1): was ein Bewohner tun kann – und wie die Welt seine Wahl prüft.

Die Bewohner beschreiben frei, was sie vorhaben (`vorhaben`), und wählen dazu eine Handlung aus
dem, was die Welt anbietet. Die Welt schreibt nichts vor, sie prüft nur, ob es geht:

    säen, ernten, holzen, sammeln, steine   arbeiten (wenn es heute geht, siehe arbeit.py)
    gehen          an einen Ort gehen und dort bleiben (`wo`)
    aufsuchen      jemanden suchen und mit ihm reden (`wen`)
    umherstreifen  die Gegend durchstreifen
    ausruhen       am Lagerfeuer ruhen
    nichts         frei sein

`von`/`bis` (volle Stunden, 7–21) sagen, wann; ohne Angabe gilt die gewohnte Arbeitszeit
(nach Fleiß). `wen` gilt auch neben anderer Handlung: Wen man treffen will, sucht man in der
freien Zeit auf. Was nicht geht, wird abgelehnt – mit Grund, den sich der Bewohner merkt;
dann lebt er für diesen Teil des Tages nach den Regeln des Dorfes.
"""

from __future__ import annotations

import math
import random
from typing import Any

from eden.simulation import arbeit, bauen, handwerk, kinder, wege
from eden.simulation.karte import ist_begehbar
from eden.simulation.modell import Bewohner, Welt

ANDERES = ("gehen", "aufsuchen", "umherstreifen", "ausruhen", "nichts", "bauen", "handwerk", "musizieren", "tanzen", "spielen")
TUN = (*arbeit.ARBEITEN, *ANDERES)
# Kontrolllauf ohne die Möglichkeiten aus Phase 6 ([ki] gesellschaft = false): nur, was es in
# Phase 4 gab – arbeiten, jemanden treffen, keine Arbeit
ANDERES_OHNE = ("aufsuchen", "nichts")


def andere(gesellschaft: bool = True) -> tuple[str, ...]:
    return ANDERES if gesellschaft else ANDERES_OHNE
SYNONYME = {
    "saeen": "säen", "saen": "säen", "aussaat": "säen", "ernte": "ernten", "holz": "holzen",
    "holz hacken": "holzen", "stein": "steine", "steine brechen": "steine", "beeren": "sammeln",
    "keine": "nichts", "frei": "nichts", "nichts tun": "nichts", "ruhen": "ausruhen",
    "besuchen": "aufsuchen", "treffen": "aufsuchen", "erkunden": "umherstreifen",
    "streifen": "umherstreifen", "wandern": "umherstreifen", "spazieren": "umherstreifen",
    "singen": "musizieren", "musik": "musizieren", "tanz": "tanzen",
    "schnitzen": "handwerk", "flechten": "handwerk", "basteln": "handwerk", "töpfern": "handwerk",
    "schmuck": "handwerk", "hingehen": "gehen", "verweilen": "gehen", "bau": "bauen", "weiterbauen": "bauen",
}  # fehlt `tun` ganz (leer, null), entscheidet das Dorf nach Regeln – nicht „nichts“
FRUEHESTENS, SPAETESTENS = 7, 21  # wach
STREIF_WEITE = 14  # so weit (Felder) führt ein Streifzug höchstens vom Standort weg


def _text(wert: Any, laenge: int = 200) -> str:
    return str(wert).strip()[:laenge] if isinstance(wert, str | int | float) and str(wert).strip() else ""


def _stunde(wert: Any) -> int | None:
    try:
        return max(FRUEHESTENS, min(SPAETESTENS, int(float(str(wert).split(":")[0]))))
    except (TypeError, ValueError, OverflowError):
        return None


def ort_namen(welt: Welt) -> dict[str, int]:
    return {_schluessel(o.name): o.id for o in welt.orte.values()}


# Nach der Testwoche (Dez. 2026): 153 Tage(steile) gingen verloren, weil Bewohner Orte so nannten,
# wie man sie eben nennt („Lagerhaus“ 67-mal, „Wald“, „Waldrand“), oder ein anderes Feld der Antwort
# als `tun` angaben („austausch“, „teilnehmen“, „einberufen“). Die Welt versteht jetzt, was gemeint ist.
ORT_SYNONYME = {  # → Art des Ortes (die Grundorte gibt es je einmal)
    "lagerhaus": "lager", "vorratslager": "lager", "vorrat": "lager", "vorräte": "lager", "dorflager": "lager",
    "wald": "holzplatz", "waldrand": "holzplatz", "waldgrenze": "holzplatz", "forst": "holzplatz",
    "feuer": "schlafplatz", "feuerstelle": "schlafplatz", "quelle": "brunnen", "wasser": "brunnen",
    "rechtes ufer": "ostufer", "rechtes flussufer": "ostufer", "am ostufer": "ostufer",
    "am rechten ufer": "ostufer", "am rechten flussufer": "ostufer", "zum ostufer": "ostufer",
    "wegweiser": "ostufer", "am wegweiser": "ostufer", "zum wegweiser": "ostufer",
}
TUN_FELD = {  # `tun`-Angabe, die eigentlich ein eigenes Feld der Antwort ist → dieses Feld
    "teilnehmen": "teilnehmen", "versammlung": "teilnehmen", "einberufen": "einberufen",
    "austausch": "austausch", "tauschen": "austausch", "geben": "austausch", "nehmen": "austausch",
    "ablegen": "austausch", "lehren": "lehren", "partnerschaft": "partnerschaft",
    "schlafplatz": "schlafplatz", "gebaeude": "gebaeude", "gebäude": "gebaeude",
}


def _schluessel(name: str) -> str:
    return " ".join(name.replace("_", " ").lower().split())


def ort_finden(welt: Welt, name: Any) -> int | None:
    """Ort-ID zu einem Namen – auch „Cedrics_Unterstand“ für „Cedrics Unterstand“ und „Lagerhaus“ für das Lager."""
    schluessel = _schluessel(_text(name, 60))
    if not schluessel:
        return None
    if (ort := ort_namen(welt).get(schluessel)) is not None:
        return ort
    art = ORT_SYNONYME.get(schluessel)
    return min((o.id for o in welt.orte.values() if o.art == art), default=None) if art else None


def ausbessern(welt: Welt, daten: dict[str, Any]) -> dict[str, Any]:
    """Offensichtliche Verwechslungen in einer Antwort richtigstellen (ändert keine Absicht):
    `tun` mit dem Namen eines anderen Feldes, das ausgefüllt ist (oder „teilnehmen“) → das Feld gilt,
    für den Tag entscheiden die Regeln; `gehen` zu einer Person → aufsuchen."""
    d = dict(daten)
    roh = _text(d.get("tun"), 40).lower()
    feld = TUN_FELD.get(roh)
    if feld == "teilnehmen" and d.get("teilnehmen") in (None, "", "null"):
        d["teilnehmen"] = True
    if feld and d.get(feld) not in (None, "", "null", False):
        d["tun"] = None
    ziel = _schluessel(_text(d.get("wo"), 40))
    if roh in ("gehen", "") and ziel and ort_finden(welt, ziel) is None:
        person = next((x for x in welt.bewohner.values() if x.lebendig and x.name.lower() == ziel), None)
        if person is not None:
            d["tun"], d["wen"] = "aufsuchen", d.get("wen") or person.name
        elif ziel in ("umherstreifen", "streifen", "umher"):
            d["tun"] = "umherstreifen"
    return d


def _arbeiten(welt: Welt, b: Bewohner | None) -> dict[str, Any]:
    """Was heute an Arbeit geht – für Kinder ohne das, wofür sie zu jung sind (Phase 8.4)."""
    return {k: v for k, v in arbeit.moegliche_arbeiten(welt, b).items() if b is None or not kinder.zu_jung(welt, b, k)}


def _andere(welt: Welt, b: Bewohner | None, gesellschaft: bool) -> tuple[str, ...]:
    return tuple(t for t in andere(gesellschaft) if b is None or not kinder.zu_jung(welt, b, t))


def angebot_text(welt: Welt, gesellschaft: bool = True, b: Bewohner | None = None) -> str:
    """Für den Prompt: alles, was heute geht – ohne Wertung (für `b`: was er schon darf)."""
    zeilen = [f"- {name}: {text}" for name, (_, text) in _arbeiten(welt, b).items()]
    if not gesellschaft:
        return "\n".join([*zeilen, "- aufsuchen: jemanden suchen und mit ihm reden (\"wen\")",
                          "- nichts: heute nicht arbeiten"])
    orte = ", ".join(o.name for o in welt.orte.values())
    if any(o.art == "ostufer" for o in welt.orte.values()):
        zeilen.append("- Ostufer: Treffpunkt am Wegweiser mit Bauwiesen hinter der Dorfbrücke, nördlich davon der Steinbruch.")
    zeilen += [
        f"- gehen: an einen Ort gehen und dort bleiben, ohne dort zu arbeiten (\"wo\": {orte})",
        "- aufsuchen: jemanden suchen und mit ihm reden (\"wen\")",
        "- umherstreifen: die Gegend durchstreifen – dabei entdeckt man manchmal etwas",
        "- ausruhen: am Lagerfeuer ruhen",
        "- nichts: frei sein",
        "- musizieren, tanzen oder spielen: allein oder mit anderen an einem Ort (wo, sonst Lagerfeuer)",
        handwerk.angebot_zeile(),
        *([bauen.angebot_text(welt)] if "bauen" in _andere(welt, b, gesellschaft) else []),
    ]
    return "\n".join(zeilen)


def felder_text(welt: Welt, mit_von: bool = True, gesellschaft: bool = True, b: Bewohner | None = None) -> str:
    """Die JSON-Felder für die Handlung (Tagesplan und Anlass)."""
    tun = "|".join([*_arbeiten(welt, b), *_andere(welt, b, gesellschaft)])
    if not gesellschaft:  # Phase 4: ohne Ort und Uhrzeit
        return f'"tun": "{tun}", "wen": "Name eines Bewohners oder null"'
    return (f'"tun": "{tun}", "wo": "Ort oder null", "wen": "Name eines Bewohners oder null", '
            + ('"von": Stunde, ' if mit_von else "") + '"bis": Stunde'
            + (", " + bauen.FELD_TEXT if "bauen" in _andere(welt, b, gesellschaft) else ""))


def pruefen(welt: Welt, b: Bewohner, daten: dict[str, Any], gesellschaft: bool = True) -> dict[str, Any]:
    """Die Handlung aus einer KI-Antwort – geprüft. Ergebnis (immer alle Schlüssel):

    tun, arbeit (für handeln: Arbeit, "keine" oder None = Regeln), wo (Orts-ID), treffen
    (Bewohner-ID), von, bis, vorhaben, abgelehnt (Grund oder "").
    """
    daten = ausbessern(welt, daten)
    roh = _text(daten.get("tun"), 40).lower()
    tun: str | None = SYNONYME.get(roh, roh) or None
    name = _text(daten.get("wen"), 40).lower()
    treffen = next((x.id for x in welt.bewohner.values()
                    if x.lebendig and x.id != b.id and x.name.lower() == name), None)
    wo = ort_finden(welt, daten.get("wo"))
    von, bis = _stunde(daten.get("von")), _stunde(daten.get("bis"))
    if not gesellschaft:
        von = bis = None
    if von is not None and bis is not None and von >= bis:
        von = bis = None
    abgelehnt = ""
    arbeit_: str | None = None
    if tun is None:
        pass  # keine Angabe → Regeln
    elif tun in TUN_FELD:
        abgelehnt, tun = (f"Ich wollte „{roh}“, habe aber nicht gesagt, wie (dafür gibt es in der Antwort "
                          f"das Feld „{TUN_FELD[tun]}“)."), None
    elif tun not in (*arbeit.ARBEITEN, *andere(gesellschaft)):
        abgelehnt, tun = f"„{roh}“ kann ich hier nicht tun.", None
    elif kinder.zu_jung(welt, b, tun):
        abgelehnt, tun = f"Ich wollte {roh}, aber dafür bin ich noch zu jung.", None
    elif tun in arbeit.ARBEITEN:
        moeglich = arbeit.moegliche_arbeiten(welt, b)
        zu = [o.name for o in bauen.gebaeude(welt) if o.art == "werkstatt" and bauen.ist_fertig(o)]
        if tun == "werkzeug" and tun not in moeglich and zu:
            abgelehnt, tun = (f"Ich wollte Werkzeug herstellen, aber {' und '.join(zu)} "
                              f"{'ist' if len(zu) == 1 else 'sind'} verschlossen."), None
        elif tun in moeglich:
            arbeit_ = tun
        else:
            abgelehnt, tun = f"Ich wollte {roh}, aber das geht heute nicht.", None
    elif tun in ("musizieren", "tanzen", "spielen"):
        if wo is None and _text(daten.get("wo")).lower() in ("", "null"):
            wo = ort_finden(welt, "Lagerfeuer")
        if wo is None:
            abgelehnt, tun = "Den Ort dafür kenne ich nicht.", None
        else:
            arbeit_ = "keine"
    elif tun == "gehen" and wo is None:
        ziel = _text(daten.get("wo"), 40)
        abgelehnt, tun = (f"Ich wollte zu „{ziel}“, aber den Ort gibt es nicht." if ziel
                          else "Ich wollte irgendwohin gehen, wusste aber nicht, wohin."), None
    elif tun == "aufsuchen" and treffen is None:
        abgelehnt, tun = "Ich wollte jemanden aufsuchen, aber niemanden dieses Namens gibt es hier.", None
    elif tun == "bauen" and (bau := bauen.aus_antwort(welt, b, daten.get("bau")))[0] is None:
        abgelehnt, tun = bau[1], None
    else:
        arbeit_ = "keine"
    return {"tun": tun, "arbeit": arbeit_, "wo": wo if tun in ("gehen", "musizieren", "tanzen", "spielen") else None, "treffen": treffen,
            "bau": bau[0] if tun == "bauen" else None,
            "von": von, "bis": bis, "vorhaben": _text(daten.get("vorhaben")), "abgelehnt": abgelehnt}


def im_zeitraum(b: Bewohner, plan: dict[str, Any], stunde: int) -> bool:
    """Gilt die geplante Handlung jetzt? Ohne `von`/`bis`: die gewohnte Arbeitszeit."""
    von, bis = plan.get("von"), plan.get("bis")
    if von is None or bis is None:
        return arbeit.arbeitszeit(b, stunde)
    return von <= stunde < bis


def streifziel(welt: Welt, b: Bewohner) -> tuple[int, int]:
    """Nächstes Ziel eines Streifzugs – zufällig, aber fest je Bewohner und Tick (stört den
    Zufall der Welt nicht, damit der Verlauf nicht davon abhängt, wer umherstreift)."""
    zufall = random.Random(f"streifen:{welt.startwert}:{b.id}:{welt.tick}")
    for _ in range(20):
        x = math.floor(b.x) + zufall.randint(-STREIF_WEITE, STREIF_WEITE)
        y = math.floor(b.y) + zufall.randint(-STREIF_WEITE, STREIF_WEITE)
        if (ist_begehbar(welt.karte, x + 0.5, y + 0.5)
                and wege.schritte_bis(welt.karte, (b.x, b.y), (x, y)) < wege.UNERREICHBAR):
            return x, y
    return math.floor(b.x), math.floor(b.y)
