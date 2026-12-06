"""I10: card.py find_root warns when AI_ROOT points somewhere other than the root found from the file location."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import card  # noqa: E402


def make_root(p: Path) -> Path:
    (p / "10_rulebook").mkdir(parents=True)
    (p / "20_shared" / "x").mkdir(parents=True)
    return p


def test_ai_root_differs_warns(tmp_path, monkeypatch, capsys):
    here = make_root(tmp_path / "new")
    other = make_root(tmp_path / "old")
    monkeypatch.setenv("AI_ROOT", str(other))
    assert card.find_root(here / "20_shared" / "x") == other
    o = capsys.readouterr().out
    assert "[card] WARN 環境變數 AI_ROOT" in o and str(here) in o


def test_ai_root_same_no_warn(tmp_path, monkeypatch, capsys):
    here = make_root(tmp_path / "new")
    monkeypatch.setenv("AI_ROOT", str(here))
    assert card.find_root(here / "20_shared" / "x") == here
    assert "WARN" not in capsys.readouterr().out


def test_no_ai_root_walks_up(tmp_path, monkeypatch, capsys):
    here = make_root(tmp_path / "new")
    monkeypatch.delenv("AI_ROOT", raising=False)
    assert card.find_root(here / "20_shared" / "x") == here
    assert capsys.readouterr().out == ""
