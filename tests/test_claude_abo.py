"""Anbieter Claude-Abo: Aufruf von `claude -p`, Stundengrenze, Fehler – ohne echtes Claude Code."""

import json
import subprocess

import pytest

from eden.gateway.anbieter import AnbieterFehler, Anfrage, ClaudeAbo
from eden.gateway.gateway import Gateway


class Prozess:
    def __init__(self, antwort: dict | None = None, stderr: bytes = b"") -> None:
        self.antwort = antwort
        self.stderr = stderr
        self.aufrufe: list[tuple[list[str], bytes, dict]] = []

    def __call__(self, befehl, input, capture_output, timeout, env, cwd):
        self.aufrufe.append((befehl, input, env))
        stdout = json.dumps(self.antwort).encode() if self.antwort is not None else b""
        return subprocess.CompletedProcess(befehl, 0, stdout, self.stderr)


def anfrage(json_=True) -> Anfrage:
    return Anfrage(zweck="gespraech", bewohner=3, tick=7, json=json_, nachrichten=[
        {"role": "system", "content": "Du bist Berta."}, {"role": "user", "content": "Was sagst du?"}])


def test_aufruf_ohne_werkzeuge_mit_system_und_json_hinweis():
    p = Prozess({"result": '{"sagen": "Hallo"}', "usage": {"input_tokens": 12, "output_tokens": 5}})
    roh = ClaudeAbo("claude", ausfuehren=p).senden("haiku", anfrage())
    assert roh.text == '{"sagen": "Hallo"}' and roh.tokens_ein == 12 and roh.tokens_aus == 5
    assert roh.kosten == 0.0
    befehl, eingabe, _ = p.aufrufe[0]
    assert befehl[:4] == ["claude", "-p", "--model", "haiku"]
    assert befehl[befehl.index("--system-prompt") + 1] == "Du bist Berta."
    assert befehl[befehl.index("--tools") + 1] == ""
    assert b"Was sagst du?" in eingabe and b"JSON-Objekt" in eingabe


def test_token_mit_eigenem_heim(tmp_path):
    p = Prozess({"result": "ok"})
    ClaudeAbo("claude", token="geheim", heim=tmp_path / "heim", ausfuehren=p).senden("haiku", anfrage(False))
    umgebung = p.aufrufe[0][2]
    assert umgebung["CLAUDE_CODE_OAUTH_TOKEN"] == "geheim" and umgebung["HOME"] == str(tmp_path / "heim")


def test_stundengrenze():
    jetzt = [0.0]
    abo = ClaudeAbo("claude", max_je_stunde=2, ausfuehren=Prozess({"result": "ok"}), uhr=lambda: jetzt[0])
    abo.senden("haiku", anfrage(False))
    abo.senden("haiku", anfrage(False))
    with pytest.raises(AnbieterFehler, match="Stundengrenze") as fehler:
        abo.senden("haiku", anfrage(False))
    assert not fehler.value.wiederholbar
    jetzt[0] = 3600.0  # eine Stunde nach der ersten Anfrage ist wieder Platz
    abo.senden("haiku", anfrage(False))


def test_fehler_anmeldung_und_kaputte_ausgabe():
    abo = ClaudeAbo("claude", ausfuehren=Prozess({"result": "Invalid API key · Please run /login",
                                                   "is_error": True}))
    with pytest.raises(AnbieterFehler, match="Anmeldung"):
        abo.senden("haiku", anfrage())
    with pytest.raises(AnbieterFehler, match="Claude Code meldet: kaputt"):
        ClaudeAbo("claude", ausfuehren=Prozess(None, b"kaputt")).senden("haiku", anfrage())


def test_gateway_richtet_abo_ein_kostenlos(tmp_path):
    g = Gateway({"ki": {"standard": "regeln"},
                 "anbieter": {"claude": {"art": "claude-abo", "max_je_stunde": 5}}})
    try:
        assert isinstance(g.anbieter["claude"], ClaudeAbo) and g.anbieter["claude"].max_je_stunde == 5
        assert g.preis("claude", "haiku").kosten(1000, 1000) == 0.0
        assert g.vorbereiten({"claude:haiku"}) == {}
    finally:
        g.schliessen()
