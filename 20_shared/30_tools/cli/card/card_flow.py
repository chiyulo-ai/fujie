"""Purpose: card_flow: lead dispatches or closes one card in one call. `card.py dispatch` = new card from a content file + launcher + lead card Running/Log; `card.py accept` = print Result + done + close the worker session + lead card Running/Log; `card.py reject` = back to doing + Log; `card.py send-review` = task card Log 1 line after launching the reviewer; `card.py scope` = add write paths to another card's Scope + Log. dispatch / accept also log one quota line on the task card (L####).
Usage: python card.py dispatch --from <file> --title <t> [--tier strong/medium] [--type builder] [--short <kebab-name>] [--lead <id>] [--card <id>] [--now ..] [--next ..] [--log ..] [--force-quota "<why>"] [--apply] | python card.py accept <id> --verdict "<line>" [--now ..] [--next ..] [--log ..] [--lines N] [--lead <id>] [--as <session>] [--add <file>]... [--commit "<msg>"] [--apply] | python card.py reject <id> --reason "<line>" [--now ..] [--next ..] [--log ..] [--lead <id>] [--apply] | python card.py scope <id> --add-path <path>... [--reason "<line>"] [--apply]  (--now / --next / --log go to the lead card; reject sends its notice through env AI_SEND_CMD)
Exit codes: 0 OK (dry run included) | 1 pre-check refused, nothing written | 2 failed midway (the FAIL lines say which steps are done and how to resume)
"""
from __future__ import annotations

import argparse
import contextlib
import importlib.util
import io
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import card as C

# W01: one launcher per agent in the settings table; this default is used only when the table is unreadable
LAUNCHERS_KEY = "common.session.launchers"
LAUNCHERS_DEFAULT = {"claude-code": "20_shared/10_agents/claude-code/launch/launch.py"}
SESSION_STOP_REL = Path("20_shared") / "30_tools" / "cli" / "session-stop" / "session_stop.py"
LAUNCH_TIMEOUT_S = 100  # launcher waits up to 60 s for its receipt + 4 s; stays under the 120 s tool limit
RESULT_LINES_KEY = "common.reply.report_max_lines"
RESULT_LINES_DEFAULT = 6
OPENED_RE = re.compile(r"已開 (\S+?)（")
GIT_PROC_RE = re.compile(r"""(?:^|[\\/\s"])git(?:\.exe)?(?:["\s]|$)""", re.I)
RUN_SEP = "；"
REQUIRED = ("Goal", "Done when", "Scope")
# quota reading uses the shared component (was hooks/common.py loaded by path, L####)
QUOTA_READER_DIR = Path(__file__).resolve().parents[2] / "components" / "quota-reader"
QUOTA_STALE_KEY = "common.quota.reading_stale_minutes"
QUOTA_STALE_DEFAULT = 15
QUOTA_WINDOWS = (("five_hour", "5h"), ("seven_day", "7d"))
# dispatch stops on these settings; values live only in the settings table
QUOTA_STOP_KEY = "common.quota.five_hour_stop_new_workers"
LOAD_LIMITS_KEY = "claude-code.hooks.load_limits"
LOAD_CPU_FIELD = "cpu_pct"
CPU_SAMPLE_S = 0.1
# on battery the CPU limit is LOAD_CPU_BATTERY_FIELD and battery % <= BATTERY_FLOOR_KEY stops
LOAD_CPU_BATTERY_FIELD = "cpu_pct_battery"
LOAD_BATTERY_FIELDS = (LOAD_CPU_BATTERY_FIELD, "battery_unplug_seconds", "battery_charge_w_min",
                       "battery_charge_skip_pct")
BATTERY_FLOOR_KEY = "machines.laptop.battery_floor"
POWER_EVENT_QUERY = "*[System[Provider[@Name='Microsoft-Windows-Kernel-Power'] and (EventID=105)]]"
CHARGE_PS = ("$b=Get-CimInstance -Namespace root\\wmi -ClassName BatteryStatus|Select-Object -First 1;"
             "'{0},{1},{2}' -f [int]$b.Charging,$b.ChargeRate,$b.DischargeRate")
# check.py items run on the card before accept writes anything
ACCEPT_CHECKS = ("card-schema", "report-format")


def add_parser(sub) -> None:
    s = sub.add_parser("dispatch", help="派工 1 次：取號建卡填 3 段、開 worker、lead 卡寫 Running 與 Log")
    s.add_argument("--from", dest="from_file", help="Markdown 檔：## Goal、## Done when、## Scope 3 段")
    s.add_argument("--title")
    s.add_argument("--tier", default="strong/medium")
    s.add_argument("--type", dest="wtype", default="builder", help="worker 型（預設 builder）")
    s.add_argument("--short", "--name", dest="name",
                   help="卡檔短名，英文 kebab-case；title 含非 ASCII 字時必給（ASCII title 預設由 title 算）")
    s.add_argument("--rules", default="")
    s.add_argument("--lead", help="lead 卡號（預設：AI_CARD 指向的未結案 lead 卡，否則唯一一張未結案的 lead 卡）")
    s.add_argument("--card", help="卡已建、只差開 worker 時給卡號：不再建卡")
    s.add_argument("--checks", help="這張是檢查卡：原卡號；建卡後原卡 checked_by 改成新卡號（同一問題已有檢查卡就拒）")
    s.add_argument("--launcher", help=f"啟動器檔（預設讀設定 {LAUNCHERS_KEY}：AI_AGENT 那家，否則第 1 個存在的；都沒有就只建卡、印手動開 worker 步驟）")
    s.add_argument("--force-quota", help=f"5 小時額度或 CPU 過門檻仍要派的理由；寫進 lead 卡 Log")
    lead_state_args(s)
    s.add_argument("--apply", action="store_true")

    s = sub.add_parser("accept", help="收件 1 次：查該卡 evidence、印 Result、卡改 done、關該卡 session、lead 卡 Running 與 Log")
    s.add_argument("id")
    s.add_argument("--verdict", required=True, help="驗收 1 行")
    lead_state_args(s)
    s.add_argument("--lines", type=int, help=f"Result 印幾行（預設設定 {RESULT_LINES_KEY}，讀不到 {RESULT_LINES_DEFAULT}）")
    s.add_argument("--lead", help="lead 卡號（預設：AI_CARD 指向的未結案 lead 卡，否則唯一一張未結案的 lead 卡）")
    s.add_argument("--as", dest="as_", help="呼叫者 session 名（預設 lead 卡的 owner）")
    s.add_argument("--add", action="extend", nargs="+", help="一起提交的檔（1 個 --add 可接多個，也可重複）；要配 --commit")
    s.add_argument("--commit", help="收件後 1 次提交：該卡、lead 卡、reviews/<卡號>.md（有改才帶）與 --add 的檔；首行先檢查格式")
    s.add_argument("--force", help="卡不是 review（不合 wf-02 轉換表）時的理由；寫進卡 Log")
    s.add_argument("--skip-verify", help=C.SKIP_VERIFY_HELP)
    s.add_argument("--verbose", action="store_true",
                   help="印全部細節（Result 前幾行、關 session、提交各步）；預設只印 WARN／FAIL／SKIP、收件與提交結果，給 --lines 才印 Result")
    s.add_argument("--no-review", help="不審收件的理由（wf-11）：沒有審查結果檔或是佔位時用；Log 記「不審收件」")
    s.add_argument("--apply", action="store_true")

    s = sub.add_parser("reject", help="退回 1 次：卡改 doing、Next 寫退回原因、兩張卡各 Log 1 行")
    s.add_argument("id")
    s.add_argument("--reason", help="退回原因 1 行（和 --from-review 至少給 1 個）")
    s.add_argument("--from-review", action="store_true",
                   help="原因取 cards/reviews/<卡號>.md 首行並附該檔路徑；lead 不必先讀全文")
    s.add_argument("--lead", help="lead 卡號（預設：AI_CARD 指向的未結案 lead 卡，否則唯一一張未結案的 lead 卡）")
    s.add_argument("--new-worker", action="store_true",
                   help="換人重做：清 owner，印 dispatch --card 指令（a2-F08）；原 session 不關")
    s.add_argument("--force", help="卡不是 review，或審查結果檔不在、是佔位時的理由；寫進卡 Log")
    s.add_argument("--sender", help=argparse.SUPPRESS)  # tests only; else env AI_SEND_CMD
    lead_state_args(s)
    s.add_argument("--apply", action="store_true")

    # leads hand-edited worker cards' Scope repeatedly
    s = sub.add_parser("scope", help="改別張卡 Scope 的可寫行（加路徑），卡 Log 記 1 行")
    s.add_argument("id")
    s.add_argument("--add-path", action="extend", nargs="+", required=True,
                   help="加進可寫行的路徑，相對根目錄、逐檔或逐目錄全路徑（目錄以 / 結尾）")
    s.add_argument("--reason", help="Log 附註 1 行")
    s.add_argument("--apply", action="store_true")

    s = sub.add_parser("send-review", help="送審 1 行：launch.py reviewer 之後在任務卡 Log 記 reviewer 名與結果檔路徑")
    s.add_argument("id")
    s.add_argument("--reviewer", required=True, help="reviewer session 名，例 rev-L####")
    s.add_argument("--apply", action="store_true")


def lead_state_args(s) -> None:
    # lead Now / Next ride along with the same lead card edit (lead<N>: 12-27% on separate edits)
    s.add_argument("--now", help="lead 卡 State 的 Now 一起改")
    s.add_argument("--next", dest="next_", help="lead 卡 State 的 Next 一起改")
    # -2: lead<N> still spent 31% on separate lead card edits
    s.add_argument("--log", dest="lead_log", help="lead 卡 Log 再加 1 行（自動加時刻），接在本指令自己那行後")


# ---------------------------------------------------------------- helpers

# wf-11 must-review areas named in a card's Scope; accept --no-review only warns (C6 G2 decision 1)
MUST_REVIEW_RE = re.compile(r"10_rulebook/|denylist|launch/|hooks/")


def env_lead_card(root: Path) -> Path | None:
    """The caller's own card from AI_CARD (launch.py sets it) when that is an open lead card under this root.
    a3-F06: a sub-lead's reject / accept wrote the main lead card unless it remembered --lead."""
    ref = os.environ.get("AI_CARD", "").strip()
    if not ref:
        return None
    try:
        p = C.find_card(root, ref)
        if not p.resolve().is_relative_to(C.cards_dir(root).resolve()):
            return None
        h = C.read_card(p)["head"]
    except (C.CardError, OSError, UnicodeDecodeError):
        return None
    return p if h.get("kind") == "lead" and h.get("status") != "done" else None


def lead_card(root: Path, ref: str | None) -> Path:
    if ref:
        return C.find_card(root, ref)
    own = env_lead_card(root)
    if own:
        C.out("OK", f"lead 卡取呼叫者自己的卡 {card_id(own)}（AI_CARD）")
        return own
    hits = []
    for p in C.all_cards(root):
        try:
            h = C.read_card(p)["head"]
        except (OSError, UnicodeDecodeError):
            continue
        if h.get("kind") == "lead" and h.get("status") != "done":
            hits.append(p)
    if len(hits) > 1:
        # sub-lead cards have short name lead-<x> (launch.py sub-lead strips the same prefix); the main lead's is plain "lead"
        main = [p for p in hits if not p.stem.split("_", 1)[-1].startswith("lead-")]
        if len(main) == 1:
            C.out("OK", f"lead 卡預設 {card_id(main[0])}（略過 {len(hits) - 1} 張 sub-lead 卡）")
            return main[0]
    if len(hits) != 1:
        raise C.CardError(f"未結案的 lead 卡有 {len(hits)} 張；給 --lead <卡號>")
    return hits[0]


def card_id(p: Path) -> str:
    return C.read_card(p)["head"].get("id") or p.stem.split("_")[0]


def run_add(cur: str, entry: str, cid: str) -> str:
    items = [x.strip() for x in (cur or "").split(RUN_SEP) if x.strip() and not x.strip().startswith(cid + " ")]
    return RUN_SEP.join(items + [entry])


def run_drop(cur: str, cid: str) -> str:
    return RUN_SEP.join(x.strip() for x in (cur or "").split(RUN_SEP)
                        if x.strip() and x.strip() != cid and not x.strip().startswith(cid + " "))


def lead_state(a) -> dict[str, str]:
    return {k: C.one_line(v) for k, v in (("Now", getattr(a, "now", None)), ("Next", getattr(a, "next_", None)))
            if v is not None}


def lead_state_problems(root: Path, lead: Path, vals: dict[str, str]) -> list[str]:
    """Lint the lead card with Now / Next applied, before anything is written."""
    if not vals:
        return []
    import card_do
    ct = C.CardText(lead.read_bytes().decode("utf-8"))
    for k, v in vals.items():
        ct.set_state(k, v)
    return [f"lead 卡改後：{x}" for x in card_do.lint_text(lead, ct.text(), C.state_field_limits(root))]


def lead_extra_log(a) -> str:
    v = getattr(a, "lead_log", None)
    return C.one_line(v) if v else ""


def lead_update(lead: Path, cid: str, log: str, running, state: dict[str, str] | None = None,
                extra: str = "", forced: str = "") -> None:
    """running: fn(current Running) -> new value, called inside the card lock so parallel dispatches
    do not overwrite each other (#4); None leaves it. state: other State items (Now, Next). extra: --log line.
    forced: --force-quota line."""
    def fn(ct: C.CardText):
        if running is not None:
            i, end = ct._span("State")
            cur = C.parse_state("\n".join(ct.lines[i + 1:end])).get("Running", "")
            ct.set_state("Running", running(cur))
        for k, v in (state or {}).items():
            ct.set_state(k, v)
        if forced:
            ct.append("Log", f"{C.stamp()} {forced}")
        ct.append("Log", f"{C.stamp()} {C.one_line(log)}")
        if extra:
            ct.append("Log", f"{C.stamp()} {extra}")
    C.edit_card(lead, fn, True)


CHECK_REL = Path("20_shared") / "30_tools" / "cli" / "check" / "check.py"


def load_check(root: Path):
    path = root / CHECK_REL
    if not path.is_file():
        path = Path(__file__).resolve().parents[1] / "check" / "check.py"
    spec = importlib.util.spec_from_file_location("ai_check", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["ai_check"] = mod  # dataclasses in check.py look their module up here
    spec.loader.exec_module(mod)
    return mod


def evidence_problems(root: Path, p: Path, text: str | None = None) -> list[str]:
    """The `check.py --only evidence <card>` check before accept (lead<N>, lead<N> accepted cards
    that failed it). text: unsaved card text checked in place of the file (do --status review)."""
    try:
        chk = load_check(root)
        rel = p.resolve().relative_to(root.resolve()).as_posix()
        ctx = chk.Ctx(root, chk.load_config(), [rel])
        if text is not None:
            ctx._raw[rel] = text.encode("utf-8")  # Ctx.raw() cache: the check reads this instead of the file
        r = chk.evidence(ctx)
    except Exception as e:  # noqa: BLE001  a broken checker refuses rather than lets an unchecked card through
        return [f"evidence 檢查跑不起來：{type(e).__name__}: {e}"]
    if r.status != chk.FAIL:
        return []
    return ["evidence 檢查不過（check.py --only evidence）"] + list(r.details)


def model_name_hits(root: Path, texts: list[str]) -> list[str]:
    """ `do` wrote model names into a card without --commit; pre-commit no-model-names failed 27 min later
    (one fix took 4 edits and 1 resend). Same patterns, on the new text only (old lines are not re-flagged)."""
    try:
        chk = load_check(root)
        pats, _ = chk.model_patterns(chk.Ctx(root, chk.load_config()))
    except (Exception, SystemExit):  # noqa: BLE001  stub check.py in tests exits; pre-commit still gates the commit
        return []
    hits: list[str] = []
    for t in texts:
        for pat in pats:
            m = pat.search(t)
            if m:
                hits.append(m.group(0))
                break
    return hits


def accept_gate_problems(root: Path, p: Path, scan: list[Path]) -> tuple[list[str], list[str]]:
    """(fails, warns) before accept writes anything: card.py lint, check.py card-schema and
    report-format on this card (FAIL only; their WARN lines are printed), gitleaks over the files the accept commits
    (check.py --secrets). Each fail carries its detail lines, the same text check.py -v prints."""
    fails: list[str] = []
    warns: list[str] = []
    fails += [f"lint：{x}" for x in C.lint_card(p)]
    try:
        chk = load_check(root)
        rel = p.resolve().relative_to(root.resolve()).as_posix()
        cfg = chk.load_config()
        ctx = chk.Ctx(root, cfg, [rel])
        for name in ACCEPT_CHECKS:
            r = getattr(chk, name.replace("-", "_"))(ctx)
            if r.status == chk.FAIL:
                fails += [f"{name}（check.py --only {name} -v）：{r.summary}"] + [f"  {d}" for d in r.details]
            elif r.status == chk.WARN:
                warns += [f"{name}：{r.summary}（不擋）"] + [f"  {d}" for d in r.details]
    except Exception as e:  # noqa: BLE001  a broken checker refuses rather than lets an unchecked card through
        return fails + [f"check.py 跑不起來：{type(e).__name__}: {e}"], warns
    if not shutil.which("gitleaks"):
        warns.append("找不到 gitleaks，沒做秘密掃描（不擋）；提交時 pre-commit 仍會掃")
        return fails, warns
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            rc = chk.scan_secrets(root, cfg, [str(q) for q in dict.fromkeys(scan) if q.is_file()])
    except Exception as e:  # noqa: BLE001
        return fails + [f"秘密掃描跑不起來：{type(e).__name__}: {e}"], warns
    if rc != 0:
        lines = [x.rstrip() for x in buf.getvalue().splitlines() if x.strip() and not re.match(r"^\[\S+\] OK ", x)]
        fails += [f"秘密掃描（check.py --secrets）結束碼 {rc}"] + [f"  {x.strip()}" for x in lines]
    return fails, warns


def fail_midway(done: list[str], at: str, err: str, resume: str) -> int:
    C.out("FAIL", f"停在：{at}：{err}")
    C.out("FAIL", "已做：" + ("、".join(done) if done else "無"))
    if resume:
        C.out("FAIL", f"接著做：{resume}")
    return 2


def load_session_stop(root: Path):
    sys.modules.setdefault("card", C)
    path = root / SESSION_STOP_REL
    if not path.is_file():
        path = Path(__file__).resolve().parents[1] / "session-stop" / "session_stop.py"
    spec = importlib.util.spec_from_file_location("ai_session_stop", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


SS = None  # session_stop module; tests set a stand-in with list_processes / kill_tree


def session_stop(root: Path):
    global SS
    if SS is None:
        SS = load_session_stop(root)
    return SS


def load_quota_reader():
    if str(QUOTA_READER_DIR) not in sys.path:
        sys.path.insert(0, str(QUOTA_READER_DIR))
    import quota_reader
    return quota_reader


def quota_log(root: Path, what: str, tier: str) -> str:
    """One Log body with the 5h / 7d reading (rs-17); '額度未知' on any problem, never raises (rs-09)."""
    head = f"{what}額度（{tier or '等級未填'}）"
    try:
        qr = load_quota_reader()
        ref = C.now()
        q = qr.read_quota(qr.quota_path(root))
        if not q:
            return f"{head}：額度未知（讀不到 quota.json）"
        age = qr.minutes_since(q.get("captured_epoch"), ref)
        limit = C.load_setting(root, QUOTA_STALE_KEY, QUOTA_STALE_DEFAULT)
        limit = limit if isinstance(limit, (int, float)) and not isinstance(limit, bool) else QUOTA_STALE_DEFAULT
        if age is None:
            return f"{head}：額度未知（沒有讀數時刻）"
        if age >= limit:
            return f"{head}：額度未知（讀數 {int(age)} 分前，逾 {limit:g} 分）"
        parts = []
        for key, label in QUOTA_WINDOWS:
            state, pct, _ = qr.quota_window_state(q, key, ref)
            parts.append(f"{label} ?" if state == "unknown" else f"{label} {pct:g}%")
        if all(x.endswith("?") for x in parts):
            return f"{head}：額度未知（5h、7d 都讀不到）"
        at = datetime.fromtimestamp(float(q["captured_epoch"])).strftime("%H:%M")
        return f"{head}：{'｜'.join(parts)}｜讀數 {at}"
    except Exception as e:  # noqa: BLE001  a quota problem never blocks dispatch / accept
        return f"{head}：額度未知（{type(e).__name__}）"


# ---------------------------------------------------------------- dispatch gate (rs-05)

def _cpu_times():
    """(idle, total) cumulative CPU time; None when unreadable. Same reading as hooks/turn_line.py; the card tool
    must not import from agent hooks (one-way dependency), so it keeps its own 15-line copy."""
    try:
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes
            idle, kern, user = wintypes.FILETIME(), wintypes.FILETIME(), wintypes.FILETIME()
            if not ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kern), ctypes.byref(user)):
                return None
            val = [(t.dwHighDateTime << 32) | t.dwLowDateTime for t in (idle, kern, user)]
            return val[0], val[1] + val[2]  # kernel time already includes idle
        with open("/proc/stat", encoding="utf-8") as f:
            nums = [int(x) for x in f.readline().split()[1:]]
        return nums[3] + (nums[4] if len(nums) > 4 else 0), sum(nums[:8])
    except Exception:  # noqa: BLE001  unreadable CPU = unknown, never a crash
        return None


def cpu_percent() -> float | None:
    a = _cpu_times()
    time.sleep(CPU_SAMPLE_S)
    b = _cpu_times()
    if not a or not b or b[1] <= a[1]:
        return None
    return max(0.0, min(100.0, 100.0 * (1 - (b[0] - a[0]) / (b[1] - a[1]))))


CPU_READER = cpu_percent  # tests swap in a fixed reading


# Power reading. Same rule as hooks/turn_line.py on_battery; kept as a copy for the same one-way
# dependency reason as _cpu_times. Windows only; elsewhere, or with no battery, the reading is None (= plugged in).

def _power_status():
    """(ac 0/1, battery % or None) from GetSystemPowerStatus; None when unreadable, unknown or no battery."""
    if os.name != "nt":
        return None
    import ctypes

    class Status(ctypes.Structure):
        _fields_ = [("ac", ctypes.c_ubyte), ("flag", ctypes.c_ubyte), ("pct", ctypes.c_ubyte),
                    ("saver", ctypes.c_ubyte), ("life", ctypes.c_ulong), ("full", ctypes.c_ulong)]
    s = Status()
    if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(s)) or s.ac not in (0, 1) or s.flag & 128:
        return None  # flag 128 = no battery, 255 = unknown
    return s.ac, (None if s.pct == 255 else s.pct)


def event_age(xml: str, now: float | None = None) -> float | None:
    """Seconds since a Kernel-Power 105 event whose AcOnline is false; None otherwise. SystemTime in the XML is UTC."""
    t = re.search(r"SystemTime=['\"](\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)", xml or "")
    ac = re.search(r"Name=['\"]AcOnline['\"]>(\w+)<", xml or "")
    if not t or not ac or ac.group(1).lower() != "false":
        return None
    at = datetime.strptime(t.group(1), "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc).timestamp()
    return max(0.0, (time.time() if now is None else now) - at)


def _unplugged_seconds() -> float | None:
    out = subprocess.run(["wevtutil", "qe", "System", "/q:" + POWER_EVENT_QUERY, "/c:1", "/rd:true", "/f:xml"],
                         capture_output=True, timeout=5).stdout.decode("utf-8", "replace")
    return event_age(out)


def _charge_mw() -> float | None:
    """Net battery charge in mW (WMI BatteryStatus, about 0.5-1.4 s; dispatch only, once per call)."""
    out = subprocess.run(["powershell", "-NoProfile", "-Command", CHARGE_PS],
                         capture_output=True, timeout=8).stdout.decode("utf-8", "replace").strip()
    charging, rate, drain = (int(x) for x in out.split(","))
    return rate if charging else -drain


def read_power() -> dict | None:
    """{'ac', 'pct', 'unplug', 'net'}; None when there is no battery reading. A failed sub-read is None."""
    try:
        st = _power_status()
    except Exception:  # noqa: BLE001  unreadable = no battery reading, never a crash
        return None
    if not st:
        return None
    ac, pct = st

    def safe(fn):
        try:
            return fn()
        except Exception:  # noqa: BLE001
            return None
    return {"ac": ac, "pct": pct, "unplug": safe(_unplugged_seconds) if ac == 0 else None,
            "net": safe(_charge_mw) if ac == 1 else None}


POWER_READER = read_power  # tests swap in a fixed reading


def on_battery(power, unplug_s: float, charge_w: float, skip_pct: float) -> str:
    """Reason text when the machine counts as on battery, else ''. Unplugged for unplug_s or more (an unknown length
    counts), or plugged in with a net charge under charge_w; a net of 0 (full, idle) or unknown counts as plugged in.
    Plugged in at skip_pct % or more counts as plugged in whatever the net (charging slows near full)."""
    if not isinstance(power, dict):
        return ""
    if power.get("ac") == 0:
        sec = power.get("unplug")
        if not isinstance(sec, (int, float)):
            return "斷電"
        return f"斷電 {int(sec // 60)} 分" if sec >= unplug_s else ""
    pct = power.get("pct")
    if isinstance(pct, (int, float)) and pct >= skip_pct:
        return ""
    net = power.get("net")
    if isinstance(net, (int, float)) and net != 0 and net < charge_w * 1000:
        return f"充電 {net / 1000:.1f}W"
    return ""


def _num(v) -> float | None:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def battery_gate(root: Path, lim, stops: list[str], warns: list[str]) -> str:
    """Reason text when on battery ('' otherwise); appends the battery-floor stop. Missing keys only warn."""
    vals = {k: _num(lim.get(k)) if isinstance(lim, dict) else None for k in LOAD_BATTERY_FIELDS}
    missing = [k for k, v in vals.items() if v is None]
    if missing:
        warns.append(f"設定表找不到 {LOAD_LIMITS_KEY} 的 {'、'.join(missing)}（或不是數字），不看電池")
        return ""
    power = POWER_READER()
    if isinstance(power, dict) and power.get("ac") == 1 and power.get("net") is None:
        warns.append("充電功率讀不到，插電一律當插電")
    why = on_battery(power, vals["battery_unplug_seconds"], vals["battery_charge_w_min"],
                     vals["battery_charge_skip_pct"])
    if not why:
        return ""
    floor = _num(C.load_setting(root, BATTERY_FLOOR_KEY, None))
    pct = power.get("pct")
    if floor is None:
        warns.append(f"設定表找不到 {BATTERY_FLOOR_KEY}（或不是數字），不看電量")
    elif pct is None:
        warns.append("電量讀不到，不看電量")
    elif pct <= floor:
        stops.append(f"用電池（{why}）電量 {pct}% ≤ {floor:g}%（{BATTERY_FLOOR_KEY}）：不開新 worker")
    return why


def dispatch_gate(root: Path) -> tuple[list[str], list[str]]:
    """(stops, warns): 5h quota >= setting QUOTA_STOP_KEY or CPU >= LOAD_LIMITS_KEY.cpu_pct stops a new worker
    (>= as in the setting note "CPU 使用率 ≥ cpu_pct", same as hooks/turn_line.py).
    On battery (battery_gate) the CPU limit is cpu_pct_battery and battery % <= battery_floor also stops.
    A missing setting key or an unknown reading only warns; no threshold is hard-coded."""
    stops: list[str] = []
    warns: list[str] = []
    limit = _num(C.load_setting(root, QUOTA_STOP_KEY, None))
    if limit is None:
        warns.append(f"設定表找不到 {QUOTA_STOP_KEY}（或不是數字），不看 5 小時額度")
    else:
        try:
            qr = load_quota_reader()
            ref = C.now()
            q = qr.read_quota(qr.quota_path(root))
            stale = _num(C.load_setting(root, QUOTA_STALE_KEY, QUOTA_STALE_DEFAULT)) or QUOTA_STALE_DEFAULT
            age = qr.minutes_since(q.get("captured_epoch"), ref) if q else None
            state, pct, _ = qr.quota_window_state(q, "five_hour", ref) if q else ("unknown", None, None)
            if not q:
                warns.append(f"讀不到 {C.rel_win(root, qr.quota_path(root))}，不看 5 小時額度")
            elif age is None or age >= stale or state == "unknown" or pct is None:
                warns.append("5 小時額度未知（讀數過舊或缺），不看額度")
            elif pct >= limit:
                stops.append(f"5 小時額度 {pct:g}% ≥ {limit:g}%（{QUOTA_STOP_KEY}）：不開新 worker")
        except Exception as e:  # noqa: BLE001  a quota-reader problem only warns
            warns.append(f"5 小時額度讀取失敗（{type(e).__name__}），不看額度")
    lim = C.load_setting(root, LOAD_LIMITS_KEY, None)
    why = battery_gate(root, lim, stops, warns)
    field = LOAD_CPU_BATTERY_FIELD if why else LOAD_CPU_FIELD
    cpu_lim = _num(lim.get(field)) if isinstance(lim, dict) else None
    if cpu_lim is None:
        warns.append(f"設定表找不到 {LOAD_LIMITS_KEY}.{field}（或不是數字），不看 CPU")
    else:
        cpu = CPU_READER()
        on = f"，用電池：{why}" if why else ""
        if cpu is None:
            warns.append("CPU 讀不到，不看 CPU")
        elif cpu >= cpu_lim:
            stops.append(f"CPU {cpu:.0f}% ≥ {cpu_lim:g}%（{LOAD_LIMITS_KEY}.{field}{on}）：不開新 worker")
    return stops, warns


def reviewer_sessions(ss, procs: list[dict], cid: str) -> list[str]:
    """Live sessions named rev-<cid>[-<n>] (launch.py reviewer names) or old reviewer-<cid>[-<n>], in process order."""
    pat = re.compile(rf"(?:rev|reviewer)-{re.escape(cid)}(?:-\d+)?")
    names = [ss.session_name(p["cmd"]) for p in procs if ss.is_claude(p)]
    return list(dict.fromkeys(n for n in names if n and pat.fullmatch(n)))


def card_worker_sessions(ss, root: Path, procs: list[dict], card: Path) -> list[str]:
    """Live claude sessions whose launch record is a worker on this card (fallback for a bad owner)."""
    want = card.resolve()
    res = []
    for n in dict.fromkeys(ss.session_name(x["cmd"]) for x in procs if ss.is_claude(x)):
        rec = ss.launch_record(root, n) if n else None
        if not rec or rec.get("role") != "worker" or not rec.get("card"):
            continue
        try:
            if Path(rec["card"]).resolve() == want:
                res.append(n)
        except (OSError, ValueError, TypeError):  # bad launch record
            continue
    return res


def git_children(ss, procs: list[dict], top_pid: int) -> list[dict]:
    by = {p["pid"]: p for p in procs}
    return [by[x] for x in ss.descendants(procs, top_pid) if x in by and
            (by[x]["name"].lower() in ("git", "git.exe") or GIT_PROC_RE.search(by[x]["cmd"] or ""))]


# ---------------------------------------------------------------- dispatch

def find_launcher(root: Path) -> Path | None:
    """Launcher from the settings table: env AI_AGENT's entry first, then the first file that exists; None if none."""
    v = C.load_setting(root, LAUNCHERS_KEY, None)
    table = v if isinstance(v, dict) and v else LAUNCHERS_DEFAULT
    agent = os.environ.get("AI_AGENT", "").strip()
    for k in ([agent] if agent in table else []) + [k for k in table if k != agent]:
        p = root / str(table[k])
        if str(table[k]).strip() and p.is_file():
            return p
    return None


def manual_steps(root: Path, dest: Path, cid: str, wtype: str, session: str) -> str:
    return (f"開 1 個 agent session（名稱 {session}、角色 {wtype}；環境變數 AI_SESSION={session}、AI_ROLE=worker、"
            f"AI_CARD={C.rel_win(root, dest)}），第一句只給卡路徑 {C.rel_win(root, dest)}；"
            f"收件、關 session 照 wf-02 手動做")


def cmd_dispatch(a, root: Path) -> int:
    lead = lead_card(root, a.lead)
    if a.launcher:
        launcher = Path(a.launcher).resolve()
        if not launcher.is_file():
            raise C.CardError(f"找不到啟動器：{launcher}")
    else:
        launcher = find_launcher(root)
    probs: list[str] = []
    if a.card:
        dest = C.find_card(root, a.card)
        cid, title, text = card_id(dest), C.read_card(dest)["head"].get("title", ""), None
    else:
        if not a.from_file or not a.title:
            raise C.CardError("要給 --from 與 --title（卡已建只差開 worker 時給 --card）")
        src = Path(a.from_file)
        if not src.is_absolute():
            src = (Path.cwd() / src).resolve()
            C.out("OK", f"--from 轉成絕對路徑：{src}")
        if not src.is_file():
            raise C.CardError(f"找不到內容檔：{src}")
        lines = src.read_text(encoding="utf-8-sig").replace("\r\n", "\n").split("\n")
        names = [n for n, _, _ in C.section_spans(lines)]
        dups = sorted({n for n in names if names.count(n) > 1})
        if dups:
            probs.append(f"內容檔段名重複：{'、'.join(dups)}")
        fill = C.read_fill_file(src)
        probs += [f"內容檔缺 ## {n} 或是空的" for n in REQUIRED if not (fill.get(n) or "").strip()]
        probs += [f"內容檔 Scope：{x}" for x in scope_write_problems(fill.get("Scope") or "")]
        t = a.tier.split("/")
        if len(t) != 2 or t[0] not in C.TIERS or t[1] not in C.EFFORTS:
            probs.append(f"--tier 應為 <等級>/<effort>：{a.tier}")
        try:
            name = C.card_slug(a.name, a.title)
        except C.CardError as e:
            probs.append(str(e))
        title = a.title
        if not probs:
            prefix = C.role_prefix(root, "worker")
            cid = C.take_id(root, prefix, False)
            dest = C.cards_dir(root) / f"{cid}_{name}.md"
            rules = [r.strip() for r in a.rules.split(",") if r.strip()]
            text = C.fill_card(C.render_card(root, cid=cid, title=title, kind="task", drive="auto",
                                             tier=a.tier, rules=rules), fill)
            import card_do
            probs += [f"新卡：{x}" for x in card_do.lint_text(dest, text, C.state_field_limits(root))]
    lstate = lead_state(a)
    probs += lead_state_problems(root, lead, lstate)
    checked, cinfo = None, None
    if getattr(a, "checks", None):
        # one check card per problem
        CK = C._card_do("card_check")
        try:
            checked = C.find_card(root, a.checks)
            cinfo = CK.need(root, checked)
        except C.CardError as e:
            probs.append(f"--checks：{e}")
        else:
            if cinfo is None:
                who = CK.parse_mark(C.read_card(checked)["head"].get(CK.FIELD))[0]
                probs.append(f"--checks {a.checks}：沒有未檢查的問題" + (f"（已有檢查卡 {who}）" if who else ""))
    if probs:
        for x in probs:
            C.out("FAIL", x)
        C.out("FAIL", "未動檔")
        return 1
    stops, gwarns = dispatch_gate(root)
    for x in gwarns:
        C.out("WARN", x)
    why_q = C.one_line(a.force_quota) if getattr(a, "force_quota", None) and a.force_quota.strip() else ""
    over = f"越過額度把關（{'；'.join(stops)}）：{why_q}" if stops and why_q else ""
    if stops and not why_q:
        for x in stops:
            C.out("STOP" if a.apply else "WARN", ("" if a.apply else "乾跑：--apply 會擋，") + x)
        if a.apply:
            C.out("STOP", "未建卡、未開 worker；要越過加 --force-quota \"<理由>\"")
            return 1
    elif over:
        C.out("WARN", f"{'' if a.apply else '乾跑：'}lead 卡 Log 記 {over}")
    cmd = [sys.executable, str(launcher), "worker", "--card", "<卡號>" if not a.card and not a.apply else cid,
           "--type", a.wtype] if launcher else []
    if not a.apply:
        opener = f"開 {a.wtype}（{' '.join(cmd[1:])}）" if launcher else "沒有啟動器，不開 worker、印手動開 worker 的步驟"
        C.out("OK", f"乾跑：會{'建 ' + C.rel_win(root, dest) + '（' + cid + '，號以實建為準）；' if not a.card else ''}"
              f"{'把 ' + a.checks + ' 的 checked_by 改成新卡號；' if checked is not None else ''}"
              f"{opener}；lead 卡 {lead.name} 寫 Running{''.join('、' + k for k in lstate)} 與 Log 1 行；"
              f"加 --apply 才做")
        return 0

    done: list[str] = []
    if not a.card:
        try:
            cid = C.take_id(root, C.role_prefix(root, "worker"), True)
            dest = C.cards_dir(root) / f"{cid}_{name}.md"
            text = C.fill_card(C.render_card(root, cid=cid, title=title, kind="task", drive="auto",
                                             tier=a.tier, rules=rules), fill)
            fd = os.open(dest, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.close(fd)
            C.atomic_write(dest, text)
        except (OSError, C.CardError) as e:
            return fail_midway(done, "建卡", str(e), "")
        done.append(f"建卡 {cid} {C.rel_win(root, dest)}")
        C.out("OK", done[-1])
        if cmd:
            cmd[cmd.index("--card") + 1] = cid
    if checked is not None:
        # before the launch: a launch failure must not leave the problem open for a second check card
        try:
            C._card_do("card_check").mark_dispatched(checked, cid, cinfo["key"])
        except (OSError, C.CardError) as e:
            return fail_midway(done, f"{a.checks} 寫 checked_by", str(e), f"手改 {a.checks} 檔頭 checked_by: {cid}#{cinfo['key']}，再 card.py dispatch --card {cid} --apply")
        done.append(f"{a.checks} checked_by {cid}#{cinfo['key']}")
        C.out("OK", done[-1])
    resume = f"card.py dispatch --card {cid} --type {a.wtype} --apply"
    # written before the worker starts so it never races the worker's own card edits
    try:
        tier = C.read_card(dest)["head"].get("tier", "") or ""
        qline = quota_log(root, "開工", str(tier))
        # a2-F16: the dispatch line was only on the lead card
        lowner = C.read_card(lead)["head"].get("owner", "") or "lead"
        dline = f"派工（{card_id(lead)} {lowner}）：開 {a.wtype}"

        def log_start(ct: C.CardText):
            ct.append("Log", f"{C.stamp()} {dline}")
            ct.append("Log", f"{C.stamp()} {qline}")
        C.edit_card(dest, log_start, True)
    except (OSError, C.CardError) as e:
        C.out("WARN", f"{cid} Log 沒寫派工與開工額度，不擋派工：{e}")
    if not launcher:
        session = f"{a.wtype}-{cid}"
        try:
            lead_update(lead, cid, f"派 {cid}（{session}，手動開）：{title}",
                        lambda cur: run_add(cur, f"{cid} {session}", cid), lstate, lead_extra_log(a), over)
        except (OSError, C.CardError) as e:
            return fail_midway(done, "寫 lead 卡", str(e), f"card.py do {card_id(lead)} --running \"…\" --log \"派 {cid}\" --apply")
        C.out("OK", f"已建卡；沒有啟動器，請手動開 worker：{manual_steps(root, dest, cid, a.wtype, session)}")
        return 0
    try:
        r = subprocess.run(cmd, cwd=root, capture_output=True, stdin=subprocess.DEVNULL, timeout=LAUNCH_TIMEOUT_S)
        lout = (r.stdout + r.stderr).decode("utf-8", "replace")
    except (OSError, subprocess.SubprocessError) as e:
        return fail_midway(done, "開 worker", str(e), resume)
    for ln in lout.splitlines():
        if ln.strip():
            print(ln)
    if r.returncode != 0:
        return fail_midway(done, "開 worker", f"啟動器結束碼 {r.returncode}", resume)
    m = OPENED_RE.search(lout)
    session = m.group(1) if m else f"{a.wtype}-{cid}"
    done.append(f"開 {session}")
    try:
        lead_update(lead, cid, f"派 {cid}（{session}）：{title}", lambda cur: run_add(cur, f"{cid} {session}", cid), lstate,
                    lead_extra_log(a), over)
    except (OSError, C.CardError) as e:
        return fail_midway(done, "寫 lead 卡", str(e), f"card.py do {card_id(lead)} --running \"…\" --log \"派 {cid}\" --apply")
    C.out("OK", f"已派 {cid}（{session}）；lead 卡 {lead.name} Running、Log 已寫")
    return 0


# ---------------------------------------------------------------- accept / reject

def result_head(p: Path, n: int) -> list[str]:
    body = C.read_card(p)["sections"].get("Result", "")
    return [ln for ln in body.split("\n") if ln.strip()][:n]


# lead<N> printed 13 accepts x ~1,387 chars that every later call carried; default keeps only these
ACCEPT_KEEP_RE = re.compile(r"^\[\S+\] (?:WARN|FAIL|STOP|SKIP) |收件檢查|已收 |已提交 |乾跑：")


def cmd_accept(a, root: Path) -> int:
    if getattr(a, "verbose", False):
        return _accept(a, root)
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            rc = _accept(a, root)
    except BaseException:
        sys.stdout.write(buf.getvalue())
        raise
    lines = buf.getvalue().splitlines()
    if rc == 0:
        # the Result head (printed first, up to the first tool line) stays when --lines asks for it
        n = next((i for i, x in enumerate(lines) if x.startswith("[")), len(lines)) if a.lines else 0
        lines = lines[:n] + [x for x in lines[n:] if ACCEPT_KEEP_RE.search(x)]
    for ln in lines:
        print(ln)
    return rc


def _accept(a, root: Path) -> int:
    p = C.find_card(root, a.id)
    lead = lead_card(root, a.lead)
    c = C.read_card(p)
    cid = card_id(p)
    n = a.lines or int(C.load_setting(root, RESULT_LINES_KEY, RESULT_LINES_DEFAULT) or RESULT_LINES_DEFAULT)
    res = result_head(p, n)
    print(f"--- {cid} Result（前 {n} 行）---")
    for ln in res or ["（Result 是空的）"]:
        print(ln)
    target = c["head"].get("owner", "")
    lc = C.read_card(lead)
    caller = a.as_ or lc["head"].get("owner", "")

    # pre-checks: nothing written on refusal
    probs: list[str] = []
    D = C._card_do()
    adds: list[Path] = []
    if a.add and not a.commit:
        probs.append("--add 要配 --commit")
    D.rel_note(a.add)
    for s in a.add or []:
        q = Path(s)
        if not q.is_absolute():
            q = (Path.cwd() / q).resolve()
        if not q.resolve().is_relative_to(root.resolve()):
            probs.append(f"--add 不在根目錄內：{q}")
        elif q.exists():
            adds.append(q)
        else:
            probs.append(f"--add 找不到：{q}")
    if a.commit:
        probs += D.commit_problems(root, a.commit) + D.add_problems(root, adds)
    if not res:
        probs.append(f"{cid} 的 Result 是空的")
    # done by hand (e.g. a sub-lead closed a check card) -> leave the card, still close its session
    # and take it off the lead card's Running
    already = c["head"].get("status") == "done"
    forced: list[str] = []
    # the card's own session or a worker-side role does not accept
    selfp = C.self_close_problem(c["head"].get("kind", ""), target, "accept", cid)
    if selfp:
        probs.append(selfp)
    why_nr = C.no_review_reason(a)
    if already:
        C.out("SKIP", f"{cid} 已是 done：不改這張卡，只關 session、寫 lead 卡")
        for x in evidence_problems(root, p) if res else []:  # review L#### nit 3: show, do not refuse
            C.out("WARN", x)
    else:
        # a2-F01 (accept took todo / doing cards), a2-F03 (accepted before the review file existed)
        kind, old, why_force = c["head"].get("kind", ""), c["head"].get("status", ""), C.force_reason(a)
        why = C.move_problem(kind, old, "done", "accept")
        if why and not why_force:
            probs.append(f"{why}；{C.FORCE_HINT}")
        elif why:
            forced.append(C.force_line(old, "done", "accept", why_force))
        vprobs, vlog = C.verify_gate(root, p, getattr(a, "skip_verify", None), a.apply)
        probs += vprobs
        if vlog:
            forced.append(vlog)
        rv ="" if kind in C.FREE_KINDS else C.review_problem(root, cid)
        if rv and not why_nr:
            probs += [rv, C.review_fix(cid)]
        elif rv:
            forced.append(f"不審收件（{rv}）：{C.one_line(why_nr)}")
            if MUST_REVIEW_RE.search(c["sections"].get("Scope", "")):
                C.out("WARN", "Scope 含 wf-11 必審範圍（10_rulebook/、denylist、launch/、hooks/）；確認不審的理由")
        elif why_nr:
            C.out("WARN", "已有審查結果檔，--no-review 不記")
        if res:
            probs += evidence_problems(root, p)
    lstate = lead_state(a)
    probs += lead_state_problems(root, lead, lstate)
    ss = session_stop(root)
    procs, proc = [], None
    if target:
        procs = ss.list_processes()
        proc, err = ss.pick(procs, target, os.getpid())
        alt = card_worker_sessions(ss, root, procs, p) if proc is None else []
        if len(alt) == 1:  # owner rewritten to a bare role name; the launch record still names the session
            C.out("WARN", f"owner {target} 找不到行程；照啟動紀錄改關 {alt[0]}")
            target = alt[0]
            proc, err = ss.pick(procs, target, os.getpid())
        if proc is None:
            C.out("SKIP", f"不關 session：{err}")
        else:
            ok, why = ss.permit(lc, target, caller, root)
            if not ok:
                probs.append(f"關 {target} 被拒：{why}")
            top = ss.launcher_shell(procs, proc, os.getpid()) or proc
            gits = git_children(ss, procs, top["pid"])
            if gits:
                probs.append(f"{target} 有在跑的 git 子行程，不關：pid {', '.join(str(g['pid']) for g in gits)}；稍後重跑")
    else:
        C.out("SKIP", f"{cid} 沒有 owner，不關 session")
    # (a2-F09): reviewers of this card close with it; a refusal only warns, accept goes on
    found = []
    try:
        procs = procs or ss.list_processes()
        found = reviewer_sessions(ss, procs, cid)
    except Exception as e:
        C.out("WARN", f"列不出行程（{type(e).__name__}），不關 rev-{cid}；收件照做")
    reviewers = []
    for name in [n for n in found if n != target]:
        rp, err = ss.pick(procs, name, os.getpid())
        ok, why = ss.permit(lc, name, caller, root) if rp else (False, err)
        gits = git_children(ss, procs, (ss.launcher_shell(procs, rp, os.getpid()) or rp)["pid"]) if ok else []
        if not ok:
            C.out("WARN", f"不關 {name}：{why}")
        elif gits:
            C.out("WARN", f"不關 {name}：有在跑的 git 子行程 pid {', '.join(str(g['pid']) for g in gits)}；稍後另關")
        else:
            reviewers.append(name)
    gfails, gwarns = accept_gate_problems(root, p, [p, lead, root / D.REVIEW_DIR_REL / f"{cid}.md", *adds])
    # 1 total line + the FAIL lines; WARN details only with --verbose
    nf, nw = (sum(1 for x in xs if not x.startswith("  ")) for xs in (gfails, gwarns))
    C.out("FAIL" if nf else "OK", f"收件檢查（lint、{'、'.join(ACCEPT_CHECKS)}、秘密掃描）：{f'不過 {nf} 項' if nf else '過'}"
          + (f"；警告 {nw} 項" if nw else "") + ("（細節加 --verbose）" if nw and not a.verbose else ""))
    if a.verbose:
        for x in gwarns:
            C.out("WARN", x)
    probs += gfails
    if probs:
        for x in probs:
            C.out("FAIL", x)
        C.out("FAIL", C.verify_refused_note(probs, a.apply))
        return 1
    verdict = C.one_line(a.verdict)
    # wf-10: verdict plus the review file path go into the task card Log (a2-F16)
    rv_rel = (D.REVIEW_DIR_REL / f"{cid}.md").as_posix()
    rv_note = f"；審查 {rv_rel}" if (root / rv_rel).is_file() else ""
    for x in forced:
        C.out("WARN", f"{'' if a.apply else '乾跑：'}卡 Log 記 {x}")
    if not a.apply:
        C.out("OK", f"乾跑：{'' if already else '會把 ' + cid + ' 改 done、清 Waiting 與 Running、Log 寫收件；'}{'關 ' + target + '；' if proc else ''}"
              f"{'關 ' + '、'.join(reviewers) + '；' if reviewers else ''}"
              f"lead 卡 {lead.name} Running 拿掉 {cid}{''.join('、改 ' + k for k in lstate)}、Log 1 行"
              f"{'；提交兩張卡、審查結果檔與 ' + str(len(adds)) + ' 個 --add 檔' if a.commit else ''}；加 --apply 才做")
        # accepting waives the check card, so the dry run has nothing to announce
        return 0

    done: list[str] = []
    if not already:
        qline = quota_log(root, "收工", str(c["head"].get("tier", "") or ""))
        try:
            def fn(ct: C.CardText):
                ct.set_head("status", "done")
                # a2-F17: done cards kept "交 review" in Now
                ct.set_state("Now", f"done（收件 {C.now():%H:%M}）")
                ct.set_state("Next", "")
                # a done card keeps no stale waits or running sessions
                ct.set_state("Waiting", "")
                ct.set_state("Running", "")
                for x in forced:
                    ct.append("Log", f"{C.stamp()} {x}")
                ct.append("Log", f"{C.stamp()} {qline}")
                ct.append("Log", f"{C.stamp()} 收件（{caller or 'lead'}）：{verdict}{rv_note}")
            C.edit_card(p, fn, True)
        except (OSError, C.CardError) as e:
            return fail_midway(done, f"{cid} 改 done", str(e), "")
        done.append(f"{cid} 改 done")
    closed = ""
    if proc:
        sub = argparse.Namespace(name=target, card=str(lead), as_=caller, apply=True)
        rc = ss.stop(sub, root, ss.list_processes, ss.kill_tree, procs=procs, note=False)
        if rc != 0:
            return fail_midway(done, f"關 {target}", f"結束碼 {rc}",
                               f"session_stop --name {target} --card {card_id(lead)} --as {caller} --apply；"
                               f"再 card.py do {card_id(lead)} --log \"收 {cid}\" --apply")
        closed = f"；已關 {target}"
        done.append(f"關 {target}")
    for name in reviewers:  # one at a time through session_stop's own permit
        sub = argparse.Namespace(name=name, card=str(lead), as_=caller, apply=True)
        rc = ss.stop(sub, root, ss.list_processes, ss.kill_tree, procs=procs, note=False)
        if rc != 0:
            C.out("WARN", f"{name} 沒關成（結束碼 {rc}）；另跑 session_stop --name {name} --card {card_id(lead)} "
                          f"--as {caller} --apply")
            continue
        closed += f"{'；已關 ' if not closed else '、'}{name}"
        done.append(f"關 {name}")
    try:
        lead_update(lead, cid, f"收 {cid}：{verdict}{closed}", lambda cur: run_drop(cur, cid), lstate, lead_extra_log(a))
    except (OSError, C.CardError) as e:
        return fail_midway(done, "寫 lead 卡", str(e), f"card.py do {card_id(lead)} --log \"收 {cid}\" --apply")
    C.out("OK", f"已收 {cid}{closed}；lead 卡 {lead.name} Running、Log 已寫")
    C._card_do("card_check").trigger(root, p, True)  # partial / blocked / failed -> check card draft
    if not a.commit:
        return 0
    # L####: lead<N> accepted 10 cards without committing them; 22 files went in only at handoff
    review = (root / D.REVIEW_DIR_REL / f"{cid}.md").resolve()
    own = [p] if not already or not D.add_problems(root, [p]) else []  # a hand-done card may already be committed
    files = own + [lead] + ([review] if review.is_file() and (not D.has_header(review) or not D.add_problems(root, [review]))
                         else []) + adds
    files = list(dict.fromkeys(files))
    # the task card rides as --add-card: do skips other cards given by --add (a2-F18)
    cards = [q for q in files if D.other_card(root, q, lead)]
    ns = argparse.Namespace(id=str(lead), status=None, owner=None, log=None, decision=None, body=None, by=None,
                            add=[str(q) for q in files if q not in cards], add_card=[str(q) for q in cards],
                            commit=a.commit, apply=True,
                            **{i.lower(): None for i in C.STATE_ITEMS})
    rc = D.cmd_do(ns, root)
    if rc != 0:
        C.out("FAIL", f"收件已寫入、提交未完成（結束碼 {rc}）；照上一行補提交")
        return 2
    return 0


def review_reason(root: Path, cid: str) -> str:
    """First body line of the review file plus its path (lead<N> read 4 reviews in full before reject)."""
    rel = (C._card_do().REVIEW_DIR_REL / f"{cid}.md").as_posix()
    f = root / rel
    try:
        _, body = C.split_front(f.read_text(encoding="utf-8-sig"))
    except OSError as e:
        raise C.CardError(f"讀不到審查結果檔 {rel}：{e}") from e
    first = next((ln.strip() for ln in body.splitlines() if ln.strip()), "")
    return f"{first}（見 {rel}）" if first else f"見 {rel}"


def cmd_reject(a, root: Path) -> int:
    p = C.find_card(root, a.id)
    lead = lead_card(root, a.lead)
    cid = card_id(p)
    h = C.read_card(p)["head"]
    kind, old, why_force = h.get("kind", ""), h.get("status", ""), C.force_reason(a)
    old_owner = h.get("owner", "")
    probs: list[str] = []
    forced: list[str] = []
    selfp = C.self_close_problem(kind, old_owner, "reject", cid)
    if selfp:
        probs.append(selfp)
    # a2-F02 (reject reopened done cards); D3 (reject --from-review on a missing or stub review file)
    why = C.move_problem(kind, old, "doing", "reject")
    if why and not why_force:
        probs.append(f"{why}；{C.FORCE_HINT}")
    elif why:
        forced.append(C.force_line(old, "doing", "reject", why_force))
    reason = C.one_line(a.reason or "")
    if getattr(a, "from_review", False):
        rv = "" if kind in C.FREE_KINDS else C.review_problem(root, cid)
        if rv and not why_force:
            probs += [rv, f"補救：等 reviewer 寫完再重跑；不經審查就改用 --reason \"<原因>\"，或{C.FORCE_HINT}"]
        elif rv:
            forced.append(f"退回未附審查（{rv}）：{C.one_line(why_force)}")
        else:
            reason = "；".join(x for x in (reason, review_reason(root, cid)) if x)
    if not reason and not probs:
        raise C.CardError("--reason 是空的")
    lstate, extra = lead_state(a), lead_extra_log(a)
    probs += lead_state_problems(root, lead, lstate)
    if probs:
        for x in probs:
            C.out("FAIL", x)
        C.out("FAIL", "未動檔")
        return 1
    new_worker = getattr(a, "new_worker", False)
    for x in forced:
        C.out("WARN", f"{'' if a.apply else '乾跑：'}卡 Log 記 {x}")
    if not a.apply:
        C.out("OK", f"乾跑：會把 {cid} 改 doing{'、清 owner' if new_worker else ''}、Next 寫退回原因、Log 1 行；lead 卡 {lead.name}"
              f"{''.join(' 改 ' + k + '、' for k in lstate)} Log {2 if extra else 1} 行；加 --apply 才做")
        return 0
    done: list[str] = []
    try:
        def fn(ct: C.CardText):
            ct.set_head("status", "doing")
            if new_worker:
                ct.set_head("owner", "")
            ct.set_state("Next", f"退回：{reason}；改完再交 review")
            for x in forced:
                ct.append("Log", f"{C.stamp()} {x}")
            ct.append("Log", f"{C.stamp()} 退回{'（換人）' if new_worker else ''}：{reason}")
        C.edit_card(p, fn, True)
    except (OSError, C.CardError) as e:
        return fail_midway(done, f"{cid} 改 doing", str(e), "")
    done.append(f"{cid} 改 doing")
    try:
        lead_update(lead, cid, f"退回 {cid}：{reason}", None, lstate, extra)
    except (OSError, C.CardError) as e:
        return fail_midway(done, "寫 lead 卡", str(e), f"card.py do {card_id(lead)} --log \"退回 {cid}\" --apply")
    C.out("OK", f"已退回 {cid}")
    if new_worker:
        C.out("OK", f"換人：開新 worker 用 card.py dispatch --card {cid} --lead {card_id(lead)} --apply")
        if old_owner:
            C.out("WARN", f"原 session {old_owner} 未關：session_stop.py --name {old_owner} --card {card_id(lead)} --apply")
        return 0
    # one notice through the sender; a send that fails only warns (the card is already written)
    msg, owner = f"{cid} rejected, see card", C.read_card(p)["head"].get("owner", "")
    if not owner:
        C.out("WARN", f"通知未送：卡的 owner 是空的；查 lead 卡 Running 找 session，換掉 <session> 照貼：{send_line('<session>', msg)}")
        return 0
    why = send_notice(root, getattr(a, "sender", None), owner, msg)
    C.out("WARN", f"通知未送（{why}）；照貼：{send_line(owner, msg)}") if why else C.out("OK", f"已送 {owner}：{msg}")
    return 0


def send_line(to: str, msg: str) -> str:
    """One SendMessage call the caller pastes as is."""
    return f"SendMessage({json.dumps({'to': to, 'message': msg}, ensure_ascii=False)})"


SEND_ENV = "AI_SEND_CMD"
SEND_TIMEOUT_S = 30


def send_notice(root: Path, sender: str | None, to: str, msg: str) -> str:
    """Card L#### N3: run the sender as `<sender> <to> <msg>`; '' when sent, else why not.
    No sender ships with the repo (SendMessage is a session tool, L####); env AI_SEND_CMD names one."""
    cmd = sender or os.environ.get(SEND_ENV, "")
    if not cmd.strip():
        return f"沒有送訊器（環境變數 {SEND_ENV} 沒設）"
    argv = shlex.split(cmd, posix=os.name != "nt")
    if argv and argv[0].endswith(".py"):
        argv = [sys.executable] + argv
    try:
        r = subprocess.run(argv + [to, msg], cwd=root, capture_output=True, stdin=subprocess.DEVNULL,
                           timeout=SEND_TIMEOUT_S)
    except (OSError, subprocess.SubprocessError) as e:
        return f"送訊器跑不起來：{type(e).__name__}: {e}"
    if r.returncode != 0:
        tail = (r.stdout + r.stderr).decode("utf-8", "replace").strip().splitlines()
        return f"送訊器結束碼 {r.returncode}" + (f"：{tail[-1]}" if tail else "")
    return ""


# ---------------------------------------------------------------- scope

def scope_path_problem(path: str) -> str:
    """Card L#### N2: a write path is one whole path from the repo root (file, or dir ending in /)."""
    p = path.strip().replace("\\", "/")
    if "到" in p:
        return f"路徑含「到」（寫成範圍），要逐檔或逐目錄列全路徑：{path}"
    if "/" not in p:
        return f"不是全路徑（沒有 /），要寫相對根目錄的完整路徑：{path}"
    if re.match(r"^[A-Za-z]:|^/", p):
        return f"要相對根目錄，不寫磁碟路徑：{path}"
    return ""


# "X 包（位置以 `…/README.md` 為準）" passed because the backticked path was a pointer, not the write target.
SCOPE_POINTER_RE = re.compile(r"位置(?:以|見|依|看)|為準")


def scope_write_problems(scope: str) -> list[str]:
    """N2: `到` ranges and bare file names on the write line got blocked by scope-write later."""
    probs: list[str] = []
    for ln in scope.split("\n"):
        if not C.WRITE_RE.match(ln):
            continue
        paths = re.findall(r"`([^`]+)`", ln)
        rest = re.sub(r"`[^`]*`", "", ln)
        if not paths:
            probs.append(f"可寫行要用反引號逐一寫路徑：{ln.strip()[:60]}")
        if "到" in rest:
            probs.append(f"可寫行含「到」（寫成範圍），要逐檔或逐目錄列全路徑：{ln.strip()[:60]}")
        if SCOPE_POINTER_RE.search(rest):
            probs.append(f"可寫行用描述指位置（「位置以…為準」），反引號裡要寫寫入目標的字面路徑：{ln.strip()[:60]}")
        probs +=[x for x in (scope_path_problem(q) for q in paths) if x]
    return probs


def cmd_scope(a, root: Path) -> int:
    p = C.find_card(root, a.id)
    cid = card_id(p)
    c = C.read_card(p)
    probs: list[str] = []
    if c["head"].get("status") == "done":
        probs.append(f"{cid} 已是 done，不改 Scope")
    if "Scope" not in c["sections"]:
        probs.append(f"{cid} 缺段 ## Scope")
    paths = list(dict.fromkeys(q.strip().replace("\\", "/") for q in a.add_path if q.strip()))
    probs += [x for x in (scope_path_problem(q) for q in paths) if x]
    lines = c["sections"].get("Scope", "").split("\n")
    have = {q.replace("\\", "/") for ln in lines if C.WRITE_RE.match(ln) for q in re.findall(r"`([^`]+)`", ln)}
    new = [q for q in paths if q not in have]
    if probs:
        for x in probs:
            C.out("FAIL", x)
        C.out("FAIL", "未動檔")
        return 1
    if not new:
        C.out("SKIP", f"{cid} 可寫行已有：{' '.join(paths)}")
        return 0
    add = " ".join(f"`{q}`" for q in new)
    note = f"；{C.one_line(a.reason)}" if a.reason and a.reason.strip() else ""
    log = f"{C.stamp()} Scope 可寫加 {add}{note}"

    def fn(ct: C.CardText):
        i, end = ct._span("Scope")
        for k in range(i + 1, end):
            ln = ct.lines[k]
            if C.WRITE_RE.match(ln):
                m = re.search(r"([。.]?\s*)$", ln)
                ct.lines[k] = ln[:m.start()] + ("、" if "`、`" in ln else " ") + add + m.group(1)
                break
        else:
            ct.lines.insert(i + 1, f"- 可寫：{add}。")
        ct.append("Log", log)
    text = C.edit_card(p, fn, False)
    lint = C._card_do().lint_text(p, text, C.state_field_limits(root))
    if lint:
        for x in lint:
            C.out("FAIL", f"改後 lint：{x}")
        C.out("FAIL", "未動檔")
        return 1
    if not a.apply:
        C.out("OK", f"乾跑：會在 {p.name} Scope 可寫行加 {add}、Log 1 行；加 --apply 才做")
        return 0
    C.edit_card(p, fn, True)
    C.out("OK", f"已改 {p.name}：Scope 可寫加 {add}；Log 1 行")
    return 0


# ---------------------------------------------------------------- send-review

def cmd_send_review(a, root: Path) -> int:
    """Task card Log 1 line after launch.py reviewer (a2-F16: the 送審 line was only on the lead card)."""
    p = C.find_card(root, a.id)
    cid = card_id(p)
    name = C.one_line(a.reviewer)
    if not name or re.search(r"\s", a.reviewer.strip()):
        raise C.CardError("--reviewer 要給 session 名，不可含空白")
    rv_rel = (C._card_do().REVIEW_DIR_REL / f"{cid}.md").as_posix()
    line = f"{C.stamp()} 送審（{name}）：結果檔 {rv_rel}"
    C.edit_card(p, lambda ct: ct.append("Log", line), a.apply)
    C.out("OK", f"{'已加' if a.apply else '乾跑：會加'} {p.name} Log：{line}" + ("" if a.apply else "；加 --apply 才做"))
    return 0
