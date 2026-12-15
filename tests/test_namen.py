"""Namen der Startbewohner (Dez. 2026: 75 je Geschlecht statt 25 – vorher hießen alle Welten gleich)."""

import pytest

from eden.config import DEFAULTS
from eden.simulation import namen
from eden.simulation.erschaffung import neue_welt


@pytest.mark.neue_namen
def test_startwerte_ergeben_verschiedene_namen():
    welten = [neue_welt({**DEFAULTS["welt"], "startwert": s, "bewohner": 12}) for s in (1, 2, 3)]
    namenslisten = [{b.name for b in w.bewohner.values()} for w in welten]
    assert all(len(n) == 12 for n in namenslisten)
    assert namenslisten[0] != namenslisten[1] != namenslisten[2]
    gemeinsam = namenslisten[0] & namenslisten[1] & namenslisten[2]
    assert len(gemeinsam) < 6  # bei 25 Namen je Geschlecht und 20 Bewohnern waren fast alle immer dabei


def test_listen_ohne_doppelte_und_getrennt_von_kindernamen():
    start = namen.WEIBLICH + namen.MAENNLICH
    kinder = namen.WEIBLICH_KINDER + namen.MAENNLICH_KINDER
    assert len(namen.WEIBLICH) == len(namen.MAENNLICH) == 75
    assert len(set(start)) == len(start) and not set(start) & set(kinder)
