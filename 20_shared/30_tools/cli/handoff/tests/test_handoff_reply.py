"""start takes --reply like check, so a session that cannot write records/raw hands off with a
draft in scratch; without it start still needs records/raw/<session>.last.md."""
import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import handoff  # noqa: E402

C = handoff.C
T0 = datetime(2026, 12, 6, 4, 30)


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
    monkeypatch.setattr(handoff, "handoff_limit", lambda root, role: 200000)
    return tmp_path


def run(root, *args):
    return handoff.main(["--root", str(root), *args])


def card(root):
    assert C.main(["--root", str(root), "new", "--kind", "task", "--title", "交棒", "--name", "h", "--apply"]) == 0
    p = next(C.cards_dir(root).glob("*_h.md"))
    C.main(["--root", str(root), "set", str(p), "--owner", "s-old", "--status", "doing", "--apply"])
    C.main(["--root", str(root), "state", str(p), "--now", "n", "--next", "x", "--apply"])
    return p


def draft(root):
    d = root / "20_shared" / "20_work" / "scratch" / "L0001"
    d.mkdir(parents=True)
    f = d / "last-reply.md"
    f.write_bytes("04:30 交棒｜測試：草稿\n未提交：無\n".encode("utf-8"))
    return f


@pytest.mark.strict_check
def test_start_without_reply_still_needs_records_raw(root, capsys):
    p = card(root)
    before = p.read_bytes()
    assert run(root, "start", str(p), "--to", "s-new", "--reason", "測試", "--apply") == 1
    o = capsys.readouterr().out
    assert "最後回覆檔不存在" in o and "s-old.last.md" in o
    assert "--reply <檔>" in o  # W03: hint for environments without a Stop hook
    assert p.read_bytes() == before


@pytest.mark.strict_check
def test_start_with_reply_draft_hands_off(root, capsys):
    p = card(root)
    f = draft(root)
    assert run(root, "start", str(p), "--to", "s-new", "--reason", "測試", "--reply", str(f), "--apply") == 0
    assert C.read_card(p)["head"]["owner"] == "s-new"
    assert not handoff.last_reply_path(root, "s-old").exists()


@pytest.mark.strict_check
def test_start_reply_missing_file_refused(root, capsys):
    p = card(root)
    before = p.read_bytes()
    miss = root / "nope.md"
    assert run(root, "start", str(p), "--to", "s-new", "--reason", "測試", "--reply", str(miss), "--apply") == 1
    assert "最後回覆檔不存在：%s" % miss in capsys.readouterr().out
    assert p.read_bytes() == before


def test_relative_reply_printed_absolute(root, monkeypatch, capsys):
    p = card(root)
    draft(root)
    monkeypatch.chdir(root)
    rel = "20_shared/20_work/scratch/L0001/last-reply.md"
    assert run(root, "check", str(p), "--reply", rel) == 0
    assert "--reply 絕對路徑：%s" % (root / rel) in capsys.readouterr().out
