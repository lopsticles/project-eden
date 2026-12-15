"""Familie (Phase 8): Partnerschaft – später auch Kinder.

Partnerschaft ist eine Möglichkeit wie der Tausch (Entscheidung 29.11.2026): Ein KI-Bewohner schlägt
sie im Tagesplan jemandem vor (`"partnerschaft": {"art": "vorschlagen", "wen": "Name"}`), sucht ihn
in der freien Zeit auf, und sobald beide wach und nah sind, entscheidet der andere (KI-Anfrage
„partnerschaft“). Beenden kann jede Seite allein, sofort.

Die Welt prüft nur, ob es geht: beide leben, beide mindestens PARTNER_AB Lebensjahre alt, man
schlägt es nicht sich selbst und nicht dem vor, mit dem man schon zusammen ist. Ob man mehrere
Partner hat, treu ist oder wieder geht, regelt die Welt nicht.

Angeboten wird der Vorschlag im Tagesplan nur, wenn man jemanden mag (Zuneigung über MAG_AB, im
Prompt „du magst ihn“) – nach dem Test mit dem lokalen Modell (Dez. 2026) entstanden in einer
frischen Welt sofort Paare, weil das Angebot jeden Morgen dastand, obwohl alle einander noch
gleichgültig waren. Verboten wird nichts: Wer es trotzdem vorschlägt, wird gefragt. Wer gefragt
wird, erfährt, wie er zum anderen steht und was eine Partnerschaft hier bedeutet.

Gespeichert in `Bewohner.familie`: {"partner": [IDs]} (Schema 17).
"""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import Any

from eden.gateway.anbieter import Anfrage
from eden.simulation import gedaechtnis, kalender
from eden.simulation.gespraeche import beziehung, beziehung_text, person
from eden.simulation.modell import Bewohner, Welt

PARTNER_AB = 16  # Lebensjahre
MAG_AB = 0.1  # Zuneigung: ab hier „du magst ihn“ (gespraeche._wort) – erst dann wird der Vorschlag angeboten
NAH = 2.0  # Felder: so nah muss man sein, um es vorzuschlagen
WACH_VON, WACH_BIS = 7, 21
ARTEN = {"vorschlagen": "vorschlagen", "vorschlag": "vorschlagen", "antrag": "vorschlagen",
         "beenden": "beenden", "trennen": "beenden", "trennung": "beenden", "verlassen": "beenden"}

FELD_TEXT = '"partnerschaft": {"art": "vorschlagen|beenden", "wen": "Name"} oder null'


def partner(b: Bewohner) -> list[int]:
    return list(b.familie.get("partner", []))


def alter(welt: Welt, b: Bewohner) -> int:
    return kalender.alter(welt, b.geburtstick)


def _verbinden(a: Bewohner, b: Bewohner) -> None:
    for x, y in ((a, b), (b, a)):
        x.familie["partner"] = sorted(set(partner(x)) | {y.id})


def _trennen(a: Bewohner, b: Bewohner) -> None:
    for x, y in ((a, b), (b, a)):
        rest = [i for i in partner(x) if i != y.id]
        if rest:
            x.familie["partner"] = rest
        else:
            x.familie.pop("partner", None)


# --- Prompt ----------------------------------------------------------------------------------


def partner_text(welt: Welt, b: Bewohner) -> str:
    """„Du lebst in einer Partnerschaft mit Alrik.“ – oder leer."""
    namen = [welt.bewohner[i].name for i in partner(b) if i in welt.bewohner and welt.bewohner[i].lebendig]
    return f"Du lebst in einer Partnerschaft mit {' und '.join(namen)}." if namen else ""


def dorf_text(welt: Welt, b: Bewohner) -> str:
    """Was man im Dorf übereinander weiß: wer mit wem ein Paar ist und wessen Kinder es gibt
    (nach der Testwoche, Dez. 2026 – bis dahin kannte jeder nur seine eigene Familie)."""
    def name(x: Bewohner) -> str:
        return "du" if x.id == b.id else x.name

    lebende = sorted((x for x in welt.bewohner.values() if x.lebendig), key=lambda x: x.id)
    paare = []
    for x in lebende:
        for i in partner(x):
            y = welt.bewohner.get(i)
            if y is not None and y.lebendig and x.id < y.id:
                paare.append(f"{name(x)} und {name(y)}")
    kinder = []
    for x in lebende:
        eltern = [welt.bewohner[i] for i in x.eltern if i in welt.bewohner]
        if eltern:
            kinder.append(f"{name(x)} ({alter(welt, x)}, Kind von {' und '.join(name(e) for e in eltern)})")
    zeilen = []
    if paare:
        zeilen.append(f"Paare im Dorf: {'; '.join(paare)}.")
    if kinder:
        zeilen.append(f"Kinder im Dorf: {'; '.join(kinder)}.")
    return "\n".join(zeilen)


def gemocht(welt: Welt, b: Bewohner) -> list[Bewohner]:
    """Wem man eine Partnerschaft vorschlagen könnte und wen man mag (Zuneigung über MAG_AB)."""
    return [x for x in sorted(welt.bewohner.values(), key=lambda x: x.id)
            if x.lebendig and x.id != b.id and x.id not in partner(b) and alter(welt, x) >= PARTNER_AB
            and b.beziehungen.get(str(x.id), {}).get("zuneigung", 0.0) > MAG_AB]


def angebot_text(welt: Welt, b: Bewohner) -> str:
    """Für den Tagesplan – nur für Bewohner, die alt genug sind und jemanden mögen oder einen Partner haben."""
    if alter(welt, b) < PARTNER_AB:
        return ""
    teile = []
    if gemocht(welt, b):
        teile.append("jemandem, den du magst, eine Partnerschaft vorschlagen – er entscheidet, wenn ihr euch trefft")
    if partner(b):
        teile.append("deine Partnerschaft beenden")
    if not teile:
        return ""
    return f"Partnerschaft (\"partnerschaft\", oder null): Du kannst {' oder '.join(teile)}."


def feld_text(welt: Welt, b: Bewohner) -> str:
    return FELD_TEXT if angebot_text(welt, b) else ""


# --- Prüfen ----------------------------------------------------------------------------------


def pruefen(welt: Welt, b: Bewohner, daten: Any) -> tuple[dict[str, Any] | None, str]:
    """Vorhaben aus einer KI-Antwort – oder (None, Grund), wenn es so nicht geht."""
    if not isinstance(daten, dict) or not daten:
        return None, ""
    roh = str(daten.get("art") or "").strip().lower()
    if roh in ("", "null", "none", "nichts"):
        return None, ""
    art = ARTEN.get(roh)
    if art is None:
        return None, f"„{roh}“ kann man mit einer Partnerschaft nicht tun."
    name = str(daten.get("wen") or "").strip().lower()
    anderer = next((x for x in sorted(welt.bewohner.values(), key=lambda x: x.id)
                    if x.id != b.id and x.name.lower() == name and x.lebendig), None)
    if anderer is None:
        return None, f"Ich wollte mit „{daten.get('wen')}“ eine Partnerschaft {art}, aber die Person gibt es nicht."
    if art == "beenden":
        if anderer.id not in partner(b):
            return None, f"Ich wollte die Partnerschaft mit {anderer.name} beenden, aber wir sind nicht zusammen."
        return {"art": art, "wen": anderer.id, "stand": "offen"}, ""
    if anderer.id in partner(b):
        return None, f"Ich wollte {anderer.name} eine Partnerschaft vorschlagen, aber wir sind schon zusammen."
    if alter(welt, b) < PARTNER_AB or alter(welt, anderer) < PARTNER_AB:
        return None, f"Ich wollte {anderer.name} eine Partnerschaft vorschlagen, aber dafür ist einer von uns zu jung."
    return {"art": art, "wen": anderer.id, "stand": "offen"}, ""


def beenden(welt: Welt, b: Bewohner, v: dict[str, Any]) -> None:
    """Sofort und allein – der andere erfährt es (Erinnerung über das Ereignis)."""
    anderer = welt.bewohner[v["wen"]]
    _trennen(b, anderer)
    v["stand"] = "erledigt"
    welt.melde("partnerschaft", f"{b.name} beendet die Partnerschaft mit {anderer.name}.", (b.id, anderer.id),
               stand="beendet")


# --- Vorschlag: der andere entscheidet -------------------------------------------------------


def antrag_anfrage(welt: Welt, von: Bewohner, an: Bewohner, leitsatz: str = "") -> Anfrage:
    z = kalender.zeitpunkt(welt.tick, welt.ticks_pro_tag)
    erinnerungen = gedaechtnis.auswaehlen(welt, an, [von.name], anzahl=6)
    eigene = partner_text(welt, an)
    n = beziehung(an, von.id).get("gespraeche", 0)
    seine = [welt.bewohner[i].name for i in partner(von) if i in welt.bewohner and welt.bewohner[i].lebendig]
    benutzer = (
        f"Es ist {z.stunde} Uhr, Tag {z.tag_im_jahr} im {z.jahreszeit}, Jahr {z.jahr}.\n"
        f"Was du über {von.name} denkst: {beziehung_text(welt, an, von)}\n"
        f"Richtig miteinander gesprochen habt ihr bisher {'noch nie' if not n else ('einmal' if n == 1 else f'{n}-mal')}.\n"
        + (f"{eigene}\n" if eigene else "")
        + (f"{von.name} lebt bereits in einer Partnerschaft mit {' und '.join(seine)}.\n" if seine else "")
        + f"Woran du dich erinnerst:\n{gedaechtnis.als_text(welt, erinnerungen) or '- (nichts Besonderes)'}\n\n"
        f"{von.name} schlägt dir vor, eine Partnerschaft einzugehen. Eine Partnerschaft heißt hier: Ihr seid ein "
        "Paar, das ganze Dorf weiß es, und nur in einer Partnerschaft kann ein Kind entstehen. Beenden kann sie "
        "jeder von euch jederzeit.\n"
        'Antworte als JSON: {"annehmen": true oder false, "sagen": "was du sagst, ein Satz"}'
    )
    return Anfrage(zweck="partnerschaft", bewohner=an.id, tick=welt.tick, max_tokens=120,
                   nachrichten=[{"role": "system", "content": person(welt, an, leitsatz)},
                                {"role": "user", "content": benutzer}])


def _wach(welt: Welt, b: Bewohner) -> bool:
    return b.lebendig and b.taetigkeit not in ("schlafen", "tot")


class Partnerschaften:
    """Führt Vorschläge aus dem Tagesplan aus: hingehen lassen, fragen, Antwort umsetzen."""

    def __init__(self, gateway: Any, ki: dict[str, Any] | None = None) -> None:
        ki = ki or {}
        self.gateway = gateway
        self.warten_s = float(ki.get("warten_s", 5.0))
        self.leitsatz = str(ki.get("leitsatz", ""))
        self.laufend: dict[int, tuple[Any, int]] = {}  # vorschlagender Bewohner → (Zukunft, an)

    def system(self, welt: Welt, modell_fuer: Callable[[Bewohner], str | None]) -> None:
        offen = [z for z, _ in self.laufend.values() if not z.done()]
        if offen:
            self.gateway.warten(offen, self.warten_s)
        for bid in sorted(self.laufend):
            zukunft, an_id = self.laufend[bid]
            if not zukunft.done():
                continue
            del self.laufend[bid]
            antwort = zukunft.result()
            b, an = welt.bewohner.get(bid), welt.bewohner.get(an_id)
            if b is not None and an is not None:
                self._entscheiden(welt, b, an, antwort.daten if antwort.erfolg else None)
        stunde = kalender.zeitpunkt(welt.tick, welt.ticks_pro_tag).stunde
        for b in sorted(welt.bewohner.values(), key=lambda x: x.id):
            v = b.plan.get("partnerschaft")
            if not (b.lebendig and isinstance(v, dict) and v.get("stand") == "offen") or b.id in self.laufend:
                continue
            an = welt.bewohner.get(v["wen"])
            if an is None or not an.lebendig:
                v["stand"] = "abgelehnt"
                continue
            if v["art"] == "beenden":
                beenden(welt, b, v)
                continue
            if b.plan.get("treffen") is None and not b.plan.get("getroffen"):
                b.plan["treffen"] = an.id  # in der freien Zeit aufsuchen (handeln._besuch)
            if not (WACH_VON <= stunde < WACH_BIS and _wach(welt, b) and _wach(welt, an)
                    and math.dist((b.x, b.y), (an.x, an.y)) <= NAH):
                continue
            v["stand"] = "gefragt"
            modell = modell_fuer(an)
            if modell is None:  # wer nach Regeln lebt, geht keine Partnerschaft ein
                self._entscheiden(welt, b, an, None)
                continue
            self.laufend[b.id] = (self.gateway.einreichen(antrag_anfrage(welt, b, an, self.leitsatz), modell), an.id)

    def _entscheiden(self, welt: Welt, b: Bewohner, an: Bewohner, daten: dict[str, Any] | None) -> None:
        ja = isinstance(daten, dict) and str(daten.get("annehmen")).strip().lower() in ("true", "ja", "1", "yes")
        sagen = str(daten.get("sagen") or "").strip()[:200] if isinstance(daten, dict) else ""
        ja = ja and b.lebendig and an.lebendig
        if ja:
            _verbinden(b, an)
            text = f"{b.name} und {an.name} gehen eine Partnerschaft ein."
        else:
            text = f"{an.name} lehnt die Partnerschaft mit {b.name} ab."
        welt.melde("partnerschaft", text + (f" {an.name}: „{sagen}“" if sagen else ""), (b.id, an.id),
                   stand="angenommen" if ja else "abgelehnt")
