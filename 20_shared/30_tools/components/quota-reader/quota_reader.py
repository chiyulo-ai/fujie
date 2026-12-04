"""quota_reader
用途：讀狀態列寫的額度讀數 20_shared/20_work/usage/quota.json，判定 5h／7d 視窗狀態（ok、reset、unknown）；hooks 與 card 共用（卡 L####）。
用法：import quota_reader as QR; q = QR.read_quota(QR.quota_path(root)); state, pct, reset = QR.quota_window_state(q, "five_hour", ref)
結束碼：零件，不單獨執行（無 CLI）
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path

# Root-relative path, in one place (co-07, co-19); the writer is hooks/usage_statusline.py
QUOTA_REL = "20_shared/20_work/usage/quota.json"

QUOTA_WINDOW_LENGTH = {"five_hour": timedelta(hours=5), "seven_day": timedelta(days=7)}


def quota_path(root) -> Path:
    return Path(root) / QUOTA_REL


def read_quota(path):
    """The parsed quota.json as a dict; None when missing, unreadable, not JSON, or not an object."""
    try:
        with open(path, encoding="utf-8-sig") as f:
            q = json.load(f)
    except (OSError, ValueError):
        return None
    return q if isinstance(q, dict) else None


def quota_window(q, key, ref=None):
    """(used_percentage, resets_at datetime) for a window still in force; (None, None) when unknown or already reset."""
    ref = ref or datetime.now()
    w = (q or {}).get(key)
    if not isinstance(w, dict):
        return None, None
    try:
        pct = float(w.get("used_percentage"))
        reset = datetime.fromtimestamp(float(w.get("resets_at")))
    except (TypeError, ValueError, OSError, OverflowError):
        return None, None
    if reset <= ref:
        return None, None
    return pct, reset


def quota_window_state(q, key, ref=None):
    """('ok', pct, reset) for a window in force; ('reset', 0.0, old_reset) when the recorded window has already reset
    and no session has reported the next one yet (usage is inferred to be 0); ('unknown', None, None) when the
    record is missing or malformed, or is one full window or more past its reset (the next window would have been
    reported by then, so the source is treated as broken, rs-09)."""
    ref = ref or datetime.now()
    pct, reset = quota_window(q, key, ref)
    if pct is not None:
        return "ok", pct, reset
    w = (q or {}).get(key)
    length = QUOTA_WINDOW_LENGTH.get(key)
    if not isinstance(w, dict) or length is None:
        return "unknown", None, None
    try:
        float(w.get("used_percentage"))
        old = datetime.fromtimestamp(float(w.get("resets_at")))
    except (TypeError, ValueError, OSError, OverflowError):
        return "unknown", None, None
    if ref >= old + length:
        return "unknown", None, None
    return "reset", 0.0, old


def minutes_since(ts, ref=None):
    """Minutes from epoch seconds ts to ref; None when ts is not a number."""
    ref = ref or datetime.now()
    try:
        return (ref.timestamp() - float(ts)) / 60.0
    except (TypeError, ValueError):
        return None
