"""card.py / card_check.py bilingual labels (card L####): each Chinese label also accepts its English term."""
import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import card  # noqa: E402
import card_check  # noqa: E402

AT = datetime(2026, 12, 2, 10, 0)


@pytest.mark.parametrize("ln", ["2026-12-01 10:00 接手：builder-L0001 上任", "2026-12-01 10:00 Took over: builder-L0001"])
def test_term_line_zh_en(ln):
    assert card.TERM_RE.match(ln)


@pytest.mark.parametrize("ln,live", [
    ("2026-12-01 10:00 使用者授權：push（至 2026-12-02 12:00）", True),
    ("2026-12-01 10:00 User grant: push (until 2026-12-02 12:00)", True),
    ("2026-12-01 10:00 使用者授權：push（至 2026-12-02 09:00）", False),
    ("2026-12-01 10:00 User grant: push (until 2026-12-02 09:00)", False),
])
def test_grant_live_zh_en(tmp_path, ln, live):
    assert card.grant_live(tmp_path, ln, AT) is live


@pytest.mark.parametrize("ln", ["使用者同意：註冊排程 AI-x", "User approved: register schedule AI-x"])
def test_consent_zh_en(ln):
    assert card.CONSENT_RE.search(ln)


@pytest.mark.parametrize("ln", ["- 可寫：`a/`", "- Writable: `a/`"])
def test_write_line_zh_en(ln):
    assert card.WRITE_RE.match(ln)


def test_brief_lines_zh_en(tmp_path):
    result = ("10:00 L0001 done: ok\n證據：abc1234\nEvidence: def5678\n沒做或做不到：無\nNot done: none\n"
              "待使用者定：A\nUser to decide: B\n其他行\nother line\n")
    c = {"state": {"Now": "x"}, "sections": {"Result": result}}
    rv = tmp_path / "L0001.md"
    rv.write_text("# r\n審查：過\nReview: pass\nnoise\n1. issue\n", encoding="utf-8", newline="\n")
    got = card.brief_lines(c, rv)
    for s in ("證據：abc1234", "Evidence: def5678", "Not done: none", "User to decide: B", "審查：過", "Review: pass", "1. issue"):
        assert s in got, s
    assert "其他行" not in got and "other line" not in got and "noise" not in got


@pytest.mark.parametrize("t,ret", [("退回：缺測試", True), ("rejected: missing tests", True),
                                   ("未退回", False), ("not rejected", False)])
def test_return_re_zh_en(t, ret):
    assert bool(card.RETURN_RE.search(t)) is ret


@pytest.mark.parametrize("t", ["審完", "收件", "reviewed", "accepted"])
def test_reviewed_re_zh_en(t):
    assert card.REVIEWED_RE.search(t)


@pytest.mark.parametrize("t", ["待使用者定 X", "等 L0123", "waiting on user", "waiting on L0123"])
def test_wait_re_zh_en(t):
    assert card_check.WAIT_RE.search(t)


@pytest.mark.parametrize("t", ["L0001 處置：已修", "L0001 不另開檢查卡", "L0001 resolved: fixed", "L0001 no check card"])
def test_dispose_re_zh_en(t):
    assert card_check.DISPOSE_RE.search(t)


@pytest.mark.parametrize("ln", ["2026-12-01 10:00 退回：缺測試", "2026-12-01 10:00 rejected: missing tests"])
def test_reject_log_zh_en(ln):
    assert any(k in ln for k in card_check.REJECT_LOG)
