"""Was man über den Tag mitbekommt (nach der Testwoche, Dezember 2026).

Bis dahin erfuhr ein Bewohner kaum, was andere den Tag über taten, was er selbst geschafft hatte
oder warum ein verabredetes Treffen nicht zustande kam. Jetzt beobachtet die Welt für jeden
KI-Bewohner mit einem Tagesplan (gespeichert im Plan, er gilt nur heute):

- wen er wobei gesehen hat (wach, in Sichtweite; Stunden je Tätigkeit),
- was er selbst geschafft hat (Ertrag, Bauen),
- ob er die Person, die er treffen wollte, gefunden hat und was sie gerade tat.

Vor dem Abend-Rückblick wird daraus das Tagesgeschehen (`bilanz`): wenige Erinnerungen, aus denen
die KI wie aus allem anderen wählt, was sie behält. Bewertet wird nichts.
"""

from __future__ import annotations

import math
import random

from eden.simulation import gedaechtnis
from eden.simulation.modell import Bewohner, Erinnerung, Welt

SICHTWEITE = gedaechtnis.SICHTWEITE
TREFFEN_NAH = 3.0  # so nah muss man sein, um zu sehen, was die gesuchte Person gerade tut
ART = "tag"
# Tätigkeit → (Gegenwart für „Gerade in deiner Nähe“, Tätigkeit für „Heute sah ich …“)
TAETIGKEIT = {
    "säen": ("bestellt das Feld", "beim Säen"),
    "ernten": ("erntet", "beim Ernten"),
    "holzen": ("hackt Holz", "beim Holzhacken"),
    "sammeln": ("sammelt im Wald", "beim Sammeln"),
    "steine": ("bricht Steine", "beim Steinebrechen"),
    "werkzeug": ("macht Werkzeug", "beim Werkzeugmachen"),
    "bauen": ("baut", "beim Bauen"),
    "essen": ("isst", "beim Essen"),
    "trinken": ("trinkt", "beim Trinken"),
    "schlafen": ("schläft", "beim Schlafen"),
    "ruhen": ("ruht", "beim Ausruhen"),
    "reden": ("redet mit jemandem", "im Gespräch"),
    "unterwegs": ("ist unterwegs", "unterwegs"),
    "umherstreifen": ("streift umher", "beim Umherstreifen"),
    "besuchen": ("sucht jemanden", "auf der Suche nach jemandem"),
    "verweilen": ("hält sich hier auf", "beim Verweilen"),
    "tauschen": ("will tauschen", "beim Tauschen"),
    "versammlung": ("ist bei der Versammlung", "bei der Versammlung"),
    "frei": ("tut gerade nichts Bestimmtes", "ohne Arbeit"),
    "musizieren": ("singt", "beim Singen"),
    "tanzen": ("tanzt", "beim Tanzen"),
    "spielen": ("spielt", "beim Spielen"),
    "am_feuer": ("sitzt am Lagerfeuer", "am Lagerfeuer"),
    "feiern": ("feiert am Lagerfeuer", "beim Fest"),
    "handwerk": ("schnitzt und bastelt", "beim Handwerk"),
    "ohne_material": ("steht an der Werkstatt, es fehlt Material", "an der Werkstatt ohne Material"),
    "ausgesperrt": ("steht vor einer Werkstatt, in die er nicht darf", "vor einer verschlossenen Werkstatt"),
    "einbrechen": ("macht sich heimlich an einer Scheune zu schaffen", "heimlich an einer Scheune"),
}


def sichtbar(beobachter: Bewohner, x: Bewohner) -> str:
    """Was der Beobachter von x' Tätigkeit sieht: Heimliches nur aus der Nähe (wie gedaechtnis.zeugen)."""
    if x.taetigkeit == "einbrechen" and \
            math.dist((beobachter.x, beobachter.y), (x.x, x.y)) > gedaechtnis.SICHTWEITE_HEIMLICH:
        return "verweilen"
    return x.taetigkeit


def jetzt_text(beobachter: Bewohner, x: Bewohner) -> str:
    t = sichtbar(beobachter, x)
    return TAETIGKEIT.get(t, (t, ""))[0]


def _plan(welt: Welt, b: Bewohner) -> dict | None:
    """Der Plan von heute (nur KI-Bewohner haben einen) – sonst None."""
    return b.plan if b.plan.get("tag") == welt.tick // welt.ticks_pro_tag else None


def leisten(welt: Welt, b: Bewohner, was: str, menge: float, wohin: str) -> None:
    """Eigene Leistung festhalten, z. B. ("Holz gehackt", 3.0, "ins Lager")."""
    plan = _plan(welt, b)
    if plan is None or menge <= 0:
        return
    schluessel = f"{was}|{wohin}"
    geleistet = plan.setdefault("geleistet", {})
    geleistet[schluessel] = round(geleistet.get(schluessel, 0.0) + menge, 3)


def system_tagesgeschehen(welt: Welt, zufall: random.Random) -> None:
    """Je Stunde: wer wen wobei sieht, und wie es um ein geplantes Treffen steht (liest nur die Welt)."""
    for b in sorted(welt.bewohner.values(), key=lambda x: x.id):
        plan = _plan(welt, b)
        if plan is None or not b.lebendig or b.taetigkeit == "schlafen":
            continue
        plan["wach"] = plan.get("wach", 0) + 1
        gesehen = plan.setdefault("gesehen", {})
        for x in sorted(welt.bewohner.values(), key=lambda x: x.id):
            if x.id == b.id or not x.lebendig or math.dist((b.x, b.y), (x.x, x.y)) > SICHTWEITE:
                continue
            je = gesehen.setdefault(str(x.id), {})
            t = sichtbar(b, x)
            je[t] = je.get(t, 0) + 1
        ziel = welt.bewohner.get(plan.get("treffen")) if plan.get("treffen") is not None else None
        if ziel is not None and not plan.get("getroffen"):
            if b.taetigkeit == "besuchen":
                plan["treffen_gesucht"] = True
            if ziel.lebendig and math.dist((b.x, b.y), (ziel.x, ziel.y)) <= TREFFEN_NAH:
                plan["treffen_sah"] = sichtbar(b, ziel)


def gesehen_text(welt: Welt, plan: dict) -> str:
    """„Berta 14 Std. (13 ohne Arbeit, 1 unterwegs)“ – je Person, wie lange man sie gesehen hat und
    wobei. Nur die Stunden, in denen sie in Sichtweite war: was sie sonst tat, weiß man nicht."""
    teile = []
    for i, je in sorted(plan.get("gesehen", {}).items(), key=lambda kv: -sum(kv[1].values())):
        x = welt.bewohner.get(int(i))
        wach = {t: n for t, n in je.items() if t != "schlafen"}
        if x is None or not wach:
            continue
        taten = [f"{n} {TAETIGKEIT.get(t, ('', t))[1]}" for t, n in sorted(wach.items(), key=lambda kv: -kv[1])]
        if len(taten) > 3:
            taten = [*taten[:3], f"{sum(sorted(wach.values(), reverse=True)[3:])} anderes"]
        teile.append(f"{x.name} {sum(wach.values())} Std. ({', '.join(taten)})")
    return "; ".join(teile)


def geleistet_text(plan: dict) -> str:
    teile = []
    for schluessel, menge in plan.get("geleistet", {}).items():
        was, wohin = schluessel.split("|", 1)
        if was.startswith("Stunden "):
            teile.append(f"{menge:.0f} {was}" if menge >= 1.5 else f"1 Stunde {was[8:]}")
        elif menge >= 0.5:
            teile.append(f"{menge:.0f} {was}" + (f" ({wohin})" if wohin else ""))
    return ", ".join(teile)


def treffen_text(welt: Welt, b: Bewohner, plan: dict) -> str:
    ziel = welt.bewohner.get(plan.get("treffen")) if plan.get("treffen") is not None else None
    if ziel is None or plan.get("getroffen"):
        return ""
    ihn = "sie" if ziel.geschlecht == "w" else "ihn"
    er = "sie" if ziel.geschlecht == "w" else "er"
    if not ziel.lebendig:
        return f"Ich wollte {ziel.name} treffen, aber {er} lebt nicht mehr."
    if plan.get("treffen_sah"):
        tat = TAETIGKEIT.get(plan["treffen_sah"], ("", plan["treffen_sah"]))[1]
        return (f"Ich wollte mit {ziel.name} reden. Ich habe {ihn} gefunden, {er} war {tat} – "
                "zu einem Gespräch kam es nicht.")
    if plan.get("treffen_gesucht"):
        return f"Ich wollte mit {ziel.name} reden, habe {ihn} aber nicht erreicht."
    return f"Ich wollte mit {ziel.name} reden, bin aber nicht dazu gekommen, {ihn} aufzusuchen."


def bilanz(welt: Welt, b: Bewohner) -> None:
    """Das Tagesgeschehen als Erinnerungen – vor dem Rückblick, damit die KI daraus wählen kann."""
    plan = _plan(welt, b)
    if plan is None or plan.get("bilanz"):
        return
    plan["bilanz"] = True
    gesehen = (f"Wen ich heute wie lange sah (ich war {plan.get('wach', 0)} Std. wach; was jemand tat, "
               f"während ich ihn nicht sah, weiß ich nicht): {t}." if (t := gesehen_text(welt, plan)) else "")
    for text, wichtig in ((gesehen, 3),
                          (f"Heute habe ich geschafft: {t}." if (t := geleistet_text(plan)) else "", 4),
                          (treffen_text(welt, b, plan), 5)):
        if text:
            gedaechtnis.merken(welt, b, Erinnerung(tick=welt.tick, art=ART, text=text, wichtigkeit=wichtig))
