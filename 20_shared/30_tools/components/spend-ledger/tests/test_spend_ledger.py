"""test_spend_ledger
用途：spend_ledger 的測試：上限內放行並記預留、超過拒送且不寫帳、結算取代預留、跨月不算、壞行與缺上限拒送。
用法：python -m pytest -p no:cacheprovider -q 20_shared/30_tools/components/spend-ledger/tests
結束碼：pytest 慣例
"""
import json
import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import spend_ledger as SL  # noqa: E402

NOW = datetime(2026, 11, 28, 2, 30)


@pytest.fixture()
def root(tmp_path):
    q = tmp_path / SL.QUOTA_REL
    q.parent.mkdir(parents=True)
    q.write_text(json.dumps({"entries": [{"id": SL.CAP_ID, "value": 95}]}), encoding="utf-8")
    return tmp_path


def rows(root):
    return SL.load(SL.ledger_path(root))


def seed(root, *items):
    p = SL.ledger_path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("".join(json.dumps(x) + "\n" for x in items), encoding="utf-8")


def test_month_cap_reads_setting(root):
    assert SL.month_cap(root) == 95.0


@pytest.mark.parametrize("value", [None, 0, -1, "95", True])
def test_month_cap_none_when_unusable(tmp_path, value):
    q = tmp_path / SL.QUOTA_REL
    q.parent.mkdir(parents=True)
    q.write_text(json.dumps({"entries": [{"id": SL.CAP_ID, "value": value}]}), encoding="utf-8")
    assert SL.month_cap(tmp_path) is None
    assert SL.month_cap(tmp_path / "nowhere") is None


def test_reserve_under_cap_passes_and_records(root):
    seed(root, {"ts": "2026-11-01T00:00:00", "kind": "reserve", "id": "a", "usd": 50})
    ok, rid, msg = SL.reserve(root, "brainstorm", 2.0, 95.0, "x", now=NOW)
    assert ok and rid
    assert "已花 $50.0000" in msg
    last = rows(root)[-1]
    assert (last["kind"], last["id"], last["tool"], last["usd"]) == ("reserve", rid, "brainstorm", 2.0)
    assert not SL.ledger_path(root).with_name("api-spend.jsonl.lock").exists()


def test_reserve_over_cap_refuses_without_writing(root):
    seed(root, {"ts": "2026-11-01T00:00:00", "kind": "reserve", "id": "a", "usd": 94})
    before = SL.ledger_path(root).read_bytes()
    ok, rid, msg = SL.reserve(root, "clean-review", 1.5, 95.0, now=NOW)
    assert (ok, rid) == (False, "")
    assert "超過月上限 $95" in msg and "已花 $94.0000" in msg
    assert SL.ledger_path(root).read_bytes() == before


def test_exactly_at_cap_passes(root):
    seed(root, {"ts": "2026-11-01T00:00:00", "kind": "reserve", "id": "a", "usd": 90})
    assert SL.reserve(root, "t", 5.0, 95.0, now=NOW)[0]


def test_settle_replaces_reserve(root):
    ok, rid, _ = SL.reserve(root, "t", 90.0, 95.0, now=NOW)
    assert SL.reserve(root, "t", 10.0, 95.0, now=NOW)[0] is False
    assert SL.settle(root, rid, 1.0, now=NOW) == ""
    assert SL.month_spent(rows(root), "2026-11") == 1.0
    assert SL.reserve(root, "t", 10.0, 95.0, now=NOW)[0]


def test_other_month_and_vendor_not_counted(root):
    seed(root, {"ts": "2026-10-31T23:59:00", "kind": "reserve", "id": "old", "usd": 94},
         {"ts": "2026-11-02T00:00:00", "kind": "reserve", "id": "oa", "vendor": "openai", "usd": 94})
    assert SL.reserve(root, "t", 90.0, 95.0, now=NOW)[0]


def test_bad_line_refuses(root):
    p = SL.ledger_path(root)
    p.parent.mkdir(parents=True)
    p.write_text("{not json\n", encoding="utf-8")
    ok, _, msg = SL.reserve(root, "t", 0.1, 95.0, now=NOW)
    assert not ok and "讀不懂" in msg


def test_missing_cap_refuses(root):
    ok, _, msg = SL.reserve(root, "t", 0.1, None, now=NOW)
    assert not ok and SL.CAP_ID in msg
    assert not SL.ledger_path(root).exists()


def test_held_lock_refuses(root, monkeypatch):
    monkeypatch.setattr(SL, "LOCK_WAIT_S", 0.1)
    lock = Path(str(SL.ledger_path(root)) + ".lock")
    lock.parent.mkdir(parents=True)
    lock.write_text("", encoding="utf-8")
    ok, _, msg = SL.reserve(root, "t", 0.1, 95.0, now=NOW)
    assert not ok and "鎖" in msg
    assert "寫不進" in SL.settle(root, "abc", 1.0, now=NOW)


def test_stale_lock_is_taken_over(root, monkeypatch):
    import os
    lock = Path(str(SL.ledger_path(root)) + ".lock")
    lock.parent.mkdir(parents=True)
    lock.write_text("", encoding="utf-8")
    old = lock.stat().st_mtime - SL.LOCK_STALE_S - 5
    os.utime(lock, (old, old))
    assert SL.reserve(root, "t", 0.1, 95.0, now=NOW)[0]


def test_settle_without_id_is_noop(root):
    assert SL.settle(root, "", 1.0) == ""
    assert not SL.ledger_path(root).exists()


def test_constants():
    assert SL.LEDGER_REL == "20_shared/20_work/usage/api-spend.jsonl"
    assert SL.QUOTA_REL == "10_rulebook/50_settings/common/quota.json"
    assert SL.CAP_ID == "common.quota.api_month_cap_usd"
    assert (SL.LOCK_WAIT_S, SL.LOCK_STALE_S) == (10.0, 120.0)
