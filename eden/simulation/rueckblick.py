"""Rückblick am Abend: Was war heute wichtig? Bleibt mein Ziel? Sehe ich andere jetzt anders?

Ablauf je Tag:
  21:00  Jeder KI-Bewohner blickt auf den Tag zurück (alle gleichzeitig, im Hintergrund).
  05:00  Vor den Tagesplänen wartet die Welt höchstens `warten_s` Sekunden auf ausstehende
         Rückblicke, damit der Plan schon das neue Ziel kennt. Spätere gelten trotzdem.

Ergebnis:
- Erinnerung „rueckblick“ mit selbst gewählter Wichtigkeit – sie trägt Wichtiges weiter, auch
  wenn die einzelnen Erinnerungen des Tages aus dem Arbeitsgedächtnis fallen.
- Ein neues Ziel ersetzt das alte (Ereignis „ziel“ im Protokoll).
- Bis zu MEINUNGEN_MAX Meinungen über andere ändern sich in kleinen Schritten.
- Seit Dezember 2026: Die KI wählt aus dem Erlebten des Tages (nummeriert), was sie behält und wie
  wichtig es ihr ist („behalten“); nur das bleibt im Gedächtnis (gedaechtnis.im_gedaechtnis).
"""

from __future__ import annotations

import re
from typing import Any

from eden.gateway.anbieter import Anfrage
from eden.simulation import gedaechtnis, kalender, versammlung
from eden.simulation.gespraeche import VERTRAUEN, _wahl, beziehung, meinungen_text, person
from eden.simulation.modell import Bewohner, Erinnerung, Welt

RUECKBLICK_STUNDE = 21
MEINUNGEN_MAX = 3
# Nachdenken bewegt weniger als ein Gespräch (vgl. gespraeche.EINDRUCK / VERTRAUEN)
ZUNEIGUNG_SCHRITT = {"mehr": 0.05, "gleich": 0.0, "weniger": -0.05}  # symmetrisch
VERTRAUEN_SCHRITT = {"mehr": 0.05, "gleich": 0.0, "weniger": -0.05}
# Meinungen verblassen langsam zur Mitte, wenn nichts Neues dazukommt (Welt „Eden“, Dez. 2026: Arnold stand
# bei 9 von 11 Bewohnern auf −1/−1 und kam nie wieder davon weg). Ein Rückblick-Schritt = 10 Tage Verblassen.
VERBLASSEN_JE_TAG = 0.005
HEUTE_MAX = 20  # Erinnerungen des Tages im Prompt (nur diese kann die KI behalten)
BEHALTEN_MAX = 12  # so viele Einträge wertet die Welt höchstens aus (gegen ausufernde Antworten)
FRUEHER_MAX = 6  # ältere, wichtige Erinnerungen


def _heute(welt: Welt, b: Bewohner) -> list[Erinnerung]:
    """Das Erlebte seit dem letzten Rückblick – höchstens HEUTE_MAX, die wichtigsten."""
    heute = gedaechtnis.seit_rueckblick(welt, b)
    if len(heute) > HEUTE_MAX:  # die wichtigsten, in zeitlicher Folge
        heute = sorted(sorted(heute, key=lambda e: (-e.wichtigkeit, -e.tick))[:HEUTE_MAX],
                       key=lambda e: e.tick)
    return heute


def _frueher(welt: Welt, b: Bewohner, heute: list[Erinnerung]) -> list[Erinnerung]:
    beginn = welt.tick // welt.ticks_pro_tag * welt.ticks_pro_tag
    heute_ids = {id(e) for e in heute}
    aeltere = [e for e in b.gedaechtnis if e.tick < beginn and e.wichtigkeit >= 5 and id(e) not in heute_ids]
    stichworte = [e.text for e in heute] + [b.plan.get("ziel", "")]
    return gedaechtnis.auswaehlen(welt, b, stichworte, anzahl=FRUEHER_MAX, kandidaten=aeltere)


def personen_heute(welt: Welt, b: Bewohner) -> list[int]:
    """Wer in den Erinnerungen des Tages vorkommt (beteiligt oder mit Namen genannt) – nur über
    diese ändert der Rückblick Meinungen. Sonst würde altes Geschehen jeden Abend erneut gezählt
    (Abnahme 7.5: 43 % der Abendmeinungen betrafen jemanden, der an dem Tag nicht vorkam)."""
    ids: set[int] = set()
    for e in _heute(welt, b):
        if e.art == "tag":  # gesehen oder verfehlt ist kein Umgang miteinander (tagesgeschehen.py)
            continue
        ids.update(i for i in e.beteiligte if i != b.id)
        woerter = set(re.findall(r"\w+", e.text))
        ids.update(x.id for x in welt.bewohner.values() if x.id != b.id and x.name in woerter)
    return sorted(i for i in ids if i in welt.bewohner and welt.bewohner[i].lebendig)


def heute_liste(welt: Welt, b: Bewohner) -> list[Erinnerung]:
    """Die nummerierte Liste des Erlebten, aus der die KI wählt (Reihenfolge = Nummer − 1)."""
    return _heute(welt, b)


def _nummeriert(welt: Welt, heute: list[Erinnerung]) -> str:
    zeilen = gedaechtnis.als_text(welt, heute).splitlines()
    return "\n".join(f"{i}. {z[2:]}" for i, z in enumerate(zeilen, 1))


def rueckblick_anfrage(welt: Welt, b: Bewohner, leitsatz: str = "") -> Anfrage:
    z = kalender.zeitpunkt(welt.tick, welt.ticks_pro_tag)
    heute = heute_liste(welt, b)
    frueher = _frueher(welt, b, heute)
    personen = personen_heute(welt, b)
    meinungen = meinungen_text(welt, b)
    ziel = b.plan.get("ziel", "")
    benutzer = (
        f"Es ist Abend, Tag {z.tag_im_jahr} im {z.jahreszeit}, Jahr {z.jahr}. "
        "Du blickst auf den Tag zurück.\n\n"
        f"Was heute geschah:\n{_nummeriert(welt, heute) or '- (nichts Besonderes)'}\n\n"
        + (f"Was früher wichtig war:\n{gedaechtnis.als_text(welt, frueher)}\n\n" if frueher else "")
        + (f"{versammlung.regeln_text(welt, b)}\n\n" if welt.regeln else "")
        + (f"Wie du zu den anderen stehst:\n{meinungen}\n" if meinungen else "")
        + (f"Mit wem du heute zu tun hattest: {', '.join(welt.bewohner[i].name for i in personen)}.\n"
           if personen else "") + ("\n" if meinungen or personen else "")
        + (f"Dein Ziel bisher: {ziel}\n\n" if ziel else "")
        + "Was bedeutet der Tag für dich?\n"
        "Antworte als JSON mit genau diesen Feldern:\n"
        '{"rueckblick": "was du aus dem Tag mitnimmst, 1–2 Sätze", '
        '"wichtigkeit": "1–10, wie sehr dich der Tag bewegt", '
        + ('"behalten": [{"nr": Nummer aus der Liste oben, "wichtigkeit": 1–10}] – woran du dich später '
           'erinnern willst; was du nicht nennst, vergisst du, '
           if heute else "")
        + ('"neues_ziel": null, wenn du bei deinem Ziel bleibst, sonst dein neues Ziel in einem Satz'
           if ziel else '"neues_ziel": "ein Ziel in einem Satz, wenn du eins hast, sonst null"')
        + ((', "meinungen": [{"name": "Name eines Bewohners", "zuneigung": "mehr|gleich|weniger", '
            '"vertrauen": "mehr|gleich|weniger", "merken": "kurzer Satz oder leer"}]}\n'
            '"meinungen" nur über jemanden, mit dem du heute zu tun hattest, und nur, wenn sich deine '
            f'Sicht auf ihn geändert hat, sonst []; höchstens {MEINUNGEN_MAX}.')
           if personen else "}")
    )
    return Anfrage(zweck="rueckblick", bewohner=b.id, tick=welt.tick, max_tokens=500,
                   nachrichten=[{"role": "system", "content": person(welt, b, leitsatz)},
                                {"role": "user", "content": benutzer}])


# --- Antwort prüfen ------------------------------------------------------------------------


def _satz(wert: Any, laenge: int) -> str:
    return wert.strip().strip("„“\"").strip()[:laenge] if isinstance(wert, str) else ""


def _zahl(wert: Any, sonst: int = 5) -> int:
    treffer = re.search(r"\d+", str(wert)) if wert is not None else None
    return max(1, min(10, int(treffer.group()))) if treffer else sonst


KEIN_ZIEL = {"", "null", "none", "nein", "gleich", "keins", "kein", "-", "bleibt", "unverändert"}


def ziel_aus(daten: dict[str, Any]) -> str:
    """Neues Ziel – oder leer, wenn es bleibt („null“, „gleich“ …)."""
    wert = daten.get("neues_ziel", daten.get("ziel"))
    text = _satz(wert, 200)
    return "" if text.lower().rstrip(".!") in KEIN_ZIEL else text


def _gleich(a: str, b: str) -> bool:
    def norm(s: str) -> str:
        return re.sub(r"\W+", " ", s.lower()).strip()
    return norm(a) == norm(b)


def _behalten(roh: Any, anzahl: int) -> list[tuple[int, int]] | None:
    """[(Index in der Liste, Wichtigkeit)] – None, wenn die Antwort gar nichts dazu sagt (dann
    bleibt alles wie früher; ein leeres [] heißt dagegen: nichts behalten)."""
    if not isinstance(roh, list):
        return None
    gewaehlt: dict[int, int] = {}
    for eintrag in roh[:BEHALTEN_MAX]:
        if isinstance(eintrag, dict):
            nr, wichtig = eintrag.get("nr"), eintrag.get("wichtigkeit")
        else:  # auch bloße Nummern verstehen
            nr, wichtig = eintrag, None
        treffer = re.search(r"\d+", str(nr)) if nr is not None else None
        if treffer and 1 <= int(treffer.group()) <= anzahl:
            gewaehlt.setdefault(int(treffer.group()) - 1, _zahl(wichtig))
    return sorted(gewaehlt.items())


def rueckblick_pruefen(welt: Welt, b: Bewohner, daten: dict[str, Any] | None,
                       personen: list[int] | None = None, heute: int = 0) -> dict[str, Any] | None:
    """Aus der KI-Antwort einen gültigen Rückblick machen – Unbrauchbares fällt weg.

    `personen`: über wen sich Meinungen ändern dürfen (personen_heute zur Zeit der Anfrage);
    None = alle (nur für Tests und ältere Aufrufe). `heute`: Länge der nummerierten Liste."""
    if not isinstance(daten, dict):
        return None
    text = _satz(daten.get("rueckblick"), 300)
    if not text:
        return None
    namen = {x.name.lower(): x.id for x in welt.bewohner.values() if x.lebendig and x.id != b.id
             and (personen is None or x.id in personen)}
    meinungen: list[dict[str, Any]] = []
    roh = daten.get("meinungen")
    for m in roh if isinstance(roh, list) else []:
        if not isinstance(m, dict):
            continue
        anderer = namen.get(_satz(m.get("name"), 40).lower())
        if anderer is None or any(x["id"] == anderer for x in meinungen):
            continue
        meinungen.append({"id": anderer,
                          "zuneigung": _wahl(m, "zuneigung", ZUNEIGUNG_SCHRITT, "gleich"),
                          "vertrauen": _wahl(m, "vertrauen", VERTRAUEN, "gleich"),
                          "merken": _satz(m.get("merken"), 160)})
        if len(meinungen) == MEINUNGEN_MAX:
            break
    return {"rueckblick": text, "wichtigkeit": _zahl(daten.get("wichtigkeit")),
            "ziel": ziel_aus(daten), "meinungen": meinungen,
            "behalten": _behalten(daten.get("behalten"), heute)}


def meinung_aendern(b: Bewohner, anderer: int, zuneigung: str, vertrauen: str, merken: str) -> None:
    """Wie gespraeche.beziehung_aendern, aber kleinere Schritte und kein Gespräch gezählt."""
    r = dict(beziehung(b, anderer))
    r["zuneigung"] = round(max(-1.0, min(1.0, r["zuneigung"] + ZUNEIGUNG_SCHRITT[zuneigung])), 3)
    r["vertrauen"] = round(max(-1.0, min(1.0, r["vertrauen"] + VERTRAUEN_SCHRITT[vertrauen])), 3)
    if merken:
        r["notiz"] = merken
    b.beziehungen[str(anderer)] = r


def anwenden(welt: Welt, b: Bewohner, r: dict[str, Any], heute: list[Erinnerung] | None = None,
             tick: int | None = None) -> None:
    """`heute`: die Liste, aus der die KI gewählt hat; `tick`: wann der Rückblick gefragt wurde
    (was danach geschah, ist noch nicht verarbeitet)."""
    gewaehlt = r.get("behalten")
    if heute and gewaehlt is None:  # Antwort ohne „behalten“: wie früher alles behalten
        gewaehlt = [(i, e.wichtigkeit) for i, e in enumerate(heute)]
    for i, wichtig in gewaehlt or []:
        if heute and i < len(heute):
            e = heute[i]
            gedaechtnis.merken(welt, b, Erinnerung(tick=e.tick, art=gedaechtnis.BEHALTEN, text=e.text,
                                                   wichtigkeit=wichtig, beteiligte=e.beteiligte))
    gedaechtnis.merken(welt, b, Erinnerung(
        tick=welt.tick if tick is None else tick, art="rueckblick", text=f"Rückblick: {r['rueckblick']}",
        wichtigkeit=max(3, r["wichtigkeit"])))
    alt = b.plan.get("ziel", "")
    if r["ziel"] and not _gleich(r["ziel"], alt):
        b.plan["ziel"] = r["ziel"]
        welt.melde("ziel", f"{b.name} hat ein neues Ziel: {r['ziel']}", (b.id,), vorher=alt)
    aenderungen = []
    for m in r["meinungen"]:
        if m["zuneigung"] != "gleich" or m["vertrauen"] != "gleich" or m["merken"]:
            vorher = beziehung(b, m["id"])
            meinung_aendern(b, m["id"], m["zuneigung"], m["vertrauen"], m["merken"])
            nachher = beziehung(b, m["id"])
            aenderung = {"von": b.id, "von_name": b.name, "ueber": m["id"],
                         "ueber_name": welt.bewohner[m["id"]].name,
                         "zuneigung": round(nachher["zuneigung"] - vorher["zuneigung"], 3),
                         "vertrauen": round(nachher["vertrauen"] - vorher["vertrauen"], 3)}
            if aenderung["zuneigung"] or aenderung["vertrauen"]:
                aenderungen.append(aenderung)
    if aenderungen:  # nur für die Zuschauer – niemand erinnert sich daran (gedaechtnis.aus_ereignis)
        namen = ", ".join(a["ueber_name"] for a in aenderungen)
        welt.melde("meinung", f"{b.name} sieht im Rückblick {namen} anders.",
                   (b.id, *(a["ueber"] for a in aenderungen)), beziehung=aenderungen)


def _zur_mitte(wert: float, schritt: float) -> float:
    return round(max(0.0, wert - schritt) if wert > 0 else min(0.0, wert + schritt), 3)


def system_verblassen(welt: Welt, zufall: Any = None) -> None:
    """Zu Tagesbeginn rücken Zuneigung und Vertrauen um VERBLASSEN_JE_TAG Richtung 0 (Nutzerentscheidung
    12.12.2026: „langsam“). Wer immer wieder Anlass gibt, bleibt, wo er ist – das Verblassen ist kleiner als
    ein einziger Rückblick-Schritt."""
    if welt.tick % welt.ticks_pro_tag or welt.tick == 0:
        return
    for b in welt.bewohner.values():
        if not b.lebendig:
            continue
        for r in b.beziehungen.values():
            for feld in ("zuneigung", "vertrauen"):
                if r.get(feld):
                    r[feld] = _zur_mitte(float(r[feld]), VERBLASSEN_JE_TAG)
