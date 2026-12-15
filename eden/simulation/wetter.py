"""Lokales Wetter aus Weltstart und Kalender. Kein Verbrauch des Simulationszufalls."""

import math
from functools import lru_cache
from random import Random

from eden.simulation import kalender
from eden.simulation.modell import Welt


@lru_cache(maxsize=512)
def _luft(start: int, block: int) -> tuple[float, float, float]:
    rng = Random(f"wetter:{start}:{block}")
    return rng.random(), rng.uniform(-5, 5), rng.random()


def aktuell(welt: Welt) -> dict:
    zeit = kalender.zeitpunkt(welt.tick, welt.ticks_pro_tag)
    tag = welt.tick // welt.ticks_pro_tag
    stunde = zeit.stunde
    # Luftmassen halten etwa 12 Stunden, Schauer ziehen in Vierstundenfenstern durch.
    feuchte, delta, wind = _luft(welt.startwert, tag * 2 + stunde // 12)
    schauer = _luft(welt.startwert + 1, tag * 6 + stunde // 4)[0]
    sommer = math.cos(math.tau * (zeit.tag_im_jahr - 140) / kalender.TAGE_PRO_JAHR)
    grad = 10 + 13 * sommer + delta + 4 * math.cos(math.tau * (stunde - 15) / 24)
    nass = 0.65 * feuchte + 0.35 * schauer
    if "duerre" in welt.lage:
        art = "Dürre"
        grad += 6
    elif welt.aufzeichnungen.get("regen_bis", 0) > welt.tick or nass > 0.68 + sommer * 0.04:
        art = "Schnee" if grad < 1.5 else "Regen"
    elif stunde < 10 and wind < 0.35 and feuchte > 0.42:
        art = "Nebel"
    elif nass > 0.49:
        art = "Bewölkt"
    else:
        art = "Klar"
    return {"art": art, "grad": round(grad), "wind": round(wind, 2),
            "tageslicht": round(13 + 3 * sommer, 1)}

