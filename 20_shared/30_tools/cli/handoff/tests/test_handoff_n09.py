"""Card L#### D3: start refuses on a failed check unless --force; clean review failure goes to Open; per-line stamps."""
import itertools
import sys
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_handoff import C, T0, cardp, handoff, reply, root, run  # noqa: E402,F401  (root, cardp are fixtures)


@pytest.mark.strict_check
def test_start_refuses_failed_check_no_file_changed(root, cardp, capsys):
    before = cardp.read_bytes()
    assert run(root, "start", str(cardp), "--to", "s-new", "--apply") == 1
    o = capsys.readouterr().out
    assert "[handoff] FAIL 檢查未過：最後回覆檔不存在" in o and "未動檔" in o
    assert cardp.read_bytes() == before


@pytest.mark.strict_check
def test_start_refusal_before_release_prev(root, cardp, monkeypatch):
    C.main(["--root", str(root), "set", str(cardp), "--previous", "s-older", "--apply"])
    before = cardp.read_bytes()
    stops = []
    monkeypatch.setattr(handoff, "stop_session", lambda *a: stops.append(a) or 0)
    assert run(root, "start", str(cardp), "--to", "s-new", "--release-prev", "--apply") == 1
    assert cardp.read_bytes() == before and stops == []


@pytest.mark.strict_check
def test_start_force_passes_and_logs_reason(root, cardp, capsys):
    assert run(root, "start", str(cardp), "--to", "s-new", "--force", "使用者 10:00 下令先交", "--apply") == 0
    o = capsys.readouterr().out
    assert "[handoff] WARN 檢查未過：最後回覆檔不存在" in o
    c = C.read_card(cardp)
    assert c["head"]["owner"] == "s-new"
    log = c["sections"]["Log"]
    assert "交棒前檢查不過 1 項，--force 放行：使用者 10:00 下令先交" in log
    assert log.index("--force 放行") < log.index("交棒：s-old → s-new")


@pytest.mark.strict_check
def test_start_passing_check_needs_no_force(root, cardp):
    reply(root, "s-old", "10:00 交棒\n未提交：無\n")
    assert run(root, "start", str(cardp), "--to", "s-new", "--apply") == 0
    assert "--force" not in C.read_card(cardp)["sections"]["Log"]


def lead_card(root):
    assert C.main(["--root", str(root), "new", "--kind", "lead", "--title", "lead 卡", "--name", "lead-t", "--apply"]) == 0
    p = next(C.cards_dir(root).glob("*_lead-t.md"))
    C.main(["--root", str(root), "set", str(p), "--owner", "lead10", "--previous", "lead9", "--apply"])
    C.main(["--root", str(root), "state", str(p), "--open", "(1) 舊項", "--apply"])
    C.main(["--root", str(root), "log", str(p), "接手：lead9 上任（前任 lead8）", "--apply"])
    return p


def takeover(root, p, *extra):
    return run(root, "takeover", str(p), "--now", "n", "--next", "x", *extra)


@pytest.mark.parametrize("review", [lambda *a, **k: 1, "raise"])
def test_clean_review_failure_writes_open(root, monkeypatch, capsys, review):
    p = lead_card(root)
    if review == "raise":
        def review(*a, **k):
            raise RuntimeError("fake")
    monkeypatch.setattr(handoff, "load_review", lambda: SimpleNamespace(run=review))
    assert takeover(root, p, "--apply") == 0
    op = C.read_card(p)["state"]["Open"]
    assert op.startswith("(1) 舊項 乾淨審查 lead9 失敗（10:00，")
    assert "結束碼 1" in op or "RuntimeError" in op
    assert '--prev lead9 --since "2026-11-22 10:00" --until "2026-11-22 10:00" --apply' in op
    assert "已寫進卡的 Open" in capsys.readouterr().out


def test_clean_review_ok_leaves_open(root, monkeypatch):
    p = lead_card(root)
    monkeypatch.setattr(handoff, "load_review", lambda: SimpleNamespace(run=lambda *a, **k: 0))
    assert takeover(root, p, "--apply") == 0
    assert C.read_card(p)["state"]["Open"] == "(1) 舊項"


def test_clean_review_failure_dry_run_writes_nothing(root, monkeypatch):
    p = lead_card(root)
    before = p.read_bytes()
    monkeypatch.setattr(handoff, "load_review", lambda: SimpleNamespace(run=lambda *a, **k: 1))
    assert takeover(root, p) == 0
    assert p.read_bytes() == before


def test_takeover_lines_stamped_when_written(root, cardp, monkeypatch):
    run(root, "start", str(cardp), "--to", "s-new", "--apply")
    ticks = itertools.count()
    monkeypatch.setattr(C, "now", lambda: T0 + timedelta(minutes=next(ticks)))
    assert run(root, "takeover", str(cardp), "--now", "n", "--next", "x", "--apply") == 0
    log = C.read_card(cardp)["sections"]["Log"].split("\n")
    stamps = [ln[:16] for ln in log if ln[17:].startswith(("接手：s-new", "現況：n", "下一步：x"))]
    assert len(stamps) == 3 and len(set(stamps)) == 3 and stamps == sorted(stamps)
