"""Entdeckungen beim Umherstreifen (Dezember 2026).

Bis dahin fand man beim Umherstreifen nichts – es war nur ein Weg, den Tag herumzubringen. Jetzt stößt,
wer umherstreift, manchmal auf etwas: eine Höhle, eine Quelle, fremde Spuren, eine Ruine … Die Welt
gibt nur den Fund vor, keine Wirkung; was er bedeutet, machen die Bewohner daraus. Manche Funde gibt es
erst, wenn ein anderer schon gemacht ist („tiefer in der Höhle“).

- Je Stunde Umherstreifen CHANCE_JE_STUNDE, höchstens JE_TAG Funde im ganzen Dorf am Tag; jeder Fund nur
  einmal je Welt. Eigener Zufall je Bewohner und Tick (stört den Zufall der Welt nicht).
- Der Finder erinnert sich (Ereignis „entdeckung“, kann darauf reagieren: anlaesse.py); ab dem nächsten
  Tag hat es sich herumgesprochen (Tagesplan aller: text()).
Gespeichert in welt.aufzeichnungen["entdeckungen"].
"""

from __future__ import annotations

import random
from typing import Any

from eden.simulation.modell import Welt

CHANCE_JE_STUNDE = 0.08
JE_TAG = 1
ZEIGEN = 8  # so viele Funde stehen höchstens im Tagesplan
ART = "entdeckungen"

# name, kurz (für den Tagesplan), text (was der Finder sieht), nach (Fund, der vorher gemacht sein muss)
FUNDE: tuple[dict[str, str], ...] = (
    {"name": "Höhle im Fels", "kurz": "eine Höhle mit verrußter Decke",
     "text": "einen niedrigen Höhleneingang im Fels. Drinnen ist die Decke schwarz verrußt, als hätte hier "
             "vor langer Zeit jemand Feuer gemacht."},
    {"name": "Wandbilder in der Höhle", "nach": "Höhle im Fels", "kurz": "Malereien von Tieren und Menschen",
     "text": "tief in der Höhle Malereien an der Wand: Hirsche, ein großer Vogel und Menschen, die um einen "
             "Kreis tanzen. Niemand im Dorf hat sie je gemalt."},
    {"name": "Warme Quelle", "kurz": "eine dampfende Quelle",
     "text": "eine Quelle, deren Wasser warm ist und leicht dampft. Ringsum wachsen Moose, die es sonst nirgends gibt."},
    {"name": "Alter Grenzstein", "kurz": "ein Stein mit eingeritzten Zeichen",
     "text": "einen mannshohen Stein mit eingeritzten Zeichen, halb im Boden versunken. Die Zeichen kann "
             "niemand lesen."},
    {"name": "Fremde Fußspuren", "kurz": "Spuren von Schuhen, die niemand im Dorf trägt",
     "text": "Fußspuren im weichen Boden – von Schuhen mit einem Muster, das niemand im Dorf trägt. Sie führen "
             "vom Fluss weg und verlieren sich im Wald."},
    {"name": "Verlassene Feuerstelle", "nach": "Fremde Fußspuren", "kurz": "frische Asche, ein Knochenmesser",
     "text": "eine Feuerstelle mit noch warmer Asche und ein vergessenes Messer aus Knochen. Wer war hier?"},
    {"name": "Ruine am Hang", "kurz": "Mauerreste eines alten Hauses",
     "text": "Mauerreste eines Hauses, überwachsen von Efeu, älter als das Dorf. In einer Ecke liegt eine "
             "zerbrochene Tonschale."},
    {"name": "Der hohle Baum", "kurz": "ein riesiger hohler Baum",
     "text": "einen uralten Baum, so dick, dass drei Menschen ihn nicht umfassen. Innen ist er hohl, und "
             "jemand hat Kieselsteine hineingelegt, kreisförmig."},
    {"name": "Bienenvolk", "kurz": "wilde Bienen in einem Felsspalt",
     "text": "ein wildes Bienenvolk in einem Felsspalt. Es summt laut, und es riecht süß nach Honig."},
    {"name": "Aussichtsfelsen", "kurz": "ein Felsen mit Blick übers Land",
     "text": "einen Felsen, von dem man weit übers Land sieht – bis zu Hügeln am Horizont, die man vom Dorf "
             "aus nie sieht. Dort steigt dünner Rauch auf."},
    {"name": "Rauch am Horizont", "nach": "Aussichtsfelsen", "kurz": "Rauch hinter den Hügeln, mehrere Tage",
     "text": "wieder den Rauch hinter den fernen Hügeln – diesmal an mehreren Stellen. Lebt dort jemand?"},
    {"name": "Fuchsbau", "kurz": "ein Fuchsbau mit Jungen",
     "text": "einen Fuchsbau unter einer Wurzel. Drei junge Füchse spielen davor und verschwinden blitzschnell."},
    {"name": "Kräuterwiese", "kurz": "eine Wiese voller Heilkräuter",
     "text": "eine versteckte Wiese voller Kräuter – Kamille, Schafgarbe und eine blaue Blume, die du nicht kennst."},
    {"name": "Versunkenes Boot", "kurz": "ein altes Boot im Schilf",
     "text": "ein halb versunkenes Holzboot im Schilf am Fluss, mit einem geschnitzten Vogelkopf am Bug."},
    {"name": "Steinkreis", "kurz": "ein Kreis aus aufgestellten Steinen",
     "text": "einen Kreis aus zwölf aufgestellten Steinen auf einer Lichtung. In der Mitte wächst kein Gras."},
    {"name": "Grab unter der Linde", "nach": "Steinkreis", "kurz": "ein altes Grab mit Beigaben",
     "text": "unter einer Linde nahe dem Steinkreis einen flachen Grabhügel. Zwischen den Wurzeln schimmert "
             "eine grüne Glasperle."},
    {"name": "Wasserfall", "kurz": "ein kleiner Wasserfall mit Höhle dahinter",
     "text": "einen kleinen Wasserfall – und dahinter eine Nische, in der es trocken ist und still."},
    {"name": "Hirschgeweih", "kurz": "ein riesiges abgeworfenes Geweih",
     "text": "ein abgeworfenes Hirschgeweih, so groß, wie es im Dorf noch niemand gesehen hat."},
    {"name": "Leuchtende Pilze", "kurz": "Pilze, die im Dunkeln schimmern",
     "text": "in einer feuchten Senke Pilze, die in der Dämmerung schwach grünlich leuchten."},
    {"name": "Eingeritzter Name", "kurz": "ein Name in einer Buche",
     "text": "in der Rinde einer Buche einen eingeritzten Namen: „Wendelin“. Im Dorf heißt niemand so."},
    {"name": "Bärenspuren", "kurz": "Kratzspuren eines Bären an einem Baum",
     "text": "tiefe Kratzspuren an einem Baum, höher als ein Mann reicht, und Haarbüschel in der Rinde."},
    {"name": "Sumpfwiese mit Irrlichtern", "kurz": "Lichter über dem Sumpf in der Dämmerung",
     "text": "eine sumpfige Wiese, über der in der Dämmerung kleine Lichter tanzen und wieder verlöschen."},
    {"name": "Silbriger Stein", "kurz": "ein schwerer, silbrig glänzender Stein",
     "text": "im Bachbett einen faustgroßen Stein, schwerer als er aussieht, der silbrig glänzt, wenn man "
             "ihn dreht."},
    {"name": "Alter Pfad", "kurz": "ein gepflasterter Pfad im Wald",
     "text": "unter Laub einen Pfad aus flachen Steinen, sorgfältig gelegt. Er führt in Richtung der Hügel."},
)


def funde(welt: Welt) -> list[dict[str, Any]]:
    return welt.aufzeichnungen.get(ART, [])


def offen(welt: Welt) -> list[dict[str, str]]:
    """Funde, die man jetzt machen kann: noch nicht gemacht, Voraussetzung erfüllt."""
    gemacht = {f["name"] for f in funde(welt)}
    return [f for f in FUNDE if f["name"] not in gemacht and (not f.get("nach") or f["nach"] in gemacht)]


def system_entdecken(welt: Welt, zufall: Any = None) -> None:
    tag = welt.tick // welt.ticks_pro_tag
    if sum(1 for f in funde(welt) if f["tick"] // welt.ticks_pro_tag == tag) >= JE_TAG:
        return
    for b in sorted(welt.bewohner.values(), key=lambda x: x.id):
        if not b.lebendig or b.taetigkeit != "umherstreifen":
            continue
        eigen = random.Random(f"entdecken:{welt.startwert}:{b.id}:{welt.tick}")
        moeglich = offen(welt)
        if not moeglich or eigen.random() >= CHANCE_JE_STUNDE:
            continue
        fund = eigen.choice(moeglich)
        welt.aufzeichnungen.setdefault(ART, []).append(
            {"tick": welt.tick, "von": b.id, "name": fund["name"], "kurz": fund["kurz"],
             "x": round(b.x, 1), "y": round(b.y, 1)})
        welt.melde("entdeckung", f"{b.name} entdeckt beim Umherstreifen {fund['text']}", (b.id,),
                   fund=fund["name"], x=round(b.x, 1), y=round(b.y, 1))
        return


def text(welt: Welt) -> str:
    """Was sich herumgesprochen hat (Funde vor heute) – für den Tagesplan."""
    heute = welt.tick // welt.ticks_pro_tag * welt.ticks_pro_tag
    alt = [f for f in funde(welt) if f["tick"] < heute][-ZEIGEN:]
    if not alt:
        return ""
    namen = {b.id: b.name for b in welt.bewohner.values()}
    return ("Im Umland entdeckt (hat sich herumgesprochen): "
            + "; ".join(f"{f['name']} – {f['kurz']} (gefunden von {namen.get(f['von'], '?')})" for f in alt) + ".")
