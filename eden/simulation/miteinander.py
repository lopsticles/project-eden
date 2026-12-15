"""Was man gemeinsam tut, bleibt in Erinnerung (nach der Testwoche, Dezember 2026).

Bis dahin entstanden Erinnerungen an andere fast nur aus Trennendem: Zeugen einer Entnahme,
Streit, Versammlungen. Wer stundenlang Seite an Seite Holz hackte, zusammen aß oder einem anderen
etwas beibrachte, wusste davon am Abend nichts mehr. Die Welt hält jetzt beides fest – ohne
Wertung: Ob die gemeinsame Arbeit angenehm war, entscheidet der Bewohner selbst.

- Wer gerade arbeitet, baut oder isst, merkt sich, mit wem (nah, gleiche Tätigkeit, beim Bauen
  dieselbe Baustelle) – je Tätigkeit und Tag jede Person nur einmal.
- Wer lehrt oder belehrt wird, merkt sich das auch (einmal je Tag und Paar).
"""

from __future__ import annotations

import math
import random

from eden.simulation import fertigkeiten, gedaechtnis
from eden.simulation.modell import Bewohner, Erinnerung, Welt

NAH = 3.0  # Felder: so nah muss man beieinander sein (wie beim Lehren, fertigkeiten.LEHR_NAH)
ART = "miteinander"
WICHTIGKEIT = 4
WICHTIGKEIT_LEHREN = 5
TUN = {  # Tätigkeit → „Ich habe mit … …“
    "säen": "die Felder bestellt",
    "ernten": "geerntet",
    "holzen": "Holz gehackt",
    "sammeln": "im Wald gesammelt",
    "steine": "Steine gebrochen",
    "werkzeug": "Werkzeug gemacht",
    "essen": "gegessen",
}
LERNEN = {  # Tätigkeit → „beim …“
    "säen": "Säen", "ernten": "Ernten", "holzen": "Holzhacken", "sammeln": "Sammeln",
    "steine": "Steinebrechen", "werkzeug": "Werkzeugmachen",
}


def _namen(namen: list[str]) -> str:
    return namen[0] if len(namen) == 1 else f"{', '.join(namen[:-1])} und {namen[-1]}"


def _was(welt: Welt, b: Bewohner) -> str | None:
    if b.taetigkeit == "bauen":
        ort = welt.orte.get(b.ziel) if b.ziel is not None else None
        return f"an {ort.name} gebaut" if ort is not None else None
    return TUN.get(b.taetigkeit)


def _heute(welt: Welt, b: Bewohner) -> list[Erinnerung]:
    beginn = welt.tick // welt.ticks_pro_tag * welt.ticks_pro_tag
    heute = []
    for e in reversed(b.gedaechtnis):
        if e.tick < beginn:
            break
        if e.art == ART:
            heute.append(e)
    return heute


def _mit(welt: Welt, b: Bewohner) -> list[Bewohner]:
    return [x for x in sorted(welt.bewohner.values(), key=lambda x: x.id)
            if x.id != b.id and x.lebendig and x.taetigkeit == b.taetigkeit
            and (b.taetigkeit != "bauen" or x.ziel == b.ziel)
            and math.dist((b.x, b.y), (x.x, x.y)) <= NAH]


def system_miteinander(welt: Welt, zufall: random.Random) -> None:
    """Gemeinsames Tun festhalten (liest nur die Welt)."""
    for b in sorted(welt.bewohner.values(), key=lambda x: x.id):
        if not b.lebendig:
            continue
        was = _was(welt, b)
        if was is None:
            continue
        heute = _heute(welt, b)
        schon = {i for e in heute if e.text.endswith(f" {was}.") for i in e.beteiligte}
        neu = [x for x in _mit(welt, b) if x.id not in schon]
        if neu:
            gedaechtnis.merken(welt, b, Erinnerung(
                tick=welt.tick, art=ART, text=f"Ich habe mit {_namen([x.name for x in neu])} {was}.",
                wichtigkeit=WICHTIGKEIT, beteiligte=tuple(x.id for x in neu)))
        fach = LERNEN.get(b.taetigkeit)
        if fach is None:
            continue
        lehrer = fertigkeiten.lehrer(welt, b, b.taetigkeit)
        if lehrer is None:
            continue
        for wer, text in ((b, f"{lehrer.name} hat mir beim {fach} etwas beigebracht."),
                          (lehrer, f"Ich habe {b.name} beim {fach} etwas beigebracht.")):
            if not any(e.art == ART and e.text == text for e in _heute(welt, wer)):
                gedaechtnis.merken(welt, wer, Erinnerung(
                    tick=welt.tick, art=ART, text=text, wichtigkeit=WICHTIGKEIT_LEHREN,
                    beteiligte=(lehrer.id if wer is b else b.id,)))
