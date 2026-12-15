"""Anbieter von Sprachmodellen – fast alle über die OpenAI-kompatible Chat-Schnittstelle.

OpenRouter, Ollama, LM Studio und llama.cpp sprechen dasselbe Format (/v1/chat/completions);
der Unterschied ist nur Adresse und Schlüssel. Nur Standardbibliothek, keine Fremdpakete.
Dazu Claude über das Claude-Abo (Claude Code, `claude -p`) mit fester Stundengrenze und ein
Test-Modell, das ohne Netz und ohne Kosten feste Antworten liefert.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import threading
import time
import urllib.error
import urllib.request
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from eden import __version__


@dataclass
class Anfrage:
    zweck: str  # tagesplan, gespraech, rueckblick, test …
    nachrichten: list[dict[str, str]]  # [{"role": "system"|"user"|"assistant", "content": …}]
    bewohner: int | None = None
    tick: int | None = None
    max_tokens: int = 400
    temperatur: float = 0.8
    json: bool = True  # Antwort als JSON-Objekt verlangen
    nr: int = 0  # laufende Nummer bei gleichem Zweck, Bewohner und Tick (vergibt das Gateway)


@dataclass
class Antwort:
    text: str = ""
    daten: dict[str, Any] | None = None  # geparstes JSON, falls verlangt und gültig
    tokens_ein: int = 0
    tokens_aus: int = 0
    kosten: float = 0.0  # US-Dollar
    dauer: float = 0.0  # Sekunden
    modell: str = ""
    fehler: str | None = None
    protokoll_id: int | None = None  # Zeile in ki_anfragen

    @property
    def erfolg(self) -> bool:
        return self.fehler is None


class AnbieterFehler(Exception):
    def __init__(self, text: str, wiederholbar: bool = False, limit: bool = False,
                 besetzt: bool = False) -> None:
        super().__init__(text)
        self.wiederholbar = wiederholbar
        # Guthaben/Schlüssel/Abo-Limit: geht nicht von selbst weg → die Welt hält an (Gateway)
        self.limit = limit
        # Lokales Modell gerade anderweitig gebraucht (HTTP 503 „besetzt“, z. B. vom Vermittler
        # vor einer geteilten Grafikkarte): nicht wiederholen, sondern gleich ausweichen
        self.besetzt = besetzt


def ist_limit(code: int, inhalt: str) -> bool:
    """HTTP-Fehler, die erst ein Mensch behebt: Schlüssel ungültig (401), Guthaben leer (402),
    Schlüssel-/Kontolimit erreicht (403 mit „limit“, „credit“ …). 429 ist nur Überlastung."""
    if code in (401, 402):
        return True
    return code == 403 and bool(re.search(r"limit|credit|quota|balance", inhalt, re.IGNORECASE))


def json_aus_text(text: str) -> dict[str, Any] | None:
    """Erstes JSON-Objekt aus einer Antwort holen – auch aus ```json … ``` oder mit Vorrede."""
    text = text.strip()
    kandidaten = [text]
    block = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if block:
        kandidaten.append(block.group(1))
    anfang, ende = text.find("{"), text.rfind("}")
    if 0 <= anfang < ende:
        kandidaten.append(text[anfang:ende + 1])
    for kandidat in kandidaten:
        try:
            wert = json.loads(kandidat)
        except ValueError:
            continue
        if isinstance(wert, dict):
            return wert
    return None


def ungefaehre_tokens(text: str) -> int:
    return max(1, len(text) // 4)  # grobe Faustregel, nur wo der Anbieter nichts meldet


@dataclass
class Rohantwort:
    text: str
    tokens_ein: int
    tokens_aus: int
    kosten: float | None = None  # vom Anbieter gemeldet (OpenRouter), sonst None


class OpenAIKompatibel:
    """Chat-Schnittstelle wie bei OpenAI – für OpenRouter, Ollama, LM Studio, llama.cpp."""

    def __init__(self, name: str, adresse: str, schluessel: str = "", zeitlimit: float = 60.0,
                 openrouter: bool = False, vorab_denken: bool = False) -> None:
        self.name = name
        self.adresse = adresse.rstrip("/")
        self.schluessel = schluessel
        self.zeitlimit = zeitlimit
        self.openrouter = openrouter
        # „Denkende“ Modelle (z. B. Qwen 3.7) überlegen sonst erst für sich – das kostet ein
        # Vielfaches und füllt bei knappem max_tokens die ganze Antwort (Inhalt bleibt leer).
        self.vorab_denken = vorab_denken

    def senden(self, modell: str, anfrage: Anfrage) -> Rohantwort:
        koerper: dict[str, Any] = {
            "model": modell,
            "messages": anfrage.nachrichten,
            "max_tokens": anfrage.max_tokens,
            "temperature": anfrage.temperatur,
        }
        if anfrage.json:
            koerper["response_format"] = {"type": "json_object"}
        if self.openrouter:
            koerper["usage"] = {"include": True}  # tatsächliche Kosten zurückmelden lassen
            if not self.vorab_denken:
                koerper["reasoning"] = {"enabled": False}
        kopf = {"Content-Type": "application/json", "User-Agent": f"project-eden/{__version__}"}
        if self.schluessel:
            kopf["Authorization"] = f"Bearer {self.schluessel}"
        if self.openrouter:
            kopf["X-Title"] = "PROJECT EDEN"
        auftrag = urllib.request.Request(f"{self.adresse}/chat/completions",
                                         data=json.dumps(koerper).encode(), headers=kopf,
                                         method="POST")
        try:
            with urllib.request.urlopen(auftrag, timeout=self.zeitlimit) as antwort:
                daten = json.loads(antwort.read())
        except urllib.error.HTTPError as fehler:
            inhalt = fehler.read().decode(errors="replace")[:300]
            besetzt = fehler.code == 503 and "besetzt" in inhalt
            raise AnbieterFehler(f"HTTP {fehler.code}: {inhalt}",
                                 wiederholbar=not besetzt and (fehler.code == 429 or fehler.code >= 500),
                                 limit=ist_limit(fehler.code, inhalt), besetzt=besetzt) from None
        except (urllib.error.URLError, TimeoutError, OSError) as fehler:
            raise AnbieterFehler(f"Keine Verbindung zu {self.adresse}: {fehler}",
                                 wiederholbar=True) from None
        if "error" in daten:
            raise AnbieterFehler(f"Anbieter meldet: {daten['error']}")
        try:
            text = daten["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError):
            raise AnbieterFehler(f"Unerwartete Antwort: {str(daten)[:300]}") from None
        nutzung = daten.get("usage") or {}
        return Rohantwort(
            text=text,
            tokens_ein=int(nutzung.get("prompt_tokens") or ungefaehre_tokens(json.dumps(anfrage.nachrichten))),
            tokens_aus=int(nutzung.get("completion_tokens") or ungefaehre_tokens(text)),
            kosten=float(nutzung["cost"]) if nutzung.get("cost") is not None else None,
        )


class ClaudeAbo:
    """Claude über das Claude-Abo: je Anfrage ein frischer `claude -p` ohne Werkzeuge.

    Gedacht für einzelne Bewohner, nicht für das ganze Dorf: Das Abo hat Nutzungsgrenzen, die
    auch für die eigene Arbeit mit Claude gelten. Deshalb höchstens `max_je_stunde` Anfragen in
    jeder gleitenden Stunde und immer nur eine zur Zeit – darüber hinaus lehnt der Anbieter ab,
    und der Bewohner handelt bis dahin nach Regeln. Kosten: 0 $ (läuft über das Abo).

    Anmeldung: `token` (aus `claude setup-token`, in config.local.toml) oder, ohne Token, die
    normale Claude-Code-Anmeldung des Benutzers. Mit Token läuft Claude Code mit eigenem
    Verzeichnis (`heim`), getrennt von einer interaktiven Anmeldung.
    """

    art = "claude-abo"

    def __init__(self, name: str, programm: str = "claude", token: str = "", max_je_stunde: int = 30,
                 zeitlimit: float = 120.0, heim: Path | None = None,
                 ausfuehren: Callable[..., subprocess.CompletedProcess[bytes]] | None = None,
                 uhr: Callable[[], float] = time.monotonic) -> None:
        self.name = name
        self.programm = programm
        self.token = token
        self.max_je_stunde = max_je_stunde
        self.zeitlimit = zeitlimit
        self.heim = heim
        self._ausfuehren = ausfuehren or subprocess.run
        self._uhr = uhr
        self._zeiten: deque[float] = deque()
        self._lock = threading.Lock()  # Zähler
        self._einzeln = threading.Lock()  # nur eine Anfrage zur Zeit

    def _platz(self) -> None:
        jetzt = self._uhr()
        with self._lock:
            while self._zeiten and jetzt - self._zeiten[0] >= 3600:
                self._zeiten.popleft()
            if len(self._zeiten) >= self.max_je_stunde:
                rest = int(3600 - (jetzt - self._zeiten[0])) // 60 + 1
                raise AnbieterFehler(f"Stundengrenze für {self.art} erreicht ({self.max_je_stunde} "
                                     f"Anfragen) – wieder frei in etwa {rest} min.", besetzt=self.art == "codex-abo")
            self._zeiten.append(jetzt)

    @staticmethod
    def _aufteilen(anfrage: Anfrage) -> tuple[str, str]:
        system = "\n\n".join(n["content"] for n in anfrage.nachrichten if n["role"] == "system")
        teile = []
        for n in anfrage.nachrichten:
            if n["role"] == "user":
                teile.append(n["content"])
            elif n["role"] == "assistant":
                teile.append(f"(Deine frühere Antwort: {n['content']})")
        text = "\n\n".join(teile)
        if anfrage.json:
            text += "\n\nAntworte ausschließlich mit einem einzigen JSON-Objekt, ohne weiteren Text."
        return system, text

    def _umgebung(self) -> dict[str, str]:
        umgebung = dict(os.environ)
        if self.token:
            umgebung["CLAUDE_CODE_OAUTH_TOKEN"] = self.token
            if self.heim is not None:
                self.heim.mkdir(parents=True, exist_ok=True)
                umgebung["HOME"] = str(self.heim)
        return umgebung

    def senden(self, modell: str, anfrage: Anfrage) -> Rohantwort:
        self._platz()
        system, text = self._aufteilen(anfrage)
        befehl = [self.programm, "-p", "--model", modell, "--output-format", "json",
                  "--system-prompt", system or "Du bist ein Bewohner eines Dorfes.",
                  "--tools", "", "--allowedTools", "", "--strict-mcp-config",
                  "--setting-sources", "", "--disable-slash-commands", "--no-session-persistence"]
        with self._einzeln:
            try:
                ergebnis = self._ausfuehren(befehl, input=text.encode(), capture_output=True,
                                            timeout=self.zeitlimit, env=self._umgebung(),
                                            cwd=str(self.heim or Path.home()))
            except FileNotFoundError:
                raise AnbieterFehler(f"Claude Code nicht gefunden ('{self.programm}').") from None
            except subprocess.TimeoutExpired:
                raise AnbieterFehler("Claude hat nicht rechtzeitig geantwortet.") from None
        try:
            daten = json.loads(ergebnis.stdout.decode("utf-8"))
        except ValueError:
            meldung = (ergebnis.stderr or ergebnis.stdout).decode("utf-8", "replace").strip()[:300]
            raise AnbieterFehler(f"Claude Code meldet: {meldung or 'keine Ausgabe'}") from None
        antwort = str(daten.get("result") or "").strip()
        if daten.get("is_error") or not antwort:
            if re.search(r"authenticat|oauth|expired|login|bearer", antwort, re.IGNORECASE):
                raise AnbieterFehler("Claude-Anmeldung fehlt oder ist abgelaufen – im Container "
                                     "`claude setup-token` und das Token als [anbieter.<name>] token "
                                     "in config.local.toml eintragen.", limit=True)
            raise AnbieterFehler(f"Claude-Fehler: {antwort[:300] or 'leere Antwort'}",
                                 limit=bool(re.search(r"usage limit|limit reached|credit balance",
                                                      antwort, re.IGNORECASE)))
        nutzung = daten.get("usage") or {}
        ein = int(nutzung.get("input_tokens") or 0) + int(nutzung.get("cache_read_input_tokens") or 0) \
            + int(nutzung.get("cache_creation_input_tokens") or 0)
        return Rohantwort(text=antwort, tokens_ein=ein or ungefaehre_tokens(system + text),
                          tokens_aus=int(nutzung.get("output_tokens") or ungefaehre_tokens(antwort)),
                          kosten=0.0)


class CodexAbo(ClaudeAbo):
    """Einzelne, sitzungslose Aufrufe mit eigener ChatGPT-Anmeldung und Stundengrenze."""

    art = "codex-abo"

    def senden(self, modell: str, anfrage: Anfrage) -> Rohantwort:
        if not self.heim or not (self.heim / "auth.json").is_file():
            raise AnbieterFehler("Codex benötigt eine ChatGPT-Anmeldung.", besetzt=True)
        system, text = self._aufteilen(anfrage)
        prompt = f"Übernimm diese Rolle in einer Dorfsimulation. Keine Werkzeuge.\n{system}\n\n{text}"
        umgebung = {"HOME": str(self.heim), "CODEX_HOME": str(self.heim),
                    "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"}
        befehl = [self.programm, "exec", "--ephemeral", "--skip-git-repo-check", "--ignore-user-config",
                  "--ignore-rules", "--sandbox", "read-only", "--disable", "shell_tool", "--disable",
                  "unified_exec", "--disable", "apps", "--disable", "multi_agent",
                  "-c", 'forced_login_method="chatgpt"', "-c", 'web_search="disabled"',
                  "-c", 'model_reasoning_effort="low"', "--json", "--model", modell, "-"]
        with self._einzeln:
            self._platz()
            try:
                ergebnis = self._ausfuehren(befehl, input=prompt.encode(), capture_output=True,
                                            timeout=self.zeitlimit, env=umgebung, cwd=str(self.heim))
                nachrichten = [json.loads(z) for z in ergebnis.stdout.splitlines() if z.strip()]
                antworten = [n["item"]["text"] for n in nachrichten if n.get("type") == "item.completed"
                             and n.get("item", {}).get("type") == "agent_message"]
                if ergebnis.returncode or not antworten or nachrichten[-1].get("type") != "turn.completed":
                    raise AnbieterFehler("Codex-Anfrage fehlgeschlagen. Anmeldung und Limit prüfen.", besetzt=True)
                nutzung = nachrichten[-1].get("usage") or {}
                antwort = antworten[-1]
                if anfrage.json and json_aus_text(antwort) is None:
                    # Nur ein überzähliges Komma mit optionalem einzelnen Anführungszeichen
                    # am Objektende tolerieren. Keine Werte ergänzen oder raten.
                    antwort = re.sub(r',\s*"?\s*}\s*$', '}', antwort)
                    if json_aus_text(antwort) is None:
                        raise AnbieterFehler("Codex lieferte kein gültiges JSON.", besetzt=True)
                return Rohantwort(antwort, int(nutzung.get("input_tokens", 0)),
                                  int(nutzung.get("output_tokens", 0)), kosten=0.0)
            except (OSError, subprocess.TimeoutExpired, ValueError, KeyError, TypeError, AttributeError):
                raise AnbieterFehler("Codex nicht erreichbar oder ungültige Ausgabe.", besetzt=True) from None


NICHT_ARBEIT = {"gehen", "aufsuchen", "umherstreifen", "ausruhen", "nichts", "bauen", "handwerk"}  # wie handlungen.ANDERES


def testantwort(anfrage: Anfrage) -> dict[str, Any]:
    """Feste, gültige Antworten je Zweck. Gespräche erkennt sie am verlangten Feld."""
    text = anfrage.nachrichten[-1]["content"] if anfrage.nachrichten else ""
    if anfrage.zweck == "tagesplan":
        # Eine der heute möglichen Arbeiten aus dem Angebot (je Bewohner verschieden) – damit die
        # Anzeige ohne Kosten etwas zu zeigen hat; geht keine, entscheidet das Dorf (tun None)
        angebot = re.search(r'"tun": "([^"]*)"', text)
        arbeiten = [t for t in (angebot.group(1).split("|") if angebot else []) if t not in NICHT_ARBEIT]
        tun = arbeiten[(anfrage.bewohner or 0) % len(arbeiten)] if arbeiten else None
        return {"gedanke": "Ein ruhiger Tag.", "vorhaben": f"Heute: {tun or 'mal sehen'}.", "tun": tun,
                "essen": "normal", "wen": None, "ziel": "Gut durch das Jahr kommen."}
    if anfrage.zweck == "erzaehlen":
        return {"titel": "Der Fuchs und der Mond", "erzaehlung": "Ein Fuchs wollte den Mond fangen. Er sprang "
                "jede Nacht höher. Am Ende fing er nur sein Spiegelbild im Fluss."}
    if anfrage.zweck == "fest":
        return {"sagen": "Auf eine gute Jahreszeit!", "tanzen_mit": None}
    if anfrage.zweck == "versammlung":
        if '"stimme"' in text:
            return {"stimme": "enthaltung"}
        return {"sagen": "Lasst uns reden.", "vorschlag": None, "aufheben": None}
    if anfrage.zweck == "tausch":
        return {"annehmen": True, "sagen": "Abgemacht."}
    if anfrage.zweck == "partnerschaft":
        return {"annehmen": True, "sagen": "Gern."}
    if anfrage.zweck == "anlass":
        return {"gedanke": "Das kam unerwartet.", "vorhaben": None, "tun": None}  # bleibt beim Plan
    if anfrage.zweck == "rueckblick":
        return {"rueckblick": "Ein gewöhnlicher Tag.", "wichtigkeit": 3, "neues_ziel": None,
                "meinungen": []}
    if '"sagen"' in text:
        return {"sagen": "Guten Tag! Wie läuft die Arbeit?"}
    if '"antwort"' in text:
        return {"antwort": "Gut, danke der Nachfrage.", "eindruck": "freundlich",
                "vertrauen": "gleich", "merken": "Grüßt freundlich."}
    if '"eindruck"' in text:
        return {"eindruck": "freundlich", "vertrauen": "gleich", "merken": ""}
    return {"gedanke": "Ein ruhiger Tag.", "zweck": anfrage.zweck}


@dataclass
class TestModell:
    """Antwortet ohne Netz und ohne Kosten – für automatische Tests und zum Ausprobieren.

    `antworten`: Funktion Anfrage → Text. Standard: feste Testsätze passend zum Zweck
    (Tagesplan, Gespräch, Rückblick) – so lässt sich auch die Anzeige ohne Kosten testen.
    """

    __test__ = False  # kein pytest-Testfall, trotz des Namens

    name: str = "test"
    antworten: Callable[[Anfrage], str] | None = None
    verzoegerung: float = 0.0
    aufrufe: list[Anfrage] = field(default_factory=list)

    def senden(self, modell: str, anfrage: Anfrage) -> Rohantwort:
        self.aufrufe.append(anfrage)
        if self.verzoegerung:
            time.sleep(self.verzoegerung)
        text = self.antworten(anfrage) if self.antworten else json.dumps(
            testantwort(anfrage), ensure_ascii=False)
        # Keine eigenen Kosten melden: Das Gateway rechnet mit dem Preis des Anbieters
        # (für "test" kostenlos; in Tests lässt sich so ein Festpreis simulieren).
        return Rohantwort(text=text, tokens_ein=ungefaehre_tokens(json.dumps(anfrage.nachrichten)),
                          tokens_aus=ungefaehre_tokens(text))
