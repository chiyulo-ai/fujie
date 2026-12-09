"""Card L####: `handoff.py start --user-order "HH:mm ..."` skips the standby-minutes and evidence checks."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_handoff_n06 import handed, root, run, stops  # noqa: E402,F401

import handoff  # noqa: E402

C = handoff.C


def texts(p):
    return [t for _, t in C.log_lines(C.read_card(p))]


def test_user_order_passes_unmet_wait_and_evidence(root, monkeypatch, stops):
    p = handed(root, monkeypatch, evidence=False, minutes=5)
    assert run(root, "start", str(p), "--to", "s-3", "--release-prev",
               "--user-order", "10:15 立即交棒", "--apply") == 0
    h = C.read_card(p)["head"]
    assert h["owner"] == "s-3" and h["previous"] == "s-new"
    assert stops == [("s-old", "s-new", "s-new")]
    t = texts(p)
    assert any(x == "放行關前任：s-old（使用者 10:15 下令立即交棒）" for x in t)
    assert t[-1].startswith("交棒：s-new → s-3")


def test_user_order_implies_release_prev(root, monkeypatch, stops):
    p = handed(root, monkeypatch, evidence=False, minutes=5)
    assert run(root, "start", str(p), "--to", "s-3", "--user-order", "9:05 現在交棒", "--apply") == 0
    assert any("使用者 09:05 下令立即交棒" in x for x in texts(p))


def test_without_user_order_still_refused(root, monkeypatch, stops, capsys):
    p = handed(root, monkeypatch, evidence=False, minutes=5)
    before = p.read_bytes()
    capsys.readouterr()
    assert run(root, "start", str(p), "--to", "s-3", "--release-prev", "--apply") == 1
    o = capsys.readouterr().out
    assert "未滿 20 分" in o and "證據" in o
    assert '[handoff] WARN 使用者已下令立即交棒：同一指令加 --user-order "HH:mm 原話摘要"' in o
    assert p.read_bytes() == before and stops == []


def test_reclaim_only_refusal_has_no_user_order_hint(root, monkeypatch, stops, capsys):
    p = handed(root, monkeypatch, evidence=True, minutes=30)
    C.main(["--root", str(root), "log", str(p), f"{handoff.RECLAIM}：s-old 收回；測試", "--apply"])
    capsys.readouterr()
    assert run(root, "start", str(p), "--to", "s-3", "--release-prev", "--apply") == 1
    assert "--user-order" not in capsys.readouterr().out


def test_user_order_dry_run_writes_nothing(root, monkeypatch, stops, capsys):
    p = handed(root, monkeypatch, evidence=False, minutes=5)
    before = p.read_bytes()
    capsys.readouterr()
    assert run(root, "start", str(p), "--to", "s-3", "--release-prev", "--user-order", "10:15 立即交棒") == 0
    o = capsys.readouterr().out
    assert "使用者 10:15 下令立即交棒" in o and "乾跑" in o
    assert p.read_bytes() == before and stops == []


def test_user_order_keeps_reclaim_check(root, monkeypatch, stops):
    p = handed(root, monkeypatch, evidence=False, minutes=5)
    C.main(["--root", str(root), "log", str(p), f"{handoff.RECLAIM}：s-old 收回；測試", "--apply"])
    before = p.read_bytes()
    assert run(root, "start", str(p), "--to", "s-3", "--user-order", "10:15 立即交棒", "--apply") == 1
    assert p.read_bytes() == before and stops == []


@pytest.mark.parametrize("bad", ["立即交棒", "25:00 x", "10:60 x", "10:155 x"])
def test_user_order_needs_hhmm(root, monkeypatch, stops, bad):
    p = handed(root, monkeypatch, evidence=False, minutes=5)
    before = p.read_bytes()
    assert run(root, "start", str(p), "--to", "s-3", "--user-order", bad, "--apply") == 1
    assert p.read_bytes() == before and stops == []


@pytest.mark.parametrize("arg,want", [(None, ""), ("10:15 x", "10:15"), ("7:30", "07:30"), (" 23:59 y", "23:59")])
def test_user_order_time(arg, want):
    assert handoff.user_order_time(arg) == want
