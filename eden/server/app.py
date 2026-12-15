"""Web-Schnittstelle (FastAPI). Dieselbe API nutzen Browser-Oberfläche und später Godot.

Die API-Dokumentation erzeugt FastAPI automatisch unter /docs.
"""

from __future__ import annotations

import asyncio
import contextlib
import mimetypes
import secrets
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from eden import __version__
from eden.anzeige import ANZEIGE, todesursache, zustand
from eden.server import ansicht3d
from eden.server.laufzeit import TEMPI, Laufzeit, ModellFehler
from eden.server.live import Rundfunk
from eden.simulation import (
    aemter,
    austausch,
    charakter,
    eingriffe,
    familie,
    fertigkeiten,
    gesellschaft,
    handwerk,
    kalender,
    wetter,
)
from eden.simulation.aemter import AEMTER_MAX
from eden.simulation.denken import KEINE_KI, aktueller_plan
from eden.simulation.gespraeche import beziehung_text
from eden.simulation.karte import FELD, GELAENDE_NAMEN
from eden.simulation.karte import Ort as KartenOrt
from eden.simulation.messwerte import messen
from eden.simulation.modell import BEDUERFNISSE, ZUEGE, Bewohner, Ereignis, Welt
from eden.speicher import ereignisse_lesen, ki_kosten_lesen, messwerte_lesen


class Status(BaseModel):
    name: str
    startwert: int
    tick: int
    zeit: str
    jahr: int
    jahreszeit: str
    wetter: dict
    tag_im_jahr: int
    stunde: int
    pausiert: bool
    pause_grund: str | None = Field(None, description="Gesetzt, wenn die Welt wegen eines Limits von selbst angehalten hat")
    tempo: float = Field(description="Simulierte Stunden pro Sekunde, 0 = so schnell wie möglich")
    tempi: list[float]
    lebend: int
    verstorben: int
    lage: dict
    lebensjahre_pro_jahr: int = Field(1, description="So viele Lebensjahre vergehen in einem Simulationsjahr")


class Flaeche(BaseModel):
    x: int
    y: int
    breite: int
    hoehe: int
    zellen: list[list[int]] = Field(description="[[x, y], …] – alle Zellen dieses Feldes")


class Ort(BaseModel):
    id: int
    art: str
    name: str
    x: int
    y: int
    vorrat: dict[str, float]
    flaeche: Flaeche | None = Field(None, description="Bei Feldern: die zusammenhängenden Feldzellen; "
                                    "bei Gebäuden: die bedeckten Kartenfelder")
    tuer: str | None = Field(None, description="Nur bei Gebäuden: Seite der Tür, n|o|s|w")
    fortschritt: float | None = Field(None, description="Nur bei Gebäuden: 0…1 (1 = fertig)")
    besitzer: list[int] | None = Field(None, description="Nur bei Gebäuden: Bewohner-IDs, leer = alle")
    verschlossen: bool | None = Field(None, description="Nur bei Gebäuden")


class Karte(BaseModel):
    breite: int
    hoehe: int
    zeilen: list[str] = Field(description="Eine Zeichenkette pro Zeile, ein Zeichen pro Feld")
    gelaende: dict[str, str] = Field(description="Zeichen → Geländename")
    orte: list[Ort]


class Rede(BaseModel):
    mit: int
    text: str


class BewohnerKurz(BaseModel):
    id: int
    name: str
    geschlecht: str
    alter: int
    x: float
    y: float
    lebendig: bool
    taetigkeit: str
    ziel: int | None
    beduerfnisse: dict[str, float]
    krankheit: float
    zustand: str = Field(description="Kurzbeschreibung, z. B. „krank, hungrig“ oder „gut“")
    gedanke: str = Field("", description="Gedanke aus dem heutigen KI-Plan (leer ohne Plan)")
    vorhaben: str = Field("", description="Was er heute vorhat (KI-Plan, frei formuliert; leer ohne Plan)")
    habe: dict[str, float] = Field(default_factory=dict, description="Eigene Habe (nahrung, holz, stein)")
    handlung: str | None = Field(None, description="Heute gewählte Handlung (KI-Plan), z. B. gehen, holzen")
    rede: Rede | None = Field(None, description="Was er gerade sagt, solange das Gespräch läuft")
    schlafplatz: int | None = Field(None, description="Gewähltes Gebäude zum Schlafen; None = Lagerfeuer")
    eltern: list[int] = Field(default_factory=list, description="Mutter, Vater (Phase 8); leer bei Startbewohnern")
    partner: list[int] = Field(default_factory=list, description="IDs der Partner (Phase 8.2)")
    schwanger: bool = Field(False, description="Phase 8.3")


class ProtokollEintrag(BaseModel):
    id: int
    tick: int
    zeit: str
    art: str
    text: str
    beteiligte: list[int]
    daten: dict


class Plan(BaseModel):
    vorhaben: str = Field("", description="Was er heute vorhat, frei formuliert")
    tun: str | None = Field(None, description="Gewählte Handlung (Arbeit, gehen, aufsuchen, umherstreifen, "
                                              "ausruhen, nichts); None = das Dorf entscheidet nach Regeln")
    arbeit: str | None = Field(description="Arbeit; \"keine\" bei anderer Handlung; None = Regeln")
    wo: str | None = Field(None, description="Ort bei „gehen“")
    von: int | None = Field(None, description="Stunde; ohne Angabe die gewohnte Arbeitszeit")
    bis: int | None = None
    abgelehnt: str = Field("", description="Grund, wenn die Welt die Wahl abgelehnt hat")
    austausch: str | None = Field(None, description="Vorgehabter Austausch, z. B. „Alrik 4 Holz geben“")
    austausch_stand: str | None = Field(None, description="offen, bereit (Tausch wartet), erledigt, abgelehnt")
    ertrag: str = Field("lager", description="Was er erarbeitet: ins Lager oder behalten")
    essen: str
    treffen: str | None = Field(description="Name dessen, den er treffen will")
    getroffen: bool
    lehren: str | None = Field(None, description="Wem er heute bei der Arbeit etwas beibringen will (8.5)")
    gedanke: str


class Beziehung(BaseModel):
    id: int
    name: str
    zuneigung: float = Field(description="-1 bis 1")
    vertrauen: float = Field(description="-1 bis 1")
    notiz: str
    gespraeche: int
    text: str = Field(description="Wie der Bewohner sie in Anfragen sieht")


class Rueckblick(BaseModel):
    tick: int
    zeit: str
    text: str
    wichtigkeit: int


class KiBewohner(BaseModel):
    modell: str | None = Field(description="Eigene Zuweisung; None = Standardmodell")
    wirksam: str = Field(description="Womit er tatsächlich denkt („regeln“ = ohne KI)")
    anfragen: int
    kosten: float = Field(description="US-Dollar, alle Anfragen dieses Bewohners")


class Person(BaseModel):
    id: int
    name: str
    alter: int
    lebendig: bool


class Familie(BaseModel):
    eltern: list[Person]
    partner: list[Person]
    kinder: list[Person]
    schwanger: str | None = Field(None, description="z. B. „seit 40 Tagen, von Alrik“")
    kinderwunsch: bool | None = Field(None, description="None = noch nie gefragt (kein passender Partner)")


class BewohnerProfil(BewohnerKurz):
    persoenlichkeit: dict[str, float]
    konstitution: float
    geburtstick: int
    geboren: str = Field(description="Zeitpunkt oder „vor Beginn der Welt“")
    modell: str | None
    ziel_name: str | None
    todeszeit: str | None
    todesursache: str | None
    namen: dict[str, str] = Field(description="Anzeigenamen für Bedürfnisse und Züge")
    ereignisse: list[ProtokollEintrag] = Field(description="Die letzten Ereignisse mit Beteiligung")
    ziel_text: str = Field(description="Längerfristiges Ziel (KI), leer ohne")
    plan: Plan | None = Field(description="Heutiger KI-Plan, None = Regeln")
    beziehungen: list[Beziehung] = Field(description="Meinungen über andere, stärkste zuerst")
    rueckblicke: list[Rueckblick] = Field(description="Die letzten abendlichen Rückblicke, neueste zuerst")
    ki: KiBewohner
    familie: Familie
    fertigkeiten: dict[str, float] = Field(description="0–1 je Fertigkeit (Phase 8.5); leer in älteren Welten")
    fertigkeit_namen: dict[str, str]
    richtung: dict[str, dict[str, int]] = Field(
        default_factory=dict, description="Letzte Änderung je Wert (+1 gestiegen, −1 gesunken): "
                                          "{\"persoenlichkeit\": {…}, \"fertigkeiten\": {…}}")
    aemter: list[str] = Field(default_factory=list, description="Ämter, die er hat (von Versammlungen vergeben)")
    ansehen: str | None = Field(None, description="Wie er selbst spürt, dass das Dorf ihn sieht "
                                                  "(None = noch keiner hat eine Meinung über ihn)")
    ansehen_wert: float | None = Field(None, description="Mittel aus Zuneigung und Vertrauen der anderen (−1…1)")


class KiKosten(BaseModel):
    anfragen: int
    kosten: float
    fehlgeschlagen: int


class Regel(BaseModel):
    id: int
    text: str
    von: str | None = Field(description="Wer sie vorgeschlagen hat")
    seit: str
    aufgehoben: str | None = Field(None, description="Zeitpunkt, wenn sie nicht mehr gilt")
    ersetzt: int | None = None


class VersammlungInfo(BaseModel):
    id: int
    einberufer: str
    ort: str
    beginn: str
    anliegen: str
    stand: str = Field(description="angekuendigt, laeuft, beendet, ausgefallen, abgesagt")
    teilnehmer: list[str]
    reden: list[dict] = Field(description="[{\"id\", \"name\", \"text\"}, …]")
    ergebnis: str = ""


class Gemeinschaft(BaseModel):
    regeln: list[Regel] = Field(description="Alle Regeln, auch aufgehobene (neueste zuletzt)")
    versammlungen: list[VersammlungInfo] = Field(description="Angekündigte, laufende und die letzten beendeten")


class KiStatus(BaseModel):
    aktiv: bool = Field(description="Ob überhaupt ein Bewohner mit KI denkt")
    standard: str
    budget: float
    ausgegeben: float
    verbleibend: float
    budget_monat: float | None = Field(None, description="Monatslimit ([ki] budget_monat_usd); None = keins")
    monat: str = Field("", description="Kalendermonat (UTC), z. B. 2026-11")
    ausgegeben_monat: float = Field(0.0, description="US-Dollar in diesem Monat")
    gesamt: KiKosten
    letzte_tage: KiKosten = Field(description="die letzten (bis zu) 7 Simulationstage")
    tage: float = Field(description="wie viele Simulationstage `letzte_tage` umfasst")
    je_simtag: float = Field(description="US-Dollar je Simulationstag (Schnitt der letzten Tage)")
    je_echte_stunde: float | None = Field(
        description="Hochrechnung beim aktuellen Tempo; None bei Pause oder „maximal“")
    letzte_echte_stunde: KiKosten = Field(description="gemessen: Anfragen der letzten echten Stunde")
    zwecke: dict[str, dict[str, float]] = Field(description="tagesplan, gespraech, rueckblick …")
    modelle: dict[str, int] = Field(description="Modell → Zahl lebender Bewohner, die damit denken")
    rueckfall: str | None = Field(None, description="Rückfallmodell ([ki] rueckfall), None = keins")
    rueckfaelle: int = Field(0, description="wie oft es seit dem Start des Servers eingesprungen ist")
    modell_bewohner: dict[str, list[str]] = Field(
        default_factory=dict, description="Modell → Namen der lebenden Bewohner, die damit denken")
    anbieter: list[str]


class ModellWahl(BaseModel):
    modell: str | None = Field(description="z. B. openrouter:qwen/qwen3.7-flash; "
                                           "None/leer = Standardmodell, „regeln“ = ohne KI")


class BudgetWahl(BaseModel):
    budget_usd: float | None = Field(None, ge=0, description="Gesamtbudget der Welt in $; None = so lassen")
    budget_monat_usd: float | None = Field(None, ge=0, description="Monatslimit in $, 0 = keins; None = so lassen")


class Mitglied(BaseModel):
    id: int
    name: str
    zuneigung: float = Field(description="Ansehen: was die anderen im Schnitt von ihm halten (−1…1)")
    vertrauen: float = Field(description="Wie sehr man ihm im Schnitt traut (−1…1)")
    kennen: int = Field(description="So viele haben eine Meinung über ihn")
    habe: dict[str, float]
    habe_wert: float = Field(description="Habe grob in Nahrung umgerechnet (Holz ¼, Stein ½)")
    gruppe: int | None = Field(description="Nummer der Gruppe (1 = größte) oder keine")


class Kante(BaseModel):
    von: int
    zu: int
    zuneigung: float
    vertrauen: float


class Amt(BaseModel):
    amt: str
    wer: int
    name: str
    seit: str
    versammlung: int | None = Field(None, description="Versammlung, die es vergeben hat")


class Gesellschaft(BaseModel):
    bewohner: list[Mitglied] = Field(description="Lebende, nach Ansehen sortiert")
    aemter: list[Amt] = Field(default_factory=list, description="Ämter lebender Inhaber, ältestes zuerst")
    aemter_max: int = Field(AEMTER_MAX, description="So viele Ämter kann es höchstens geben")
    gruppen: list[list[int]] = Field(description="Gruppen gegenseitiger Zuneigung (> 0,2), größte zuerst")
    netz: list[Kante] = Field(description="Alle gerichteten Beziehungen zwischen Lebenden")
    ungleichheit: float = Field(description="Gini der eigenen Habe: 0 = alle gleich, 1 = einer hat alles")
    lager: dict[str, float] = Field(description="Gemeinsames Lager zum Vergleich")
    regeln: int = Field(description="Geltende Dorfregeln")


class Statistik(BaseModel):
    punkte: list[dict[str, int | float]] = Field(
        description="Ein Messwert je Tag (00:00), ggf. ausgedünnt; der letzte ist der aktuelle Stand")
    eingriffe: list[ProtokollEintrag] = Field(description="Eingriffe im Zeitraum, als Markierungen")
    ausgeduennt: bool


class Steuerung(BaseModel):
    aktion: Literal["pause", "weiter", "tempo"]
    tempo: float | None = Field(default=None, ge=0, description="nur bei aktion = tempo")


class Eingriff(BaseModel):
    art: Literal["duerre", "regen", "seuche", "vorrat"]
    tage: int = Field(default=60, ge=1, le=360, description="Dürre: Dauer in Tagen")
    staerke: float = Field(default=0.7, gt=0, le=1, description="Dürre: 0 bis 1")
    anteil: float = Field(default=0.5, gt=0, le=1, description="Seuche: Anteil der Erkrankten")
    nahrung: float = Field(default=0, description="Vorrat: Änderung (negativ = Verlust)")
    holz: float = 0
    stein: float = 0


class EingriffErgebnis(BaseModel):
    text: str
    status: Status


class Rechte(BaseModel):
    darf_steuern: bool
    schluessel_noetig: bool = Field(description="Ob für Steuerung ein Zugangsschlüssel nötig ist")


SCHLUESSEL_HEADER = "X-Eden-Schluessel"
LOKAL = {"127.0.0.1", "::1", "localhost"}


def _status(laufzeit: Laufzeit, welt: Welt) -> Status:
    z = kalender.zeitpunkt(welt.tick, welt.ticks_pro_tag)
    lebend = sum(b.lebendig for b in welt.bewohner.values())
    return Status(
        name=welt.name, startwert=welt.startwert, tick=welt.tick, zeit=str(z), jahr=z.jahr,
        jahreszeit=z.jahreszeit, wetter=wetter.aktuell(welt), tag_im_jahr=z.tag_im_jahr, stunde=z.stunde,
        pausiert=laufzeit.pausiert, pause_grund=laufzeit.pause_grund, tempo=laufzeit.tempo, tempi=list(TEMPI), lebend=lebend,
        verstorben=len(welt.bewohner) - lebend, lage=dict(welt.lage), lebensjahre_pro_jahr=welt.lebensjahre,
    )


def _zeit(welt: Welt, tick: int) -> str:
    return str(kalender.zeitpunkt(tick, welt.ticks_pro_tag))


def _kurz(welt: Welt, b: Bewohner) -> dict:
    bis = welt.tick if b.todestick is None else b.todestick  # Tote altern nicht weiter
    return {
        "id": b.id, "name": b.name, "geschlecht": b.geschlecht,
        "alter": kalender.alter(welt, b.geburtstick, bis),
        "x": b.x, "y": b.y, "lebendig": b.lebendig, "taetigkeit": b.taetigkeit, "ziel": b.ziel,
        "beduerfnisse": {k: b.beduerfnisse[k] for k in BEDUERFNISSE},
        "krankheit": b.krankheit, "zustand": zustand(b),
        "gedanke": aktueller_plan(welt, b).get("gedanke", "") if b.lebendig else "",
        "vorhaben": aktueller_plan(welt, b).get("vorhaben", "") if b.lebendig else "",
        "rede": welt.reden.get(b.id),
        "habe": {k: round(v, 1) for k, v in b.habe.items() if v >= 0.05},
        "schaetze": [s["was"] for s in handwerk.schaetze(welt, b)],
        "handlung": aktueller_plan(welt, b).get("tun") if b.lebendig else None,
        "schlafplatz": b.schlafplatz,
        "eltern": list(b.eltern), "partner": familie.partner(b), "schwanger": "schwanger" in b.familie,
    }


def _person(welt: Welt, i: int) -> Person | None:
    x = welt.bewohner.get(i)
    if x is None:
        return None
    return Person(id=x.id, name=x.name, alter=kalender.alter(welt, x.geburtstick, x.todestick or welt.tick),
                  lebendig=x.lebendig)


def _familie(welt: Welt, b: Bewohner) -> Familie:
    s = b.familie.get("schwanger")
    vater = welt.bewohner.get(s["vater"]) if s else None
    return Familie(
        eltern=[p for i in b.eltern if (p := _person(welt, i))],
        partner=[p for i in familie.partner(b) if (p := _person(welt, i))],
        kinder=[p for x in sorted(welt.bewohner.values(), key=lambda x: x.id) if b.id in x.eltern
                and (p := _person(welt, x.id))],
        schwanger=(f"seit {round((welt.tick - s['seit']) * welt.lebensjahre / welt.ticks_pro_tag)} Tagen"
                   + (f", von {vater.name}" if vater else "")) if s else None,
        kinderwunsch=b.familie.get("kinderwunsch"),
    )


def _gebaeude_flaeche(ort: KartenOrt) -> Flaeche:
    x, y, b, h = ort.bau["flaeche"]
    return Flaeche(x=x, y=y, breite=b, hoehe=h,
                   zellen=[[i, j] for j in range(y, y + h) for i in range(x, x + b)])


def _bau(ort: KartenOrt) -> dict:
    """Ein Gebäude für den Takt (`bauten`) – alles, was die Ansicht zum Aufstellen braucht."""
    return {"art": ort.art, "name": ort.name, "flaeche": _gebaeude_flaeche(ort).model_dump(exclude={"zellen"}),
            "tuer": ort.bau["tuer"], "fortschritt": round(ort.bau["fortschritt"], 3),
            "besitzer": list(ort.bau.get("besitzer", [])), "verschlossen": bool(ort.bau.get("verschlossen")),
            "vorrat": {k: round(v, 1) for k, v in ort.vorrat.items() if v >= 0.05}}


def _flaeche(welt: Welt, ort: KartenOrt) -> Flaeche | None:
    """Die zusammenhängenden Feldzellen um einen Feld-Ort (Flutfüllung ab der nächsten Feldzelle)."""
    feld = {(x, y) for y, zeile in enumerate(welt.karte) for x, z in enumerate(zeile) if z == FELD}
    if not feld:
        return None
    start = min(feld, key=lambda p: (abs(p[0] - ort.x) + abs(p[1] - ort.y), p))
    gesehen, offen = {start}, [start]
    while offen:
        x, y = offen.pop()
        for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if n in feld and n not in gesehen:
                gesehen.add(n)
                offen.append(n)
    xs, ys = [p[0] for p in gesehen], [p[1] for p in gesehen]
    return Flaeche(x=min(xs), y=min(ys), breite=max(xs) - min(xs) + 1, hoehe=max(ys) - min(ys) + 1,
                   zellen=[[x, y] for x, y in sorted(gesehen, key=lambda p: (p[1], p[0]))])


def _eintrag(welt: Welt, e: Ereignis) -> ProtokollEintrag:
    return ProtokollEintrag(id=e.id or 0, tick=e.tick, zeit=_zeit(welt, e.tick), art=e.art,
                            text=e.text, beteiligte=list(e.beteiligte), daten=e.daten)


def _standardmodell(laufzeit: Laufzeit) -> str:
    return str(((laufzeit.config or {}).get("ki") or {}).get("standard", KEINE_KI))


def _wirksam(laufzeit: Laufzeit, b: Bewohner) -> str:
    return b.modell or _standardmodell(laufzeit)


def _denken(laufzeit: Laufzeit, welt: Welt, b: Bewohner) -> dict:
    """Was ein Bewohner denkt: Plan, Ziel, Meinungen, Rückblicke, KI-Kosten (fürs Profil)."""
    plan = aktueller_plan(welt, b) if b.lebendig else {}
    treffen = welt.bewohner.get(plan.get("treffen")) if plan.get("treffen") is not None else None
    beziehungen = []
    for schluessel, r in b.beziehungen.items():
        anderer = welt.bewohner.get(int(schluessel))
        if anderer is None:
            continue
        beziehungen.append(Beziehung(
            id=anderer.id, name=anderer.name + ("" if anderer.lebendig else " †"),
            zuneigung=r["zuneigung"], vertrauen=r["vertrauen"], notiz=r.get("notiz", ""),
            gespraeche=int(r.get("gespraeche", 0)), text=beziehung_text(welt, b, anderer)))
    beziehungen.sort(key=lambda x: -(abs(x.zuneigung) + abs(x.vertrauen)))
    rueckblicke = [Rueckblick(tick=e.tick, zeit=_zeit(welt, e.tick), text=e.text.removeprefix("Rückblick: "),
                              wichtigkeit=e.wichtigkeit)
                   for e in reversed(b.gedaechtnis) if e.art == "rueckblick"][:5]
    kosten = ki_kosten_lesen(laufzeit.pfad, bewohner=b.id)["gesamt"]
    return {
        "ziel_text": b.plan.get("ziel", ""),
        "plan": Plan(vorhaben=plan.get("vorhaben", ""), tun=plan.get("tun"), arbeit=plan.get("arbeit"),
                     wo=welt.orte[plan["wo"]].name if plan.get("wo") in welt.orte else None,
                     von=plan.get("von"), bis=plan.get("bis"), abgelehnt=plan.get("abgelehnt", ""),
                     austausch=austausch.beschreibung(welt, plan["austausch"]) if plan.get("austausch") else None,
                     austausch_stand=(plan.get("austausch") or {}).get("stand"),
                     ertrag=plan.get("ertrag", "lager"),
                     essen=plan.get("essen", "normal"),
                     treffen=treffen.name if treffen else None, getroffen=bool(plan.get("getroffen")),
                     gedanke=plan.get("gedanke", ""),
                     lehren=welt.bewohner[plan["lehren"]].name if plan.get("lehren") in welt.bewohner else None,
                     ) if plan else None,
        "beziehungen": beziehungen,
        "rueckblicke": rueckblicke,
        "ki": KiBewohner(modell=b.modell, wirksam=_wirksam(laufzeit, b),
                         anfragen=kosten["anfragen"], kosten=kosten["kosten"]),
    }


def _ki_status(laufzeit: Laufzeit, welt: Welt) -> KiStatus:
    ki = (laufzeit.config or {}).get("ki") or {}
    tage = min(7 * welt.ticks_pro_tag, welt.tick) / welt.ticks_pro_tag
    seit = (datetime.now(UTC) - timedelta(hours=1)).isoformat(timespec="seconds")
    k = ki_kosten_lesen(laufzeit.pfad, ab_tick=welt.tick - 7 * welt.ticks_pro_tag, seit=seit)
    je_simtag = k["ab_tick"]["kosten"] / tage if tage >= 1 / welt.ticks_pro_tag else 0.0
    laeuft = not laufzeit.pausiert and laufzeit.tempo > 0
    budget = float(ki.get("budget_usd", 5.0))
    monat = datetime.now(UTC).strftime("%Y-%m")
    budget_monat = float(ki["budget_monat_usd"]) if ki.get("budget_monat_usd") else None
    im_monat = ki_kosten_lesen(laufzeit.pfad, seit=f"{monat}-01")["seit"]["kosten"]
    modell_bewohner: dict[str, list[str]] = {}
    for b in sorted(welt.bewohner.values(), key=lambda x: x.name):
        if b.lebendig:
            modell_bewohner.setdefault(_wirksam(laufzeit, b), []).append(b.name)
    modelle = {m: len(namen) for m, namen in modell_bewohner.items()}
    gateway = laufzeit.gateway
    return KiStatus(
        aktiv=gateway is not None, standard=_standardmodell(laufzeit), budget=budget,
        rueckfall=(gateway.rueckfall if gateway is not None else str(ki.get("rueckfall") or "")) or None,
        rueckfaelle=gateway.rueckfaelle if gateway is not None else 0,
        ausgegeben=k["gesamt"]["kosten"], verbleibend=max(0.0, budget - k["gesamt"]["kosten"]),
        budget_monat=budget_monat, monat=monat, ausgegeben_monat=im_monat,
        gesamt=KiKosten(**k["gesamt"]), letzte_tage=KiKosten(**k["ab_tick"]), tage=round(tage, 3),
        je_simtag=je_simtag,
        je_echte_stunde=je_simtag * laufzeit.tempo * 3600 / welt.ticks_pro_tag if laeuft else None,
        letzte_echte_stunde=KiKosten(**k["seit"]), zwecke=k["zwecke"], modelle=modelle,
        modell_bewohner=modell_bewohner,
        anbieter=sorted(gateway.anbieter) if gateway is not None else sorted(
            {"test", *((laufzeit.config or {}).get("anbieter") or {})}),
    )


WEB = Path(__file__).parent / "web"  # 2D-Oberfläche (HTML/JS/CSS, kein Build-Schritt)
WEB3D = ansicht3d.ZIEL  # 3D-Ansicht: Godot-Web-Export, geholt mit `eden ansicht holen`
mimetypes.add_type("application/wasm", ".wasm")  # fehlt auf manchen Systemen; Browser verlangen den Typ


def _livebild(laufzeit: Laufzeit, welt: Welt) -> dict:
    """Was die Live-Verbindung bei jedem Takt schickt (kompakt, Zahlen gerundet)."""
    bewohner = []
    for b in welt.bewohner.values():
        kurz = _kurz(welt, b)
        kurz["x"], kurz["y"] = round(b.x, 2), round(b.y, 2)
        kurz["beduerfnisse"] = {k: round(v, 1) for k, v in kurz["beduerfnisse"].items()}
        kurz["krankheit"] = round(b.krankheit, 1)
        bewohner.append(kurz)
    lager = next((o for o in welt.orte.values() if o.art == "lager"), None)
    felder = {o.id: {"aussaat": round(o.vorrat.get("aussaat", 0.0), 1),
                     "ertrag": round(o.vorrat.get("ertrag", 0.0), 1)}
              for o in welt.orte.values() if o.art == "feld"}
    return {
        "status": _status(laufzeit, welt).model_dump(),
        "bewohner": bewohner,
        "lager": {k: round(v, 1) for k, v in lager.vorrat.items()} if lager else {},
        "felder": felder,
        "bauten": {o.id: _bau(o) for o in welt.orte.values() if o.bau},
    }


def erstelle_app(
    laufzeit: Laufzeit,
    automatisch_starten: bool = True,
    live_intervall: float = 0.2,
    schluessel: str | None = None,
    lokal_vertrauen: bool = True,
    nach_beenden: Callable[[], None] | None = None,
) -> FastAPI:
    """`schluessel`: Steuern/Eingreifen nur mit diesem Zugangsschlüssel (Header X-Eden-Schluessel).
    Ohne Schlüssel darf jeder steuern – nur sinnvoll, wenn der Server allein lokal erreichbar ist.
    `lokal_vertrauen`: Anfragen vom Server-Rechner selbst brauchen keinen Schlüssel.
    """

    def darf_steuern(request: Request) -> bool:
        if schluessel is None:
            return True
        if lokal_vertrauen and request.client is not None and request.client.host in LOKAL:
            return True
        angegeben = request.headers.get(SCHLUESSEL_HEADER, "")
        return secrets.compare_digest(angegeben.encode(), schluessel.encode())

    def steuern_erlaubt(request: Request) -> None:
        if not darf_steuern(request):
            raise HTTPException(401, "Zum Steuern und Eingreifen ist ein Zugangsschlüssel nötig.")

    rundfunk = Rundfunk(laufzeit, bild=lambda welt: _livebild(laufzeit, welt),
                        eintrag=lambda welt, e: _eintrag(welt, e).model_dump(),
                        intervall=live_intervall)

    @asynccontextmanager
    async def lebenszyklus(app: FastAPI) -> AsyncIterator[None]:
        if automatisch_starten:
            laufzeit.starten()
        sender = asyncio.create_task(rundfunk.laufen())
        try:
            yield
        finally:
            sender.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await sender
            laufzeit.beenden()
            if nach_beenden is not None:  # hier, denn nach SIGTERM endet der Prozess gleich danach
                nach_beenden()

    app = FastAPI(title="PROJECT EDEN", version=__version__, lifespan=lebenszyklus,
                  description="Beobachten und Steuern einer EDEN-Welt.")
    app.state.laufzeit = laufzeit

    @app.get("/api/status", response_model=Status, tags=["Welt"])
    def status() -> Status:
        return laufzeit.mit_welt(lambda welt: _status(laufzeit, welt))

    @app.get("/api/karte", response_model=Karte, tags=["Welt"])
    def karte() -> Karte:
        def lesen(welt: Welt) -> Karte:
            orte = [Ort(id=o.id, art=o.art, name=o.name, x=o.x, y=o.y, vorrat=dict(o.vorrat),
                        flaeche=_gebaeude_flaeche(o) if o.bau else _flaeche(welt, o) if o.art == "feld" else None,
                        **({"tuer": o.bau["tuer"], "fortschritt": round(o.bau["fortschritt"], 3),
                            "besitzer": list(o.bau.get("besitzer", [])),
                            "verschlossen": bool(o.bau.get("verschlossen"))} if o.bau else {}))
                    for o in welt.orte.values()]
            return Karte(breite=welt.breite, hoehe=welt.hoehe, zeilen=list(welt.karte),
                         gelaende=GELAENDE_NAMEN, orte=orte)
        return laufzeit.mit_welt(lesen)

    @app.get("/api/bewohner", response_model=list[BewohnerKurz], tags=["Bewohner"])
    def bewohner_liste(nur_lebende: bool = False) -> list[BewohnerKurz]:
        def lesen(welt: Welt) -> list[BewohnerKurz]:
            return [BewohnerKurz(**_kurz(welt, b)) for b in welt.bewohner.values()
                    if b.lebendig or not nur_lebende]
        return laufzeit.mit_welt(lesen)

    @app.get("/api/bewohner/{bewohner_id}", response_model=BewohnerProfil, tags=["Bewohner"])
    def bewohner_profil(bewohner_id: int,
                        ereignisse: int = Query(20, ge=0, le=500)) -> BewohnerProfil:
        def lesen(welt: Welt) -> BewohnerProfil:
            b = welt.bewohner.get(bewohner_id)
            if b is None:
                raise HTTPException(404, f"Keinen Bewohner mit ID {bewohner_id}")
            letzte = list(ereignisse_lesen(laufzeit.pfad, bewohner=b.id, letzte=ereignisse))
            return BewohnerProfil(
                **_kurz(welt, b),
                persoenlichkeit={k: b.persoenlichkeit[k] for k in ZUEGE},
                konstitution=b.konstitution, geburtstick=b.geburtstick,
                geboren=_zeit(welt, b.geburtstick) if b.geburtstick >= 0 else "vor Beginn der Welt",
                modell=b.modell,
                ziel_name=welt.orte[b.ziel].name if b.ziel in welt.orte else None,
                todeszeit=_zeit(welt, b.todestick) if b.todestick is not None else None,
                todesursache=todesursache(b) if not b.lebendig else None,
                namen=ANZEIGE, ereignisse=[_eintrag(welt, e) for e in letzte] if ereignisse else [],
                **_denken(laufzeit, welt, b),
                familie=_familie(welt, b), fertigkeiten=dict(b.fertigkeiten), fertigkeit_namen=fertigkeiten.NAMEN,
                richtung=charakter.richtungen(welt, b),
                aemter=aemter.von(welt, b), ansehen=aemter.stufe(welt, b),
                ansehen_wert=None if (w := aemter.ansehen(welt, b)) is None else round(w, 3),
            )
        # Speichern vorher: so stehen auch die Ereignisse der laufenden Stunde im Protokoll.
        return laufzeit.mit_welt(lesen, speichern_vorher=True)

    @app.post("/api/bewohner/{bewohner_id}/modell", response_model=KiBewohner, tags=["Bewohner"],
              dependencies=[Depends(steuern_erlaubt)])
    def modell_waehlen(bewohner_id: int, wahl: ModellWahl) -> KiBewohner:
        """Womit ein Bewohner denkt. Gilt ab der nächsten Anfrage (z. B. dem nächsten Tagesplan)."""
        try:
            laufzeit.modell_setzen(bewohner_id, wahl.modell)
        except KeyError:
            raise HTTPException(404, f"Keinen Bewohner mit ID {bewohner_id}") from None
        except ModellFehler as fehler:
            raise HTTPException(400, str(fehler)) from None
        return laufzeit.mit_welt(lambda welt: _denken(laufzeit, welt, welt.bewohner[bewohner_id])["ki"])

    @app.get("/api/gesellschaft", response_model=Gesellschaft, tags=["Welt"])
    def gesellschaft_() -> Gesellschaft:
        def lesen(welt: Welt) -> Gesellschaft:
            ansehen = gesellschaft.ansehen(welt)
            gruppen = gesellschaft.gruppen(welt)
            nummer = {i: n for n, g in enumerate(gruppen, start=1) for i in g}
            mitglieder = [Mitglied(id=b.id, name=b.name, **ansehen[b.id],
                                   habe={k: round(v, 1) for k, v in b.habe.items() if v >= 0.05},
                                   habe_wert=gesellschaft.habe_wert(b), gruppe=nummer.get(b.id))
                          for b in welt.bewohner.values() if b.lebendig]
            mitglieder.sort(key=lambda m: (-m.zuneigung, m.id))
            lager = next((o for o in welt.orte.values() if o.art == "lager"), None)
            k = gesellschaft.kennzahlen(welt)
            liste = [Amt(amt=a["amt"], wer=a["wer"], name=welt.bewohner[a["wer"]].name,
                         seit=_zeit(welt, a["seit"]), versammlung=a.get("versammlung"))
                     for a in aemter.liste(welt)]
            return Gesellschaft(bewohner=mitglieder, gruppen=gruppen, aemter=liste,
                                netz=[Kante(**x) for x in gesellschaft.netz(welt)],
                                ungleichheit=k["ungleichheit"], regeln=k["regeln"],
                                lager={w: round(m, 1) for w, m in (lager.vorrat if lager else {}).items()
                                       if w in ("nahrung", "holz", "stein", "werkzeug")})
        return laufzeit.mit_welt(lesen)

    @app.get("/api/regeln", response_model=Gemeinschaft, tags=["Welt"])
    def regeln() -> Gemeinschaft:
        def lesen(welt: Welt) -> Gemeinschaft:
            def name(i: int | None) -> str | None:
                return welt.bewohner[i].name if i in welt.bewohner else None
            return Gemeinschaft(
                regeln=[Regel(id=r["id"], text=r["text"], von=name(r.get("von")), seit=_zeit(welt, r["tick"]),
                              aufgehoben=_zeit(welt, r["aufgehoben"]) if r.get("aufgehoben") is not None else None,
                              ersetzt=r.get("ersetzt")) for r in welt.regeln],
                versammlungen=[VersammlungInfo(
                    id=v["id"], einberufer=name(v["einberufer"]) or "?", ort=welt.orte[v["ort"]].name,
                    beginn=_zeit(welt, v["start"]), anliegen=v["anliegen"], stand=v["stand"],
                    teilnehmer=[name(i) or "?" for i in v["teilnehmer"]],
                    reden=[{"id": i, "name": name(i) or "?", "text": t} for i, t in v["reden"]],
                    ergebnis=v.get("ergebnis", "")) for v in welt.versammlungen])
        return laufzeit.mit_welt(lesen)

    @app.get("/api/ki", response_model=KiStatus, tags=["KI"])
    def ki_status() -> KiStatus:
        """Budget und Kosten – auch je Simulationstag und je echter Stunde beim aktuellen Tempo."""
        return laufzeit.mit_welt(lambda welt: _ki_status(laufzeit, welt))

    @app.post("/api/ki/budget", response_model=KiStatus, tags=["KI"], dependencies=[Depends(steuern_erlaubt)])
    def budget_setzen(wahl: BudgetWahl) -> KiStatus:
        """Budget ändern – gilt sofort und bleibt nach einem Neustart (hat Vorrang vor der config)."""
        try:
            laufzeit.budget_setzen(wahl.budget_usd, wahl.budget_monat_usd)
        except (ModellFehler, ValueError) as fehler:
            raise HTTPException(400, str(fehler)) from None
        return laufzeit.mit_welt(lambda welt: _ki_status(laufzeit, welt))

    @app.get("/api/rueckblick", tags=["Protokoll"])
    def rueckblick(tage: int = Query(7, ge=1, le=360)) -> dict:
        """Spannweite vom Tagesbeginn bis jetzt, mit unterschiedlichen Ereignisarten."""
        def lesen(welt: Welt) -> dict:
            ab = max(0, welt.tick // welt.ticks_pro_tag - tage) * welt.ticks_pro_tag
            punkte = messwerte_lesen(laufzeit.pfad, ab)
            jetzt = messen(welt)
            vorher = punkte[0] if punkte else jetzt
            bilanz = "   ·   ".join(
                f"{name} {jetzt[k]:.0f} ({jetzt[k] - vorher[k]:+.0f})"
                for name, k in (("Menschen", "lebend"), ("Nahrung", "nahrung"), ("Holz", "holz")))
            # Kurze Bilanz und die letzte Szene jeder Art zum direkten Nachsehen.
            wichtig = ("tod", "geburt", "partnerschaft", "schwanger", "regel", "bau", "einzug",
                       "fest", "ernte", "entdeckung", "geschichte", "amt", "geschenk", "gespraech",
                       "begegnung", "wettspiel", "unfall", "krankheit", "handwerk", "feld", "eingriff")
            auswahl = {}
            zahlen = dict.fromkeys(("geburt", "tod", "partnerschaft", "fest", "wettspiel"), 0)
            for e in ereignisse_lesen(laufzeit.pfad, ab, art=wichtig):
                auswahl[e.art] = e
                if e.art in zahlen:
                    zahlen[e.art] += 1
            titel = ("Geburten", "Todesfälle", "Partnerschaften", "Feste", "Wettspiele")
            extra = "   ·   ".join(f"{name} {n}" for name, n in zip(titel, zahlen.values(), strict=True) if n)
            if extra:
                bilanz += "\n" + extra
            szenen = sorted((auswahl[k] for k in wichtig if k in auswahl), key=lambda e: e.tick, reverse=True)
            return {"seit": _zeit(welt, ab), "bis": _zeit(welt, welt.tick), "bilanz": bilanz,
                    "szenen": [_eintrag(welt, e) for e in szenen]}
        return laufzeit.mit_welt(lesen, speichern_vorher=True)

    @app.get("/api/protokoll", response_model=list[ProtokollEintrag], tags=["Protokoll"])
    def protokoll(
        letzte: int | None = Query(100, ge=1, le=5000, description="nur die neuesten N"),
        nach_id: int | None = Query(None, description="nur Einträge mit größerer ID (Nachladen)"),
        vor_id: int | None = Query(None, description="nur Einträge mit kleinerer ID (Zurückblättern)"),
        art: list[str] | None = Query(None, description="eine oder mehrere Arten, z. B. art=tod&art=unfall"),
        bewohner: int | None = Query(None, description="nur Einträge mit diesem Bewohner"),
        ab_tick: int = Query(0, ge=0),
    ) -> list[ProtokollEintrag]:
        def lesen(welt: Welt) -> list[ProtokollEintrag]:
            return [_eintrag(welt, e) for e in ereignisse_lesen(
                laufzeit.pfad, ab_tick, art=art, bewohner=bewohner, nach_id=nach_id,
                vor_id=vor_id, letzte=letzte)]
        return laufzeit.mit_welt(lesen, speichern_vorher=True)

    @app.websocket("/api/live")
    async def live(websocket: WebSocket) -> None:
        """Laufende Updates: zuerst „hallo“ (volles Bild), dann „takt“ bei jeder Änderung."""
        await websocket.accept()
        abonnent = rundfunk.abonnieren()
        try:
            await websocket.send_json(await asyncio.to_thread(rundfunk.hallo, abonnent))

            async def senden() -> None:
                while True:
                    await websocket.send_json(await abonnent.holen())

            async def empfangen() -> None:  # bemerkt, wenn der Zuschauer geht
                while True:
                    await websocket.receive_text()

            aufgaben = [asyncio.create_task(senden()), asyncio.create_task(empfangen())]
            _, offen = await asyncio.wait(aufgaben, return_when=asyncio.FIRST_COMPLETED)
            for aufgabe in offen:
                aufgabe.cancel()
            for aufgabe in aufgaben:
                with contextlib.suppress(asyncio.CancelledError, WebSocketDisconnect):
                    await aufgabe
        except WebSocketDisconnect:
            pass
        finally:
            rundfunk.abbestellen(abonnent)

    app.state.rundfunk = rundfunk

    @app.get("/api/statistik", response_model=Statistik, tags=["Statistik"])
    def statistik(
        ab_tick: int = Query(0, ge=0, description="nur Messwerte ab diesem Tick"),
        max_punkte: int = Query(720, ge=10, le=10000, description="darüber wird ausgedünnt"),
    ) -> Statistik:
        def lesen(welt: Welt) -> Statistik:
            punkte = messwerte_lesen(laufzeit.pfad, ab_tick)
            if welt.tick >= ab_tick and (not punkte or punkte[-1]["tick"] < welt.tick):
                punkte.append(messen(welt))  # aktueller Stand (wird nicht gespeichert)
            ausgeduennt = len(punkte) > max_punkte
            if ausgeduennt:  # gleichmäßig auswählen, den neuesten Punkt immer behalten
                schritt = len(punkte) / max_punkte
                punkte = [punkte[int(i * schritt)] for i in range(max_punkte - 1)] + [punkte[-1]]
            eingriffe_ = [_eintrag(welt, e) for e in ereignisse_lesen(
                laufzeit.pfad, ab_tick, art=["eingriff"])]
            return Statistik(punkte=punkte, eingriffe=eingriffe_, ausgeduennt=ausgeduennt)
        return laufzeit.mit_welt(lesen, speichern_vorher=True)

    @app.get("/api/rechte", response_model=Rechte, tags=["Steuerung"])
    def rechte(request: Request) -> Rechte:
        return Rechte(darf_steuern=darf_steuern(request), schluessel_noetig=schluessel is not None)

    @app.post("/api/eingriff", response_model=EingriffErgebnis, tags=["Steuerung"],
              dependencies=[Depends(steuern_erlaubt)])
    def eingriff(anfrage: Eingriff) -> EingriffErgebnis:
        def ausfuehren(welt: Welt) -> EingriffErgebnis:
            try:
                if anfrage.art == "duerre":
                    text = eingriffe.duerre(welt, anfrage.tage, anfrage.staerke)
                elif anfrage.art == "regen":
                    text = eingriffe.regen(welt)
                elif anfrage.art == "seuche":
                    text = eingriffe.seuche(welt, anfrage.anteil)
                else:
                    text = eingriffe.vorrat(welt, nahrung=anfrage.nahrung, holz=anfrage.holz,
                                            stein=anfrage.stein)
            except eingriffe.EingriffFehler as fehler:
                raise HTTPException(400, str(fehler)) from None
            return EingriffErgebnis(text=text, status=_status(laufzeit, welt))
        return laufzeit.mit_welt(ausfuehren, speichern=True)

    @app.post("/api/steuerung", response_model=Status, tags=["Steuerung"],
              dependencies=[Depends(steuern_erlaubt)])
    def steuerung(befehl: Steuerung) -> Status:
        if befehl.aktion == "pause":
            laufzeit.pausieren()
        elif befehl.aktion == "weiter":
            laufzeit.fortsetzen()
        else:
            if befehl.tempo is None:
                raise HTTPException(422, "Für aktion = tempo bitte einen Wert angeben.")
            laufzeit.setze_tempo(befehl.tempo)
        return laufzeit.mit_welt(lambda welt: _status(laufzeit, welt))

    # Ansichten: 3D (Godot-Web-Export) unter /3d/, die leichte 2D-Oberfläche mit Steuerung unter /2d.
    # „/“ führt zur 3D-Ansicht, wenn sie gebaut ist – außer mit [server] startseite = "2d".
    startseite = str(((laufzeit.config or {}).get("server") or {}).get("startseite", "3d"))
    mit_3d = (WEB3D / "index.html").is_file()

    @app.get("/", include_in_schema=False)
    def start() -> Response:
        if mit_3d and startseite != "2d":
            return RedirectResponse("3d/")  # relativ: klappt auch hinter einem Proxy mit Unterpfad
        return FileResponse(WEB / "index.html")

    @app.get("/2d", include_in_schema=False)
    def ansicht_2d() -> FileResponse:
        return FileResponse(WEB / "index.html")

    if mit_3d:
        @app.get("/3d", include_in_schema=False)
        def ansicht_3d() -> RedirectResponse:
            return RedirectResponse("3d/")

        app.mount("/3d", StaticFiles(directory=WEB3D, html=True), name="web3d")

    # Zuletzt: alles übrige sind Dateien der 2D-Oberfläche (app.js, stil.css …).
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
    return app
