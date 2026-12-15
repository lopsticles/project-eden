"""Handwerk und Geschenke (Dezember 2026).

Schnitzen, Flechten, Schmuck machen: Werkstücke ohne Nutzen für Lager oder Bau – man kann sie nur
behalten oder verschenken. Sie brauchen kein Material aus dem Lager (Weiden, Knochen, Kiesel findet
man überall), nur Zeit: HANDWERK_STUNDEN je Stück.

- Tagesplan: `"tun": "handwerk"` mit `"werkstueck": "was du machst"`; die Stunden zählen über Tage
  hinweg (welt.aufzeichnungen["handwerk"]), bis das Stück fertig ist.
- Schätze: welt.aufzeichnungen["schaetze"][ID] = [{"was", "von", "name", "tick"}, …], höchstens SCHAETZE_MAX.
- Schenken: `"schenken": {"was": …, "wen": …}` – übergeben wird, sobald beide wach und nah beieinander
  sind (system_schenken); wer schenken will, sucht den anderen auf (denken.plan_pruefen). Zeugen sehen es.
"""

from __future__ import annotations

import math
from typing import Any

from eden.simulation import gedaechtnis
from eden.simulation.modell import Bewohner, Erinnerung, Welt

HANDWERK_STUNDEN = 3
SCHAETZE_MAX = 8
WERKSTUECK_ZEICHEN = 60
NAH = 3.0
SCHAETZE = "schaetze"
ARBEIT = "handwerk"
KEIN = {"", "null", "none", "nichts", "-"}
FELD_TEXT = '"werkstueck": "was du beim Handwerk machst, oder null"'
SCHENKEN_FELD = '"schenken": {"was": "eines deiner Werkstücke", "wen": "Name"} oder null'


def _text(wert: Any, laenge: int) -> str:
    text = " ".join(str(wert).split()).strip("„“\"' .") if isinstance(wert, str | int | float) else ""
    return "" if text.lower() in KEIN else text[:laenge]


def schaetze(welt: Welt, b: Bewohner) -> list[dict[str, Any]]:
    return welt.aufzeichnungen.get(SCHAETZE, {}).get(str(b.id), [])


def schaetze_text(welt: Welt, b: Bewohner) -> str:
    liste = schaetze(welt, b)
    if not liste:
        return ""
    return "Deine Schätze: " + "; ".join(
        f"{s['was']} ({'selbst gemacht' if s['von'] == b.id else 'von ' + s['name']})" for s in liste) + "."


def angebot_zeile() -> str:
    return (f"- handwerk: schnitzen, flechten, Schmuck machen (\"werkstueck\": was) – kein Material nötig, etwa "
            f"{HANDWERK_STUNDEN} Stunden je Stück; Werkstücke kann man behalten oder verschenken")


def schenken_text(welt: Welt, b: Bewohner) -> str:
    if not schaetze(welt, b):
        return ""
    return ("Schenken: eines deiner Werkstücke an jemanden (\"schenken\") – du gibst es ihm, sobald du ihn "
            "triffst.")


def werkstueck_aus(roh: Any) -> str:
    return _text(roh, WERKSTUECK_ZEICHEN) or "eine kleine Schnitzerei"


def arbeiten(welt: Welt, b: Bewohner, plan: dict[str, Any], minuten: int) -> None:
    """Eine Weile am Werkstück arbeiten (handeln.py); fertig nach HANDWERK_STUNDEN."""
    b.taetigkeit, b.ziel = ARBEIT, None
    stand = welt.aufzeichnungen.setdefault(ARBEIT, {})
    eintrag = stand.setdefault(str(b.id), {"minuten": 0})
    eintrag["minuten"] += minuten
    if eintrag["minuten"] < HANDWERK_STUNDEN * 60:
        return
    eintrag["minuten"] = 0
    was = werkstueck_aus(plan.get("werkstueck"))
    liste = welt.aufzeichnungen.setdefault(SCHAETZE, {}).setdefault(str(b.id), [])
    if len(liste) >= SCHAETZE_MAX:
        gedaechtnis.merken(welt, b, Erinnerung(
            tick=welt.tick, art="abgelehnt", wichtigkeit=3,
            text=f"Ich habe {was} fertig, aber keinen Platz mehr für noch ein Werkstück – ich lege es weg."))
        return
    liste.append({"was": was, "von": b.id, "name": b.name, "tick": welt.tick})
    welt.melde("handwerk", f"{b.name} hat {was} fertig.", (b.id,), was=was)


def _finden(liste: list[dict[str, Any]], was: str) -> int | None:
    was = was.lower()
    for i, s in enumerate(liste):
        if s["was"].lower() == was:
            return i
    for i, s in enumerate(liste):
        if was and (was in s["was"].lower() or s["was"].lower() in was):
            return i
    return 0 if len(liste) == 1 else None


def schenken_pruefen(welt: Welt, b: Bewohner, daten: Any) -> tuple[dict[str, Any] | None, str]:
    if not isinstance(daten, dict):
        return None, ""
    was, wen = _text(daten.get("was"), WERKSTUECK_ZEICHEN), _text(daten.get("wen"), 40).lower()
    if not was and not wen:
        return None, ""
    liste = schaetze(welt, b)
    i = _finden(liste, was)
    if i is None:
        return None, f"Ich wollte {was or 'etwas'} verschenken, habe aber kein solches Werkstück."
    ziel = next((x for x in welt.bewohner.values() if x.lebendig and x.id != b.id and x.name.lower() == wen), None)
    if ziel is None:
        return None, f"Ich wollte {liste[i]['was']} verschenken, aber an wen?"
    return {"was": liste[i]["was"], "wen": ziel.id, "stand": "offen"}, ""


def system_schenken(welt: Welt, zufall: Any = None) -> None:
    tag = welt.tick // welt.ticks_pro_tag
    for b in sorted(welt.bewohner.values(), key=lambda x: x.id):
        s = b.plan.get("schenken")
        if (not b.lebendig or b.plan.get("tag") != tag or not isinstance(s, dict) or s.get("stand") != "offen"
                or b.taetigkeit == "schlafen"):
            continue
        r = welt.bewohner.get(s["wen"])
        if r is None or not r.lebendig or r.taetigkeit == "schlafen" or math.dist((b.x, b.y), (r.x, r.y)) > NAH:
            continue
        liste = welt.aufzeichnungen.get(SCHAETZE, {}).get(str(b.id), [])
        i = _finden(liste, s["was"])
        s["stand"] = "erledigt"
        if i is None:
            continue
        stueck = liste.pop(i)
        neu = welt.aufzeichnungen.setdefault(SCHAETZE, {}).setdefault(str(r.id), [])
        neu.append({**stueck, "von": b.id, "name": b.name, "tick": welt.tick})
        del neu[:-SCHAETZE_MAX]
        welt.melde("geschenk", f"{b.name} schenkt {r.name} {stueck['was']}.", (b.id, r.id), was=stueck["was"])
