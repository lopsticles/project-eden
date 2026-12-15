"""Was man anderen ansieht (nach der Testwoche, Dezember 2026).

In der Testwoche verhungerten 13 Bewohner, während andere Nahrung bei sich trugen – und keiner
wusste vom anderen: Die Prompts zeigten nur den eigenen Zustand und das Lager. Im Dorf sieht man
aber, wer hungrig, krank oder erschöpft ist, und aus der Nähe auch, ob jemand Essen bei sich hat.

Die Welt beschreibt nur, was zu sehen ist – ohne Wertung und ohne Aufforderung; was jemand daraus
macht, bleibt ihm überlassen (offenes Experiment).

- `zustand_text`: die Not, die man sieht (Sichtweite wie bei Zeugen).
- `habe_text`: grob, ob jemand Nahrung, Holz oder Stein bei sich hat – nur aus der Nähe, nie die
  genaue Menge.
- `system_anblick`: Wer wach ist, merkt sich, was er bei anderen in der Nähe sieht – je Person
  nur, wenn es neu ist (dasselbe frühestens nach MERKEN_NACH_TAGEN wieder).
- `nahe_text`: wer gerade in der Nähe ist und wie er aussieht (für den Tagesplan).
"""

from __future__ import annotations

import math
import random

from eden.simulation import gedaechtnis
from eden.simulation.modell import Bewohner, Erinnerung, Welt

SICHTWEITE = gedaechtnis.SICHTWEITE  # Not sieht man so weit wie eine Entnahme am Lager
NAH = gedaechtnis.SICHTWEITE_HEIMLICH  # was jemand bei sich trägt, sieht man nur aus der Nähe
# Ware → (ab „etwas“, ab „viel“). Nahrung: 20 Portionen reichen einem gut drei Wochen; Holz und
# Stein: 50 ist mehr, als eine Hütte braucht (40 Holz) – darüber trägt man einen Vorrat bei sich.
SICHTBARE_HABE = {"nahrung": (1.0, 20.0), "holz": (1.0, 50.0), "stein": (1.0, 50.0)}
WARE_NAME = {"nahrung": "Nahrung", "holz": "Holz", "stein": "Stein"}
MERKEN_NACH_TAGEN = 3  # denselben Anblick derselben Person frühestens dann wieder merken
ART = "anblick"


def friert(welt: Welt, b: Bewohner) -> bool:
    """Schläft im Winter ohne Brennholz am Lagerfeuer (wie arbeit.system_wirtschaftsjahr/beduerfnisse)."""
    from eden.simulation import arbeit  # spät: arbeit hängt an vielem

    if b.taetigkeit != "schlafen" or not arbeit.ist_kalt(welt):
        return False
    ort = welt.orte.get(b.ziel) if b.ziel is not None else None
    return ort is None or ort.art == "schlafplatz"


def zustand_text(welt: Welt, b: Bewohner) -> str:
    """Die sichtbare Not, z. B. „sieht ausgehungert aus, ist krank“ – leer, wenn nichts auffällt.
    Schwellen wie die Meldungen in beduerfnisse.SCHWELLEN."""
    w = b.beduerfnisse
    teile = ["friert"] if friert(welt, b) else []
    if w["saettigung"] < 1:
        teile.append("sieht ausgehungert aus")
    elif w["saettigung"] < 25:
        teile.append("sieht hungrig aus")
    if w["durst"] < 1:
        teile.append("verdurstet beinahe")
    elif w["durst"] < 25:
        teile.append("ist durstig")
    if w["gesundheit"] < 20:
        teile.append("ist schwer krank")
    elif b.krankheit > 0:
        teile.append("ist krank")
    elif w["gesundheit"] < 50:
        teile.append("ist geschwächt")
    if w["energie"] < 10 and b.taetigkeit != "schlafen":
        teile.append("ist völlig erschöpft")
    return ", ".join(teile)


def habe_text(b: Bewohner, nur_viel: bool = False) -> str:
    """„hat viel Nahrung und etwas Holz bei sich“ – leer, wenn nichts zu sehen ist."""
    teile = []
    for ware, (etwas, viel) in SICHTBARE_HABE.items():
        menge = b.habe.get(ware, 0.0)
        if menge >= viel:
            teile.append(f"viel {WARE_NAME[ware]}")
        elif menge >= etwas and not nur_viel:
            teile.append(f"etwas {WARE_NAME[ware]}")
    if not teile:
        return ""
    liste = teile[0] if len(teile) == 1 else f"{', '.join(teile[:-1])} und {teile[-1]}"
    return f"hat {liste} bei sich"


def _abstand(a: Bewohner, b: Bewohner) -> float:
    return math.dist((a.x, a.y), (b.x, b.y))


def anblick_text(welt: Welt, beobachter: Bewohner, anderer: Bewohner, nur_auffaelliges: bool = False) -> str:
    """Was `beobachter` an `anderem` sieht – je nach Abstand. Mit `nur_auffaelliges` ohne
    „etwas …“ (das tragen viele; zum Merken zählt nur, was auffällt)."""
    abstand = _abstand(beobachter, anderer)
    teile = [zustand_text(welt, anderer)] if abstand <= SICHTWEITE else []
    if abstand <= NAH:
        teile.append(habe_text(anderer, nur_viel=nur_auffaelliges))
    return ", ".join(t for t in teile if t)


def nahe(welt: Welt, b: Bewohner) -> list[Bewohner]:
    """Andere Lebende in Sichtweite, die nächsten zuerst."""
    return sorted((x for x in welt.bewohner.values()
                   if x.lebendig and x.id != b.id and _abstand(b, x) <= SICHTWEITE),
                  key=lambda x: (_abstand(b, x), x.id))


def nahe_text(welt: Welt, b: Bewohner) -> str:
    """Für den Tagesplan: „Hedwig (hackt Holz, sieht hungrig aus), Otto (schläft)“ – leer, wenn
    niemand in der Nähe ist."""
    from eden.simulation.tagesgeschehen import jetzt_text  # spät: Kreisimport vermeiden

    teile = []
    for x in nahe(welt, b):
        gesehen = ", ".join(t for t in (jetzt_text(b, x), anblick_text(welt, b, x)) if t)
        teile.append(f"{x.name} ({gesehen})" if gesehen else x.name)
    return "; ".join(teile)


def _schon_gemerkt(welt: Welt, b: Bewohner, anderer: Bewohner, text: str) -> bool:
    seit = welt.tick - MERKEN_NACH_TAGEN * welt.ticks_pro_tag
    return any(e.art == ART and e.tick > seit and e.text == text and anderer.id in e.beteiligte
               for e in reversed(b.gedaechtnis))


def system_anblick(welt: Welt, zufall: random.Random) -> None:
    """Wache Bewohner merken sich, was ihnen an anderen in der Nähe auffällt (liest nur die Welt)."""
    for b in sorted(welt.bewohner.values(), key=lambda x: x.id):
        if not b.lebendig or b.taetigkeit == "schlafen":
            continue
        for x in nahe(welt, b):
            gesehen = anblick_text(welt, b, x, nur_auffaelliges=True)
            if not gesehen:
                continue
            text = f"Ich sah: {x.name} {gesehen}."
            if _schon_gemerkt(welt, b, x, text):
                continue
            schwer = any(w in gesehen for w in ("ausgehungert", "verdurstet", "schwer krank", "friert"))
            gedaechtnis.merken(welt, b, Erinnerung(tick=welt.tick, art=ART, text=text,
                                                   wichtigkeit=6 if schwer else 4, beteiligte=(x.id,)))
