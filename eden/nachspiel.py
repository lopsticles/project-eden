"""Nachspiel: einen aufgezeichneten Lauf ohne neue KI-Kosten wiederholen.

Aus der Quelle wird die Welt neu erschaffen (gleicher Name, Startwert, Bewohnerzahl) und Tick
für Tick neu berechnet. Statt ein Sprachmodell zu fragen, liefert das Nachspiel-Gateway die
aufgezeichnete Antwort – genau zu dem Tick, zu dem sie im Original genutzt wurde. Was sonst
von außen kam, wird zur selben Zeit wiederholt:

- Eingriffe (Dürre, Regen, Seuche, Vorrat) und Modellwechsel aus dem Protokoll,
- jeder Neustart (ki_laeufe): Standardmodell und KI-Einstellungen; der Weltzustand wird dabei
  gesichert und neu geladen, laufende Anfragen verfallen – wie beim echten Neustart,
- Antworten, die beim Beenden noch genutzt wurden („zwischen zwei Ticks“).

Gleicher Programmstand vorausgesetzt, entsteht derselbe Verlauf. Weicht eine Anfrage vom
Original ab (anderer Text), zählt das Nachspiel das als Abweichung und liefert trotzdem die
aufgezeichnete Antwort. Antworten, die im Original nie genutzt wurden (z. B. ein Gespräch, das
beim Beenden lief), bleiben auch hier aus; ebenso Anfragen ohne jede Aufzeichnung.

Die Kopie ist danach eine gewöhnliche Welt: Sie kann normal (mit echter KI) weiterlaufen –
so lassen sich „Was wäre, wenn …“-Versuche von einem gemeinsamen Stand aus starten.
"""

from __future__ import annotations

import json
import sqlite3
import zlib
from collections import defaultdict
from collections.abc import Callable, Iterable
from contextlib import closing
from dataclasses import dataclass, field, fields
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from eden.gateway.anbieter import Anfrage, Antwort, json_aus_text
from eden.ki_einrichtung import ki_noetig
from eden.simulation import eingriffe
from eden.simulation.denken import KEINE_KI, Denken
from eden.simulation.erschaffung import neue_welt
from eden.simulation.modell import Ereignis, Welt
from eden.simulation.schleife import STANDARD_SYSTEME, Simulation, systeme_mit_ki
from eden.speicher import (
    Weltspeicher,
    ereignisse_lesen,
    ki_laeufe_lesen,
    ki_lauf_vermerken,
    laden,
    speichern,
)

Schluessel = tuple[str, int | None, int | None, int]  # Zweck, Bewohner, Tick, Nr.


# --- Gateway -------------------------------------------------------------------------------


class NachspielZukunft:
    """Wie gateway.Zukunft – fertig, sobald die Weltzeit den aufgezeichneten Tick erreicht."""

    def __init__(self, gateway: NachspielGateway, anfrage: Anfrage, zeile: dict[str, Any] | None) -> None:
        self.gateway, self.anfrage, self.zeile = gateway, anfrage, zeile
        self._genutzt = False

    def done(self) -> bool:
        return (self.zeile is not None and self.zeile["genutzt"] is not None
                and self.zeile["genutzt"] <= self.gateway.jetzt())

    def result(self, timeout: float | None = None) -> Antwort:
        if not self.done():
            raise TimeoutError("Im Original wurde diese Antwort zu diesem Zeitpunkt nicht genutzt.")
        z = self.zeile
        assert z is not None
        text = z["antwort"] or ""
        antwort = Antwort(text=text, tokens_ein=z["tokens_ein"], tokens_aus=z["tokens_aus"],
                          modell=z["modell"], fehler=z["fehler"])
        if antwort.erfolg and self.anfrage.json:
            antwort.daten = json_aus_text(text)
        if not self._genutzt:
            self._genutzt = True
            self.gateway.protokollieren(self.anfrage, antwort)
        return antwort


class NachspielGateway:
    """Ersetzt das Gateway: beantwortet Anfragen aus der Aufzeichnung, ohne Kosten."""

    def __init__(self, quelle: Path | str, ziel: Path | str | None = None) -> None:
        self.standard = KEINE_KI
        self.uhr: Callable[[], int] = lambda: 0
        self.zwischen = False
        self.anbieter: dict[str, Any] = {}
        self.zeilen: dict[Schluessel, dict[str, Any]] = {}
        self.abweichungen: list[Schluessel] = []  # Anfrage anders als im Original
        self.fehlend: list[Schluessel] = []  # gar nicht aufgezeichnet (z. B. beim Beenden verworfen)
        self.genutzt = 0
        self._nummern: tuple[int | None, dict[tuple[str, int | None], int]] = (None, {})
        with closing(sqlite3.connect(quelle)) as db:
            db.row_factory = sqlite3.Row
            for z in db.execute("SELECT * FROM ki_anfragen ORDER BY id"):  # auch nie genutzte
                self.zeilen[(z["zweck"], z["bewohner"], z["tick"], z["nr"])] = dict(z)
        self._db = sqlite3.connect(ziel) if ziel is not None else None

    def jetzt(self) -> float:
        return self.uhr() - (0.5 if self.zwischen else 0.0)

    def nummerieren(self, anfrage: Anfrage) -> None:  # wie Gateway.nummerieren
        tick, zaehler = self._nummern
        if tick != anfrage.tick:
            tick, zaehler = anfrage.tick, {}
            self._nummern = (tick, zaehler)
        anfrage.nr = zaehler.get((anfrage.zweck, anfrage.bewohner), 0)
        zaehler[(anfrage.zweck, anfrage.bewohner)] = anfrage.nr + 1

    def einreichen(self, anfrage: Anfrage, modell: str | None = None) -> NachspielZukunft:
        self.nummerieren(anfrage)
        schluessel = (anfrage.zweck, anfrage.bewohner, anfrage.tick, anfrage.nr)
        zeile = self.zeilen.get(schluessel)
        if zeile is None:
            self.fehlend.append(schluessel)
        elif json.loads(zlib.decompress(zeile["anfrage"])) != anfrage.nachrichten:
            self.abweichungen.append(schluessel)
        return NachspielZukunft(self, anfrage, zeile)

    def warten(self, zukuenfte: Iterable[Any], timeout: float | None) -> None:
        """Nichts zu warten: Die Aufzeichnung bestimmt, wann eine Antwort da ist."""

    def protokollieren(self, anfrage: Anfrage, antwort: Antwort) -> None:
        """In die Kopie schreiben (Kosten 0) – so lässt sich auch die Kopie wieder nachspielen."""
        self.genutzt += 1
        if self._db is None:
            return
        with self._db:
            self._db.execute(
                "INSERT INTO ki_anfragen (tick, bewohner, zweck, nr, modell, tokens_ein, tokens_aus, "
                "kosten, dauer, erfolg, fehler, anfrage, antwort, zeitpunkt, genutzt) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, 0, 0, ?, ?, ?, ?, ?, ?)",
                (anfrage.tick, anfrage.bewohner, anfrage.zweck, anfrage.nr, antwort.modell,
                 antwort.tokens_ein, antwort.tokens_aus, int(antwort.erfolg), antwort.fehler,
                 zlib.compress(json.dumps(anfrage.nachrichten, ensure_ascii=False).encode()),
                 antwort.text, datetime.now(UTC).isoformat(timespec="seconds"), self.jetzt()))

    def schliessen(self) -> None:
        if self._db is not None:
            self._db.close()
            self._db = None


# --- Ablauf --------------------------------------------------------------------------------


@dataclass
class Bericht:
    ticks: int = 0
    antworten: int = 0  # aus der Aufzeichnung genutzt
    abweichungen: int = 0
    fehlend: int = 0
    verglichen: bool = False  # bis zum Stand der Quelle gelaufen und verglichen
    unterschiede: list[str] = field(default_factory=list)

    @property
    def identisch(self) -> bool:
        return self.verglichen and not self.unterschiede


def startbewohner(welt: Welt) -> int:
    return sum(1 for b in welt.bewohner.values() if not b.eltern)


def _eingriff_wiederholen(welt: Welt, e: Ereignis) -> None:
    d = e.daten
    if e.art == "modell":
        b = welt.bewohner[e.beteiligte[0]]
        b.modell = d.get("modell")
        welt.melde("modell", e.text, e.beteiligte, modell=b.modell)
    elif d.get("eingriff") == "duerre":
        eingriffe.duerre(welt, d["tage"], d["staerke"])
    elif d.get("eingriff") == "regen":
        eingriffe.regen(welt)
    elif d.get("eingriff") == "seuche":
        eingriffe.seuche(welt, d["anteil"])
    elif d.get("eingriff") == "vorrat":
        eingriffe.vorrat(welt, **{k: v for k, v in d.items() if k in ("nahrung", "holz", "stein")})


def vergleichen(quelle: Path | str, ziel: Path | str) -> list[str]:
    """Zustand und Protokoll zweier Welten vergleichen (KI-Kosten ausgenommen)."""
    a, b = laden(quelle), laden(ziel)
    unterschiede = []
    for name in ("tick", "lage", "karte"):
        if getattr(a, name) != getattr(b, name):
            unterschiede.append(f"Welt: {name} unterschiedlich")
    for i in sorted(set(a.orte) | set(b.orte)):
        if a.orte.get(i) != b.orte.get(i):
            unterschiede.append(f"Ort {i}: {a.orte.get(i)} ≠ {b.orte.get(i)}")
    for i in sorted(set(a.bewohner) | set(b.bewohner)):
        x, y = a.bewohner.get(i), b.bewohner.get(i)
        if x is None or y is None:
            unterschiede.append(f"Bewohner {i} fehlt in einer der Welten")
            continue
        felder = [f.name for f in fields(x) if getattr(x, f.name) != getattr(y, f.name)]
        if felder:
            unterschiede.append(f"Bewohner {i} ({x.name}): {', '.join(felder)} unterschiedlich")
    pa = [(e.tick, e.art, e.text) for e in ereignisse_lesen(quelle)]
    pb = [(e.tick, e.art, e.text) for e in ereignisse_lesen(ziel)]
    if pa != pb:
        erst = next((i for i, (x, y) in enumerate(zip(pa, pb, strict=False)) if x != y), min(len(pa), len(pb)))
        unterschiede.append(f"Protokoll: {len(pa)} ≠ {len(pb)} Ereignisse, erster Unterschied bei Nr. {erst + 1}"
                            + (f": „{pa[erst][2]}“ ≠ „{pb[erst][2]}“" if erst < min(len(pa), len(pb)) else ""))
    return unterschiede


def nachspielen(quelle: Path | str, ziel: Path | str, bis: int | None = None,
                fortschritt: Callable[[Welt], None] | None = None) -> Bericht:
    """Lauf aus `quelle` in der neuen Welt `ziel` wiederholen – bis Tick `bis` (Standard: Ende)."""
    quelle, ziel = Path(quelle), Path(ziel)
    original = laden(quelle)
    ende = original.tick if bis is None else min(bis, original.tick)
    welt = neue_welt({"name": original.name, "startwert": original.startwert,
                      "bewohner": startbewohner(original), "ticks_pro_tag": original.ticks_pro_tag,
                      "lebensjahre_pro_jahr": original.lebensjahre},
                     klassische_karte=not any(o.art == "ostufer" for o in original.orte.values()))
    if original.aufzeichnungen.get("dorfleben"):
        welt.aufzeichnungen["dorfleben"] = True
    if welt.karte != original.karte or {i: b.name for i, b in welt.bewohner.items()} != {
            i: b.name for i, b in original.bewohner.items() if not b.eltern}:
        raise ValueError("Die neu erschaffene Welt passt nicht zur Quelle – anderer Programmstand?")
    speichern(welt, ziel)

    laeufe: dict[int, dict[str, Any]] = {}
    for lauf in ki_laeufe_lesen(quelle):
        laeufe[lauf["tick"]] = lauf  # mehrere Starts im selben Tick: der letzte gilt
    von_aussen: dict[int, list[Ereignis]] = defaultdict(list)
    for e in ereignisse_lesen(quelle, art=["eingriff", "modell"]):
        von_aussen[e.tick].append(e)

    gateway = NachspielGateway(quelle, ziel)
    zwischen = {int(z["genutzt"] + 0.5) for z in gateway.zeilen.values()
                if z["genutzt"] is not None and z["genutzt"] % 1}
    halter = {"welt": welt}
    gateway.uhr = lambda: halter["welt"].tick
    denken: Denken | None = None
    sim = Simulation(welt, STANDARD_SYSTEME)
    bericht = Bericht()

    def zwischendurch(welt: Welt) -> None:  # Antworten, die beim Beenden noch genutzt wurden
        if denken is not None and welt.tick in zwischen:
            gateway.zwischen = True
            try:
                denken.einsammeln(welt)
            finally:
                gateway.zwischen = False

    try:
        speicher = Weltspeicher(ziel)
        try:
            while True:
                t = welt.tick
                zwischendurch(welt)
                for e in von_aussen.get(t, []):
                    _eingriff_wiederholen(welt, e)
                if t in laeufe:  # Neustart wie im Original: sichern, neu laden, Denken frisch
                    speicher.speichern(welt)
                    welt = halter["welt"] = laden(ziel)
                    lauf = laeufe[t]
                    gateway.standard = lauf["standard"]
                    ki_lauf_vermerken(ziel, t, lauf["standard"], lauf["einstellungen"])
                    config = {"ki": lauf["einstellungen"]}
                    denken = Denken(gateway, lauf["einstellungen"]) if ki_noetig(welt, config) else None
                    sim = Simulation(welt, systeme_mit_ki(denken) if denken else STANDARD_SYSTEME)
                if t >= ende:
                    break
                sim.tick()
                bericht.ticks += 1
                if welt.tick % welt.ticks_pro_tag == 0:
                    speicher.speichern(welt)
                    if fortschritt is not None:
                        fortschritt(welt)
            speicher.speichern(welt)
        finally:
            speicher.schliessen()
    finally:
        gateway.schliessen()

    bericht.antworten = gateway.genutzt
    bericht.abweichungen = len(gateway.abweichungen)
    bericht.fehlend = len(gateway.fehlend)
    if ende == original.tick:
        bericht.verglichen = True
        bericht.unterschiede = vergleichen(quelle, ziel)
    return bericht
