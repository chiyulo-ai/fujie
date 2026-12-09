"""handoff
用途：交棒 6 步裡可程式化的幾步（check、start、takeover、reclaim、release）。
用法：python handoff.py [--root DIR] check|start|takeover|reclaim|release <卡> [選項] [--apply]；reclaim 必帶 --reason；start 遇待命前任預設先放行、關前任；--next-from <檔> 讀檔當 Next；未到交棒門檻要 --reason "理由"；使用者下令立即交棒加 --user-order "HH:mm 摘要"；start 遇交棒前檢查不過預設擋，加 --force "理由" 放行並寫 Log
結束碼：0 成｜1 WARN（檢查不過、start 遭檢查擋或缺 --reason 或 Next 超上限而未動檔、release 條件未齊）、參數錯、找不到卡（都未動檔）｜2 FAIL 中途失敗（已清 previous 但關前任失敗）
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "card"))
import card as C  # noqa: E402

sys.path.insert(0, str(HERE.parents[1] / "components" / "usage-stats"))
import usage_stats as US  # noqa: E402

SENTENCE_ENDS = getattr(C, "SENTENCE_ENDS", "。；;")  # same cut points as card.py

sys.path.insert(0, str(HERE))


def load_review():
    """Card L####: imported lazily so a missing or broken clean_review never stops handoff.py."""
    import clean_review
    return clean_review

TOOL = "handoff"
STANDBY_KEY = "common.session.standby_minutes"  # value: {"min": 20, "max": 55} or a plain number (min)
STANDBY_DEFAULT = 20
STANDBY_MAX_DEFAULT = 55
INTERVENE = "使用者要求介入"  # older reclaim lines; release still reads it
RECLAIM = "收回負責"  # reclaim Log line: 收回負責：<old> 收回；<new> 待關；理由：<reason>
# English labels read alongside the Chinese ones (terms.md in en-rulebook scratch)
INTERVENE_EN = "user intervened"
RECLAIM_EN = "Reclaimed"
HANDOFF_PREFIXES = ("交棒：", "Handoff:")


def took_over(t: str, who: str) -> bool:
    """Log text (stamp stripped) is a takeover line for `who`: 接手：<who> … or Took over: <who>."""
    return bool(re.match(r"(?:接手[:：]\s*" + re.escape(who) + r"\s|Took over:\s*" + re.escape(who) + r"(?:\s|$))", t))
USAGE_EXAMPLES = {
    "": "python handoff.py check 20_shared/20_work/cards/L0001_lead.md",
    "check": "python handoff.py check 20_shared/20_work/cards/L0001_lead.md",
    "start": "python handoff.py start 20_shared/20_work/cards/L0001_lead.md --to lead<N> --apply",
    "takeover": 'python handoff.py takeover 20_shared/20_work/cards/L0001_lead.md --now "…" --next "…" --apply',
    "reclaim": 'python handoff.py reclaim 20_shared/20_work/cards/L0001_lead.md --as lead<N> --reason "使用者要我收回：…" --apply',
    "release": "python handoff.py release 20_shared/20_work/cards/L0001_lead.md",
}


class UsageParser(C.UsageParser):
    tool = "handoff"
    examples = USAGE_EXAMPLES
EVIDENCE_KEY = "common.session.handoff_evidence_words"
EVIDENCE = ("證據", "Evidence", "evidence")  # fallback when the settings table is unreadable


def evidence_words(root: Path) -> tuple[str, ...]:
    v = C.load_setting(root, EVIDENCE_KEY, None)
    words = tuple(str(x) for x in v if str(x).strip()) if isinstance(v, list) else ()
    return words or EVIDENCE


def has_evidence(text: str, words: tuple[str, ...]) -> bool:
    """ASCII words match as whole words, any case (paths like .../no_evidence_x/ do not count); others as substrings."""
    for w in words:
        if w.isascii():
            if re.search(r"(?<![A-Za-z0-9_])" + re.escape(w) + r"(?![A-Za-z0-9_])", text, re.I):
                return True
        elif w in text:
            return True
    return False


HANDOFF_KEY = "common.session.handoff_point"
PROJECTS = None  # Claude Code transcripts dir; None = ~/.claude/projects (tests override)
USAGE_SCREEN = HERE.parent / "usage" / "usage_screen.py"  # tests override with a fake
USAGE_JSON_REL = "20_shared/20_work/usage/usage_screen.json"
USAGE_TIMEOUT_S = 120  # usage_screen's own --timeout is 60
ARCHIVE_PY = HERE.parent / "archive" / "archive.py"  # tests override with a fake
ARCHIVE_MAX = 2          # per takeover; leads take over several times a day, so the backlog still drains
ARCHIVE_TIMEOUT_S = 600  # archive.py: 120 s per step, 2 steps per session


def out(level: str, msg: str) -> None:
    C.out(level, msg, TOOL)


def last_reply_path(root: Path, session: str) -> Path:
    return root / "20_shared" / "20_work" / "records" / "raw" / f"{session}.last.md"


def launch_path(root: Path) -> Path:
    return root / "20_shared" / "10_agents" / "claude-code" / "launch" / "launch.py"


def stop_path() -> Path:
    return HERE.parent / "session-stop" / "session_stop.py"


def git_dirty(root: Path) -> list[str] | None:
    """Paths with uncommitted changes (relative, forward slashes); None when git is unavailable."""
    try:
        r = subprocess.run(["git", "-C", str(root), "status", "--porcelain", "-z"],
                           capture_output=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if r.returncode != 0:
        return None
    paths, parts = [], r.stdout.decode("utf-8", errors="replace").split("\0")
    i = 0
    while i < len(parts):
        e = parts[i]
        if len(e) > 3:
            paths.append(e[3:].replace("\\", "/"))
            if e[0] in "RC":  # rename/copy: next field is the source path
                i += 1
        i += 1
    return paths


def is_listed(path: str, listed: str) -> bool:
    listed = listed.replace("\\", "/")
    p = path.rstrip("/")
    while p:
        if p in listed:
            return True
        if "/" not in p:
            break
        p = p.rsplit("/", 1)[0]
    return False


def card_scope(root: Path, card_path: Path, c: dict) -> list[str] | None:
    """Card L####: own card file, Scope write-line paths, own scratch dir; None when no write line."""
    paths = []
    for ln in c["sections"].get("Scope", "").split("\n"):
        if C.WRITE_RE.match(ln):
            paths += [s.strip().replace("\\", "/") for s in re.findall(r"`([^`]+)`", ln)]
    if not paths:
        return None
    try:
        paths.append(card_path.resolve().relative_to(root.resolve()).as_posix())
    except ValueError:
        pass
    cid = str(c["head"].get("id", "")).strip()
    if cid:
        paths.append(f"20_shared/20_work/scratch/{cid}/")
    return [p for p in paths if p]


def in_scope(path: str, scope: list[str]) -> bool:
    """True if path is inside a scope entry, or is a dir (untracked) that contains one."""
    p = path.replace("\\", "/")
    for s in scope:
        sd = s.rstrip("/")
        if p.rstrip("/") == sd or p.startswith(sd + "/"):
            return True
        if p.endswith("/") and s.startswith(p):
            return True
    return False


def running_done_problems(root: Path, running: str) -> list[str]:
    """Card L####: a Running entry whose card is already done."""
    probs = []
    for ent in (e.strip() for e in (running or "").split("；")):
        m = re.match(r"^([A-Za-z]+\d+)\b", ent)
        if not m:
            continue
        try:
            done = C.read_card(C.find_card(root, m.group(1)))["head"].get("status") == "done"
        except (C.CardError, OSError):
            continue
        if done:
            probs.append(f"Running 列到已 done 的卡：{ent}；先從 Running 拿掉（card.py do <lead 卡> --running \"…\" --apply）")
    return probs


def check_problems(root: Path, card_path: Path, session: str | None, reply: Path | None,
                   dirty: list[str] | None) -> tuple[list[str], list[str]]:
    """Return (problems, warnings) for the pre-handoff check."""
    c = C.read_card(card_path)
    probs, warns = [], []
    st = c["state"]
    missing = [i for i in C.STATE_ITEMS if i not in st]
    if missing:
        probs.append(f"State 缺項：{'、'.join(missing)}")
    if not st.get("Next", "").strip():
        probs.append("State 的 Next 是空的")
    probs += running_done_problems(root, st.get("Running", ""))
    session = session or c["head"].get("owner", "")
    if not session:
        probs.append("卡的 owner 是空的；給 --session")
    reply = reply or (last_reply_path(root, session) if session else None)
    reply_text = ""
    if reply is None or not reply.is_file():
        # W03: the default file is written by a vendor Stop hook; without one, pass the file yourself
        probs.append(f"最後回覆檔不存在：{reply}；沒有 Stop hook 存回覆時，把最後回覆存成檔再加 --reply <檔>")
    else:
        reply_text = reply.read_text(encoding="utf-8", errors="replace")
    if dirty is None:
        warns.append("讀不到 git 狀態，未檢查未提交的檔")
    else:
        listed = reply_text + "\n" + c["sections"].get("State", "")
        scope = card_scope(root, card_path, c)
        if scope is not None:
            outside = [p for p in dirty if not in_scope(p, scope)]
            if outside:
                warns.append(f"範圍外的未提交檔 {len(outside)} 個，不算本卡（別的 session 的）")
            dirty = [p for p in dirty if in_scope(p, scope)]
        for p in dirty:
            if not is_listed(p, listed):
                probs.append(f"未提交，也沒列在「未提交」：{p}")
    return probs, warns


def standby(root: Path) -> tuple[int, int]:
    """(min, max) standby minutes from settings; defaults 20 and 55."""
    v = C.load_setting(root, STANDBY_KEY, None)
    lo, hi = STANDBY_DEFAULT, STANDBY_MAX_DEFAULT
    try:
        if isinstance(v, dict):
            lo = int(v.get("min", lo))
            hi = int(v.get("max", hi))
        elif v is not None:
            lo = int(v)
    except (TypeError, ValueError):
        pass
    return lo, hi


def sessions_dir(root: Path) -> Path:
    return root / "20_shared" / "20_work" / "usage" / "sessions"


def launch_dir(root: Path) -> Path:
    return root / "20_shared" / "20_work" / "usage" / "launch"


LEAD_ROLES = ("lead", "sub-lead")


def successor_role(root: Path, c: dict, old: str) -> tuple[str, str]:
    """(role, warning). Card L#### (a3-F07): a kind-lead card's successor keeps the predecessor's launch role,
    so a sub-lead hand-off no longer starts as lead; the card or session name is never read."""
    if c["head"].get("kind") != "lead":
        return "worker", ""
    role = ""
    if old and re.fullmatch(r"[\w.-]+", old) and old not in (".", ".."):
        try:
            rec = json.loads((launch_dir(root) / f"{old}.json").read_text(encoding="utf-8"))
            role = rec.get("role", "") if isinstance(rec, dict) else ""
        except (OSError, UnicodeDecodeError, ValueError):
            role = ""
    if role in LEAD_ROLES:
        return role, ""
    return "lead", f"找不到 {old} 的 lead 或 sub-lead 啟動紀錄，role 預設 lead；sub-lead 卡加 --role sub-lead"


def status_tokens(root: Path, session: str) -> int | None:
    """context_tokens from sessions/<session>.status.json; None when missing or unreadable."""
    if not re.fullmatch(r"[\w.-]+", session or "") or session in (".", ".."):
        return None
    try:
        v = json.loads((sessions_dir(root) / f"{session}.status.json").read_text(encoding="utf-8"))["context_tokens"]
        return int(v)
    except (OSError, UnicodeDecodeError, ValueError, KeyError, TypeError):
        return None


def under_threshold(root: Path, old: str, role: str, reason: str) -> tuple[bool, str]:
    """Card L#### D3: (refuse, Log line). Below the handoff threshold start needs --reason; refuse=True means stop."""
    if role not in LEAD_ROLES:
        return False, ""        # workers and reviewers have no handoff threshold (ct-06)
    key = role.replace("-", "_")
    limit = handoff_limit(root, key)
    tokens = status_tokens(root, old)
    if tokens is None or not limit:
        out("WARN", f"讀不到 {old} 的 context_tokens 或交棒門檻，未比門檻")
        return False, ""
    if tokens >= limit:
        return False, ""
    gap = f"{old} context {tokens:,}，未到交棒門檻 {limit:,}（{HANDOFF_KEY} {key}）"
    if not reason:
        out("WARN", gap)
        out("FAIL", '未到門檻交棒要寫理由：加 --reason "理由"（寫進 Log），未動檔')
        return True, ""
    out("WARN", f"{gap}；理由：{reason}")
    return False, f"{C.stamp()} 未到門檻交棒：{gap}；理由：{reason}"


def read_next(root: Path, src: str) -> tuple[str | None, str]:
    """Card L#### D2: (Next text, problem); the length is checked before any write."""
    f = Path(src)
    if not f.is_absolute():
        f = (Path.cwd() / f).resolve()
        out("OK", f"--next-from 絕對路徑：{f}")
    try:
        text = C.one_line(f.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError) as e:
        return None, f"--next-from 讀不到 {f}：{type(e).__name__}"
    if not text:
        return None, f"--next-from 檔是空的：{f}"
    over = C.state_over({"Next": text}, C.state_field_limits(root))
    if over:
        # cut at the last sentence end that fits and point to the file, which keeps the full
        # text, instead of refusing (refusals made the successor rewrite next.md)
        try:
            shown = f.resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            shown = f.as_posix()
        cap, tail = C.state_field_limits(root)["next"], f"；全文見 {shown}"
        keep = max(cap - len(tail), 0)
        i = max(text.rfind(ch, 0, keep) for ch in SENTENCE_ENDS)
        cut = text[:i + 1] if i > 0 else text[:keep]
        out("WARN", f"--next-from {len(text)} 字超上限 {cap}：截到 {len(cut)} 字，後接全文路徑")
        return cut + tail, ""
    out("OK", f"--next-from {len(text)} 字，未超上限 {C.state_field_limits(root).get('next')}")
    return text, ""


def handoff_limit(root: Path, role: str) -> int:
    """Handoff threshold for role; setting is a number or {"lead": n, "sub_lead": n}; 0 = no threshold or unknown.
    Workers and reviewers have no key: they auto-compact instead (ct-06)."""
    v = C.load_setting(root, HANDOFF_KEY, 0)
    try:
        if isinstance(v, dict):
            v = v.get(role.replace("-", "_"), 0)
        return int(v or 0)
    except (TypeError, ValueError):
        return 0


def prev_usage(root: Path, prev: str, projects: Path | None = None,
               role: str = "worker") -> tuple[str | None, str | None]:
    """(Log body, warning) for the predecessor's transcript usage; never raises."""
    mp = sessions_dir(root) / f"{prev}.json"
    if not mp.is_file():
        return None, f"沒有 {mp}，未算 {prev} 的用量"
    try:
        meta = json.loads(mp.read_text(encoding="utf-8"))
        tp = US.find_transcript(meta.get("session_id", ""), projects)
        if tp is None:
            return None, f"找不到 {prev} 的對話紀錄檔，未算用量"
        s = US.summarize(tp)
        body = f"用量：{prev} {US.one_line(s)}"
    except (OSError, ValueError, AttributeError, TypeError, KeyError) as e:
        return None, f"算不出 {prev} 的用量：{e}"
    limit = handoff_limit(root, role)
    if limit and s["ctx_max"] > limit:
        over = f"超過交棒門檻 {limit:,} 的 {s['ctx_max'] - limit:,}"
        return f"{body}；{over}", f"{prev} {over}"
    return body, None


def ts_parse(s: str) -> datetime:
    return datetime.strptime(s, "%Y-%m-%d %H:%M")


def release_at(takeover_stamp: str, need: int) -> str:
    """HH:mm when release first passes the standby minimum, counted the same way release_status does."""
    return (ts_parse(takeover_stamp) + timedelta(minutes=need)).strftime("%H:%M")


def terms_since_trim(c: dict) -> int:
    """Lead terms started since the last `card.py trim` mark (same count as card.py lint)."""
    terms = 0
    for ln in c["sections"].get("Log", "").split("\n"):
        if C.TRIM_MARK in ln:
            terms = 0
        elif C.TERM_RE.match(ln):
            terms += 1
    return terms


def term_start(c: dict, who: str) -> str | None:
    """Stamp of the last `接手：<who> 上任` Log line; None when there is none."""
    pat = re.compile(r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}) (?:接手[:：]\s*" + re.escape(who) + r"\s*上任|Took over:\s*"
                     + re.escape(who) + r"(?:\s|$))")
    hit = None
    for ln in c["sections"].get("Log", "").split("\n"):
        m = pat.match(ln)
        if m:
            hit = m.group(1)
    return hit


def trim_lead_log(root: Path, p: Path, c: dict, old: str, apply: bool) -> None:
    """Card L####: before the next lead's pack is built, move Log lines older than the outgoing lead's term."""
    every = C.load_setting(root, C.CLEANUP_EVERY_KEY, C.CLEANUP_EVERY_DEFAULT)
    every = every if isinstance(every, int) else C.CLEANUP_EVERY_DEFAULT
    terms = terms_since_trim(c)
    if every <= 0 or terms < every:
        out("SKIP", f"清 Log：上次清理後 {terms} 任，未達 {C.CLEANUP_EVERY_KEY}＝{every}")
        return
    cut = term_start(c, old)
    if not cut:
        out("SKIP", f"清 Log：Log 沒有「接手：{old} 上任」，不清")
        return
    out("OK", f"清 Log：留 {cut} 起（{old} 上任），Decisions 不動")
    argv = ["--root", str(root), "trim", str(p), "--log-before", cut] + (["--apply"] if apply else [])
    try:
        rc = C.main(argv)
    except Exception as e:  # noqa: BLE001  a failed trim never blocks the handoff
        out("WARN", f"清 Log 失敗，不擋交棒：{type(e).__name__} {e}")
        return
    if rc != 0:
        out("WARN", f"清 Log 結束碼 {rc}，不擋交棒")


def usage_line(windows: dict) -> str:
    def pct(k: str | None) -> str:
        v = (windows.get(k) or {}).get("used_percentage") if k else None
        return "?" if v is None else f"{v:g}%"
    frontier = next((k for k in sorted(windows) if k.startswith("seven_day_")), None)
    return f"5h {pct('five_hour')}｜7d {pct('seven_day')}｜frontier 週 {pct(frontier)}"


def running_status(root: Path, running: str, now: datetime) -> list[str]:
    """Card L####: 1 line per Running session from its status.json, so the successor need not read raw json.
    The status file is rewritten every turn; its age is the last activity, not a process check."""
    rows = []
    for ent in (e.strip() for e in running.split("；")):
        parts = ent.split()
        if len(parts) < 2:
            continue
        cid, name = parts[0], parts[-1]
        f = sessions_dir(root) / f"{name}.status.json"
        try:
            at = datetime.fromisoformat(json.loads(f.read_text(encoding="utf-8"))["updated_at"])
        except (OSError, ValueError, KeyError, TypeError):
            rows.append(f"Running {cid} {name}：沒有狀態檔或讀不到")
            continue
        mins = max(0, int((now - at).total_seconds() // 60))
        rows.append(f"Running {cid} {name}：最後動作 {at:%m-%d %H:%M}（{mins} 分前）")
    return rows


def redirect_reports(root: Path, lead: Path, running: str, me: str, prev: str, apply: bool) -> None:
    """Card L#### T2: after lead<N> handed off, operator-L#### still reported to lead<N> (7 calls, 1.27M input tokens).
    Cards carry no dispatcher field (wf-02); workers read the dispatch line in their card Log, so a new line
    of the same shape names the successor. Running workers do not reread the card: print 1 paste line each."""
    lid = lead.stem.split("_")[0]
    for ent in (e.strip() for e in running.split("；")):
        parts = ent.split()
        if len(parts) < 2:
            continue
        cid, name = parts[0], parts[-1]
        try:
            q = C.find_card(root, cid)
            st = C.read_card(q)["head"].get("status", "")
        except (OSError, C.CardError) as e:
            out("WARN", f"{cid} 找不到卡，回報對象沒改：{e}")
            continue
        if st == "done":
            continue
        line = f"派工（{lid} {me}）：交棒接手（前任 {prev}），回報改送 {me}"
        box = {}

        def fn(ct, line=line, box=box):
            box["scope"] = scope_report_to(ct, me)
            ct.append("Log", f"{C.stamp()} {line}")
        if apply:
            try:
                C.edit_card(q, fn, True)
            except (OSError, C.CardError) as e:
                out("WARN", f"{cid} Log 沒寫回報對象：{e}")
                continue
        else:
            try:
                fn(C.CardText(q.read_text(encoding="utf-8")))
            except (OSError, C.CardError):
                pass
        msg = json.dumps({"to": name, "message": f"{cid} 派工者改為 {me}，回報送 {me}"}, ensure_ascii=False)
        sc = f"、Scope 回報對象 {box['scope']} 行改為 {me}" if box.get("scope") else ""
        out("OK", f"{'' if apply else '乾跑：'}{cid} Log 加回報對象 {me}{sc}；照貼：SendMessage({msg})")


# Scope "回報送 <old>" stayed after the Log redirect, so workers kept reporting to the old name.
REPORT_TO_RE = re.compile(r"(回報(?:改送|送|給)?\s*[:：]?\s*)([A-Za-z][\w.-]*)")


def scope_report_to(ct, me: str) -> int:
    """Rewrite the report-to name on Scope lines to me; returns how many lines changed (0 when Scope is missing)."""
    try:
        i, end = ct._span("Scope")
    except C.CardError:
        return 0
    n = 0
    for k in range(i + 1, end):
        new = REPORT_TO_RE.sub(lambda m: m.group(1) + me, ct.lines[k])
        if new != ct.lines[k]:
            ct.lines[k], n = new, n + 1
    return n


def read_usage(root: Path, apply: bool) -> None:
    """Card L####: each lead term reads /usage once; failures only WARN, never block the takeover."""
    tag = "[usage-screen]"
    if not apply:
        print(f"{tag} SKIP 乾跑：上任時會跑 {USAGE_SCREEN.name} --apply")
        return
    if not USAGE_SCREEN.is_file():
        print(f"{tag} WARN 找不到 {USAGE_SCREEN}，未讀用量")
        return
    try:
        r = subprocess.run([sys.executable, str(USAGE_SCREEN), "--apply"], cwd=str(root),
                           capture_output=True, timeout=USAGE_TIMEOUT_S)
    except (OSError, subprocess.TimeoutExpired) as e:
        print(f"{tag} WARN 讀用量失敗，不擋上任：{type(e).__name__}")
        return
    if r.returncode != 0:
        tail = r.stdout.decode("utf-8", errors="replace").strip().splitlines()[-1:] or [""]
        print(f"{tag} WARN 結束碼 {r.returncode}，不擋上任：{tail[0]}")
        return
    try:
        data = json.loads((root / USAGE_JSON_REL).read_text(encoding="utf-8"))
        print(f"{tag} OK {usage_line(data['windows'])}")
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        print(f"{tag} WARN 讀不到 {USAGE_JSON_REL}：{type(e).__name__}")


def run_archive(root: Path, apply: bool) -> None:
    """Card L####: daily archive without a scheduler; each lead takeover runs archive.py run --apply.
    Failures only WARN, never block the takeover."""
    tag = "[archive]"
    cmd = [sys.executable, str(ARCHIVE_PY), "--root", str(root), "run", "--max", str(ARCHIVE_MAX), "--apply"]
    if PROJECTS is not None:
        cmd[5:5] = ["--projects-dir", str(PROJECTS)]
    if not apply:
        print(f"{tag} SKIP 乾跑：上任時會跑 {ARCHIVE_PY.name} run --max {ARCHIVE_MAX} --apply")
        return
    if not ARCHIVE_PY.is_file():
        print(f"{tag} WARN 找不到 {ARCHIVE_PY}，未封存")
        return
    try:
        r = subprocess.run(cmd, cwd=str(root), stdin=subprocess.DEVNULL, capture_output=True,
                           timeout=ARCHIVE_TIMEOUT_S)
    except (OSError, subprocess.TimeoutExpired) as e:
        print(f"{tag} WARN 封存失敗，不擋上任：{type(e).__name__}")
        return
    lines = r.stdout.decode("utf-8", errors="replace").strip().splitlines()
    if r.returncode != 0:
        bad = [ln for ln in lines if " FAIL " in ln or " WARN " in ln][:1] or lines[-1:] or [""]
        print(f"{tag} WARN 結束碼 {r.returncode}，不擋上任：{bad[0]}")
        return
    print(lines[-1] if lines else f"{tag} OK 封存完成")


# ---------------------------------------------------------------- commands

def reply_arg(a) -> Path | None:
    """--reply as an absolute path, printed when given relative (co-06); None when not given."""
    v = getattr(a, "reply", None)
    if not v:
        return None
    p = Path(v)
    if not p.is_absolute():
        p = Path.cwd() / p
        out("OK", f"--reply 絕對路徑：{p}")
    return p


def cmd_check(a, root: Path) -> int:
    p = C.find_card(root, a.card)
    probs, warns = check_problems(root, p, a.session, reply_arg(a), git_dirty(root))
    for w in warns:
        out("WARN", w)
    for pr in probs:
        out("FAIL", pr)
    if probs:
        out("WARN", f"交棒前檢查不過：{len(probs)} 項")
        return 1
    out("OK", f"交棒前檢查通過：{p}")
    return 0


def cmd_start(a, root: Path) -> int:
    p = C.find_card(root, a.card)
    c = C.read_card(p)
    old = a.as_ or c["head"].get("owner", "")
    if not old:
        raise C.CardError("卡的 owner 是空的；給 --as <自己的 session 名>")
    if a.to == old:
        raise C.CardError("接手者和自己同名")
    prev = c["head"].get("previous", "")
    order = user_order_time(getattr(a, "user_order", None))
    # every refusal below runs before release_prev or any write
    nxt = None
    if getattr(a, "next_from", None):
        nxt, why = read_next(root, a.next_from)
        if nxt is None:
            out("FAIL", f"{why}；未動檔")
            return 1
    role, role_why = (a.role, "") if a.role else successor_role(root, c, old)
    reason = C.one_line(getattr(a, "reason", None) or "") or (f"使用者 {order} 下令立即交棒" if order else "")
    refuse, reason_line = under_threshold(root, old, role, reason)
    if refuse:
        return 1
    # (a2-F21): ct-07 step 1 is enforced; checked before release_prev so a refusal changes no file
    # sub-lead and workers cannot write records/raw; --reply points at a draft they can write
    probs, _ = check_problems(root, p, old, reply_arg(a), git_dirty(root))
    if nxt:
        probs = [pr for pr in probs if pr != "State 的 Next 是空的"]
    force = C.one_line(getattr(a, "force", None) or "")
    for pr in probs:
        out("WARN" if force else "FAIL", f"檢查未過：{pr}")
    if probs and not force:
        out("FAIL", f"交棒前檢查不過 {len(probs)} 項，未動檔；補齊後重跑，或加 --force \"理由\"（寫進 Log）")
        return 1
    if prev:
        rc = release_prev(root, p, prev, old, a.apply, order)
        if rc != 0:
            return rc
        c = C.read_card(p)
    running = C.one_line(c["state"].get("Running", ""))
    if c["head"].get("kind") == "lead" and running:
        # successors started with sessions still to collect or close (LE17, 25 times)
        out("WARN", f"Running 還有 session：{running}；交棒前先收件或關掉，或寫進 State 交給接手者")
    if role_why:
        out("WARN", role_why)
    if c["head"].get("kind") == "lead":
        trim_lead_log(root, p, c, old, a.apply)
    line = f"{C.stamp()} 交棒：{old} → {a.to}；{old} 待命，不改檔"
    force_line = (f"{C.stamp()} 交棒前檢查不過 {len(probs)} 項，--force 放行：{force}"
                  if probs and force else "")

    def fn(ct: C.CardText):
        ct.set_head("owner", a.to)
        ct.set_head("previous", old)
        if nxt:
            ct.set_state("Next", nxt)
        if reason_line:
            ct.append("Log", reason_line)
        if force_line:
            ct.append("Log", force_line)
        ct.append("Log", line)
    C.edit_card(p, fn, a.apply)
    lp = launch_path(root)
    out("OK", f"{'已改' if a.apply else '乾跑：會改'} owner={a.to}、previous={old}；Log：{line}")
    if not lp.is_file():
        out("WARN", f"啟動器還不存在：{lp}")
    print(f'python "{lp.as_posix()}" {role} --card "{Path(p).as_posix()}" --name {a.to}')
    return 0


def stop_session(root: Path, name: str, card: Path, caller: str) -> int:
    """session_stop.stop for one session; tests replace this."""
    sys.modules.setdefault("card", C)
    spec = importlib.util.spec_from_file_location("ai_session_stop", stop_path())
    ss = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ss)
    return ss.stop(argparse.Namespace(name=name, card=str(card), as_=caller, apply=True), root)


def user_order_time(order: str | None) -> str:
    """HH:mm from --user-order '<HH:mm summary>'; '' when the flag is absent."""
    if order is None:
        return ""
    m = re.match(r"\s*(\d{1,2}):(\d{2})(?!\d)", order)
    if not m or int(m.group(1)) > 23 or int(m.group(2)) > 59:
        raise C.CardError(f"--user-order 要以 HH:mm 開頭（使用者下令的時刻）：{order!r}")
    return f"{int(m.group(1)):02d}:{m.group(2)}"


def release_prev(root: Path, p: Path, prev: str, me: str, apply: bool, order: str = "") -> int:
    """start --release-prev: release conditions, clear previous, close the predecessor session; 0 lets start go on.

    order: HH:mm of a user order to hand off now; skips the standby-minutes and evidence checks.
    """
    c = C.read_card(p)
    unmet, elapsed, _ = release_status(root, c, C.now(), skip_wait=bool(order))
    if unmet:
        for u in unmet:
            out("FAIL", f"放行前任：還不能關前任 {prev}：{u}")
        evidence_hint(p, unmet)
        user_order_hint(unmet)
        out("FAIL", "未動檔")
        return 1
    if order:
        line = f"{C.stamp()} 放行關前任：{prev}（使用者 {order} 下令立即交棒）"
    else:
        line = f"{C.stamp()} 放行關前任：{prev}（上任 {elapsed} 分、有證據、無介入）"
    if not apply:
        out("OK", f"乾跑：會清空 previous、Log：{line}；關 {prev}")
        return 0

    def fn(ct: C.CardText):
        ct.set_head("previous", "")
        ct.append("Log", line)
    C.edit_card(p, fn, True)
    out("OK", f"已清空 previous；Log：{line}")
    rc = stop_session(root, prev, p, me)
    if rc != 0:
        out("FAIL", f"停在：關 {prev}（結束碼 {rc}）；已做：清空 previous")
        out("FAIL", f'接著做：python "{stop_path()}" --name {prev} --card "{p}" --as {me} --apply；'
                    f"再跑 start（不必再帶 --release-prev）")
        return 2
    return 0


EVIDENCE_TEMPLATE = "進度：<做了什麼>；證據：<commit｜測試指令與結果｜路徑>"


def evidence_hint(p: Path, unmet: list[str]) -> None:
    """Card L#### D1: when the evidence line is missing, print the whole command line to add it."""
    if any("證據" in u for u in unmet):
        card_py = (HERE.parent / "card" / "card.py").as_posix()
        out("WARN", "補 1 行證據（換掉 <> 內容）再重跑：")
        print(f'python "{card_py}" log "{Path(p).as_posix()}" "{EVIDENCE_TEMPLATE}" --apply')


def user_order_hint(unmet: list[str]) -> None:
    """The refusal never named --user-order, so a user's 'hand off now' stalled on the 20-minute standby."""
    if any("未滿" in u or "證據" in u for u in unmet):
        out("WARN", '使用者已下令立即交棒：同一指令加 --user-order "HH:mm 原話摘要" 重跑（略過待命分數與證據；收回、介入紀錄仍擋）')


def review_open(p: Path, prev: str, why: str, until: str) -> None:
    """Card L#### D3 (a2-F20): a failed clean review adds 1 item to the lead card's Open, with the rerun command."""
    c = C.read_card(p)
    since = term_start(c, prev) or "<前任上任 YYYY-MM-DD HH:MM>"
    cr = (HERE / "clean_review.py").as_posix()
    item = (f"乾淨審查 {prev} 失敗（{until[-5:]}，{why}；原因見 WARN 與 Log）；補跑：python \"{cr}\" --card \"{p.as_posix()}\" "
            f"--prev {prev} --since \"{since}\" --until \"{until}\" --apply")

    def fn(ct: C.CardText):
        i, end = ct._span("State")
        old = next((ln.split(":", 1)[1] for ln in ct.lines[i + 1:end] if ln.startswith("- Open:")), "")
        ct.set_state("Open", f"{C.one_line(old)} {item}".strip())
    try:
        C.edit_card(p, fn, True)
    except (OSError, C.CardError) as e:
        out("WARN", f"乾淨審查失敗寫不進 Open：{e}")
        return
    out("WARN", f"乾淨審查 {prev} 失敗已寫進卡的 Open（含補跑指令）")


def cmd_takeover(a, root: Path) -> int:
    p = C.find_card(root, a.card)
    c = C.read_card(p)
    me = c["head"].get("owner", "")
    if not me:
        raise C.CardError("卡的 owner 是空的；舊的要先跑 start")
    if a.as_ and a.as_ != me:
        raise C.CardError(f"卡的 owner 是 {me}，不是 {a.as_}")
    prev = c["head"].get("previous", "") or "無"
    if prev == "無" and not a.as_:
        # after reclaim + stop, a relaunched successor without `start` read the old owner
        # and logged '接手：<old> 上任（前任 無）'; the clean review of the old term was skipped
        done = term_start(c, me)
        if done:
            raise C.CardError(f"卡的 owner {me} 已在 {done} 上任過、previous 空：你是新的接手者就請 {me} "
                              f"先跑 start --to <你> --apply；同一 session 重跑就給 --as {me}")
    ts = C.stamp()
    # takeover sent without --next was refused and resent; default is the card's State Next
    nxt = C.one_line(a.next if a.next is not None else c["state"].get("Next", ""))
    if not nxt:
        raise C.CardError("卡的 State Next 是空的：給 --next")
    if a.next is None:
        out("OK", f"--next 沒給，用卡上 State Next（{len(nxt)} 字）")
    if prev != "無":
        nxt += f"；{release_at(ts, standby(root)[0])} 起可關前任 {prev}"
    # (a2-F22): each line is stamped when written; prev_usage can take minutes
    bodies = [f"接手：{me} 上任（前任 {prev}）",
              f"現況：{C.one_line(a.now)}",
              f"下一步：{nxt}"]
    warn = None
    if prev != "無":
        body, warn = prev_usage(root, prev, PROJECTS, successor_role(root, c, prev)[0])
        if body:
            bodies.append(body)
        elif warn:
            # a missing usage line used to leave no trace in the card
            bodies.append(f"用量：未寫，{warn}")
    lines: list[str] = []

    def fn(ct: C.CardText):
        lines.clear()
        for b in bodies:
            lines.append(f"{C.stamp()} {b}")
            ct.append("Log", lines[-1])
    C.edit_card(p, fn, a.apply)
    out("OK", f"{'已加' if a.apply else '乾跑：會加'} Log {len(lines)} 行：{p.name}")
    if not a.apply:  # applied lines are in the card; echoing them cost 2,620 chars per takeover
        for ln in lines:
            print(ln)
    for row in running_status(root, c["state"].get("Running", ""), C.now()):
        out("OK", row)
    if prev != "無":
        redirect_reports(root, p, c["state"].get("Running", ""), me, prev, a.apply)
    if warn:
        out("WARN", warn)
    if c["head"].get("kind") == "lead":
        read_usage(root, a.apply)
    if prev != "無" and c["head"].get("kind") == "lead":
        # maintainer 2026-11-23 and 2026-11-24: every lead term reviews the predecessor's usage
        out("OK", f"Next 加 1 項：建卡派 strong/medium worker 檢討 {prev} 的對話用量")
        try:  # a failed clean review never blocks the handoff
            rc = load_review().run(root, p, prev, a.apply, PROJECTS)
            why = f"結束碼 {rc}" if rc else ""
        except Exception as e:  # noqa: BLE001
            out("WARN", f"乾淨審查失敗，不擋交棒：{type(e).__name__} {e}")
            why = type(e).__name__
        if why and a.apply:
            review_open(p, prev, why, ts)
    elif c["head"].get("kind") == "lead":
        # the skip used to be silent
        cr = Path(__file__).resolve().parent / "clean_review.py"
        out("WARN", f"前任空：乾淨審查不跑；要補跑：python \"{cr}\" --card \"{p}\" --prev <前任> "
                    f"--since \"<前任上任 YYYY-MM-DD HH:MM>\" --until \"{ts}\" --apply")
    if c["head"].get("kind") == "lead":
        run_archive(root, a.apply)
    return 0


def cmd_reclaim(a, root: Path) -> int:
    p = C.find_card(root, a.card)
    c = C.read_card(p)
    prev = c["head"].get("previous", "")
    new = c["head"].get("owner", "")
    if not prev or prev != a.as_:
        raise C.CardError(f"只有待命中的前任能收回；卡上前任是 {prev or '（空）'}")
    reason = C.one_line(a.reason)
    if not reason:
        raise C.CardError("--reason 是空的：寫收回的理由")
    line = f"{C.stamp()} {RECLAIM}：{a.as_} 收回；{new} 待關；理由：{reason}"

    def fn(ct: C.CardText):
        ct.set_head("owner", a.as_)
        ct.set_head("previous", new)
        ct.append("Log", line)
    C.edit_card(p, fn, a.apply)
    out("OK", f"{'已改' if a.apply else '乾跑：會改'} owner={a.as_}、previous={new}；Log：{line}")
    print(f'python "{stop_path()}" --name {new} --card "{p}" --as {a.as_} --apply')
    return 0


def release_status(root: Path, c: dict, at: datetime, skip_wait: bool = False) -> tuple[list[str], int, int]:
    """Unmet release conditions, elapsed minutes, required minutes.

    skip_wait: user ordered an immediate handoff; drop the standby-minutes and evidence checks.
    """
    me = c["head"].get("owner", "")
    logs = C.log_lines(c)
    need = standby(root)[0]
    unmet = []
    start_idx = max((i for i, (_, t) in enumerate(logs) if t.startswith(HANDOFF_PREFIXES) and re.split("[；;]", t)[0].rstrip().endswith(f"→ {me}")),
                    default=-1)
    take = [i for i, (_, t) in enumerate(logs) if took_over(t, me) and i > start_idx]
    elapsed = 0
    if not take:
        unmet.append(f"Log 沒有「接手：{me}」的紀錄（先跑 takeover）")
    else:
        t0 = take[-1]
        elapsed = int((at - ts_parse(logs[t0][0])).total_seconds() // 60)
        if elapsed < need and not skip_wait:
            unmet.append(f"上任 {elapsed} 分，未滿 {need} 分；{release_at(logs[t0][0], need)} 起可關")
        after = [t for _, t in logs[t0 + 3:]]
        words = evidence_words(root)
        if not skip_wait and not any(has_evidence(t, words) for t in after):
            unmet.append(f"上任後 Log 還沒有帶證據的進度（含「{'」「'.join(words)}」任一字的 1 行，不分大小寫）")
    if any(INTERVENE in t or INTERVENE_EN in t or t.startswith((f"{RECLAIM}：", f"{RECLAIM_EN}:"))
           for _, t in logs[start_idx + 1:]):
        unmet.append(f"卡上有「{RECLAIM}」或「{INTERVENE}」的紀錄")
    return unmet, elapsed, need


def release_time(root: Path, c: dict) -> str | None:
    """HH:mm the standby minimum is reached, from the owner's last takeover line; None before takeover."""
    me = c["head"].get("owner", "")
    take = [s for s, t in C.log_lines(c) if took_over(t, me)]
    return release_at(take[-1], standby(root)[0]) if take else None


def cmd_release(a, root: Path) -> int:
    p = C.find_card(root, a.card)
    c = C.read_card(p)
    me = c["head"].get("owner", "")
    prev = c["head"].get("previous", "")
    if a.as_ and a.as_ != me:
        raise C.CardError(f"卡的 owner 是 {me}，不是 {a.as_}")
    if not prev:
        out("OK", "卡上沒有待命的前任")
        return 0
    unmet, elapsed, need = release_status(root, c, C.now())
    at = release_time(root, c)
    # one call shows every missing item and the time, so no sleep-and-retry (LE17, LE20)
    out("OK" if not unmet else "WARN", f"可關時刻：{at or '未定（先跑 takeover）'}；缺 {len(unmet)} 項")
    if unmet:
        for u in unmet:
            out("WARN", f"還不能關前任 {prev}：{u}")
        evidence_hint(p, unmet)
        return 1
    cap = standby(root)[1]
    if elapsed > cap:
        out("WARN", f"前任已待命 {elapsed} 分，超過 {cap} 分（對話快取過期）")
    line = f"{C.stamp()} 放行關前任：{prev}（上任 {elapsed} 分、有證據、無介入）"

    def fn(ct: C.CardText):
        ct.set_head("previous", "")
        ct.append("Log", line)
    C.edit_card(p, fn, a.apply)
    out("OK", f"{'已清空' if a.apply else '乾跑：會清空'} previous；Log：{line}")
    print(f'python "{stop_path()}" --name {prev} --card "{p}" --as {me} --apply')
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = UsageParser(prog="handoff.py", description="交棒工具")
    ap.add_argument("--root", type=Path, default=None)
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("check", help="交棒前檢查")
    s.add_argument("card")
    s.add_argument("--session", help="自己的 session 名（預設卡的 owner）")
    s.add_argument("--reply", help="最後回覆檔（預設 records/raw/<session>.last.md，hook 寫）")

    s = sub.add_parser("start", help="改 owner、記前任，印開接手者的指令")
    s.add_argument("card")
    s.add_argument("--to", required=True)
    s.add_argument("--as", dest="as_")
    s.add_argument("--reply", metavar="檔",
                   help="最後回覆檔（預設 records/raw/<session>.last.md，hook 寫）；"
                        "寫不進 records/raw 時先寫 20_shared/20_work/scratch/<卡號>/last-reply.md 再指過來")
    s.add_argument("--role")
    s.add_argument("--release-prev", action="store_true",
                   help="已是預設：卡上有待命前任時，先照 release 條件放行、關前任，再交棒；留著相容舊指令")
    s.add_argument("--next-from", metavar="檔",
                   help="讀 UTF-8 檔當 State 的 Next；先算字數，超上限 FAIL 不動檔")
    s.add_argument("--reason", metavar="理由",
                   help="context 未到交棒門檻仍交棒的理由；寫進 Log")
    s.add_argument("--force", metavar="理由",
                   help="交棒前檢查不過仍交棒；理由寫進卡 Log")
    s.add_argument("--user-order", metavar="HH:mm 原話摘要",
                   help="使用者下令立即交棒：含 --release-prev，略過「上任滿 N 分」「有證據行」2 項")
    s.add_argument("--apply", action="store_true")

    s = sub.add_parser("takeover", help="接手者在 Log 寫 3 行，加前任用量 1 行；lead 卡另讀 /usage 1 次")
    s.add_argument("card")
    s.add_argument("--now", required=True)
    s.add_argument("--next", help="預設用卡上 State Next")
    s.add_argument("--as", dest="as_")
    s.add_argument("--apply", action="store_true")

    s = sub.add_parser("reclaim", help="前任收回負責；--reason 寫進 Log")
    s.add_argument("card")
    s.add_argument("--as", dest="as_", required=True)
    s.add_argument("--reason", required=True, help="收回的理由（寫進 Log）")
    s.add_argument("--apply", action="store_true")

    s = sub.add_parser("release", help="接手者條件齊了才放行關前任")
    s.add_argument("card")
    s.add_argument("--as", dest="as_")
    s.add_argument("--apply", action="store_true")
    return ap


def main(argv: list[str] | None = None) -> int:
    a = build_parser().parse_args(argv)
    try:
        root = a.root.resolve() if a.root else C.find_root(HERE)
        return {"check": cmd_check, "start": cmd_start, "takeover": cmd_takeover,
                "reclaim": cmd_reclaim, "release": cmd_release}[a.cmd](a, root)
    except C.CardError as e:
        out("FAIL", str(e))
        C.usage_hint(USAGE_EXAMPLES, a.cmd, TOOL)
        return 1  # CardError is raised only by pre-checks (co-04); midway failures return 2 directly


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
