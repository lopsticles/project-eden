"""Mehr als Ressourcen (Dezember 2026): kurzes Lager, Abende am Feuer, Feste, Entdeckungen, Handwerk,
Geschenke, Ämter und Ansehen."""

import json

from eden.config import DEFAULTS
from eden.gateway.anbieter import TestModell
from eden.gateway.gateway import Gateway
from eden.simulation import aemter, denken, entdeckungen, feuer, handwerk, versammlung
from eden.simulation.erschaffung import neue_welt
from eden.simulation.schleife import Simulation, systeme_mit_ki

TAG = 24
BERTA, ALRIK = 6, 17


def welt():
    return neue_welt(DEFAULTS["welt"])


def lager(w):
    return next(o for o in w.orte.values() if o.art == "lager")


def ki_welt(antwort):
    modell = TestModell(antworten=lambda a: json.dumps(antwort(a), ensure_ascii=False))
    config = {**DEFAULTS, "ki": {**DEFAULTS["ki"], "standard": "test", "warten_s": 2.0,
                                 "gespraeche_pro_tag": 0, "anlaesse_pro_tag": 0}}
    gateway = Gateway(config, anbieter={"test": modell})
    w = neue_welt(DEFAULTS["welt"])
    return w, Simulation(w, systeme_mit_ki(denken.Denken(gateway, config["ki"]))), gateway, modell


GESCHICHTE = {"erzaehlen": {"titel": "Der Fuchs und der Mond", "erzaehlung": "Ein Fuchs wollte den Mond fangen."}}


def freier_tag(extra=None):
    def antwort(a):
        if a.zweck == "tagesplan":
            return {"tun": "nichts", "von": 7, "bis": 21, "essen": "normal"}
        return {**GESCHICHTE, **(extra or {})}.get(a.zweck, {})
    return antwort


def plan(w, b):
    return denken.tagesplan_anfrage(w, b).nachrichten[1]["content"]


def test_lager_steht_kurz_im_plan_wenn_nichts_knapp_ist():
    w = welt()
    w.tick = 100 * TAG + 5  # Sommer
    lager(w).vorrat.update(nahrung=5000.0, holz=600.0, stein=50.0)
    text = plan(w, w.bewohner[1])
    assert "Im Lager: genug Nahrung für etwa 278 Tage, 600 Holz, 50 Stein – im Moment ist nichts knapp." in text
    assert "Lagerbuch am Lager" not in text and "ins Lagerbuch (man liest" not in text.lower()
    lager(w).vorrat["nahrung"] = 100.0
    text = plan(w, w.bewohner[1])
    assert "Portionen Nahrung (reicht für alle etwa" in text and "Knapp ist: Nahrung." in text
    lager(w).vorrat.update(nahrung=5000.0, stein=5.0)  # Welt „Eden“, Tag 162
    text = plan(w, w.bewohner[1])
    assert "nichts knapp" not in text and "600 Holz, 5 Stein" in text and "Knapp ist: Stein." in text
    lager(w).vorrat["stein"] = 50.0
    lager(w).vorrat["nahrung"] = 5000.0
    w.tick = 200 * TAG + 5  # Herbst, wenig Holz
    assert "Portionen Nahrung" in plan(w, w.bewohner[1])


def test_festtage_und_hinweis_im_plan():
    w = welt()
    assert feuer.festtag(w) is None  # erster Tag der Welt: kein Fest
    w.tick = 89 * TAG + 5
    assert feuer.plan_text(w) == "Morgen ist das Mittsommerfest am Lagerfeuer."
    w.tick = 90 * TAG + 5
    assert feuer.festtag(w) == "Mittsommerfest" and "Heute ist das Mittsommerfest" in plan(w, w.bewohner[1])
    assert feuer.abend_am_feuer(w, 17) == "feiern" and feuer.abend_am_feuer(w, 21) is None
    w.tick = 91 * TAG
    assert feuer.abend_am_feuer(w, 17) is None and feuer.abend_am_feuer(w, 18) == "am_feuer"


def test_abends_am_feuer_erzaehlt_jemand():
    w, sim, gw, modell = ki_welt(freier_tag())
    sim.laufen(20)  # bis 19 Uhr
    assert sum(b.taetigkeit == "am_feuer" for b in w.bewohner.values()) >= 10
    sim.laufen(2)  # 20 Uhr erzählen, 21 Uhr auswerten
    gw.schliessen()
    (anfrage,) = [a for a in modell.aufrufe if a.zweck == "erzaehlen"]
    assert "heute Abend bist du mit Erzählen dran" in anfrage.nachrichten[1]["content"]
    (g,) = feuer.chronik(w)
    assert g["titel"] == "Der Fuchs und der Mond" and g["von"] == anfrage.bewohner and len(g["zuhoerer"]) >= 2
    zuhoerer = w.bewohner[g["zuhoerer"][0]]
    assert any(e.art == "geschichte" and "„Der Fuchs und der Mond“" in e.text for e in zuhoerer.gedaechtnis)
    # Der Rückblick um 21 Uhr kennt die Geschichte schon
    rueckblick = next(a for a in modell.aufrufe if a.zweck == "rueckblick" and a.bewohner == zuhoerer.id)
    assert "Der Fuchs und der Mond" in rueckblick.nachrichten[1]["content"]


def test_erzaehlen_gibt_art_vor_und_laesst_gehoerte_geschichten_weg():
    w = welt()
    a, b = w.bewohner[1], w.bewohner[2]
    feuer.geschichte_festhalten(w, a, {"titel": "Der Fuchs und der Mond", "erzaehlung": "Ein Fuchs sah den Mond."},
                                [a, b])
    assert any(e.art == "geschichte" for e in b.gedaechtnis)
    inhalt = feuer.erzaehl_anfrage(w, b, [a, b]).nachrichten[1]["content"]
    assert f"Heute ist dran: {feuer.gattung(w)}." in inhalt
    assert "„Der Fuchs und der Mond“" in inhalt and "Ein Fuchs sah den Mond" not in inhalt
    assert "Als ich ein Kind war" in inhalt  # nur im Verbot
    # reihum: zwölf Abende hintereinander, jede Art genau einmal
    arten = []
    for i in range(len(feuer.GATTUNGEN)):
        arten.append(feuer.gattung(w))
        w.tick += TAG
    assert sorted(arten) == sorted(feuer.GATTUNGEN)


def test_beim_fest_sagt_jeder_etwas():
    tanz = {"fest": {"sagen": "Auf den Sommer!", "tanzen_mit": "Alrik"}}
    w, sim, gw, modell = ki_welt(freier_tag(tanz))
    w.tick = 90 * TAG
    sim.laufen(22)
    gw.schliessen()
    feste = [a for a in modell.aufrufe if a.zweck == "fest"]
    assert len(feste) >= 10 and not any(a.zweck == "erzaehlen" for a in modell.aufrufe)
    (e,) = [e for e in w.neue_ereignisse if e.art == "fest"]
    assert e.text.startswith("Mittsommerfest am Lagerfeuer (dabei: ") and "„Auf den Sommer!“" in e.text
    assert "Es tanzten" in e.text and "mit Alrik" in e.text
    assert all(any(m.art == "fest" for m in w.bewohner[i].gedaechtnis) for i in e.beteiligte)


def test_entdeckung_beim_umherstreifen(monkeypatch):
    monkeypatch.setattr(entdeckungen, "CHANCE_JE_STUNDE", 1.0)
    w = welt()
    w.tick = 3 * TAG + 10
    b = w.bewohner[BERTA]
    b.taetigkeit = "umherstreifen"
    assert all(not f.get("nach") for f in entdeckungen.offen(w))
    entdeckungen.system_entdecken(w)
    entdeckungen.system_entdecken(w)  # höchstens einer am Tag
    (fund,) = entdeckungen.funde(w)
    assert fund["von"] == BERTA
    assert any(e.art == "entdeckung" and e.text.startswith("Berta entdeckt beim Umherstreifen ")
               for e in b.gedaechtnis)
    assert entdeckungen.text(w) == ""  # erst morgen hat es sich herumgesprochen
    w.tick += TAG
    assert f"Im Umland entdeckt (hat sich herumgesprochen): {fund['name']}" in plan(w, w.bewohner[1])
    entdeckungen.system_entdecken(w)
    assert len(entdeckungen.funde(w)) == 2 and entdeckungen.funde(w)[1]["name"] != fund["name"]


def test_handwerk_und_schenken():
    w = welt()
    berta, alrik = w.bewohner[BERTA], w.bewohner[ALRIK]
    p = denken.plan_pruefen(w, berta, {"tun": "schnitzen", "werkstueck": "eine Holzfigur", "von": 8, "bis": 12}, 0)
    assert p["tun"] == "handwerk" and p["werkstueck"] == "eine Holzfigur"
    berta.plan = p
    for _ in range(3):
        handwerk.arbeiten(w, berta, berta.plan, 60)
    assert handwerk.schaetze(w, berta)[0]["was"] == "eine Holzfigur"
    assert "Deine Schätze: eine Holzfigur (selbst gemacht)." in plan(w, berta)
    assert '"schenken"' in plan(w, berta) and '"schenken"' not in plan(w, alrik)
    p = denken.plan_pruefen(w, berta, {"tun": "nichts", "schenken": {"was": "Holzfigur", "wen": "Alrik"}}, 0)
    assert p["schenken"] == {"was": "eine Holzfigur", "wen": ALRIK, "stand": "offen"} and p["treffen"] == ALRIK
    berta.plan = p
    berta.x, berta.y, alrik.x, alrik.y = 10.0, 10.0, 30.0, 30.0
    berta.taetigkeit = alrik.taetigkeit = "frei"
    handwerk.system_schenken(w)
    assert handwerk.schaetze(w, alrik) == []  # zu weit weg
    alrik.x, alrik.y = 11.0, 10.0
    handwerk.system_schenken(w)
    assert handwerk.schaetze(w, berta) == [] and handwerk.schaetze(w, alrik)[0]["name"] == "Berta"
    assert any(e.art == "geschenk" and e.text == "Berta schenkt Alrik eine Holzfigur." for e in alrik.gedaechtnis)
    assert "eine Holzfigur (von Berta)" in plan(w, alrik)
    grund = denken.plan_pruefen(w, berta, {"tun": "nichts", "schenken": {"was": "Kette", "wen": "Alrik"}}, 0)
    assert "kein solches Werkstück" in grund["abgelehnt"]


def test_amt_wird_auf_der_versammlung_vergeben():
    def antwort(a):
        text = a.nachrichten[-1]["content"]
        if a.zweck == "tagesplan":
            p = {"tun": "nichts", "von": 7, "bis": 21, "essen": "normal", "teilnehmen": True}
            if a.bewohner == BERTA:
                p["einberufen"] = {"anliegen": "Wer wird Dorfälteste?", "ort": "Lagerfeuer", "stunde": 10}
            return p
        if a.zweck == "versammlung":
            if "ja|nein|enthaltung" in text:
                return {"stimme": "ja"}
            if '"vorschlag"' in text:
                assert '"amt"' in text
                return {"sagen": "Wir brauchen eine Älteste.", "vorschlag": None,
                        "amt": {"amt": "Dorfälteste", "wer": "Alrik"}}
            return {"sagen": "Gut."}
        return {}
    w, sim, gw, _ = ki_welt(antwort)
    sim.laufen(15)
    gw.schliessen()
    (v,) = [v for v in w.versammlungen if v["stand"] == "beendet"]
    assert v["teile"] == [["amt", "das Amt „Dorfälteste“ an Alrik vergeben"]]
    assert aemter.inhaber(w, "älteste") == ALRIK
    assert "Ämter im Dorf (von Versammlungen vergeben): Dorfälteste: Alrik (seit Tag 1)." in plan(w, w.bewohner[1])
    assert "Dorfälteste: du (seit Tag 1)" in plan(w, w.bewohner[ALRIK])
    # abschaffen
    a = aemter.amt_aus(w, {"amt": "Dorfälteste", "wer": "niemand"})
    assert a == {"amt": "Dorfälteste", "wer": None}
    aemter.vergeben(w, a, {"id": 99, "teilnehmer": [BERTA]})
    assert aemter.aemter(w) == {} and aemter.amt_aus(w, {"amt": "Heiler", "wer": "niemand"}) is None
    assert versammlung.TEIL_NAME["amt"] == "das Amt"


def test_ansehen():
    w = welt()
    arnold = w.bewohner[1]
    assert aemter.ansehen_text(w, arnold) == ""
    for b in w.bewohner.values():
        if b.id != arnold.id:
            b.beziehungen[str(arnold.id)] = {"zuneigung": -1.0, "vertrauen": -0.9, "notiz": "", "gespraeche": 1}
    assert "gemieden – die meisten misstrauen dir" in plan(w, arnold)
    for b in w.bewohner.values():
        if b.id != arnold.id:
            b.beziehungen[str(arnold.id)] = {"zuneigung": 0.8, "vertrauen": 0.6, "notiz": "", "gespraeche": 1}
    assert aemter.ansehen_text(w, arnold) == "Du spürst, wie das Dorf dich sieht: hoch angesehen."


def steinwart_welt(stein):
    w = welt()
    w.aufzeichnungen["aemter"] = {"steinwart": {"amt": "Steinwart", "wer": ALRIK, "seit": 0, "versammlung": 1}}
    lager(w).vorrat["stein"] = stein
    return w


def test_steinwart_gibt_stein_frei():
    w = steinwart_welt(5.0)
    alrik, berta = w.bewohner[ALRIK], w.bewohner[BERTA]
    vorher = berta.habe.get("stein", 0.0)
    assert aemter.freigeben(w, alrik, {"an": "Berta", "je": 2}) == ""
    assert berta.habe["stein"] == vorher + 2 and lager(w).vorrat["stein"] == 3.0
    eintrag = w.aufzeichnungen["lagerbuch"][-1]
    assert eintrag["zweck"] == "freigegeben vom Steinwart Alrik"
    assert "Als Steinwart darfst du Stein" in plan(w, alrik) and '"freigeben"' in plan(w, alrik)
    assert "gibt Alrik als Steinwart frei" in plan(w, berta) and '"freigeben"' not in plan(w, berta)


def test_nur_der_steinwart_darf_freigeben_und_nur_was_da_ist():
    w = steinwart_welt(1.3)
    assert "nur der Steinwart" in aemter.freigeben(w, w.bewohner[BERTA], {"an": "Alrik", "je": 2})
    assert aemter.freigeben(w, w.bewohner[ALRIK], {"an": "Berta", "je": 2}) == ""  # 1,3 statt 2
    assert lager(w).vorrat["stein"] == 0.0
    grund = aemter.freigeben(w, w.bewohner[ALRIK], {"an": "Berta", "je": 2})
    assert "im Lager ist kein Stein – erst muss jemand Stein brechen" in grund


def test_versammlung_ueber_stein_sieht_das_lager():
    w = steinwart_welt(1.3)
    assert aemter.stein_hinweis(w, "Regel-44-Antrag: zwei Steine") == (
        "Im Lager sind nur 1,3 Stein – erst muss jemand Stein brechen.")
    assert aemter.stein_hinweis(w, "Wer wird Dorfälteste?") == ""
    v = {"verteilen": {"ware": "stein", "je": 2.0, "an": [BERTA, ALRIK]}}
    ((_, text),) = versammlung._teile(w, v)
    assert text.endswith("– im Lager sind nur 1,3 Stein – erst muss jemand Stein brechen")
