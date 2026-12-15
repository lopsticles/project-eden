"""`eden ansicht holen`: gebauten 3D-Export aus dem Zweig ansicht-3d laden."""

import subprocess
from pathlib import Path

import pytest

from eden.server import ansicht3d


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)


@pytest.fixture
def quelle(tmp_path: Path) -> Path:
    """Ein Repository mit dem Zweig ansicht-3d, wie ihn CI anlegt."""
    repo = tmp_path / "quelle"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", ansicht3d.ZWEIG)
    (repo / "index.html").write_text("<title>Eden 3D</title>")
    (repo / "index.pck").write_bytes(b"GDPC")
    _git(repo, "add", ".")
    _git(repo, "-c", "user.name=CI", "-c", "user.email=ci@example.org", "commit", "-q", "-m", "Bau 1")
    return repo


@pytest.fixture
def klon(tmp_path: Path) -> Path:
    repo = tmp_path / "klon"
    repo.mkdir()
    _git(repo, "init", "-q")
    return repo


def test_holen_packt_aus_und_ersetzt_alten_stand(quelle, klon, tmp_path):
    ziel = tmp_path / "web3d"
    ziel.mkdir()
    (ziel / "alt.wasm").write_bytes(b"alt")
    stand = ansicht3d.holen(ziel, repo=klon, quelle=str(quelle))
    assert "Bau 1" in stand
    assert sorted(p.name for p in ziel.iterdir()) == ["index.html", "index.pck"]
    assert (ziel / "index.pck").read_bytes() == b"GDPC"
    assert not (tmp_path / "web3d.neu").exists()


def test_holen_ohne_git_repo_oder_zweig(quelle, tmp_path):
    with pytest.raises(ansicht3d.HolenFehler, match="kein Git-Repository"):
        ansicht3d.holen(tmp_path / "web3d", repo=tmp_path)
    leer = tmp_path / "leer"
    leer.mkdir()
    _git(leer, "init", "-q")
    klon = tmp_path / "k"
    klon.mkdir()
    _git(klon, "init", "-q")
    with pytest.raises(ansicht3d.HolenFehler, match="fetch"):
        ansicht3d.holen(tmp_path / "web3d", repo=klon, quelle=str(leer))
    assert not (tmp_path / "web3d").exists()
