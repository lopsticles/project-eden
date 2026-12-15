"""Das Lagerbuch (nach der Testwoche, Dezember 2026).

In der Testwoche drehten sich alle 13 Dorfregeln um Listen, Zählen und Gegenzeichnen: Die Bewohner
sahen nur jeden Morgen eine Zahl, die sich änderte, und wollten wissen, wer was genommen hatte – die
Welt konnte es ihnen nicht sagen. Jetzt hält sie fest, was offen ins Lager kommt und es verlässt:

- Wer etwas offen nimmt, ablegt, erarbeitet, verbaut, isst – und was das Feuer verbrennt oder durch
  Verderb verloren geht (Eingriffe, mit einer Ursache statt „Das Lager verändert sich“).
- Heimlich Genommenes steht NICHT darin. Es fällt nur auf, wenn man den Bestand mit dem Buch vergleicht.

Lesen kann es nur, wer am Lager ist (wach, höchstens LESEWEITE Felder): Er merkt sich einmal am Tag,
was seit gestern darin steht. Den Bestand und wie er sich seit gestern früh verändert hat, sieht
dagegen jeder im Tagesplan (lage_text).

Gespeichert in welt.aufzeichnungen: "lagerbuch" (Einträge je Tag, Person, Zweck und Ware, aufsummiert;
BUCH_TAGE Tage) und "lager_gestern" (Bestand zur Planstunde des Vortags).
"""

from __future__ import annotations

import math
import random
from typing import Any

from eden.simulation import gedaechtnis
from eden.simulation.modell import Bewohner, Erinnerung, Welt

BUCH_TAGE = 7
LESEWEITE = 2.0  # Felder
PLAN_STUNDE = 5  # = denken.PLAN_STUNDE (kein Import: denken hängt von vielem ab)
ART = "lagerbuch"
WAREN = {"nahrung": "Nahrung", "holz": "Holz", "stein": "Stein", "werkzeug": "Werkzeug"}
ZEILEN_JE_WARE = 8


def _lager(welt: Welt):
    return next((o for o in welt.orte.values() if o.art == "lager"), None)


def ist_lager(welt: Welt, vorrat: dict[str, float]) -> bool:
    lager = _lager(welt)
    return lager is not None and vorrat is lager.vorrat


def eintragen(welt: Welt, wer: Bewohner | None, ware: str, menge: float, zweck: str) -> None:
    """`menge` > 0: ins Lager, < 0: heraus. `wer` None: ohne Person (Feuer, Verderb …)."""
    if abs(menge) < 1e-6:
        return
    tag = welt.tick // welt.ticks_pro_tag
    buch: list[dict[str, Any]] = welt.aufzeichnungen.setdefault(ART, [])
    wer_id = wer.id if wer is not None else None
    for e in reversed(buch):
        if e["tag"] != tag:
            break
        if e["wer"] == wer_id and e["zweck"] == zweck and e["ware"] == ware and (e["menge"] > 0) == (menge > 0):
            e["menge"] = round(e["menge"] + menge, 3)
            e["bis"] = welt.tick
            return
    buch.append({"tag": tag, "von": welt.tick, "bis": welt.tick, "wer": wer_id,
                 "name": wer.name if wer is not None else None, "zweck": zweck, "ware": ware,
                 "menge": round(menge, 3)})
    while buch and buch[0]["tag"] < tag - BUCH_TAGE:
        buch.pop(0)


def eintragen_wenn_lager(welt: Welt, vorrat: dict[str, float], wer: Bewohner | None, ware: str,
                         menge: float, zweck: str) -> None:
    if ist_lager(welt, vorrat):
        eintragen(welt, wer, ware, menge, zweck)


def seit_text(welt: Welt, seit_tick: int) -> str:
    """Was seit `seit_tick` im Buch steht – je Ware, die größten Posten zuerst."""
    posten = [e for e in welt.aufzeichnungen.get(ART, []) if e["bis"] >= seit_tick]
    teile = []
    for ware, name in WAREN.items():
        je = [e for e in posten if e["ware"] == ware]
        gegessen = [e for e in je if e["zweck"] == "gegessen" and e["menge"] < 0]
        if len({e["wer"] for e in gegessen}) > 1:  # sonst füllt das Essen alle Zeilen (Testwelt 54644)
            je = [e for e in je if e not in gegessen] + [{
                "name": f"{len({e['wer'] for e in gegessen})} Personen zusammen", "zweck": "gegessen",
                "menge": sum(e["menge"] for e in gegessen)}]
        je = [e for e in je if abs(e["menge"]) >= 0.5]
        if not je:
            continue
        je.sort(key=lambda e: -abs(e["menge"]))
        zeilen = [f"{e['name'] + ' ' if e['name'] else ''}{e['menge']:+.0f} ({e['zweck']})".replace("-", "−")
                  for e in je[:ZEILEN_JE_WARE]]
        if len(je) > ZEILEN_JE_WARE:
            rest = sum(e["menge"] for e in je[ZEILEN_JE_WARE:])
            zeilen.append(f"weitere {rest:+.0f}".replace("-", "−"))
        teile.append(f"{name}: " + ", ".join(zeilen))
    return "; ".join(teile)


GELESEN = "Im Lagerbuch steht seit gestern: "
# Welt 54644 (Dez. 2026): Das Dorf beschloss Regel um Regel, jede Lieferung auf einer Versammlung zu melden,
# und hielt bis zu 30 Versammlungen am Tag ab – das Buch hält es längst fest (Nutzerentscheidung 12.12.2026).
# Welt „Eden“ (Dez. 2026): Wer offen nahm, galt trotzdem als Dieb („nimmt heimlich ohne Anmeldung“) –
# offen Genommenes steht mit Name und Vermerk im Buch, das ist die Anmeldung.
AUTOMATISCH = ("Was du ablieferst oder offen nimmst, steht automatisch im Lagerbuch, beim Nehmen mit deinem "
               "Vermerk, wofür – eine eigene Anmeldung braucht es dafür nicht.")


def gelesen_text(welt: Welt, b: Bewohner) -> str:
    """Für den Tagesplan, gleich unter der Lagerzeile: was `b` seit gestern selbst im Buch gelesen hat.
    Testwelt 54644: Alle lasen es fast täglich, aber die Erinnerung (Wichtigkeit 4) kam kaum je in eine
    Anfrage – jeden Morgen sahen alle nur „Stein −25“ ohne Namen und beschlossen Regel um Regel, jede
    Entnahme auf der Versammlung anzumelden."""
    if _lager(welt) is None:
        return ""
    e = next((e for e in reversed(b.gedaechtnis) if e.art == ART and e.tick >= welt.tick - welt.ticks_pro_tag), None)
    if e is None:
        return f"Ins Lagerbuch (man liest es am Lager) hast du seit gestern nicht geschaut. {AUTOMATISCH}"
    tage = welt.tick // welt.ticks_pro_tag - e.tick // welt.ticks_pro_tag
    wann = ("heute" if tage == 0 else "gestern") + " " + gedaechtnis.tageszeit(
        e.tick % welt.ticks_pro_tag * 24 // welt.ticks_pro_tag)
    inhalt = e.text.removeprefix(GELESEN).rstrip(".")
    return f"Im Lagerbuch am Lager hast du {wann} gelesen, was seit dem Tag davor darin steht: {inhalt}. {AUTOMATISCH}"


def veraenderung_text(welt: Welt) -> str:
    """„seit gestern früh: Nahrung −40, Holz +60“ – leer, wenn es keinen Vergleich gibt."""
    gestern = welt.aufzeichnungen.get("lager_gestern")
    lager = _lager(welt)
    if not gestern or lager is None:
        return ""
    teile = []
    for ware, name in WAREN.items():
        diff = lager.vorrat.get(ware, 0.0) - gestern["vorrat"].get(ware, 0.0)
        if abs(diff) >= 0.5:
            teile.append(f"{name} {diff:+.0f}".replace("-", "−"))
    return f"seit gestern früh: {', '.join(teile)}" if teile else "seit gestern früh unverändert"


def system_lagerbuch(welt: Welt, zufall: random.Random) -> None:
    """Den Bestand zur Planstunde festhalten (nach den Plänen) und wer am Lager ist, liest im Buch."""
    lager = _lager(welt)
    if lager is None:
        return
    stunde = welt.tick % welt.ticks_pro_tag * 24 // welt.ticks_pro_tag
    if stunde == PLAN_STUNDE:
        welt.aufzeichnungen["lager_gestern"] = {"tick": welt.tick,
                                                "vorrat": {w: round(lager.vorrat.get(w, 0.0), 3) for w in WAREN}}
    beginn = welt.tick // welt.ticks_pro_tag * welt.ticks_pro_tag
    for b in sorted(welt.bewohner.values(), key=lambda x: x.id):
        if (not b.lebendig or b.taetigkeit == "schlafen"
                or math.dist((b.x, b.y), (lager.x, lager.y)) > LESEWEITE):
            continue
        if any(e.art == ART and e.tick >= beginn for e in reversed(b.gedaechtnis[-60:])):
            continue  # heute schon gelesen
        text = seit_text(welt, welt.tick - welt.ticks_pro_tag)
        if text:
            gedaechtnis.merken(welt, b, Erinnerung(tick=welt.tick, art=ART,
                                                   text=f"{GELESEN}{text}.", wichtigkeit=4))
