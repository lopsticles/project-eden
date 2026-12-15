"""Begegnungen und Gespräche zwischen KI-Bewohnern – und was sie übereinander denken.

Ein Gespräch beginnt, wenn sich zwei Bewohner tagsüber nahe sind und beide Zeit haben:
sicher, wenn einer sich mit dem anderen verabredet hat (Tagesplan „treffen“), sonst spontan –
je offener die beiden, desto eher. Jeder führt höchstens `gespraeche_pro_tag` spontane Gespräche
am Tag. Wer jemanden aufsucht, spricht ihn an, sobald er ihn erreicht (REICHWEITE_TREFFEN) – auch
wenn der andere gerade unterwegs ist oder arbeitet; nur bei NICHT_STOEREN nicht.

Jede Seite denkt mit ihrem eigenen Modell, in drei kleinen Anfragen:
  1. Der Ansprechende sagt etwas.
  2. Der andere antwortet und bildet sich einen Eindruck.
  3. Der Ansprechende bildet sich ebenfalls einen Eindruck.
Die beiden bleiben höchstens BLEIBEN_STUNDEN beisammen; das Gespräch wird abgeschlossen,
sobald alle Antworten da sind. Je Stunde wartet die Welt höchstens `warten_s` Sekunden auf
laufende Gesprächsschritte – sonst kämen Gespräche bei hohem Tempo nie zu Ende (bei langsamem
Tempo sind die Antworten ohnehin längst da).

Beziehungen: Zuneigung und Vertrauen von -1 bis 1, dazu eine Notiz – sie fließen in künftige
Pläne und Gespräche ein.
"""

from __future__ import annotations

import math
import random
import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from eden.gateway.anbieter import Anfrage
from eden.simulation import anblick, gedaechtnis, kalender, wetter
from eden.simulation.modell import Bewohner, Erinnerung, Welt

REICHWEITE = 1.5  # Felder
REICHWEITE_TREFFEN = 3.0  # Felder: so nah muss man an jemanden heran, den man aufsucht
NICHT_STOEREN = ("schlafen", "reden", "versammlung", "einbrechen")  # dabei spricht man niemanden an
BLEIBEN_STUNDEN = 1  # danach gehen sie weiter; das Gespräch wird trotzdem abgeschlossen
WACH_VON, WACH_BIS = 7, 21
SPONTAN = 0.1  # Wahrscheinlichkeit je Stunde ≈ SPONTAN × (Offenheit A + Offenheit B)
ZEIT_FUER_GESPRAECHE = ("frei", "besuchen", "verweilen", "umherstreifen", "ruhen", "ohne_material", "ausgesperrt",
                        "am_feuer", "feiern", "handwerk", "spielen", "tanzen", "musizieren")
MITHOEREN = 3.0  # Felder: so nah muss man stehen, um ein Gespräch mitzuhören

# Symmetrisch: Gutes und Schlechtes wiegen gleich viel – die Regeln geben keine Richtung vor
EINDRUCK = {"freundlich": 0.2, "neutral": 0.0, "unfreundlich": -0.2}
VERTRAUEN = {"mehr": 0.15, "gleich": 0.0, "weniger": -0.15}


# --- Beziehungen ---------------------------------------------------------------------------


def beziehung(b: Bewohner, anderer: int) -> dict[str, Any]:
    return b.beziehungen.get(str(anderer)) or {"zuneigung": 0.0, "vertrauen": 0.0, "notiz": "",
                                                "gespraeche": 0}


def _wort(wert: float, stufen: tuple[str, str, str, str, str]) -> str:
    grenzen = (-0.4, -0.1, 0.1, 0.4)
    return stufen[sum(wert > g for g in grenzen)]


def beziehung_text(welt: Welt, b: Bewohner, anderer: Bewohner, notiz: bool = True) -> str:
    """„Alrik: du magst ihn nicht, du misstraust ihm. Du hast dir gemerkt: …“ (Notiz nur mit `notiz`)"""
    r = beziehung(b, anderer.id)
    if not r["gespraeche"] and not r["notiz"]:
        ihn = "sie" if anderer.geschlecht == "w" else "ihn"
        return f"{anderer.name}: du hast dir über {ihn} noch keine besondere Meinung gebildet."
    ihn = "sie" if anderer.geschlecht == "w" else "ihn"
    ihm = "ihr" if anderer.geschlecht == "w" else "ihm"
    er = "sie" if anderer.geschlecht == "w" else "er"
    zuneigung = _wort(r["zuneigung"], (f"du kannst {ihn} nicht leiden", f"du magst {ihn} eher nicht",
                                       f"{er} ist dir gleichgültig", f"du magst {ihn}",
                                       f"{er} ist dir ans Herz gewachsen"))
    vertrauen = _wort(r["vertrauen"], (f"du misstraust {ihm}", f"du traust {ihm} wenig",
                                       f"du weißt nicht, ob du {ihm} trauen kannst",
                                       f"du vertraust {ihm}", f"du vertraust {ihm} sehr"))
    gemerkt = f" Du hast dir gemerkt: {r['notiz']}" if notiz and r["notiz"] else ""
    return f"{anderer.name}: {zuneigung}, {vertrauen}.{gemerkt}"


def meinungen_text(welt: Welt, b: Bewohner, notiz: bool = True, nur: list[int] | None = None) -> str:
    """Wie ein Bewohner zu jedem anderen Lebenden steht – die stärksten Gefühle zuerst (seit Dez. 2026
    alle, nicht nur die fünf stärksten: Jeder weiß stets, wie er zu wem steht). `nur`: bloß diese."""
    def staerke(x: Bewohner) -> float:
        r = beziehung(b, x.id)
        return abs(r["zuneigung"]) + abs(r["vertrauen"])

    andere = [x for x in welt.bewohner.values() if x.lebendig and x.id != b.id and (nur is None or x.id in nur)]
    andere.sort(key=lambda x: (-staerke(x), x.name))
    return "\n".join(f"- {beziehung_text(welt, b, x, notiz)}" for x in andere)


def beziehung_aendern(b: Bewohner, anderer: int, eindruck: str, vertrauen: str, notiz: str) -> None:
    r = dict(beziehung(b, anderer))
    r["zuneigung"] = round(max(-1.0, min(1.0, r["zuneigung"] + EINDRUCK.get(eindruck, 0.0))), 3)
    r["vertrauen"] = round(max(-1.0, min(1.0, r["vertrauen"] + VERTRAUEN.get(vertrauen, 0.0))), 3)
    if notiz:
        r["notiz"] = notiz
    r["gespraeche"] = int(r["gespraeche"]) + 1
    b.beziehungen[str(anderer)] = r


# --- Anfragen ------------------------------------------------------------------------------


def person(welt: Welt, b: Bewohner, leitsatz: str = "") -> str:
    """Wer der Bewohner ist – für alle Anfragen gleich (Systemnachricht)."""
    alter = kalender.alter(welt, b.geburtstick)
    p = b.persoenlichkeit

    def stufe(w: float) -> str:
        return "niedrig" if w < 0.34 else "mittel" if w < 0.67 else "hoch"

    if alter < 14:  # = kinder.KIND_BIS (kein Import: kinder hängt von gespraeche ab)
        wer = "ein Mädchen" if b.geschlecht == "w" else "ein Junge"
    else:
        wer = "eine Frau" if b.geschlecht == "w" else "ein Mann"
    return (f"Du bist {b.name}, {wer} von {alter} Jahren "
            f"in einem kleinen mittelalterlichen Dorf namens {welt.name}. Deine Art: Offenheit "
            f"{stufe(p.get('offenheit', 0.5))}, Verträglichkeit {stufe(p.get('vertraeglichkeit', 0.5))}, "
            f"Fleiß {stufe(p.get('fleiss', 0.5))}, Risikofreude {stufe(p.get('risikofreude', 0.5))}. "
            + (f"{leitsatz.strip()} " if leitsatz.strip() else "")
            + "Du denkst und sprichst Deutsch, in der Ich-Form. "
            "Antworte ausschließlich mit einem JSON-Objekt, knapp.")


def _wo(welt: Welt, b: Bewohner) -> str:
    """„Ihr seid hier: Brunnen.“ – der nächste benannte Ort bis 3 Felder, sonst „im Dorf“."""
    nah = [(math.dist((b.x, b.y), (o.x, o.y)), o.id, o) for o in welt.orte.values()]
    nah = [t for t in nah if t[0] <= 3.0]
    return f"Ihr seid hier: {min(nah)[2].name}." if nah else "Ihr seid im Dorf unterwegs."


def _umstaende(welt: Welt, b: Bewohner) -> str:
    """Ort, Wetterlage und eigener Zustand (nach der Testwoche, Dez. 2026: Gespräche kannten nur
    die Uhrzeit und die Meinung übereinander)."""
    w = b.beduerfnisse
    lage = []
    if "duerre" in welt.lage:
        lage.append("Es herrscht Dürre, es ist heiß.")
    lager = next((o for o in welt.orte.values() if o.art == "lager"), None)
    if kalender.zeitpunkt(welt.tick, welt.ticks_pro_tag).jahreszeit == "Winter":
        lage.append("Es ist Winter" + (", das Brennholz im Lager ist aufgebraucht." if lager is not None
                                         and lager.vorrat.get("holz", 0.0) < 1 else "."))
    return (" ".join([_wo(welt, b), *lage]) + "\n"
            + f"Dein Zustand (0 schlecht – 100 gut): Sättigung {w['saettigung']:.0f}, Durst {w['durst']:.0f}, "
            f"Energie {w['energie']:.0f}, Gesundheit {w['gesundheit']:.0f}"
            + (", du bist krank.\n" if b.krankheit > 0 else ".\n"))


def _hintergrund(welt: Welt, b: Bewohner, anderer: Bewohner) -> str:
    z = kalender.zeitpunkt(welt.tick, welt.ticks_pro_tag)
    plan = b.plan if b.plan.get("tag") == welt.tick // welt.ticks_pro_tag else {}
    # Erinnerungen an den anderen – und an das, was einen selbst heute beschäftigt
    stichworte = [anderer.name] + [t for t in (plan.get("gedanke"), plan.get("vorhaben")) if t]
    erinnerungen = gedaechtnis.auswaehlen(welt, b, stichworte, anzahl=8)
    return (
        f"Es ist {z.stunde} Uhr, Tag {z.tag_im_jahr} im {z.jahreszeit}, Jahr {z.jahr}. "
        f"{wetter.aktuell(welt)['art']}, {wetter.aktuell(welt)['grad']} °C.\n"
        + _umstaende(welt, b)
        + f"Was du über {anderer.name} denkst: {beziehung_text(welt, b, anderer)}\n"
        + (f"Was du an {anderer.name} siehst: {gesehen}.\n" if (gesehen := anblick.anblick_text(welt, b, anderer)) else "")
        + (f"{anderer.name} ist {'deine Partnerin' if anderer.geschlecht == 'w' else 'dein Partner'}.\n"
           if anderer.id in b.familie.get("partner", []) else "")
        + (f"Was dich heute beschäftigt: {plan['gedanke']}\n" if plan.get("gedanke") else "")
        + (f"Was du heute vorhast: {plan['vorhaben']}\n" if plan.get("vorhaben") else "")
        + (f"Dein Ziel: {b.plan['ziel']}\n" if b.plan.get("ziel") else "")
        + f"Woran du dich erinnerst:\n{gedaechtnis.als_text(welt, erinnerungen) or '- (nichts Besonderes)'}\n"
    )


def rede_anfrage(welt: Welt, a: Bewohner, b: Bewohner, leitsatz: str = "") -> Anfrage:
    # Ob man etwas sagt, ist frei: Schweigen ist eine gleichwertige Antwort (dann kein Gespräch)
    benutzer = (_hintergrund(welt, a, b) + f"\nDu triffst {b.name}. Du kannst etwas sagen oder schweigen.\n"
                'Antworte als JSON: {"sagen": "was du sagst, 1–2 Sätze wörtliche Rede, oder null"}')
    return Anfrage(zweck="gespraech", bewohner=a.id, tick=welt.tick, max_tokens=150,
                   nachrichten=[{"role": "system", "content": person(welt, a, leitsatz)},
                                {"role": "user", "content": benutzer}])


def antwort_anfrage(welt: Welt, b: Bewohner, a: Bewohner, gesagt: str, leitsatz: str = "") -> Anfrage:
    benutzer = (_hintergrund(welt, b, a) + f"\n{a.name} spricht dich an: „{gesagt}“\n"
                "Antworte als JSON: {\"antwort\": \"was du erwiderst, 1–2 Sätze wörtliche Rede\", "
                '"eindruck": "freundlich|neutral|unfreundlich", "vertrauen": "mehr|gleich|weniger", '
                f'"merken": "was du dir über {a.name} merkst, ein kurzer Satz"}}')
    return Anfrage(zweck="gespraech", bewohner=b.id, tick=welt.tick, max_tokens=180,
                   nachrichten=[{"role": "system", "content": person(welt, b, leitsatz)},
                                {"role": "user", "content": benutzer}])


def eindruck_anfrage(welt: Welt, a: Bewohner, b: Bewohner, gesagt: str, erwidert: str,
                     leitsatz: str = "") -> Anfrage:
    benutzer = (_hintergrund(welt, a, b) + f"\nDu hast zu {b.name} gesagt: „{gesagt}“\n"
                f"{b.name} hat geantwortet: „{erwidert}“\n"
                'Antworte als JSON: {"eindruck": "freundlich|neutral|unfreundlich", '
                f'"vertrauen": "mehr|gleich|weniger", "merken": "was du dir über {b.name} merkst, '
                'ein kurzer Satz"}')
    return Anfrage(zweck="gespraech", bewohner=a.id, tick=welt.tick, max_tokens=100,
                   nachrichten=[{"role": "system", "content": person(welt, a, leitsatz)},
                                {"role": "user", "content": benutzer}])


def _text(daten: dict[str, Any] | None, feld: str, laenge: int = 240) -> str:
    """Text eines Feldes, bereinigt. Modelle setzen wörtliche Rede gern selbst noch einmal in
    Anführungszeichen und verheddern sich dabei („\"Ja, …\", \"eindruck\": …“) – dann gilt nur
    der Teil bis zum schließenden Zeichen."""
    wert = (daten or {}).get(feld)
    if not isinstance(wert, str):
        return ""
    wert = wert.strip()
    if wert[:1] in ('"', "„") and len(wert) > 1:
        ende = next((i for i, z in enumerate(wert[1:], 1) if z in ('"', "“")), None)
        if ende is not None:
            wert = wert[1:ende]
    wert = re.split(r'"\s*,\s*"', wert)[0]  # angehängte JSON-Reste abschneiden
    wert = wert.strip().strip("„“\"").strip()
    return "" if wert.lower() in ("null", "none", "-", "…", "...") else wert[:laenge]


def _wahl(daten: dict[str, Any] | None, feld: str, erlaubt: dict[str, float], sonst: str) -> str:
    """Erlaubten Wert erkennen – genau, sonst als Wortteil, längere zuerst
    („unfreundlich“ enthält „freundlich“ und darf nicht als freundlich gelten)."""
    wert = _text(daten, feld, 40).lower()
    if wert in erlaubt:
        return wert
    return next((k for k in sorted(erlaubt, key=len, reverse=True) if k in wert), sonst)


# --- Ablauf --------------------------------------------------------------------------------


@dataclass
class Gespraech:
    a: int  # spricht an
    b: int  # wird angesprochen
    beginn: int  # Tick
    schritt: int = 1
    zukunft: Any = None  # Zukunft vom Gateway
    gesagt: str = ""
    erwidert: str = ""
    eindruck_b: dict[str, str] = field(default_factory=dict)


class Gespraeche:
    def __init__(self, gateway: Any, ki: dict[str, Any] | None = None) -> None:
        self.gateway = gateway
        self.pro_tag = int((ki or {}).get("gespraeche_pro_tag", 1))
        self.warten_s = float((ki or {}).get("warten_s", 5.0))
        self.leitsatz = str((ki or {}).get("leitsatz", ""))
        self.laufend: list[Gespraech] = []
        self._heute: tuple[int, Counter[int]] = (-1, Counter())

    def _zaehler(self, welt: Welt) -> Counter[int]:
        tag = welt.tick // welt.ticks_pro_tag
        if self._heute[0] != tag:
            self._heute = (tag, Counter())
        return self._heute[1]

    def system(self, welt: Welt, zufall: random.Random, modell_fuer: Callable[[Bewohner], str | None]) -> None:
        self.fortsetzen(welt, modell_fuer)
        self.beginnen(welt, zufall, modell_fuer)

    # Begegnungen finden
    def beginnen(self, welt: Welt, zufall: random.Random,
                 modell_fuer: Callable[[Bewohner], str | None]) -> None:
        stunde = kalender.zeitpunkt(welt.tick, welt.ticks_pro_tag).stunde
        if not WACH_VON <= stunde < WACH_BIS:
            return
        gezaehlt = self._zaehler(welt)
        wach = [b for b in sorted(welt.bewohner.values(), key=lambda x: x.id)
                if b.lebendig and modell_fuer(b) and b.id not in welt.im_gespraech]
        vergeben: set[int] = set()
        # Verabredungen zuerst: Wer jemanden aufsucht und ihn erreicht, spricht ihn an – auch wenn der
        # gerade unterwegs ist, isst oder arbeitet (nur Schlaf, Versammlung und Gespräch schützen), und
        # unabhängig von der Tagesgrenze. Welt 54644, Tag 30–92: 152 von 154 Suchen endeten mit
        # „gefunden, war unterwegs – zu einem Gespräch kam es nicht“.
        nach_id = {b.id: b for b in wach}
        for a in wach:
            ziel = nach_id.get(a.plan.get("treffen")) if not a.plan.get("getroffen") else None
            if (ziel is None or a.id in vergeben or ziel.id in vergeben or a.taetigkeit not in ZEIT_FUER_GESPRAECHE
                    or ziel.taetigkeit in NICHT_STOEREN
                    or math.dist((a.x, a.y), (ziel.x, ziel.y)) > REICHWEITE_TREFFEN):
                continue
            self._starten(welt, a, ziel, modell_fuer)
            vergeben |= {a.id, ziel.id}
        frei = [b for b in wach if b.id not in vergeben and b.taetigkeit in ZEIT_FUER_GESPRAECHE
                and gezaehlt[b.id] < self.pro_tag]
        for a in frei:
            if a.id in vergeben:
                continue
            for b in frei:
                if b.id == a.id or b.id in vergeben or math.dist((a.x, a.y), (b.x, b.y)) > REICHWEITE:
                    continue
                verabredet = a.plan.get("treffen") == b.id or b.plan.get("treffen") == a.id
                offenheit = a.persoenlichkeit.get("offenheit", 0.5) + b.persoenlichkeit.get("offenheit", 0.5)
                if not verabredet and zufall.random() >= SPONTAN * offenheit:
                    continue
                # Wer sich verabredet hat oder offener ist, spricht an
                ansprechend, angesprochen = (b, a) if (b.plan.get("treffen") == a.id or (
                    a.plan.get("treffen") != b.id and b.persoenlichkeit.get("offenheit", 0.5)
                    > a.persoenlichkeit.get("offenheit", 0.5))) else (a, b)
                self._starten(welt, ansprechend, angesprochen, modell_fuer)
                vergeben |= {a.id, b.id}
                break

    def _starten(self, welt: Welt, a: Bewohner, b: Bewohner,
                 modell_fuer: Callable[[Bewohner], str | None]) -> None:
        gezaehlt = self._zaehler(welt)
        gezaehlt[a.id] += 1
        gezaehlt[b.id] += 1
        for x, y in ((a, b), (b, a)):
            if x.plan.get("treffen") == y.id:
                x.plan["getroffen"] = True
        bis = welt.tick + BLEIBEN_STUNDEN * welt.ticks_pro_tag // 24
        welt.im_gespraech[a.id] = welt.im_gespraech[b.id] = bis
        a.taetigkeit = b.taetigkeit = "reden"
        g = Gespraech(a=a.id, b=b.id, beginn=welt.tick)
        g.zukunft = self.gateway.einreichen(rede_anfrage(welt, a, b, self.leitsatz), modell_fuer(a))
        self.laufend.append(g)

    # Antworten weiterreichen
    def fortsetzen(self, welt: Welt, modell_fuer: Callable[[Bewohner], str | None]) -> None:
        offen = [g.zukunft for g in self.laufend if g.zukunft is not None and not g.zukunft.done()]
        if offen:
            self.gateway.warten(offen, self.warten_s)
        for g in list(self.laufend):
            if g.zukunft is None or not g.zukunft.done():
                continue
            a, b = welt.bewohner.get(g.a), welt.bewohner.get(g.b)
            antwort = g.zukunft.result()
            if a is None or b is None or not antwort.erfolg:
                self._beenden(welt, g)
                continue
            if g.schritt == 1:
                g.gesagt = _text(antwort.daten, "sagen")
                if not g.gesagt or not b.lebendig:
                    self._beenden(welt, g)
                    continue
                welt.reden[a.id] = {"mit": b.id, "text": g.gesagt}
                g.schritt, g.zukunft = 2, self.gateway.einreichen(
                    antwort_anfrage(welt, b, a, g.gesagt, self.leitsatz), modell_fuer(b) or modell_fuer(a))
            elif g.schritt == 2:
                g.erwidert = _text(antwort.daten, "antwort")
                g.eindruck_b = {
                    "eindruck": _wahl(antwort.daten, "eindruck", EINDRUCK, "neutral"),
                    "vertrauen": _wahl(antwort.daten, "vertrauen", VERTRAUEN, "gleich"),
                    "merken": _text(antwort.daten, "merken", 160),
                }
                if not g.erwidert:
                    self._beenden(welt, g)
                    continue
                welt.reden[b.id] = {"mit": a.id, "text": g.erwidert}
                g.schritt, g.zukunft = 3, self.gateway.einreichen(
                    eindruck_anfrage(welt, a, b, g.gesagt, g.erwidert, self.leitsatz), modell_fuer(a))
            else:
                eindruck_a = {
                    "eindruck": _wahl(antwort.daten, "eindruck", EINDRUCK, "neutral"),
                    "vertrauen": _wahl(antwort.daten, "vertrauen", VERTRAUEN, "gleich"),
                    "merken": _text(antwort.daten, "merken", 160),
                }
                self._abschliessen(welt, a, b, g, eindruck_a)
                self._beenden(welt, g)

    def _abschliessen(self, welt: Welt, a: Bewohner, b: Bewohner, g: Gespraech,
                      eindruck_a: dict[str, str]) -> None:
        # Was das Gespräch an Zuneigung und Vertrauen tatsächlich verschob (nach der Grenze ±1),
        # je Richtung – für die Übersicht der Zuschauer, die Bewohner sehen das Ereignis nicht
        aenderungen = []
        for ich, du, eindruck in ((a, b, eindruck_a), (b, a, g.eindruck_b)):
            vorher = beziehung(ich, du.id)
            beziehung_aendern(ich, du.id, eindruck["eindruck"], eindruck["vertrauen"], eindruck["merken"])
            nachher = beziehung(ich, du.id)
            aenderungen.append({"von": ich.id, "von_name": ich.name, "ueber": du.id, "ueber_name": du.name,
                                "zuneigung": round(nachher["zuneigung"] - vorher["zuneigung"], 3),
                                "vertrauen": round(nachher["vertrauen"] - vorher["vertrauen"], 3)})
        welt.melde("gespraech", f"{a.name} und {b.name} reden. {a.name}: „{g.gesagt}“ – "
                                f"{b.name}: „{g.erwidert}“", (a.id, b.id),
                   eindruck_a=eindruck_a["eindruck"], eindruck_b=g.eindruck_b["eindruck"],
                   beziehung=aenderungen)
        for ich, du, eindruck in ((a, b, eindruck_a), (b, a, g.eindruck_b)):
            if not ich.lebendig:
                continue
            ich_sagte, du_sagtest = (g.gesagt, g.erwidert) if ich is a else (g.erwidert, g.gesagt)
            reihenfolge = (f"Ich sagte zu {du.name}: „{ich_sagte}“ {du.name} antwortete: „{du_sagtest}“"
                           if ich is a else
                           f"{du.name} sprach mich an: „{du_sagtest}“ Ich antwortete: „{ich_sagte}“")
            merken = f" Ich merke mir: {eindruck['merken']}" if eindruck["merken"] else ""
            wichtig = {"unfreundlich": 5, "freundlich": 5}.get(eindruck["eindruck"], 4)  # gleich gewichtet
            gedaechtnis.merken(welt, ich, Erinnerung(
                tick=welt.tick, art="gespraech", text=reihenfolge + merken, wichtigkeit=wichtig,
                beteiligte=(a.id, b.id)))
        # Wer wach daneben steht, hört mit (nach der Testwoche, Dez. 2026: Gespräche waren geheim)
        for x in sorted(welt.bewohner.values(), key=lambda x: x.id):
            if (x.id in (a.id, b.id) or not x.lebendig or x.taetigkeit == "schlafen"
                    or min(math.dist((x.x, x.y), (a.x, a.y)), math.dist((x.x, x.y), (b.x, b.y))) > MITHOEREN):
                continue
            gedaechtnis.merken(welt, x, Erinnerung(
                tick=welt.tick, art="gehoert", wichtigkeit=4, beteiligte=(a.id, b.id),
                text=f"Ich hörte, wie {a.name} zu {b.name} sagte: „{g.gesagt}“ {b.name} antwortete: „{g.erwidert}“"))

    def _beenden(self, welt: Welt, g: Gespraech) -> None:
        self.laufend.remove(g)
        for i in (g.a, g.b):
            welt.reden.pop(i, None)
            if welt.im_gespraech.get(i, -1) >= 0 and not any(
                    i in (x.a, x.b) for x in self.laufend):
                welt.im_gespraech.pop(i, None)
