"""start releases the predecessor by default (gone process is SKIP), prints the evidence line,
reads Next from a file with a length check, and needs --reason below the handoff threshold."""
import argparse
import importlib.util
import json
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


def status(root, session, tokens):
    d = handoff.sessions_dir(root)
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{session}.status.json").write_text(json.dumps({"session": session, "context_tokens": tokens}),
                                             encoding="utf-8")


def handed(root, monkeypatch, evidence=True):
    p = card(root)
    assert run(root, "start", str(p), "--to", "s-new", "--apply") == 0
    assert run(root, "takeover", str(p), "--now", "a", "--next", "b", "--apply") == 0
    monkeypatch.setattr(C, "now", lambda: T0 + timedelta(minutes=25))
    if evidence:
        C.main(["--root", str(root), "log", str(p), "測試過（證據：abc123）", "--apply"])
    return p


def real_stop_no_process(monkeypatch):
    """handoff.stop_session with the real session_stop.stop, but an empty process list (predecessor gone)."""
    def fake(root, name, card, caller):
        sys.modules.setdefault("card", C)
        spec = importlib.util.spec_from_file_location("ai_session_stop_t", handoff.stop_path())
        ss = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ss)
        a = argparse.Namespace(name=name, card=str(card), as_=caller, apply=True)
        return ss.stop(a, root, lister=lambda: [], killer=lambda procs, pid: None, self_pid=1)
    monkeypatch.setattr(handoff, "stop_session", fake)


def test_d1_gone_predecessor_skip_and_start_goes_on(root, monkeypatch, capsys):
    p = handed(root, monkeypatch)
    real_stop_no_process(monkeypatch)
    capsys.readouterr()
    assert run(root, "start", str(p), "--to", "s-3", "--apply") == 0
    o = capsys.readouterr().out
    assert "[session-stop] SKIP s-old 的行程已不在" in o
    h = C.read_card(p)["head"]
    assert h["owner"] == "s-3" and h["previous"] == "s-new"


def test_d1_missing_evidence_prints_whole_line(root, monkeypatch, capsys):
    p = handed(root, monkeypatch, evidence=False)
    monkeypatch.setattr(handoff, "stop_session", lambda *a: pytest.fail("must not stop"))
    before = p.read_bytes()
    capsys.readouterr()
    assert run(root, "start", str(p), "--to", "s-3", "--apply") == 1
    o = capsys.readouterr().out
    line = next(ln for ln in o.splitlines() if ln.startswith("python ") and " log " in ln)
    assert "card.py" in line and p.as_posix() in line and handoff.EVIDENCE_TEMPLATE in line and line.endswith("--apply")
    assert p.read_bytes() == before


def test_d2_next_from_file_and_over_limit(root, tmp_path, capsys):
    p = card(root)
    long = tmp_path / "long.txt"
    long.write_text("長" * 601, encoding="utf-8")
    before = p.read_bytes()
    assert run(root, "start", str(p), "--to", "s-new", "--next-from", str(long), "--apply") == 1
    o = capsys.readouterr().out
    assert "FAIL" in o and "601 字" in o and "上限 600" in o and "未動檔" in o
    assert p.read_bytes() == before
    ok = tmp_path / "next.txt"
    ok.write_text("跑測試\n再交件\n", encoding="utf-8")
    assert run(root, "start", str(p), "--to", "s-new", "--next-from", str(ok), "--apply") == 0
    c = C.read_card(p)
    assert c["state"]["Next"].strip() == "跑測試 再交件" and c["head"]["owner"] == "s-new"


def test_d3_under_threshold_needs_reason(root, capsys):
    p = card(root)
    status(root, "s-old", 50000)
    before = p.read_bytes()
    assert run(root, "start", str(p), "--to", "s-new", "--apply") == 1
    o = capsys.readouterr().out
    assert "WARN" in o and "50,000" in o and "200,000" in o and "--reason" in o
    assert p.read_bytes() == before
    assert run(root, "start", str(p), "--to", "s-new", "--reason", "卡已結，換人接下一張", "--apply") == 0
    texts = [t for _, t in C.log_lines(C.read_card(p))]
    assert any(t.startswith("未到門檻交棒：") and "卡已結，換人接下一張" in t for t in texts)


def test_d3_at_threshold_no_reason_needed(root, capsys):
    p = card(root)
    status(root, "s-old", 200000)
    assert run(root, "start", str(p), "--to", "s-new", "--apply") == 0
