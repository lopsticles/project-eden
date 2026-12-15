"""Denken mit Sprachmodell: der Tagesplan.

Ablauf je Tag:
  05:00  Jeder KI-Bewohner wird nach seinem Plan gefragt (alle gleichzeitig, im Hintergrund);
         vorher wartet die Welt kurz auf die Rückblicke vom Vorabend (rueckblick.py).
  07:00  Die Welt wartet höchstens `warten_s` Sekunden auf ausstehende Pläne. Wer bis dahin
         keinen hat, lebt nach Regeln; ein später eintreffender Plan gilt ab dann.
  21:00  Rückblick auf den Tag: Ziel und Meinungen können sich ändern.

Der Plan ist ein Vorschlag: Die Welt prüft ihn (siehe plan_pruefen). Was nicht geht oder
nicht verstanden wird, fällt auf die Regeln zurück. Die KI entscheidet über Absichten –
Körper, Wege und Machbarkeit bleiben Regeln.
"""

from __future__ import annotations

import random
from typing import Any

from eden.gateway.anbieter import Anfrage
from eden.simulation import (
    aemter,
    anblick,
    austausch,
    bauen,
    charakter,
    entdeckungen,
    familie,
    fertigkeiten,
    feuer,
    gedaechtnis,
    handlungen,
    handwerk,
    kalender,
    kinder,
    lagerbuch,
    rueckblick,
    tagesgeschehen,
    versammlung,
)
from eden.simulation.anlaesse import Anlaesse
from eden.simulation.gespraeche import Gespraeche, meinungen_text, person
from eden.simulation.modell import Bewohner, Erinnerung, Welt

PLAN_STUNDE = 5
WACH_STUNDE = 7
KEINE_KI = "regeln"
VERBRAUCH_JE_PERSON_UND_TAG = 0.9  # Portionen, grob gemessen – nur für „reicht etwa N Tage“
# Ist nichts knapp, steht das Lager nur kurz im Plan – ohne „seit gestern −25“ und ohne Lagerbuch (Welt „Eden“,
# Tag 133: fast jedes Gespräch, jede Versammlung drehte sich ums Lager, auch bei Nahrung für 180 Tage).
KNAPP_TAGE = 30
WINTER_HOLZ = 1000.0  # im Herbst und Winter ist Holz darunter knapp


# Welt „Eden“, Tag 162: 5 Stein im Lager, und der Plan sagte allen „im Moment ist nichts knapp“ – dabei
# drehten sich sechs Regeln und täglich viele Versammlungen nur um Stein. Unter STEIN_KNAPP (weniger als
# ein halbes Haus) heißt es jetzt „knapp“; was daraus folgt, entscheiden die Bewohner selbst.
STEIN_KNAPP = 20.0


def knappe_waren(welt: Welt, tage: float, holz: float, stein: float | None = None) -> list[str]:
    zeit = kalender.zeitpunkt(welt.tick, welt.ticks_pro_tag).jahreszeit
    return [ware for ware, knapp in (("Nahrung", tage < KNAPP_TAGE),
                                     ("Holz", zeit in ("Herbst", "Winter") and holz < WINTER_HOLZ),
                                     ("Stein", stein is not None and stein < STEIN_KNAPP)) if knapp]


def lager_knapp(welt: Welt, tage: float, holz: float, stein: float | None = None) -> bool:
    return bool(knappe_waren(welt, tage, holz, stein))


def aktueller_plan(welt: Welt, b: Bewohner) -> dict[str, Any]:
    """Der Plan von heute – oder leer (dann gelten die Regeln)."""
    if b.plan.get("tag") == welt.tick // welt.ticks_pro_tag:
        return b.plan
    return {}


# --- Anfrage bauen -------------------------------------------------------------------------


def lage_text(welt: Welt, gesellschaft: bool = True, b: Bewohner | None = None) -> str:
    lebende = [b for b in welt.bewohner.values() if b.lebendig]
    lager = next((o for o in welt.orte.values() if o.art == "lager"), None)
    v = lager.vorrat if lager else {}
    nahrung = v.get("nahrung", 0.0)
    tage = nahrung / max(1.0, len(lebende) * VERBRAUCH_JE_PERSON_UND_TAG)
    tote = len(welt.bewohner) - len(lebende)
    bevoelkerung = f"Im Dorf leben {len(lebende)} Menschen" + (
        f"; {tote} sind gestorben." if tote else ".")
    werkzeug = f", {v['werkzeug']:.1f} Werkzeug" if v.get("werkzeug", 0) >= 0.1 else ""
    knapp = knappe_waren(welt, tage, v.get("holz", 0.0), v.get("stein", 0.0))
    if knapp:
        lagerzeile = (f"Im Lager: {nahrung:.0f} Portionen Nahrung (reicht für alle etwa {tage:.0f} Tage), "
                      f"{v.get('holz', 0):.0f} Holz, {v.get('stein', 0):.0f} Stein{werkzeug}"
                      + (f" ({veraenderung})." if (veraenderung := lagerbuch.veraenderung_text(welt)) else ".")
                      + f" Knapp ist: {', '.join(knapp)}.")
    else:
        lagerzeile = (f"Im Lager: genug Nahrung für etwa {tage:.0f} Tage, {v.get('holz', 0):.0f} Holz, "
                      f"{v.get('stein', 0):.0f} Stein{werkzeug} – im Moment ist nichts knapp.")
    zeilen = [bevoelkerung, lagerzeile]
    felder = [o for o in welt.orte.values() if o.art == "feld"]
    if felder:
        zeilen.append("Felder: " + "; ".join(
            f"{f.name} zu {f.vorrat.get('aussaat', 0):.0f} % bestellt, {f.vorrat.get('ertrag', 0):.0f} "
            "Portionen wachsen darauf" for f in felder) + ".")
    from eden.simulation import wetter
    himmel = wetter.aktuell(welt)
    zeilen.append(f"Wetter: {himmel['art']}, {himmel['grad']} °C.")
    if "duerre" in welt.lage:
        zeilen.append("Es herrscht eine Dürre: Die Felder wachsen kaum, im Wald gibt es wenig, "
                      "die Hitze macht durstig.")
    zeilen.append("Die Ernte gibt es nur im Herbst; im Winter wächst nichts und das Feuer braucht Holz.")
    if not gesellschaft:
        return "\n".join(zeilen)
    if b is not None and knapp and (buch := lagerbuch.gelesen_text(welt, b)):
        zeilen.insert(2, buch)  # gleich unter der Lagerzeile: wer was nahm, soweit selbst gelesen
    if scheunen := bauen.vorrat_text(welt):
        zeilen.append(scheunen)
    if b is not None:
        zeilen += [t for t in (bauen.wohnen_text(welt, b), familie.dorf_text(welt, b), charakter.berufe_text(welt, b))
                   if t]
    zeilen.append(versammlung.regeln_text(welt, b))
    zeilen += [t for t in (aemter.text(welt, b), entdeckungen.text(welt), feuer.plan_text(welt)) if t]
    if ankuendigungen := versammlung.ankuendigungen_text(welt):
        zeilen.append(ankuendigungen)
    return "\n".join(zeilen)


def tagesplan_anfrage(welt: Welt, b: Bewohner, leitsatz: str = "", gesellschaft: bool = True) -> Anfrage:
    """`gesellschaft` = False: Kontrolllauf ohne die Möglichkeiten aus Phase 6 (keine Habe, kein
    Austausch, keine Versammlungen, nur arbeiten/aufsuchen/nichts)."""
    z = kalender.zeitpunkt(welt.tick, welt.ticks_pro_tag)
    from eden.simulation import handeln  # spät: handeln importiert denken

    w = b.beduerfnisse
    erinnerungen = gedaechtnis.auswaehlen(
        welt, b, [b.plan["ziel"]] if b.plan.get("ziel") else [], anzahl=12)  # kein Thema vorgegeben

    system = person(welt, b, leitsatz)
    benutzer = (
        f"Es ist früher Morgen, Tag {z.tag_im_jahr} im {z.jahreszeit}, Jahr {z.jahr}.\n\n"
        f"Dein Zustand (0 schlecht – 100 gut): Sättigung {w['saettigung']:.0f}, Durst {w['durst']:.0f}, "
        f"Energie {w['energie']:.0f}, Gesundheit {w['gesundheit']:.0f}"
        + (", du bist krank." if b.krankheit > 0 else ".") + "\n"
        + (f"Deine Habe: {austausch.habe_text(b)}. {bauen.aufbewahren_text(welt, b)}\n" if gesellschaft else "")
        + (f"{schatz}\n" if gesellschaft and (schatz := handwerk.schaetze_text(welt, b)) else "")
        + (f"{paar}\n" if (paar := familie.partner_text(welt, b)) else "")
        + (f"{fam}\n" if (fam := kinder.familie_text(welt, b)) else "") + "\n"
        f"Das Dorf:\n{lage_text(welt, gesellschaft, b)}\n\n"
        + (f"Wie du zu den anderen stehst:\n{meinungen}\n" if (meinungen := meinungen_text(welt, b)) else "")
        + (f"{ansehen}\n" if gesellschaft and (ansehen := aemter.ansehen_text(welt, b)) else "")
        + (f"Gerade in deiner Nähe: {nahe}.\n" if (nahe := anblick.nahe_text(welt, b)) else "") + "\n"
        f"Woran du dich erinnerst:\n{gedaechtnis.als_text(welt, erinnerungen) or '- (nichts Besonderes)'}\n\n"
        + (f"Dein Ziel bisher: {b.plan['ziel']}\n\n" if b.plan.get("ziel") else "")
        + f"Was du heute tun kannst:\n{handlungen.angebot_text(welt, gesellschaft, b)}\n"
        + (f"{austausch.angebot_text()} Was du erarbeitest, kommt ins Lager oder du behältst es "
           f"(\"ertrag\"; bisher: {'du behältst es' if b.plan.get('ertrag') == 'behalten' else 'ins Lager'} – "
           "das gilt, bis du es änderst).\n"
           f"{versammlung.angebot_text(welt)}\n"
           + (f"{schlafen}\n" if (schlafen := bauen.schlafplatz_text(welt, b)) else "")
           + (f"{eigene}\n" if (eigene := bauen.eigene_text(welt, b)) else "")
           + (f"{paar}\n" if (paar := familie.angebot_text(welt, b)) else "")
           + (f"{kind}\n" if (kind := kinder.angebot_text(welt, b)) else "")
           + (f"{koennen}\n" if (koennen := fertigkeiten.text(welt, b)) else "")
           + (f"{schenken}\n" if (schenken := handwerk.schenken_text(welt, b)) else "")
           + (f"{freigabe}\n" if (freigabe := aemter.freigeben_text(welt, b)) else "")
           + (f"{beruf}\n" if (beruf := charakter.beruf_text(welt, b)) else "") + "\n"
           "Plane deinen Tag: was du vorhast, frei in einem Satz, und was du dafür tust – wann "
           f"(Stunde {handlungen.FRUEHESTENS}–{handlungen.SPAETESTENS}, ohne Angabe: deine gewohnte Zeit). "
           if gesellschaft else "\nPlane deinen Tag: was du vorhast, in einem Satz, und was du dafür tust. ")
        + ("Wähle selbst, was dir wichtig ist. Du kannst dein Ziel weiterverfolgen, ändern oder aufgeben. "
           "Für eine zweite Tätigkeit gib "
           "bis und danach an. Ohne danach bleibt es bei deinem ersten Plan. " if gesellschaft else "")
        + "Essen, Trinken und Schlafen erledigst du nebenbei. Beim Essen: "
        f"\"normal\" = essen ab Sättigung etwa {handeln.HUNGER_AB:.0f}, bis {handeln.SATT_BIS:.0f}; "
        f"\"sparsam\" = erst ab {handeln.HUNGER_SPARSAM:.0f}, nur bis {handeln.SATT_SPARSAM:.0f}.\n"
        "Antworte als JSON mit genau diesen Feldern:\n"
        '{"gedanke": "ein Satz, was dir heute durch den Kopf geht", '
        '"vorhaben": "was du heute vorhast, ein Satz", '
        f'{handlungen.felder_text(welt, gesellschaft=gesellschaft, b=b)}, "essen": "normal|sparsam"'
        + (', "danach": null oder {"tun": "wie oben außer bauen", "wo": null, "wen": null, "bis": Stunde}'
           ', "ans_feuer": false wenn du heute Abend dem Lagerfeuer fernbleiben willst, sonst true'
           if gesellschaft else "")
        + (f', "ertrag": "lager|behalten oder null (bleibt)", {austausch.FELD_TEXT}, {versammlung.felder_text(welt)}'
           if gesellschaft else "")
        + (', "schlafplatz": "Name oder null (bleibt)"' if gesellschaft and bauen.schlafplatz_text(welt, b) else "")
        + (f", {bauen.GEBAEUDE_FELD}" if gesellschaft and bauen.eigene(welt, b) else "")
        + (f", {feld}" if gesellschaft and (feld := familie.feld_text(welt, b)) else "")
        + (f", {kfeld}" if gesellschaft and (kfeld := kinder.feld_text(welt, b)) else "")
        + (f", {fertigkeiten.FELD_TEXT}" if gesellschaft and b.fertigkeiten else "")
        + (f", {handwerk.FELD_TEXT}" if gesellschaft else "")
        + (f", {handwerk.SCHENKEN_FELD}" if gesellschaft and handwerk.schaetze(welt, b) else "")
        + (f", {aemter.FREIGEBEN_FELD}" if gesellschaft and aemter.ist_steinwart(welt, b) else "")
        # Ein Ziel wird nur einmal gesetzt; ändern kann es der Rückblick am Abend (rueckblick.py)
        + ("}" if b.plan.get("ziel") else ', "ziel": "ein längerfristiges Ziel in einem Satz, wenn du eins hast, sonst null"}')
    )
    return Anfrage(zweck="tagesplan", bewohner=b.id, tick=welt.tick, max_tokens=300,
                   nachrichten=[{"role": "system", "content": system},
                                {"role": "user", "content": benutzer}])


# --- Antwort prüfen ------------------------------------------------------------------------


def _text(wert: Any, laenge: int = 200) -> str:
    return str(wert).strip()[:laenge] if isinstance(wert, str | int | float) and str(wert).strip() else ""


def _ertrag(b: Bewohner, daten: dict[str, Any]) -> str:
    """Gewohnheit (nach der Testwoche, Dez. 2026): ohne Angabe bleibt, was bisher galt."""
    wert = _text(daten.get("ertrag"), 40).lower()
    if "behalt" in wert:
        return "behalten"
    if "lager" in wert:
        return "lager"
    return b.plan.get("ertrag", "lager")


def plan_pruefen(welt: Welt, b: Bewohner, daten: dict[str, Any] | None, tag: int,
                 gesellschaft: bool = True) -> dict[str, Any] | None:
    """Aus der KI-Antwort einen gültigen Plan machen – Unbrauchbares wird weggelassen."""
    if not isinstance(daten, dict):
        return None
    if "tun" not in daten and "arbeit" in daten:  # ältere Antworten (vor 6.1): „arbeit“, „treffen“
        daten = {**daten, "tun": daten.get("arbeit"), "wen": daten.get("treffen")}
    handlung = handlungen.pruefen(welt, b, daten, gesellschaft)
    danach = daten.get("danach")
    if gesellschaft and isinstance(danach, dict) and handlung["bis"] is not None:
        # Keine zweite Baustelle vorzeitig anlegen. Nur unmittelbar ausführbare Wünsche.
        roh = handlungen._text(danach.get("tun")).lower()
        if handlungen.SYNONYME.get(roh, roh) in set(handlungen.TUN) - {"bauen"}:
            folge = handlungen.pruefen(welt, b, {**danach, "von": handlung["bis"]})
            if folge["abgelehnt"]:
                handlung["abgelehnt"] = (handlung["abgelehnt"] + " " + folge["abgelehnt"]).strip()
            elif handlung["bis"] < (handlungen._stunde(danach.get("bis")) or 21):
                folge["von"] = handlung["bis"]
                folge["bis"] = folge["bis"] or 21
                folge["werkstueck"] = handwerk.werkstueck_aus(danach.get("werkstueck"))
                handlung["danach"] = folge
                handlung["von"] = handlung["von"] or 7
    vorhaben, grund = austausch.pruefen(welt, b, daten.get("austausch")) if gesellschaft else (None, "")
    if gesellschaft:
        grund = " ".join(t for t in (grund, bauen.schlafplatz_waehlen(welt, b, daten.get("schlafplatz")),
                                     bauen.verwalten(welt, b, daten.get("gebaeude"))) if t)
        paar, paar_grund = familie.pruefen(welt, b, daten.get("partnerschaft"))
        kinder.wunsch_uebernehmen(welt, b, daten)
        lehren, lehr_grund = fertigkeiten.lehren_pruefen(welt, b, daten.get("lehren"))
        grund = " ".join(t for t in (grund, lehr_grund) if t)
        schenken, schenk_grund = handwerk.schenken_pruefen(welt, b, daten.get("schenken"))
        if schenken is not None and handlung["treffen"] is None:
            handlung["treffen"] = schenken["wen"]  # wer schenken will, sucht den anderen auf
        grund = " ".join(t for t in (grund, schenk_grund) if t)
        grund = " ".join(t for t in (grund, paar_grund) if t)
    else:
        paar = lehren = schenken = None
    if grund:
        handlung["abgelehnt"] = " ".join(t for t in (handlung["abgelehnt"], grund) if t)
    essen = "sparsam" if "sparsam" in _text(daten.get("essen"), 40).lower() else "normal"
    return {
        "tag": tag,
        **handlung,
        **({"ans_feuer": False} if gesellschaft and daten.get("ans_feuer") is False else {}),
        "austausch": vorhaben,
        "partnerschaft": paar,
        "lehren": lehren,
        "schenken": schenken,
        "werkstueck": handwerk.werkstueck_aus(daten.get("werkstueck")) if handlung["tun"] == "handwerk" else None,
        "ertrag": _ertrag(b, daten) if gesellschaft else "lager",
        "essen": essen,
        "gedanke": _text(daten.get("gedanke")),
        "ziel": b.plan.get("ziel") or rueckblick.ziel_aus({"ziel": daten.get("ziel")}),  # bestehendes bleibt
    }


# --- Ablauf --------------------------------------------------------------------------------


class Denken:
    """Fragt KI-Bewohner zu festen Zeiten und setzt die Antworten um. `system` gehört in die Schleife."""

    def __init__(self, gateway: Any, ki: dict[str, Any] | None = None) -> None:
        self.gateway = gateway
        self.warten_s = float((ki or {}).get("warten_s", 5.0))
        self.leitsatz = str((ki or {}).get("leitsatz", ""))
        # False = Kontrolllauf ohne die Möglichkeiten aus Phase 6 (Anlässe, Habe, Austausch, Versammlungen)
        self.gesellschaft = (ki or {}).get("gesellschaft", True) is not False
        # Zukünfte vom Gateway (gateway.Zukunft oder nachspiel.NachspielZukunft)
        self.ausstehend: dict[int, tuple[Any, int]] = {}
        self.rueckblicke: dict[int, Any] = {}
        self.rueckblick_personen: dict[int, list[int]] = {}  # über wen sich Meinungen ändern dürfen
        # woraus die KI wählt, was sie behält, und wann gefragt wurde (rueckblick.anwenden)
        self.rueckblick_heute: dict[int, tuple[list[Erinnerung], int]] = {}
        self.gespraeche = Gespraeche(gateway, ki)
        self.anlaesse = Anlaesse(gateway, ki)
        self.tausch = austausch.Tausch(gateway, ki)
        self.partnerschaften = familie.Partnerschaften(gateway, ki)
        self._welt: Welt | None = None  # für das Alter in modell_fuer, gesetzt in system()
        self.versammlungen = versammlung.Versammlungen(gateway, ki)
        self.feuerabend = feuer.Feuerabend(gateway, ki)

    def modell_fuer(self, b: Bewohner) -> str | None:
        modell = b.modell or self.gateway.standard
        if self._welt is not None and not kinder.ki_erlaubt(self._welt, b):
            return None  # Kleinkinder leben nach Regeln (Phase 8.4)
        return None if modell == KEINE_KI else modell

    def system(self, welt: Welt, zufall: random.Random) -> None:
        self._welt = welt
        welt.standardmodell = self.gateway.standard
        if self.gesellschaft:
            self.anlaesse.anmelden(welt)
        stunde = kalender.zeitpunkt(welt.tick, welt.ticks_pro_tag).stunde
        tag = welt.tick // welt.ticks_pro_tag
        if stunde == PLAN_STUNDE:
            if self.rueckblicke:
                self.gateway.warten(list(self.rueckblicke.values()), self.warten_s)
                self.einsammeln(welt)
            for b in sorted(welt.bewohner.values(), key=lambda x: x.id):
                modell = self.modell_fuer(b)
                if b.lebendig and modell and b.id not in self.ausstehend:
                    self.ausstehend[b.id] = (
                        self.gateway.einreichen(
                            tagesplan_anfrage(welt, b, self.leitsatz, self.gesellschaft), modell), tag)
        if stunde == WACH_STUNDE and self.ausstehend:
            self.gateway.warten([f for f, _ in self.ausstehend.values()], self.warten_s)
        self.einsammeln(welt)
        if self.gesellschaft:
            self.anlaesse.system(welt, self.modell_fuer)
            self.tausch.system(welt, self.modell_fuer)
            self.partnerschaften.system(welt, self.modell_fuer)
            self.versammlungen.system(welt, self.modell_fuer)
        self.gespraeche.system(welt, zufall, self.modell_fuer)
        if self.gesellschaft:  # vor dem Rückblick: er soll den Abend am Feuer schon kennen
            self.feuerabend.system(welt, self.modell_fuer)
        if stunde == rueckblick.RUECKBLICK_STUNDE:
            for b in sorted(welt.bewohner.values(), key=lambda x: x.id):
                modell = self.modell_fuer(b)
                if b.lebendig and modell and b.id not in self.rueckblicke:
                    welt.aufzeichnungen.setdefault("behalten_ab", welt.tick)  # ab jetzt wählt die KI
                    tagesgeschehen.bilanz(welt, b)
                    self.rueckblick_heute[b.id] = (rueckblick.heute_liste(welt, b), welt.tick)
                    self.rueckblicke[b.id] = self.gateway.einreichen(
                        rueckblick.rueckblick_anfrage(welt, b, self.leitsatz), modell)
                    self.rueckblick_personen[b.id] = rueckblick.personen_heute(welt, b)

    def einsammeln(self, welt: Welt) -> None:
        for bewohner_id in sorted(self.rueckblicke):  # feste Reihenfolge
            zukunft = self.rueckblicke[bewohner_id]
            if not zukunft.done():
                continue
            del self.rueckblicke[bewohner_id]
            b = welt.bewohner.get(bewohner_id)
            antwort = zukunft.result()
            personen = self.rueckblick_personen.pop(bewohner_id, None)
            heute, gefragt = self.rueckblick_heute.pop(bewohner_id, ([], None))
            if b is None or not b.lebendig or not antwort.erfolg:
                continue
            ergebnis = rueckblick.rueckblick_pruefen(welt, b, antwort.daten, personen, len(heute))
            if ergebnis is not None:
                rueckblick.anwenden(welt, b, ergebnis, heute, gefragt)
        heute = welt.tick // welt.ticks_pro_tag
        neue_plaene: list[tuple[Bewohner, Any]] = []
        for bewohner_id in sorted(self.ausstehend):  # feste Reihenfolge
            zukunft, tag = self.ausstehend[bewohner_id]
            if not zukunft.done():
                continue
            del self.ausstehend[bewohner_id]
            b = welt.bewohner.get(bewohner_id)
            antwort = zukunft.result()
            if b is None or not b.lebendig or tag != heute or not antwort.erfolg:
                continue  # zu spät, verstorben oder Fehler → Regeln
            daten = handlungen.ausbessern(welt, antwort.daten) if isinstance(antwort.daten, dict) else None
            plan = plan_pruefen(welt, b, daten, tag, self.gesellschaft)
            if plan is None or daten is None:
                continue
            b.plan = {**bauen.gemerktes(b.plan), **plan}
            if self.gesellschaft:
                versammlung.aus_antwort(welt, b, daten, teilnehmen=False)
                neue_plaene.append((b, daten))
                if (nicht := aemter.freigeben(welt, b, daten.get("freigeben"))):
                    plan["abgelehnt"] = b.plan["abgelehnt"] = " ".join(t for t in (plan["abgelehnt"], nicht) if t)
            if plan["gedanke"]:
                gedaechtnis.merken(welt, b, Erinnerung(
                    tick=welt.tick, art="gedanke", text=f"Ich dachte: „{plan['gedanke']}“",
                    wichtigkeit=3))
            if plan["vorhaben"]:
                gedaechtnis.merken(welt, b, Erinnerung(
                    tick=welt.tick, art="vorhaben", text=f"Ich hatte vor: {plan['vorhaben']}", wichtigkeit=3))
            if plan["abgelehnt"]:
                gedaechtnis.merken(welt, b, Erinnerung(
                    tick=welt.tick, art="abgelehnt", text=plan["abgelehnt"], wichtigkeit=4))
        for b, daten in neue_plaene:  # erst alle Ankündigungen, dann wer kommt
            versammlung.teilnehmen_aus(welt, b, daten)

    def abwarten(self, sekunden: float = 30.0) -> None:
        """Laufende Pläne und Rückblicke höchstens `sekunden` lang abwarten (ohne sie zu nutzen)."""
        self.gateway.warten([f for f, _ in self.ausstehend.values()] + list(self.rueckblicke.values()),
                            sekunden)

    def abschliessen(self, welt: Welt, sekunden: float = 30.0) -> None:
        """Vor dem Beenden, zwischen zwei Ticks: ausstehende Pläne und Rückblicke abwarten und
        noch nutzen – sonst wären sie bezahlt, aber verloren (der Abend-Rückblick vor 24 Uhr).
        Das Protokoll vermerkt sie als „zwischen zwei Ticks“ genutzt, damit das Nachspiel
        sie an derselben Stelle einsetzt. Laufende Gespräche verfallen."""
        self.abwarten(sekunden)
        self.gateway.zwischen = True
        try:
            self.einsammeln(welt)
        finally:
            self.gateway.zwischen = False
