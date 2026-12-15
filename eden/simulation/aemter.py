"""Ämter und Ansehen (Dezember 2026).

Ämter: Eine Versammlung kann ein Amt vergeben („Dorfälteste: Irene“) oder abschaffen – ein Punkt der
Abstimmung wie Regel, Verteilen und Bau (versammlung.py). Was ein Amt bedeutet, macht das Dorf daraus;
die Welt kennt nur eins: Wer ein Erzähler-Amt hat, erzählt abends am Feuer, wenn er da ist (feuer.py).
Gespeichert in welt.aufzeichnungen["aemter"]: {Schlüssel: {"amt", "wer", "seit", "versammlung"}}.

Steinwart (Welt „Eden“, Tag 166): Acht Regeln verlangten für jede Steinentnahme eine Abstimmung, alle zwölf
saßen neun Stunden in Versammlungen. Wer ein Amt „Steinwart“ hat, darf deshalb Stein aus dem Lager ohne
Versammlung freigeben (Feld „freigeben“ im Tagesplan); alle anderen erfahren, dass es den Weg gibt.

Ansehen: Jeder spürt ungefähr, wie das Dorf ihn sieht – Mittel aus Zuneigung und Vertrauen der anderen
(Welt „Eden“, Tag 130: Arnold stand bei fast allen auf −1, wusste es aber nicht).
"""

from __future__ import annotations

import math
import re
from typing import Any

from eden.simulation import gedaechtnis, kalender, lagerbuch
from eden.simulation.modell import Bewohner, Erinnerung, Welt

AEMTER_MAX = 6
AMT_ZEICHEN = 30
ART = "aemter"
NIEMAND = {"", "null", "none", "niemand", "keiner", "keine", "abschaffen"}
STEINWART = "steinw"  # Steinwart, Steinwartin, Steinwärter …
FREIGEBEN_JE_MAX = 10.0
FREIGEBEN_FELD = '"freigeben": {"an": "Namen", "je": Stein je Person} oder null'
# Unter so viel Stein im Lager steht bei Versammlungen über Stein, wie wenig da ist (wie denken.STEIN_KNAPP)
STEIN_HINWEIS_UNTER = 20.0
WARE_NAME = {"nahrung": "Nahrung", "holz": "Holz", "stein": "Stein", "werkzeug": "Werkzeug"}
NACHSCHUB = {"nahrung": "Nahrung sammeln", "holz": "Holz schlagen", "stein": "Stein brechen",
             "werkzeug": "Werkzeug machen"}


def _text(wert: Any, laenge: int) -> str:
    return " ".join(str(wert).split()).strip("„“\"' .")[:laenge] if isinstance(wert, str | int | float) else ""


def _schluessel(amt: str) -> str:
    return " ".join(amt.lower().split())


def aemter(welt: Welt) -> dict[str, dict[str, Any]]:
    return welt.aufzeichnungen.get(ART, {})


def inhaber(welt: Welt, teil: str) -> int | None:
    """Wer ein Amt hat, dessen Name `teil` enthält (z. B. „erzähl“ für Erzähler, Dorferzählerin …)."""
    for a in aemter(welt).values():
        if teil in _schluessel(a["amt"]) and a["wer"] in welt.bewohner and welt.bewohner[a["wer"]].lebendig:
            return a["wer"]
    return None


def amt_aus(welt: Welt, daten: Any) -> dict[str, Any] | None:
    """`"amt": {"amt": "Dorfälteste", "wer": "Irene" | "niemand"}` → {"amt", "wer"} (wer None = abschaffen)."""
    if not isinstance(daten, dict):
        return None
    amt = _text(daten.get("amt"), AMT_ZEICHEN)
    if not amt or amt.lower() in NIEMAND:
        return None
    wer = _text(daten.get("wer"), 40).lower()
    if wer in NIEMAND:
        return {"amt": amt, "wer": None} if _schluessel(amt) in aemter(welt) else None
    person = next((b for b in welt.bewohner.values() if b.lebendig and b.name.lower() == wer), None)
    return {"amt": amt, "wer": person.id} if person is not None else None


def teil_text(welt: Welt, a: dict[str, Any]) -> str:
    if a["wer"] is None:
        return f"das Amt „{a['amt']}“ abschaffen"
    bisher = aemter(welt).get(_schluessel(a["amt"]))
    alt = (f" (bisher: {welt.bewohner[bisher['wer']].name})"
           if bisher and bisher["wer"] != a["wer"] and bisher["wer"] in welt.bewohner else "")
    return f"das Amt „{a['amt']}“ an {welt.bewohner[a['wer']].name} vergeben{alt}"


def vergeben(welt: Welt, a: dict[str, Any], v: dict[str, Any]) -> None:
    """Beschluss ausführen."""
    liste = welt.aufzeichnungen.setdefault(ART, {})
    schluessel = _schluessel(a["amt"])
    teilnehmer = tuple(v.get("teilnehmer", ()))
    if a["wer"] is None:
        if liste.pop(schluessel, None) is not None:
            welt.melde("amt", f"Das Amt „{a['amt']}“ ist abgeschafft.", teilnehmer, amt=a["amt"], versammlung=v.get("id"))
        return
    if schluessel not in liste and len(liste) >= AEMTER_MAX:
        welt.melde("amt", f"Das Amt „{a['amt']}“ ist beschlossen, aber es gibt schon {AEMTER_MAX} Ämter – "
                          "erst muss eins abgeschafft werden.", teilnehmer, amt=a["amt"], versammlung=v.get("id"))
        return
    liste[schluessel] = {"amt": a["amt"], "wer": a["wer"], "seit": welt.tick, "versammlung": v.get("id")}
    name = welt.bewohner[a["wer"]].name
    welt.melde("amt", f"{name} hat jetzt das Amt „{a['amt']}“ (beschlossen auf der Versammlung).",
               (a["wer"], *(i for i in teilnehmer if i != a["wer"])), amt=a["amt"], wer=a["wer"],
               versammlung=v.get("id"))


def text(welt: Welt, b: Bewohner | None = None) -> str:
    """„Ämter im Dorf: Dorfälteste: Irene (seit Tag 140); Erzähler: du (seit Tag 150).“"""
    teile = []
    for a in aemter(welt).values():
        x = welt.bewohner.get(a["wer"])
        if x is None or not x.lebendig:
            continue
        seit = kalender.zeitpunkt(a["seit"], welt.ticks_pro_tag).tag_im_jahr
        teile.append(f"{a['amt']}: {'du' if b is not None and x.id == b.id else x.name} (seit Tag {seit})")
    return ("Ämter im Dorf (von Versammlungen vergeben): " + "; ".join(teile) + ".") if teile else ""


def ansehen(welt: Welt, b: Bewohner) -> float | None:
    """Mittel aus Zuneigung und Vertrauen aller Lebenden, die sich eine Meinung über `b` gebildet haben."""
    werte = [(r["zuneigung"] + r["vertrauen"]) / 2 for x in welt.bewohner.values()
             if x.lebendig and x.id != b.id and (r := x.beziehungen.get(str(b.id)))]
    return sum(werte) / len(werte) if werte else None


STUFEN = ((0.5, "hoch angesehen"), (0.15, "geachtet"), (-0.15, "weder besonders geachtet noch gemieden"),
          (-0.5, "wenig geachtet – einige misstrauen dir"))


def stufe(welt: Welt, b: Bewohner) -> str | None:
    """Das Wort, mit dem `b` sein Ansehen spürt (None = noch keiner hat eine Meinung über ihn)."""
    wert = ansehen(welt, b)
    if wert is None:
        return None
    return next((w for grenze, w in STUFEN if wert >= grenze), "gemieden – die meisten misstrauen dir")


def ansehen_text(welt: Welt, b: Bewohner) -> str:
    wort = stufe(welt, b)
    return f"Du spürst, wie das Dorf dich sieht: {wort}." if wort else ""


def liste(welt: Welt) -> list[dict[str, Any]]:
    """Die Ämter lebender Inhaber, ältestes zuerst (für die Anzeige)."""
    return sorted((a for a in aemter(welt).values()
                   if a["wer"] in welt.bewohner and welt.bewohner[a["wer"]].lebendig),
                  key=lambda a: (a["seit"], a["amt"]))


def von(welt: Welt, b: Bewohner) -> list[str]:
    """Die Ämter, die `b` hat."""
    return [a["amt"] for a in liste(welt) if a["wer"] == b.id]


# --- Lager und Steinwart ---------------------------------------------------------------------


def im_lager(welt: Welt, ware: str) -> float:
    lager = next((o for o in welt.orte.values() if o.art == "lager"), None)
    return lager.vorrat.get(ware, 0.0) if lager is not None else 0.0


def zu_wenig(welt: Welt, ware: str, braucht: float) -> str:
    """„im Lager sind nur 1,3 Stein – erst muss jemand Stein brechen“, wenn weniger da ist als gebraucht."""
    da = im_lager(welt, ware)
    if da >= braucht:
        return ""
    name = WARE_NAME.get(ware, ware)
    menge = f"ist kein {name}" if da < 0.05 else f"sind nur {da:.1f}".replace(".", ",") + f" {name}"
    return f"im Lager {menge} – erst muss jemand {NACHSCHUB.get(ware, name + ' bringen')}"


def stein_hinweis(welt: Welt, text: str) -> str:
    """Für Versammlungen, in deren Anliegen es um Stein geht: wie wenig da ist (sonst "")."""
    if "stein" not in text.lower():
        return ""
    hinweis = zu_wenig(welt, "stein", STEIN_HINWEIS_UNTER)
    return hinweis[0].upper() + hinweis[1:] + "." if hinweis else ""


def steinwart(welt: Welt) -> Bewohner | None:
    wer = inhaber(welt, STEINWART)
    return welt.bewohner[wer] if wer is not None else None


def ist_steinwart(welt: Welt, b: Bewohner) -> bool:
    sw = steinwart(welt)
    return sw is not None and sw.id == b.id


def freigeben_text(welt: Welt, b: Bewohner) -> str:
    sw = steinwart(welt)
    if sw is None:
        return ""
    if sw.id == b.id:
        da = f"{im_lager(welt, 'stein'):.1f}".replace(".", ",")
        return ("Als Steinwart darfst du Stein aus dem Lager freigeben, ohne Versammlung (\"freigeben\"): die "
                f"Genannten bekommen ihn gleich, das Lagerbuch vermerkt es. Im Lager sind jetzt {da} Stein.")
    return f"Stein aus dem Lager gibt {sw.name} als Steinwart frei – dafür braucht es keine Versammlung."


def _namen(welt: Welt, wert: Any) -> list[Bewohner]:
    teile = wert if isinstance(wert, list) else re.split(r",|\bund\b|/", _text(wert, 300))
    namen = {x.name.lower(): x for x in welt.bewohner.values() if x.lebendig}
    gefunden: dict[int, Bewohner] = {}
    for t in teile:
        x = namen.get(_text(t, 40).lower())
        if x is not None:
            gefunden[x.id] = x
    return list(gefunden.values())


def freigeben(welt: Welt, b: Bewohner, daten: Any) -> str:
    """Tagesplan-Feld „freigeben“ gleich ausführen. Liefert, was nicht ging (für die Erinnerung), sonst ""."""
    if not isinstance(daten, dict) or not any(daten.get(k) for k in ("an", "je")):
        return ""
    if not ist_steinwart(welt, b):
        return "Ich wollte Stein aus dem Lager freigeben, aber das darf nur der Steinwart."
    an = _namen(welt, daten.get("an"))
    if not an:
        return "Ich wollte Stein freigeben, wusste aber nicht, an wen."
    try:
        je = min(FREIGEBEN_JE_MAX, float(str(daten.get("je")).replace(",", ".")))
    except (TypeError, ValueError):
        je = 0.0
    if je <= 0:
        return "Ich wollte Stein freigeben, wusste aber nicht, wie viel."
    lager = next((o for o in welt.orte.values() if o.art == "lager"), None)
    da = lager.vorrat.get("stein", 0.0) if lager is not None else 0.0
    echt = math.floor(round(min(je, da / len(an)) * 10, 6)) / 10
    if lager is None or echt <= 0:
        return f"Ich wollte {je:g} Stein freigeben, aber {zu_wenig(welt, 'stein', je * len(an))}."
    for x in an:
        lager.vorrat["stein"] = round(lager.vorrat["stein"] - echt, 3)
        x.habe["stein"] = round(x.habe.get("stein", 0.0) + echt, 3)
        lagerbuch.eintragen(welt, x, "stein", -echt, f"freigegeben vom Steinwart {b.name}")
        if x.id != b.id:
            gedaechtnis.merken(welt, x, Erinnerung(
                tick=welt.tick, art="geschenk", text=f"{b.name} hat mir als Steinwart {echt:g} Stein aus dem "
                                                     "Lager freigegeben.", wichtigkeit=4, beteiligte=(b.id,)))
    namen = ", ".join(x.name for x in an)
    welt.melde("amt", f"{b.name} gibt als Steinwart je {echt:g} Stein aus dem Lager frei an {namen}"
                      + (f" (gewollt waren {je:g}, mehr war nicht da)" if echt < je else "") + ".",
               (b.id, *(x.id for x in an if x.id != b.id)), amt="freigabe", ware="stein", je=echt)
    return ""
