"""Phase 8.3 und 8.4: Kinder und Aufwachsen."""

import random
from pathlib import Path

import pytest

from eden.config import DEFAULTS
from eden.gateway.gateway import Gateway
from eden.simulation import beduerfnisse, denken, handlungen, kalender, kinder
from eden.simulation.erschaffung import neue_welt
from eden.simulation.gespraeche import person
from eden.simulation.handeln import system_handeln
from eden.speicher import laden, speichern

BERTA, ALRIK, CEDRIC = 6, 17, 1  # Berta (w), Alrik (m), Cedric (m)


def welt():
    return neue_welt(DEFAULTS["welt"])


def jahre(w, n):
    """Geburtstick für jemanden, der jetzt n Lebensjahre alt ist."""
    return w.tick - n * kalender.ticks_pro_lebensjahr(w.ticks_pro_tag, w.lebensjahre)


def paar(w, wunsch=(True, True)):
    berta, alrik = w.bewohner[BERTA], w.bewohner[ALRIK]
    berta.geburtstick, alrik.geburtstick = jahre(w, 25), jahre(w, 28)
    berta.familie["partner"], alrik.familie["partner"] = [ALRIK], [BERTA]
    berta.familie["kinderwunsch"], alrik.familie["kinderwunsch"] = wunsch
    return berta, alrik


def tage(w, n, zufall=None):
    zufall = zufall or random.Random(1)
    for _ in range(n):
        w.tick += w.ticks_pro_tag
        kinder.system_kinder(w, zufall)


def test_nur_mit_partner_anderen_geschlechts_und_passendem_alter():
    w = welt()
    berta, alrik = w.bewohner[BERTA], w.bewohner[ALRIK]
    berta.geburtstick, alrik.geburtstick = jahre(w, 25), jahre(w, 28)
    assert kinder.kind_partner(w, berta) == []  # keine Partnerschaft
    paar(w)
    assert kinder.kind_partner(w, berta) == [alrik] and kinder.kind_partner(w, alrik) == [berta]
    berta.geburtstick = jahre(w, 50)
    assert kinder.kind_partner(w, berta) == []
    cedric = w.bewohner[CEDRIC]
    alrik.familie["partner"], cedric.familie["partner"] = [BERTA, CEDRIC], [ALRIK]
    assert kinder.kind_partner(w, cedric) == []  # zwei Männer: kein Kind, Partnerschaft schon


def test_angebot_und_wunsch_im_tagesplan():
    w = welt()
    berta, _ = paar(w, wunsch=(False, False))
    nutzer = denken.tagesplan_anfrage(w, berta).nachrichten[1]["content"]
    assert "Kinderwunsch" in nutzer and "Bisher wünschst du dir kein Kind" in nutzer and '"kind"' in nutzer
    denken.plan_pruefen(w, berta, {"tun": "nichts", "kind": "ja"}, 0)
    assert berta.familie["kinderwunsch"] is True
    denken.plan_pruefen(w, berta, {"tun": "nichts", "kind": None}, 0)
    assert berta.familie["kinderwunsch"] is True  # null = bleibt
    cedric = w.bewohner[CEDRIC]
    assert "Kinderwunsch" not in denken.tagesplan_anfrage(w, cedric).nachrichten[1]["content"]
    denken.plan_pruefen(w, cedric, {"tun": "nichts", "kind": True}, 0)
    assert "kinderwunsch" not in cedric.familie  # war nicht angeboten


def test_kind_nur_wenn_beide_wollen(monkeypatch):
    monkeypatch.setattr(kinder, "CHANCE_JE_MONAT", 1.0)
    for wunsch in ((True, False), (False, True), (False, False)):
        w = welt()
        berta, _ = paar(w, wunsch)
        tage(w, 60)
        assert "schwanger" not in berta.familie
    w = welt()
    berta, alrik = paar(w)
    tage(w, 1)
    assert berta.familie["schwanger"] == {"vater": ALRIK, "seit": w.tick}
    e = [e for e in w.neue_ereignisse if e.art == "schwanger"][-1]
    assert e.beteiligte == (BERTA, ALRIK)
    assert "Du bist schwanger" in kinder.familie_text(w, berta) and "ist schwanger von dir" in kinder.familie_text(w, alrik)


def test_zufall_entscheidet():
    gezeugt = []
    for seed in range(40):
        w = welt()
        berta, _ = paar(w)
        tage(w, 8, random.Random(seed))  # 8 Tage ≈ ein Lebensmonat bei 4 Lebensjahren je Jahr
        gezeugt.append("schwanger" in berta.familie)
    assert 0 < sum(gezeugt) < 40


def test_geburt_name_eltern_erbe_und_pause(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(kinder, "CHANCE_JE_MONAT", 1.0)
    w = welt()
    berta, alrik = paar(w)
    tage(w, 1)
    kinder.wunsch_uebernehmen(w, alrik, {"kindname": {"w": "Klara", "m": "Jakob"}})
    kinder.wunsch_uebernehmen(w, berta, {"kindname": {"w": "Mia", "m": "kein name!"}})
    assert berta.familie["kindname"] == {"w": "Mia"}  # ungültiger Name fällt weg
    vorher = set(w.bewohner)
    tage(w, kinder.SCHWANGER_TAGE // w.lebensjahre + 1)
    (kid_id,) = set(w.bewohner) - vorher
    kind = w.bewohner[kid_id]
    assert kind.eltern == (BERTA, ALRIK) and kind.geburtstick <= w.tick and kind.lebendig
    assert kind.name == ("Mia" if kind.geschlecht == "w" else "Jakob")  # Mutter zuerst, sonst Vater
    assert all(0 <= v <= 1 for v in kind.persoenlichkeit.values()) and 0.8 <= kind.konstitution <= 1.2
    assert "schwanger" not in berta.familie and "kindname" not in berta.familie
    e = [e for e in w.neue_ereignisse if e.art == "geburt"][-1]
    assert kind.name in e.text and e.beteiligte == (kid_id, BERTA, ALRIK)
    assert any(m.art == "geburt" for m in w.bewohner[CEDRIC].gedaechtnis)  # das ganze Dorf erfährt es
    assert f"{kind.name} (0 Jahre)" in kinder.familie_text(w, berta)
    assert "Deine Eltern: Berta und Alrik." in kinder.familie_text(w, kind)
    tage(w, kinder.PAUSE_TAGE // w.lebensjahre - 2)
    assert "schwanger" not in berta.familie  # Pause nach der Geburt
    tage(w, 3)
    assert "schwanger" in berta.familie
    speichern(w, tmp_path / "w.db")
    geladen = laden(tmp_path / "w.db")
    assert geladen.bewohner[kid_id] == kind and geladen.bewohner[BERTA].familie == berta.familie


def neugeborenes(w, alter_jahre=1):
    berta, _ = paar(w)
    kind = kinder.geburt(w, _schwanger(berta), random.Random(3))
    kind.geburtstick = jahre(w, alter_jahre)
    return berta, kind


def _schwanger(frau):
    frau.familie["schwanger"] = {"vater": ALRIK, "seit": 0}
    return frau


def test_kleinkind_bleibt_bei_der_mutter_und_wird_versorgt():
    w = welt()
    berta, kind = neugeborenes(w)
    w.tick = 10  # 10 Uhr
    berta.x, berta.y, berta.habe = 30.5, 30.5, {"nahrung": 2.0}
    kind.beduerfnisse.update(saettigung=20.0, durst=10.0)
    system_handeln(w, random.Random(0))
    assert (kind.x, kind.y) == (berta.x, berta.y) and kind.taetigkeit == "spielen"
    assert kind.beduerfnisse["durst"] == 100.0 and kind.beduerfnisse["saettigung"] == 60.0
    assert berta.habe["nahrung"] == 1.0  # aus der Habe der Mutter
    lager = next(o for o in w.orte.values() if o.art == "lager")
    vorher = lager.vorrat["nahrung"]
    berta.habe = {}
    kind.beduerfnisse["saettigung"] = 10.0
    system_handeln(w, random.Random(0))
    assert lager.vorrat["nahrung"] == vorher - 1  # sonst aus dem Lager
    berta.lebendig = False
    w.tick = 2  # nachts, Mutter tot: beim Vater
    system_handeln(w, random.Random(0))
    assert kinder.bezugsperson(w, kind).id == ALRIK and kind.taetigkeit == "schlafen"


def test_kleinkinder_denken_nicht_mit_ki_kinder_schon():
    w = welt()
    _, kind = neugeborenes(w, alter_jahre=3)
    config = {**DEFAULTS, "ki": {**DEFAULTS["ki"], "standard": "test"}}
    d = denken.Denken(Gateway(config, anbieter={}), config["ki"])
    d.system(w, random.Random(0))
    assert d.modell_fuer(kind) is None and d.modell_fuer(w.bewohner[BERTA]) == "test"
    kind.geburtstick = jahre(w, 7)
    assert d.modell_fuer(kind) == "test"
    assert ("ein Mädchen von 7 Jahren" if kind.geschlecht == "w" else "ein Junge von 7 Jahren") in person(w, kind)


def test_kinder_holzen_nicht_und_brauchen_weniger():
    w = welt()
    _, kind = neugeborenes(w, alter_jahre=9)
    h = handlungen.pruefen(w, kind, {"tun": "holzen"})
    assert "noch zu jung" in h["abgelehnt"] and h["tun"] is None
    assert handlungen.pruefen(w, kind, {"tun": "sammeln"})["abgelehnt"] in ("", "Ich wollte sammeln, aber das geht heute nicht.")
    assert kinder.zu_jung(w, kind, "bauen") and not kinder.zu_jung(w, kind, "sammeln")
    kind.geburtstick = jahre(w, 14)
    assert not kinder.zu_jung(w, kind, "holzen")
    a, b = dict(kind.beduerfnisse), dict(kind.beduerfnisse)
    for werte, faktor in ((a, 1.0), (b, 0.5)):
        x = type(kind)(**{**kind.__dict__, "beduerfnisse": werte})
        beduerfnisse.aktualisiere(x, 10, False, verbrauch=faktor)
    assert 100 - b["saettigung"] == pytest.approx((100 - a["saettigung"]) / 2)


def test_familie_in_schnittstelle_und_messwerten(tmp_path: Path):
    from fastapi.testclient import TestClient

    from eden.server.app import erstelle_app
    from eden.server.laufzeit import Laufzeit
    from eden.simulation.messwerte import messen

    w = welt()
    berta, kind = neugeborenes(w, alter_jahre=2)
    berta.familie["schwanger"] = {"vater": ALRIK, "seit": w.tick}
    speichern(w, tmp_path / "w.db")
    with TestClient(erstelle_app(Laufzeit(tmp_path / "w.db", pausiert=True))) as c:
        kurz = {b["id"]: b for b in c.get("/api/bewohner").json()}
        assert kurz[BERTA]["partner"] == [ALRIK] and kurz[BERTA]["schwanger"] is True
        assert kurz[kind.id]["eltern"] == [BERTA, ALRIK] and kurz[kind.id]["alter"] == 2
        p = c.get(f"/api/bewohner/{BERTA}").json()
        assert [x["name"] for x in p["familie"]["partner"]] == ["Alrik"]
        assert [x["id"] for x in p["familie"]["kinder"]] == [kind.id] and p["familie"]["kinderwunsch"] is True
        assert p["familie"]["schwanger"] == "seit 0 Tagen, von Alrik"
        assert set(p["fertigkeiten"]) == set(p["fertigkeit_namen"]) and p["eltern"] == []
        assert [x["name"] for x in c.get(f"/api/bewohner/{kind.id}").json()["familie"]["eltern"]] == ["Berta", "Alrik"]
    m = messen(w)
    assert m["paare"] == 1 and m["kinder"] == 1 and m["schwangere"] == 1 and m["geboren"] == 1
    assert 0 < m["koennen"] < 1 and m["alter_schnitt"] > 0


def test_namen_bleiben_unter_lebenden_eindeutig():
    from eden.simulation.namen import MAENNLICH, MAENNLICH_KINDER, WEIBLICH, WEIBLICH_KINDER

    w = welt()
    berta, _ = paar(w)
    zufall = random.Random(5)
    for _ in range(2 * (len(WEIBLICH) + len(WEIBLICH_KINDER) + len(MAENNLICH) + len(MAENNLICH_KINDER))):
        _schwanger(berta)
        kinder.geburt(w, berta, zufall)
    lebende = [b.name for b in w.bewohner.values() if b.lebendig]
    assert len(lebende) == len(set(lebende)) and any(n.endswith(" II") for n in lebende)


def test_kindern_wird_nur_angeboten_was_sie_duerfen():
    w = welt()
    _, kind = neugeborenes(w, alter_jahre=8)
    nutzer = denken.tagesplan_anfrage(w, kind).nachrichten[1]["content"]
    tun = nutzer.split('"tun": "')[1].split('"')[0].split("|")
    assert "holzen" not in tun and "bauen" not in tun and "sammeln" in tun or "säen" in tun
    assert '"bau":' not in nutzer and "- holzen:" not in nutzer
    erwachsen = denken.tagesplan_anfrage(w, w.bewohner[BERTA]).nachrichten[1]["content"]
    assert "holzen" in erwachsen.split('"tun": "')[1].split('"')[0]


def test_noch_nie_gefragt_heisst_unentschieden():
    """Nutzerentscheidung 12.12.2026: Wer nie gefragt wurde, liest nicht „kein Kind“."""
    w = welt()
    berta, _ = paar(w, wunsch=(None, None))
    text = kinder.angebot_text(w, berta)
    assert "noch nicht" in text and "kein Kind" not in text and "Möchtest du mit" in text
