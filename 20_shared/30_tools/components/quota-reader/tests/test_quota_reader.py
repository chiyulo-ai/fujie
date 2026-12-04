# Tests for quota_reader: fixtures are built under tmp_path only (te-02).
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import quota_reader as QR  # noqa: E402

NOW = datetime(2026, 11, 28, 3, 30)


def ep(dt):
    return dt.timestamp()


def test_constants():
    assert QR.QUOTA_REL == "20_shared/20_work/usage/quota.json"
    assert QR.QUOTA_WINDOW_LENGTH == {"five_hour": timedelta(hours=5), "seven_day": timedelta(days=7)}


def test_quota_path(tmp_path):
    assert QR.quota_path(tmp_path) == tmp_path / "20_shared" / "20_work" / "usage" / "quota.json"


@pytest.mark.parametrize("raw,want", [
    ('{"five_hour": {"used_percentage": 5}}', {"five_hour": {"used_percentage": 5}}),
    ('﻿{"a": 1}', {"a": 1}),
    ("[1, 2]", None),
    ("{not json", None),
    ('"x"', None),
])
def test_read_quota(tmp_path, raw, want):
    p = tmp_path / "quota.json"
    p.write_text(raw, encoding="utf-8")
    assert QR.read_quota(p) == want


def test_read_quota_missing(tmp_path):
    assert QR.read_quota(tmp_path / "none.json") is None


def test_quota_window_in_force_and_reset():
    q = {"five_hour": {"used_percentage": 88, "resets_at": ep(NOW + timedelta(hours=1))},
         "seven_day": {"used_percentage": 50, "resets_at": ep(NOW - timedelta(minutes=1))}}
    pct, reset = QR.quota_window(q, "five_hour", NOW)
    assert pct == 88.0 and reset == NOW + timedelta(hours=1)
    assert QR.quota_window(q, "seven_day", NOW) == (None, None)
    assert QR.quota_window(q, "nope", NOW) == (None, None)
    assert QR.quota_window(None, "five_hour", NOW) == (None, None)
    assert QR.quota_window({"five_hour": {"used_percentage": "x", "resets_at": 1}}, "five_hour", NOW) == (None, None)


def test_quota_window_reset_equal_ref_is_reset():
    q = {"five_hour": {"used_percentage": 1, "resets_at": ep(NOW)}}
    assert QR.quota_window(q, "five_hour", NOW) == (None, None)


@pytest.mark.parametrize("key,resets,want", [
    ("five_hour", NOW + timedelta(hours=2), ("ok", 40.0)),
    ("five_hour", NOW - timedelta(hours=1), ("reset", 0.0)),
    ("five_hour", NOW - timedelta(hours=5), ("unknown", None)),
    ("seven_day", NOW - timedelta(days=6), ("reset", 0.0)),
    ("seven_day", NOW - timedelta(days=7), ("unknown", None)),
    ("seven_day_frontier", NOW - timedelta(hours=1), ("unknown", None)),
])
def test_quota_window_state(key, resets, want):
    q = {key: {"used_percentage": 40, "resets_at": ep(resets)}}
    assert QR.quota_window_state(q, key, NOW)[:2] == want


def test_quota_window_state_reset_returns_old_reset():
    old = NOW - timedelta(hours=1)
    q = {"five_hour": {"used_percentage": 40, "resets_at": ep(old)}}
    assert QR.quota_window_state(q, "five_hour", NOW) == ("reset", 0.0, old)


@pytest.mark.parametrize("q", [None, {}, {"five_hour": 3}, {"five_hour": {"used_percentage": None, "resets_at": 1}},
                               {"five_hour": {"used_percentage": 1, "resets_at": "x"}}])
def test_quota_window_state_malformed(q):
    assert QR.quota_window_state(q, "five_hour", NOW) == ("unknown", None, None)


def test_minutes_since():
    assert QR.minutes_since(ep(NOW - timedelta(minutes=12)), NOW) == pytest.approx(12.0)
    assert QR.minutes_since(None, NOW) is None
    assert QR.minutes_since("x", NOW) is None
