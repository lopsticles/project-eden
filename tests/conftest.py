import pytest


@pytest.fixture(autouse=True)
def _ohne_persoenliche_einstellungen(tmp_path, monkeypatch):
    """Tests laufen in einem leeren Ordner – nie mit config.toml/config.local.toml des Nutzers
    (dort können Schlüssel stehen oder Einstellungen, die Tests verfälschen)."""
    monkeypatch.chdir(tmp_path)


# Die Namen der ersten 25+25 – viele Tests sprechen Bewohner der Startwelt 4711 mit Namen an
# (Berta = 6, Alrik = 17 …). Seit Dez. 2026 gibt es mehr Namen; test_erschaffung prüft die neuen.
ALTE_WEIBLICH = (
    "Adelheid", "Agnes", "Alheit", "Berta", "Brunhild", "Christina", "Elsbeth", "Emma",
    "Gerda", "Gisela", "Greta", "Hedwig", "Hildegard", "Ida", "Irmgard", "Jutta",
    "Kunigunde", "Liesel", "Margarete", "Mechthild", "Ottilie", "Richardis", "Sophia",
    "Ursula", "Walburga",
)
ALTE_MAENNLICH = (
    "Albrecht", "Alrik", "Arnold", "Bernhard", "Bertold", "Cedric", "Dietrich", "Eberhard",
    "Eckhart", "Friedrich", "Gerold", "Gottfried", "Hartmut", "Heinrich", "Konrad",
    "Leopold", "Lothar", "Ludwig", "Otto", "Rudolf", "Siegfried", "Ulrich", "Volker",
    "Walther", "Wolfram",
)


@pytest.fixture(autouse=True)
def _alte_namen(request, monkeypatch):
    if "neue_namen" in request.keywords:
        return
    from eden.simulation import erschaffung
    monkeypatch.setattr(erschaffung, "WEIBLICH", ALTE_WEIBLICH)
    monkeypatch.setattr(erschaffung, "MAENNLICH", ALTE_MAENNLICH)
