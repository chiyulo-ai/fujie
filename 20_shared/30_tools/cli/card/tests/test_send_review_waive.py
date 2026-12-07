"""Rule 4b of the stop gate asked for a check card right after `send-review` because the reviewer had not written its
review file yet. A 送審 Log line after the last reject waives it like the file does, for review_wait minutes.
Usage: python -m pytest -p no:cacheprovider -q 20_shared/30_tools/cli/card/tests/test_send_review_waive.py"""
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import card  # noqa: E402
import card_check  # noqa: E402
from test_card_check import PARTIAL, checks_json, waived_by_id, worker_card  # noqa: E402
from test_flow import launcher, lead, root, ss  # noqa: E402,F401

SENT = datetime(2026, 12, 7, 14, 31)
SEND = "2026-12-07 14:31 送審（reviewer-{cid}）：結果檔 20_shared/20_work/cards/reviews/{cid}.md"
WAIT = timedelta(minutes=card_check.REVIEW_WAIT_DEFAULT)


def at(monkeypatch, when):
    monkeypatch.setattr(card, "now", lambda: when)


@pytest.fixture
def sent_card(root, lead, launcher, ss):
    t, cid, _ = worker_card(root, lead, launcher, result=PARTIAL)
    card.edit_card(t, lambda ct: ct.append("Log", SEND.format(cid=cid)), True)
    return cid


def test_default_wait_value():
    assert card_check.REVIEW_WAIT_KEY == "common.card.review_wait_minutes"
    assert card_check.REVIEW_WAIT_DEFAULT == 60


def test_send_review_line_waives_before_review_file(root, lead, launcher, ss, capsys, monkeypatch):
    at(monkeypatch, datetime(2026, 12, 7, 14, 55))
    t, cid, _ = worker_card(root, lead, launcher, result=PARTIAL)
    assert [x["id"] for x in checks_json(root, capsys)["need"]] == [cid]
    card.edit_card(t, lambda ct: ct.append("Log", SEND.format(cid=cid)), True)
    res = checks_json(root, capsys)
    assert res["need"] == [] and waived_by_id(res)[cid] == "已送審"


def test_send_review_before_reject_does_not_waive_next_round(root, lead, launcher, ss, capsys, monkeypatch):
    at(monkeypatch, datetime(2026, 12, 7, 14, 55))
    t, cid, _ = worker_card(root, lead, launcher, result=PARTIAL)
    card.edit_card(t, lambda ct: (ct.append("Log", SEND.format(cid=cid)),
                                  ct.append("Log", "2026-12-07 14:40 退回：補測試")), True)
    res = checks_json(root, capsys)
    assert [x["id"] for x in res["need"]] == [cid] and cid not in waived_by_id(res)
    card.edit_card(t, lambda ct: ct.append("Log", "2026-12-07 14:50 送審（reviewer-x）：結果檔 r.md"), True)
    assert waived_by_id(checks_json(root, capsys))[cid] == "已送審"


def test_within_wait_waives(root, sent_card, monkeypatch, capsys):
    at(monkeypatch, SENT + WAIT)
    res = checks_json(root, capsys)
    assert res["need"] == [] and waived_by_id(res)[sent_card] == "已送審"


def test_expired_without_review_file_not_waived(root, sent_card, monkeypatch, capsys):
    at(monkeypatch, SENT + WAIT + timedelta(minutes=1))
    res = checks_json(root, capsys)
    assert [x["id"] for x in res["need"]] == [sent_card] and sent_card not in waived_by_id(res)


def test_expired_with_review_file_waives(root, sent_card, monkeypatch, capsys):
    at(monkeypatch, SENT + WAIT + timedelta(minutes=1))
    rv = root / card_check.REVIEW_DIR_REL / f"{sent_card}.md"
    rv.parent.mkdir(parents=True, exist_ok=True)
    rv.write_text("ok\n", encoding="utf-8", newline="\n")
    res = checks_json(root, capsys)
    assert res["need"] == [] and waived_by_id(res)[sent_card] == "已開 reviewer"
