from pathlib import Path

from eden.__main__ import main
from eden.config import DEFAULTS
from eden.simulation import eingriffe
from eden.simulation import gedaechtnis as gd
from eden.simulation.erschaffung import neue_welt
from eden.simulation.modell import Erinnerung
from eden.simulation.schleife import Simulation
from eden.speicher import laden, speichern

TAG = 24


def welt():
    return neue_welt(DEFAULTS["welt"])


def texte(b):
    return [e.text for e in b.gedaechtnis]


def test_beteiligte_erinnern_sich():
    w = welt()
    w.melde("krankheit", "Berta ist krank geworden.", (6,))
    assert "Berta ist krank geworden." in texte(w.bewohner[6])
    assert "Berta ist krank geworden." not in texte(w.bewohner[1])


def test_dorfweite_ereignisse_merken_sich_alle_lebenden():
    w = welt()
    w.bewohner[2].lebendig = False
    w.melde("tod", "Otto ist verhungert.", (11,))
    for b in w.bewohner.values():
        assert ("Otto ist verhungert." in texte(b)) == b.lebendig
    # wer selbst betroffen ist, empfindet es stärker
    assert w.bewohner[11].gedaechtnis[-1].wichtigkeit == w.bewohner[1].gedaechtnis[-1].wichtigkeit + 1


def test_eingriffe_praegen_das_dorf():
    w = welt()
    eingriffe.duerre(w, tage=30)
    assert all(b.gedaechtnis[-1].art == "eingriff" and b.gedaechtnis[-1].wichtigkeit == 8
               for b in w.bewohner.values())


def test_alltaegliches_wird_nicht_erinnert():
    w = welt()
    vorher = sum(len(b.gedaechtnis) for b in w.bewohner.values())
    w.melde("jahreszeit", "Der Sommer beginnt.")
    assert sum(len(b.gedaechtnis) for b in w.bewohner.values()) == vorher


def test_wichtigkeit_nach_muster():
    w = welt()
    w.melde("beduerfnis", "Berta hat Hunger.", (6,))
    w.melde("beduerfnis", "Berta hungert.", (6,))
    assert [e.wichtigkeit for e in w.bewohner[6].gedaechtnis[-2:]] == [4, 6]


def test_arbeitsgedaechtnis_begrenzt():
    w = welt()
    for i in range(gd.ARBEITSGEDAECHTNIS + 50):
        w.melde("feld", f"Erlebnis {i}", (6,))
    b = w.bewohner[6]
    assert len(b.gedaechtnis) == gd.ARBEITSGEDAECHTNIS
    assert b.gedaechtnis[-1].text == f"Erlebnis {gd.ARBEITSGEDAECHTNIS + 49}"


def test_gedaechtnis_uebersteht_speichern_und_laden(tmp_path: Path):
    pfad = tmp_path / "w.db"
    w = welt()
    speichern(w, pfad)
    for i in range(gd.ARBEITSGEDAECHTNIS + 30):  # mehr als ins Arbeitsgedächtnis passt
        w.tick = i
        w.melde("feld", f"Erlebnis {i}", (6, 7))
        if i % 40 == 0:
            speichern(w, pfad)
    speichern(w, pfad)
    geladen = laden(pfad)
    assert geladen.bewohner[6].gedaechtnis == w.bewohner[6].gedaechtnis
    assert geladen.bewohner[7].gedaechtnis == w.bewohner[7].gedaechtnis
    assert all(e.id for e in geladen.bewohner[6].gedaechtnis)


def test_verlauf_mit_gedaechtnis_wiederholbar(tmp_path: Path):
    Simulation(welt()).laufen(60 * TAG, tmp_path / "a.db")
    b = tmp_path / "b.db"
    Simulation(welt()).laufen(30 * TAG, b)
    Simulation(laden(b)).laufen(30 * TAG, b)
    assert laden(b) == laden(tmp_path / "a.db")


# --- Auswahl -------------------------------------------------------------------------------


def erinnerung(tick, text, wichtigkeit=3):
    return Erinnerung(tick=tick, art="test", text=text, wichtigkeit=wichtigkeit)


def test_auswahl_bevorzugt_frisches_wichtiges_und_passendes():
    w = welt()
    w.tick = 100 * TAG
    b = w.bewohner[6]
    b.gedaechtnis = [erinnerung(t * TAG, f"Belangloses am Tag {t}", 2) for t in range(100)]
    b.gedaechtnis.insert(10, erinnerung(10 * TAG, "Alrik hat mich beim Holzhacken verletzt.", 9))
    b.gedaechtnis.insert(20, erinnerung(20 * TAG, "Alrik teilte sein Brot mit mir.", 3))
    auswahl = gd.auswaehlen(w, b, ["Alrik"], anzahl=6)
    texte_ = [e.text for e in auswahl]
    assert "Alrik hat mich beim Holzhacken verletzt." in texte_  # wichtig und passend
    assert "Alrik teilte sein Brot mit mir." in texte_  # alt, unwichtig, aber passend
    assert "Belangloses am Tag 99" in texte_  # frisch
    assert [e.tick for e in auswahl] == sorted(e.tick for e in auswahl)  # zeitlich geordnet
    assert len(auswahl) == 6


def test_als_text():
    w = welt()
    w.tick = 5 * TAG
    text = gd.als_text(w, [erinnerung(5 * TAG, "A"), erinnerung(4 * TAG, "B"), erinnerung(0, "C")])
    assert text.splitlines() == ["- (heute, nachts) A", "- (gestern, nachts) B", "- (vor 5 Tagen, nachts) C"]
    # Tage nach dem Kalender: um 5 Uhr war 21 Uhr am Vorabend „gestern“, nicht „heute“
    w.tick = 5 * TAG + 5
    assert gd.als_text(w, [erinnerung(4 * TAG + 21, "D"), erinnerung(5 * TAG + 1, "E")]).splitlines() == [
        "- (gestern, abends) D", "- (heute, nachts) E"]


def test_kommandozeile_zeigt_erinnerungen(tmp_path: Path, capsys):
    db = str(tmp_path / "w.db")
    main(["neu", "--datei", db])
    main(["lauf", "--datei", db, "--tage", "40"])
    capsys.readouterr()
    assert main(["bewohner", "6", "--datei", db, "--erinnerungen", "40"]) == 0
    ausgabe = capsys.readouterr().out
    assert "Erinnerungen" in ausgabe and "Die Welt Eden entsteht" in ausgabe


def test_hoechstens_zwei_rueckblicke_in_der_auswahl():
    w = welt()
    b = w.bewohner[6]
    w.tick = 10 * TAG
    for i in range(6):
        gd.merken(w, b, Erinnerung(tick=w.tick - i, art="rueckblick", text=f"Rückblick {i}", wichtigkeit=9))
    gd.merken(w, b, Erinnerung(tick=w.tick - 30, art="feld", text="Feld bestellt.", wichtigkeit=2))
    auswahl = gd.auswaehlen(w, b, anzahl=4)
    assert sum(e.art == "rueckblick" for e in auswahl) == gd.RUECKBLICKE_MAX == 2
    assert "Feld bestellt." in [e.text for e in auswahl]


def test_nach_dem_rueckblick_bleibt_nur_behaltenes():
    w = welt()
    b = w.bewohner[6]
    b.gedaechtnis.clear()
    gd.merken(w, b, Erinnerung(tick=5, art="feld", text="Vor der Umstellung.", wichtigkeit=3))
    w.aufzeichnungen["behalten_ab"] = TAG
    w.tick = TAG + 10
    gd.merken(w, b, Erinnerung(tick=w.tick, art="gedanke", text="Ich dachte: „Nichts.“", wichtigkeit=3))
    gd.merken(w, b, Erinnerung(tick=w.tick, art="geben", text="Alrik gibt mir 2 Holz.", wichtigkeit=3))
    # vor dem ersten Rückblick ist alles da
    assert len(gd.auswaehlen(w, b, anzahl=10)) == 3
    # Rückblick um 21 Uhr: behalten wird nur die Gabe
    gd.merken(w, b, Erinnerung(tick=TAG + 10, art=gd.BEHALTEN, text="Alrik gibt mir 2 Holz.", wichtigkeit=7))
    gd.merken(w, b, Erinnerung(tick=TAG + 21, art="rueckblick", text="Rückblick: gut.", wichtigkeit=5))
    w.tick = TAG + 22
    gd.merken(w, b, Erinnerung(tick=w.tick, art="unfall", text="Nach dem Rückblick.", wichtigkeit=3))
    texte_ = [e.text for e in gd.auswaehlen(w, b, anzahl=10)]
    assert texte_ == ["Vor der Umstellung.", "Alrik gibt mir 2 Holz.", "Rückblick: gut.", "Nach dem Rückblick."]
    assert [e.text for e in gd.seit_rueckblick(w, b)] == ["Nach dem Rückblick."]


def test_aufzeichnungen_werden_gespeichert(tmp_path: Path):
    w = welt()
    w.aufzeichnungen["behalten_ab"] = 123
    speichern(w, tmp_path / "w.db")
    assert laden(tmp_path / "w.db").aufzeichnungen == {"behalten_ab": 123}
