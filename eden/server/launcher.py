"""Launcher (Phase 10.3): die Startseite, bevor eine Welt läuft.

`eden start` startet einen Server nur für diesen Rechner und öffnet den Browser. Dort wählt man eine
Welt (neu oder vorhanden), wer für die Bewohner denkt (ohne KI, lokal, OpenRouter), ein
Rückfallmodell und das Tempo – dann „Welt starten“. Der Launcher schreibt die Einstellungen in
`config.toml` und (Schlüssel) `config.local.toml`, legt die Welt an und schaltet im selben Programm
auf die laufende Welt um: Ab dann antwortet unter derselben Adresse die gewohnte Ansicht (3D/2D).
Unter /start/ geht es jederzeit zurück; dort lässt sich die Welt anhalten und neu wählen.
"""

from __future__ import annotations

import contextlib
import json
import random
import re
import sqlite3
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from eden import einstellungen
from eden.config import CONFIG_FILES, DEFAULTS, load_config
from eden.simulation import kalender
from eden.simulation.erschaffung import neue_welt
from eden.speicher import einstellung_schreiben, speichern
from eden.sperre import WeltGesperrt

START_WEB = Path(__file__).parent / "web" / "start"
LOKALE_SERVER = (("Ollama", "http://localhost:11434/v1"), ("LM Studio", "http://localhost:1234/v1"))
# Vorschläge (Stand Dez. 2026 in der OpenRouter-Liste); das erste ist in Eden erprobt und günstig
OPENROUTER_VORSCHLAEGE = ("qwen/qwen3.7-flash", "deepseek/deepseek-v4.1-flash", "google/gemini-3.8-flash",
                          "anthropic/claude-haiku-5.5")
WELTEN_ORDNER = "data"
# Im Paket „Eden mit 3D-Programm“ (Phase 10.4/10.5) liegt die Windows-3D-Ansicht neben Eden.exe
PROGRAMM_3D = Path("3D-Programm") / "Eden-3D.exe"


# --- Welten auf der Festplatte ---------------------------------------------------------------


def welt_info(pfad: Path) -> dict[str, Any] | None:
    """Name, Zeit und Bewohner einer gespeicherten Welt – nur lesend, ohne sie zu laden."""
    try:
        with contextlib.closing(sqlite3.connect(f"file:{pfad}?mode=ro", uri=True)) as db:
            name, startwert, tick, tpt = db.execute(
                "SELECT name, startwert, tick, ticks_pro_tag FROM welt").fetchone()
            lebend, alle = db.execute("SELECT COALESCE(SUM(lebendig), 0), COUNT(*) FROM bewohner").fetchone()
    except (sqlite3.Error, TypeError):
        return None
    z = kalender.zeitpunkt(tick, tpt)
    return {"datei": str(pfad), "name": name, "startwert": startwert, "lebend": int(lebend),
            "verstorben": int(alle) - int(lebend),
            "zeit": f"Tag {z.tag_im_jahr} · {z.jahreszeit} · Jahr {z.jahr}"}


def welten(ordner: Path) -> list[dict[str, Any]]:
    """Alle Welten im Datenordner (ohne Archiv und Sicherungen), zuletzt benutzte zuerst."""
    if not ordner.is_dir():
        return []
    dateien = sorted(ordner.glob("*.db"), key=lambda p: p.stat().st_mtime, reverse=True)
    return [i for p in dateien if (i := welt_info(p)) is not None]


def neuer_dateiname(ordner: Path, name: str) -> Path:
    basis = re.sub(r"[^a-z0-9]+", "-", name.lower().translate(str.maketrans("äöüß", "aous"))).strip("-") or "welt"
    pfad, n = ordner / f"{basis}.db", 2
    while pfad.exists():
        pfad, n = ordner / f"{basis}-{n}.db", n + 1
    return pfad


# --- Lokale Modelle suchen -------------------------------------------------------------------


def adresse_ordnen(adresse: str) -> str:
    """„192.168.1.20:11434“ → „http://192.168.1.20:11434/v1“."""
    a = adresse.strip().rstrip("/")
    if not re.match(r"^https?://", a):
        a = "http://" + a
    if not re.search(r"/v\d+$", a):
        a += "/v1"
    return a


def modelle_abfragen(adresse: str, schluessel: str = "", zeitlimit: float = 2.0) -> list[str] | None:
    """Modelle eines OpenAI-kompatiblen Servers (Ollama, LM Studio …); None = nicht erreichbar."""
    kopf = {"Authorization": f"Bearer {schluessel}"} if schluessel else {}
    try:
        with urllib.request.urlopen(urllib.request.Request(adresse + "/models", headers=kopf),
                                    timeout=zeitlimit) as antwort:
            daten = json.loads(antwort.read())
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return None
    eintraege = daten.get("data") or daten.get("models") or [] if isinstance(daten, dict) else []
    return sorted({str(e.get("id") or e.get("name")) for e in eintraege
                   if isinstance(e, dict) and (e.get("id") or e.get("name"))})


def lokal_suchen(weitere: list[str] | None = None, schluessel: str = "") -> list[dict[str, Any]]:
    gefunden = []
    kandidaten = [*LOKALE_SERVER, *(("Eigene Adresse", adresse_ordnen(a)) for a in weitere or [] if a.strip())]
    for name, adresse in kandidaten:
        modelle = modelle_abfragen(adresse, schluessel)
        gefunden.append({"name": name, "adresse": adresse, "erreichbar": modelle is not None,
                         "modelle": modelle or []})
    return gefunden


# --- Wahl im Launcher → Einstellungen --------------------------------------------------------


class ModellWahl(BaseModel):
    weg: Literal["regeln", "lokal", "openrouter"]
    modell: str = ""
    adresse: str = Field("", description="nur lokal: Adresse des Servers")
    lokal_schluessel: str = Field("", description="nur lokal, falls der Server ein Kennwort verlangt")


class Wahl(BaseModel):
    welt: str = Field(description="'neu' oder die Datei einer vorhandenen Welt")
    name: str = "Eden"
    bewohner: int = Field(12, ge=2, le=150)
    startwert: int | None = None
    haupt: ModellWahl
    rueckfall: ModellWahl | None = None
    openrouter_schluessel: str = Field("", description="leer = den gespeicherten behalten")
    monatslimit: float = Field(10.0, ge=0)
    tage_je_stunde: float = Field(3.0, gt=0, le=2400)


class Suche(BaseModel):
    adresse: str = ""
    schluessel: str = ""


class Test(BaseModel):
    modell: ModellWahl
    openrouter_schluessel: str = ""


def _modellname(w: ModellWahl) -> str:
    if w.weg == "regeln":
        return "regeln"
    if not w.modell.strip():
        raise ValueError("Bitte ein Modell auswählen.")
    return f"{w.weg}:{w.modell.strip()}"


def aenderungen(wahl: Wahl, gespeichert_or: bool) -> tuple[dict[str, Any], dict[str, Any]]:
    """Was in config.toml und was in config.local.toml geschrieben wird."""
    haupt = _modellname(wahl.haupt)
    rueck = _modellname(wahl.rueckfall) if wahl.rueckfall and wahl.rueckfall.weg != "regeln" else ""
    wege = {wahl.haupt.weg, *([wahl.rueckfall.weg] if rueck and wahl.rueckfall else [])}
    if "openrouter" in wege and not (wahl.openrouter_schluessel.strip() or gespeichert_or):
        raise ValueError("Für OpenRouter fehlt der Schlüssel.")
    lokal = wahl.haupt if wahl.haupt.weg == "lokal" else wahl.rueckfall if "lokal" in wege else None
    ki: dict[str, Any] = {
        "standard": haupt, "rueckfall": rueck, "budget_monat_usd": float(wahl.monatslimit) or 0.0,
        # Gesamtbudget je Welt: hoch – die Grenze zieht das Monatslimit
        "budget_usd": 10000.0,
        # eine Grafikkarte beantwortet nacheinander: wenige gleichzeitig, morgens auf die Pläne warten
        "max_parallel": 3 if wahl.haupt.weg == "lokal" else 20,
        "warten_s": 300.0 if wahl.haupt.weg == "lokal" else 60.0,
    }
    allgemein: dict[str, Any] = {"ki": ki, "server": {"tage_je_stunde": float(wahl.tage_je_stunde)}}
    geheim: dict[str, Any] = {}
    if lokal is not None:
        allgemein["anbieter"] = {"lokal": {"art": "ollama", "adresse": adresse_ordnen(
            lokal.adresse or LOKALE_SERVER[0][1])}}
        if lokal.lokal_schluessel.strip():
            geheim.setdefault("anbieter", {})["lokal"] = {"schluessel": lokal.lokal_schluessel.strip()}
    if wahl.openrouter_schluessel.strip():
        geheim.setdefault("anbieter", {})["openrouter"] = {"schluessel": wahl.openrouter_schluessel.strip()}
    return allgemein, geheim


def modell_testen(ordner: Path, wahl: ModellWahl, openrouter_schluessel: str = "") -> dict[str, Any]:
    """Eine kurze Frage an das gewählte Modell – mit den Einstellungen, die gelten würden."""
    from eden.gateway.anbieter import Anfrage
    from eden.gateway.gateway import Gateway

    try:
        modell = _modellname(wahl)
    except ValueError as fehler:
        return {"ok": False, "meldung": str(fehler)}
    if modell == "regeln":
        return {"ok": True, "meldung": "Ohne KI ist nichts zu prüfen."}
    config = load_config(ordner)
    anbieter = dict(config.get("anbieter") or {})
    if wahl.weg == "lokal":
        anbieter["lokal"] = {**anbieter.get("lokal", {}), "art": "ollama",
                             "adresse": adresse_ordnen(wahl.adresse or LOKALE_SERVER[0][1]),
                             **({"schluessel": wahl.lokal_schluessel.strip()} if wahl.lokal_schluessel.strip() else {})}
    if openrouter_schluessel.strip():
        anbieter["openrouter"] = {**anbieter.get("openrouter", {}), "schluessel": openrouter_schluessel.strip()}
    if wahl.weg == "openrouter" and not anbieter.get("openrouter", {}).get("schluessel"):
        return {"ok": False, "meldung": "Für OpenRouter fehlt der Schlüssel."}
    config = {**config, "anbieter": anbieter, "ki": {**config["ki"], "rueckfall": "", "budget_usd": 1.0,
                                                     "budget_monat_usd": None}}
    gateway = Gateway(config)
    try:
        antwort = gateway.fragen(Anfrage(zweck="test", max_tokens=150, nachrichten=[
            {"role": "system", "content": "Du bist ein Bewohner eines mittelalterlichen Dorfes. Antworte "
                                          "immer als JSON-Objekt mit dem Feld \"antwort\" (ein Satz, Deutsch)."},
            {"role": "user", "content": "Wie war dein Tag?"}]), modell)
    finally:
        gateway.schliessen()
    if not antwort.erfolg:
        return {"ok": False, "meldung": f"Keine brauchbare Antwort: {antwort.fehler}"}
    text = antwort.daten.get("antwort", antwort.text) if antwort.daten else antwort.text
    return {"ok": True, "meldung": f"„{str(text)[:200]}“", "sekunden": round(antwort.dauer, 1),
            "kosten": antwort.kosten}


# --- Umschalten zwischen Launcher und laufender Welt -----------------------------------------


class Umschalter:
    """ASGI-App: /start und /api/start gehören immer dem Launcher, alles andere der laufenden Welt
    (solange keine läuft: dem Launcher, der dann zur Startseite führt)."""

    def __init__(self) -> None:
        self.start_app: Any = None
        self.welt_app: Any = None
        self.laufzeit: Any = None
        self._zyklus: Any = None

    async def welt_starten(self, app: Any, laufzeit: Any) -> None:
        self._zyklus = app.router.lifespan_context(app)
        await self._zyklus.__aenter__()  # startet Laufzeit und Live-Sender wie beim normalen Server
        self.welt_app, self.laufzeit = app, laufzeit

    async def welt_anhalten(self) -> None:
        zyklus, self._zyklus = self._zyklus, None
        self.welt_app = self.laufzeit = None
        if zyklus is not None:
            await zyklus.__aexit__(None, None, None)  # hält an, sichert, gibt die Welt frei

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        if scope["type"] == "lifespan":
            while True:
                nachricht = await receive()
                if nachricht["type"] == "lifespan.startup":
                    await send({"type": "lifespan.startup.complete"})
                elif nachricht["type"] == "lifespan.shutdown":
                    await self.welt_anhalten()
                    await send({"type": "lifespan.shutdown.complete"})
                    return
        pfad = scope.get("path", "")
        if self.welt_app is None or pfad.startswith(("/start", "/api/start")):
            await self.start_app(scope, receive, send)
        else:
            await self.welt_app(scope, receive, send)


def erstelle_launcher(ordner: Path | str = ".", nach_beenden: Any = None, port: int = 8000) -> Umschalter:
    """`ordner`: dort liegen config.toml, config.local.toml und der Datenordner (und, im Paket, das
    3D-Programm). `port`: unter dem das 3D-Programm die Welt findet."""
    ordner = Path(ordner).resolve()
    umschalter = Umschalter()
    app = FastAPI(title="PROJECT EDEN – Start", docs_url=None, redoc_url=None, openapi_url=None)

    def gespeichert() -> dict[str, Any]:
        return load_config(ordner)

    @app.get("/")
    def wurzel() -> RedirectResponse:
        return RedirectResponse("start/")

    @app.get("/api/start/zustand")
    def zustand() -> dict[str, Any]:
        config = gespeichert()
        ki, anbieter = config["ki"], config.get("anbieter") or {}
        laeuft = None
        if umschalter.laufzeit is not None:
            laeuft = welt_info(umschalter.laufzeit.pfad) or {"datei": str(umschalter.laufzeit.pfad)}
        return {
            "laeuft": laeuft,
            "welten": [w for w in welten(ordner / WELTEN_ORDNER) if not laeuft or w["datei"] != laeuft["datei"]],
            "zufall": random.SystemRandom().randint(10000, 99999),
            "bisher": {
                "standard": ki.get("standard", "regeln"), "rueckfall": ki.get("rueckfall") or "",
                "monatslimit": ki.get("budget_monat_usd") or 10.0,
                "tage_je_stunde": (config.get("server") or {}).get("tage_je_stunde", 3.0),
                "lokal_adresse": (anbieter.get("lokal") or {}).get("adresse", ""),
                "openrouter_schluessel": bool((anbieter.get("openrouter") or {}).get("schluessel")),
            },
            "openrouter_vorschlaege": list(OPENROUTER_VORSCHLAEGE),
            "programm_3d": (ordner / PROGRAMM_3D).is_file(),
        }

    @app.post("/api/start/programm")
    def programm() -> dict[str, str]:
        import subprocess

        exe = ordner / PROGRAMM_3D
        if not exe.is_file():
            raise HTTPException(404, "Das 3D-Programm gehört nicht zu diesem Paket.")
        if umschalter.welt_app is None:
            raise HTTPException(409, "Erst eine Welt starten.")
        subprocess.Popen([str(exe), "--", f"--server=127.0.0.1:{port}"], cwd=exe.parent)
        return {"gestartet": exe.name}

    @app.post("/api/start/lokal")
    def lokal(suche: Suche) -> list[dict[str, Any]]:
        gemerkt = ((gespeichert().get("anbieter") or {}).get("lokal") or {}).get("schluessel", "")
        return lokal_suchen([suche.adresse] if suche.adresse else [], suche.schluessel or gemerkt)

    @app.post("/api/start/test")
    def testen(test: Test) -> dict[str, Any]:
        return modell_testen(ordner, test.modell, test.openrouter_schluessel)

    @app.post("/api/start/los")
    async def los(wahl: Wahl) -> dict[str, str]:
        from eden.server.app import erstelle_app
        from eden.server.laufzeit import BUDGET_GESAMT, BUDGET_MONAT, Laufzeit, tempo_aus_tagen

        if umschalter.welt_app is not None:
            raise HTTPException(409, "Es läuft schon eine Welt – erst anhalten.")
        bisher = gespeichert()
        try:
            allgemein, geheim = aenderungen(
                wahl, bool(((bisher.get("anbieter") or {}).get("openrouter") or {}).get("schluessel")))
        except ValueError as fehler:
            raise HTTPException(400, str(fehler)) from None
        daten = ordner / WELTEN_ORDNER
        if wahl.welt == "neu":
            pfad = neuer_dateiname(daten, wahl.name)
            welt_config = {**DEFAULTS["welt"], **(bisher.get("welt") or {}), "name": wahl.name.strip() or "Eden",
                           "bewohner": wahl.bewohner,
                           "startwert": wahl.startwert if wahl.startwert is not None else random.randint(1, 99999)}
            daten.mkdir(parents=True, exist_ok=True)
            welt = neue_welt(welt_config)
            welt.aufzeichnungen["dorfleben"] = True
            speichern(welt, pfad)
        else:
            pfad = Path(wahl.welt).resolve()
            if pfad.parent != daten.resolve() or welt_info(pfad) is None:
                raise HTTPException(404, "Diese Welt gibt es nicht.")
        allgemein["speicher"] = {"datenbank": pfad.relative_to(ordner).as_posix()}
        einstellungen.aendern(ordner / CONFIG_FILES[0], allgemein)
        if geheim:
            einstellungen.aendern(ordner / CONFIG_FILES[1], geheim)
        # Was hier gewählt wurde, gilt – auch gegen ein in der Welt gemerktes Budget
        einstellung_schreiben(pfad, BUDGET_GESAMT, repr(allgemein["ki"]["budget_usd"]))
        einstellung_schreiben(pfad, BUDGET_MONAT, repr(allgemein["ki"]["budget_monat_usd"]))
        try:
            laufzeit = Laufzeit(pfad, tempo=tempo_aus_tagen(wahl.tage_je_stunde), pausiert=False,
                                config=gespeichert())
        except WeltGesperrt as fehler:  # von einem anderen Eden geöffnet
            raise HTTPException(409, f"Die Welt lässt sich nicht öffnen: {fehler}") from None
        await umschalter.welt_starten(erstelle_app(laufzeit, nach_beenden=nach_beenden), laufzeit)
        return {"weiter": "/"}

    @app.post("/api/start/anhalten")
    async def anhalten() -> dict[str, str]:
        await umschalter.welt_anhalten()
        return {"weiter": "/start/"}

    @app.get("/start/favicon.svg", include_in_schema=False)
    def favicon() -> FileResponse:
        return FileResponse(START_WEB.parent / "favicon.svg")

    app.mount("/start", StaticFiles(directory=START_WEB, html=True), name="start")
    umschalter.start_app = app
    return umschalter
