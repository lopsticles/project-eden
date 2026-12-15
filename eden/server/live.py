"""Live-Verbindung: schickt Zuschauern (Browser, später Godot) laufend den Zustand der Welt.

Ein einziger „Rundfunk“ liest bis zu `1/intervall`-mal pro Sekunde die Welt – aber nur, wenn
jemand zuschaut und sich etwas geändert hat – und verteilt das an alle Abonnenten. Auch bei
maximalem Tempo bleibt die Last so begrenzt.

Nachrichten (JSON):
    {"typ": "hallo", "status": {…}, "bewohner": [...], "lager": {…}, "ereignisse": [],
     "letzte_id": 123}                         – gleich nach dem Verbinden
    {"typ": "takt", … dieselben Felder …}      – bei jeder Änderung

`ereignisse` enthält jeweils nur Neues seit der letzten Nachricht an diesen Abonnenten.
Ist ein Abonnent zu langsam, wird veralteter Zustand übersprungen – Ereignisse aber nie:
sie werden gesammelt nachgeliefert.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import Any

from eden.server.laufzeit import Laufzeit
from eden.simulation.modell import Welt
from eden.speicher import ereignisse_lesen


class Abonnent:
    def __init__(self) -> None:
        self.seit_id = 0
        self._nachricht: dict | None = None
        self._signal = asyncio.Event()

    def zustellen(self, nachricht: dict) -> None:
        neue = [e for e in nachricht["ereignisse"] if e["id"] > self.seit_id]
        if neue:
            self.seit_id = neue[-1]["id"]
        if self._nachricht is not None:  # noch nicht abgeholt: Zustand ersetzen, Ereignisse sammeln
            neue = self._nachricht["ereignisse"] + neue
        self._nachricht = {**nachricht, "ereignisse": neue}
        self._signal.set()

    async def holen(self) -> dict:
        await self._signal.wait()
        self._signal.clear()
        nachricht, self._nachricht = self._nachricht, None
        return nachricht  # type: ignore[return-value]


class Rundfunk:
    def __init__(
        self,
        laufzeit: Laufzeit,
        bild: Callable[[Welt], dict[str, Any]],
        eintrag: Callable[[Welt, Any], dict[str, Any]],
        intervall: float = 0.2,
    ) -> None:
        self.laufzeit = laufzeit
        self._bild = bild  # Welt → {"status": …, "bewohner": …, "lager": …}
        self._eintrag = eintrag  # (Welt, Ereignis) → JSON-fähiges dict
        self.intervall = intervall
        self.abonnenten: set[Abonnent] = set()
        self._letzte_id = 0
        self._letzte_signatur: tuple | None = None

    # --- Abonnements ---------------------------------------------------------------------

    def abonnieren(self) -> Abonnent:
        abonnent = Abonnent()
        self.abonnenten.add(abonnent)
        return abonnent

    def abbestellen(self, abonnent: Abonnent) -> None:
        self.abonnenten.discard(abonnent)

    def hallo(self, abonnent: Abonnent) -> dict:
        """Vollständiges Bild für einen neuen Zuschauer (läuft in einem Arbeits-Thread)."""
        def lesen(welt: Welt) -> dict:
            self._sichern_falls_neu(welt)
            letzte = list(ereignisse_lesen(self.laufzeit.pfad, letzte=1))
            return {"typ": "hallo", **self._bild(welt), "ereignisse": [],
                    "letzte_id": letzte[-1].id if letzte else 0}
        nachricht = self.laufzeit.mit_welt(lesen)
        abonnent.seit_id = nachricht["letzte_id"]
        if self.abonnenten <= {abonnent}:  # erster Zuschauer: Altes nicht erneut lesen
            self._letzte_id = max(self._letzte_id, nachricht["letzte_id"])
        return nachricht

    # --- Takt ----------------------------------------------------------------------------

    def _sichern_falls_neu(self, welt: Welt) -> None:
        if welt.neue_ereignisse:  # nur dann schreiben: neue Ereignisse brauchen ihre ID
            self.laufzeit.speicher.speichern(welt)

    def takt(self) -> dict | None:
        """Einen Takt erzeugen, oder None, wenn sich nichts geändert hat."""
        def lesen(welt: Welt) -> dict | None:
            self._sichern_falls_neu(welt)
            neue = list(ereignisse_lesen(self.laufzeit.pfad, nach_id=self._letzte_id))
            signatur = (welt.tick, self.laufzeit.pausiert, self.laufzeit.tempo,
                        repr(sorted(welt.lage.items())))
            if not neue and signatur == self._letzte_signatur:
                return None
            self._letzte_signatur = signatur
            if neue:
                self._letzte_id = neue[-1].id
            return {"typ": "takt", **self._bild(welt),
                    "ereignisse": [self._eintrag(welt, e) for e in neue]}
        return self.laufzeit.mit_welt(lesen)

    async def laufen(self) -> None:
        letzte = list(await asyncio.to_thread(
            lambda: list(ereignisse_lesen(self.laufzeit.pfad, letzte=1))))
        self._letzte_id = letzte[-1].id if letzte else 0
        while True:
            await asyncio.sleep(self.intervall)
            if not self.abonnenten:
                continue
            nachricht = await asyncio.to_thread(self.takt)
            if nachricht is not None:
                for abonnent in list(self.abonnenten):
                    abonnent.zustellen(nachricht)
