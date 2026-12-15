"""Das Modell-Gateway: nimmt Anfragen an, wählt den Anbieter, hält das Budget ein, protokolliert.

Modellangaben sind Texte der Form "<anbieter>:<modell>", z. B.
    "openrouter:qwen/qwen3.7-flash"   "lokal:qwen3:8b"   "claude:haiku"   "test"
Anbieter stehen in den Einstellungen unter [anbieter.<name>] (siehe config.example.toml).

Budget: Vor jeder Anfrage wird geprüft, ob sie selbst im ungünstigsten Fall (volle
Antwortlänge) noch ins Budget passt; laufende Anfragen werden dabei mitgerechnet. Ist das
Budget erschöpft, gibt es keine Anfrage mehr – die Bewohner handeln dann nach Regeln.
Für den Dauerbetrieb gibt es zusätzlich ein Monatslimit (`budget_monat_usd`, Kalendermonat nach
UTC wie die Zeitstempel im Protokoll): Ist es erreicht, denken die Bewohner bis zum Monatswechsel
nach Regeln, dann wieder mit KI.

Anhalten bei Limit (`bei_limit_anhalten`, Standard an): Ist das Budget oder Monatslimit erreicht
oder meldet ein Anbieter ein Limit, das nicht von selbst weggeht (Guthaben leer, Schlüssel-Limit,
Schlüssel ungültig, Claude-Abo-Limit), merkt sich das Gateway den Grund in `stopp_grund`. Die
Laufzeit (server/laufzeit.py) hält die Welt dann an, statt sie ohne KI weiterlaufen zu lassen.

Wiederholbarkeit: Jede Anfrage wird mit Schlüssel (Zweck, Bewohner, Tick, Nr.) protokolliert,
und sobald die Welt eine Antwort abholt (`Zukunft.result()`), auch der Tick, zu dem sie genutzt
wurde (`genutzt`; x.5 = zwischen zwei Ticks, beim Beenden). Damit liefert ein Nachspiel
(nachspiel.py) jede Antwort genau dann, wann sie im Original wirkte.
"""

from __future__ import annotations

import json
import sqlite3
import threading
import time
import zlib
from collections.abc import Callable, Iterable
from concurrent.futures import Future, ThreadPoolExecutor
from concurrent.futures import wait as _warten
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from eden.gateway.anbieter import (
    AnbieterFehler,
    Anfrage,
    Antwort,
    ClaudeAbo,
    CodexAbo,
    OpenAIKompatibel,
    TestModell,
    json_aus_text,
)
from eden.gateway.preise import KOSTENLOS, Preis, Preisliste

STANDARD_ADRESSEN = {
    "openrouter": "https://openrouter.ai/api/v1",
    "ollama": "http://localhost:11434/v1",
}
WIEDERHOLUNGEN = (1.0, 4.0)  # Wartezeiten vor erneutem Versuch (Überlastung, Netz)


class Zukunft:
    """Eine Antwort, die noch kommt. Wer sie mit result() abholt, hat sie genutzt."""

    def __init__(self, gateway: Gateway, future: Future[Antwort]) -> None:
        self.gateway = gateway
        self.future = future
        self._genutzt = False

    def done(self) -> bool:
        return self.future.done()

    def result(self, timeout: float | None = None) -> Antwort:
        antwort = self.future.result(timeout=timeout)
        if not self._genutzt:
            self._genutzt = True
            self.gateway.genutzt(antwort)
        return antwort


class Gateway:
    def __init__(
        self,
        config: dict[str, Any],
        protokoll: Path | str | None = None,
        preise: Preisliste | None = None,
        anbieter: dict[str, Any] | None = None,
    ) -> None:
        ki = config.get("ki", {})
        self.standard = str(ki.get("standard", "test"))
        # Rückfallmodell für alle (Phase 10.1): antwortet, wenn ein Modell besetzt, nicht erreichbar
        # oder am Limit ist. Ein Ausweichmodell beim Anbieter ([anbieter.x] ausweich) hat Vorrang.
        self.rueckfall = str(ki.get("rueckfall") or "").strip()
        self.rueckfaelle = 0  # wie oft es seit dem Start eingesprungen ist
        self.budget = float(ki.get("budget_usd", 5.0))
        monat = ki.get("budget_monat_usd")
        self.budget_monat: float | None = float(monat) if monat not in (None, "", 0, 0.0) else None
        self.bei_limit_anhalten = bool(ki.get("bei_limit_anhalten", True))
        self.stopp_grund: str | None = None  # gesetzt, sobald ein Limit erreicht ist (siehe oben)
        self.monat = ""  # „2026-11“ – zu welchem Monat ausgegeben_monat gehört
        self.ausgegeben_monat = 0.0
        self.uhrzeit: Callable[[], datetime] = lambda: datetime.now(UTC)  # echte Zeit, für Tests austauschbar
        self.zeitlimit = float(ki.get("zeitlimit_s", 60))
        self.anbieter: dict[str, Any] = {"test": TestModell()}
        self.arten: dict[str, str] = {"test": "test"}
        self._festpreise: dict[str, Preis] = {}
        self.ausweich: dict[str, str] = {}  # Anbieter → Modell, wenn er besetzt/nicht erreichbar ist
        for name, einstellung in (config.get("anbieter") or {}).items():
            self._anbieter_einrichten(name, einstellung)
        if anbieter:
            self.anbieter.update(anbieter)
            self.arten.update({n: getattr(a, "art", "test") for n, a in anbieter.items()
                               if n not in self.arten})
        protokoll_pfad = Path(protokoll) if protokoll else None
        self.preise = preise or Preisliste(
            protokoll_pfad.parent / "openrouter-preise.json" if protokoll_pfad else None)
        self._pool = ThreadPoolExecutor(max_workers=int(ki.get("max_parallel", 20)),
                                        thread_name_prefix="eden-ki")
        self._lock = threading.Lock()
        self._reserviert = 0.0
        self._db: sqlite3.Connection | None = None
        self.ausgegeben = 0.0
        # Weltuhr (Tick) für das Protokoll „genutzt“; zwischen = gerade zwischen zwei Ticks
        self.uhr: Callable[[], int] | None = None
        self.zwischen = False
        self._nummern: tuple[int | None, dict[tuple[str, int | None], int]] = (None, {})
        if protokoll_pfad is not None:
            self._db = sqlite3.connect(protokoll_pfad, check_same_thread=False, timeout=30)
            zeile = self._db.execute("SELECT COALESCE(SUM(kosten), 0) FROM ki_anfragen").fetchone()
            self.ausgegeben = float(zeile[0])
        self._monat_pruefen()

    def _monat_pruefen(self) -> None:
        """Beim Monatswechsel (und beim Start) die Ausgaben dieses Monats neu bestimmen."""
        monat = self.uhrzeit().strftime("%Y-%m")
        if monat == self.monat:
            return
        self.monat = monat
        self.ausgegeben_monat = 0.0
        if self._db is not None:
            zeile = self._db.execute("SELECT COALESCE(SUM(kosten), 0) FROM ki_anfragen WHERE zeitpunkt >= ?",
                                     (f"{monat}-01",)).fetchone()
            self.ausgegeben_monat = float(zeile[0])

    # --- Einrichtung ---------------------------------------------------------------------

    def _anbieter_einrichten(self, name: str, einstellung: dict[str, Any]) -> None:
        art = str(einstellung.get("art", "openai"))
        if art == "test":
            self.anbieter[name] = TestModell(name)
        elif art == "codex-abo":
            self.anbieter[name] = CodexAbo(
                name, programm=str(einstellung.get("programm", "codex")),
                heim=Path(einstellung["heim"]).resolve(),
                max_je_stunde=int(einstellung.get("max_je_stunde", 30)),
                zeitlimit=float(einstellung.get("zeitlimit_s", 120)))
        elif art == "claude-abo":
            self.anbieter[name] = ClaudeAbo(
                name, programm=str(einstellung.get("programm", "claude")),
                token=str(einstellung.get("token", "")),
                max_je_stunde=int(einstellung.get("max_je_stunde", 30)),
                zeitlimit=max(self.zeitlimit, 120.0),
                heim=Path(str(einstellung["heim"])).resolve() if einstellung.get("heim") else None)
        else:
            self.anbieter[name] = OpenAIKompatibel(
                name, str(einstellung.get("adresse") or STANDARD_ADRESSEN.get(art, "")),
                str(einstellung.get("schluessel", "")),
                zeitlimit=float(einstellung.get("zeitlimit_s", self.zeitlimit)),
                openrouter=art == "openrouter",
                vorab_denken=bool(einstellung.get("vorab_denken", False)))
        self.arten[name] = art
        if einstellung.get("ausweich"):
            self.ausweich[name] = str(einstellung["ausweich"])
        if "preis_ein" in einstellung or "preis_aus" in einstellung:  # $ je Million Tokens
            self._festpreise[name] = Preis(float(einstellung.get("preis_ein", 0)) / 1e6,
                                           float(einstellung.get("preis_aus", 0)) / 1e6)

    def aufloesen(self, angabe: str | None) -> tuple[str, str]:
        """"openrouter:qwen/qwen3.7-flash" → ("openrouter", "qwen/qwen3.7-flash")."""
        angabe = angabe or self.standard
        name, _, modell = angabe.partition(":")
        if name not in self.anbieter:
            raise ValueError(f"Unbekannter Anbieter '{name}' in '{angabe}'. "
                             f"Bekannt: {', '.join(sorted(self.anbieter))}")
        return name, modell or name

    def preis(self, anbieter: str, modell: str) -> Preis | None:
        if anbieter in self._festpreise:
            return self._festpreise[anbieter]
        art = self.arten.get(anbieter)
        if art == "openrouter":
            return self.preise.openrouter(modell)
        if art in ("test", "ollama", "claude-abo", "codex-abo"):
            return KOSTENLOS
        return None  # eigene Adresse ohne Preisangabe

    def vorbereiten(self, modelle: set[str]) -> dict[str, str]:
        """Vor dem Start: Preise der genutzten Modelle laden (nicht erst bei der ersten Anfrage).

        Liefert Probleme je Modell (unbekannter Anbieter, Preis unbekannt) – leer = alles gut.
        """
        probleme = {}
        for modell in sorted(modelle):
            try:
                name, modellname = self.aufloesen(modell)
            except ValueError as fehler:
                probleme[modell] = str(fehler)
                continue
            if self.preis(name, modellname) is None:
                probleme[modell] = "Preis unbekannt – Anfragen an dieses Modell werden abgelehnt."
        return probleme

    @staticmethod
    def hoechstkosten(anfrage: Anfrage, preis: Preis) -> float:
        """Ungünstigster Fall: großzügig geschätzte Eingabe und volle Antwortlänge."""
        tokens_ein = len(json.dumps(anfrage.nachrichten, ensure_ascii=False)) // 3 + 50
        return preis.kosten(tokens_ein, anfrage.max_tokens)

    # --- Anfragen ------------------------------------------------------------------------

    def nummerieren(self, anfrage: Anfrage) -> None:
        """Laufende Nummer je (Zweck, Bewohner) innerhalb eines Ticks – Teil des Schlüssels."""
        tick, zaehler = self._nummern
        if tick != anfrage.tick:
            tick, zaehler = anfrage.tick, {}
            self._nummern = (tick, zaehler)
        schluessel = (anfrage.zweck, anfrage.bewohner)
        anfrage.nr = zaehler.get(schluessel, 0)
        zaehler[schluessel] = anfrage.nr + 1

    def einreichen(self, anfrage: Anfrage, modell: str | None = None) -> Zukunft:
        """Anfrage im Hintergrund stellen; liefert eine Zukunft mit der Antwort."""
        self.nummerieren(anfrage)
        return Zukunft(self, self._pool.submit(self.fragen, anfrage, modell))

    def warten(self, zukuenfte: Iterable[Zukunft], timeout: float | None) -> None:
        """Höchstens `timeout` Sekunden warten, bis alle fertig sind."""
        futures = [z.future for z in zukuenfte]
        if futures:
            _warten(futures, timeout=timeout)

    def jetzt(self) -> float | None:
        """Weltzeit für „genutzt“: der laufende Tick, oder x.5 zwischen zwei Ticks."""
        if self.uhr is None:
            return None
        return self.uhr() - (0.5 if self.zwischen else 0.0)

    def genutzt(self, antwort: Antwort) -> None:
        zeit = self.jetzt()
        if self._db is None or antwort.protokoll_id is None or zeit is None:
            return
        with self._lock, self._db:
            self._db.execute("UPDATE ki_anfragen SET genutzt = ? WHERE id = ?",
                             (zeit, antwort.protokoll_id))

    def budget_setzen(self, gesamt: float, monat: float | None) -> None:
        """Budget im Betrieb ändern (monat None/0 = kein Monatslimit) – gilt ab der nächsten Anfrage."""
        with self._lock:
            self.budget = float(gesamt)
            self.budget_monat = float(monat) if monat not in (None, "", 0, 0.0) else None

    def _stopp(self, grund: str) -> None:
        if self.bei_limit_anhalten:
            with self._lock:
                if self.stopp_grund is None:
                    self.stopp_grund = grund[:300]

    def stopp_quittieren(self) -> None:
        """Nach dem Fortsetzen: wieder anhalten, sobald erneut ein Limit gemeldet wird."""
        with self._lock:
            self.stopp_grund = None

    def _ersatz(self, name: str, angabe: str, erlaubt: bool) -> str | None:
        if not erlaubt:
            return None
        ersatz = self.ausweich.get(name) or self.rueckfall
        return ersatz if ersatz and ersatz != angabe else None

    def fragen(self, anfrage: Anfrage, modell: str | None = None, rueckfall: bool = True) -> Antwort:
        """Anfrage stellen und auf die Antwort warten. Wirft nie – Fehler stehen in der Antwort.
        `rueckfall` = False: kein Rückfallmodell (für den Versuch mit dem Rückfallmodell selbst)."""
        angabe = modell or self.standard
        try:
            name, modellname = self.aufloesen(angabe)
        except ValueError as fehler:
            return self._protokollieren(anfrage, Antwort(modell=angabe, fehler=str(fehler)))
        preis = self.preis(name, modellname)
        if preis is None:
            return self._protokollieren(anfrage, Antwort(
                modell=angabe, fehler=f"Preis für {angabe} unbekannt – aus Vorsicht nicht gefragt."))

        hoechstens = self.hoechstkosten(anfrage, preis)
        with self._lock:
            self._monat_pruefen()
            if self.ausgegeben + self._reserviert + hoechstens > self.budget:
                budget_fehler = (f"Budget erschöpft ({self.ausgegeben:.4f} $ von "
                                 f"{self.budget:.2f} $ ausgegeben).")
            elif self.budget_monat is not None and \
                    self.ausgegeben_monat + self._reserviert + hoechstens > self.budget_monat:
                budget_fehler = (f"Monatslimit erreicht ({self.ausgegeben_monat:.4f} $ von "
                                 f"{self.budget_monat:.2f} $ im {self.monat}).")
            else:
                budget_fehler = None
                self._reserviert += hoechstens
        if budget_fehler and (ersatz := self._ersatz(name, angabe, rueckfall)):
            return self._einspringen(anfrage, ersatz)
        if budget_fehler:  # auch protokolliert: fürs Nachspiel gehört es zum Verlauf
            self._stopp(budget_fehler)
            return self._protokollieren(anfrage, Antwort(modell=angabe, fehler=budget_fehler))

        anbieter = self.anbieter[name]
        beginn = time.monotonic()
        antwort = Antwort(modell=angabe)
        ersatz = None
        try:
            for warten in (*WIEDERHOLUNGEN, None):
                try:
                    roh = anbieter.senden(modellname, anfrage)
                    break
                except AnbieterFehler as fehler:
                    if not fehler.wiederholbar or warten is None:
                        raise
                    time.sleep(warten)
            antwort.text = roh.text
            antwort.tokens_ein, antwort.tokens_aus = roh.tokens_ein, roh.tokens_aus
            antwort.kosten = roh.kosten if roh.kosten is not None else \
                preis.kosten(roh.tokens_ein, roh.tokens_aus)
            if anfrage.json:
                antwort.daten = json_aus_text(roh.text)
                if antwort.daten is None:
                    antwort.fehler = "Antwort ist kein gültiges JSON."
        except AnbieterFehler as fehler:
            antwort.fehler = str(fehler)
            # Besetzt, (nach den Wiederholungen) nicht erreichbar oder am Limit → Ausweich- bzw.
            # Rückfallmodell, falls eingestellt. Der Fehlversuch kostet nichts und wird nicht
            # protokolliert: fürs Nachspiel zählt nur die Antwort, die die Welt bekommt.
            if fehler.besetzt or fehler.wiederholbar or fehler.limit:
                ersatz = self._ersatz(name, angabe, rueckfall)
            if fehler.limit and ersatz is None:
                self._stopp(f"{name}: {fehler}")
        finally:
            antwort.dauer = round(time.monotonic() - beginn, 3)
            with self._lock:
                self._reserviert -= hoechstens
                self.ausgegeben += antwort.kosten
                self.ausgegeben_monat += antwort.kosten
        if ersatz is not None:
            return self._einspringen(anfrage, ersatz)
        return self._protokollieren(anfrage, antwort)

    def _einspringen(self, anfrage: Anfrage, ersatz: str) -> Antwort:
        with self._lock:
            self.rueckfaelle += 1
        return self.fragen(anfrage, ersatz, rueckfall=False)

    # --- Protokoll und Zustand -----------------------------------------------------------

    def _protokollieren(self, anfrage: Anfrage, antwort: Antwort) -> Antwort:
        if self._db is None:
            return antwort
        anfrage_daten = zlib.compress(json.dumps(anfrage.nachrichten, ensure_ascii=False).encode())
        with self._lock, self._db:
            zeiger = self._db.execute(
                "INSERT INTO ki_anfragen (tick, bewohner, zweck, nr, modell, tokens_ein, tokens_aus, "
                "kosten, dauer, erfolg, fehler, anfrage, antwort, zeitpunkt) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (anfrage.tick, anfrage.bewohner, anfrage.zweck, anfrage.nr, antwort.modell,
                 antwort.tokens_ein, antwort.tokens_aus, antwort.kosten, antwort.dauer,
                 int(antwort.erfolg), antwort.fehler, anfrage_daten, antwort.text,
                 datetime.now(UTC).isoformat(timespec="seconds")),
            )
            antwort.protokoll_id = zeiger.lastrowid
        return antwort

    def status(self) -> dict[str, Any]:
        with self._lock:
            return {"standard": self.standard, "rueckfall": self.rueckfall or None,
                    "rueckfaelle": self.rueckfaelle, "budget": self.budget,
                    "ausgegeben": round(self.ausgegeben, 6),
                    "verbleibend": round(max(0.0, self.budget - self.ausgegeben), 6),
                    "budget_monat": self.budget_monat, "monat": self.monat,
                    "ausgegeben_monat": round(self.ausgegeben_monat, 6),
                    "anbieter": {n: self.arten.get(n, "?") for n in sorted(self.anbieter)}}

    def schliessen(self) -> None:
        self._pool.shutdown(wait=True, cancel_futures=True)
        if self._db is not None:
            self._db.close()
            self._db = None


def anfrage_lesen(daten: bytes) -> list[dict[str, str]]:
    """Gespeicherte (komprimierte) Nachrichten einer Anfrage wieder lesbar machen."""
    return json.loads(zlib.decompress(daten))
