"""spend_ledger
用途：跨工具的 API 花費帳（append-only jsonl）與送出前檢查：本月已花（已結算取實花、未結算取預留的最壞值）＋本次最壞值超過月上限就拒送。
用法：import spend_ledger as SL; cap = SL.month_cap(root); ok, rid, msg = SL.reserve(root, tool, worst_usd, cap); ...送出...; SL.settle(root, rid, usd)
結束碼：零件，不單獨執行（無 CLI）
"""
from __future__ import annotations

import json
import os
import time
import uuid
from datetime import datetime
from pathlib import Path

# Root-relative paths, all in one place (co-07, co-19)
LEDGER_REL = "20_shared/20_work/usage/api-spend.jsonl"
QUOTA_REL = "10_rulebook/50_settings/common/quota.json"
CAP_ID = "common.quota.api_month_cap_usd"
LOCK_WAIT_S = 10.0
LOCK_STALE_S = 120.0


class LedgerError(Exception):
    pass


def ledger_path(root: Path) -> Path:
    return Path(root) / LEDGER_REL


def month_cap(root: Path) -> float | None:
    """The monthly cap from the settings table; None when missing or not a positive number (callers refuse)."""
    try:
        d = json.loads((Path(root) / QUOTA_REL).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    for e in d.get("entries", []):
        if e.get("id") == CAP_ID:
            v = e.get("value")
            if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0:
                return float(v)
            return None
    return None


def load(path: Path) -> list[dict]:
    """All rows. Raises LedgerError on an unreadable line: unknown spend must not pass as zero."""
    p = Path(path)
    if not p.is_file():
        return []
    rows = []
    for n, ln in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
        if not ln.strip():
            continue
        try:
            r = json.loads(ln)
            float(r["usd"])
            r["id"], r["kind"]
        except (ValueError, KeyError, TypeError):
            raise LedgerError(f"{p} 第 {n} 行讀不懂") from None
        rows.append(r)
    return rows


def month_spent(rows: list[dict], month: str, vendor: str = "anthropic") -> float:
    """Per id: the last settle if any, else the reserve. The month is that of the reserve."""
    res, sett = {}, {}
    for r in rows:
        if r["kind"] == "reserve" and r.get("vendor", "anthropic") == vendor and str(r.get("ts", "")).startswith(month):
            res[r["id"]] = float(r["usd"])
        elif r["kind"] == "settle":
            sett[r["id"]] = float(r["usd"])
    return sum(sett.get(i, v) for i, v in res.items())


def _append(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


class _Lock:
    """Exclusive lock file next to the ledger, so 2 sessions cannot both pass the check on the same balance."""

    def __init__(self, path: Path):
        self.p = Path(str(path) + ".lock")
        self.fd = None

    def __enter__(self):
        self.p.parent.mkdir(parents=True, exist_ok=True)
        end = time.monotonic() + LOCK_WAIT_S
        while True:
            try:
                self.fd = os.open(self.p, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                return self
            except FileExistsError:
                try:
                    if time.time() - self.p.stat().st_mtime > LOCK_STALE_S:
                        os.remove(self.p)
                        continue
                except OSError:
                    pass
                if time.monotonic() > end:
                    raise LedgerError(f"花費帳鎖 {self.p} 等了 {LOCK_WAIT_S:g} 秒仍被占用") from None
                time.sleep(0.05)

    def __exit__(self, *exc):
        os.close(self.fd)
        try:
            os.remove(self.p)
        except OSError:
            pass


def reserve(root: Path, tool: str, worst_usd: float, cap_usd: float | None, ref: str = "",
            vendor: str = "anthropic", now: datetime | None = None) -> tuple[bool, str, str]:
    """Before sending. Returns (ok, reserve id, message). Refuses when cap is unknown or spent + worst > cap."""
    path = ledger_path(root)
    now = now or datetime.now()
    month = now.strftime("%Y-%m")
    if cap_usd is None or cap_usd <= 0:
        return False, "", f"月上限讀不到（{QUOTA_REL} 的 {CAP_ID}），不送"
    if worst_usd < 0:
        return False, "", f"本次最壞值 ${worst_usd} 不合理，不送"
    try:
        with _Lock(path):
            spent = month_spent(load(path), month, vendor)
            if spent + worst_usd > cap_usd:
                return False, "", (f"{month} 已花 ${spent:.4f}＋本次最壞 ${worst_usd:.4f}＝${spent + worst_usd:.4f}，"
                                   f"超過月上限 ${cap_usd:g}（{CAP_ID}；帳 {LEDGER_REL}），不送")
            rid = uuid.uuid4().hex[:12]
            _append(path, {"ts": now.isoformat(timespec="seconds"), "kind": "reserve", "id": rid, "tool": tool,
                           "vendor": vendor, "usd": round(float(worst_usd), 6), "ref": ref})
    except (LedgerError, OSError) as e:
        return False, "", f"花費帳讀寫失敗：{e}；不送"
    return True, rid, f"{month} 已花 ${spent:.4f}＋本次最壞 ${worst_usd:.4f}，月上限 ${cap_usd:g}"


def settle(root: Path, rid: str, usd: float, note: str = "", now: datetime | None = None) -> str:
    """After the real spend is known. Returns '' or a warning text; never raises (the money is already spent)."""
    if not rid:
        return ""
    now = now or datetime.now()
    try:
        with _Lock(ledger_path(root)):
            _append(ledger_path(root), {"ts": now.isoformat(timespec="seconds"), "kind": "settle", "id": rid,
                                        "usd": round(float(usd), 6), "note": note})
    except (LedgerError, OSError) as e:
        return f"花費帳結算寫不進（{rid}）：{e}；帳上仍以預留的最壞值計"
    return ""
