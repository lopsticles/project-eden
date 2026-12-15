"""Abende am Lagerfeuer: Erzählen und Feste (Dezember 2026).

Welt „Eden“, Tag 133: Fast alles, worüber die Bewohner sprachen, waren Lager, Entnahmen und
Anmeldungen – die Welt bot ihnen kaum etwas anderes an. Jetzt gibt es Abende (Nutzerwunsch 12.12.2026):

- Ab FEUER_STUNDE zieht es alle KI-Bewohner, die nichts anderes vorhaben, ans Lagerfeuer
  (handeln.py, Tätigkeit „am_feuer“). Wer etwas anderes plant, tut das.
- Um ERZAEHL_STUNDE erzählt einer der Anwesenden etwas (eine Anfrage), wenn mindestens ERZAEHL_AB
  KI-Bewohner da sind: bevorzugt, wer ein Erzähler-Amt hat (aemter.py), sonst nach Offenheit.
  Wer zuhört, erinnert sich; die Geschichte kommt in die Dorfchronik (welt.aufzeichnungen["geschichten"])
  und kann später weitererzählt werden.
- Am ersten Tag jeder Jahreszeit feiert das Dorf ab FEST_STUNDE ein Fest („feiern“). Um ERZAEHL_STUNDE
  sagt jeder Anwesende etwas (Trinkspruch, Lied, Wunsch) und kann mit jemandem tanzen – je eine Anfrage.

Ausgewertet wird eine Stunde später (vor dem Rückblick um 21 Uhr, damit er den Abend schon kennt).
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable
from typing import Any

from eden.gateway.anbieter import Anfrage
from eden.simulation import aemter, gedaechtnis, kalender
from eden.simulation.gespraeche import meinungen_text, person
from eden.simulation.modell import Bewohner, Welt

FEUER_STUNDE = 18
FEST_STUNDE = 17
ERZAEHL_STUNDE = 20
SCHLAF_STUNDE = 21  # = handeln.WACH_BIS (kein Import: handeln hängt hiervon ab)
NAH = 3.0  # Felder ums Feuer
ERZAEHL_AB = 3  # so viele KI-Bewohner müssen am Feuer sein
CHRONIK_MAX = 40
TITEL_ZEICHEN = 60
GESCHICHTE_ZEICHEN = 700
FESTE = {"Frühling": "Frühlingsfest", "Sommer": "Mittsommerfest", "Herbst": "Erntefest",
         "Winter": "Wintersonnwendfeuer"}
CHRONIK = "geschichten"
# Welt „Eden“, Tag 142–162: 16 Geschichten, fast alle „Als ich ein Kind war …“, Titel nach dem Muster
# „Der Fuchs, der die Sterne zählt(e)“, Sätze aus gehörten Geschichten übernommen. Deshalb gibt jeder
# Abend eine Art vor (reihum in einer je Welt gemischten Reihenfolge), und gehörte Geschichten stehen
# nicht mehr in den Erinnerungen fürs Erzählen – nur ihre Titel, damit niemand sie wiederholt.
GATTUNGEN = (
    "ein Schwank – etwas Lustiges, das hier im Dorf passiert ist oder hätte passieren können",
    "eine Spukgeschichte von einem Ort hier in der Gegend",
    "eine Sage, wie ein Ort im Dorf zu seinem Namen kam",
    "eine Liebesgeschichte",
    "eine Heldengeschichte von jemandem, der etwas Mutiges gewagt hat",
    "ein Rätsel oder eine Geschichte mit einer Frage am Ende, die die anderen lösen sollen",
    "einen Traum, den du neulich hattest",
    "eine Begebenheit aus deinem Leben hier in Eden – etwas, das du selbst erlebt hast",
    "eine Fabel mit Tieren, die eine Lehre hat",
    "eine Geschichte über jemanden hier am Feuer (freundlich, vielleicht ein wenig neckend)",
    "eine erfundene Reise in ein fernes Land",
    "eine Geschichte darüber, wie die Welt entstanden ist oder warum es die Jahreszeiten gibt",
)
KEIN = {"", "null", "none", "nichts", "-", "keine", "kein"}


def feuer(welt: Welt):
    return next((o for o in welt.orte.values() if o.art == "schlafplatz"), None)


def festtag(welt: Welt, tag: int | None = None) -> str | None:
    """Name des Festes am Tag `tag` (Standard: heute) – oder None. Am ersten Tag der Welt keins."""
    tag = welt.tick // welt.ticks_pro_tag if tag is None else tag
    if tag <= 0:
        return None
    z = kalender.zeitpunkt(tag * welt.ticks_pro_tag, welt.ticks_pro_tag)
    return FESTE[z.jahreszeit] if z.tag_in_jahreszeit == 1 else None


def abend_am_feuer(welt: Welt, stunde: int) -> str | None:
    """Wohin es abends die Freien zieht: "feiern" (Festtag), "am_feuer" oder None."""
    if festtag(welt) and FEST_STUNDE <= stunde < SCHLAF_STUNDE:
        return "feiern"
    if FEUER_STUNDE <= stunde < SCHLAF_STUNDE:
        return "am_feuer"
    return None


def plan_text(welt: Welt) -> str:
    """Für den Tagesplan: was heute Abend am Feuer ist."""
    f = feuer(welt)
    if f is None:
        return ""
    tag = welt.tick // welt.ticks_pro_tag
    if fest := festtag(welt, tag):
        return f"Heute ist das {fest}: Ab {FEST_STUNDE} Uhr feiert das Dorf am {f.name}. Wer mag, kommt."
    if fest := festtag(welt, tag + 1):
        return f"Morgen ist das {fest} am {f.name}."
    return f"Abends ab {FEUER_STUNDE} Uhr sitzt, wer Zeit hat, am {f.name}; oft erzählt dort jemand etwas."


def chronik(welt: Welt) -> list[dict[str, Any]]:
    return welt.aufzeichnungen.get(CHRONIK, [])


def anwesende(welt: Welt, modell_fuer: Callable[[Bewohner], str | None]) -> list[Bewohner]:
    f = feuer(welt)
    if f is None:
        return []
    return [b for b in sorted(welt.bewohner.values(), key=lambda x: x.id)
            if b.lebendig and b.taetigkeit not in ("schlafen", "versammlung") and modell_fuer(b)
            and math.dist((b.x, b.y), (f.x + 0.5, f.y + 0.5)) <= NAH]


def erzaehler_waehlen(welt: Welt, da: list[Bewohner]) -> Bewohner:
    """Wer ein Erzähler-Amt hat und da ist, erzählt; sonst das Los, gewichtet nach Offenheit (wer gestern
    erzählt hat, kommt seltener dran). Eigener Zufall: stört den Zufall der Welt nicht."""
    amt = aemter.inhaber(welt, "erzähl")
    if amt is not None and any(b.id == amt for b in da):
        return next(b for b in da if b.id == amt)
    zuletzt = chronik(welt)[-1]["von"] if chronik(welt) else None
    zufall = random.Random(f"erzaehlen:{welt.startwert}:{welt.tick}")
    gewichte = [(0.2 + b.persoenlichkeit.get("offenheit", 0.5)) * (0.2 if b.id == zuletzt else 1.0) for b in da]
    return zufall.choices(da, gewichte)[0]


def _satz(wert: Any, laenge: int) -> str:
    text = " ".join(str(wert).split()).strip("„“\"' ") if isinstance(wert, str | int | float) else ""
    if text.lower() in KEIN:
        return ""
    if len(text) <= laenge:
        return text
    return text[:laenge - 1].rsplit(" ", 1)[0].rstrip(" ,;:–-") + "…"


def _kopf(welt: Welt, b: Bewohner, da: list[Bewohner]) -> str:
    z = kalender.zeitpunkt(welt.tick, welt.ticks_pro_tag)
    namen = ", ".join(x.name for x in da if x.id != b.id)
    return (f"Es ist {z.stunde} Uhr abends, Tag {z.tag_im_jahr} im {z.jahreszeit}, Jahr {z.jahr}. "
            f"Am {feuer(welt).name} sitzen mit dir: {namen}.\n")


def gattung(welt: Welt) -> str:
    """Welche Art Geschichte heute Abend dran ist: reihum nach dem Tag (die Chronik ist gekürzt, taugt
    also nicht als Zähler) – zwölf Abende hintereinander, jede Art einmal."""
    reihe = list(GATTUNGEN)
    random.Random(f"gattungen:{welt.startwert}").shuffle(reihe)
    return reihe[welt.tick // welt.ticks_pro_tag % len(reihe)]


def erzaehl_anfrage(welt: Welt, b: Bewohner, da: list[Bewohner], leitsatz: str = "") -> Anfrage:
    bekannt = "; ".join(f"„{g['titel']}“" for g in chronik(welt)[-12:])
    eigene = [e for e in b.gedaechtnis if e.art != "geschichte"]
    erinnerungen = gedaechtnis.auswaehlen(welt, b, [], anzahl=8, kandidaten=eigene)
    benutzer = (
        _kopf(welt, b, da)
        + "Die anderen schauen dich an – heute Abend bist du mit Erzählen dran.\n"
        + (f"Im Dorf schon erzählt: {bekannt}.\n" if bekannt else "")
        + f"Woran du dich erinnerst:\n{gedaechtnis.als_text(welt, erinnerungen) or '- (nichts Besonderes)'}\n\n"
        f"Heute ist dran: {gattung(welt)}. Das ist nur eine Anregung. Du wählst das Thema, erfunden oder wahr.\n"
        "Erzähl etwas Neues, in deinen eigenen Worten – keine der schon erzählten Geschichten, auch nicht "
        "abgewandelt. Fang nicht mit „Als ich ein Kind war“ oder „Als Kind“ an, und gib ihr einen Titel, "
        "der nicht nach dem Muster „Der …, der …“ gebaut ist.\n"
        'Antworte als JSON: {"titel": "kurzer Titel", "erzaehlung": "die Geschichte in 3–5 Sätzen"} '
        '– oder {"titel": null}, wenn du heute nichts erzählen magst.')
    return Anfrage(zweck="erzaehlen", bewohner=b.id, tick=welt.tick, max_tokens=380,
                   nachrichten=[{"role": "system", "content": person(welt, b, leitsatz)},
                                {"role": "user", "content": benutzer}])


def fest_anfrage(welt: Welt, b: Bewohner, da: list[Bewohner], fest: str, leitsatz: str = "") -> Anfrage:
    erinnerungen = gedaechtnis.auswaehlen(welt, b, [fest], anzahl=5)
    benutzer = (
        _kopf(welt, b, da)
        + f"Das Dorf feiert das {fest}.\n"
        + (f"Wie du zu ihnen stehst:\n{m}\n" if (m := meinungen_text(welt, b, notiz=False, nur=[x.id for x in da]))
           else "")
        + f"Woran du dich erinnerst:\n{gedaechtnis.als_text(welt, erinnerungen) or '- (nichts Besonderes)'}\n\n"
        "Was tust du beim Fest? Ein Trinkspruch, ein Lied, ein Wunsch für die neue Jahreszeit, ein Scherz – "
        "oder du genießt still.\n"
        'Antworte als JSON: {"sagen": "was du sagst oder singst, 1–2 Sätze, oder null", '
        '"tanzen_mit": "Name eines Anwesenden oder null"}')
    return Anfrage(zweck="fest", bewohner=b.id, tick=welt.tick, max_tokens=160,
                   nachrichten=[{"role": "system", "content": person(welt, b, leitsatz)},
                                {"role": "user", "content": benutzer}])


def geschichte_festhalten(welt: Welt, b: Bewohner, daten: dict[str, Any] | None,
                          zuhoerer: list[Bewohner]) -> dict[str, Any] | None:
    daten = daten if isinstance(daten, dict) else {}
    titel, text = _satz(daten.get("titel"), TITEL_ZEICHEN), _satz(daten.get("erzaehlung"), GESCHICHTE_ZEICHEN)
    if not titel or not text:
        return None
    ids = [x.id for x in zuhoerer if x.id != b.id]
    g = {"tick": welt.tick, "von": b.id, "name": b.name, "titel": titel, "text": text, "zuhoerer": ids}
    liste = welt.aufzeichnungen.setdefault(CHRONIK, [])
    liste.append(g)
    del liste[:-CHRONIK_MAX]
    welt.melde("geschichte", f"Am {feuer(welt).name} erzählt {b.name} „{titel}“: {text}", (b.id, *ids),
               titel=titel)
    return g


def fest_festhalten(welt: Welt, fest: str, antworten: dict[int, dict[str, Any]], da: list[Bewohner]) -> None:
    namen = {x.name.lower(): x.id for x in da}
    reden = [(i, s) for i, d in sorted(antworten.items()) if (s := _satz(d.get("sagen"), 240))]
    paare: list[tuple[int, int]] = []
    for i, d in sorted(antworten.items()):
        j = namen.get(_satz(d.get("tanzen_mit"), 40).lower())
        if j is not None and j != i and (j, i) not in paare and (i, j) not in paare:
            paare.append((i, j))
    name = {x.id: x.name for x in da}
    teile = [f"{name[i]}: „{s}“" for i, s in reden]
    if paare:
        teile.append("Es tanzten " + ", ".join(f"{name[i]} mit {name[j]}" for i, j in paare))
    dabei = ", ".join(x.name for x in da)
    text = f"{fest} am {feuer(welt).name} (dabei: {dabei})" + (": " + "; ".join(teile) if teile else "") + "."
    welt.melde("fest", text[:1500], tuple(x.id for x in da), fest=fest, reden=reden, tanz=paare)


class Feuerabend:
    """Erzählen und Feste am Abend – `system` gehört in Denken.system, vor den Rückblick."""

    def __init__(self, gateway: Any, ki: dict[str, Any] | None = None) -> None:
        ki = ki or {}
        self.gateway = gateway
        self.warten_s = float(ki.get("warten_s", 5.0))
        self.leitsatz = str(ki.get("leitsatz", ""))
        self.laufend: dict[int, Any] = {}  # Bewohner → Zukunft
        self.da: list[int] = []
        self.fest: str | None = None
        self.erzaehler: int | None = None
        self.tag: int | None = None  # an welchem Tag schon begonnen

    def system(self, welt: Welt, modell_fuer: Callable[[Bewohner], str | None]) -> None:
        stunde = kalender.zeitpunkt(welt.tick, welt.ticks_pro_tag).stunde
        tag = welt.tick // welt.ticks_pro_tag
        if self.laufend and stunde != ERZAEHL_STUNDE:
            self.gateway.warten(list(self.laufend.values()), self.warten_s)
            self._auswerten(welt)
        if stunde == ERZAEHL_STUNDE and self.tag != tag:
            self.tag = tag
            self._beginnen(welt, modell_fuer)

    def _beginnen(self, welt: Welt, modell_fuer: Callable[[Bewohner], str | None]) -> None:
        da = anwesende(welt, modell_fuer)
        self.da, self.fest, self.erzaehler = [b.id for b in da], festtag(welt), None
        if self.fest:
            if len(da) < 2:
                welt.melde("fest", f"Das {self.fest} fiel klein aus – kaum jemand kam ans Feuer.",
                           tuple(self.da), fest=self.fest, ausgefallen=True)
                return
            for b in da:
                self.laufend[b.id] = self.gateway.einreichen(
                    fest_anfrage(welt, b, da, self.fest, self.leitsatz), modell_fuer(b))
            return
        if len(da) < ERZAEHL_AB:
            return
        e = erzaehler_waehlen(welt, da)
        self.erzaehler = e.id
        self.laufend[e.id] = self.gateway.einreichen(erzaehl_anfrage(welt, e, da, self.leitsatz), modell_fuer(e))

    def _auswerten(self, welt: Welt) -> None:
        antworten: dict[int, dict[str, Any]] = {}
        for i, zukunft in sorted(self.laufend.items()):
            if zukunft.done():
                a = zukunft.result()
                if a.erfolg and isinstance(a.daten, dict):
                    antworten[i] = a.daten
        self.laufend = {}
        da = [welt.bewohner[i] for i in self.da if i in welt.bewohner and welt.bewohner[i].lebendig]
        if self.fest:
            fest_festhalten(welt, self.fest, antworten, da)
        elif self.erzaehler in antworten and (b := welt.bewohner.get(self.erzaehler)) is not None:
            geschichte_festhalten(welt, b, antworten[self.erzaehler], da)
