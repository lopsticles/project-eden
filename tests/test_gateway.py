import json
import sqlite3
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from eden.config import DEFAULTS
from eden.gateway import gateway as gw
from eden.gateway.anbieter import Anfrage, TestModell, json_aus_text
from eden.gateway.gateway import Gateway, anfrage_lesen
from eden.gateway.preise import Preis, Preisliste
from eden.simulation.erschaffung import neue_welt
from eden.speicher import SCHEMA_VERSION, laden, speichern

# Für diese Tests: Standardmodell = Test-Modell (in der Grundeinstellung ist die KI aus)
MIT_TEST = {**DEFAULTS, "ki": {**DEFAULTS["ki"], "standard": "test"}}


def anfrage(**mehr) -> Anfrage:
    return Anfrage(zweck="test", nachrichten=[{"role": "user", "content": "Hallo"}], **mehr)


@pytest.fixture
def weltpfad(tmp_path: Path) -> Path:
    pfad = tmp_path / "welt.db"
    speichern(neue_welt(DEFAULTS["welt"]), pfad)
    return pfad


class FestePreise(Preisliste):
    def __init__(self, preise: dict[str, Preis]) -> None:
        super().__init__(None)
        self._preise = preise


# --- JSON aus Antworten --------------------------------------------------------------------


@pytest.mark.parametrize("text", [
    '{"a": 1}',
    '```json\n{"a": 1}\n```',
    'Hier ist mein Plan: {"a": 1} – gut so?',
])
def test_json_aus_text(text):
    assert json_aus_text(text) == {"a": 1}


@pytest.mark.parametrize("text", ["", "kein json", "[1, 2]", "{kaputt"])
def test_json_aus_text_ungueltig(text):
    assert json_aus_text(text) is None


# --- Test-Modell, Protokoll ----------------------------------------------------------------


def test_testmodell_ohne_kosten_mit_protokoll(weltpfad):
    g = Gateway(MIT_TEST, protokoll=weltpfad)
    try:
        a = g.fragen(anfrage(bewohner=3, tick=17))
    finally:
        g.schliessen()
    assert a.erfolg and a.daten["zweck"] == "test" and a.kosten == 0
    with sqlite3.connect(weltpfad) as db:
        zeile = db.execute("SELECT tick, bewohner, zweck, modell, erfolg, anfrage, antwort "
                           "FROM ki_anfragen").fetchone()
    assert zeile[:5] == (17, 3, "test", "test", 1)
    assert anfrage_lesen(zeile[5]) == [{"role": "user", "content": "Hallo"}]
    assert json.loads(zeile[6])["gedanke"]


def test_ungueltiges_json_ist_fehler():
    g = Gateway(MIT_TEST, anbieter={"test": TestModell(antworten=lambda a: "nur Text")})
    a = g.fragen(anfrage())
    g.schliessen()
    assert not a.erfolg and "JSON" in a.fehler and a.text == "nur Text"


def test_unbekannter_anbieter():
    g = Gateway(MIT_TEST)
    a = g.fragen(anfrage(), modell="gibtsnicht:x")
    g.schliessen()
    assert not a.erfolg and "Unbekannter Anbieter" in a.fehler


def test_parallel_einreichen():
    modell = TestModell(verzoegerung=0.2)
    g = Gateway(MIT_TEST, anbieter={"test": modell})
    zukuenfte = [g.einreichen(anfrage(bewohner=i)) for i in range(8)]
    antworten = [z.result(timeout=5) for z in zukuenfte]
    g.schliessen()
    assert all(a.erfolg for a in antworten) and len(modell.aufrufe) == 8


# --- Budget --------------------------------------------------------------------------------


def teure_welt(budget: float) -> dict:
    # 1 $ je 1000 Tokens: eine kleine Anfrage kostet ~0,4 $ im ungünstigsten Fall
    return {**DEFAULTS, "ki": {**DEFAULTS["ki"], "standard": "teuer", "budget_usd": budget},
            "anbieter": {"teuer": {"art": "test", "preis_ein": 1000, "preis_aus": 1000}}}


def test_budget_wird_eingehalten(weltpfad):
    g = Gateway(teure_welt(budget=1.0), protokoll=weltpfad)
    antworten = [g.fragen(anfrage(max_tokens=200)) for _ in range(100)]
    g.schliessen()
    erfolgreich = [a for a in antworten if a.erfolg]
    assert 10 <= len(erfolgreich) < 100
    assert "Budget erschöpft" in antworten[-1].fehler
    assert sum(a.kosten for a in antworten) <= 1.0
    # Ausgaben überdauern einen Neustart (aus dem Protokoll)
    g2 = Gateway(teure_welt(budget=1.0), protokoll=weltpfad)
    assert g2.ausgegeben == pytest.approx(sum(a.kosten for a in erfolgreich))
    g2.schliessen()


def test_monatslimit_und_neuer_monat(weltpfad):
    from datetime import UTC, datetime

    config = teure_welt(budget=100.0)
    config["ki"]["budget_monat_usd"] = 1.0
    g = Gateway(config, protokoll=weltpfad)
    antworten = [g.fragen(anfrage(max_tokens=200)) for _ in range(60)]
    assert "Monatslimit erreicht" in antworten[-1].fehler
    im_monat = sum(a.kosten for a in antworten)
    assert 0 < im_monat <= 1.0 and g.status()["ausgegeben_monat"] == pytest.approx(im_monat)
    g2 = Gateway(config, protokoll=weltpfad)  # Neustart im selben Monat: weiß, was schon ausgegeben ist
    assert not g2.fragen(anfrage(max_tokens=200)).erfolg
    g2.uhrzeit = lambda: datetime(2099, 1, 1, tzinfo=UTC)  # neuer Monat: wieder Geld
    assert g2.fragen(anfrage(max_tokens=200)).erfolg and g2.status()["monat"] == "2099-01"
    g.schliessen()
    g2.schliessen()
    assert Gateway(MIT_TEST).budget_monat is None  # Standard: kein Monatslimit


def test_budget_auch_bei_gleichzeitigen_anfragen():
    g = Gateway(teure_welt(budget=1.0),
                anbieter={"teuer": TestModell(verzoegerung=0.1)})
    g._festpreise["teuer"] = Preis(1e-3, 1e-3)
    zukuenfte = [g.einreichen(anfrage(max_tokens=200)) for _ in range(20)]
    antworten = [z.result(timeout=10) for z in zukuenfte]
    g.schliessen()
    assert sum(a.kosten for a in antworten) <= 1.0  # trotz 8 gleichzeitiger Anfragen


def test_unbekannter_preis_wird_nicht_gefragt():
    g = Gateway(MIT_TEST, preise=FestePreise({}))
    a = g.fragen(anfrage(), modell="openrouter:gibts/nicht")
    g.schliessen()
    assert not a.erfolg and "Preis" in a.fehler


# --- OpenAI-kompatible Schnittstelle (gegen einen Schein-Server) ---------------------------


class ScheinServer:
    """Kleiner HTTP-Server, der sich wie OpenRouter/Ollama verhält."""

    def __init__(self, antworten: list[tuple[int, dict]]):
        self.antworten = antworten
        self.anfragen: list[dict] = []
        schein = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                laenge = int(self.headers["Content-Length"])
                schein.anfragen.append({"pfad": self.path, "kopf": dict(self.headers),
                                        "koerper": json.loads(self.rfile.read(laenge))})
                code, daten = schein.antworten.pop(0)
                inhalt = json.dumps(daten).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(inhalt)))
                self.end_headers()
                self.wfile.write(inhalt)

            def log_message(self, *args):
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.adresse = f"http://127.0.0.1:{self.server.server_port}/v1"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def schliessen(self):
        self.server.shutdown()


def erfolg(text='{"gedanke": "Holz holen"}', kosten=None):
    nutzung = {"prompt_tokens": 120, "completion_tokens": 30}
    if kosten is not None:
        nutzung["cost"] = kosten
    return 200, {"choices": [{"message": {"content": text}}], "usage": nutzung}


def welt_mit(adresse: str, art: str) -> dict:
    return {**DEFAULTS, "anbieter": {"or": {"art": art, "adresse": adresse, "schluessel": "geheim"}}}


def test_openrouter_anfrage_und_kosten():
    schein = ScheinServer([erfolg(kosten=0.000123)])
    g = Gateway(welt_mit(schein.adresse, "openrouter"),
                preise=FestePreise({"qwen/qwen3.7-flash": Preis(3e-8, 1.3e-7)}))
    a = g.fragen(anfrage(), modell="or:qwen/qwen3.7-flash")
    g.schliessen(); schein.schliessen()
    assert a.erfolg and a.daten == {"gedanke": "Holz holen"}
    assert (a.tokens_ein, a.tokens_aus) == (120, 30)
    assert a.kosten == 0.000123  # vom Anbieter gemeldet hat Vorrang
    gesendet = schein.anfragen[0]
    assert gesendet["pfad"] == "/v1/chat/completions"
    assert gesendet["kopf"]["Authorization"] == "Bearer geheim"
    assert gesendet["koerper"]["model"] == "qwen/qwen3.7-flash"
    assert gesendet["koerper"]["response_format"] == {"type": "json_object"}
    assert gesendet["koerper"]["usage"] == {"include": True}
    assert gesendet["koerper"]["reasoning"] == {"enabled": False}  # kein teures Vorab-Denken


def test_ollama_ohne_kosten_und_ohne_openrouter_felder():
    schein = ScheinServer([erfolg()])
    g = Gateway(welt_mit(schein.adresse, "ollama"))
    a = g.fragen(anfrage(), modell="or:qwen3:8b")
    g.schliessen(); schein.schliessen()
    assert a.erfolg and a.kosten == 0
    assert "usage" not in schein.anfragen[0]["koerper"]


def test_wiederholung_bei_ueberlastung(monkeypatch):
    monkeypatch.setattr(gw, "WIEDERHOLUNGEN", (0.01, 0.01))
    schein = ScheinServer([(429, {"error": "zu viele"}), (503, {"error": "später"}), erfolg()])
    g = Gateway(welt_mit(schein.adresse, "ollama"))
    a = g.fragen(anfrage(), modell="or:x")
    g.schliessen(); schein.schliessen()
    assert a.erfolg and len(schein.anfragen) == 3


def test_kein_erneuter_versuch_bei_falschem_schluessel(monkeypatch):
    monkeypatch.setattr(gw, "WIEDERHOLUNGEN", (0.01, 0.01))
    schein = ScheinServer([(401, {"error": "falscher Schlüssel"})])
    g = Gateway(welt_mit(schein.adresse, "ollama"))
    a = g.fragen(anfrage(), modell="or:x")
    g.schliessen(); schein.schliessen()
    assert not a.erfolg and "401" in a.fehler and len(schein.anfragen) == 1


def test_nicht_erreichbar(monkeypatch):
    monkeypatch.setattr(gw, "WIEDERHOLUNGEN", (0.01, 0.01))
    g = Gateway(welt_mit("http://127.0.0.1:9/v1", "ollama"))
    a = g.fragen(anfrage(), modell="or:x")
    g.schliessen()
    assert not a.erfolg and "Keine Verbindung" in a.fehler


# --- Lokales Modell mit Ausweichmodell (Vermittler vor geteilter Grafikkarte) ---------------


def welt_mit_ausweich(lokal: str, ausweich: str) -> dict:
    return {**DEFAULTS, "anbieter": {
        "lokal": {"art": "ollama", "adresse": lokal, "ausweich": "or:qwen/qwen3.7-flash",
                  "zeitlimit_s": 5},
        "or": {"art": "openrouter", "adresse": ausweich, "schluessel": "geheim"}}}


def test_lokal_besetzt_weicht_sofort_aus_und_protokolliert_einmal(weltpfad, monkeypatch):
    monkeypatch.setattr(gw, "WIEDERHOLUNGEN", (0.01, 0.01))
    lokal = ScheinServer([(503, {"error": "besetzt: nexus-vorrang"})])
    fern = ScheinServer([erfolg(kosten=0.0002)])
    g = Gateway(welt_mit_ausweich(lokal.adresse, fern.adresse), protokoll=weltpfad,
                preise=FestePreise({"qwen/qwen3.7-flash": Preis(3e-8, 1.3e-7)}))
    a = g.fragen(anfrage(tick=5), modell="lokal:qwen4")
    g.schliessen(); lokal.schliessen(); fern.schliessen()
    assert a.erfolg and a.modell == "or:qwen/qwen3.7-flash" and a.kosten == 0.0002
    assert len(lokal.anfragen) == 1 and len(fern.anfragen) == 1  # besetzt: kein zweiter Versuch
    assert g.stopp_grund is None
    with sqlite3.connect(weltpfad) as db:
        assert db.execute("SELECT modell FROM ki_anfragen").fetchall() == [("or:qwen/qwen3.7-flash",)]


def test_lokal_frei_kostet_nichts():
    lokal = ScheinServer([erfolg()])
    g = Gateway(welt_mit_ausweich(lokal.adresse, "http://127.0.0.1:9/v1"))
    a = g.fragen(anfrage(), modell="lokal:qwen4")
    g.schliessen(); lokal.schliessen()
    assert a.erfolg and a.modell == "lokal:qwen4" and a.kosten == 0
    assert g.anbieter["lokal"].zeitlimit == 5


def test_lokal_nicht_erreichbar_weicht_nach_wiederholungen_aus(monkeypatch):
    monkeypatch.setattr(gw, "WIEDERHOLUNGEN", (0.01, 0.01))
    fern = ScheinServer([erfolg()])
    g = Gateway(welt_mit_ausweich("http://127.0.0.1:9/v1", fern.adresse),
                preise=FestePreise({"qwen/qwen3.7-flash": Preis(3e-8, 1.3e-7)}))
    a = g.fragen(anfrage(), modell="lokal:qwen4")
    g.schliessen(); fern.schliessen()
    assert a.erfolg and a.modell == "or:qwen/qwen3.7-flash"


def test_besetzt_ohne_ausweich_ist_fehler_ohne_wiederholung(monkeypatch):
    monkeypatch.setattr(gw, "WIEDERHOLUNGEN", (0.01, 0.01))
    schein = ScheinServer([(503, {"error": "besetzt: voll"})])
    g = Gateway(welt_mit(schein.adresse, "ollama"))
    a = g.fragen(anfrage(), modell="or:x")
    g.schliessen(); schein.schliessen()
    assert not a.erfolg and "besetzt" in a.fehler and len(schein.anfragen) == 1


# --- Rückfallmodell für alle (Phase 10.1) ----------------------------------------------------


def welt_mit_rueckfall(haupt: str, rueckfall: str, art: str = "openrouter") -> dict:
    return {**DEFAULTS, "ki": {**DEFAULTS["ki"], "rueckfall": "lokal:klein"},
            "anbieter": {"or": {"art": art, "adresse": haupt, "schluessel": "geheim"},
                         "lokal": {"art": "ollama", "adresse": rueckfall}}}


def test_rueckfall_bei_limit_haelt_die_welt_nicht_an(monkeypatch):
    monkeypatch.setattr(gw, "WIEDERHOLUNGEN", (0.01, 0.01))
    fern = ScheinServer([(403, {"error": {"message": "Key limit exceeded (total limit)"}})])
    lokal = ScheinServer([erfolg()])
    g = Gateway(welt_mit_rueckfall(fern.adresse, lokal.adresse),
                preise=FestePreise({"qwen/qwen3.7-flash": Preis(3e-8, 1.3e-7)}))
    a = g.fragen(anfrage(), modell="or:qwen/qwen3.7-flash")
    g.schliessen(); fern.schliessen(); lokal.schliessen()
    assert a.erfolg and a.modell == "lokal:klein" and g.stopp_grund is None
    assert g.status()["rueckfall"] == "lokal:klein" and g.status()["rueckfaelle"] == 1


def test_rueckfall_nicht_erreichbar_und_kein_zweiter_rueckfall(monkeypatch):
    monkeypatch.setattr(gw, "WIEDERHOLUNGEN", (0.01, 0.01))
    g = Gateway(welt_mit_rueckfall("http://127.0.0.1:9/v1", "http://127.0.0.1:9/v1"),
                preise=FestePreise({"qwen/qwen3.7-flash": Preis(3e-8, 1.3e-7)}))
    a = g.fragen(anfrage(), modell="or:qwen/qwen3.7-flash")
    g.schliessen()
    assert not a.erfolg and a.modell == "lokal:klein" and g.status()["rueckfaelle"] == 1


def test_rueckfall_bei_falschem_schluessel_und_nicht_auf_sich_selbst(monkeypatch):
    monkeypatch.setattr(gw, "WIEDERHOLUNGEN", (0.01, 0.01))
    fern = ScheinServer([(401, {"error": "falscher Schlüssel"})])
    lokal = ScheinServer([erfolg(), (503, {"error": "besetzt"})])
    g = Gateway(welt_mit_rueckfall(fern.adresse, lokal.adresse),
                preise=FestePreise({"qwen/qwen3.7-flash": Preis(3e-8, 1.3e-7)}))
    a = g.fragen(anfrage(), modell="or:qwen/qwen3.7-flash")
    assert a.erfolg and a.modell == "lokal:klein" and g.stopp_grund is None and len(fern.anfragen) == 1
    b = g.fragen(anfrage(), modell="lokal:klein")  # das Rückfallmodell selbst: kein weiterer Rückfall
    g.schliessen(); fern.schliessen(); lokal.schliessen()
    assert not b.erfolg and g.status()["rueckfaelle"] == 1


def test_ausweich_beim_anbieter_hat_vorrang(monkeypatch):
    monkeypatch.setattr(gw, "WIEDERHOLUNGEN", (0.01, 0.01))
    lokal = ScheinServer([(503, {"error": "besetzt"})])
    fern = ScheinServer([erfolg()])
    config = welt_mit_ausweich(lokal.adresse, fern.adresse)
    config["ki"] = {**DEFAULTS["ki"], "rueckfall": "test"}
    g = Gateway(config, preise=FestePreise({"qwen/qwen3.7-flash": Preis(3e-8, 1.3e-7)}))
    a = g.fragen(anfrage(), modell="lokal:qwen4")
    g.schliessen(); lokal.schliessen(); fern.schliessen()
    assert a.erfolg and a.modell == "or:qwen/qwen3.7-flash"


# --- Datenbank: ältere Welten werden aktualisiert --------------------------------------------


def test_welt_mit_schema_8_bekommt_spalte_plan(weltpfad):
    with sqlite3.connect(weltpfad) as db:  # Schema 8 kannte die Spalte plan noch nicht
        db.execute("ALTER TABLE bewohner DROP COLUMN plan")
        db.execute("UPDATE meta SET wert = '8' WHERE schluessel = 'schema'")
    assert laden(weltpfad).bewohner[1].plan == {}
    assert laden(weltpfad).bewohner[1].plan == {}  # zweites Laden: nichts mehr zu tun


def test_aeltere_welt_wird_aktualisiert(weltpfad):
    with sqlite3.connect(weltpfad) as db:  # so sah eine Welt mit Schema 6 aus
        db.execute("DROP TABLE ki_anfragen")
        db.execute("UPDATE meta SET wert = '6' WHERE schluessel = 'schema'")
    welt = laden(weltpfad)
    assert welt.tick == 0
    with sqlite3.connect(weltpfad) as db:
        assert db.execute("SELECT wert FROM meta").fetchone()[0] == str(SCHEMA_VERSION)
        assert db.execute("SELECT COUNT(*) FROM ki_anfragen").fetchone()[0] == 0


# --- Anhalten bei Limit --------------------------------------------------------------------


def test_budget_erschoepft_setzt_stopp_grund(weltpfad):
    g = Gateway(teure_welt(budget=1.0), protokoll=weltpfad)
    while g.fragen(anfrage(max_tokens=200)).erfolg:
        assert g.stopp_grund is None
    g.schliessen()
    assert "Budget erschöpft" in g.stopp_grund
    g.stopp_quittieren()
    assert g.stopp_grund is None


def test_ohne_bei_limit_anhalten_kein_stopp(weltpfad):
    config = teure_welt(budget=0.1)
    config["ki"]["bei_limit_anhalten"] = False
    g = Gateway(config, protokoll=weltpfad)
    assert not g.fragen(anfrage(max_tokens=200)).erfolg
    g.schliessen()
    assert g.stopp_grund is None


@pytest.mark.parametrize("code, inhalt, limit", [
    (403, {"error": {"message": "Key limit exceeded (total limit)"}}, True),
    (402, {"error": {"message": "Insufficient credits"}}, True),
    (401, {"error": "falscher Schlüssel"}, True),
    (403, {"error": {"message": "Model not allowed"}}, False),
    (400, {"error": "kaputte Anfrage"}, False),
])
def test_anbieter_limit_setzt_stopp_grund(code, inhalt, limit):
    schein = ScheinServer([(code, inhalt)])
    g = Gateway(welt_mit(schein.adresse, "openrouter"),
                preise=FestePreise({"x": Preis(1e-8, 1e-8)}))
    a = g.fragen(anfrage(), modell="or:x")
    g.schliessen(); schein.schliessen()
    assert not a.erfolg
    assert (g.stopp_grund is not None) == limit
    if limit:
        assert g.stopp_grund.startswith("or: HTTP")


def test_ueberlastung_haelt_nicht_an(monkeypatch):
    monkeypatch.setattr(gw, "WIEDERHOLUNGEN", (0.01, 0.01))
    schein = ScheinServer([(429, {"error": "rate limit"})] * 3)
    g = Gateway(welt_mit(schein.adresse, "ollama"))
    a = g.fragen(anfrage(), modell="or:x")
    g.schliessen(); schein.schliessen()
    assert not a.erfolg and g.stopp_grund is None
