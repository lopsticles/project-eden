"""Versammlungen und Dorfregeln (Phase 6.3).

Jeder KI-Bewohner kann im Tagesplan oder bei einem Anlass eine Versammlung einberufen (Ort,
Stunde, Anliegen). Das ganze Dorf erfährt davon; wer kommen will, sagt `"teilnehmen": true` und
geht zur Stunde hin. Wer zu Beginn dort ist (wach, mit Sprachmodell), ist dabei.

Ablauf, je Runde ein Tick:
  1. Vorschlag  – der Einberufer spricht und kann eine Regel vorschlagen oder eine aufheben
  2. Aussprache – jeder andere sagt etwas dazu
  3. Abstimmung – ja/nein/Enthaltung; angenommen bei Mehrheit der Anwesenden

Beschlossene Regeln sind Text in der Welt (`welt.regeln`) und stehen in den Anfragen aller
Bewohner. Die Welt setzt keine Regel durch – befolgen, brechen, ahnden ist Sache der Bewohner.
Auch Ämter und Aufgaben („Ludwig verteilt das Lager“) sind einfach Regeln; wer darin genannt ist,
sieht „(betrifft dich)“.

Seit Dezember 2026 (nach der Testwoche) kann eine Versammlung außerdem beschließen, was die Welt
gleich ausführt – nur, was auch ein Einzelner tun dürfte, im Namen des Dorfes:
  verteilen – aus dem Lager an alle oder an Genannte, je Person eine Menge (so weit es reicht)
  bauen     – eine Baustelle, die allen gehört; daran bauen kann dann jeder
"""

from __future__ import annotations

import difflib
import math
import re
from collections.abc import Callable
from typing import Any

from eden.gateway.anbieter import Anfrage
from eden.simulation import aemter, bauen, gedaechtnis, kalender, lagerbuch, wege
from eden.simulation.gespraeche import meinungen_text, person
from eden.simulation.modell import Bewohner, Erinnerung, Welt

FRUEHESTENS, SPAETESTENS = 8, 20  # Stunde des Beginns
NAH = 3.0  # Felder um den Ort: wer hier ist, ist dabei
# So lange wartet eine Versammlung, solange noch keine zwei da sind oder Zugesagte unterwegs sind;
# wer bis zur Abstimmung ankommt, ist dabei. Neue Welt 09.12.2026: 11 von 12 sagten zu, die Zusagen
# trafen aber erst zur Anfangsstunde ein (wer um 7 Uhr noch schläft, erfährt es erst um 8) und wurden
# eine Stunde später verbucht – gezählt wurde nur, wer schon dastand. Zwei Stunden: eine fürs
# Verbuchen der Zusagen, eine für den Weg.
WARTEN_STUNDEN = 2
REGELN_MAX = 20  # gleichzeitig geltende Regeln
# Dez. 2026: Alle befolgten jede Regel sofort, auch wenn nur 2 von 12 sie beschlossen hatten – die
# Liste klang wie ein Naturgesetz. Regeln sind Absprachen; die Welt setzt keine durch.
REGELN_KOPF = ("Dorfregeln – Absprachen, beschlossen auf Versammlungen. Niemand zwingt dich: Du kannst dich "
               "daran halten, dich offen weigern oder eine Versammlung einberufen, um eine Regel zu ändern "
               "oder aufzuheben. Ob dir eine Regel gerecht vorkommt, entscheidest du selbst:")
# Versammlungen am selben Ort, deren Beginn so nah beieinander liegt, gelten als gleichzeitig: die
# Einberufer erfahren voneinander und können absagen (Testwelt 54644, Tag 43: alle Morgenpläne werden
# zugleich gefragt – zehn riefen ein, sechs davon für 8 Uhr am Lagerfeuer, keiner wusste vom anderen)
ZEITGLEICH_STUNDEN = 3
# Länge einer Regel (Zeichen), steht auch im Prompt – bis Dez. 2026: 200, still gekürzt (Testwelt 54644:
# Regeln 17, 18 endeten mitten im Satz)
REGEL_ZEICHEN = 300
# Regeln, die nur für einen Tag gemeint sind („Für Arnolds Haus darf heute …“), laufen um Mitternacht
# aus. Welt 54644, Tag 79: 9 der 20 geltenden Regeln waren solche alten Tagesregeln – niemand hob sie
# auf, und neue Regeln scheiterten an REGELN_MAX.
TAGESREGEL = re.compile(r"\b(heute|heutigen?|diesen Tag|Mitternacht)\b", re.IGNORECASE)
# … und solche bis morgen („Wer bis morgen Mittag nicht vier Scheite schlägt …“, Welt 54644, Tag 85–91:
# Regeln 30, 35, 37 blieben stehen). Nur klein geschrieben: „jeden Morgen“ ist keine Frist.
MORGENREGEL = re.compile(r"\b(morgen|morgigen?)\b")
BEENDETE_BEHALTEN = 10
STIMMEN = ("ja", "nein", "enthaltung")
FELD_TEXT = ('"einberufen": {"anliegen": "worum es geht", "ort": "Ort", "stunde": Stunde} – nur wenn du selbst '
             'eine neue Versammlung einberufen willst, sonst null')


def _text(wert: Any, laenge: int = 240) -> str:
    return str(wert).strip().strip("„“\"")[:laenge] if isinstance(wert, str | int | float) else ""


def _satz(wert: Any, laenge: int) -> str:
    """Wie `_text`, aber zu Langes endet an einer Wortgrenze mit „…“ – Testwelt 54644, Dez. 2026:
    Regel 15 endete mitten im Wort („… ohne diese Anmeldung dar“)."""
    text = _text(wert, 10_000)
    if len(text) <= laenge:
        return text
    kurz = text[:laenge - 1].rsplit(" ", 1)[0].rstrip(" ,;:–-")
    return kurz + "…"


def _stunde(welt: Welt, tick: int) -> int:
    return kalender.zeitpunkt(tick, welt.ticks_pro_tag).stunde


def aktive_regeln(welt: Welt) -> list[dict[str, Any]]:
    return [r for r in welt.regeln if r.get("aufgehoben") is None]


def gilt_tage(r: dict[str, Any]) -> int | None:
    """Wie viele Tage nach dem Beschluss eine befristete Regel noch gilt (0 = nur am selben Tag);
    None = unbefristet."""
    if MORGENREGEL.search(r["text"]):
        return 1
    if TAGESREGEL.search(r["text"]):
        return 0
    return None


def ist_tagesregel(r: dict[str, Any]) -> bool:
    return gilt_tage(r) is not None


def _letzter_tag(welt: Welt, r: dict[str, Any]) -> int | None:
    tage = gilt_tage(r)
    return None if tage is None else r["tick"] // welt.ticks_pro_tag + tage


def tagesregeln_auslaufen(welt: Welt) -> list[int]:
    """Tagesregeln von gestern und früher gelten nicht mehr (aufgehoben, mit Hinweis „ausgelaufen“)."""
    tpt = welt.ticks_pro_tag
    heute = welt.tick // tpt
    alt = [r for r in aktive_regeln(welt) if (letzter := _letzter_tag(welt, r)) is not None and letzter < heute]
    for r in alt:
        r["aufgehoben"] = welt.tick
        r["ausgelaufen"] = True
    if alt:
        liste = ", ".join(f"{r['id']} (Tag {r['tick'] // tpt + 1})" for r in alt)
        welt.melde("regel", f"Ausgelaufen – galten nur bis zu ihrer Frist: Dorfregel {liste}.", (),
                   regeln=[r["id"] for r in alt], ausgelaufen=True)
    return [r["id"] for r in alt]


def _betrifft(text: str, b: Bewohner | None) -> bool:
    return b is not None and re.search(rf"\b{re.escape(b.name)}s?\b", text) is not None


def beteiligung(welt: Welt, v: dict[str, Any]) -> dict[str, Any]:
    """Wer eine Regel beschlossen hat: Ja-Stimmen, Anwesende (Namen), Bewohner insgesamt."""
    ja = _ausgang(v, "regel")[0]
    namen = [welt.bewohner[i].name for i in v["teilnehmer"] if i in welt.bewohner]
    lebend = sum(1 for x in welt.bewohner.values() if x.lebendig)
    return {"ja": ja, "anwesend": namen, "lebend": lebend}


def beteiligung_text(welt: Welt, r: dict[str, Any]) -> str:
    """„beschlossen mit 2 Ja-Stimmen; anwesend waren 2 von 12 (Edda, Tilde)“ – ältere Regeln ohne
    gespeicherte Beteiligung: aus der Versammlung, wenn sie noch da ist, sonst leer."""
    bt = r.get("beteiligung")
    if bt is None:
        v = next((x for x in welt.versammlungen if x["id"] == r.get("versammlung")), None)
        if v is None or not v.get("teilnehmer"):
            return ""
        bt = {"ja": _ausgang(v, "regel")[0],
              "anwesend": [welt.bewohner[i].name for i in v["teilnehmer"] if i in welt.bewohner],
              "lebend": None}
    von = f" von {bt['lebend']}" if bt.get("lebend") else ""
    return (f"beschlossen mit {bt['ja']} Ja-Stimme{'n' if bt['ja'] != 1 else ''}; anwesend waren "
            f"{len(bt['anwesend'])}{von} ({', '.join(bt['anwesend'])})")


def regeln_text(welt: Welt, b: Bewohner | None = None, neu_seit: int | None = None) -> str:
    """`neu_seit`: Regeln, die danach beschlossen wurden, sind als neu markiert (z. B. seit der
    Einladung zu einer Versammlung, deren Anliegen am Morgen formuliert wurde – Dez. 2026: zwei
    fast gleiche Regeln, weil das zweite Anliegen vor der ersten Regel entstand)."""
    regeln = aktive_regeln(welt)
    if not regeln:
        return "Dorfregeln: keine."
    tpt = welt.ticks_pro_tag
    zeilen = [f"{r['id']}. {r['text']} (seit Tag {r['tick'] // tpt + 1}, {_stunde(welt, r['tick'])} Uhr"
              + (f"; {b_text}" if (b_text := beteiligung_text(welt, r)) else "")
              + (", neu seit der Einladung zu dieser Versammlung" if neu_seit is not None and r["tick"] > neu_seit
                 else "") + ")"
              + _frist_text(welt, r)
              + (" (betrifft dich)" if _betrifft(r["text"], b) else "") for r in regeln]
    return REGELN_KOPF + "\n" + "\n".join(zeilen)


def _frist_text(welt: Welt, r: dict[str, Any]) -> str:
    letzter = _letzter_tag(welt, r)
    if letzter is None:
        return ""
    return " (gilt nur heute)" if letzter <= welt.tick // welt.ticks_pro_tag else " (gilt bis morgen)"


def angekuendigt(welt: Welt) -> list[dict[str, Any]]:
    """Heute noch bevorstehende Versammlungen."""
    tag = welt.tick // welt.ticks_pro_tag
    return [v for v in welt.versammlungen
            if v["stand"] == "angekuendigt" and v["start"] // welt.ticks_pro_tag == tag]


def ankuendigungen_text(welt: Welt, b: Bewohner | None = None) -> str:
    zeilen = []
    for v in angekuendigt(welt):
        name = welt.bewohner[v["einberufer"]].name if v["einberufer"] in welt.bewohner else "?"
        if b is not None and v["einberufer"] == b.id:
            name = "du"
        hinweis = aemter.stein_hinweis(welt, v["anliegen"])
        zeilen.append(f"- {_stunde(welt, v['start'])} Uhr, {welt.orte[v['ort']].name}: {name} – {v['anliegen']}"
                      + (f" ({hinweis[:-1]})" if hinweis else ""))
    return ("Heute angekündigte Versammlungen:\n" + "\n".join(zeilen)) if zeilen else ""


def eigene(welt: Welt, b: Bewohner) -> dict[str, Any] | None:
    """Die heute angekündigte Versammlung, die `b` einberufen hat."""
    return next((v for v in angekuendigt(welt) if v["einberufer"] == b.id), None)


def felder_text(welt: Welt, b: Bewohner | None = None) -> str:
    """JSON-Felder für Tagesplan und Anlass."""
    return (FELD_TEXT + (', "teilnehmen": true oder false' if angekuendigt(welt) else "")
            + (', "absagen": true, wenn du deine angekündigte Versammlung absagen willst, sonst null'
               if b is not None and eigene(welt, b) else ""))


def zeitgleich(welt: Welt, v: dict[str, Any]) -> list[dict[str, Any]]:
    """Andere heute angekündigte Versammlungen am selben Ort, die fast zur selben Zeit beginnen."""
    nah = ZEITGLEICH_STUNDEN * welt.ticks_pro_tag // 24
    return [x for x in angekuendigt(welt) if x is not v and x["ort"] == v["ort"] and abs(x["start"] - v["start"]) < nah]


def naechste_faellig(welt: Welt, v: dict[str, Any]) -> dict[str, Any] | None:
    """Eine später angesetzte Versammlung am selben Ort, deren Stunde schon gekommen ist (noch
    angekündigt oder schon laufend). Testwelt 54644, Tag 44: Balduins 8-Uhr-Versammlung wartete,
    weil alle bei Tilde saßen, begann um 10 Uhr und nahm alle mit, die am Lagerfeuer standen –
    Juttas 10-Uhr-Versammlung, zu der fast alle (auch Balduin) wollten, fiel deshalb aus."""
    tag = welt.tick // welt.ticks_pro_tag
    return next((x for x in sorted(welt.versammlungen, key=lambda x: (x["start"], x["id"]))
                 if x is not v and x["ort"] == v["ort"] and x["stand"] in ("angekuendigt", "laeuft")
                 and x["start"] // welt.ticks_pro_tag == tag and v["start"] < x["start"] <= welt.tick), None)


def zeitgleich_melden(welt: Welt) -> None:
    """Jeder Einberufer erfährt einmal, welche Versammlungen fast zur selben Zeit am selben Ort
    angekündigt sind (und noch einmal, wenn neue dazukommen). Die Welt legt nichts zusammen."""
    for v in sorted(angekuendigt(welt), key=lambda x: x["id"]):
        andere = zeitgleich(welt, v)
        neu = [x for x in andere if x["id"] not in v.get("zeitgleich_gemeldet", [])]
        if not neu or v["einberufer"] not in welt.bewohner:
            continue
        v["zeitgleich_gemeldet"] = sorted({*v.get("zeitgleich_gemeldet", []), *(x["id"] for x in andere)})
        name = welt.bewohner[v["einberufer"]].name
        liste = "; ".join(f"{_stunde(welt, x['start'])} Uhr {welt.bewohner[x['einberufer']].name} – {x['anliegen']}"
                          for x in sorted(andere, key=lambda x: (x["start"], x["id"])) if x["einberufer"] in welt.bewohner)
        welt.melde("versammlung", f"Fast zur selben Zeit wie die Versammlung von {name} ({_stunde(welt, v['start'])} "
                                  f"Uhr, {welt.orte[v['ort']].name}) sind dort angekündigt: {liste}",
                   (v["einberufer"],), id=v["id"], stand="zeitgleich")


def absagen(welt: Welt, b: Bewohner) -> str:
    """Die eigene angekündigte Versammlung absagen. Liefert einen Grund, wenn es keine gibt."""
    v = eigene(welt, b)
    if v is None:
        return "Ich wollte meine Versammlung absagen, aber ich habe heute keine angekündigt."
    v["stand"] = "abgesagt"
    zugesagt = [x.id for x in sorted(welt.bewohner.values(), key=lambda x: x.id)
                if x.lebendig and x.id != b.id and v["id"] in gebucht(x.plan)]
    welt.melde("versammlung", f"{b.name} sagt die Versammlung um {_stunde(welt, v['start'])} Uhr "
                              f"({welt.orte[v['ort']].name}) ab: {v['anliegen']}",
               (b.id, *zugesagt), id=v["id"], stand="abgesagt")
    return ""


def angebot_text(welt: Welt) -> str:
    return (f"Versammlung (\"einberufen\"): du kannst das Dorf für heute zusammenrufen (Stunde "
            f"{FRUEHESTENS}–{SPAETESTENS}), um etwas zu besprechen, Regeln vorzuschlagen oder aufzuheben, "
            "Vorräte aus dem Lager zu verteilen oder einen Bau für alle zu beginnen."
            + (" Zu einer angekündigten gehst du mit \"teilnehmen\": true." if angekuendigt(welt) else ""))


def aus_antwort(welt: Welt, b: Bewohner, daten: dict[str, Any] | None, teilnehmen: bool = True,
                zu: int | None = None) -> None:
    """Einberufen und/oder teilnehmen – aus einer Tagesplan- oder Anlass-Antwort.

    `zu`: die Versammlung, um deren Ankündigung es im Anlass ging."""
    if not isinstance(daten, dict):
        return
    if str(daten.get("absagen")).strip().lower() in ("true", "ja", "1"):
        grund = absagen(welt, b)
        if grund:
            gedaechtnis.merken(welt, b, Erinnerung(tick=welt.tick, art="abgelehnt", text=grund, wichtigkeit=4))
    neu = daten.get("einberufen", daten.get("versammlung"))
    if isinstance(neu, dict):
        grund = einberufen(welt, b, neu)
        if grund:
            gedaechtnis.merken(welt, b, Erinnerung(tick=welt.tick, art="abgelehnt", text=grund, wichtigkeit=4))
    if teilnehmen:
        teilnehmen_aus(welt, b, daten, zu)


def gebucht(plan: dict[str, Any]) -> list[int]:
    """Versammlungen, zu denen der Bewohner heute gehen will (früher eine einzelne Zahl)."""
    ids = plan.get("versammlungen")
    if ids is None:
        ids = [plan["versammlung"]] if isinstance(plan.get("versammlung"), int) else []
    return [i for i in ids if isinstance(i, int)]


def _buchen(b: Bewohner, vid: int, kommen: bool = True) -> None:
    ids = [i for i in gebucht(b.plan) if i != vid] + ([vid] if kommen else [])
    b.plan.pop("versammlung", None)
    b.plan["versammlungen"] = ids


def teilnehmen_aus(welt: Welt, b: Bewohner, daten: dict[str, Any] | None, zu: int | None = None) -> None:
    """„teilnehmen“: zu einer heute angekündigten Versammlung gehen – oder doch nicht.

    Kam die Antwort auf die Ankündigung einer bestimmten Versammlung (`zu`), gilt sie genau dieser;
    ein späteres Nein hebt ein früheres Ja auf. Ohne Bezug (Tagesplan) gilt ein Ja allen heute
    angekündigten. Früher ging jedes Ja an die zuerst angekündigte Versammlung des Tages – eine
    zweite am selben Tag konnte niemand besuchen (Dauerbetrieb, Tag 191: Ludwig, 2 anwesend)."""
    if not isinstance(daten, dict) or b.plan.get("tag") != welt.tick // welt.ticks_pro_tag:
        return
    wert = str(daten.get("teilnehmen")).strip().lower()
    ja, nein = wert in ("true", "ja", "1"), wert in ("false", "nein", "0")
    offen = {v["id"]: v for v in angekuendigt(welt)}
    if zu is not None:
        v = offen.get(zu)
        if v is not None and (ja or (nein and v["einberufer"] != b.id)):
            _buchen(b, zu, ja)
    elif ja:
        for vid in offen:
            _buchen(b, vid)


def einberufen(welt: Welt, b: Bewohner, daten: dict[str, Any]) -> str:
    """Eine Versammlung ankündigen. Liefert einen Grund, wenn es nicht geht (sonst "")."""
    anliegen = _satz(daten.get("anliegen"), 200)
    if not anliegen:
        return "Ich wollte eine Versammlung einberufen, wusste aber nicht, worüber."
    tag = welt.tick // welt.ticks_pro_tag
    if any(v["einberufer"] == b.id and v["start"] // welt.ticks_pro_tag == tag for v in welt.versammlungen):
        return "Ich habe heute schon eine Versammlung einberufen."
    orte = {o.name.lower(): o for o in welt.orte.values()}
    ort = orte.get(_text(daten.get("ort"), 40).lower()) or next(
        (o for o in welt.orte.values() if o.art == "schlafplatz"), None)
    if ort is None:
        return "Es gibt keinen Ort für eine Versammlung."
    jetzt = _stunde(welt, welt.tick)
    try:
        stunde = int(float(str(daten.get("stunde")).split(":")[0]))
    except (TypeError, ValueError):
        stunde = max(FRUEHESTENS, jetzt + 2)
    stunde = max(stunde, FRUEHESTENS, jetzt + 1)
    if stunde > SPAETESTENS:
        return "Ich wollte eine Versammlung einberufen, aber heute ist es dafür zu spät."
    start = tag * welt.ticks_pro_tag + stunde * welt.ticks_pro_tag // 24
    v = {"id": _naechste_id(welt), "einberufer": b.id, "ort": ort.id,
         "start": start, "einberufen": welt.tick, "anliegen": anliegen, "stand": "angekuendigt", "teilnehmer": [], "runde": None,
         "reden": [], "vorschlag": None, "aufheben": None, "stimmen": {}}
    welt.versammlungen.append(v)
    if b.plan.get("tag") == tag:
        _buchen(b, v["id"])
    welt.melde("versammlung", f"{b.name} ruft für {stunde} Uhr eine Versammlung ein ({ort.name}): {anliegen}",
               (b.id,), id=v["id"], stand="einberufen", ort=ort.id, stunde=stunde)
    return ""


def _naechste_id(welt: Welt) -> int:
    # IDs laufen weiter, auch wenn alte Versammlungen aus der Liste fallen (in den Regeln notiert)
    return max([0, *(x["id"] for x in welt.versammlungen), *(r.get("versammlung", 0) for r in welt.regeln)]) + 1


def vorlauf(welt: Welt, b: Bewohner, ort: Any) -> int:
    """Ticks vor Beginn, zu denen man losgehen muss: Gehzeit nach Weglänge plus eine Stunde Puffer.

    Pauschal „eine Stunde vorher“ reichte nicht: wer weiter als 6 Felder entfernt arbeitete, kam zu
    spät – und der Einberufer verpasste so seine eigene Versammlung."""
    from eden.simulation.handeln import MINUTEN_PRO_FELD  # handeln importiert dieses Modul
    stunde = max(1, welt.ticks_pro_tag // 24)
    if ort is None:
        return stunde
    felder = wege.schritte_bis(welt.karte, (b.x, b.y), (ort.x, ort.y))
    if felder >= wege.UNERREICHBAR:
        return stunde
    minuten_pro_tick = 24 * 60 // welt.ticks_pro_tag
    return math.ceil(max(0, felder - int(NAH)) * MINUTEN_PRO_FELD / minuten_pro_tick) + stunde


def wohin(welt: Welt, b: Bewohner, plan: dict[str, Any]) -> tuple[Any, bool] | None:
    """Für handeln.py: Ort, an dem der Bewohner jetzt sein will (und ob die Versammlung läuft)."""
    ids = gebucht(plan)
    for v in sorted(welt.versammlungen, key=lambda x: x.get("start", 0)):
        if v["stand"] == "laeuft" and b.id in v["teilnehmer"]:
            return welt.orte.get(v["ort"]), True
        if v["stand"] == "laeuft" and v["id"] in ids and v["runde"] != "abstimmung":
            return welt.orte.get(v["ort"]), False  # zugesagt, kommt nach
        if v["stand"] == "angekuendigt" and v["id"] in ids:
            ort = welt.orte.get(v["ort"])
            if welt.tick >= v["start"] - vorlauf(welt, b, ort):  # rechtzeitig losgehen, je nach Weg
                return ort, False
    return None


# --- Anfragen -------------------------------------------------------------------------------


def _an_text(welt: Welt, an: list[int] | None) -> str:
    return "alle" if not an else ", ".join(welt.bewohner[i].name for i in an if i in welt.bewohner)


def _teile(welt: Welt, v: dict[str, Any]) -> list[tuple[str, str]]:
    """Worüber abgestimmt wird, je Punkt: [("regel" | "verteilen" | "bauen", Text)].

    Jeder Punkt wird einzeln abgestimmt (Testwelt 54644, Dez. 2026: Regel und Bau standen in einer
    Abstimmung – wer den Bau wollte, nahm auch eine fast gleiche Regel an)."""
    alte = next((r for r in welt.regeln if r["id"] == v.get("aufheben")), None)
    teile = []
    if v.get("vorschlag") and alte:
        teile.append(("regel", f"Regel {alte['id']} („{alte['text']}“) ersetzen durch: „{v['vorschlag']}“"))
    elif v.get("vorschlag"):
        aehnlich = aehnliche_regel(welt, v["vorschlag"])
        teile.append(("regel", f"neue Dorfregel: „{v['vorschlag']}“"
                      + (f" (fast gleich lautet schon die geltende Regel {aehnlich['id']} – doppelt wird sie "
                         "nicht aufgenommen)" if aehnlich else "")))
    elif alte:
        teile.append(("regel", f"Regel {alte['id']} („{alte['text']}“) aufheben"))
    if (vt := v.get("verteilen")):
        wie_viele = len(vt["an"]) if vt["an"] else sum(1 for x in welt.bewohner.values() if x.lebendig)
        knapp = aemter.zu_wenig(welt, vt["ware"], vt["je"] * wie_viele)
        teile.append(("verteilen", (f"aus dem Lager verteilen: je {vt['je']:g} {WARE_NAME[vt['ware']]} an "
                                   f"{_an_text(welt, vt['an'])}" + (f" – {knapp}" if knapp else ""))))
    if (bau := v.get("bauen")):
        da = bauen.gleichnamig(welt, bau["name"])
        teile.append(("bauen", f"einen Bau für alle beginnen: {bau['name'] or bau['art']} ({bau['art']}"
                               + (f", bei {bau['wo']}" if bau.get("wo") else "") + ")"
                               + (f" – {_schon_da(da)}" if da is not None else "")))
    if (amt := v.get("amt")):
        teile.append(("amt", aemter.teil_text(welt, amt)))
    return teile


def _schon_da(ort: Any) -> str:
    stand = "fertig" if bauen.ist_fertig(ort) else f"eine Baustelle, zu {bauen.fortschritt(ort):.0%} gebaut"
    return f"{ort.name} gibt es schon ({ort.art}, {stand})"


def _beschluss(welt: Welt, v: dict[str, Any]) -> str:
    return "; ".join(text for _, text in _teile(welt, v))


TEIL_NAME = {"regel": "die Regel", "verteilen": "das Verteilen", "bauen": "den Bau", "amt": "das Amt"}


def _stimme(v: dict[str, Any], i: int, teil: str) -> str | None:
    """Eine Stimme gilt allen Punkten (ein Wort) oder je Punkt (ältere Versammlungen: immer ein Wort)."""
    s = v["stimmen"].get(str(i))
    return s.get(teil) if isinstance(s, dict) else s


def _ausgang(v: dict[str, Any], teil: str) -> tuple[int, int, int, bool]:
    """(ja, nein, ohne Stimme, angenommen) für einen Punkt."""
    stimmen = [_stimme(v, i, teil) for i in v["teilnehmer"]]
    ja, nein = stimmen.count("ja"), stimmen.count("nein")
    return ja, nein, len(v["teilnehmer"]) - ja - nein, ja > len(v["teilnehmer"]) / 2


AEHNLICH_AB = 0.8  # Anteil gleicher Zeichenfolgen (difflib), ab dem zwei Regeln „fast gleich“ lauten


def aehnliche_regel(welt: Welt, text: str) -> dict[str, Any] | None:
    """Geltende Regel mit fast gleichem Wortlaut – eine Tatsache, die jeder sähe, der beide liest."""
    def mass(r: dict[str, Any]) -> float:
        return _aehnlichkeit(r["text"], text)
    beste = max(aktive_regeln(welt), key=mass, default=None)
    return beste if beste is not None and mass(beste) >= AEHNLICH_AB else None


def _aehnlichkeit(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, a.lower(), b.lower()).ratio()


def fast_gleich(a: str, b: str) -> bool:
    return _aehnlichkeit(a, b) >= AEHNLICH_AB


WARE_NAME = {"nahrung": "Nahrung", "holz": "Holz", "stein": "Stein", "werkzeug": "Werkzeug"}
VERTEILEN_JE_MAX = 500.0


def _namen(welt: Welt, wert: Any) -> list[int] | None:
    """„alle“ (oder nichts) → None; sonst die genannten Lebenden (leer, wenn niemand erkannt)."""
    teile = wert if isinstance(wert, list) else re.split(r",|\bund\b|/", _text(wert, 300))
    teile = [_text(t, 40).lower() for t in teile if _text(t, 40)]
    if not teile or any(t in ("alle", "jeder", "jeden", "allen", "dorf") for t in teile):
        return None
    namen = {x.name.lower(): x.id for x in welt.bewohner.values() if x.lebendig}
    return sorted({namen[t] for t in teile if t in namen})


def _verteilen_aus(welt: Welt, daten: Any) -> dict[str, Any] | None:
    if not isinstance(daten, dict):
        return None
    ware = _text(daten.get("ware"), 20).lower()
    ware = {"essen": "nahrung", "steine": "stein", "brennholz": "holz"}.get(ware, ware)
    try:
        je = round(min(VERTEILEN_JE_MAX, float(str(daten.get("je", daten.get("menge"))).replace(",", "."))), 1)
    except (TypeError, ValueError):
        return None
    an = _namen(welt, daten.get("an"))
    if ware not in WARE_NAME or je <= 0 or an == []:
        return None
    return {"ware": ware, "je": je, "an": an}


def _bauen_aus(daten: Any) -> dict[str, Any] | None:
    if not isinstance(daten, dict) or bauen.bauart(daten.get("art")) is None:
        return None
    return {"art": bauen.bauart(daten.get("art")).name, "name": _text(daten.get("name"), 40),
            "wo": _text(daten.get("wo"), 40)}


def _kopf(welt: Welt, v: dict[str, Any], b: Bewohner) -> str:
    z = kalender.zeitpunkt(welt.tick, welt.ticks_pro_tag)
    namen = ", ".join(welt.bewohner[i].name for i in v["teilnehmer"] if i != b.id)
    einberufer = welt.bewohner[v["einberufer"]].name
    erinnerungen = gedaechtnis.auswaehlen(welt, b, [v["anliegen"]], anzahl=6)
    return (f"Es ist {z.stunde} Uhr, Tag {z.tag_im_jahr} im {z.jahreszeit}, Jahr {z.jahr}. "
            f"Versammlung ({welt.orte[v['ort']].name}), einberufen von "
            f"{'dir' if b.id == v['einberufer'] else einberufer}: {v['anliegen']}\n"
            + (f"{hinweis}\n" if (hinweis := aemter.stein_hinweis(welt, v["anliegen"])) else "")
            + (f"{sw}\n" if (sw := aemter.freigeben_text(welt, b)) and "stein" in v["anliegen"].lower() else "")
            + f"Außer dir sind da: {namen}.\n"
            + (f"Wie du zu ihnen stehst:\n{m}\n" if (m := meinungen_text(welt, b, notiz=False, nur=v["teilnehmer"]))
               else "")
            + f"{regeln_text(welt, b, neu_seit=v.get('einberufen'))}\n"
            f"Woran du dich erinnerst:\n{gedaechtnis.als_text(welt, erinnerungen) or '- (nichts Besonderes)'}\n")


def _stimmen_text(welt: Welt, v: dict[str, Any]) -> str:
    """„Abgestimmt per Handzeichen – ja: Otto, Emma; nein: Berta; ohne Stimme: Cedric.“
    Bei mehreren Punkten je Punkt: „… – über die Regel: ja: …; über den Bau: ja: …“."""
    teile = [t for t, _ in v.get("teile") or [("alles", "")]]
    saetze = []
    for teil in teile:
        je: dict[str, list[str]] = {"ja": [], "nein": [], "ohne Stimme": []}
        for i in v["teilnehmer"]:
            s = _stimme(v, i, teil)
            je[s if s in ("ja", "nein") else "ohne Stimme"].append(welt.bewohner[i].name)
        satz = "; ".join(f"{k}: {', '.join(n)}" for k, n in je.items() if n)
        saetze.append(f"über {TEIL_NAME[teil]}: {satz}" if len(teile) > 1 else satz)
    return "Abgestimmt per Handzeichen – " + " | ".join(saetze) + "."


def _reden_text(welt: Welt, v: dict[str, Any]) -> str:
    return "\n".join(f"{welt.bewohner[i].name}: „{t}“" for i, t in v["reden"] if t)


def anfrage(welt: Welt, v: dict[str, Any], b: Bewohner, leitsatz: str = "") -> Anfrage:
    kopf = _kopf(welt, v, b)
    if v["runde"] == "vorschlag":
        frage = ("\nDu eröffnest die Versammlung. Was sagst du – und schlägst du etwas zur Abstimmung vor (eine "
                 "Regel, ihre Aufhebung, eine Verteilung aus dem Lager, einen Bau für alle, ein Amt – oder nichts)?\n"
                 "Antworte als JSON: {\"sagen\": \"was du sagst, 1–3 Sätze\", "
                 f"\"vorschlag\": \"eine Dorfregel in einem Satz, höchstens {REGEL_ZEICHEN} Zeichen, oder null\", "
                 "\"aufheben\": Nummer einer geltenden Dorfregel, oder null, "
                 "\"verteilen\": {\"ware\": \"nahrung|holz|stein|werkzeug\", \"je\": Menge je Person, "
                 "\"an\": \"alle oder Namen\"} oder null, "
                 f"\"bauen\": {{\"art\": \"{'|'.join(bauen.KATALOG)}\", \"name\": \"Name\", "
                 "\"wo\": \"Ort, in dessen Nähe\"} oder null, "
                 "\"amt\": {\"amt\": \"Name des Amtes\", \"wer\": \"Name, oder niemand zum Abschaffen\"} oder null}\n"
                 "Angenommen wird mit Mehrheit der Anwesenden. Eine Regel mit „heute“ gilt nur bis Mitternacht, "
                 "eine mit „morgen“ bis morgen Mitternacht. Eine Regel, die fast gleich schon gilt, wird nicht "
                 "doppelt aufgenommen. "
                 "Verteilt wird gleich aus dem Lager, so weit es "
                 "reicht; ein Bau gehört allen, bauen kann daran jeder. Ein Amt (z. B. Dorfälteste, Heiler, "
                 "Erzählerin) bekommt, wen die Mehrheit wählt – was es bedeutet, entscheidet das Dorf.")
    elif v["runde"] == "aussprache":
        beschluss = _beschluss(welt, v)
        frage = (f"\nBisher gesagt:\n{_reden_text(welt, v)}\n"
                 + (f"Vorgeschlagen: {beschluss}\n" if beschluss else "")
                 + "\nAntworte als JSON: {\"sagen\": \"was du dazu sagst, 1–2 Sätze\"}")
    elif len(teile := _teile(welt, v)) > 1:
        punkte = "\n".join(f"- {teil}: {text}" for teil, text in teile)
        felder = ", ".join(f'"{teil}": "ja|nein|enthaltung"' for teil, _ in teile)
        frage = (f"\nGesagt wurde:\n{_reden_text(welt, v)}\n\nAbgestimmt wird über jeden Punkt einzeln:\n{punkte}\n"
                 f"Antworte als JSON: {{{felder}}}")
    else:
        frage = (f"\nGesagt wurde:\n{_reden_text(welt, v)}\n\nAbgestimmt wird über: {_beschluss(welt, v)}\n"
                 'Antworte als JSON: {"stimme": "ja|nein|enthaltung"}')
    return Anfrage(zweck="versammlung", bewohner=b.id, tick=welt.tick, max_tokens=220,
                   nachrichten=[{"role": "system", "content": person(welt, b, leitsatz)},
                                {"role": "user", "content": kopf + frage}])


# --- Ablauf ---------------------------------------------------------------------------------


class Versammlungen:
    def __init__(self, gateway: Any, ki: dict[str, Any] | None = None) -> None:
        ki = ki or {}
        self.gateway = gateway
        self.warten_s = float(ki.get("warten_s", 5.0))
        self.leitsatz = str(ki.get("leitsatz", ""))
        self.laufend: dict[tuple[int, int], Any] = {}  # (Versammlung, Bewohner) → Zukunft
        self.gestellt: set[tuple[int, str]] = set()  # (Versammlung, Runde): schon gefragt

    def system(self, welt: Welt, modell_fuer: Callable[[Bewohner], str | None]) -> None:
        tagesregeln_auslaufen(welt)
        for v in list(welt.versammlungen):
            if v["stand"] == "angekuendigt" and welt.tick >= v["start"]:
                if (spaeter := naechste_faellig(welt, v)) is not None:
                    self._verdraengt(welt, v, spaeter)
                    continue
                warten = welt.tick < v["start"] + WARTEN_STUNDEN * welt.ticks_pro_tag // 24
                if not (warten and (self._unterwegs(welt, v, modell_fuer) or len(self._da(welt, v, modell_fuer)) < 2)):
                    self._beginnen(welt, v, modell_fuer)
            elif v["stand"] == "laeuft":
                self._weiter(welt, v, modell_fuer)
        zeitgleich_melden(welt)
        beendet = [v for v in welt.versammlungen if v["stand"] in ("beendet", "ausgefallen", "abgesagt")]
        for v in beendet[:-BEENDETE_BEHALTEN]:
            welt.versammlungen.remove(v)

    @staticmethod
    def _da(welt: Welt, v: dict[str, Any], modell_fuer: Callable[[Bewohner], str | None]) -> list[int]:
        """Wer jetzt am Ort ist, wach und nicht auf einer anderen laufenden Versammlung."""
        ort = welt.orte[v["ort"]]
        beschaeftigt = {i for x in welt.versammlungen if x["stand"] == "laeuft" and x is not v
                        for i in x["teilnehmer"]}
        return [b.id for b in sorted(welt.bewohner.values(), key=lambda x: x.id)
                if b.lebendig and b.taetigkeit != "schlafen" and modell_fuer(b) and b.id not in beschaeftigt
                and math.dist((b.x, b.y), (ort.x + 0.5, ort.y + 0.5)) <= NAH]

    def _unterwegs(self, welt: Welt, v: dict[str, Any], modell_fuer: Callable[[Bewohner], str | None]) -> bool:
        """Hat jemand zugesagt, der noch nicht da ist (wach, nicht anderswo versammelt)?"""
        da = set(self._da(welt, v, modell_fuer))
        beschaeftigt = {i for x in welt.versammlungen if x["stand"] == "laeuft" for i in x["teilnehmer"]}
        return any(b.lebendig and b.taetigkeit != "schlafen" and modell_fuer(b) and b.id not in da
                   and b.id not in beschaeftigt and v["id"] in gebucht(b.plan)
                   and b.plan.get("tag") == welt.tick // welt.ticks_pro_tag
                   for b in welt.bewohner.values())

    @staticmethod
    def _verdraengt(welt: Welt, v: dict[str, Any], spaeter: dict[str, Any]) -> None:
        """Eine verspätete Versammlung fällt aus, sobald am selben Ort die nächste angesetzt ist."""
        v["stand"] = "ausgefallen"
        ort = welt.orte[v["ort"]].name
        name = welt.bewohner[v["einberufer"]].name if v["einberufer"] in welt.bewohner else "?"
        andere = welt.bewohner[spaeter["einberufer"]].name if spaeter["einberufer"] in welt.bewohner else "?"
        welt.melde("versammlung", f"Die Versammlung von {name} ({ort}, {_stunde(welt, v['start'])} Uhr) findet nicht "
                                  f"statt. Sie hat sich verspätet, und für {_stunde(welt, spaeter['start'])} Uhr ist "
                                  f"dort die Versammlung von {andere} angesetzt.",
                   (v["einberufer"], *(x.id for x in sorted(welt.bewohner.values(), key=lambda x: x.id)
                                       if x.lebendig and x.id != v["einberufer"] and v["id"] in gebucht(x.plan))),
                   id=v["id"], stand="ausgefallen")

    def _beginnen(self, welt: Welt, v: dict[str, Any], modell_fuer: Callable[[Bewohner], str | None]) -> None:
        ort = welt.orte[v["ort"]]
        beschaeftigt = {i for x in welt.versammlungen if x["stand"] == "laeuft" for i in x["teilnehmer"]}
        da = self._da(welt, v, modell_fuer)
        einberufer = welt.bewohner.get(v["einberufer"])
        name = einberufer.name if einberufer else "?"
        if v["einberufer"] not in da or len(da) < 2:
            v["stand"] = "ausgefallen"
            grund = ("Es kam kaum jemand." if v["einberufer"] in da else
                     f"{name} ist auf einer anderen Versammlung." if v["einberufer"] in beschaeftigt
                     else f"{name} ist selbst nicht gekommen.")
            welt.melde("versammlung", f"Die Versammlung von {name} ({ort.name}) findet nicht statt. {grund}",
                       tuple(da), id=v["id"], stand="ausgefallen")
            return
        v.update(stand="laeuft", teilnehmer=da, runde="vorschlag")
        self._fragen(welt, v, [v["einberufer"]], modell_fuer)

    def _fragen(self, welt: Welt, v: dict[str, Any], wer: list[int],
                modell_fuer: Callable[[Bewohner], str | None]) -> None:
        self.gestellt.add((v["id"], v["runde"]))
        for i in wer:
            b = welt.bewohner.get(i)
            modell = modell_fuer(b) if b is not None and b.lebendig else None
            if modell:
                self.laufend[(v["id"], i)] = self.gateway.einreichen(anfrage(welt, v, b, self.leitsatz), modell)

    def _wer(self, v: dict[str, Any]) -> list[int]:
        if v["runde"] == "vorschlag":
            return [v["einberufer"]]
        if v["runde"] == "aussprache":
            gesprochen = {i for i, _ in v["reden"]}
            return [i for i in v["teilnehmer"] if i not in gesprochen]
        return [i for i in v["teilnehmer"] if str(i) not in v["stimmen"]]

    def _weiter(self, welt: Welt, v: dict[str, Any], modell_fuer: Callable[[Bewohner], str | None]) -> None:
        if (v["id"], v["runde"]) not in self.gestellt:  # z. B. nach einem Neustart
            self._fragen(welt, v, self._wer(v), modell_fuer)
            return
        meine = {k: z for k, z in self.laufend.items() if k[0] == v["id"]}
        offen = [z for z in meine.values() if not z.done()]
        if offen:
            self.gateway.warten(offen, self.warten_s)
        for (vid, i), zukunft in sorted(meine.items()):
            del self.laufend[(vid, i)]
            if not zukunft.done():
                continue  # zu spät: diese Stimme fehlt
            antwort = zukunft.result()
            daten = antwort.daten if antwort.erfolg and isinstance(antwort.daten, dict) else {}
            self._antwort(welt, v, i, daten)
        self._naechste_runde(welt, v, modell_fuer)

    def _antwort(self, welt: Welt, v: dict[str, Any], i: int, daten: dict[str, Any]) -> None:
        if v["runde"] == "vorschlag":
            v["reden"].append([i, _satz(daten.get("sagen"), 400)])
            vorschlag = _satz(daten.get("vorschlag"), REGEL_ZEICHEN)
            v["vorschlag"] = vorschlag if vorschlag.lower() not in ("", "null", "none", "nein", "keine") else None
            try:
                nr = int(str(daten.get("aufheben")))
            except (TypeError, ValueError):
                nr = None
            v["aufheben"] = nr if any(r["id"] == nr for r in aktive_regeln(welt)) else None
            v["verteilen"] = _verteilen_aus(welt, daten.get("verteilen"))
            v["bauen"] = _bauen_aus(daten.get("bauen"))
            v["amt"] = aemter.amt_aus(welt, daten.get("amt"))
        elif v["runde"] == "aussprache":
            v["reden"].append([i, _satz(daten.get("sagen"), 300)])
        else:
            def lesen(wert: Any) -> str:
                stimme = _text(wert, 20).lower()
                return stimme if stimme in STIMMEN else "enthaltung"
            teile = [t for t, _ in _teile(welt, v)]
            if len(teile) > 1:  # je Punkt; wer nur „stimme“ sagt, meint alle Punkte
                v["stimmen"][str(i)] = {t: lesen(daten.get(t, daten.get("stimme"))) for t in teile}
            else:
                v["stimmen"][str(i)] = lesen(daten.get("stimme", daten.get(teile[0]) if teile else None))

    def _naechste_runde(self, welt: Welt, v: dict[str, Any], modell_fuer: Callable[[Bewohner], str | None]) -> None:
        if v["runde"] != "abstimmung":  # Nachzügler mit Zusage: reden und stimmen mit
            v["teilnehmer"] += [i for i in self._da(welt, v, modell_fuer)
                                if i not in v["teilnehmer"] and v["id"] in gebucht(welt.bewohner[i].plan)]
        if v["runde"] == "vorschlag" and len(v["teilnehmer"]) > 1:
            v["runde"] = "aussprache"
            self._fragen(welt, v, self._wer(v), modell_fuer)
        elif v["runde"] in ("vorschlag", "aussprache") and _beschluss(welt, v):
            v["runde"] = "abstimmung"
            self._fragen(welt, v, self._wer(v), modell_fuer)
        else:
            self._ende(welt, v)

    def _ende(self, welt: Welt, v: dict[str, Any]) -> None:
        v["stand"] = "beendet"
        ort = welt.orte[v["ort"]].name
        einberufer = welt.bewohner[v["einberufer"]].name
        teile = _teile(welt, v)
        v["teile"] = [[t, text] for t, text in teile]  # festgehalten: was zur Abstimmung stand
        beschluss = "; ".join(text for _, text in teile)
        ausgang = {t: _ausgang(v, t) for t, _ in teile}
        angenommen = any(a[3] for a in ausgang.values())
        ergebnis = ("Abstimmung " + ("über " if len(teile) == 1 else "je Punkt – ") + "; ".join(
            f"{text}: {ausgang[t][0]} ja, {ausgang[t][1]} nein, {ausgang[t][2]} ohne Stimme – "
            + ("angenommen" if ausgang[t][3] else "abgelehnt") for t, text in teile) + ".") if teile else "Ohne Abstimmung."
        v["ergebnis"] = ergebnis
        # Wer da war, wissen alle; wer wie stimmte, sahen die Anwesenden (Handzeichen) – nach der
        # Testwoche, Dez. 2026: bis dahin kannte niemand die Namen, nur Zahlen.
        anwesend = ", ".join(welt.bewohner[i].name for i in v["teilnehmer"] if i in welt.bewohner)
        welt.melde("versammlung", f"Versammlung ({ort}, einberufen von {einberufer}; anwesend: {anwesend}): "
                                  f"{v['anliegen']} – {ergebnis}",
                   tuple(v["teilnehmer"]), id=v["id"], stand="beendet", angenommen=angenommen,
                   punkte={t: a[3] for t, a in ausgang.items()}, reden=v["reden"], stimmen=v["stimmen"])
        gesagt = _reden_text(welt, v)
        stimmen = _stimmen_text(welt, v) if beschluss else ""
        text = "\n".join(t for t in (gesagt[:700], stimmen) if t)
        for i in v["teilnehmer"]:
            b = welt.bewohner.get(i)
            if b is not None and b.lebendig and text:
                gedaechtnis.merken(welt, b, Erinnerung(
                    tick=welt.tick, art="versammlung", text=f"Auf der Versammlung: {text}",
                    wichtigkeit=6, beteiligte=tuple(v["teilnehmer"])))
        self._beschliessen(welt, v, {t for t, a in ausgang.items() if a[3]})

    def _beschliessen(self, welt: Welt, v: dict[str, Any], angenommen: set[str]) -> None:
        if "regel" in angenommen:
            self._regel(welt, v)
        if "verteilen" in angenommen:
            _verteilen(welt, v)
        if "bauen" in angenommen:
            _bauen(welt, v)
        if "amt" in angenommen:
            aemter.vergeben(welt, v["amt"], v)

    def _regel(self, welt: Welt, v: dict[str, Any]) -> None:
        alte = next((r for r in welt.regeln if r["id"] == v.get("aufheben")), None)
        if alte is not None:
            alte["aufgehoben"] = welt.tick
            if not v.get("vorschlag"):
                welt.melde("regel", f"Dorfregel {alte['id']} ist aufgehoben: „{alte['text']}“",
                           tuple(v["teilnehmer"]), regel=alte["id"], aufgehoben=True, versammlung=v["id"])
        if v.get("vorschlag"):
            # Fast gleich wie eine geltende Regel: nicht noch einmal (Welt 54644: Regeln 5, 6, 9, 10, 17, 20
            # sagten fast dasselbe – der Hinweis bei der Abstimmung allein half nicht)
            if alte is None and (gleich := aehnliche_regel(welt, v["vorschlag"])) is not None:
                welt.melde("regel", f"Die Regel „{v['vorschlag']}“ ist beschlossen, gilt aber schon fast gleich als "
                                    f"Regel {gleich['id']} – sie wird nicht doppelt aufgenommen.",
                           tuple(v["teilnehmer"]), regel=gleich["id"], versammlung=v["id"], doppelt=True)
                return
            if len(aktive_regeln(welt)) >= REGELN_MAX:
                welt.melde("regel", f"Die neue Regel „{v['vorschlag']}“ ist beschlossen, aber es gelten schon "
                                    f"{REGELN_MAX} Regeln – erst muss eine weg.", tuple(v["teilnehmer"]))
                return
            nr = max((r["id"] for r in welt.regeln), default=0) + 1
            regel = {"id": nr, "text": v["vorschlag"], "von": v["einberufer"], "tick": welt.tick,
                     "aufgehoben": None, "versammlung": v["id"],
                     "ersetzt": alte["id"] if alte is not None else None,
                     "beteiligung": beteiligung(welt, v)}
            welt.regeln.append(regel)
            text = (f"Neue Dorfregel {nr}" + (f" (ersetzt Regel {alte['id']})" if alte is not None else "")
                    + f": „{v['vorschlag']}“ – {beteiligung_text(welt, regel)}.")
            welt.melde("regel", text, tuple(v["teilnehmer"]), regel=nr, versammlung=v["id"])


def _verteilen(welt: Welt, v: dict[str, Any]) -> None:
    """Beschluss ausführen: aus dem Lager je Person, so weit es reicht (dann gleiche Teile)."""
    vt = v["verteilen"]
    lager = next((o for o in welt.orte.values() if o.art == "lager"), None)
    an = [welt.bewohner[i] for i in (vt["an"] or sorted(welt.bewohner)) if welt.bewohner[i].lebendig]
    if lager is None or not an:
        return
    da = lager.vorrat.get(vt["ware"], 0.0)
    je = bauen.abgerundet(min(vt["je"], da / len(an)))
    name = WARE_NAME[vt["ware"]]
    knapp = aemter.zu_wenig(welt, vt["ware"], vt["je"] * len(an))
    if je <= 0:
        text = f"Beschlossen war, {name} aus dem Lager zu verteilen – aber {knapp or 'im Lager ist nicht genug'}."
    else:
        for b in an:
            lager.vorrat[vt["ware"]] = round(lager.vorrat[vt["ware"]] - je, 3)
            b.habe[vt["ware"]] = round(b.habe.get(vt["ware"], 0.0) + je, 3)
            lagerbuch.eintragen(welt, b, vt["ware"], -je, "zugeteilt (Versammlung)")
        text = (f"Auf Beschluss der Versammlung bekommt {'jeder' if not vt['an'] else _an_text(welt, vt['an'])} "
                f"{je:g} {name} aus dem Lager" + (f" (beschlossen waren {vt['je']:g}, mehr war nicht da – "
                                                  f"{knapp or 'das Lager ist leer'})" if je < vt["je"] else "") + ".")
    welt.melde("versammlung", text, tuple(b.id for b in an), id=v["id"], beschluss="verteilen",
               ware=vt["ware"], je=je)


def _bauen(welt: Welt, v: dict[str, Any]) -> None:
    """Beschluss ausführen: eine Baustelle anlegen, die allen gehört."""
    bau = v["bauen"]
    einberufer = welt.bewohner[v["einberufer"]]
    # Gleichnamiges gibt es schon: kein zweites (Testwelt 54644, Dez. 2026: „Gemeinschaftsheim
    # bauen“ hieß weiterbauen – es entstanden 13 leere Baustellen „Gemeinschaftsheim (Jost)“ usw.)
    if (da := bauen.gleichnamig(welt, bau["name"])) is not None:
        text = (f"Beschlossen war ein Bau für alle: {bau['name']} – aber {_schon_da(da)}; ein zweites entsteht "
                "nicht." + ("" if bauen.ist_fertig(da) else " Weiterbauen kann daran jeder."))
        welt.melde("versammlung", text, tuple(v["teilnehmer"]), id=v["id"], beschluss="bauen")
        return
    versammlungsort = welt.orte[v["ort"]]
    nahe, wo, erkannt = bauen.wo_finden(welt, einberufer, bau.get("wo") or versammlungsort.name)
    if not erkannt:  # gesucht wird dann am Versammlungsort, nicht dort, wo der Einberufer gerade steht
        nahe, wo = (versammlungsort.x, versammlungsort.y), f"bei {versammlungsort.name}"
    unbekannt = f" „{bau['wo']}“ ist kein bekannter Ort; gesucht wurde {wo}." if not erkannt else ""
    ort = bauen.anlegen(welt, einberufer, bauen.KATALOG[bau["art"]], bau["name"] or f"{bau['art']} des Dorfes",
                        nahe, besitzer=[], wo=wo)
    if isinstance(ort, str):
        text = (f"Beschlossen war ein Bau für alle ({bau['art']}) – aber {wo} ist kein freier Platz. "
                + bauen.kein_platz_text(welt, nahe) + unbekannt).strip()
    else:
        text = (f"Auf Beschluss der Versammlung entsteht {ort.name} ({bau['art']}, gehört allen, {wo}). "
                "Bauen kann daran jeder." + unbekannt)
    welt.melde("versammlung", text, tuple(v["teilnehmer"]), id=v["id"], beschluss="bauen")
