"""Besitz und Austausch (Phase 6.2).

Jeder Bewohner hat eigene Habe (`Bewohner.habe`); das Lager gehört allen – solange niemand etwas
anderes beschließt (Phase 6.3). Ein KI-Bewohner kann im Tagesplan oder bei einem Anlass einen
Austausch vorhaben:

    nehmen    aus dem Lager oder von jemandem („wen“) – auch heimlich
    ablegen   eigene Habe ins Lager
    geben     jemandem etwas geben oder schenken
    tauschen  jemandem etwas anbieten und etwas dafür wollen – der andere entscheidet

Die Welt prüft nur, ob es geht (hingehen, ist es da?), und meldet es. Wer es gesehen hat,
erinnert sich (gedaechtnis.zeugen); heimlich Genommenes sieht nur, wer ganz nah und wach ist.
Ehrlichkeit, Diebstahl und Großzügigkeit kommen von den Bewohnern, nicht aus Regeln.

Ablauf: Der Bewohner geht hin (handeln.py ruft `schritt`), dann geschieht es sofort – nur ein
Tausch braucht die Antwort des anderen (`Tausch`, eine KI-Anfrage „tausch“).
"""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import Any

from eden.gateway.anbieter import Anfrage
from eden.simulation import anblick, bauen, gedaechtnis, kalender, lagerbuch, wege
from eden.simulation.gespraeche import beziehung_text, person
from eden.simulation.modell import Bewohner, Erinnerung, Welt

WAREN = ("nahrung", "holz", "stein", "werkzeug")
WARE_NAME = {"nahrung": "Nahrung", "holz": "Holz", "stein": "Stein", "werkzeug": "Werkzeug"}
ARTEN = ("nehmen", "ablegen", "geben", "tauschen", "verteilen")
SYNONYME = {"schenken": "geben", "geben": "geben", "abgeben": "geben", "stehlen": "nehmen",
            "austeilen": "verteilen", "aufteilen": "verteilen",
            "einlagern": "ablegen", "handeln": "tauschen", "essen": "nahrung", "brennholz": "holz",
            "steine": "stein"}
NAH = 1  # Felder: so nah muss man sein, um etwas zu übergeben
MENGE_MAX = 500.0
TAUSCH_WARTEN_STUNDEN = 3  # so lange wartet ein Angebot ohne Antwort
EINBRUCH_STUNDEN = 1  # so lange braucht man, um in ein verschlossenes Gebäude zu kommen


def _ware(wert: Any) -> str | None:
    w = str(wert or "").strip().lower()
    w = SYNONYME.get(w, w)
    return w if w in WAREN else None


def _menge(wert: Any) -> float:
    try:
        return max(0.0, min(MENGE_MAX, round(float(str(wert).replace(",", ".")), 1)))
    except (TypeError, ValueError):
        return 0.0


def menge_text(ware: str, menge: float) -> str:
    return f"{menge:g} {WARE_NAME.get(ware, ware)}"


def habe_text(b: Bewohner) -> str:
    teile = [menge_text(w, m) for w in WAREN if (m := round(b.habe.get(w, 0.0), 1)) > 0]
    return ", ".join(teile) if teile else "nichts"


def angebot_text() -> str:
    return ("Austausch (\"austausch\", oder null): nehmen (aus dem Lager, oder von \"wen\"; "
            "\"heimlich\": true, wenn es niemand merken soll; mit \"wofuer\" vermerkst du im Lagerbuch, "
            "wofür du es nimmst), ablegen (ins Lager), geben (an \"wen\"), "
            "tauschen (an \"wen\": du gibst \"ware\"/\"menge\" und willst \"will_ware\"/\"will_menge\"), "
            "verteilen (aus deiner Habe je \"menge\" an mehrere: \"wen\": \"alle\" oder Namen – du gehst zu "
            "jedem hin). "
            "Waren: Nahrung, Holz, Stein, Werkzeug. Das Lager gehört allen. Mit \"wo\" nimmst oder legst du statt "
            "im Lager in einer Scheune ab; in eine verschlossene kommst du nur mit \"einbrechen\": true.")


FELD_TEXT = ('"austausch": {"art": "nehmen|ablegen|geben|tauschen", "ware": "nahrung|holz|stein|werkzeug", '
             '"menge": Zahl, "wen": "Name oder null", "wo": "Lager oder Name einer Scheune", '
             '"heimlich": false, "wofuer": "kurz, wofür (nur beim Nehmen) oder null", "einbrechen": false, "will_ware": null, "will_menge": null} oder null')


def pruefen(welt: Welt, b: Bewohner, daten: Any) -> tuple[dict[str, Any] | None, str]:
    """Der Austausch aus einer KI-Antwort – oder (None, Grund), wenn er so nicht geht."""
    if not isinstance(daten, dict) or not daten:
        return None, ""
    roh = str(daten.get("art") or "").strip().lower()
    art = SYNONYME.get(roh, roh)
    if art in ("", "null", "none", "nichts"):
        return None, ""
    heimlich = bool(daten.get("heimlich")) or roh == "stehlen"
    if art not in ARTEN:
        return None, f"„{roh}“ ist kein Austausch, den es hier gibt."
    ware, menge = _ware(daten.get("ware")), _menge(daten.get("menge"))
    if ware is None or menge <= 0:
        return None, "Ich wollte etwas austauschen, wusste aber nicht, was oder wie viel."
    if art == "verteilen":
        from eden.simulation.versammlung import _namen  # spät: versammlung → bauen → …

        an = _namen(welt, daten.get("wen"))
        an = [i for i in (an if an is not None else sorted(welt.bewohner))
              if i != b.id and welt.bewohner[i].lebendig]
        if not an:
            return None, "Ich wollte etwas verteilen, aber an wen?"
        if b.habe.get(ware, 0.0) < menge:
            return None, (f"Ich wollte je {menge_text(ware, menge)} verteilen, habe aber selbst nur "
                          f"{menge_text(ware, round(b.habe.get(ware, 0.0), 1))}.")
        return {"art": "verteilen", "ware": ware, "menge": menge, "wen": an[0], "offen_an": an,
                "verteilt_an": [], "heimlich": False, "stand": "offen"}, ""
    name = str(daten.get("wen") or "").strip().lower()
    wen = next((x.id for x in welt.bewohner.values() if x.id != b.id and x.name.lower() == name), None)
    if name in ("", "null", "none", "lager"):
        wen = None
    elif wen is None:
        return None, f"Ich wollte mit „{daten.get('wen')}“ etwas austauschen, aber die Person gibt es nicht."
    if art in ("geben", "tauschen") and (wen is None or not welt.bewohner[wen].lebendig):
        return None, f"Ich wollte {art}, aber an wen?"
    a: dict[str, Any] = {"art": art, "ware": ware, "menge": menge, "wen": wen,
                         "heimlich": heimlich and art == "nehmen", "stand": "offen"}
    if art == "nehmen" and not heimlich and (wofuer := wofuer_aus(daten.get("wofuer"))):
        a["wofuer"] = wofuer
    wo = str(daten.get("wo") or "").strip().strip("„“\"").lower()
    if art in ("nehmen", "ablegen") and wen is None and wo not in ("", "null", "none", "lager"):
        ort = next((o for o in bauen.gebaeude(welt) if o.name.lower() == wo), None)
        if ort is None or ort.art not in bauen.MIT_VORRAT:
            return None, f"Ich wollte bei „{daten.get('wo')}“ etwas {art}, aber dort gibt es keinen Vorrat."
        if not bauen.ist_fertig(ort):
            return None, f"Ich wollte bei {ort.name} etwas {art}, aber es ist noch nicht fertig."
        a["ort"] = ort.id
        a["einbrechen"] = bool(daten.get("einbrechen")) and art == "nehmen"
    if art == "tauschen":
        will_ware, will_menge = _ware(daten.get("will_ware")), _menge(daten.get("will_menge"))
        if will_ware is None or will_menge <= 0:
            return None, "Ich wollte tauschen, wusste aber nicht, wofür."
        a.update(will_ware=will_ware, will_menge=will_menge)
    return a, ""


WOFUER_MAX = 40
KEIN_WOFUER = {"", "null", "none", "nichts", "-", "kurz, wofür (nur beim nehmen) oder null"}


def wofuer_aus(roh: Any) -> str:
    """Der Vermerk fürs Lagerbuch (Welt „Eden“, Dez. 2026: Arnold nahm offen 30 Holz für sein Haus, im Buch
    stand nur „genommen“ – das Dorf hielt ihn für einen Dieb und misstraute ihm bald einhellig)."""
    text = " ".join(str(roh or "").split()).strip("„“\"' .")
    if text.lower() in KEIN_WOFUER:
        return ""
    return text if len(text) <= WOFUER_MAX else text[:WOFUER_MAX - 1].rstrip() + "…"


def beschreibung(welt: Welt, a: dict[str, Any]) -> str:
    wen = welt.bewohner[a["wen"]].name if a.get("wen") in welt.bewohner else None
    was = menge_text(a["ware"], a["menge"])
    ort = welt.orte[a["ort"]].name if a.get("ort") in welt.orte else "dem Lager"
    if a["art"] == "nehmen":
        return f"{'heimlich ' if a.get('heimlich') else ''}{was} {'von ' + wen if wen else 'aus ' + ort} nehmen"
    if a["art"] == "ablegen":
        return f"{was} in {ort} legen"
    if a["art"] == "geben":
        return f"{wen} {was} geben"
    if a["art"] == "verteilen":
        namen = [welt.bewohner[i].name for i in a.get("offen_an", []) if i in welt.bewohner]
        return f"je {was} verteilen an {', '.join(namen)}"
    return f"mit {wen} tauschen: {was} gegen {menge_text(a['will_ware'], a['will_menge'])}"


# --- Ausführen (aus handeln.py) -----------------------------------------------------------


def _lager(welt: Welt):
    return next((o for o in welt.orte.values() if o.art == "lager"), None)


def _abgelehnt(welt: Welt, b: Bewohner, a: dict[str, Any], grund: str) -> None:
    a["stand"] = "abgelehnt"
    gedaechtnis.merken(welt, b, Erinnerung(tick=welt.tick, art="abgelehnt", text=grund, wichtigkeit=4))


def schritt(welt: Welt, b: Bewohner, a: dict[str, Any], minuten: int, minuten_pro_feld: int) -> bool:
    """Einen Schritt des Austauschs: hingehen oder ausführen. False = nichts zu tun (Zeit frei)."""
    if a.get("stand") not in ("offen", "bereit"):
        return False
    partner = welt.bewohner.get(a["wen"]) if a.get("wen") is not None else None
    lager = welt.orte.get(a["ort"]) if a.get("ort") is not None else _lager(welt)  # oder Scheune
    if partner is None and lager is None:
        _abgelehnt(welt, b, a, "Es gibt kein Lager.")
        return False
    if a["art"] == "verteilen":
        while a["offen_an"] and not welt.bewohner[a["offen_an"][0]].lebendig:
            a["offen_an"].pop(0)
        if not a["offen_an"]:
            a["stand"] = "erledigt"
            return False
        a["wen"] = a["offen_an"][0]
        partner = welt.bewohner[a["wen"]]
    if partner is not None and a["art"] != "nehmen" and not partner.lebendig:
        _abgelehnt(welt, b, a, f"{partner.name} lebt nicht mehr.")
        return False
    ziel = (math.floor(partner.x), math.floor(partner.y)) if partner is not None else (lager.x, lager.y)
    entfernung = wege.schritte_bis(welt.karte, (b.x, b.y), ziel)
    if entfernung > NAH:
        felder = min(entfernung - NAH, minuten // minuten_pro_feld)
        if felder <= 0:
            return False
        b.x, b.y, _ = wege.gehe(welt.karte, b.x, b.y, ziel, felder)
        b.taetigkeit, b.ziel = "unterwegs", (lager.id if partner is None else None)
        return True
    if a["stand"] == "bereit":  # Tausch: beim anderen warten, bis er antwortet (Tausch-System)
        b.taetigkeit, b.ziel = "tauschen", None
        return True
    if partner is None and lager.bau and not bauen.darf_hinein(lager, b):
        if not a.get("einbrechen"):
            _abgelehnt(welt, b, a, f"Ich wollte bei {lager.name} etwas {a['art']}, aber es ist verschlossen.")
            return False
        a.setdefault("einbruch_seit", welt.tick)
        if welt.tick - a["einbruch_seit"] < EINBRUCH_STUNDEN * welt.ticks_pro_tag // 24:
            b.taetigkeit, b.ziel = "einbrechen", lager.id
            return True
    ausfuehren(welt, b, a, partner, lager)
    if a["art"] == "verteilen" and a["stand"] == "erledigt":
        a["verteilt_an"].append(a["offen_an"].pop(0))
        if a["offen_an"]:
            if b.habe.get(a["ware"], 0.0) < 0.1:
                rest = ", ".join(welt.bewohner[i].name for i in a["offen_an"])
                _abgelehnt(welt, b, a, f"Ich wollte noch {rest} {WARE_NAME[a['ware']]} geben, hatte aber nichts mehr.")
            else:
                a["stand"] = "offen"
    return True


def ausfuehren(welt: Welt, b: Bewohner, a: dict[str, Any], partner: Bewohner | None, lager) -> None:
    ware, menge = a["ware"], a["menge"]
    art = a["art"]
    if art == "tauschen":
        if b.habe.get(ware, 0.0) < menge:
            _abgelehnt(welt, b, a, f"Ich wollte {menge_text(ware, menge)} tauschen, hatte aber nicht genug.")
            return
        a["stand"], a["seit"] = "bereit", welt.tick
        b.taetigkeit = "tauschen"
        return
    if art == "nehmen":
        quelle = partner.habe if partner is not None else lager.vorrat
        platz = bauen.aufbewahren_platz(welt, b, ware)
        if platz < 0.1:
            _abgelehnt(welt, b, a, f"Ich wollte {WARE_NAME[ware]} nehmen, konnte aber nicht mehr aufbewahren.")
            return
        menge = bauen.abgerundet(min(menge, quelle.get(ware, 0.0), platz))
        if menge <= 0:
            woher = partner.name if partner is not None else f"in {lager.name}" if lager.bau else "im Lager"
            _abgelehnt(welt, b, a, f"Ich wollte {WARE_NAME[ware]} nehmen, aber {woher} war nichts.")
            return
        quelle[ware] = round(quelle.get(ware, 0.0) - menge, 3)
        b.habe[ware] = round(b.habe.get(ware, 0.0) + menge, 3)
        was = menge_text(ware, menge)
        aus = f"aus {lager.name}." if partner is None and lager.bau else "aus dem Lager."
        if a.get("einbruch_seit") is not None:
            text = f"{b.name} bricht{' heimlich' if a.get('heimlich') else ''} in {lager.name} ein und nimmt {was}."
            welt.melde("einbruch", text, (b.id,), ware=ware, menge=menge, ort=lager.id,
                       heimlich=bool(a.get("heimlich")))
            lager.bau.setdefault("einbrueche", []).append(
                {"tick": welt.tick, "ware": ware, "menge": menge, "bemerkt": []})
        elif a.get("heimlich"):
            text = f"{b.name} nimmt heimlich {was} " + (f"von {partner.name}." if partner else aus)
            welt.melde("heimlich", text, (b.id, partner.id) if partner else (b.id,), ware=ware, menge=menge)
        else:
            if partner is None:
                zweck = f"genommen, Vermerk: „{a['wofuer']}“" if a.get("wofuer") else "genommen"
                lagerbuch.eintragen_wenn_lager(welt, quelle, b, ware, -menge, zweck)
            text = f"{b.name} nimmt {was} " + (f"von {partner.name}." if partner else aus)
            if a.get("wofuer"):
                text = f"{text[:-1]} – „{a['wofuer']}“."
            welt.melde("nehmen", text, (b.id, partner.id) if partner else (b.id,), ware=ware, menge=menge,
                       **({"ort": lager.id} if partner is None and lager.bau else {}),
                       **({"wofuer": a["wofuer"]} if a.get("wofuer") else {}))
    elif art in ("ablegen", "geben", "verteilen"):
        menge = bauen.abgerundet(min(menge, b.habe.get(ware, 0.0)))
        if menge <= 0:
            _abgelehnt(welt, b, a, f"Ich wollte {WARE_NAME[ware]} {'ablegen' if art == 'ablegen' else 'geben'}, "
                                   "hatte aber keine.")
            return
        b.habe[ware] = round(b.habe[ware] - menge, 3)
        ziel = lager.vorrat if art == "ablegen" else partner.habe
        ziel[ware] = round(ziel.get(ware, 0.0) + menge, 3)
        if art == "ablegen":
            lagerbuch.eintragen_wenn_lager(welt, ziel, b, ware, menge, "abgelegt")
            wohin = f"in {lager.name}" if lager.bau else "ins Lager"
            welt.melde("ablegen", f"{b.name} legt {menge_text(ware, menge)} {wohin}.", (b.id,),
                       ware=ware, menge=menge, **({"ort": lager.id} if lager.bau else {}))
        else:
            welt.melde("geben", f"{b.name} gibt {partner.name} {menge_text(ware, menge)}.",
                       (b.id, partner.id), ware=ware, menge=menge)
    a["stand"] = "erledigt"


# --- Tausch: der andere entscheidet ----------------------------------------------------------


def tausch_anfrage(welt: Welt, von: Bewohner, an: Bewohner, a: dict[str, Any], leitsatz: str = "") -> Anfrage:
    z = kalender.zeitpunkt(welt.tick, welt.ticks_pro_tag)
    erinnerungen = gedaechtnis.auswaehlen(welt, an, [von.name], anzahl=6)
    benutzer = (
        f"Es ist {z.stunde} Uhr, Tag {z.tag_im_jahr} im {z.jahreszeit}, Jahr {z.jahr}.\n"
        f"Was du über {von.name} denkst: {beziehung_text(welt, an, von)}\n"
        + (f"Was du an {von.name} siehst: {gesehen}.\n" if (gesehen := anblick.anblick_text(welt, an, von)) else "")
        + f"Deine Habe: {habe_text(an)}.\n"
        f"Woran du dich erinnerst:\n{gedaechtnis.als_text(welt, erinnerungen) or '- (nichts Besonderes)'}\n\n"
        f"{von.name} bietet dir {menge_text(a['ware'], a['menge'])} an und will dafür "
        f"{menge_text(a['will_ware'], a['will_menge'])} von dir.\n"
        'Antworte als JSON: {"annehmen": true oder false, "sagen": "was du sagst, ein Satz"}'
    )
    return Anfrage(zweck="tausch", bewohner=an.id, tick=welt.tick, max_tokens=120,
                   nachrichten=[{"role": "system", "content": person(welt, an, leitsatz)},
                                {"role": "user", "content": benutzer}])


class Tausch:
    """Stellt Tauschangebote dem anderen vor (KI) und führt sie bei Zusage aus."""

    def __init__(self, gateway: Any, ki: dict[str, Any] | None = None) -> None:
        ki = ki or {}
        self.gateway = gateway
        self.warten_s = float(ki.get("warten_s", 5.0))
        self.leitsatz = str(ki.get("leitsatz", ""))
        self.laufend: dict[int, Any] = {}  # anbietender Bewohner → Zukunft

    def system(self, welt: Welt, modell_fuer: Callable[[Bewohner], str | None]) -> None:
        offen = [z for z in self.laufend.values() if not z.done()]
        if offen:
            self.gateway.warten(offen, self.warten_s)
        for bid in sorted(self.laufend):
            zukunft = self.laufend[bid]
            if not zukunft.done():
                continue
            del self.laufend[bid]
            b = welt.bewohner.get(bid)
            a = b.plan.get("austausch") if b is not None else None
            if b is None or not isinstance(a, dict) or a.get("stand") != "bereit":
                continue
            antwort = zukunft.result()
            self._entscheiden(welt, b, a, antwort.daten if antwort.erfolg else None)
        for b in sorted(welt.bewohner.values(), key=lambda x: x.id):
            a = b.plan.get("austausch")
            if not (b.lebendig and isinstance(a, dict) and a.get("stand") == "bereit") or b.id in self.laufend:
                continue
            an = welt.bewohner.get(a["wen"])
            if an is None or not an.lebendig:
                _abgelehnt(welt, b, a, "Mein Tauschpartner war nicht mehr da.")
                continue
            if welt.tick - a.get("seit", welt.tick) >= TAUSCH_WARTEN_STUNDEN * welt.ticks_pro_tag // 24:
                self._entscheiden(welt, b, a, None)  # keine Antwort → kein Tausch
                continue
            modell = modell_fuer(an)
            if modell is None:  # nach Regeln lebende Bewohner tauschen nicht
                self._entscheiden(welt, b, a, None)
                continue
            self.laufend[b.id] = self.gateway.einreichen(tausch_anfrage(welt, b, an, a, self.leitsatz), modell)

    def _entscheiden(self, welt: Welt, b: Bewohner, a: dict[str, Any], daten: dict[str, Any] | None) -> None:
        an = welt.bewohner[a["wen"]]
        ja = isinstance(daten, dict) and str(daten.get("annehmen")).strip().lower() in ("true", "ja", "1", "yes")
        sagen = str(daten.get("sagen") or "").strip()[:200] if isinstance(daten, dict) else ""
        gibt, will = menge_text(a["ware"], a["menge"]), menge_text(a["will_ware"], a["will_menge"])
        nah = math.dist((b.x, b.y), (an.x, an.y)) <= NAH + 1.5
        hat = b.habe.get(a["ware"], 0.0) >= a["menge"] and an.habe.get(a["will_ware"], 0.0) >= a["will_menge"]
        a["stand"] = "erledigt" if ja and nah and hat else "abgelehnt"
        if a["stand"] == "erledigt":
            for von, zu, ware, menge in ((b, an, a["ware"], a["menge"]), (an, b, a["will_ware"], a["will_menge"])):
                von.habe[ware] = round(von.habe.get(ware, 0.0) - menge, 3)
                zu.habe[ware] = round(zu.habe.get(ware, 0.0) + menge, 3)
            text = f"{b.name} und {an.name} tauschen: {gibt} gegen {will}."
        elif ja:
            text = f"{b.name} und {an.name} wollten {gibt} gegen {will} tauschen, aber es ging nicht."
        else:
            text = f"{an.name} lehnt den Tausch von {b.name} ab ({gibt} gegen {will})."
        welt.melde("tausch", text + (f" {an.name}: „{sagen}“" if sagen else ""), (b.id, an.id),
                   angenommen=a["stand"] == "erledigt", ware=a["ware"], menge=a["menge"],
                   will_ware=a["will_ware"], will_menge=a["will_menge"])
