"""Laufzeit: lässt eine Welt dauerhaft im Hintergrund laufen.

Die Welt gehört einem einzigen Hintergrund-Thread. Alle Zugriffe von außen (Abfragen,
Steuerung, Eingriffe) gehen über `mit_welt()`, das die Welt zwischen zwei Ticks sperrt –
so sieht niemand eine halb berechnete Stunde, und der Verlauf bleibt wiederholbar.

Tempo = simulierte Stunden pro echter Sekunde; 0 heißt „so schnell wie möglich“.
Mit KI kosten Simulationstage Geld – für den Dauerbetrieb gibt es langsame Stufen
(1 Tag je Stunde ≈ 0,0067). Tempo und Pause werden in der Welt gemerkt und gelten nach einem
Neustart weiter (Phase 9.2); ohne Angabe beim Start: zuletzt gewählt, sonst `[server]
tage_je_stunde`, sonst STANDARD_TEMPO.

Auch das KI-Budget (gesamt und je Monat) lässt sich im Betrieb ändern (`budget_setzen`, 2D-Ansicht);
es wird ebenfalls in der Welt gemerkt und hat danach Vorrang vor `[ki]` in der config.

Meldet das Gateway ein erreichtes Limit (Budget, Guthaben/Schlüssel beim Anbieter, Claude-Abo),
hält die Welt nach dem laufenden Tick an (`pause_grund`, ebenfalls gemerkt). Fortsetzen geht wie
immer; ist das Limit noch da, hält sie bei der nächsten gescheiterten Anfrage wieder an.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import TypeVar

from eden.simulation.modell import Welt
from eden.simulation.schleife import Simulation
from eden.speicher import Weltspeicher, einstellung_lesen, einstellung_schreiben, laden
from eden.sperre import Schreibsperre

T = TypeVar("T")
# Vorschläge für die Oberfläche: 1 Tag je Stunde, je 20 Minuten (3 Tage/Std – passt bei zwei
# Claude-Bewohnern noch unter max_je_stunde = 30), je 10 Minuten, je 2 Minuten, dann schneller
TEMPI = (24 / 3600, 24 / 1200, 24 / 600,24 / 120, 0.5, 1.0, 2.0, 5.0, 10.0, 50.0, 100.0, 0.0)
STANDARD_TEMPO = 24 / 3600  # 1 Simulationstag je echter Stunde – sicher für den Dauerbetrieb mit KI


def tempo_aus_tagen(tage_je_stunde: float) -> float:
    return float(tage_je_stunde) * 24 / 3600


class ModellFehler(ValueError):
    pass


BUDGET_GESAMT, BUDGET_MONAT = "ki_budget_usd", "ki_budget_monat_usd"  # Schlüssel in der Tabelle meta
PAUSE_GRUND = "server_pause_grund"  # warum die Welt von selbst angehalten hat ("" = hat sie nicht)


def _mit_gemerktem_budget(config: dict | None, pfad: Path) -> dict | None:
    """config mit dem in der Welt gemerkten Budget (Kopie – die übergebene bleibt unverändert)."""
    if config is None:
        return None
    ki = dict(config.get("ki") or {})
    gesamt, monat = einstellung_lesen(pfad, BUDGET_GESAMT), einstellung_lesen(pfad, BUDGET_MONAT)
    if gesamt is not None:
        ki["budget_usd"] = float(gesamt)
    if monat is not None:
        ki["budget_monat_usd"] = float(monat) or None  # 0 = kein Monatslimit
    return {**config, "ki": ki}


class Laufzeit:
    def __init__(self, pfad: Path | str, tempo: float | None = 1.0, pausiert: bool | None = False,
                 config: dict | None = None) -> None:
        """`tempo`/`pausiert` = None: wie zuletzt gemerkt (siehe Modulbeschreibung)."""
        self.pfad = Path(pfad)
        self.sperre = Schreibsperre(self.pfad, wer="eden server")
        self.sperre.erwerben()
        try:
            self.welt: Welt = laden(self.pfad)
            self.speicher = Weltspeicher(self.pfad)
        except BaseException:
            self.sperre.freigeben()
            raise
        self.config = _mit_gemerktem_budget(config, self.pfad)
        self.gateway = None  # Sprachmodelle, falls die Welt sie braucht (siehe ki_einrichtung)
        self.denken = None
        systeme = None
        if config is not None:
            from eden.ki_einrichtung import einrichten

            systeme, self.gateway, self.denken = einrichten(self.welt, self.config, self.pfad)
        self.simulation = Simulation(self.welt, systeme) if systeme else Simulation(self.welt)
        self._lock = threading.RLock()
        self._wach = threading.Condition(self._lock)
        if tempo is None:
            gemerkt = einstellung_lesen(self.pfad, "server_tempo")
            tage = ((config or {}).get("server") or {}).get("tage_je_stunde")
            tempo = float(gemerkt) if gemerkt is not None else (
                tempo_aus_tagen(tage) if tage is not None else STANDARD_TEMPO)
        if pausiert is None:
            pausiert = einstellung_lesen(self.pfad, "server_pausiert") == "1"
        self._tempo = tempo
        self._pausiert = pausiert
        self.pause_grund: str | None = (einstellung_lesen(self.pfad, PAUSE_GRUND) or None) if pausiert else None
        self._laeuft = False
        self._thread: threading.Thread | None = None
        self.fehler: BaseException | None = None

    # --- Steuerung -----------------------------------------------------------------------

    @property
    def pausiert(self) -> bool:
        return self._pausiert

    @property
    def tempo(self) -> float:
        return self._tempo

    def _merken(self) -> None:
        """Tempo und Pause in der Welt festhalten – sie gelten nach einem Neustart weiter."""
        einstellung_schreiben(self.pfad, "server_tempo", repr(self._tempo))
        einstellung_schreiben(self.pfad, "server_pausiert", "1" if self._pausiert else "0")

    def pausieren(self) -> None:
        with self._lock:
            if not self._pausiert:
                self._pausiert = True
                self.speicher.speichern(self.welt)  # pausiert = gesichert
                self._merken()
                # ins Protokoll (journalctl): eine gemerkte Pause gilt auch nach einem Neustart
                print(f"Eden pausiert bei Tick {self.welt.tick} (gilt auch nach einem Neustart)", flush=True)

    def _limit_anhalten(self, grund: str) -> None:
        """Ein Limit ist erreicht: anhalten, statt ohne KI weiterzulaufen (siehe Modulbeschreibung)."""
        self.pause_grund = grund
        einstellung_schreiben(self.pfad, PAUSE_GRUND, grund)
        self.pausieren()
        print(f"Welt angehalten bei Tick {self.welt.tick} – Limit erreicht: {grund}", flush=True)

    def fortsetzen(self) -> None:
        with self._wach:
            if self._pausiert:
                print(f"Eden läuft weiter ab Tick {self.welt.tick}", flush=True)
            self._pausiert = False
            if self.pause_grund is not None:
                self.pause_grund = None
                einstellung_schreiben(self.pfad, PAUSE_GRUND, "")
            if self.gateway is not None:
                self.gateway.stopp_quittieren()
            self._merken()
            self._wach.notify_all()

    def setze_tempo(self, tempo: float) -> None:
        if tempo < 0:
            raise ValueError("Tempo darf nicht negativ sein (0 = so schnell wie möglich).")
        with self._wach:
            self._tempo = tempo
            self._merken()
            self._wach.notify_all()

    def budget_setzen(self, gesamt: float | None = None, monat: float | None = None) -> None:
        """KI-Budget ändern: `gesamt` in $ je Welt, `monat` in $ je Kalendermonat (0 = kein Limit).
        None = so lassen. Gilt sofort für die nächste Anfrage und bleibt nach einem Neustart."""
        if (gesamt is not None and gesamt < 0) or (monat is not None and monat < 0):
            raise ValueError("Ein Budget kann nicht negativ sein.")
        with self._lock:
            if self.config is None:
                raise ModellFehler("Diese Welt läuft ohne KI-Einstellungen (config).")
            ki = dict(self.config.get("ki") or {})
            if gesamt is not None:
                ki["budget_usd"] = float(gesamt)
                einstellung_schreiben(self.pfad, BUDGET_GESAMT, repr(float(gesamt)))
            if monat is not None:
                ki["budget_monat_usd"] = float(monat) or None
                einstellung_schreiben(self.pfad, BUDGET_MONAT, repr(float(monat)))
            self.config = {**self.config, "ki": ki}
            if self.gateway is not None:
                self.gateway.budget_setzen(ki.get("budget_usd", 5.0), ki.get("budget_monat_usd"))

    def modell_setzen(self, bewohner_id: int, modell: str | None) -> None:
        """Modell eines Bewohners ändern: None = Standardmodell, "regeln" = ohne KI.

        Lief die Welt bisher ohne KI, wird das Denken jetzt zugeschaltet (zwischen zwei Ticks).
        Unbekannte Anbieter oder Modelle ohne Preis werden abgelehnt (ModellFehler).
        """
        from eden.ki_einrichtung import einrichten
        from eden.simulation.denken import KEINE_KI

        modell = (modell or "").strip() or None
        with self._lock:
            b = self.welt.bewohner.get(bewohner_id)
            if b is None:
                raise KeyError(bewohner_id)
            if modell and modell != KEINE_KI:
                if self.config is None:
                    raise ModellFehler("Diese Welt läuft ohne KI-Einstellungen (config).")
                if self.gateway is not None:
                    probleme = self.gateway.vorbereiten({modell})
                    if probleme:
                        raise ModellFehler(probleme[modell])
            vorher = b.modell
            if self.gateway is None and self.config is not None:
                from eden.gateway.gateway import Gateway

                if modell and modell != KEINE_KI:  # erst prüfen, dann ändern
                    probe = Gateway(self.config)
                    try:
                        probleme = probe.vorbereiten({modell})
                    finally:
                        probe.schliessen()
                    if probleme:
                        raise ModellFehler(probleme[modell])
            if modell == vorher:
                return
            b.modell = modell
            # Im Protokoll – auch damit ein Nachspiel den Wechsel zur selben Zeit wiederholt
            self.welt.melde("modell", f"{b.name} denkt jetzt mit "
                            f"{modell or 'dem Standardmodell'}.", (b.id,), modell=modell)
            if self.gateway is None and self.config is not None:
                systeme, self.gateway, self.denken = einrichten(self.welt, self.config, self.pfad)
                self.simulation.systeme = tuple(systeme)
            self.speicher.speichern(self.welt)

    def mit_welt(
        self, funktion: Callable[[Welt], T], speichern: bool = False,
        speichern_vorher: bool = False,
    ) -> T:
        """`funktion(welt)` zwischen zwei Ticks ausführen; optional vorher/danach sichern.

        `speichern_vorher` schreibt neue Ereignisse ins Protokoll, bevor gelesen wird – den
        Zustand der Welt (und damit den Verlauf) ändert das nicht.
        """
        with self._lock:
            if speichern_vorher:
                self.speicher.speichern(self.welt)
            ergebnis = funktion(self.welt)
            if speichern:
                self.speicher.speichern(self.welt)
            return ergebnis

    # --- Lebenszyklus --------------------------------------------------------------------

    def starten(self) -> None:
        self._laeuft = True
        self._thread = threading.Thread(target=self._schleife, name="eden-welt", daemon=True)
        self._thread.start()

    def beenden(self) -> None:
        """Anhalten, sichern, Sperre freigeben. Darf mehrfach aufgerufen werden."""
        with self._wach:
            self._laeuft = False
            self._wach.notify_all()
        if self._thread is not None:
            self._thread.join(timeout=30)
            self._thread = None
        if self.denken is not None and self.sperre.gehalten:
            with self._lock:  # ausstehende Pläne/Rückblicke noch nutzen (zwischen zwei Ticks)
                self.denken.abschliessen(self.welt)
        if self.gateway is not None:
            self.gateway.schliessen()
            self.gateway = None
        if self.sperre.gehalten:
            try:
                with self._lock:
                    self.speicher.speichern(self.welt)
                    self.speicher.schliessen()
            finally:
                self.sperre.freigeben()

    def _schleife(self) -> None:
        naechster = time.monotonic()
        try:
            while True:
                with self._wach:
                    while self._laeuft and self._pausiert:
                        self._wach.wait()
                        naechster = time.monotonic()
                    if not self._laeuft:
                        return
                    self.simulation.tick()
                    if self.welt.tick % self.welt.ticks_pro_tag == 0:
                        self.speicher.speichern(self.welt)
                    grund = self.gateway.stopp_grund if self.gateway is not None else None
                    if grund:
                        self._limit_anhalten(grund)
                        continue
                    tempo = self._tempo
                if tempo > 0:
                    naechster += 1 / tempo
                    warten = naechster - time.monotonic()
                    if warten > 0:
                        with self._wach:  # wach bleiben für Pause/Tempo/Beenden
                            self._wach.wait(timeout=warten)
                    else:
                        naechster = time.monotonic()  # zu langsam: nicht aufholen
        except BaseException as fehler:  # pragma: no cover – wird angezeigt, nicht verschluckt
            self.fehler = fehler
            self._pausiert = True
            raise
