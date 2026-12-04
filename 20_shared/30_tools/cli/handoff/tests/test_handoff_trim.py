"""Tests for handoff.py start trimming the lead card Log (card L####)."""
import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import handoff  # noqa: E402

C = handoff.C
DECISIONS = ["2026-11-22 12:46 使用者：舊決定甲。"]
LOG = [
    "2026-11-22 12:00 建卡",
    "  續行屬於上一行",
    "2026-11-23 01:59 接手：lead2 上任（前任 lead）",
    "2026-11-23 02:00 lead2 的進度",
    "2026-11-23 13:17 接手：lead3 上任（前任 lead2）",
    "2026-11-23 13:20 lead3 的進度",
]


def card_text(kind):
    return ("---\ntype: Card\nid: L0001\ntitle: t\nkind: {k}\nstatus: doing\ndrive: auto\nowner: lead3\nprevious:\n"
            "tier: strong/medium\nrules: []\nrules_ref: []\ncreated: 2026-11-22\n---\n## Goal\n\n## Done when\n\n"
            "## Scope\n\n## State\n- Now: x\n- Next: y\n- Waiting:\n- Open:\n- Running:\n- Notes:\n## Decisions\n{d}\n"
            "## Log\n{l}\n## Result\n").format(k=kind, d="\n".join(DECISIONS), l="\n".join(LOG))


@pytest.fixture()
def root(tmp_path, monkeypatch):
    (tmp_path / "10_rulebook").mkdir()
    (tmp_path / "20_shared" / "20_work" / "cards").mkdir(parents=True)
    monkeypatch.delenv("AI_ROOT", raising=False)
    monkeypatch.setattr(C, "now", lambda: datetime(2026, 11, 24, 2, 30))
    monkeypatch.setattr(handoff, "git_dirty", lambda root: [])
    return tmp_path


def every(monkeypatch, n):
    real = C.load_setting
    monkeypatch.setattr(C, "load_setting",
                        lambda root, key, default: n if key == C.CLEANUP_EVERY_KEY else real(root, key, default))


def make(root, kind="lead"):
    p = C.cards_dir(root) / "L0001_lead.md"
    p.write_text(card_text(kind), encoding="utf-8", newline="\n")
    return p


def hist(root):
    return C.cards_dir(root) / "history" / "_L0001_lead.md"


def test_start_apply_trims_before_outgoing_term(root, monkeypatch, capsys):
    every(monkeypatch, 1)
    p = make(root)
    assert handoff.main(["--root", str(root), "start", str(p), "--to", "lead4", "--apply"]) == 0
    c = C.read_card(p)
    log = c["sections"]["Log"]
    assert "接手：lead3 上任" in log and "lead3 的進度" in log
    assert "lead2 的進度" not in log and "建卡" not in log
    assert C.TRIM_MARK in log and "交棒：lead3 → lead4" in log
    assert log.index(C.TRIM_MARK) < log.index("交棒：lead3 → lead4")
    assert "舊決定甲" in c["sections"]["Decisions"]
    h = hist(root).read_text(encoding="utf-8")
    for ln in LOG[:4]:
        assert ln in h
    assert "lead3 的進度" not in h
    o = capsys.readouterr().out
    assert "留 2026-11-23 13:17 起" in o and "launch.py" in o


def test_start_dry_run_reports_count_no_write(root, monkeypatch, capsys):
    every(monkeypatch, 1)
    p = make(root)
    before = p.read_bytes()
    assert handoff.main(["--root", str(root), "start", str(p), "--to", "lead4"]) == 0
    assert p.read_bytes() == before
    assert not hist(root).exists()
    assert "乾跑：會搬 4 行" in capsys.readouterr().out


def test_start_skips_below_setting(root, monkeypatch, capsys):
    every(monkeypatch, 5)
    p = make(root)
    assert handoff.main(["--root", str(root), "start", str(p), "--to", "lead4", "--apply"]) == 0
    assert "建卡" in C.read_card(p)["sections"]["Log"]
    assert not hist(root).exists()
    assert "未達" in capsys.readouterr().out


def test_start_task_card_not_trimmed(root, monkeypatch):
    every(monkeypatch, 1)
    p = make(root, kind="task")
    assert handoff.main(["--root", str(root), "start", str(p), "--to", "w2", "--apply"]) == 0
    assert "建卡" in C.read_card(p)["sections"]["Log"]
    assert not hist(root).exists()


def test_start_no_term_line_skips(root, monkeypatch, capsys):
    every(monkeypatch, 1)
    p = make(root)
    assert handoff.main(["--root", str(root), "start", str(p), "--to", "lead4", "--as", "leadX", "--apply"]) == 0
    assert "建卡" in C.read_card(p)["sections"]["Log"]
    assert "沒有「接手：leadX 上任」" in capsys.readouterr().out


def test_term_start_picks_last():
    c = {"sections": {"Log": "2026-11-23 01:00 接手：a 上任\n2026-11-24 01:00 接手：a 上任\n"}}
    assert handoff.term_start(c, "a") == "2026-11-24 01:00"
    assert handoff.term_start(c, "b") is None
