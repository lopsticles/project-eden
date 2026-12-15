"""Phase 6.3: Versammlungen und Dorfregeln."""

import json
from pathlib import Path

from eden.config import DEFAULTS
from eden.gateway.anbieter import TestModell
from eden.gateway.gateway import Gateway
from eden.simulation import bauen, denken, versammlung
from eden.simulation.erschaffung import neue_welt
from eden.simulation.schleife import Simulation, systeme_mit_ki
from eden.speicher import laden, speichern

BERTA, ALRIK = 6, 17
TAG = 24


def ki_welt(antwort, anlaesse=2, nur=None):
    modell = TestModell(antworten=lambda a: json.dumps(antwort(a), ensure_ascii=False))
    config = {**DEFAULTS, "ki": {**DEFAULTS["ki"], "standard": "regeln" if nur else "test", "warten_s": 2.0,
                                 "gespraeche_pro_tag": 0, "anlaesse_pro_tag": anlaesse}}
    gateway = Gateway(config, anbieter={"test": modell})
    d = denken.Denken(gateway, config["ki"])
    w = neue_welt(DEFAULTS["welt"])
    for i in nur or []:
        w.bewohner[i].modell = "test"
    return w, Simulation(w, systeme_mit_ki(d)), gateway, modell


def dorf(vorschlag="Wer Nahrung aus dem Lager nimmt, sagt es vorher.", aufheben=None, stimme=lambda a: "ja",
         kommen=True, wer_ruft=BERTA, stunde=10, tun="nichts", **beschluss):
    def antwort(a):
        text = a.nachrichten[-1]["content"]
        if a.zweck == "tagesplan":
            plan = {"tun": tun, "wo": "Steinbruch", "von": 7, "bis": 21, "essen": "normal", "teilnehmen": kommen}
            if a.bewohner == wer_ruft:
                plan["einberufen"] = {"anliegen": "Wie teilen wir das Lager?", "ort": "Lagerfeuer",
                                       "stunde": stunde}
            return plan
        if a.zweck == "anlass":
            return {"tun": None, "teilnehmen": kommen}
        if a.zweck == "versammlung":
            if "ja|nein|enthaltung" in text:  # eine Stimme gilt allen Punkten
                return {"stimme": stimme(a)}
            if '"vorschlag"' in text:
                return {"sagen": "Ich habe euch gerufen, weil das Lager schrumpft.", "vorschlag": vorschlag,
                        "aufheben": aufheben, **beschluss}
            return {"sagen": f"Ich bin {a.bewohner} und sage etwas dazu."}
        return {}
    return antwort


def ereignisse(w, art):
    return [e for e in w.neue_ereignisse if e.art == art]


def test_versammlung_beschliesst_eine_regel():
    w, sim, gw, modell = ki_welt(dorf())
    sim.laufen(10)
    lagerfeuer = next(o for o in w.orte.values() if o.name == "Lagerfeuer")
    (v,) = w.versammlungen
    assert v["stand"] == "laeuft" or v["stand"] == "angekuendigt"
    assert sum(v["id"] in versammlung.gebucht(b.plan) for b in w.bewohner.values()) == 20
    sim.laufen(5)
    gw.schliessen()
    (ein, *_, ende) = ereignisse(w, "versammlung")
    assert ein.text == "Berta ruft für 10 Uhr eine Versammlung ein (Lagerfeuer): Wie teilen wir das Lager?"
    assert v["stand"] == "beendet" and len(v["teilnehmer"]) >= 15 and v["ort"] == lagerfeuer.id
    assert "angenommen" in ende.text and ende.daten["angenommen"]
    (regel,) = w.regeln
    assert regel["id"] == 1 and regel["von"] == BERTA and regel["aufgehoben"] is None
    assert regel["text"] == "Wer Nahrung aus dem Lager nimmt, sagt es vorher."
    assert ereignisse(w, "regel")[0].text.startswith("Neue Dorfregel 1: „Wer Nahrung")
    zwecke = [a for a in modell.aufrufe if a.zweck == "versammlung"]
    assert len(zwecke) == 1 + 2 * (len(v["teilnehmer"]) - 1) + 1  # Vorschlag, Aussprache, Abstimmung (alle)
    aussprache = next(a for a in zwecke if '"sagen": "was du dazu sagst' in a.nachrichten[1]["content"])
    assert "Ich habe euch gerufen" in aussprache.nachrichten[1]["content"]
    # Alle erfahren davon, die Teilnehmer erinnern sich an das Gesagte
    assert all(any(m.art == "regel" for m in b.gedaechtnis) for b in w.bewohner.values())
    assert any(m.art == "versammlung" and "Auf der Versammlung" in m.text
               for m in w.bewohner[v["teilnehmer"][0]].gedaechtnis)
    # … und die Regel steht ab jetzt in den Anfragen
    assert "1. Wer Nahrung aus dem Lager nimmt" in denken.tagesplan_anfrage(w, w.bewohner[1]).nachrichten[1]["content"]


def test_abgelehnt_bei_fehlender_mehrheit():
    w, sim, gw, _ = ki_welt(dorf(stimme=lambda a: "ja" if a.bewohner % 3 == 0 else "nein"))
    sim.laufen(15)
    gw.schliessen()
    assert w.regeln == [] and "abgelehnt" in ereignisse(w, "versammlung")[-1].text
    # Wer da war, wissen alle; wer wie stimmte, die Anwesenden (Handzeichen)
    (v,) = w.versammlungen
    namen = [w.bewohner[i].name for i in v["teilnehmer"]]
    assert f"anwesend: {', '.join(namen)})" in ereignisse(w, "versammlung")[-1].text
    abwesend = next((b for b in w.bewohner.values() if b.id not in v["teilnehmer"]), None)
    if abwesend is not None:
        assert any(f"anwesend: {namen[0]}" in m.text for m in abwesend.gedaechtnis)
        assert not any("Handzeichen" in m.text for m in abwesend.gedaechtnis)
    erinnert = next(m.text for m in w.bewohner[v["teilnehmer"][0]].gedaechtnis if "Handzeichen" in m.text)
    ja = [w.bewohner[i].name for i in v["teilnehmer"] if i % 3 == 0]
    assert f"Abgestimmt per Handzeichen – ja: {', '.join(ja)}; nein: " in erinnert


def test_regel_ersetzen_und_aufheben():
    w, sim, gw, _ = ki_welt(dorf(vorschlag="Jeder nimmt nur, was er braucht.", aufheben=1))
    w.regeln = [{"id": 1, "text": "Alte Regel.", "von": ALRIK, "tick": 0, "aufgehoben": None}]
    sim.laufen(15)
    gw.schliessen()
    alt, neu = w.regeln
    assert alt["aufgehoben"] is not None and neu["ersetzt"] == 1 and neu["id"] == 2
    assert [r["id"] for r in versammlung.aktive_regeln(w)] == [2]
    assert "ersetzt Regel 1" in ereignisse(w, "regel")[0].text

    w, sim, gw, _ = ki_welt(dorf(vorschlag=None, aufheben=1))
    w.regeln = [{"id": 1, "text": "Alte Regel.", "von": ALRIK, "tick": 0, "aufgehoben": None}]
    sim.laufen(15)
    gw.schliessen()
    assert versammlung.aktive_regeln(w) == [] and "aufgehoben" in ereignisse(w, "regel")[0].text


def test_ohne_vorschlag_nur_aussprache():
    w, sim, gw, modell = ki_welt(dorf(vorschlag=None))
    sim.laufen(15)
    gw.schliessen()
    assert w.regeln == [] and "Ohne Abstimmung" in ereignisse(w, "versammlung")[-1].text
    assert not any('"stimme"' in a.nachrichten[-1]["content"] for a in modell.aufrufe)


def test_niemand_kommt():
    w, sim, gw, _ = ki_welt(dorf(kommen=False, tun="gehen"))  # alle anderen gehen zum Steinbruch
    sim.laufen(15)
    gw.schliessen()
    (v,) = w.versammlungen
    assert v["stand"] == "ausgefallen" and "findet nicht statt" in ereignisse(w, "versammlung")[-1].text


def test_einberufen_pruefen():
    w = neue_welt(DEFAULTS["welt"])
    w.tick = 15  # 15 Uhr
    b = w.bewohner[BERTA]
    b.plan = {"tag": 0}
    assert "worüber" in versammlung.einberufen(w, b, {"anliegen": ""})
    assert versammlung.einberufen(w, b, {"anliegen": "Feier", "ort": "Mond", "stunde": 9}) == ""
    (v,) = w.versammlungen
    assert v["start"] == 16 and w.orte[v["ort"]].name == "Lagerfeuer"  # zu früh → nächste Stunde; Ort: Feuer
    assert versammlung.gebucht(b.plan) == [v["id"]]
    assert "schon" in versammlung.einberufen(w, b, {"anliegen": "Noch eine"})
    w.tick = 21
    assert "zu spät" in versammlung.einberufen(w, w.bewohner[ALRIK], {"anliegen": "Spät"})


def test_frueh_angekuendigt_erreicht_alle():
    """Am Morgen angekündigt: auch wer seinen Plan vorher bekam, erfährt es und kann kommen."""
    w, sim, gw, _ = ki_welt(dorf(wer_ruft=20, kommen=True, stunde=12))
    sim.laufen(11)
    gw.schliessen()
    (v,) = w.versammlungen
    assert all(versammlung.gebucht(b.plan) == [v["id"]] for b in w.bewohner.values())


def test_regeln_werden_gespeichert(tmp_path: Path):
    w = neue_welt(DEFAULTS["welt"])
    w.regeln = [{"id": 1, "text": "Teilen.", "von": BERTA, "tick": 3, "aufgehoben": None}]
    w.versammlungen = [{"id": 1, "stand": "beendet"}]
    speichern(w, tmp_path / "w.db")
    w2 = laden(tmp_path / "w.db")
    assert w2.regeln == w.regeln and w2.versammlungen == w.versammlungen


def test_api_regeln(tmp_path: Path):
    from fastapi.testclient import TestClient

    from eden.server.app import erstelle_app
    from eden.server.laufzeit import Laufzeit

    w, sim, gw, _ = ki_welt(dorf())
    sim.laufen(15)
    gw.schliessen()
    speichern(w, tmp_path / "w.db")
    with TestClient(erstelle_app(Laufzeit(tmp_path / "w.db", pausiert=True))) as c:
        g = c.get("/api/regeln").json()
    (r,) = g["regeln"]
    assert r["text"].startswith("Wer Nahrung") and r["von"] == "Berta" and r["aufgehoben"] is None
    (v,) = g["versammlungen"]
    assert v["stand"] == "beendet" and v["einberufer"] == "Berta" and v["ort"] == "Lagerfeuer"
    assert v["reden"][0] == {"id": 6, "name": "Berta", "text": "Ich habe euch gerufen, weil das Lager schrumpft."}
    assert "angenommen" in v["ergebnis"]


def test_gleichzeitig_nur_auf_einer_versammlung():
    def antwort(a):
        if a.zweck == "tagesplan":
            plan = {"tun": "nichts", "essen": "normal", "teilnehmen": True}
            if a.bewohner in (BERTA, ALRIK):
                plan["einberufen"] = {"anliegen": f"Anliegen {a.bewohner}", "ort": "Lagerfeuer", "stunde": 10}
            return plan
        if a.zweck == "versammlung":
            return {"sagen": "Hm.", "vorschlag": None}
        return {"tun": None}
    w, sim, gw, _ = ki_welt(antwort)
    sim.laufen(12)
    erste, zweite = w.versammlungen
    # Wer auf der einen ist, ist nicht zugleich auf der anderen: die zweite wartet (seit 09.12.2026
    # bis zu zwei Stunden, vorher fiel sie aus) und findet nach der ersten statt.
    assert erste["stand"] in ("laeuft", "beendet") and zweite["stand"] == "angekuendigt"
    sim.laufen(6)
    gw.schliessen()
    assert erste["stand"] == "beendet" and zweite["stand"] == "beendet"


def test_einberufer_mit_weitem_weg_kommt_rechtzeitig():
    """Fehler aus dem Dauerbetrieb (Tag 70): Dietrich holzte 13 Felder entfernt, ging erst eine Stunde
    vorher los und verpasste seine eigene Versammlung."""
    w = neue_welt(DEFAULTS["welt"])
    b = w.bewohner[BERTA]
    feuer = next(o for o in w.orte.values() if o.name == "Lagerfeuer")
    holz = next(o for o in w.orte.values() if o.name == "Holzplatz")
    b.x, b.y = holz.x + 0.5, holz.y + 0.5
    felder = versammlung.wege.schritte_bis(w.karte, (b.x, b.y), (feuer.x, feuer.y))
    assert felder > 6  # weiter als eine Stunde Weg
    v = {"id": 1, "einberufer": b.id, "ort": feuer.id, "start": w.tick + 10, "stand": "angekuendigt"}
    w.versammlungen.append(v)
    plan = {"versammlung": 1}
    noetig = versammlung.vorlauf(w, b, feuer)
    assert noetig >= -(-(felder - 3) // 6) + 1  # Gehzeit (6 Felder je Stunde) plus Puffer
    w.tick = v["start"] - noetig
    assert versammlung.wohin(w, b, plan) == (feuer, False)
    w.tick -= 1
    assert versammlung.wohin(w, b, plan) is None


def test_zwei_versammlungen_am_selben_tag():
    """Fehler aus dem Dauerbetrieb (Tag 191): Eberhard rief für 18 Uhr, Ludwig danach für 10 Uhr.
    Jedes „teilnehmen“ ging an die zuerst angekündigte – zu Ludwig konnte niemand zusagen."""
    spaet, frueh = BERTA, ALRIK

    def antwort(a):
        text = a.nachrichten[-1]["content"]
        if a.zweck == "tagesplan":
            plan = {"tun": "nichts", "essen": "normal"}
            if a.bewohner == spaet:
                plan["einberufen"] = {"anliegen": "Abends", "ort": "Lagerfeuer", "stunde": 18}
            if a.bewohner == frueh:
                plan["einberufen"] = {"anliegen": "Morgens", "ort": "Lagerfeuer", "stunde": 10}
            return plan
        if a.zweck == "anlass":  # alle wollen nur zur Morgenversammlung
            gerade = text.split("Gerade eben:", 1)[1].split("\n", 1)[0]
            return {"tun": None, "teilnehmen": "Morgens" in gerade}
        if a.zweck == "versammlung":
            return {"sagen": "Hm.", "vorschlag": None}
        return {}
    w, sim, gw, _ = ki_welt(antwort)
    sim.laufen(14)
    gw.schliessen()
    abends = next(v for v in w.versammlungen if v["einberufer"] == spaet)
    morgens = next(v for v in w.versammlungen if v["einberufer"] == frueh)
    assert morgens["stand"] in ("laeuft", "beendet") and len(morgens["teilnehmer"]) > 10
    andere = [b for b in w.bewohner.values() if b.id not in (spaet, frueh)]
    assert all(versammlung.gebucht(b.plan) == [morgens["id"]] for b in andere)
    assert versammlung.gebucht(w.bewohner[spaet].plan)[0] == abends["id"]  # der Einberufer bleibt bei seiner


def test_nein_hebt_ja_auf_und_beides_geht():
    w = neue_welt(DEFAULTS["welt"])
    w.tick = 6
    b, c = w.bewohner[BERTA], w.bewohner[ALRIK]
    for x in (b, c):
        x.plan = {"tag": 0}
    versammlung.einberufen(w, b, {"anliegen": "Eins", "ort": "Lagerfeuer", "stunde": 10})
    versammlung.einberufen(w, c, {"anliegen": "Zwei", "ort": "Lager", "stunde": 16})
    eins, zwei = (v["id"] for v in w.versammlungen)
    d = w.bewohner[1]
    d.plan = {"tag": 0}
    versammlung.teilnehmen_aus(w, d, {"teilnehmen": True}, zu=zwei)
    versammlung.teilnehmen_aus(w, d, {"teilnehmen": True}, zu=eins)
    assert versammlung.gebucht(d.plan) == [zwei, eins]
    versammlung.teilnehmen_aus(w, d, {"teilnehmen": False}, zu=zwei)
    assert versammlung.gebucht(d.plan) == [eins]
    versammlung.teilnehmen_aus(w, b, {"teilnehmen": False}, zu=eins)  # Einberufer bleibt dabei
    assert eins in versammlung.gebucht(b.plan)
    assert versammlung.gebucht({"versammlung": 7}) == [7]  # gespeicherte Pläne von vorher


def test_beschluss_verteilen_und_bauen():
    w, sim, gw, _ = ki_welt(dorf(vorschlag=None, verteilen={"ware": "Essen", "je": 5, "an": "alle"},
                                 bauen={"art": "hütte", "name": "Gemeindehütte", "wo": "Lagerfeuer"}))
    lager = next(o for o in w.orte.values() if o.art == "lager")
    vorher = lager.vorrat["nahrung"]
    habe = {b.id: b.habe.get("nahrung", 0.0) for b in w.bewohner.values()}
    sim.laufen(15)
    gw.schliessen()
    (v,) = w.versammlungen
    assert v["stand"] == "beendet" and "aus dem Lager verteilen: je 5 Nahrung an alle" in v["ergebnis"]
    texte = [e.text for e in ereignisse(w, "versammlung")]
    assert "Auf Beschluss der Versammlung bekommt jeder 5 Nahrung aus dem Lager." in texte
    assert all(b.habe.get("nahrung", 0.0) >= habe[b.id] + 5 - 3 for b in w.bewohner.values())  # ggf. gegessen
    assert lager.vorrat["nahrung"] <= vorher - 100 + 1
    assert any(e["zweck"] == "zugeteilt (Versammlung)" for e in w.aufzeichnungen["lagerbuch"])
    huette = next(o for o in w.orte.values() if o.name == "Gemeindehütte")
    assert huette.bau["besitzer"] == [] and any("entsteht Gemeindehütte" in t for t in texte)
    assert w.regeln == []


def test_regel_betrifft_dich():
    w = neue_welt(DEFAULTS["welt"])
    w.regeln.append({"id": 1, "text": "Bertas Aufgabe ist es, das Lager zu zählen.", "von": ALRIK, "tick": 0,
                     "aufgehoben": None})
    assert "(betrifft dich)" in versammlung.regeln_text(w, w.bewohner[BERTA])
    assert "(betrifft dich)" not in versammlung.regeln_text(w, w.bewohner[ALRIK])


def test_wartet_auf_zugesagte_und_nimmt_nachzuegler_auf():
    """Neue Welt, 09.12.2026: 11 von 12 sagten zu, die Zusagen kamen erst zur Anfangsstunde – die
    Versammlung zählte nur, wer schon dastand (2 Anwesende entschieden für alle)."""
    modell = TestModell(antworten=lambda a: json.dumps({"sagen": "Ja.", "vorschlag": None}))
    gateway = Gateway({**DEFAULTS, "ki": {**DEFAULTS["ki"], "standard": "test", "warten_s": 2.0}},
                      anbieter={"test": modell})
    vs = versammlung.Versammlungen(gateway, {"warten_s": 2.0})
    w = neue_welt(DEFAULTS["welt"])
    tag = w.tick // w.ticks_pro_tag
    feuer = next(o for o in w.orte.values() if o.name == "Lagerfeuer")
    holz = next(o for o in w.orte.values() if o.name == "Holzplatz")
    weit = (holz.x + 0.5, holz.y + 0.5)
    for b in w.bewohner.values():
        b.plan = {"tag": tag}
        b.taetigkeit = "frei"
        b.x, b.y = weit
    berta, alrik = w.bewohner[BERTA], w.bewohner[ALRIK]
    w.tick = 8
    assert versammlung.einberufen(w, berta, {"anliegen": "Frühling", "ort": "Lagerfeuer", "stunde": 9}) == ""
    (v,) = w.versammlungen
    for b in (berta, alrik, w.bewohner[1]):
        versammlung._buchen(b, v["id"])
    berta.x, berta.y = feuer.x + 0.5, feuer.y + 0.5
    w.tick = 9  # Anfang: nur Berta ist da, Zusagen von Alrik und Cedric noch nicht verbucht → warten
    berta_allein = [x for x in w.bewohner.values() if x.id != BERTA]
    plaene = {x.id: x.plan for x in berta_allein}
    for x in berta_allein:
        x.plan = {"tag": tag}
    vs.system(w, lambda b: "test")
    assert v["stand"] == "angekuendigt"
    for x in berta_allein:  # eine Stunde später sind die Zusagen da
        x.plan = plaene[x.id]
    w.tick = 10
    vs.system(w, lambda b: "test")
    assert v["stand"] == "angekuendigt"
    assert versammlung.wohin(w, alrik, alrik.plan) == (feuer, False)
    alrik.x, alrik.y = feuer.x + 1, feuer.y + 0.5
    w.tick = 11  # zwei Stunden nach Beginn: es geht los mit allen, die da sind
    vs.system(w, lambda b: "test")
    assert v["stand"] == "laeuft" and v["teilnehmer"] == [BERTA, ALRIK]
    w.bewohner[1].x, w.bewohner[1].y = feuer.x + 0.5, feuer.y + 1  # Cedric kommt nach
    assert versammlung.wohin(w, w.bewohner[1], w.bewohner[1].plan) == (feuer, False)
    w.tick = 12
    vs.system(w, lambda b: "test")
    assert 1 in v["teilnehmer"]
    gateway.schliessen()


def test_niemand_sagt_zu_faellt_nach_zwei_stunden_aus():
    gateway = Gateway({**DEFAULTS, "ki": {**DEFAULTS["ki"], "standard": "test"}}, anbieter={"test": TestModell()})
    vs = versammlung.Versammlungen(gateway, {"warten_s": 2.0})
    w = neue_welt(DEFAULTS["welt"])
    feuer = next(o for o in w.orte.values() if o.name == "Lagerfeuer")
    holz = next(o for o in w.orte.values() if o.name == "Holzplatz")
    for b in w.bewohner.values():
        b.plan, b.taetigkeit, b.x, b.y = {"tag": 0}, "frei", holz.x + 0.5, holz.y + 0.5
    berta = w.bewohner[BERTA]
    berta.x, berta.y = feuer.x + 0.5, feuer.y + 0.5
    w.tick = 8
    versammlung.einberufen(w, berta, {"anliegen": "Frühling", "ort": "Lagerfeuer", "stunde": 9})
    (v,) = w.versammlungen
    for tick in (9, 10):
        w.tick = tick
        vs.system(w, lambda b: "test")
        assert v["stand"] == "angekuendigt"
    w.tick = 11
    vs.system(w, lambda b: "test")
    assert v["stand"] == "ausgefallen"
    gateway.schliessen()


def test_fast_gleiche_regel_und_neu_seit_der_einladung():
    """Testwelt 54644, Tag 12: Irenes Anliegen entstand morgens, vor Regel 1 – ihre Versammlung
    beschloss dieselbe Regel nochmals mit fast gleichem Wortlaut."""
    w = neue_welt(DEFAULTS["welt"])
    w.tick = 11
    w.regeln.append({"id": 1, "text": "Wer Steine oder Holz aus dem Lager nimmt, muss vorher bei der Versammlung "
                     "absprechen und die Menge nennen.", "von": ALRIK, "tick": 11, "aufgehoben": None})
    text = versammlung.regeln_text(w, neu_seit=6)
    assert "(seit Tag 1, 11 Uhr, neu seit der Einladung zu dieser Versammlung)" in text
    assert "neu seit" not in versammlung.regeln_text(w, neu_seit=12)
    assert "neu seit" not in versammlung.regeln_text(w)
    v = {"vorschlag": "Wer Steine oder Holz aus dem Lager nimmt, muss vorher bei der Versammlung die Entnahme "
                      "absprechen und die Menge nennen.", "aufheben": None}
    assert "(fast gleich lautet schon die geltende Regel 1 –" in versammlung._beschluss(w, v)
    v["vorschlag"] = "Für jede Entnahme aus dem Lager muss die genaue Menge von allen bestätigt werden."
    assert "fast gleich" not in versammlung._beschluss(w, v)


def test_punkte_einzeln_abgestimmt():
    """Testwelt 54644, Dez. 2026: Regel und Bau standen in einer Abstimmung – wer den Bau wollte,
    nahm die fast gleiche Regel mit an. Jetzt je Punkt."""
    basis = dorf(verteilen={"ware": "holz", "je": 1, "an": "alle"})

    def antwort(a):
        text = a.nachrichten[-1]["content"]
        if a.zweck == "versammlung" and "jeden Punkt einzeln" in text:
            return {"regel": "nein", "verteilen": "ja"}
        return basis(a)
    w, sim, gw, _ = ki_welt(antwort)
    sim.laufen(15)
    gw.schliessen()
    (v,) = w.versammlungen
    assert v["stand"] == "beendet" and w.regeln == []
    assert "neue Dorfregel" in v["ergebnis"] and "abgelehnt" in v["ergebnis"] and "angenommen" in v["ergebnis"]
    assert any("bekommt jeder 1 Holz" in e.text for e in ereignisse(w, "versammlung"))
    stimmen = versammlung._stimmen_text(w, v)
    assert "über die Regel: nein:" in stimmen and "über das Verteilen: ja:" in stimmen


def test_bau_mit_vorhandenem_namen_legt_keinen_zweiten_an():
    """Testwelt 54644: „Gemeinschaftsheim bauen“ hieß weiterbauen – 13 leere Baustellen entstanden."""
    w, sim, gw, _ = ki_welt(dorf(vorschlag=None, bauen={"art": "haus", "name": "Gemeinschaftsheim",
                                                        "wo": "Lagerfeuer"}))
    feuer = next(o for o in w.orte.values() if o.name == "Lagerfeuer")
    heim = bauen.anlegen(w, w.bewohner[BERTA], bauen.KATALOG["haus"], "Gemeinschaftsheim", (feuer.x, feuer.y), [])
    anzahl = len(w.orte)
    sim.laufen(15)
    gw.schliessen()
    assert len(w.orte) == anzahl
    text = next(e.text for e in ereignisse(w, "versammlung") if e.daten.get("beschluss") == "bauen")
    assert "Gemeinschaftsheim gibt es schon" in text and "Weiterbauen kann daran jeder" in text
    assert heim.name == "Gemeinschaftsheim"


def test_unbekannter_bauort_wird_gemeldet():
    w, sim, gw, _ = ki_welt(dorf(vorschlag=None, bauen={"art": "hütte", "name": "Neue Hütte",
                                                        "wo": "Südhang am Bach"}))
    sim.laufen(15)
    gw.schliessen()
    text = next(e.text for e in ereignisse(w, "versammlung") if e.daten.get("beschluss") == "bauen")
    assert "„Südhang am Bach“ ist kein bekannter Ort; gesucht wurde bei Lagerfeuer" in text


def test_lange_regel_endet_an_wortgrenze():
    text = "Wer Steine bricht, muss sie sofort ins Lager bringen und anmelden " * 5
    kurz = versammlung._satz(text, 200)
    assert len(kurz) <= 200 and kurz.endswith("…") and text.startswith(kurz[:-1])
    assert kurz[:-1].split()[-1] in text.split()
    assert versammlung._satz("kurz", 200) == "kurz"


def test_regel_bis_300_zeichen_und_grenze_im_prompt():
    lang = ("Wer Steine im Steinbruch bricht, bringt sie sofort ins Lager und meldet sie am Lagerfeuer mit "
            "Namen und Anzahl an, und wer Holz schlägt, tut dasselbe am Holzplatz, damit alle wissen, "
            "was da ist und niemand mehr nimmt, als abgesprochen wurde.")
    assert 200 < len(lang) <= versammlung.REGEL_ZEICHEN
    w, sim, gw, modell = ki_welt(dorf(vorschlag=lang))
    sim.laufen(15)
    gw.schliessen()
    assert [r["text"] for r in w.regeln] == [lang]
    assert any(f"höchstens {versammlung.REGEL_ZEICHEN} Zeichen" in a.nachrichten[-1]["content"]
               for a in modell.aufrufe if a.zweck == "versammlung")


def test_gleichzeitige_versammlungen_einberufer_erfahren_es_und_koennen_absagen():
    """Testwelt 54644, Tag 43: Alle Morgenpläne werden zugleich gefragt – zehn riefen ein, sechs für
    8 Uhr am Lagerfeuer, keiner wusste vom anderen. Jetzt erfahren die Einberufer es und können absagen."""
    def antwort(a):
        text = a.nachrichten[-1]["content"]
        if a.zweck == "tagesplan":
            plan = {"tun": "nichts", "wo": "Lagerfeuer", "von": 7, "bis": 21, "essen": "normal"}
            if a.bewohner in (BERTA, ALRIK):
                plan["einberufen"] = {"anliegen": f"Anliegen von {a.bewohner}", "ort": "Lagerfeuer",
                                      "stunde": 10 if a.bewohner == BERTA else 11}
            return plan
        if a.zweck == "anlass":
            assert ('"absagen"' in text) == ("Fast zur selben Zeit" in text or "du –" in text)
            if "Fast zur selben Zeit" in text and a.bewohner == ALRIK:
                return {"tun": None, "absagen": True, "teilnehmen": True}
            return {"tun": None}
        if a.zweck == "versammlung":
            return {"sagen": "Ja.", "vorschlag": None}
        return {}
    w, sim, gw, _ = ki_welt(antwort, anlaesse=0)
    sim.laufen(12)
    gw.schliessen()
    gleich = [e for e in ereignisse(w, "versammlung") if e.daten.get("stand") == "zeitgleich"]
    assert sorted(e.beteiligte[0] for e in gleich) == sorted([BERTA, ALRIK])  # trotz 0 Anlässen am Tag
    berta = next(e for e in gleich if e.beteiligte == (BERTA,))
    assert "11 Uhr" in berta.text and f"Anliegen von {ALRIK}" in berta.text
    alrik_v = next(v for v in w.versammlungen if v["einberufer"] == ALRIK)
    assert alrik_v["stand"] == "abgesagt"
    assert any(e.daten.get("stand") == "abgesagt" and "sagt die Versammlung um 11 Uhr" in e.text
               for e in ereignisse(w, "versammlung"))
    berta_v = next(v for v in w.versammlungen if v["einberufer"] == BERTA)
    assert berta_v["stand"] != "abgesagt"


def test_absagen_ohne_eigene_versammlung():
    w = neue_welt(DEFAULTS["welt"])
    assert "keine angekündigt" in versammlung.absagen(w, w.bewohner[BERTA])
    assert '"absagen"' not in versammlung.felder_text(w, w.bewohner[BERTA])


def test_verspaetete_versammlung_weicht_der_naechsten():
    """Testwelt 54644, Tag 44: Balduins 8-Uhr-Versammlung wartete, weil alle bei Tilde saßen, begann
    um 10 Uhr und nahm alle mit – Juttas 10-Uhr-Versammlung am selben Ort fiel deshalb aus."""
    gateway = Gateway({**DEFAULTS, "ki": {**DEFAULTS["ki"], "standard": "test"}}, anbieter={"test": TestModell()})
    vs = versammlung.Versammlungen(gateway, {"warten_s": 2.0})
    w = neue_welt(DEFAULTS["welt"])
    feuer = next(o for o in w.orte.values() if o.name == "Lagerfeuer")
    holz = next(o for o in w.orte.values() if o.name == "Holzplatz")
    for b in w.bewohner.values():  # bis 10 Uhr woanders (in Tag 44: bei Tilde) – die frühe wartet
        b.plan, b.taetigkeit, b.x, b.y = {"tag": 0}, "frei", holz.x + 0.5, holz.y + 0.5
    w.tick = 5
    versammlung.einberufen(w, w.bewohner[BERTA], {"anliegen": "Früh", "ort": "Lagerfeuer", "stunde": 8})
    versammlung.einberufen(w, w.bewohner[ALRIK], {"anliegen": "Später", "ort": "Lagerfeuer", "stunde": 10})
    frueh, spaet = w.versammlungen
    for tick in (8, 9):
        w.tick = tick
        vs.system(w, lambda b: "test")
        assert frueh["stand"] == "angekuendigt"
    for b in w.bewohner.values():
        b.x, b.y = feuer.x + 0.5, feuer.y + 0.5
    w.tick = 10
    vs.system(w, lambda b: "test")
    assert frueh["stand"] == "ausgefallen"
    assert spaet["stand"] == "laeuft"
    meldung = next(e for e in ereignisse(w, "versammlung") if e.daten.get("id") == frueh["id"]
                   and e.daten.get("stand") == "ausgefallen")
    assert "verspätet" in meldung.text and "10 Uhr" in meldung.text
    gateway.schliessen()


def test_naechste_faellig_nur_spaeter_angesetzte():
    w = neue_welt(DEFAULTS["welt"])
    w.tick = 5
    versammlung.einberufen(w, w.bewohner[BERTA], {"anliegen": "A", "ort": "Lagerfeuer", "stunde": 8})
    versammlung.einberufen(w, w.bewohner[ALRIK], {"anliegen": "B", "ort": "Lagerfeuer", "stunde": 8})
    a, b = w.versammlungen
    w.tick = 9
    assert versammlung.naechste_faellig(w, a) is None  # gleiche Stunde: wartet wie bisher
    b["start"] = 10
    assert versammlung.naechste_faellig(w, a) is None  # erst um 10 Uhr fällig
    w.tick = 10
    assert versammlung.naechste_faellig(w, a) is b
    assert versammlung.naechste_faellig(w, b) is None


def test_tagesregel_laeuft_um_mitternacht_aus():
    w = neue_welt(DEFAULTS["welt"])
    w.tick = 2 * TAG + 15  # Tag 3, 15 Uhr
    w.regeln = [
        {"id": 1, "text": "Für Arnolds Haus darf heute nur die abgesprochene Menge genommen werden.",
         "von": ALRIK, "tick": TAG + 11, "aufgehoben": None},  # gestern
        {"id": 2, "text": "Wer Steine bricht, bringt sie ins Lager.", "von": ALRIK, "tick": TAG, "aufgehoben": None},
        {"id": 3, "text": "Für den heutigen Bau nur 6 Steine.", "von": ALRIK, "tick": 2 * TAG + 9,
         "aufgehoben": None},  # heute beschlossen
        {"id": 4, "text": "Heutzutage teilt jeder.", "von": ALRIK, "tick": 0, "aufgehoben": None},
    ]
    assert "(gilt nur heute)" in versammlung.regeln_text(w)
    assert versammlung.tagesregeln_auslaufen(w) == [1]
    assert w.regeln[0]["aufgehoben"] == w.tick and w.regeln[0]["ausgelaufen"]
    assert "Ausgelaufen" in ereignisse(w, "regel")[0].text
    assert [r["id"] for r in versammlung.aktive_regeln(w)] == [2, 3, 4]
    w.tick = 3 * TAG  # Mitternacht: die von heute läuft auch aus
    assert versammlung.tagesregeln_auslaufen(w) == [3]
    assert versammlung.tagesregeln_auslaufen(w) == []


def test_tagesregel_laeuft_in_der_simulation_aus():
    w, sim, gw, _ = ki_welt(dorf(vorschlag="Heute nimmt jeder nur zwei Holz."))
    sim.laufen(15)
    (r,) = w.regeln
    assert r["aufgehoben"] is None
    sim.laufen(TAG)
    gw.schliessen()
    assert r["aufgehoben"] == TAG and all(a["tick"] >= TAG for a in versammlung.aktive_regeln(w))


def test_regel_bis_morgen_laeuft_am_uebernaechsten_tag_aus():
    """Welt 54644, Tag 85–91: „bis morgen Mittag“-Regeln (30, 35, 37) blieben stehen."""
    w = neue_welt(DEFAULTS["welt"])
    w.tick = TAG + 15  # Tag 2
    w.regeln = [
        {"id": 1, "text": "Wer bis morgen Mittag nicht vier Scheite schlägt, bekommt kein Holz.", "von": ALRIK,
         "tick": TAG + 11, "aufgehoben": None},
        {"id": 2, "text": "Wer jeden Morgen holzt, meldet es.", "von": ALRIK, "tick": TAG, "aufgehoben": None},
        {"id": 3, "text": "Bis Mitternacht bringt jeder sein Holz.", "von": ALRIK, "tick": TAG + 9,
         "aufgehoben": None},
    ]
    text = versammlung.regeln_text(w)
    assert "kein Holz. (seit Tag 2, 11 Uhr) (gilt bis morgen)" in text and "(gilt nur heute)" in text
    w.tick = 2 * TAG  # Tag 3: die mit „Mitternacht“ ist aus, die mit „morgen“ gilt heute noch
    assert versammlung.tagesregeln_auslaufen(w) == [3]
    assert "(gilt nur heute)" in versammlung.regeln_text(w)
    w.tick = 3 * TAG
    assert versammlung.tagesregeln_auslaufen(w) == [1]
    assert [r["id"] for r in versammlung.aktive_regeln(w)] == [2]  # „jeden Morgen“ ist keine Frist


def test_fast_gleiche_regel_wird_nicht_doppelt_aufgenommen():
    w, sim, gw, _ = ki_welt(dorf(vorschlag="Wer Nahrung aus dem Lager nimmt, sagt es vorher an."))
    w.regeln.append({"id": 1, "text": "Wer Nahrung aus dem Lager nimmt, sagt es vorher.", "von": ALRIK,
                     "tick": 0, "aufgehoben": None})
    sim.laufen(15)
    gw.schliessen()
    assert [r["id"] for r in versammlung.aktive_regeln(w)] == [1]
    assert any("nicht doppelt aufgenommen" in e.text for e in ereignisse(w, "regel"))


def test_regel_nennt_beteiligung_und_ist_absprache():
    """Dez. 2026: 2 von 12 beschlossen eine Regel, alle befolgten sie ohne Murren – die Beteiligung
    stand nirgends bei der Regel."""
    w, sim, gw, _ = ki_welt(dorf())
    sim.laufen(15)
    gw.schliessen()
    (regel,) = w.regeln
    bt = regel["beteiligung"]
    (v,) = w.versammlungen
    assert bt["ja"] == len(v["teilnehmer"]) and len(bt["anwesend"]) == len(v["teilnehmer"])
    assert bt["lebend"] == sum(1 for x in w.bewohner.values() if x.lebendig)
    text = versammlung.regeln_text(w)
    assert "Absprachen" in text and "Niemand zwingt dich" in text
    assert f"anwesend waren {len(v['teilnehmer'])} von {bt['lebend']} (" in text
    assert "anwesend waren" in ereignisse(w, "regel")[0].text
    # ältere Regel ohne gespeicherte Beteiligung: aus der Versammlung
    del regel["beteiligung"]
    assert "anwesend waren" in versammlung.beteiligung_text(w, regel)
