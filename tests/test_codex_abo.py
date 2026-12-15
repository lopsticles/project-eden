import json
import subprocess

import pytest

from eden.gateway.anbieter import AnbieterFehler, Anfrage, CodexAbo


def test_codex_nur_chatgpt(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test")

    def aufruf(cmd, **kwargs):
        assert 'forced_login_method="chatgpt"' in cmd and "--ephemeral" in cmd
        assert "OPENAI_API_KEY" not in kwargs["env"]
        assert kwargs["env"]["CODEX_HOME"] == str(tmp_path)
        assert "Dorf" in kwargs["input"].decode()
        return subprocess.CompletedProcess(cmd, 0, (
            b'{"type":"item.completed","item":{"type":"agent_message","text":"{}"}}\n'
            b'{"type":"turn.completed","usage":{"input_tokens":100,"output_tokens":2}}\n'))

    abo = CodexAbo("codex", heim=tmp_path, max_je_stunde=1, ausfuehren=aufruf)
    frage = Anfrage("test", [{"role": "user", "content": "Dorf"}])
    with pytest.raises(AnbieterFehler, match="Anmeldung"):
        abo.senden("gpt-6-luna", frage)
    (tmp_path / "auth.json").touch()
    antwort = abo.senden("gpt-6-luna", frage)
    assert (antwort.text, antwort.tokens_ein, antwort.tokens_aus, antwort.kosten) == ("{}", 100, 2, 0)
    with pytest.raises(AnbieterFehler, match="Stundengrenze"):
        abo.senden("gpt-6-luna", frage)


def test_codex_objektende(tmp_path):
    (tmp_path / "auth.json").touch()
    texte = iter(['{"tun":"steine","}', '{"tun":"steine","wo":}', '{"tun":"gehen","wo":",}"}'])

    def aufruf(cmd, **kwargs):
        item = {"type": "agent_message", "text": next(texte)}
        daten = json.dumps({"type": "item.completed", "item": item}) + '\n{"type":"turn.completed"}'
        return subprocess.CompletedProcess(cmd, 0, daten.encode())

    abo = CodexAbo("codex", heim=tmp_path, ausfuehren=aufruf)
    frage = Anfrage("tagesplan", [])
    assert json.loads(abo.senden("gpt-6-luna", frage).text) == {"tun": "steine"}
    with pytest.raises(AnbieterFehler, match="JSON"):
        abo.senden("gpt-6-luna", frage)
    assert json.loads(abo.senden("gpt-6-luna", frage).text)["wo"] == ",}"
