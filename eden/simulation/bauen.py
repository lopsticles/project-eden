"""Bauen (Phase 7): was man bauen kann, wo Platz ist, wie weit ein Bau ist.

Ein Gebäude ist ein Ort (karte.Ort) mit dem Feld `bau`:

    {"flaeche": [x, y, breite, hoehe],   Kartenfelder, die das Gebäude bedeckt
     "tuer": "n"|"o"|"s"|"w",            Seite der Tür (zum nächsten Weg oder Platz)
     "arbeit": Stunden,                  bisher geleistete Bauarbeit
     "material": {"holz": …, "stein": …}, bisher verbautes Material
     "fortschritt": 0..1,                min(Arbeit, Material) im Verhältnis zum Katalog
     "erbauer": Bewohner-ID,             wer den Bau begonnen hat
     "besitzer": [IDs],                  leer = gehört allen
     "verschlossen": bool,
     "begonnen": Tick, "fertig": Tick oder None}

Der Ort steht auf der Tür-Zelle davor – dorthin gehen die Bewohner. Gebäude blockieren keine Wege
(man geht um sie herum, ohne dass die Welt das prüft); sie belegen aber ihren Platz, sodass sich
Gebäude nicht überlappen und nicht auf Feldern, Wegen, Wasser oder am Brunnen stehen.

Bauen als Handlung (Phase 7.2): Im Tagesplan oder bei einem Anlass `"tun": "bauen"` mit `"bau"`:
neu ({"art", "name", "wo", "fuer", "material"}) oder weiter ({"an": Name}). Die Baustelle entsteht,
sobald die Welt den Plan annimmt. Dann, in der gewählten Zeit: Material zur Baustelle bringen
(aus der eigenen Habe; mit "material": "lager" auch aus dem Lager – das sieht man wie „nehmen“)
und arbeiten. Arbeit kommt nur so weit voran, wie Material verbaut ist. Wer nichts mehr hat,
hört für heute auf und merkt sich den Grund. Mehrere können an derselben Baustelle bauen.

Was ein Gebäude bewirkt, steht in Phase 7.3.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Any

from eden.simulation import fertigkeiten, gedaechtnis, gesundheit, lagerbuch, tagesgeschehen, wege
from eden.simulation.karte import PLATZ, WEG, WIESE, Ort
from eden.simulation.modell import Bewohner, Erinnerung, Welt


@dataclass(frozen=True)
class Bauart:
    name: str  # wie die Art im Prompt heißt
    breite: int  # Kartenfelder
    hoehe: int
    holz: float
    stein: float
    stunden: float  # Arbeitsstunden insgesamt
    beschreibung: str  # was es bewirkt – sachlich, für den Prompt


KATALOG: dict[str, Bauart] = {b.name: b for b in (
    Bauart("hütte", 2, 2, holz=40, stein=0, stunden=30,
           beschreibung="Schlafplatz für 2, darin friert man im Winter nicht"),
    Bauart("haus", 3, 2, holz=100, stein=50, stunden=80,
           beschreibung="Schlafplatz für 4, darin friert man nicht und erholt sich besser"),
    Bauart("scheune", 4, 3, holz=150, stein=30, stunden=120,
           beschreibung="eigener Vorrat am Gebäude"),
    Bauart("unterstand", 2, 1, holz=20, stein=0, stunden=10,
           beschreibung="Schatten: wer dort ruht, hat bei Hitze weniger Durst"),
    Bauart("werkstatt", 3, 2, holz=80, stein=60, stunden=90,
           beschreibung="dort lässt sich Werkzeug herstellen, das die Arbeit erleichtert"),
)}
SYNONYME = {"huette": "hütte", "huetten": "hütte", "hütten": "hütte", "häuser": "haus",
            "wohnhaus": "haus", "stall": "scheune", "speicher": "scheune", "schuppen": "unterstand",
            "dach": "unterstand", "schmiede": "werkstatt"}
ABSTAND = 1  # so viele freie Felder bleiben rings um ein Gebäude
LEER_BIS = 0.01  # Fortschritt, unter dem eine Baustelle als leer gilt
VERFALL_TAGE = 20  # so lange bleibt eine leere Baustelle stehen, dann verfällt sie
FREIRAUM = {"lager": 2, "schlafplatz": 2}  # Felder rings um diese Orte (sonst 1)
SUCHWEITE = 12  # so weit (Felder) sucht die Welt um den Wunschort nach Platz
RICHTUNGEN = {"n": (0, -1), "o": (1, 0), "s": (0, 1), "w": (-1, 0)}


def bauart(wert: Any) -> Bauart | None:
    name = str(wert or "").strip().lower()
    return KATALOG.get(SYNONYME.get(name, name))


def gebaeude(welt: Welt) -> list[Ort]:
    return [o for o in welt.orte.values() if o.bau]


def ist_fertig(ort: Ort) -> bool:
    return bool(ort.bau) and ort.bau.get("fortschritt", 0.0) >= 1.0


def _belegt(welt: Welt) -> set[tuple[int, int]]:
    """Zellen, auf denen nicht gebaut werden kann: Gebäude (mit Abstand) und alle anderen Orte –
    um Lager und Lagerfeuer bleibt mehr frei, dort stehen Vorräte und liegen Schlafende."""
    zellen: set[tuple[int, int]] = set()
    for o in welt.orte.values():
        if o.bau:
            x, y, b, h = o.bau["flaeche"]
            zellen |= {(i, j) for i in range(x - ABSTAND, x + b + ABSTAND)
                       for j in range(y - ABSTAND, y + h + ABSTAND)}
        r = FREIRAUM.get(o.art, 1)
        zellen |= {(o.x + i, o.y + j) for i in range(-r, r + 1) for j in range(-r, r + 1)}
    return zellen


def _frei(welt: Welt, x: int, y: int, b: int, h: int, belegt: set[tuple[int, int]]) -> bool:
    if x < 1 or y < 1 or x + b >= welt.breite or y + h >= welt.hoehe:
        return False
    return all(welt.karte[j][i] == WIESE and (i, j) not in belegt
               for i in range(x, x + b) for j in range(y, y + h))


def _tuer(welt: Welt, x: int, y: int, b: int, h: int) -> tuple[str, int, int]:
    """Die Seite zum nächsten Weg oder Platz – und die Zelle vor der Tür."""
    ziele = [(i, j) for j, zeile in enumerate(welt.karte) for i, z in enumerate(zeile) if z in (WEG, PLATZ)]
    mitte = (x + b / 2, y + h / 2)
    vor = {"n": (x + b // 2, y - 1), "s": (x + b // 2, y + h), "w": (x - 1, y + h // 2), "o": (x + b, y + h // 2)}
    if not ziele:
        return "s", *vor["s"]
    nah = min(ziele, key=lambda p: (math.dist(p, mitte), p))
    seite = min(vor, key=lambda s: (math.dist(vor[s], nah), "nosw".index(s)))
    return seite, *vor[seite]


def platz_finden(welt: Welt, art: Bauart, nahe: tuple[float, float]) -> tuple[int, int, str, int, int] | None:
    """Ein freier Platz möglichst nah am Wunschort: (x, y, tür, tür_x, tür_y) oder None.

    Feste Suchreihenfolge (Abstand, dann y, dann x) – gleiche Welt, gleicher Platz.
    """
    belegt = _belegt(welt)
    nx, ny = math.floor(nahe[0]), math.floor(nahe[1])
    kandidaten = sorted(
        (math.dist((x + art.breite / 2, y + art.hoehe / 2), (nx + 0.5, ny + 0.5)), y, x)
         for y in range(ny - SUCHWEITE, ny + SUCHWEITE + 1)
         for x in range(nx - SUCHWEITE, nx + SUCHWEITE + 1))
    for _, y, x in kandidaten:
        if _frei(welt, x, y, art.breite, art.hoehe, belegt):
            tuer, tx, ty = _tuer(welt, x, y, art.breite, art.hoehe)
            return x, y, tuer, tx, ty
    return None


def anlegen(welt: Welt, b: Bewohner, art: Bauart, name: str, nahe: tuple[float, float],
            besitzer: list[int] | None = None, wo: str = "dort") -> Ort | str:
    """Eine Baustelle anlegen – das neue Gebäude (als Ort) oder der Grund, warum es nicht geht."""
    platz = platz_finden(welt, art, nahe)
    if platz is None:
        return " ".join(t for t in (f"Ich wollte bauen ({art.name}), fand {wo} aber keinen freien Platz.",
                                    kein_platz_text(welt, nahe)) if t)
    x, y, tuer, tx, ty = platz
    name = ohne_personennamen(welt, name.strip()[:40], art) or f"{art.name.capitalize()} von {b.name}"
    if any(o.name.lower() == name.lower() for o in welt.orte.values()):
        name = f"{name} ({b.name})"
    nummer = max(welt.orte, default=0) + 1
    ort = Ort(nummer, art.name, name, tx, ty, bau={
        "flaeche": [x, y, art.breite, art.hoehe], "tuer": tuer, "arbeit": 0.0,
        "material": {"holz": 0.0, "stein": 0.0}, "fortschritt": 0.0, "erbauer": b.id,
        "besitzer": sorted(set(besitzer or [])), "verschlossen": False,
        "begonnen": welt.tick, "fertig": None})
    welt.orte[nummer] = ort
    fuer = besitzer_text(welt, ort)
    welt.melde("bau", f"{b.name} beginnt mit dem Bau: {name} ({art.name}, {fuer}).", (b.id,),
               ort=nummer, stand="begonnen", bauart=art.name)
    return ort


def besitzer_text(welt: Welt, ort: Ort) -> str:
    ids = ort.bau.get("besitzer") or []
    if not ids:
        return "für alle"
    return "für " + ", ".join(welt.bewohner[i].name for i in ids if i in welt.bewohner)


def fortschritt(ort: Ort) -> float:
    """Arbeit und Material im Verhältnis zum Katalog – das Knappere bestimmt den Stand."""
    art = KATALOG[ort.art]
    teile = [ort.bau.get("arbeit", 0.0) / art.stunden]
    for ware in ("holz", "stein"):
        bedarf = getattr(art, ware)
        if bedarf > 0:
            teile.append(ort.bau.get("material", {}).get(ware, 0.0) / bedarf)
    return round(min(1.0, *teile), 4)


def fehlt(ort: Ort) -> dict[str, float]:
    """Was dem Bau noch fehlt: Stunden, Holz, Stein.

    Genau wie verbaut gerechnet (3 Stellen): Grob gerundet galt ein kleiner Rest als „nichts mehr“,
    und der Bau blieb für immer knapp unter fertig.
    """
    art = KATALOG[ort.art]
    m = ort.bau.get("material", {})
    return {"stunden": round(max(0.0, art.stunden - ort.bau.get("arbeit", 0.0)), 3),
            "holz": round(max(0.0, art.holz - m.get("holz", 0.0)), 3),
            "stein": round(max(0.0, art.stein - m.get("stein", 0.0)), 3)}


def aktualisieren(welt: Welt, ort: Ort, b: Bewohner | None = None) -> None:
    """Fortschritt neu berechnen und die Fertigstellung melden."""
    ort.bau["fortschritt"] = fortschritt(ort)
    if ort.bau["fortschritt"] >= 1.0 and ort.bau.get("fertig") is None:
        ort.bau["fertig"] = welt.tick
        welt.melde("bau", f"{ort.name} ist fertig ({ort.art}).", (b.id,) if b else (),
                   ort=ort.id, stand="fertig", bauart=ort.art)


def katalog_text() -> str:
    """Für den Prompt: was man bauen kann – ohne Wertung."""
    return "\n".join(f"- {a.name}: {a.beschreibung}; braucht {a.holz:.0f} Holz"
                     + (f", {a.stein:.0f} Stein" if a.stein else "") + f" und etwa {a.stunden:.0f} Arbeitsstunden"
                     for a in KATALOG.values())


# --- Bauen als Handlung (7.2) ---------------------------------------------------------------

TRAGEN = 30.0  # so viel Holz und Stein trägt man auf einmal


def abgerundet(menge: float) -> float:
    """Auf eine Nachkommastelle *ab*runden: wer 0,88 nimmt, bekommt 0,8 – nie mehr, als da ist."""
    return math.floor(round(menge * 10, 6)) / 10
FELD_TEXT = ('"bau": {"art": "Art aus dem Katalog", "name": "Name oder null", "wo": "Ort oder Person, '
             'in deren Nähe", "fuer": "mich|alle|Namen", "material": "habe|lager"} – neu bauen, '
             'oder {"an": "Name der Baustelle"} – weiterbauen; nur bei "tun": "bauen", sonst null')


def baustellen(welt: Welt) -> list[Ort]:
    return [o for o in gebaeude(welt) if not ist_fertig(o)]


def angebot_text(welt: Welt) -> str:
    """Für den Prompt (Teil der Handlungsliste): was man bauen kann und was schon im Bau ist."""
    zeilen = [("- bauen: ein Gebäude beginnen oder an einer Baustelle weiterbauen (\"bau\"). "
               "Material bringst du aus deiner Habe oder aus dem Lager mit. Was man bauen kann:"),
              *("  " + z for z in katalog_text().splitlines())]
    stellen = baustellen(welt)
    if stellen:
        zeilen.append("  Baustellen: " + "; ".join(
            f"{o.name} ({o.art}, {besitzer_text(welt, o)}, zu {o.bau['fortschritt']:.0%} fertig, "
            f"fehlen {_fehlt_text(o)})" for o in stellen))
    return "\n".join(zeilen)


def _fehlt_text(ort: Ort) -> str:
    f = fehlt(ort)
    teile = [f"{math.ceil(f[w])} {n}" for w, n in (("holz", "Holz"), ("stein", "Stein")) if f[w] > 0]
    return ", ".join([*teile, f"etwa {math.ceil(f['stunden'])} Stunden Arbeit"])


def _text(wert: Any, laenge: int = 60) -> str:
    return str(wert).strip().strip("„“\"")[:laenge] if isinstance(wert, str | int | float) else ""


def _besitzer(welt: Welt, b: Bewohner, wert: Any) -> list[int]:
    """„mich“, „alle“ (oder nichts) oder Namen – auch „mich und Berta“."""
    teile = wert if isinstance(wert, list) else re.split(r",|\bund\b|/", _text(wert, 200))
    namen = {x.name.lower(): x.id for x in welt.bewohner.values() if x.lebendig}
    ids: set[int] = set()
    for teil in (_text(t, 40).lower() for t in teile):
        if teil in ("mich", "ich", "mir", "selbst", "mein", "meins"):
            ids.add(b.id)
        elif teil in namen:
            ids.add(namen[teil])
    return sorted(ids)  # niemand erkannt (auch „alle“) = gehört allen


RICHTUNG_WORTE = (("nord", "n"), ("nörd", "n"), ("süd", "s"), ("sued", "s"), ("ost", "o"), ("öst", "o"), ("west", "w"))
RICHTUNG_NAME = {"n": "nördlich", "s": "südlich", "o": "östlich", "w": "westlich"}
RICHTUNG_FELDER = 6  # „nördlich vom Lagerfeuer“: so weit in diese Richtung sucht die Welt


def wo_finden(welt: Welt, b: Bewohner, wert: Any) -> tuple[tuple[float, float], str, bool]:
    """Wunschort eines Baus: (Stelle, Beschreibung, erkannt).

    Erkannt werden Orte und Bewohner, auch in einem Satz („nördlich des Lagerfeuers“), mit einer
    Himmelsrichtung. Sonst gilt, wo `b` steht – erkannt=False, damit die Meldung es sagen kann
    (Testwelt 54644, Dez. 2026: „Südhang am Bach“, „Waldrand“ wurden still zum Lagerfeuer)."""
    text = _text(wert, 80).lower()
    if not text:
        return (b.x, b.y), "wo ich stand", True
    if any(o.art == "ostufer" for o in welt.orte.values()):
        text = re.sub(r"\b(?:rechte[ns] (?:fluss)?ufer|wegweiser)\b", "ostufer", text)
    ziele = [(o.name, o.x, o.y) for o in welt.orte.values()]
    ziele += [(x.name, x.x, x.y) for x in welt.bewohner.values() if x.lebendig]
    gleich = next((z for z in ziele if z[0].lower() == text), None)
    treffer = gleich or max((z for z in ziele if z[0].lower() in text), key=lambda z: len(z[0]), default=None)
    if treffer is None:
        return (b.x, b.y), "wo ich stand", False
    name, x, y = treffer
    # „am Ostufer“ meint den Platz selbst, „östlich vom Ostufer“ einen Versatz.
    rest = text.replace(name.lower(), "") if name == "Ostufer" else text
    richtung = next((r for wort, r in RICHTUNG_WORTE if wort in rest), None) if gleich is None else None
    if richtung is None:
        return (x, y), f"bei {name}", True
    dx, dy = RICHTUNGEN[richtung]
    x = min(max(x + dx * RICHTUNG_FELDER, 1), welt.breite - 2)
    y = min(max(y + dy * RICHTUNG_FELDER, 1), welt.hoehe - 2)
    return (x, y), f"{RICHTUNG_NAME[richtung]} von {name}", True


def _wo(welt: Welt, b: Bewohner, wert: Any) -> tuple[float, float]:
    return wo_finden(welt, b, wert)[0]


def kein_platz_text(welt: Welt, nahe: tuple[float, float]) -> str:
    """Was im Suchkreis steht – eine Tatsache, die jeder sieht, der hinschaut."""
    nah = [o for o in gebaeude(welt)
           if math.dist((o.bau["flaeche"][0], o.bau["flaeche"][1]), nahe) <= SUCHWEITE * 1.5]
    if not nah:
        return ""
    leer = sum(1 for o in nah if not ist_fertig(o) and o.bau.get("fortschritt", 0.0) < 0.01)
    return (f"Dort stehen schon {len(nah)} Gebäude und Baustellen"
            + (f", {leer} davon fast unberührt" if leer else "") + ".")


def ohne_personennamen(welt: Welt, name: str, art: Bauart) -> str:
    """Ein Bau, der nur wie ein Bewohner heißt („Arnold“), heißt „Haus von Arnold“ – Welt 54644: Baustellen
    „Arnold“, „Hedwig“, „Jutta“ standen in der Ortsliste neben den Menschen gleichen Namens."""
    roh = name.strip().strip("„“\"'")
    for x in welt.bewohner.values():
        if roh.lower() in (x.name.lower(), f"{x.name.lower()}s", f"{x.name.lower()}'s"):
            return f"{art.name.capitalize()} von {x.name}"
    return name


FUELLWOERTER = {"von", "der", "die", "das", "des", "für", "fuer", "am", "an", "beim", "bei", "zum", "zur"}


def _kern(name: str) -> frozenset[str]:
    """„Arnolds Haus“, „Arnold Haus“ und „Haus von Arnold“ → derselbe Kern; der Zusatz in Klammern zählt
    nicht (den hängt die Welt bei Namensgleichheit an)."""
    ohne = re.sub(r"\([^)]*\)", " ", name.lower())
    woerter = re.findall(r"[a-zäöüß]+", ohne)
    return frozenset(re.sub(r"(?<=\w)s$", "", w) for w in woerter if w not in FUELLWOERTER)


def fast_gleiche_baustelle(welt: Welt, name: str, art: Bauart) -> Ort | None:
    """Eine unfertige Baustelle derselben Art mit (fast) demselben Namen – dort wird weitergebaut statt
    neu angefangen (Welt 54644: „Arnolds Haus“, „Arnold Haus“ und „Arnold“ nebeneinander)."""
    kern = _kern(name)
    if not kern:
        return None
    return next((o for o in sorted(baustellen(welt), key=lambda o: o.id)
                 if o.art == art.name and _kern(o.name) == kern), None)


def leere_baustellen(welt: Welt, begonnen_bis: int | None = None) -> list[Ort]:
    """Unfertige Baustellen unter LEER_BIS, die ohne Material sind oder allen gehören (deren Material kommt
    ins Lager); mit `begonnen_bis` nur die, die spätestens dann begonnen wurden."""
    lager = next((o for o in welt.orte.values() if o.art == "lager"), None)
    leer = []
    for ort in sorted(gebaeude(welt), key=lambda o: o.id):
        material = {w: m for w, m in ort.bau.get("material", {}).items() if m > 0}
        if ist_fertig(ort) or ort.bau.get("fortschritt", 0.0) >= LEER_BIS:
            continue
        if material and (ort.bau.get("besitzer") or lager is None):
            continue
        if begonnen_bis is not None and ort.bau.get("begonnen", 0) > begonnen_bis:
            continue
        leer.append(ort)
    return leer


def entfernen(welt: Welt, weg: list[Ort]) -> set[int]:
    """Baustellen abräumen: Material ins Lager, Pläne und Schlafplätze, die darauf zeigen, gelöscht."""
    lager = next((o for o in welt.orte.values() if o.art == "lager"), None)
    for ort in weg:
        for ware, menge in ort.bau.get("material", {}).items():
            if menge > 0 and lager is not None:
                lager.vorrat[ware] = round(lager.vorrat.get(ware, 0.0) + menge, 3)
                lagerbuch.eintragen(welt, None, ware, menge, f"von der aufgegebenen Baustelle {ort.name}")
    ids = {o.id for o in weg}
    for o in weg:
        del welt.orte[o.id]
    for b in welt.bewohner.values():
        if isinstance(b.plan.get("bau"), dict) and b.plan["bau"].get("ort") in ids:
            b.plan["bau"] = None
        if b.plan.get("wo") in ids:
            b.plan["wo"] = None
        if b.ziel in ids:
            b.ziel = None
        if b.schlafplatz in ids:
            b.schlafplatz = None
    return ids


def system_verfall(welt: Welt, zufall: Any) -> None:
    """Zu Tagesbeginn: Baustellen, an denen VERFALL_TAGE lang niemand etwas getan hat, verfallen
    (Nutzerentscheidung 12.12.2026 – passt zum späteren Verfall von Gebäuden)."""
    if welt.tick % welt.ticks_pro_tag:
        return
    weg = leere_baustellen(welt, begonnen_bis=welt.tick - VERFALL_TAGE * welt.ticks_pro_tag)
    if not weg:
        return
    ids = entfernen(welt, weg)
    namen = ", ".join(o.name for o in weg)
    welt.melde("bau", f"Verfallen – {VERFALL_TAGE} Tage lang hat niemand daran gebaut: {namen}.", (),
               orte=sorted(ids), stand="verfallen")


def gleichnamig(welt: Welt, name: str) -> Ort | None:
    """Ein Gebäude oder eine Baustelle mit diesem Namen."""
    name = name.strip().lower()
    return next((o for o in gebaeude(welt) if o.name.lower() == name), None) if name else None


def aus_antwort(welt: Welt, b: Bewohner, daten: Any) -> tuple[dict[str, Any] | None, str]:
    """`"bau"` aus einer KI-Antwort: (Vorhaben, "") oder (None, Grund). Legt neue Baustellen an."""
    if not isinstance(daten, dict) or not daten:
        return None, "Ich wollte bauen, wusste aber nicht, was."
    material = "lager" if "lager" in _text(daten.get("material")).lower() else "habe"
    an = _text(daten.get("an"), 40).lower()
    name = _text(daten.get("name"), 40).lower()
    if not an and name and any(o.name.lower() == name for o in baustellen(welt)):
        an = name  # „neu“ mit dem Namen einer Baustelle, die es schon gibt: weiterbauen
    if an:
        ort = next((o for o in gebaeude(welt) if o.name.lower() == an), None)
        if ort is None:
            return None, f"Ich wollte an „{daten.get('an')}“ weiterbauen, aber diese Baustelle gibt es nicht."
        if ist_fertig(ort):
            return None, f"Ich wollte an {ort.name} weiterbauen, aber es ist schon fertig."
        return {"ort": ort.id, "material": material}, ""
    art = bauart(daten.get("art"))
    if art is None:
        roh = _text(daten.get("art"), 40)
        return None, (f"Ich wollte „{roh}“ bauen, aber das kann man hier nicht bauen." if roh
                      else "Ich wollte bauen, wusste aber nicht, was.")
    gewuenscht = ohne_personennamen(welt, _text(daten.get("name"), 40), art)
    if (da := fast_gleiche_baustelle(welt, gewuenscht, art)) is not None:
        return {"ort": da.id, "material": material}, ""
    nahe, wo, erkannt = wo_finden(welt, b, daten.get("wo"))
    ort = anlegen(welt, b, art, gewuenscht, nahe, _besitzer(welt, b, daten.get("fuer")), wo=wo)
    if isinstance(ort, str):
        if not erkannt:
            ort += f" „{_text(daten.get('wo'), 80)}“ kenne ich nicht als Ort."
        return None, ort
    return {"ort": ort.id, "material": material}, ""


def _merken(welt: Welt, b: Bewohner, text: str) -> None:
    gedaechtnis.merken(welt, b, Erinnerung(tick=welt.tick, art="abgelehnt", text=text, wichtigkeit=4))


def _hingehen(welt: Welt, b: Bewohner, ziel: tuple[int, int], minuten: int, minuten_pro_feld: int) -> bool:
    """Ein Stück Richtung Ziel gehen; True = schon da."""
    entfernung = wege.schritte_bis(welt.karte, (b.x, b.y), ziel)
    if entfernung == 0:
        return True
    felder = min(entfernung, max(1, minuten // minuten_pro_feld))
    b.x, b.y, _ = wege.gehe(welt.karte, b.x, b.y, ziel, felder)
    b.taetigkeit = "unterwegs"
    return False


def _anteile(ort: Ort) -> tuple[float, float]:
    """(Anteil Arbeit, Anteil Material) – das Material begrenzt, wie weit Arbeit reicht."""
    art = KATALOG[ort.art]
    m = ort.bau.get("material", {})
    material = min([m.get(w, 0.0) / getattr(art, w) for w in ("holz", "stein") if getattr(art, w) > 0] or [1.0])
    return ort.bau.get("arbeit", 0.0) / art.stunden, min(1.0, material)


def schritt(welt: Welt, b: Bewohner, vorhaben: dict[str, Any], minuten: int, minuten_pro_feld: int,
            zufall: Any) -> bool:
    """Einen Tick am Bau: Material holen/bringen oder arbeiten. False = heute nichts (mehr) zu tun."""
    ort = welt.orte.get(vorhaben.get("ort"))
    if ort is None or not ort.bau or vorhaben.get("stand") == "ende":
        return False
    if ist_fertig(ort):
        vorhaben["stand"] = "ende"
        return False
    art = KATALOG[ort.art]
    # Grenze der Arbeit, gerundet wie gespeichert: Ungerundet lag sie bei Agnes_Werkstatt (Dauerbetrieb,
    # ab Tag ~126) bei 40,2495 Stunden, gespeichert wurden 40,249 – es galt für immer „noch Arbeit
    # möglich“, der Zuwachs wurde weggerundet, und niemand brachte mehr Material (84 Bewohnertage).
    grenze = round(_anteile(ort)[1] * art.stunden, 3)
    f = fehlt(ort)
    if ort.bau.get("arbeit", 0.0) < grenze:  # es ist Material da, das verbaut werden kann
        if not _hingehen(welt, b, (ort.x, ort.y), minuten, minuten_pro_feld):
            b.ziel = ort.id
            return True
        from eden.simulation.arbeit import werkzeug_faktor  # spät: arbeit importiert bauen

        stunden = (minuten / 60 * (0.75 + 0.5 * b.persoenlichkeit.get("fleiss", 0.5)) * gesundheit.leistung(b)
                   * werkzeug_faktor(b, minuten / 60) * fertigkeiten.arbeiten(welt, b, "bauen", minuten / 60))
        ort.bau["arbeit"] = min(grenze, round(ort.bau["arbeit"] + stunden, 3))
        tagesgeschehen.leisten(welt, b, f"Stunden an {ort.name} gebaut", minuten / 60, "")
        b.taetigkeit, b.ziel = "bauen", ort.id
        aktualisieren(welt, ort, b)
        gesundheit.verunglueckt(welt, b, zufall, "bauen", stunden)
        return True
    traegt = {w: min(b.habe.get(w, 0.0), f[w]) for w in ("holz", "stein") if f[w] > 0}
    if any(m > 0 for m in traegt.values()):  # mitgebrachtes Material verbauen
        if not _hingehen(welt, b, (ort.x, ort.y), minuten, minuten_pro_feld):
            b.ziel = ort.id
            return True
        for ware, menge in traegt.items():
            if menge > 0:
                b.habe[ware] = round(b.habe[ware] - menge, 3)
                ort.bau["material"][ware] = round(ort.bau["material"].get(ware, 0.0) + menge, 3)
        b.taetigkeit, b.ziel = "bauen", ort.id
        aktualisieren(welt, ort, b)
        return True
    lager = next((o for o in welt.orte.values() if o.art == "lager"), None)
    # aus dem Lager in ganzen Stücken, auch wenn nur noch ein Rest fehlt
    holen = {w: min(math.ceil(f[w]), lager.vorrat.get(w, 0.0)) for w in ("holz", "stein") if f[w] > 0} if lager else {}
    if vorhaben.get("material") == "lager" and any(m >= 0.1 for m in holen.values()):
        if not _hingehen(welt, b, (lager.x, lager.y), minuten, minuten_pro_feld):
            b.ziel = lager.id
            return True
        platz = TRAGEN
        for ware, menge in holen.items():
            menge = abgerundet(min(menge, platz))
            if menge < 0.1:
                continue
            platz -= menge
            lager.vorrat[ware] = round(lager.vorrat[ware] - menge, 3)
            lagerbuch.eintragen(welt, b, ware, -menge, f"für {ort.name}")
            b.habe[ware] = round(b.habe.get(ware, 0.0) + menge, 3)
            welt.melde("nehmen", f"{b.name} nimmt {_menge_text(ware, menge)} aus dem Lager (für {ort.name}).",
                       (b.id,), ware=ware, menge=menge, bau=ort.id)
        b.taetigkeit, b.ziel = "unterwegs", lager.id
        return True
    vorhaben["stand"] = "ende"
    woher = "im Lager und bei mir" if vorhaben.get("material") == "lager" else "bei mir"
    _merken(welt, b, f"Ich wollte an {ort.name} bauen, aber {woher} war kein "
                     + " und kein ".join(n for w, n in (("holz", "Holz"), ("stein", "Stein")) if f[w] > 0)
                     + " mehr.")
    return False


def _menge_text(ware: str, menge: float) -> str:
    return f"{menge:g} " + {"holz": "Holz", "stein": "Stein", "nahrung": "Nahrung"}.get(ware, ware)


# --- Wirkung (7.3): Schlafen, Schatten -----------------------------------------------------

SCHLAFPLAETZE = {"hütte": 2, "haus": 4}
HAUS_ERHOLUNG = 1.25  # so viel schneller kommt die Energie im Haus im Schlaf zurück
NAH = 1.5  # so nah (Felder) an der Tür gilt man als „im Gebäude“


def darf_hinein(ort: Ort, b: Bewohner) -> bool:
    """Offen ist offen; ein verschlossenes Gebäude nur für Besitzer und Eingelassene."""
    if not ort.bau.get("verschlossen"):
        return True
    return b.id in ort.bau.get("besitzer", []) or b.id in ort.bau.get("eingelassen", [])


def schlafplatz_text(welt: Welt, b: Bewohner) -> str:
    """Für den Prompt – nur, wenn es Gebäude zum Schlafen gibt."""
    betten = [o for o in gebaeude(welt) if o.art in SCHLAFPLAETZE and ist_fertig(o)]
    if not betten:
        return ""
    jetzt = welt.orte[b.schlafplatz].name if b.schlafplatz in welt.orte else "Lagerfeuer"
    liste = "; ".join(
        f"{o.name} ({o.art}, {SCHLAFPLAETZE[o.art]} Plätze, {besitzer_text(welt, o)}"
        + (", verschlossen" if o.bau.get("verschlossen") else "") + ")" for o in betten)
    return (f"Schlafplatz (\"schlafplatz\", gilt, bis du ihn änderst): Lagerfeuer oder {liste}. "
            f"Du schläfst jetzt: {jetzt}.")


def wohnen_text(welt: Welt, b: Bewohner) -> str:
    """„Wer wo schläft: Friedrichs_Haus: Friedrich, du.“ – nur gewählte, fertige Gebäude (nach der
    Testwoche, Dez. 2026); wer nicht genannt ist, schläft am Lagerfeuer."""
    je: dict[int, list[str]] = {}
    for x in sorted(welt.bewohner.values(), key=lambda x: x.id):
        ort = welt.orte.get(x.schlafplatz) if x.lebendig and x.schlafplatz is not None else None
        if ort is not None and ist_fertig(ort):
            je.setdefault(ort.id, []).append("du" if x.id == b.id else x.name)
    if not je:
        return ""
    teile = [f"{welt.orte[i].name}: {', '.join(namen)}" for i, namen in je.items()]
    return f"Wer wo schläft (alle anderen am Lagerfeuer): {'; '.join(teile)}."


def schlafplatz_waehlen(welt: Welt, b: Bewohner, wert: Any) -> str:
    """„schlafplatz“ aus einer Antwort übernehmen; liefert einen Grund, wenn es nicht geht."""
    name = _text(wert, 40).lower()
    if not name or name in ("null", "none"):
        return ""  # bleibt
    if name in ("lagerfeuer", "feuer", "draußen"):
        b.schlafplatz = None
        return ""
    ort = next((o for o in gebaeude(welt) if o.name.lower() == name), None)
    if ort is None or ort.art not in SCHLAFPLAETZE:
        return f"Ich wollte in „{wert}“ schlafen, aber dort kann man nicht schlafen."
    if not ist_fertig(ort):
        return f"Ich wollte in {ort.name} schlafen, aber es ist noch nicht fertig."
    if not darf_hinein(ort, b):
        return f"Ich wollte in {ort.name} schlafen, aber es ist verschlossen."
    b.schlafplatz = ort.id
    return ""


def schlafplatz(welt: Welt, b: Bewohner) -> Ort | None:
    """Wo der Bewohner heute Nacht schläft – das gewählte Gebäude, wenn es geht (sonst None =
    Lagerfeuer). Wer zuerst kommt, hat den Platz; ist es voll oder zu, merkt er sich das einmal."""
    ort = welt.orte.get(b.schlafplatz) if b.schlafplatz is not None else None
    if ort is None or not ist_fertig(ort):
        return None
    if not darf_hinein(ort, b):
        if b.plan.get("nicht_hinein") != ort.id:
            b.plan["nicht_hinein"] = ort.id
            _merken(welt, b, f"Ich wollte in {ort.name} schlafen, aber es war verschlossen.")
        return None
    schon_da = sum(1 for x in welt.bewohner.values() if x.lebendig and x.id != b.id
                   and x.taetigkeit in ("schlafen", "ruhen", "unterwegs") and x.ziel == ort.id)
    if schon_da >= SCHLAFPLAETZE[ort.art]:
        if b.plan.get("voll") != ort.id:
            b.plan["voll"] = ort.id
            _merken(welt, b, f"Ich wollte in {ort.name} schlafen, aber alle Plätze waren belegt.")
        return None
    for k in GEMERKT:  # es ging wieder – ändert es sich erneut, wird es wieder gemeldet
        b.plan.pop(k, None)
    return ort


# Was „schon einmal gemeldet“ war, gilt über den Tagesplan hinaus (der jeden Morgen neu ist) –
# sonst kam „verschlossen“ jede Nacht neu ins Gedächtnis (Abnahme 7.5: bis 364 von 1710 Erinnerungen).
GEMERKT = ("nicht_hinein", "voll", "ertrag")  # „ertrag“: Gewohnheit, gilt bis zur Änderung (Dez. 2026)


def gemerktes(plan: dict[str, Any]) -> dict[str, Any]:
    """Für einen neuen Tagesplan: was aus dem alten bleiben muss."""
    return {k: plan[k] for k in GEMERKT if k in plan}


def drinnen(welt: Welt, b: Bewohner) -> Ort | None:
    """Das fertige Gebäude, an dem der Bewohner gerade ist (sein Ziel, er steht an der Tür)."""
    ort = welt.orte.get(b.ziel) if b.ziel is not None else None
    if ort is None or not ist_fertig(ort) or math.dist((b.x, b.y), (ort.x + 0.5, ort.y + 0.5)) > NAH:
        return None
    return ort


# --- Wirkung (7.3): Scheune, Besitz, Einbruch -----------------------------------------------

MIT_VORRAT = {"scheune"}  # Gebäude mit eigenem Vorrat (nehmen/ablegen mit "wo", siehe austausch.py)
GEBAEUDE_FELD = ('"gebaeude": {"an": "Name deines Gebäudes", "verschliessen": true|false, '
                 '"einlassen": "Namen", "aussperren": "Namen", "besitzer": "mich|alle|Namen"} oder null')


def vorrat_text(welt: Welt) -> str:
    """Für den Prompt: Scheunen und was darin liegt."""
    teile = []
    for o in gebaeude(welt):
        if o.art in MIT_VORRAT and ist_fertig(o):
            inhalt = ", ".join(f"{m:.0f} {w.capitalize()}" for w, m in sorted(o.vorrat.items()) if m >= 1)
            teile.append(f"{o.name} ({besitzer_text(welt, o)}"
                         + (", verschlossen" if o.bau.get("verschlossen") else "") + f"): {inhalt or 'leer'}")
    return ("Scheunen: " + "; ".join(teile) + ".") if teile else ""


def eigene(welt: Welt, b: Bewohner) -> list[Ort]:
    return [o for o in gebaeude(welt) if b.id in o.bau.get("besitzer", [])]


def eigene_text(welt: Welt, b: Bewohner) -> str:
    """Für den Prompt: die eigenen Gebäude – und dass man sie verwalten kann."""
    teile = []
    for o in eigene(welt, b):
        andere = [welt.bewohner[i].name for i in o.bau["besitzer"] if i != b.id and i in welt.bewohner]
        drin = [welt.bewohner[i].name for i in o.bau.get("eingelassen", []) if i in welt.bewohner]
        teile.append(f"{o.name} ({o.art}" + (f", mit {', '.join(andere)}" if andere else "")
                     + (", verschlossen" if o.bau.get("verschlossen") else ", offen")
                     + (f", eingelassen: {', '.join(drin)}" if drin else "") + ")")
    if not teile:
        return ""
    return ("Deine Gebäude: " + "; ".join(teile) + ". Mit \"gebaeude\" kannst du abschließen oder öffnen, "
            "jemanden einlassen oder aussperren oder es anderen geben (\"besitzer\").")


def verwalten(welt: Welt, b: Bewohner, daten: Any) -> str:
    """„gebaeude“ aus einer Antwort umsetzen; liefert einen Grund, wenn es nicht geht."""
    if not isinstance(daten, dict) or not daten:
        return ""
    name = _text(daten.get("an"), 40).lower()
    ort = next((o for o in gebaeude(welt) if o.name.lower() == name), None)
    if ort is None:
        return f"Ich wollte „{daten.get('an')}“ verwalten, aber dieses Gebäude gibt es nicht."
    if not ort.bau.get("besitzer"):
        return f"Ich wollte {ort.name} verwalten, aber es gehört allen."
    if b.id not in ort.bau["besitzer"]:
        return f"Ich wollte {ort.name} verwalten, aber es gehört mir nicht."
    bau = ort.bau
    aenderungen = []
    if "verschliessen" in daten and daten["verschliessen"] is not None:
        zu = str(daten["verschliessen"]).strip().lower() in ("true", "ja", "1")
        if zu != bool(bau.get("verschlossen")):
            bau["verschlossen"] = zu
            aenderungen.append("schließt ab" if zu else "schließt auf")
    for feld, rein in (("einlassen", True), ("aussperren", False)):
        ids = [i for i in _besitzer(welt, b, daten.get(feld)) if i != b.id]
        eingelassen = set(bau.get("eingelassen", []))
        neu = (eingelassen | set(ids)) if rein else (eingelassen - set(ids))
        if neu != eingelassen:
            bau["eingelassen"] = sorted(neu)
            namen = ", ".join(welt.bewohner[i].name for i in ids)
            aenderungen.append(f"lässt {namen} hinein" if rein else f"sperrt {namen} aus")
    if daten.get("besitzer") not in (None, "", "null"):
        besitzer = _besitzer(welt, b, daten.get("besitzer"))
        if besitzer != bau["besitzer"]:
            bau["besitzer"] = besitzer
            if not besitzer:
                bau["verschlossen"] = False  # was allen gehört, ist offen
            aenderungen.append(f"gibt es weiter ({besitzer_text(welt, ort)})")
    if aenderungen:
        welt.melde("bau", f"{b.name} {' und '.join(aenderungen)}: {ort.name}.", (b.id,), ort=ort.id,
                   stand="verwaltet", verschlossen=bool(bau.get("verschlossen")),
                   besitzer=list(bau["besitzer"]), eingelassen=list(bau.get("eingelassen", [])))
    return ""


# --- Aufbewahren: wie viel Privatbesitz man unterbringen kann ------------------------------

AUFBEWAHREN_OHNE = TRAGEN  # ohne eigenes Gebäude: was man bei sich tragen kann
AUFBEWAHREN = {"hütte": 150.0, "haus": 300.0}  # je Ware; eine eigene Scheune: beliebig viel
AUFBEWAHREN_WAREN = ("nahrung", "holz", "stein")  # Werkzeug ist ein Gerät, keine Menge


def aufbewahren_grenze(welt: Welt, b: Bewohner) -> float | None:
    """Höchstmenge je Ware in der eigenen Habe – None = unbegrenzt (eigene Scheune).
    Das größte eigene fertige Gebäude zählt; Werkstatt und Unterstand bieten keinen Platz."""
    grenze = AUFBEWAHREN_OHNE
    for o in eigene(welt, b):
        if not ist_fertig(o):
            continue
        if o.art == "scheune":
            return None
        grenze = max(grenze, AUFBEWAHREN.get(o.art, 0.0))
    return grenze


def aufbewahren_platz(welt: Welt, b: Bewohner, ware: str) -> float:
    """Wie viel von `ware` noch in die Habe passt."""
    grenze = aufbewahren_grenze(welt, b)
    if grenze is None or ware not in AUFBEWAHREN_WAREN:
        return math.inf
    return max(0.0, grenze - b.habe.get(ware, 0.0))


def aufbewahren_text(welt: Welt, b: Bewohner) -> str:
    """Für den Prompt – sachlich, wie die Welt es regelt."""
    grenze = aufbewahren_grenze(welt, b)
    deine = "beliebig viel" if grenze is None else f"höchstens {grenze:g} je Ware"
    return (f"Aufbewahren: Ohne eigenes Gebäude kann man von Nahrung, Holz und Stein je höchstens "
            f"{AUFBEWAHREN_OHNE:g} bei sich haben, mit eigener Hütte {AUFBEWAHREN['hütte']:g}, mit eigenem Haus "
            f"{AUFBEWAHREN['haus']:g}, mit eigener Scheune beliebig viel; was darüber hinausgeht, kommt ins Lager. "
            f"Du kannst {deine} aufbewahren.")


def _baut_mit_material(b: Bewohner) -> bool:
    bau = b.plan.get("bau")
    return isinstance(bau, dict) and bau.get("stand") != "ende"


def system_aufbewahren(welt: Welt, zufall: Any) -> None:
    """Was über die Grenze geht, kommt ins Lager. Höchstens eine Meldung je Bewohner und Tag
    (wer mit „Ertrag behalten“ arbeitet, liefe sonst jede Stunde darüber)."""
    lager = next((o for o in welt.orte.values() if o.art == "lager"), None)
    if lager is None:
        return
    tag = welt.tick // welt.ticks_pro_tag
    for b in welt.bewohner.values():
        if not b.lebendig:
            continue
        grenze = aufbewahren_grenze(welt, b)
        if grenze is None:
            continue
        zuviel = {}
        for ware in AUFBEWAHREN_WAREN:
            erlaubt = grenze + (TRAGEN if ware in ("holz", "stein") and _baut_mit_material(b) else 0.0)
            menge = round(b.habe.get(ware, 0.0) - erlaubt, 1)
            if menge >= 0.1:
                zuviel[ware] = menge
        if not zuviel:
            continue
        for ware, menge in zuviel.items():
            b.habe[ware] = round(b.habe[ware] - menge, 3)
            lager.vorrat[ware] = round(lager.vorrat.get(ware, 0.0) + menge, 3)
            lagerbuch.eintragen(welt, b, ware, menge, "zu viel zum Aufbewahren")
        if b.plan.get("aufbewahren_gemeldet") != tag:
            b.plan["aufbewahren_gemeldet"] = tag
            was = ", ".join(_menge_text(w, m) for w, m in zuviel.items())
            welt.melde("aufbewahren", f"{b.name} kann nicht mehr aufbewahren und bringt {was} ins Lager.",
                       (b.id,), **{w: m for w, m in zuviel.items()}, grenze=grenze)


def system_bauten(welt: Welt, zufall: Any) -> None:
    """Besitzer bemerken einen Einbruch, sobald sie wieder an ihrem Gebäude sind (wach)."""
    for ort in gebaeude(welt):
        offen = [e for e in ort.bau.get("einbrueche", []) if len(e["bemerkt"]) < len(ort.bau["besitzer"])]
        if not offen:
            continue
        for i in ort.bau["besitzer"]:
            b = welt.bewohner.get(i)
            if b is None or not b.lebendig or b.taetigkeit == "schlafen" or drinnen(welt, b) is not ort:
                continue
            neu = [e for e in offen if i not in e["bemerkt"] and e["tick"] < welt.tick]
            if not neu:
                continue
            fehlt_ = ", ".join(_menge_text(e["ware"], e["menge"]) for e in neu)
            gedaechtnis.merken(welt, b, Erinnerung(
                tick=welt.tick, art="einbruch", text=f"Jemand ist in {ort.name} eingebrochen: es fehlen {fehlt_}.",
                wichtigkeit=7))
            for e in neu:
                e["bemerkt"].append(i)
