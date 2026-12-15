"""Anlässe (Phase 6.1): Ein KI-Bewohner kann tagsüber auf etwas reagieren, das gerade passiert.

Wer betroffen ist, wer dabei war (in Sichtweite) – und bei Ereignissen, die das ganze Dorf
angehen, alle – wird kurz gefragt, ob er jetzt etwas anderes tun will. Die Antwort kann den Rest
des Tagesplans ersetzen („tun“, „wo“, „wen“, „bis“) oder ihn lassen („tun“: null).

Ablauf wie bei Gesprächen: Die Anfrage geht im nächsten Tick hinaus, die Welt wartet je Stunde
höchstens `warten_s` auf sie. Je Bewohner und Tag höchstens `anlaesse_pro_tag` Anlässe.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Callable
from typing import Any

from eden.gateway.anbieter import Anfrage
from eden.simulation import austausch, bauen, gedaechtnis, handlungen, kalender, versammlung
from eden.simulation.gespraeche import meinungen_text, person
from eden.simulation.modell import Bewohner, Ereignis, Erinnerung, Welt

ARTEN = {"unfall", "tod", "krankheit", "vorrat", "eingriff", "lage",  # was einen Anlass gibt
         "nehmen", "geben", "tausch", "heimlich", "versammlung", "regel", "einbruch", "geschenk", "entdeckung"}
VON_ANDEREN = {"nehmen", "geben", "tausch", "heimlich", "geschenk"}  # der Handelnde selbst bekommt keinen Anlass
DORFWEIT = {"tod", "vorrat", "eingriff", "lage", "versammlung", "regel"}  # davon erfahren alle sofort
SICHTWEITE = gedaechtnis.SICHTWEITE


def _betroffen(welt: Welt, ereignis: Ereignis) -> list[int]:
    if ereignis.art in DORFWEIT:
        return [b.id for b in sorted(welt.bewohner.values(), key=lambda x: x.id) if b.lebendig]
    zeugen = [b.id for b in gedaechtnis.zeugen(welt, ereignis)]
    if ereignis.art in ("heimlich", "einbruch"):
        return zeugen  # wer es nicht sah, weiß nichts
    if ereignis.art == "krankheit":  # sieht man nicht im Augenblick – aber wer in der Nähe ist, merkt es
        nah = [welt.bewohner[i] for i in ereignis.beteiligte if i in welt.bewohner]
        zeugen = [b.id for b in welt.bewohner.values() if b.lebendig and b.id not in ereignis.beteiligte
                  and any(math.dist((b.x, b.y), (x.x, x.y)) <= SICHTWEITE for x in nah)]
    beteiligte = list(ereignis.beteiligte[1:] if ereignis.art in VON_ANDEREN else ereignis.beteiligte)
    return sorted({i for i in beteiligte if i in welt.bewohner and welt.bewohner[i].lebendig} | set(zeugen))


def anlass_anfrage(welt: Welt, b: Bewohner, ereignis: Ereignis, leitsatz: str = "") -> Anfrage:
    z = kalender.zeitpunkt(welt.tick, welt.ticks_pro_tag)
    w = b.beduerfnisse
    plan = b.plan if b.plan.get("tag") == welt.tick // welt.ticks_pro_tag else {}
    vorhaben = plan.get("vorhaben") or plan.get("tun") or ""
    erinnerungen = gedaechtnis.auswaehlen(welt, b, [ereignis.text], anzahl=6)
    benutzer = (
        f"Es ist {z.stunde} Uhr, Tag {z.tag_im_jahr} im {z.jahreszeit}, Jahr {z.jahr}.\n\n"
        f"Gerade eben: {ereignis.text}\n\n"
        f"Dein Zustand (0 schlecht – 100 gut): Sättigung {w['saettigung']:.0f}, Durst {w['durst']:.0f}, "
        f"Energie {w['energie']:.0f}, Gesundheit {w['gesundheit']:.0f}"
        + (", du bist krank." if b.krankheit > 0 else ".") + "\n"
        f"Deine Habe: {austausch.habe_text(b)}. {bauen.aufbewahren_text(welt, b)}\n"
        + (f"Was du heute vorhattest: {vorhaben}\n" if vorhaben else "")
        + (f"Dein Ziel: {b.plan['ziel']}\n" if b.plan.get("ziel") else "")
        + (f"Wie du zu den anderen stehst:\n{m}\n" if (m := meinungen_text(welt, b, notiz=False)) else "")
        + f"Woran du dich erinnerst:\n{gedaechtnis.als_text(welt, erinnerungen) or '- (nichts Besonderes)'}\n\n"
        + (f"{t}\n" if (t := versammlung.ankuendigungen_text(welt, b)) else "")
        + f"{versammlung.regeln_text(welt, b)}\n\n"
        f"Was du jetzt tun kannst:\n{handlungen.angebot_text(welt, b=b)}\n{austausch.angebot_text()}\n"
        f"{versammlung.angebot_text(welt)}\n\n"
        "Antworte als JSON mit genau diesen Feldern:\n"
        '{"gedanke": "ein Satz, was dir dazu durch den Kopf geht", '
        '"vorhaben": "was du jetzt vorhast, oder null, wenn du bei deinem Plan bleibst", '
        f'{handlungen.felder_text(welt, mit_von=False, b=b)}, {austausch.FELD_TEXT}, {versammlung.felder_text(welt, b)}}}\n'
        '"tun": null, wenn du bei deinem Plan bleibst.'
    )
    return Anfrage(zweck="anlass", bewohner=b.id, tick=welt.tick, max_tokens=220,
                   nachrichten=[{"role": "system", "content": person(welt, b, leitsatz)},
                                {"role": "user", "content": benutzer}])


def anwenden(welt: Welt, b: Bewohner, daten: dict[str, Any] | None, zu: int | None = None) -> None:
    """Die Antwort umsetzen: Gedanke merken, ggf. den Rest des Tages neu planen.

    `zu`: die Versammlung, deren Ankündigung der Anlass war – „teilnehmen“ gilt dann ihr."""
    if not isinstance(daten, dict):
        return
    gedanke = handlungen._text(daten.get("gedanke"))
    if gedanke:
        gedaechtnis.merken(welt, b, Erinnerung(tick=welt.tick, art="gedanke",
                                               text=f"Ich dachte: „{gedanke}“", wichtigkeit=4))
    daten = handlungen.ausbessern(welt, daten)
    tag = welt.tick // welt.ticks_pro_tag
    vorhaben, grund = austausch.pruefen(welt, b, daten.get("austausch"))
    if grund:
        gedaechtnis.merken(welt, b, Erinnerung(tick=welt.tick, art="abgelehnt", text=grund, wichtigkeit=4))
    if b.plan.get("tag") != tag:
        b.plan = {"tag": tag, "essen": "normal", "gedanke": "", "ziel": b.plan.get("ziel", ""),
                  **bauen.gemerktes(b.plan)}
    if vorhaben is not None:
        b.plan["austausch"] = vorhaben
    versammlung.aus_antwort(welt, b, daten, zu=zu)
    if not handlungen._text(daten.get("tun")) or str(daten.get("tun")).lower() in ("null", "none"):
        return  # bleibt beim Plan
    h = handlungen.pruefen(welt, b, daten)
    if h["abgelehnt"]:
        gedaechtnis.merken(welt, b, Erinnerung(tick=welt.tick, art="abgelehnt", text=h["abgelehnt"],
                                               wichtigkeit=4))
        return
    stunde = kalender.zeitpunkt(welt.tick, welt.ticks_pro_tag).stunde
    plan = b.plan if b.plan.get("tag") == tag else {"tag": tag, "essen": "normal", "gedanke": "",
                                                     "ziel": b.plan.get("ziel", ""), **bauen.gemerktes(b.plan)}
    alt_treffen = plan.get("treffen")
    plan.update({k: h[k] for k in ("tun", "arbeit", "wo", "bau")})
    plan["treffen"] = h["treffen"] if h["treffen"] is not None else alt_treffen
    if h["treffen"] is not None:
        plan["getroffen"] = False
    plan["von"] = max(handlungen.FRUEHESTENS, stunde)
    plan["bis"] = h["bis"] if h["bis"] is not None and h["bis"] > plan["von"] else handlungen.SPAETESTENS
    plan.pop("streifziel", None)
    plan.pop("danach", None)
    if h["vorhaben"]:
        plan["vorhaben"] = h["vorhaben"]
        gedaechtnis.merken(welt, b, Erinnerung(tick=welt.tick, art="vorhaben",
                                               text=f"Ich hatte jetzt vor: {h['vorhaben']}", wichtigkeit=4))
    b.plan = plan


class Anlaesse:
    def __init__(self, gateway: Any, ki: dict[str, Any] | None = None) -> None:
        ki = ki or {}
        self.gateway = gateway
        self.warten_s = float(ki.get("warten_s", 5.0))
        self.leitsatz = str(ki.get("leitsatz", ""))
        self.pro_tag = int(ki.get("anlaesse_pro_tag", 2))
        self.kandidaten: list[tuple[Ereignis, list[int]]] = []
        self.laufend: dict[int, tuple[Any, int, int | None]] = {}  # Bewohner → (Zukunft, Tag, Versammlung)
        self._heute: tuple[int, Counter[int]] = (-1, Counter())
        self._welt: Welt | None = None

    def hoeren(self, welt: Welt, ereignis: Ereignis) -> None:
        if ereignis.art not in ARTEN or (ereignis.art == "krankheit" and "gesund" in ereignis.text):
            return
        if ereignis.art == "versammlung" and ereignis.daten.get("stand") not in ("einberufen", "zeitgleich"):
            return  # Ergebnis: steht im Gedächtnis aller; Anlass gibt nur die Ankündigung
        if ereignis.daten.get("stand") == "zeitgleich":  # nur der Einberufer, auch über dem Tageslimit
            self.kandidaten.append((ereignis, list(ereignis.beteiligte)))
            return
        if ereignis.art == "nehmen" and len(ereignis.beteiligte) < 2:
            return  # aus dem Lager nehmen ist alltäglich – Zeugen merken es sich nur
        betroffene = _betroffen(welt, ereignis)
        self.kandidaten.append((ereignis, betroffene))

    def anmelden(self, welt: Welt) -> None:
        """Bei der Welt als Zuhörer eintragen (einmal je Weltobjekt, z. B. nach dem Laden)."""
        if self._welt is not welt:
            if self._welt is not None and self.hoeren in self._welt.zuhoerer:
                self._welt.zuhoerer.remove(self.hoeren)
            welt.zuhoerer.append(self.hoeren)
            self._welt = welt

    def system(self, welt: Welt, modell_fuer: Callable[[Bewohner], str | None]) -> None:
        self.anmelden(welt)
        offen = [z for z, *_ in self.laufend.values() if not z.done()]
        if offen:
            self.gateway.warten(offen, self.warten_s)
        self.einsammeln(welt)
        self.stellen(welt, modell_fuer)

    def einsammeln(self, welt: Welt) -> None:
        heute = welt.tick // welt.ticks_pro_tag
        for bewohner_id in sorted(self.laufend):  # feste Reihenfolge
            zukunft, tag, zu = self.laufend[bewohner_id]
            if not zukunft.done():
                continue
            del self.laufend[bewohner_id]
            b = welt.bewohner.get(bewohner_id)
            antwort = zukunft.result()
            if b is None or not b.lebendig or tag != heute or not antwort.erfolg:
                continue
            anwenden(welt, b, antwort.daten, zu)

    def stellen(self, welt: Welt, modell_fuer: Callable[[Bewohner], str | None]) -> None:
        kandidaten, self.kandidaten = self.kandidaten, []
        stunde = kalender.zeitpunkt(welt.tick, welt.ticks_pro_tag).stunde
        if not handlungen.FRUEHESTENS <= stunde < handlungen.SPAETESTENS:
            # nachts: davon erfährt man morgens (Erinnerung, Tagesplan) – nur eine Versammlung von
            # heute wartet auf den Morgen, sonst verpasst man sie
            tag = welt.tick // welt.ticks_pro_tag
            self.kandidaten = [(e, ids) for e, ids in kandidaten
                               if e.art == "versammlung" and e.tick // welt.ticks_pro_tag == tag] + self.kandidaten
            return
        tag = welt.tick // welt.ticks_pro_tag
        if self._heute[0] != tag:
            self._heute = (tag, Counter())
        gezaehlt = self._heute[1]
        for ereignis, betroffene in kandidaten:
            # Eine heutige Versammlung erreicht auch, wer gerade schläft oder beschäftigt ist – später
            bevorstehend = ereignis.art == "versammlung" and any(
                v["id"] == ereignis.daten.get("id") for v in versammlung.angekuendigt(welt))
            spaeter = []
            for i in betroffene:
                b = welt.bewohner.get(i)
                modell = modell_fuer(b) if b is not None else None
                zeitgleich = ereignis.daten.get("stand") == "zeitgleich"  # zählt nicht zum Tageslimit
                if b is None or not b.lebendig or modell is None or (gezaehlt[i] >= self.pro_tag and not zeitgleich):
                    continue
                if b.taetigkeit == "schlafen" or i in self.laufend:
                    if bevorstehend:
                        spaeter.append(i)
                    continue
                gezaehlt[i] += 0 if zeitgleich else 1
                self.laufend[i] = (self.gateway.einreichen(
                    anlass_anfrage(welt, b, ereignis, self.leitsatz), modell), tag,
                    # bei „zeitgleich“ gilt ein Ja allen angekündigten – man kann zu einer anderen gehen
                    ereignis.daten.get("id") if ereignis.art == "versammlung" and not zeitgleich else None)
            if spaeter:
                self.kandidaten.append((ereignis, spaeter))
