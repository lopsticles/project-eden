"""Eingriffe der übergeordneten Instanz („God Mode“).

Ein Eingriff verändert die Welt zum aktuellen Zeitpunkt und wird mit allen Werten ins
Protokoll geschrieben (Art „eingriff“), damit ein Experiment exakt nachgestellt werden kann.
Länger wirkende Eingriffe (Dürre) stehen in `welt.lage` und enden von selbst.
"""

from __future__ import annotations

import random

from eden.simulation.modell import Welt

SEUCHE_SCHWERE = (40.0, 70.0)


class EingriffFehler(ValueError):
    pass


def duerre_staerke(welt: Welt) -> float:
    """0 = keine Dürre, 1 = nichts wächst mehr."""
    return float(welt.lage.get("duerre", {}).get("staerke", 0.0))


def duerre(welt: Welt, tage: int = 60, staerke: float = 0.7) -> str:
    if tage < 1 or not 0 < staerke <= 1:
        raise EingriffFehler("Dürre braucht --tage ≥ 1 und eine Stärke zwischen 0 und 1.")
    bis = welt.tick + tage * welt.ticks_pro_tag
    welt.lage["duerre"] = {"staerke": staerke, "bis": bis}
    text = f"Eine Dürre bricht aus (Stärke {staerke:.0%}, {tage} Tage)."
    welt.melde("eingriff", text, eingriff="duerre", tage=tage, staerke=staerke)
    return text


def regen(welt: Welt) -> str:
    if "duerre" not in welt.lage:
        raise EingriffFehler("Es herrscht keine Dürre.")
    del welt.lage["duerre"]
    welt.aufzeichnungen["regen_bis"] = welt.tick + max(1, welt.ticks_pro_tag // 4)
    text = "Regen setzt ein – die Dürre ist vorbei."
    welt.melde("eingriff", text, eingriff="regen")
    return text


def seuche(welt: Welt, anteil: float = 0.5) -> str:
    if not 0 < anteil <= 1:
        raise EingriffFehler("Der Anteil muss zwischen 0 und 1 liegen.")
    lebende = [b for b in welt.bewohner.values() if b.lebendig]
    if not lebende:
        raise EingriffFehler("Es lebt niemand mehr.")
    # Eigener, wiederholbarer Zufall für diesen Eingriff.
    zufall = random.Random(f"seuche:{welt.startwert}:{welt.tick}")
    anzahl = max(1, round(len(lebende) * anteil))
    betroffene = sorted(zufall.sample(lebende, anzahl), key=lambda b: b.id)
    for b in betroffene:
        b.krankheit = round(max(b.krankheit, zufall.uniform(*SEUCHE_SCHWERE)), 3)
    namen = ", ".join(b.name for b in betroffene)
    text = f"Eine Seuche bricht aus: {anzahl} Bewohner erkranken ({namen})."
    welt.melde("eingriff", text, tuple(b.id for b in betroffene), eingriff="seuche",
               anteil=anteil)
    return text


# Was die Bewohner bei einer Vorratsänderung sehen (Testwoche Dez. 2026: „Das Lager verändert sich:
# holz -15000“ ohne Grund – das Dorf suchte Diebe). Weniger: (Ursache im Lagerbuch, Satz); mehr: Fund.
URSACHE = {
    "nahrung": ("verdorben", "Mäuse und Fäulnis verderben {n} Nahrung im Lager."),
    "holz": ("verrottet", "Nässe lässt {n} Holz im Lager verrotten."),
    "stein": ("abgerutscht", "Ein Teil des Steinhaufens rutscht ab – {n} Stein sind nicht mehr zu gebrauchen."),
    "werkzeug": ("zerbrochen", "{n} Werkzeug im Lager zerbrechen."),
}
FUND = ("gefunden", "Im Lager findet sich mehr als gedacht: {n} {ware}.")
WARE_NAME = {"nahrung": "Nahrung", "holz": "Holz", "stein": "Stein", "werkzeug": "Werkzeug"}


def vorrat(welt: Welt, **mengen: float) -> str:
    from eden.simulation import lagerbuch  # spät: lagerbuch → gedaechtnis → modell

    lager = next((o for o in welt.orte.values() if o.art == "lager"), None)
    if lager is None:
        raise EingriffFehler("Es gibt kein Lager.")
    mengen = {ware: float(m) for ware, m in mengen.items() if m}
    if not mengen:
        raise EingriffFehler("Keine Mengen angegeben, z. B. --nahrung 500.")
    saetze = []
    for ware, menge in mengen.items():
        vorher = lager.vorrat.get(ware, 0.0)
        lager.vorrat[ware] = max(0.0, vorher + menge)
        diff = lager.vorrat[ware] - vorher
        if abs(diff) < 0.5:
            continue
        zweck, satz = URSACHE.get(ware, ("verloren", "{n} " + WARE_NAME.get(ware, ware) + " gehen verloren.")) \
            if diff < 0 else FUND
        lagerbuch.eintragen(welt, None, ware, diff, zweck)
        saetze.append(satz.format(n=f"{abs(diff):.0f}", ware=WARE_NAME.get(ware, ware)))
    text = " ".join(saetze) or "Im Lager ändert sich nichts."
    welt.melde("eingriff", text, eingriff="vorrat", **mengen)
    return text


def system_lage(welt: Welt, zufall: random.Random) -> None:
    """Zeitlich begrenzte Lagen beenden."""
    d = welt.lage.get("duerre")
    if d is not None and welt.tick >= d["bis"]:
        del welt.lage["duerre"]
        welt.melde("lage", "Die Dürre ist vorüber.")


# --- Aufräumen (Testwelt 54644, Dez. 2026) -----------------------------------------------------
# Ein Fehler bei Versammlungs-Bauten legte 13 leere Baustellen an, die allen Platz am Lagerfeuer
# belegten; dazu kamen wortgleiche Regeln. Beides räumt die übergeordnete Instanz weg – mit Meldung.



def baustellen_entfernen(welt: Welt) -> str:
    """Leere Baustellen entfernen: nicht fertig, Fortschritt unter 1 %, und entweder ganz ohne
    Material oder allen gehörend (deren Material kommt ins Lager). Private Baustellen mit Material
    bleiben – das Material gehört jemandem."""
    from eden.simulation import bauen  # spät: bauen → gedaechtnis → modell

    weg = bauen.leere_baustellen(welt)
    if not weg:
        raise EingriffFehler("Es gibt keine leeren Baustellen.")
    ids = bauen.entfernen(welt, weg)
    namen = ", ".join(o.name for o in weg)
    text = (f"{len(weg)} kaum begonnene Baustellen sind verschwunden: {namen}. "
            "Was an Material dort lag, ist im Lager.")
    welt.melde("eingriff", text, eingriff="baustellen", orte=sorted(ids))
    return text


def baustellen_umbenennen(welt: Welt) -> str:
    """Bauten, die nur wie ein Bewohner heißen („Arnold“), bekommen einen Namen wie „Haus von Arnold“."""
    from eden.simulation import bauen

    umbenannt = []
    for ort in sorted(bauen.gebaeude(welt), key=lambda o: o.id):
        neu = bauen.ohne_personennamen(welt, ort.name, bauen.KATALOG[ort.art])
        if neu == ort.name:
            continue
        if any(o.name.lower() == neu.lower() for o in welt.orte.values()):
            neu = next(f"{neu} ({n})" for n in range(2, 100)
                       if not any(o.name.lower() == f"{neu} ({n})".lower() for o in welt.orte.values()))
        umbenannt.append((ort.name, neu))
        ort.name = neu
    if not umbenannt:
        raise EingriffFehler("Kein Bau heißt wie ein Bewohner.")
    liste = ", ".join(f"„{a}“ heißt jetzt „{n}“" for a, n in umbenannt)
    text = f"Bauten umbenannt: {liste}."
    welt.melde("eingriff", text, eingriff="baustellennamen")
    return text


def alle_regeln(welt: Welt) -> str:
    """Alle geltenden Dorfregeln aufheben – das Dorf fängt ohne Regeln neu an."""
    from eden.simulation import versammlung

    weg = versammlung.aktive_regeln(welt)
    if not weg:
        raise EingriffFehler("Es gelten keine Dorfregeln.")
    for r in weg:
        r["aufgehoben"] = welt.tick
        r["gestrichen"] = "eingriff"
    text = f"Alle {len(weg)} Dorfregeln sind aufgehoben – das Dorf fängt ohne Regeln neu an."
    welt.melde("eingriff", text, eingriff="alle_regeln", regeln=[r["id"] for r in weg])
    return text


def doppelte_regeln(welt: Welt) -> str:
    """Geltende Regeln streichen, die fast gleich lauten wie eine ältere geltende Regel."""
    from eden.simulation import versammlung  # spät: versammlung → gespraeche → …

    gestrichen = []
    behalten: list[dict] = []
    for r in sorted(versammlung.aktive_regeln(welt), key=lambda r: r["id"]):
        gleich = next((a for a in behalten if versammlung.fast_gleich(a["text"], r["text"])), None)
        if gleich is None:
            behalten.append(r)
            continue
        r["aufgehoben"] = welt.tick
        r["gestrichen"] = gleich["id"]
        gestrichen.append((r["id"], gleich["id"]))
    if not gestrichen:
        raise EingriffFehler("Keine Regel lautet fast gleich wie eine ältere.")
    liste = ", ".join(f"{r} (wie {a})" for r, a in gestrichen)
    text = f"Doppelte Dorfregeln sind gestrichen – sie lauteten fast gleich wie ältere: {liste}."
    welt.melde("eingriff", text, eingriff="regeln", regeln=[r for r, _ in gestrichen])
    return text
