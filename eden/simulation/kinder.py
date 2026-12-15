"""Kinder und Aufwachsen (Phase 8.3 und 8.4).

Ein Kind ist eine Möglichkeit, keine Folge (Entscheidung 29.11.2026): Es kann nur entstehen, wenn
**beide** Partner es wollen (`"kind": true` im Tagesplan, gilt bis zur Änderung). Die Welt prüft nur,
ob es körperlich geht – Partnerschaft, Frau und Mann, Frau FRAU_VON–FRAU_BIS und Mann ab MANN_AB
Lebensjahren, beide bei Gesundheit ab GESUND_AB, die Frau nicht schon schwanger und nicht kurz nach
einer Geburt. Dann entscheidet der Zufall: CHANCE_JE_MONAT je Lebensmonat. Eine Schwangerschaft
dauert SCHWANGER_TAGE Lebenstage.

Das Kind bekommt den Namen, den die Eltern während der Schwangerschaft wählen (`"kindname"`; zuerst
der Mutter, sonst des Vaters, sonst aus der Namensliste), Persönlichkeit und Konstitution gemischt
aus beiden mit Zufall, und `eltern` = (Mutter, Vater).

Aufwachsen:
- Unter KI_AB Lebensjahren (Kleinkind): nach Regeln – bleibt bei der Mutter (sonst beim Vater,
  sonst am Lagerfeuer), schläft mit, wird getränkt und gefüttert (aus der Habe dieses Elternteils,
  sonst aus dem Lager), braucht nur halb so viel.
- Ab KI_AB denkt es mit KI, das Alter steht im Prompt. Bis KIND_BIS kein Holzfällen, kein
  Steinbruch, kein Bauen (ZU_JUNG) und Dreiviertel des Bedarfs.

Gespeichert in `Bewohner.familie`: "kinderwunsch" (bool), "kindname" ({"w": …, "m": …}),
"schwanger" ({"vater": ID, "seit": Tick}), "geburt" (Tick der letzten Geburt).
"""

from __future__ import annotations

import random
import re
from typing import Any

from eden.simulation import familie, fertigkeiten, kalender, lagerbuch
from eden.simulation.modell import BEDUERFNISSE, ZUEGE, Bewohner, Welt
from eden.simulation.namen import MAENNLICH, MAENNLICH_KINDER, ORDNUNG, WEIBLICH, WEIBLICH_KINDER

KI_AB = 6  # Lebensjahre
KIND_BIS = 14  # bis dahin: ZU_JUNG
ZU_JUNG = ("holzen", "steine", "bauen")
FRAU_VON, FRAU_BIS = 16, 45
MANN_AB = 16
GESUND_AB = 50.0
CHANCE_JE_MONAT = 0.2
SCHWANGER_TAGE = 270  # Lebenstage
PAUSE_TAGE = 180  # nach einer Geburt
VERBRAUCH = {"kleinkind": 0.5, "kind": 0.75, "erwachsen": 1.0}  # Hunger und Durst
FUETTERN_AB = 50.0  # Sättigung/Durst, ab der ein Kleinkind versorgt wird
PORTION = 40.0  # wie handeln.PORTION
MISCHUNG = 0.05  # Streuung der Persönlichkeit um den Schnitt der Eltern (bis Dez. 2026: 0,15; wie beim Start fast gleich)
NAME = re.compile(r"^[A-ZÄÖÜ][a-zäöüß]{1,15}$")


def alter(welt: Welt, b: Bewohner) -> int:
    return kalender.alter(welt, b.geburtstick)


def stufe(welt: Welt, b: Bewohner) -> str:
    a = alter(welt, b)
    return "kleinkind" if a < KI_AB else "kind" if a < KIND_BIS else "erwachsen"


def ki_erlaubt(welt: Welt, b: Bewohner) -> bool:
    return alter(welt, b) >= KI_AB


def zu_jung(welt: Welt, b: Bewohner, tun: str | None) -> bool:
    return tun in ZU_JUNG and alter(welt, b) < KIND_BIS


def verbrauch(welt: Welt, b: Bewohner) -> float:
    return VERBRAUCH[stufe(welt, b)]


def _ticks(welt: Welt, lebenstage: float) -> int:
    """So viele Ticks dauern `lebenstage` in dieser Welt."""
    return round(lebenstage * welt.ticks_pro_tag / welt.lebensjahre)


# --- Wer kann mit wem ein Kind haben ---------------------------------------------------------


def _koerperlich(welt: Welt, frau: Bewohner, mann: Bewohner) -> bool:
    return (frau.lebendig and mann.lebendig and frau.geschlecht == "w" and mann.geschlecht == "m"
            and FRAU_VON <= alter(welt, frau) <= FRAU_BIS and alter(welt, mann) >= MANN_AB)


def kind_partner(welt: Welt, b: Bewohner) -> list[Bewohner]:
    """Partner, mit denen körperlich ein Kind möglich wäre (unabhängig vom Wunsch)."""
    andere = [welt.bewohner[i] for i in familie.partner(b) if i in welt.bewohner]
    return [x for x in andere if (_koerperlich(welt, b, x) if b.geschlecht == "w" else _koerperlich(welt, x, b))]


def _bereit(welt: Welt, frau: Bewohner, mann: Bewohner) -> bool:
    letzte = frau.familie.get("geburt")
    return (_koerperlich(welt, frau, mann) and mann.id in familie.partner(frau)
            and frau.familie.get("kinderwunsch") is True and mann.familie.get("kinderwunsch") is True
            and "schwanger" not in frau.familie
            and min(frau.beduerfnisse["gesundheit"], mann.beduerfnisse["gesundheit"]) >= GESUND_AB
            and (letzte is None or welt.tick - letzte >= _ticks(welt, PAUSE_TAGE)))


# --- Prompt ----------------------------------------------------------------------------------


def _namen(welt: Welt, ids: Any) -> str:
    namen = [welt.bewohner[i].name for i in ids if i in welt.bewohner]
    return " und ".join(namen)


def familie_text(welt: Welt, b: Bewohner) -> str:
    """Eltern, Kinder, Schwangerschaft – für Tagesplan und Profil."""
    zeilen = []
    if b.eltern:
        zeilen.append(f"Deine Eltern: {_namen(welt, b.eltern)}.")
    kinder = [x for x in sorted(welt.bewohner.values(), key=lambda x: x.id) if b.id in x.eltern]
    if kinder:
        zeilen.append("Deine Kinder: " + ", ".join(
            f"{k.name} ({alter(welt, k)} Jahre)" if k.lebendig else f"{k.name} (verstorben)" for k in kinder) + ".")
    s = b.familie.get("schwanger")
    if s:
        tage = round((welt.tick - s["seit"]) * welt.lebensjahre / welt.ticks_pro_tag)
        zeilen.append(f"Du bist schwanger (seit {tage} Tagen), von {_namen(welt, [s['vater']])}.")
    for x in kind_partner(welt, b):
        if b.geschlecht == "m" and (s2 := x.familie.get("schwanger")) and s2["vater"] == b.id:
            zeilen.append(f"{x.name} ist schwanger von dir.")
    return " ".join(zeilen)


def angebot_text(welt: Welt, b: Bewohner) -> str:
    """Kinderwunsch und Name – nur, wenn es mit einem Partner körperlich ginge."""
    teile = []
    partner = kind_partner(welt, b)
    if partner:
        # Neutral gefragt (Nutzerentscheidung 12.12.2026): Wer nie gefragt wurde, las „Du wünschst dir derzeit
        # kein Kind“ – Welt 54644, 93 Tage: kein einziges „true“.
        wunsch = b.familie.get("kinderwunsch")
        stand = ("Bisher wünschst du dir ein Kind." if wunsch is True else
                 "Bisher wünschst du dir kein Kind." if wunsch is False else
                 "Entschieden hast du dich dazu noch nicht.")
        teile.append(f"Kinderwunsch (\"kind\": true = ja, false = nein, null = unentschieden oder wie bisher; gilt, "
                     f"bis du es änderst): Möchtest du mit {_namen(welt, [p.id for p in partner])} ein Kind? Es "
                     f"kann entstehen, wenn ihr es beide wollt. {stand}")
    if _erwartet(welt, b):
        name = b.familie.get("kindname") or {}
        teile.append("Name für das Kind (\"kindname\", null = bleibt): "
                     + (f"bisher Mädchen „{name.get('w')}“, Junge „{name.get('m')}“."
                        if name else "noch keiner gewählt."))
    return "\n".join(teile)


def _erwartet(welt: Welt, b: Bewohner) -> bool:
    if "schwanger" in b.familie:
        return True
    return any((s := welt.bewohner[i].familie.get("schwanger")) and s["vater"] == b.id
               for i in familie.partner(b) if i in welt.bewohner)


def feld_text(welt: Welt, b: Bewohner) -> str:
    felder = []
    if kind_partner(welt, b):
        felder.append('"kind": true|false|null')
    if _erwartet(welt, b):
        felder.append('"kindname": {"w": "Name für ein Mädchen", "m": "Name für einen Jungen"} oder null')
    return ", ".join(felder)


def wunsch_uebernehmen(welt: Welt, b: Bewohner, daten: dict[str, Any]) -> None:
    """„kind“ und „kindname“ aus einer KI-Antwort (nur, was angeboten war)."""
    if kind_partner(welt, b) and (wert := daten.get("kind")) is not None:
        text = str(wert).strip().lower()
        if text in ("true", "ja", "1", "yes"):
            b.familie["kinderwunsch"] = True
        elif text in ("false", "nein", "0", "no"):
            b.familie["kinderwunsch"] = False
    roh = daten.get("kindname")
    if _erwartet(welt, b) and isinstance(roh, dict):
        name = {g: str(roh.get(g) or "").strip().strip("„“\"") for g in ("w", "m")}
        name = {g: n for g, n in name.items() if NAME.match(n)}
        if name:
            b.familie["kindname"] = {**b.familie.get("kindname", {}), **name}


# --- Zeugung und Geburt ----------------------------------------------------------------------


def system_kinder(welt: Welt, zufall: random.Random) -> None:
    """Zu Tagesbeginn: Schwangerschaften beginnen (bei beidseitigem Wunsch, mit Zufall) und enden."""
    if welt.tick % welt.ticks_pro_tag:
        return
    chance = 1 - (1 - CHANCE_JE_MONAT) ** (welt.lebensjahre / 30)  # je Simulationstag
    for frau in sorted(welt.bewohner.values(), key=lambda x: x.id):
        if not frau.lebendig or frau.geschlecht != "w":
            continue
        s = frau.familie.get("schwanger")
        if s:
            if welt.tick - s["seit"] >= _ticks(welt, SCHWANGER_TAGE):
                geburt(welt, frau, zufall)
            continue
        for mann_id in familie.partner(frau):
            mann = welt.bewohner.get(mann_id)
            if mann is None or not _bereit(welt, frau, mann):
                continue
            if zufall.random() < chance:
                frau.familie["schwanger"] = {"vater": mann.id, "seit": welt.tick}
                welt.melde("schwanger", f"{frau.name} ist schwanger von {mann.name}.", (frau.id, mann.id))
            break


def _name(welt: Welt, frau: Bewohner, vater: Bewohner | None, geschlecht: str, zufall: random.Random) -> str:
    lebende = {x.name for x in welt.bewohner.values() if x.lebendig}
    for eltern in (frau, vater):
        wahl = (eltern.familie.get("kindname") or {}).get(geschlecht) if eltern is not None else None
        if wahl and wahl not in lebende:
            return wahl
    alle = {x.name for x in welt.bewohner.values()}
    liste = list(WEIBLICH + WEIBLICH_KINDER if geschlecht == "w" else MAENNLICH + MAENNLICH_KINDER)
    frei = [n for n in liste if n not in alle] or [n for n in liste if n not in lebende]
    if frei:
        return frei[zufall.randrange(len(frei))]
    # Alle Namen tragen schon Lebende: mit Ordnungszahl, damit jeder Name unter Lebenden eindeutig bleibt
    for zusatz in ORDNUNG:
        frei = [f"{n} {zusatz}" for n in liste if f"{n} {zusatz}" not in lebende]
        if frei:
            return frei[zufall.randrange(len(frei))]
    return f"{liste[zufall.randrange(len(liste))]} {welt.naechste_bewohner_id()}"


def geburt(welt: Welt, frau: Bewohner, zufall: random.Random) -> Bewohner:
    s = frau.familie.pop("schwanger")
    vater = welt.bewohner.get(s["vater"])
    geschlecht = "w" if zufall.random() < 0.5 else "m"
    name = _name(welt, frau, vater, geschlecht, zufall)
    eltern = [frau] + ([vater] if vater is not None else [])
    persoenlichkeit = {}
    for z in ZUEGE:
        schnitt = sum(e.persoenlichkeit.get(z, 0.5) for e in eltern) / len(eltern)
        persoenlichkeit[z] = round(min(1.0, max(0.0, zufall.gauss(schnitt, MISCHUNG))), 3)
    konstitution = sum(e.konstitution for e in eltern) / len(eltern)
    kind = Bewohner(
        id=welt.naechste_bewohner_id(), name=name, geschlecht=geschlecht, geburtstick=welt.tick,
        x=frau.x, y=frau.y, beduerfnisse={b: 100.0 for b in BEDUERFNISSE},
        persoenlichkeit=persoenlichkeit, eltern=tuple(e.id for e in eltern),
        konstitution=round(min(1.2, max(0.8, zufall.gauss(konstitution, 0.05))), 3),
        fertigkeiten=fertigkeiten.neugeboren() if frau.fertigkeiten else {},
    )
    welt.bewohner[kind.id] = kind
    frau.familie["geburt"] = welt.tick
    for e in eltern:
        e.familie.pop("kindname", None)
    welt.melde("geburt", f"{frau.name} bringt {'eine Tochter' if geschlecht == 'w' else 'einen Sohn'} zur Welt: "
                         f"{name}" + (f" (Vater: {vater.name})." if vater is not None else "."),
               (kind.id, *(e.id for e in eltern)), geschlecht=geschlecht)
    return kind


# --- Kleinkinder (nach Regeln) ---------------------------------------------------------------


def bezugsperson(welt: Welt, b: Bewohner) -> Bewohner | None:
    """Mutter, sonst Vater – wer von beiden lebt."""
    return next((welt.bewohner[i] for i in b.eltern if i in welt.bewohner and welt.bewohner[i].lebendig), None)


def kleinkind_handeln(welt: Welt, b: Bewohner, nacht: bool, lager: Any, schlafplatz: Any) -> None:
    """Ein Kleinkind bleibt bei seiner Bezugsperson und wird versorgt."""
    bei = bezugsperson(welt, b)
    if bei is not None:
        b.x, b.y = bei.x, bei.y
    elif schlafplatz is not None:
        b.x, b.y = schlafplatz.x + 0.5, schlafplatz.y + 0.5
    b.ziel = None
    w = b.beduerfnisse
    if w["durst"] < FUETTERN_AB:
        w["durst"] = 100.0  # Wasser gibt es am Brunnen genug
    if w["saettigung"] < FUETTERN_AB:
        quelle = bei.habe if bei is not None and bei.habe.get("nahrung", 0.0) >= 1 else (
            lager.vorrat if lager is not None and lager.vorrat.get("nahrung", 0.0) >= 1 else None)
        if quelle is not None:
            quelle["nahrung"] = round(quelle["nahrung"] - 1, 3)
            lagerbuch.eintragen_wenn_lager(welt, quelle, b, "nahrung", -1, "gegessen")
            w["saettigung"] = min(100.0, w["saettigung"] + PORTION)
    b.taetigkeit = "schlafen" if nacht or (bei is not None and bei.taetigkeit == "schlafen") else "spielen"
