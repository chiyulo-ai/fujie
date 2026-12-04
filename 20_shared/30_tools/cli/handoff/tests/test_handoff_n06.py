"""Card L#### D1-3: `handoff.py start --release-prev` releases and closes a standby predecessor in the same call."""
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import handoff  # noqa: E402

C = handoff.C
T0 = datetime(2026, 11, 22, 10, 0)


@pytest.fixture()
def root(tmp_path, monkeypatch):
    (tmp_path / "10_rulebook").mkdir()
    (tmp_path / "20_shared" / "20_work" / "cards").mkdir(parents=True)
    monkeypatch.setenv("AI_MACHINE", "testbox")
    monkeypatch.setattr(C, "now", lambda: T0)
    monkeypatch.setattr(handoff, "git_dirty", lambda root: [])
    monkeypatch.setattr(handoff, "PROJECTS", tmp_path / "projects")
    monkeypatch.setattr(handoff, "USAGE_SCREEN", tmp_path / "no_usage_screen.py")
    monkeypatch.setattr(handoff, "ARCHIVE_PY", tmp_path / "no_archive.py")
    return tmp_path


@pytest.fixture()
def stops(monkeypatch):
    calls = []

    def fake(root, name, card, caller):
        calls.append((name, caller, C.read_card(card)["head"].get("owner")))
        return 0
    monkeypatch.setattr(handoff, "stop_session", fake)
    return calls


def run(root, *args):
    return handoff.main(["--root", str(root), *args])


def handed(root, monkeypatch, evidence=True, minutes=25):
    """Card with s-new owner, s-old standby, takeover done; time moved past the standby minimum."""
    assert C.main(["--root", str(root), "new", "--kind", "task", "--title", "交棒", "--name", "h", "--apply"]) == 0
    p = next(C.cards_dir(root).glob("*_h.md"))
    C.main(["--root", str(root), "set", str(p), "--owner", "s-old", "--status", "doing", "--apply"])
    C.main(["--root", str(root), "state", str(p), "--now", "n", "--next", "x", "--apply"])
    assert run(root, "start", str(p), "--to", "s-new", "--apply") == 0
    assert run(root, "takeover", str(p), "--now", "a", "--next", "b", "--apply") == 0
    monkeypatch.setattr(C, "now", lambda: T0 + timedelta(minutes=minutes))
    if evidence:
        C.main(["--root", str(root), "log", str(p), "測試過（證據：abc123）", "--apply"])
    return p


def test_release_prev_does_release_stop_and_start(root, monkeypatch, stops, capsys):
    p = handed(root, monkeypatch)
    capsys.readouterr()
    assert run(root, "start", str(p), "--to", "s-3", "--release-prev", "--apply") == 0
    h = C.read_card(p)["head"]
    assert h["owner"] == "s-3" and h["previous"] == "s-new"
    # session closed while s-new still owned the card, after the release line was written
    assert stops == [("s-old", "s-new", "s-new")]
    texts = [t for _, t in C.log_lines(C.read_card(p))]
    assert any(t.startswith("放行關前任：s-old") for t in texts)
    assert texts[-1].startswith("交棒：s-new → s-3")


def test_release_prev_dry_run_writes_nothing(root, monkeypatch, stops):
    p = handed(root, monkeypatch)
    before = p.read_bytes()
    assert run(root, "start", str(p), "--to", "s-3", "--release-prev") == 0
    assert p.read_bytes() == before and stops == []


def test_release_prev_refused_when_conditions_unmet(root, monkeypatch, stops, capsys):
    p = handed(root, monkeypatch, evidence=False, minutes=5)
    before = p.read_bytes()
    capsys.readouterr()
    assert run(root, "start", str(p), "--to", "s-3", "--release-prev", "--apply") == 1
    o = capsys.readouterr().out
    assert "未滿 20 分" in o and "證據" in o and "未動檔" in o
    assert p.read_bytes() == before and stops == []


def test_release_prev_stop_failure_stops_before_start(root, monkeypatch, capsys):
    p = handed(root, monkeypatch)
    monkeypatch.setattr(handoff, "stop_session", lambda *a: 1)
    capsys.readouterr()
    assert run(root, "start", str(p), "--to", "s-3", "--release-prev", "--apply") == 2
    o = capsys.readouterr().out
    assert "接著做" in o and "--name s-old" in o
    h = C.read_card(p)["head"]
    assert h["owner"] == "s-new" and h["previous"] == ""


def test_without_flag_prints_both_commands(root, monkeypatch, stops, capsys):
    p = handed(root, monkeypatch)
    before = p.read_bytes()
    capsys.readouterr()
    assert run(root, "start", str(p), "--to", "s-3", "--apply") == 1
    o = capsys.readouterr().out
    assert "handoff.py\" release" in o and "session_stop.py" in o and "--as s-new" in o
    assert p.read_bytes() == before
