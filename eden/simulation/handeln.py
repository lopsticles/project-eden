"""Handeln nach Regeln: Jeder Bewohner entscheidet pro Tick, was er tut.

Reihenfolge der Dringlichkeit:
  1. starker Durst / Hunger (auch nachts; vor dem Schlafengehen schon früher)
  2. Schlaf (nachts, bei Erschöpfung, oder weiterschlafen bis ausgeruht); Kranke ruhen
  3. Durst / Hunger
  4. während der eigenen Arbeitszeit: arbeiten, was das Dorf braucht (siehe arbeit.py)
  5. sonst frei umherlaufen

Ab Phase 4 kann ein Sprachmodell diese Entscheidungen für wichtige Momente übernehmen;
die Regeln bleiben dann die Rückfallebene.
"""

from __future__ import annotations

import math
import random

from eden.simulation import (
    arbeit,
    austausch,
    bauen,
    dorfleben,
    feuer,
    gesundheit,
    handlungen,
    handwerk,
    kalender,
    kinder,
    lagerbuch,
    versammlung,
    wege,
)
from eden.simulation.denken import aktueller_plan
from eden.simulation.karte import Ort, ist_begehbar
from eden.simulation.modell import Bewohner, Welt

WACH_VON, WACH_BIS = 7, 21
ABEND_AB = 20  # ab hier: vor dem Schlafengehen noch trinken und essen
MINUTEN_PRO_FELD = 10  # Gehgeschwindigkeit: 6 Felder pro Stunde
MINUTEN_TRINKEN = 20
MINUTEN_ESSEN = 20  # pro Portion

DURST_AB = 40.0
HUNGER_AB = 45.0
VOR_DEM_SCHLAF = 30.0  # vor dem Schlafengehen schon bei so viel höheren Werten trinken/essen
RISIKO_SPANNE = 20.0  # Risikofreude 0..1 verschiebt die Schwellen um ±10
NOTFALL_AB = 15.0  # so dringend, dass man auch nachts aufsteht
ERSCHOEPFT_AB = 15.0
AUSGERUHT_AB = 90.0  # morgens weiterschlafen, bis diese Energie erreicht ist
SATT_BIS = 85.0
HUNGER_SPARSAM = 25.0  # Plan „sparsam essen“: erst bei echtem Hunger …
SATT_SPARSAM = 60.0  # … und nur bis hierhin
PORTION = 40.0  # Sättigung pro Portion Nahrung


def _stunde(welt: Welt) -> int:
    return kalender.zeitpunkt(welt.tick, welt.ticks_pro_tag).stunde


def ist_nacht(welt: Welt) -> bool:
    return not WACH_VON <= _stunde(welt) < WACH_BIS


def _ort(welt: Welt, art: str) -> Ort | None:
    return next((o for o in welt.orte.values() if o.art == art), None)


def entscheide(
    b: Bewohner, nacht: bool, essen_da: bool, abend: bool = False, sparsam: bool = False
) -> tuple[str, str] | None:
    """Was will der Bewohner? Liefert (Tätigkeit, Ortsart) oder None für „frei“."""
    w = b.beduerfnisse
    # Vorsichtige gehen früher zum Brunnen, Risikofreudige warten länger.
    verschiebung = (0.5 - b.persoenlichkeit.get("risikofreude", 0.5)) * RISIKO_SPANNE
    # Wer bald schlafen geht, trinkt und isst vorher noch, damit die Nacht reicht.
    vor_dem_schlaf = (nacht or abend) and b.taetigkeit != "schlafen"
    if vor_dem_schlaf:
        verschiebung += VOR_DEM_SCHLAF
    wuensche = []
    if w["durst"] < DURST_AB + verschiebung:
        wuensche.append((w["durst"], "trinken", "brunnen"))
    hunger_ab = HUNGER_SPARSAM if sparsam else HUNGER_AB + verschiebung
    if w["saettigung"] < hunger_ab and essen_da:
        wuensche.append((w["saettigung"], "essen", "lager"))
    wuensche.sort()

    if wuensche and (wuensche[0][0] < NOTFALL_AB or vor_dem_schlaf):
        return wuensche[0][1], wuensche[0][2]
    if b.krankheit >= gesundheit.RUHEN_AB and not nacht:
        if wuensche:
            return wuensche[0][1], wuensche[0][2]
        return "ruhen", "schlafplatz"
    muede = (nacht or w["energie"] < ERSCHOEPFT_AB
             or (b.taetigkeit == "schlafen" and w["energie"] < AUSGERUHT_AB))
    if muede:
        return "schlafen", "schlafplatz"
    if wuensche:
        return wuensche[0][1], wuensche[0][2]
    return None


def _besuch(welt: Welt, b: Bewohner, plan: dict) -> Bewohner | None:
    """Wen will der Bewohner laut Plan heute noch treffen? (None = niemanden mehr)"""
    ziel = plan.get("treffen")
    if ziel is None or plan.get("getroffen") or ist_nacht(welt):
        return None
    partner = welt.bewohner.get(ziel)
    return partner if partner is not None and partner.lebendig else None


def _ausfuehren(welt: Welt, b: Bewohner, taetigkeit: str, ort: Ort, satt_bis: float = SATT_BIS) -> int:
    """Tätigkeit am Ort ausführen; liefert die verbrauchten Minuten (0 = nichts zu tun)."""
    b.taetigkeit = taetigkeit
    if taetigkeit == "trinken":
        b.beduerfnisse["durst"] = 100.0
        return MINUTEN_TRINKEN
    if taetigkeit == "essen":
        vorrat = ort.vorrat.get("nahrung", 0.0)
        if vorrat < 1 or b.beduerfnisse["saettigung"] >= satt_bis:
            return 0
        ort.vorrat["nahrung"] = vorrat - 1
        lagerbuch.eintragen_wenn_lager(welt, ort.vorrat, b, "nahrung", -1, "gegessen")
        b.beduerfnisse["saettigung"] = min(100.0, b.beduerfnisse["saettigung"] + PORTION)
        if ort.vorrat["nahrung"] < 1:
            welt.melde("vorrat", f"{ort.name}: Die Nahrung ist aufgebraucht.", (b.id,),
                       ort=ort.id)
        return MINUTEN_ESSEN
    return 0  # schlafen/ruhen: dauert, bis entscheide() etwas anderes will


def _eigenes_essen(b: Bewohner, satt_bis: float) -> int:
    if b.beduerfnisse["saettigung"] >= satt_bis:
        return 0
    b.habe["nahrung"] = round(b.habe["nahrung"] - 1, 3)
    b.beduerfnisse["saettigung"] = min(100.0, b.beduerfnisse["saettigung"] + PORTION)
    b.taetigkeit = "essen"
    return MINUTEN_ESSEN


def _umherstreifen(welt: Welt, b: Bewohner, plan: dict, minuten: int) -> None:
    """Ein Stück des Streifzugs gehen; am Ziel das nächste wählen."""
    ziel = plan.get("streifziel")
    if not ziel or (math.floor(b.x), math.floor(b.y)) == tuple(ziel):
        ziel = plan["streifziel"] = list(handlungen.streifziel(welt, b))
    felder = min(wege.schritte_bis(welt.karte, (b.x, b.y), tuple(ziel)), minuten // MINUTEN_PRO_FELD)
    if felder > 0:
        b.x, b.y, _ = wege.gehe(welt.karte, b.x, b.y, tuple(ziel), felder)
    b.taetigkeit, b.ziel = "umherstreifen", None


def system_handeln(welt: Welt, zufall: random.Random) -> None:
    nacht = ist_nacht(welt)
    abend = _stunde(welt) >= ABEND_AB
    minuten_pro_tick = 24 * 60 // welt.ticks_pro_tag
    stunde = _stunde(welt)
    orte = {art: _ort(welt, art) for art in ("brunnen", "lager", "schlafplatz")}
    lager = orte["lager"]

    dorfleben.planen(welt, stunde)
    for b in welt.bewohner.values():
        if not b.lebendig:
            continue
        # Zufall immer ziehen, damit der Verlauf nicht davon abhängt, wer gerade läuft.
        dx, dy = zufall.uniform(-0.5, 0.5), zufall.uniform(-0.5, 0.5)

        if kinder.stufe(welt, b) == "kleinkind":  # Phase 8.4: bleibt bei Mutter oder Vater
            kinder.kleinkind_handeln(welt, b, nacht, lager, orte["schlafplatz"])
            continue

        # Im Gespräch: beisammen bleiben – außer bei Not oder wenn es Nacht wird.
        if welt.im_gespraech.get(b.id, -1) > welt.tick:
            w = b.beduerfnisse
            not_ = w["durst"] < NOTFALL_AB or (w["saettigung"] < NOTFALL_AB and lager is not None
                                              and lager.vorrat.get("nahrung", 0.0) >= 1)
            if not (not_ or nacht):
                b.taetigkeit = "reden"
                continue
            welt.im_gespraech.pop(b.id, None)

        # Innerhalb eines Ticks kann man mehreres erledigen, solange die Zeit reicht:
        # z. B. zum Brunnen gehen, trinken, zum Lager gehen, essen.
        zeit = minuten_pro_tick
        while zeit > 0:
            eigenes = b.habe.get("nahrung", 0.0) >= 1
            essen_da = eigenes or (lager is not None and lager.vorrat.get("nahrung", 0.0) >= 1)
            plan = aktueller_plan(welt, b)
            if (folge := plan.get("danach")) and stunde >= folge["von"]:
                plan.pop("danach")
                plan.pop("streifziel", None)
                if not folge.get("vorhaben") and plan.get("vorhaben"):
                    folge["vorhaben"] = plan["vorhaben"]
                plan.update(folge)
                plan["getroffen"] = False
            sparsam = plan.get("essen") == "sparsam"
            wunsch = entscheide(b, nacht, essen_da, abend, sparsam)
            if wunsch is not None and wunsch[0] == "essen" and eigenes:  # Eigenes isst man, wo man ist
                verbraucht = _eigenes_essen(b, SATT_SPARSAM if sparsam else SATT_BIS)
                if verbraucht == 0:
                    break
                zeit -= verbraucht
                continue
            ort = orte.get(wunsch[1]) if wunsch else None
            if wunsch is not None and wunsch[0] in ("schlafen", "ruhen") and (bett := bauen.schlafplatz(welt, b)):
                ort = bett  # im eigenen Gebäude statt am Lagerfeuer
            tun = plan.get("tun")
            treffen = versammlung.wohin(welt, b, plan) if wunsch is None and welt.versammlungen else None
            if treffen is not None and treffen[0] is not None:
                wunsch, ort = ("versammlung", ""), treffen[0]
            vorhaben = plan.get("austausch")
            if wunsch is None and not nacht and isinstance(vorhaben, dict) and austausch.schritt(
                    welt, b, vorhaben, zeit, MINUTEN_PRO_FELD):
                break
            if wunsch is None and handlungen.im_zeitraum(b, plan, stunde) and tun == "bauen" \
                    and isinstance(plan.get("bau"), dict) and bauen.schritt(
                        welt, b, plan["bau"], zeit, MINUTEN_PRO_FELD, zufall):
                break
            if wunsch is None and handlungen.im_zeitraum(b, plan, stunde) and tun == "umherstreifen":
                _umherstreifen(welt, b, plan, zeit)
                break
            if wunsch is None and handlungen.im_zeitraum(b, plan, stunde) and tun == "handwerk":
                handwerk.arbeiten(welt, b, plan, zeit)
                break
            if wunsch is None and handlungen.im_zeitraum(b, plan, stunde):
                geplant = plan.get("arbeit")
                if tun == "gehen" and plan.get("wo") in welt.orte:
                    wunsch, ort = ("verweilen", ""), welt.orte[plan["wo"]]
                elif tun in dorfleben.FREIZEIT and plan.get("wo") in welt.orte:
                    wunsch, ort = (tun, ""), welt.orte[plan["wo"]]
                elif tun == "ausruhen" and orte["schlafplatz"] is not None:
                    wunsch, ort = ("ruhen", "schlafplatz"), bauen.schlafplatz(welt, b) or orte["schlafplatz"]
                elif geplant == "keine":
                    auftrag = None  # selbst entschieden: heute frei
                else:
                    if geplant:
                        # Zutritt und Feldstand können selbst im selben Takt verschieden sein.
                        moeglich = arbeit.moegliche_arbeiten(welt, b)
                        auftrag = (geplant, moeglich[geplant][0]) if geplant in moeglich else None
                        if auftrag and welt.aufzeichnungen.get("dorfleben") and geplant in ("säen", "ernten"):
                            felder = [f for f in welt.orte.values() if f.art == "feld" and (
                                f.vorrat.get("aussaat", 0) < 100 if geplant == "säen"
                                else f.vorrat.get("ertrag", 0) >= 1)]
                            if felder:
                                auftrag = (geplant, felder[b.id % len(felder)])
                    else:
                        auftrag = arbeit.waehle_arbeit(welt)
                    if auftrag is not None and kinder.zu_jung(welt, b, auftrag[0]):
                        auftrag = None  # Kinder holzen nicht, brechen keine Steine
                    if auftrag is not None:
                        wunsch, ort = (auftrag[0], ""), auftrag[1]

            if wunsch is None or ort is None:
                partner = _besuch(welt, b, plan)
                if partner is not None:  # Verabredung aus dem Tagesplan: hingehen
                    ziel = (math.floor(partner.x), math.floor(partner.y))
                    felder = min(wege.schritte_bis(welt.karte, (b.x, b.y), ziel), zeit // MINUTEN_PRO_FELD)
                    if felder > 0:
                        b.x, b.y, _ = wege.gehe(welt.karte, b.x, b.y, ziel, felder)
                    b.taetigkeit, b.ziel = "besuchen", None
                    break
                # Ein freier Tag lässt den Abend offen. Eine ausdrückliche Absage geht vor.
                kommt = plan and not nacht and plan.get("ans_feuer", True)
                feuerabend = feuer.abend_am_feuer(welt, stunde) if kommt else None
                if feuerabend and orte["schlafplatz"] is not None:
                    f = orte["schlafplatz"]
                    entfernung = wege.schritte_bis(welt.karte, (b.x, b.y), (f.x, f.y))
                    if entfernung > 0:
                        felder = min(entfernung, zeit // MINUTEN_PRO_FELD)
                        if felder > 0:
                            b.x, b.y, _ = wege.gehe(welt.karte, b.x, b.y, (f.x, f.y), felder)
                        b.taetigkeit, b.ziel = "unterwegs", f.id
                    else:
                        b.taetigkeit, b.ziel = feuerabend, f.id
                    break
                b.taetigkeit, b.ziel = "frei", None
                x, y = round(b.x + dx, 2), round(b.y + dy, 2)
                if ist_begehbar(welt.karte, x, y):
                    b.x, b.y = x, y
                break

            b.ziel = ort.id
            entfernung = wege.schritte_bis(welt.karte, (b.x, b.y), (ort.x, ort.y))
            if entfernung == 0 and wunsch[0] in arbeit.ARBEITEN:
                arbeit.arbeite(welt, b, wunsch[0], ort, zeit, behalten=b.plan.get("ertrag") == "behalten")
                gesundheit.verunglueckt(welt, b, zufall, wunsch[0], zeit / 60)
                break
            if entfernung == 0:
                verbraucht = _ausfuehren(welt, b, wunsch[0], ort,
                                         SATT_SPARSAM if sparsam else SATT_BIS)
                if verbraucht == 0:
                    break
                zeit -= verbraucht
            else:
                felder = min(entfernung, zeit // MINUTEN_PRO_FELD)
                if felder == 0:
                    break
                b.x, b.y, _ = wege.gehe(welt.karte, b.x, b.y, (ort.x, ort.y), felder)
                b.taetigkeit = "unterwegs"
                zeit -= felder * MINUTEN_PRO_FELD
