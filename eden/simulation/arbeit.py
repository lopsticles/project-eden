"""Arbeit und Wirtschaftsjahr: säen, wachsen, ernten, Holz, Stein, Sammeln, Heizen.

Felder speichern ihren Zustand im Vorrat des Ortes:
    "aussaat": 0..100  Prozent der Fläche bestellt (Frühling)
    "ertrag":  Portionen, die auf dem Feld wachsen bzw. reif sind (Sommer/Herbst)
Das Lager hält "nahrung", "holz" und "stein".
"""

from __future__ import annotations

import random

from eden.simulation import (
    bauen,
    eingriffe,
    fertigkeiten,
    gesundheit,
    kalender,
    lagerbuch,
    tagesgeschehen,
    wetter,
)
from eden.simulation.karte import Ort
from eden.simulation.modell import Bewohner, Welt

# Felder
STUNDEN_SAAT_PRO_FELD = 300  # Arbeitsstunden für ein ganzes Feld
VOLLER_ERTRAG = 3500.0  # Portionen pro voll bestelltem Feld
ERNTE_PRO_STUNDE = 25.0
# Sonstige Arbeit, Menge pro Arbeitsstunde
HOLZ_PRO_STUNDE = 3.0
STEIN_PRO_STUNDE = 2.0
SAMMELN_PRO_STUNDE = 0.15  # Beeren, Pilze, Kräuter im Wald (nicht im Winter); nur Notbehelf
# Was das Dorf auf Vorrat haben will
HOLZ_ZIEL = 2000.0  # reicht für einen Winter
STEIN_ZIEL = 300.0
NAHRUNG_RESERVE = 600.0  # darunter wird gesammelt
# Heizen: Das Lagerfeuer verbrennt im Winter pro Nachtstunde so viel Holz
HOLZ_PRO_WINTERNACHT_STUNDE = 2.0

# Werkzeug (Phase 7.3): nur in einer fertigen Werkstatt; mit Werkzeug in der Habe geht Arbeit schneller
WERKZEUG_STUNDEN = 4.0  # Arbeitsstunden je Stück
WERKZEUG_MATERIAL = {"holz": 2.0, "stein": 1.0}  # je Stück
WERKZEUG_BONUS = 1.5  # so viel mehr schafft, wer Werkzeug hat
WERKZEUG_ABNUTZUNG = 0.02  # Stück je Arbeitsstunde (ein Werkzeug hält etwa 50 Stunden)

ARBEITEN = ("säen", "ernten", "holzen", "sammeln", "steine", "werkzeug")
WARE_TEXT = {"nahrung": "Nahrung", "holz": "Holz", "stein": "Stein", "werkzeug": "Werkzeug"}


def _lager(welt: Welt) -> Ort | None:
    return next((o for o in welt.orte.values() if o.art == "lager"), None)


def _felder(welt: Welt) -> list[Ort]:
    return [o for o in welt.orte.values() if o.art == "feld"]


def _jahreszeit(welt: Welt) -> str:
    return kalender.zeitpunkt(welt.tick, welt.ticks_pro_tag).jahreszeit


def arbeitszeit(b: Bewohner, stunde: int) -> bool:
    """Fleißige arbeiten etwa 7–19 Uhr, Faule etwa 9–15 Uhr."""
    fleiss = b.persoenlichkeit.get("fleiss", 0.5)
    return 9 - round(fleiss * 2) <= stunde < 15 + round(fleiss * 4)


def ist_kalt(welt: Welt) -> bool:
    """Im Winter ohne Brennholz frieren die Schlafenden."""
    lager = _lager(welt)
    return _jahreszeit(welt) == "Winter" and (lager is None or lager.vorrat.get("holz", 0) < 1)


def waehle_arbeit(welt: Welt) -> tuple[str, Ort] | None:
    """Was braucht das Dorf gerade am dringendsten? (für alle gleich, pro Tick berechnet)"""
    zeit = _jahreszeit(welt)
    lager = _lager(welt)
    if lager is None:
        return None
    if zeit == "Frühling":
        for feld in _felder(welt):
            if feld.vorrat.get("aussaat", 0) < 100:
                return "säen", feld
    if zeit == "Herbst":
        for feld in _felder(welt):
            if feld.vorrat.get("ertrag", 0) >= 1:
                return "ernten", feld
    orte = {o.art: o for o in welt.orte.values()}
    if lager.vorrat.get("holz", 0) < HOLZ_ZIEL and "holzplatz" in orte:
        return "holzen", orte["holzplatz"]
    if zeit != "Winter" and lager.vorrat.get("nahrung", 0) < NAHRUNG_RESERVE and "holzplatz" in orte:
        return "sammeln", orte["holzplatz"]
    if lager.vorrat.get("stein", 0) < STEIN_ZIEL and "steinbruch" in orte:
        return "steine", orte["steinbruch"]
    return None


def moegliche_arbeiten(welt: Welt, b: Bewohner | None = None) -> dict[str, tuple[Ort, str]]:
    """Was heute überhaupt geht – unabhängig davon, was das Dorf braucht (für die KI).

    Ergebnis: Arbeit → (Ort, kurze Beschreibung für den Plan).
    """
    zeit = _jahreszeit(welt)
    orte = {o.art: o for o in welt.orte.values()}
    lager = _lager(welt)
    vorrat = lager.vorrat if lager else {}
    moeglich: dict[str, tuple[Ort, str]] = {}
    if zeit == "Frühling":
        offen = [f for f in _felder(welt) if f.vorrat.get("aussaat", 0) < 100]
        if offen:
            stand = ", ".join(f"{f.name} {f.vorrat.get('aussaat', 0):.0f} %" for f in _felder(welt))
            moeglich["säen"] = (offen[0], f"Felder bestellen – nur im Frühling (bestellt: {stand})")
    if zeit == "Herbst":
        reif = [f for f in _felder(welt) if f.vorrat.get("ertrag", 0) >= 1]
        if reif:
            menge = sum(f.vorrat.get("ertrag", 0) for f in reif)
            text = (f"die reife Ernte einbringen – etwa {menge:.0f} Portionen stehen auf den "
                    "Feldern und verderben im Winter")
            moeglich["ernten"] = (reif[0], text)
    if "holzplatz" in orte:
        holz = vorrat.get("holz", 0)
        moeglich["holzen"] = (orte["holzplatz"], f"Brennholz für den Winter (im Lager: {holz:.0f})")
        if zeit != "Winter":
            moeglich["sammeln"] = (orte["holzplatz"], "Beeren und Pilze im Wald – wenig Ertrag")
    if "steinbruch" in orte:
        stein = vorrat.get("stein", 0)
        moeglich["steine"] = (orte["steinbruch"], f"Steine brechen (im Lager: {stein:.0f})")
    # Werkzeug nur in einer Werkstatt, in die der Bewohner darf. Früher galt die erste fertige – im
    # Dauerbetrieb (ab Tag 207) Heinrichs verschlossene: allen angeboten, für alle außer ihm abgelehnt.
    werkstatt = next((o for o in bauen.gebaeude(welt) if o.art == "werkstatt" and bauen.ist_fertig(o)
                      and (bauen.darf_hinein(o, b) if b is not None else not o.bau.get("verschlossen"))), None)
    if werkstatt is not None:
        moeglich["werkzeug"] = (werkstatt, (
            f"Werkzeug herstellen in {werkstatt.name} – je Stück {WERKZEUG_STUNDEN:.0f} Stunden, 2 Holz, 1 Stein "
            "(aus dem Lager, oder mit \"ertrag\": \"behalten\" aus deiner Habe); wer Werkzeug hat, schafft "
            "bei der Arbeit und beim Bauen die Hälfte mehr, es nutzt sich ab"))
    return moeglich


def werkzeug_faktor(b: Bewohner, stunden: float) -> float:
    """Mit Werkzeug geht es schneller – und es nutzt sich ab."""
    if b.habe.get("werkzeug", 0.0) < 0.01:
        return 1.0
    b.habe["werkzeug"] = round(max(0.0, b.habe["werkzeug"] - WERKZEUG_ABNUTZUNG * stunden), 4)
    return WERKZEUG_BONUS


def arbeite(welt: Welt, b: Bewohner, arbeit: str, ort: Ort, minuten: int, behalten: bool = False) -> None:
    """`minuten` lang am Ort arbeiten. Ergebnisse gehen ins Lager (oder, wer den Ertrag behalten
    will, in die eigene Habe) bzw. aufs Feld."""
    lager = _lager(welt)
    if lager is None:
        return
    ziel = b.habe if behalten else lager.vorrat
    stunden = (minuten / 60 * (0.75 + 0.5 * b.persoenlichkeit.get("fleiss", 0.5))
               * gesundheit.leistung(b))
    b.taetigkeit = arbeit
    stunden *= fertigkeiten.arbeiten(welt, b, arbeit, minuten / 60)  # Phase 8.5: Können, Übung, Lehren
    if arbeit == "werkzeug":
        _werkzeug(welt, b, ort, stunden, ziel)
        return
    stunden *= werkzeug_faktor(b, minuten / 60)
    if arbeit == "säen":
        vorher = ort.vorrat.get("aussaat", 0.0)
        ort.vorrat["aussaat"] = round(min(100.0, vorher + stunden / STUNDEN_SAAT_PRO_FELD * 100), 3)
        if vorher < 100 <= ort.vorrat["aussaat"]:
            welt.melde("feld", f"{ort.name} ist bestellt.", (b.id,), ort=ort.id)
    elif arbeit == "ernten":
        menge = min(ort.vorrat.get("ertrag", 0.0), ERNTE_PRO_STUNDE * stunden)
        ort.vorrat["ertrag"] = round(ort.vorrat.get("ertrag", 0.0) - menge, 3)
        _einlagern(ziel, "nahrung", menge)
        _buch(welt, b, ziel, "nahrung", menge, "geerntet")
        if ort.vorrat["ertrag"] < 1 and ort.vorrat.get("geerntet_gemeldet", 0) == 0:
            ort.vorrat["geerntet_gemeldet"] = 1
            welt.melde("ernte", f"Die Ernte auf {ort.name} ist eingebracht.", (b.id,), ort=ort.id)
    elif arbeit == "holzen":
        _einlagern(ziel, "holz", HOLZ_PRO_STUNDE * stunden)
        _buch(welt, b, ziel, "holz", HOLZ_PRO_STUNDE * stunden, "gehackt")
    elif arbeit == "steine":
        _einlagern(ziel, "stein", STEIN_PRO_STUNDE * stunden)
        _buch(welt, b, ziel, "stein", STEIN_PRO_STUNDE * stunden, "gebrochen")
    elif arbeit == "sammeln":
        menge = SAMMELN_PRO_STUNDE * stunden * (1 - eingriffe.duerre_staerke(welt))
        if welt.aufzeichnungen.get("dorfleben") and wetter.aktuell(welt)["art"] == "Regen":
            menge *= 1.25  # Pilze im feuchten Wald
        _einlagern(ziel, "nahrung", menge)
        _buch(welt, b, ziel, "nahrung", menge, "gesammelt")


def _werkzeug(welt: Welt, b: Bewohner, werkstatt: Ort, stunden: float, vorrat: dict[str, float]) -> None:
    """Werkzeug herstellen: Material aus `vorrat` (Lager oder Habe), so weit es reicht."""
    if werkstatt.bau and not bauen.darf_hinein(werkstatt, b):
        b.taetigkeit = "ausgesperrt"  # für andere sichtbar: steht vor der Werkstatt (nicht „ohne Arbeit“)
        return
    stueck = stunden / WERKZEUG_STUNDEN
    for ware, je in WERKZEUG_MATERIAL.items():
        stueck = min(stueck, vorrat.get(ware, 0.0) / je)
    if stueck <= 0:
        b.taetigkeit = "ohne_material"  # steht an der Werkstatt, es fehlt Material
        return
    vorher = vorrat.get("werkzeug", 0.0)
    for ware, je in WERKZEUG_MATERIAL.items():
        vorrat[ware] = round(vorrat[ware] - stueck * je, 3)
        _buch(welt, b, vorrat, ware, -stueck * je, "für Werkzeug")
    _einlagern(vorrat, "werkzeug", stueck)
    _buch(welt, b, vorrat, "werkzeug", stueck, "hergestellt")
    if int(vorher) < int(vorrat["werkzeug"]):
        wohin = "für sich" if vorrat is b.habe else "fürs Lager"
        welt.melde("werkzeug", f"{b.name} stellt in {werkstatt.name} ein Werkzeug her ({wohin}).", (b.id,),
                   ort=werkstatt.id)


def _einlagern(vorrat: dict[str, float], ware: str, menge: float) -> None:
    vorrat[ware] = round(vorrat.get(ware, 0.0) + menge, 3)


def _buch(welt: Welt, b: Bewohner, ziel: dict[str, float], ware: str, menge: float, zweck: str) -> None:
    """Ins Lagerbuch (wenn es ins Lager geht) und in die eigene Tagesleistung (tagesgeschehen)."""
    lagerbuch.eintragen_wenn_lager(welt, ziel, b, ware, menge, zweck)
    if menge > 0:
        tagesgeschehen.leisten(welt, b, f"{WARE_TEXT[ware]} {zweck}", menge,
                               "ins Lager" if lagerbuch.ist_lager(welt, ziel) else "für mich")


def system_wirtschaftsjahr(welt: Welt, zufall: random.Random) -> None:
    """Wachstum im Sommer, Verderb im Winter, neue Saison im Frühling, Heizen im Winter."""
    zeit = kalender.zeitpunkt(welt.tick, welt.ticks_pro_tag)
    tagesbeginn = welt.tick % welt.ticks_pro_tag == 0
    saisonbeginn = tagesbeginn and zeit.tag_in_jahreszeit == 1
    stunden = 24 / welt.ticks_pro_tag

    for feld in _felder(welt):
        if zeit.jahreszeit == "Sommer":
            # Wächst über den Sommer bis zum vollen Ertrag der bestellten Fläche.
            zuwachs = VOLLER_ERTRAG * feld.vorrat.get("aussaat", 0.0) / 100 * stunden / (
                kalender.TAGE_PRO_JAHRESZEIT * 24) * (1 - eingriffe.duerre_staerke(welt))
            feld.vorrat["ertrag"] = feld.vorrat.get("ertrag", 0.0) + zuwachs  # ungerundet: kein Drift
        elif saisonbeginn and zeit.jahreszeit == "Winter":
            rest = feld.vorrat.get("ertrag", 0.0)
            if rest >= 1:
                welt.melde("ernte", f"Auf {feld.name} verderben {rest:.0f} Portionen.", ort=feld.id)
            feld.vorrat.update(ertrag=0.0)
        elif saisonbeginn and zeit.jahreszeit == "Frühling":
            feld.vorrat.update(aussaat=0.0, ertrag=0.0, geerntet_gemeldet=0)

    lager = _lager(welt)
    if lager is not None and zeit.jahreszeit == "Winter":
        feuer = next((o.id for o in welt.orte.values() if o.art == "schlafplatz"), None)
        schlafende = any(b.lebendig and b.taetigkeit == "schlafen" and b.ziel in (feuer, None)
                         for b in welt.bewohner.values())  # wer im Haus schläft, braucht kein Feuer
        if schlafende and lager.vorrat.get("holz", 0) >= 1:
            if welt.aufzeichnungen.get("dorfleben") and wetter.aktuell(welt)["grad"] < -5:
                stunden *= 1.12
            vorher = lager.vorrat["holz"]
            lager.vorrat["holz"] = round(
                max(0.0, lager.vorrat["holz"] - HOLZ_PRO_WINTERNACHT_STUNDE * stunden), 3)
            lagerbuch.eintragen(welt, None, "holz", lager.vorrat["holz"] - vorher, "Feuer am Lagerfeuer")
            if lager.vorrat["holz"] < 1:
                welt.melde("vorrat", "Das Brennholz ist aufgebraucht. Das Dorf friert.")
