"""Card L#### D2a: --as left out defaults to the owner of a lead --card; other cards still refuse."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import session_stop as S  # noqa: E402

C = S.C


@pytest.fixture()
def root(tmp_path, monkeypatch):
    (tmp_path / "10_rulebook").mkdir()
    (tmp_path / "20_shared" / "20_work" / "cards").mkdir(parents=True)
    monkeypatch.setenv("AI_MACHINE", "testbox")
    return tmp_path


@pytest.fixture()
def seen(monkeypatch):
    got = []
    monkeypatch.setattr(S, "stop", lambda a, root: got.append(a.as_) or 0)
    monkeypatch.setattr(S, "stop_many", lambda a, root: got.append(a.as_) or 0)
    return got


def card(root, kind, name, owner):
    C.main(["--root", str(root), "new", "--kind", kind, "--title", "t", "--name", name, "--apply"])
    p = next(C.cards_dir(root).glob(f"*_{name}.md"))
    if owner:
        C.main(["--root", str(root), "set", str(p), "--owner", owner, "--apply"])
    return p


def test_default_as_is_lead_owner(root, seen, capsys):
    p = card(root, "lead", "lead", "lead48")
    assert S.main(["--name", "builder-L1", "--card", str(p), "--root", str(root)]) == 0
    assert seen == ["lead48"]
    assert "取 lead 卡 owner：lead48" in capsys.readouterr().out


def test_default_as_batch(root, seen):
    p = card(root, "lead", "lead", "lead48")
    assert S.main(["--all-closed-cards", "--card", str(p), "--root", str(root)]) == 0
    assert seen == ["lead48"]


def test_explicit_as_wins(root, seen):
    p = card(root, "lead", "lead", "lead48")
    assert S.main(["--name", "x", "--card", str(p), "--as", "lead47", "--root", str(root)]) == 0
    assert seen == ["lead47"]


@pytest.mark.parametrize("kind,owner", [("task", "builder-L1"), ("lead", "")])
def test_refuses_without_lead_owner(root, seen, capsys, kind, owner):
    p = card(root, kind, "lead-c" if kind == "lead" else "c", owner)
    assert S.main(["--name", "x", "--card", str(p), "--root", str(root)]) == 1
    assert seen == [] and "STOP 拒：--as 沒給" in capsys.readouterr().out
