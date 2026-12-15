"""Phase 6.4: Ansehen und Beobachtung – nur Messung."""

from pathlib import Path

from fastapi.testclient import TestClient

from eden.config import DEFAULTS
from eden.server.app import erstelle_app
from eden.server.laufzeit import Laufzeit
from eden.simulation import gesellschaft
from eden.simulation.erschaffung import neue_welt
from eden.simulation.messwerte import messen
from eden.speicher import speichern

A, B, C, D = 1, 2, 3, 4


def welt():
    w = neue_welt(DEFAULTS["welt"])

    def mag(von, zu, z, v=0.0):
        w.bewohner[von].beziehungen[str(zu)] = {"zuneigung": z, "vertrauen": v, "notiz": "", "gespraeche": 1}
    mag(A, B, 0.5, 0.4)
    mag(B, A, 0.3)
    mag(B, C, 0.4)
    mag(C, B, 0.6)
    mag(D, A, -0.8, -0.6)
    mag(C, A, 0.1)  # zu schwach für eine Gruppe
    w.bewohner[A].habe = {"nahrung": 10.0, "holz": 4.0}
    w.regeln = [{"id": 1, "text": "Teilen.", "von": A, "tick": 0, "aufgehoben": None},
                {"id": 2, "text": "Alt.", "von": B, "tick": 0, "aufgehoben": 5}]
    return w


def test_ansehen_gruppen_ungleichheit():
    w = welt()
    a = gesellschaft.ansehen(w)
    assert a[A] == {"zuneigung": round((0.3 - 0.8 + 0.1) / 3, 3), "vertrauen": round(-0.6 / 3, 3), "kennen": 3}
    assert a[20] == {"zuneigung": 0.0, "vertrauen": 0.0, "kennen": 0}
    assert gesellschaft.gruppen(w) == [[A, B, C]]  # A–B und B–C gegenseitig, C–A nicht nötig
    assert gesellschaft.habe_wert(w.bewohner[A]) == 11.0
    assert gesellschaft.gini([0, 0, 0]) == 0.0 and gesellschaft.gini([5, 5]) == 0.0
    assert gesellschaft.gini([0] * 19 + [11]) == 0.95
    k = messen(w)
    assert k["regeln"] == 1 and k["gruppen"] == 1 and k["habe_nahrung"] == 10 and k["habe_holz"] == 4
    assert k["zuneigung"] == round((0.5 + 0.3 + 0.4 + 0.6 - 0.8 + 0.1) / 6, 3)
    assert k["ungleichheit"] == 0.95


def test_api_gesellschaft(tmp_path: Path):
    speichern(welt(), tmp_path / "w.db")
    with TestClient(erstelle_app(Laufzeit(tmp_path / "w.db", pausiert=True))) as c:
        g = c.get("/api/gesellschaft").json()
        live = c.get("/api/bewohner").json()
        html = c.get("/2d").text
    assert g["gruppen"] == [[A, B, C]] and g["regeln"] == 1 and g["ungleichheit"] == 0.95
    erster = g["bewohner"][0]
    assert erster["id"] == B and erster["gruppe"] == 1  # B ist am beliebtesten (0,5 und 0,6)
    a = next(b for b in g["bewohner"] if b["id"] == A)
    assert a["habe"] == {"nahrung": 10.0, "holz": 4.0} and a["habe_wert"] == 11.0 and a["kennen"] == 3
    assert {"von": D, "zu": A, "zuneigung": -0.8, "vertrauen": -0.6} in g["netz"] and len(g["netz"]) == 6
    assert g["lager"]["nahrung"] > 0
    assert "handlung" in live[0] and live[0]["handlung"] is None
    assert 'id="reiter-gesellschaft"' in html
