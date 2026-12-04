"""archive
Purpose: list closed Claude Code sessions due for archiving from the claude.ai sidebar, and archive them (run).
Usage: python archive.py [--root DIR] list|run [--hours N] [--projects-dir DIR] [--all-projects] [list: --all] [run: --max N --apply]
  run without --hours takes sessions closed before today 00:00 and runs records.py collect/session first.
Exit codes: 0 OK | 1 WARN (projects folder not found) | 2 FAIL (bad arguments, or a run step gave unexpected output)
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "card"))
import card as C  # noqa: E402

TOOL = "archive"
HOURS_KEY = "common.records.archive_closed_hours"
HOURS_DEFAULT = 24
RETURN_GAP = timedelta(minutes=1)
MAX_DEFAULT = 5
STEP_TIMEOUT = 120  # seconds per claude call
LAUNCH_PY = "20_shared/10_agents/claude-code/launch/launch.py"   # source of CLEAR_ENV (paid-API env vars)
RECORDS_PY = HERE.parent / "records" / "records.py"   # sibling tool; --root points it at the data
CARDS_DIR = "20_shared/20_work/cards"
LOG_DIR = "20_shared/20_work/usage/logs/archive"
BG_RE = re.compile(r"backgrounded[^\w(]*([0-9A-Za-z_-]+)\s*\(idle")   # separator may be '·' or mis-decoded
ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


def out(level: str, msg: str) -> None:
    C.out(level, msg, TOOL)


def default_projects_dir() -> Path:
    base = os.environ.get("CLAUDE_CONFIG_DIR")
    return (Path(base) if base else Path.home() / ".claude") / "projects"


def mangle(p: Path) -> str:
    return re.sub(r"[^A-Za-z0-9]", "-", str(p))


def transcripts(pdir: Path, root: Path, all_projects: bool) -> list[dict]:
    """Top-level *.jsonl per project folder; stat only, never opened."""
    res = []
    if not pdir.is_dir():
        return res
    key = mangle(root).lower()
    for d in sorted(x for x in pdir.iterdir() if x.is_dir()):
        n = d.name.lower()
        if not all_projects and not (n == key or n.startswith(key + "-")):
            continue
        for f in sorted(d.glob("*.jsonl")):
            st = f.stat()
            res.append({"id": f.stem, "project": d.name, "closed": datetime.fromtimestamp(st.st_mtime),
                        "size": st.st_size})
    return res


def name_map(root: Path) -> dict[str, str]:
    """session_id -> session name, from hook raw files and usage/sessions/<name>.json."""
    m: dict[str, str] = {}
    work = root / "20_shared" / "20_work"
    raw = work / "records" / "raw"
    if raw.is_dir():
        for sd in (d for d in raw.iterdir() if d.is_dir()):
            for f in sorted(sd.glob("*.md"))[:5]:
                fm, _ = C.split_front(f.read_text(encoding="utf-8", errors="replace"))
                sid = C.parse_head(fm).get("session_id") if fm else None
                if sid:
                    m[str(sid)] = sd.name
                    break
    us = work / "usage" / "sessions"
    if us.is_dir():
        for f in us.glob("*.json"):
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if isinstance(d, dict) and d.get("session_id"):
                m.setdefault(str(d["session_id"]), f.stem)
    return m


def last_user_activity(root: Path) -> datetime | None:
    raw = root / "20_shared" / "20_work" / "records" / "raw"
    times = [datetime.fromtimestamp(f.stat().st_mtime) for f in raw.rglob("*.md")
             if not f.name.endswith(".last.md") and f.name != "README.md"] if raw.is_dir() else []
    return max(times) if times else None


def extracted(root: Path, name: str | None) -> list[str]:
    """What is still missing before archiving: collected user words and the session record."""
    if not name:
        return ["對不到 session 名"]
    rec = root / "20_shared" / "20_work" / "records"
    missing = []
    st_file = rec / "raw" / ".collected.json"
    done = set()
    if st_file.is_file():
        try:
            done = set(json.loads(st_file.read_text(encoding="utf-8")).get("files", []))
        except ValueError:
            pass
    sd = rec / "raw" / name
    if sd.is_dir() and any(f"{name}/{f.name}" not in done for f in sd.glob("*.md") if not f.name.startswith("last")):
        missing.append("原話未彙整（records.py collect）")
    if not (rec / "sessions" / f"{name}.md").is_file():
        missing.append("缺 sessions 紀錄（records.py session）")
    return missing


def due(items: list[dict], cut: datetime, user_last: datetime | None) -> list[dict]:
    res = []
    for it in items:
        if it["closed"] > cut:
            continue
        later = [o["closed"] for o in items if o is not it and o["closed"] > it["closed"] + RETURN_GAP]
        if user_last and user_last > it["closed"] + RETURN_GAP:
            later.append(user_last)
        if later:
            res.append(it)
    return res


def card_refs(root: Path) -> set[str]:
    """Session names still referenced by a card's owner or previous field (skill step 3: do not archive)."""
    refs: set[str] = set()
    d = root / CARDS_DIR
    for f in d.glob("*.md") if d.is_dir() else []:
        fm, _ = C.split_front(f.read_text(encoding="utf-8", errors="replace"))
        head = C.parse_head(fm) if fm else {}
        for k in ("owner", "previous"):
            v = head.get(k)
            if v:
                refs.add(str(v).strip())
    return refs


def cutoff(a, root: Path) -> tuple[datetime, str]:
    """run without --hours: closed before today 00:00 local (card L####); otherwise now - hours."""
    now = C.now()
    if a.cmd == "run" and a.hours is None:
        return now.replace(hour=0, minute=0, second=0, microsecond=0), "關閉早於今天 00:00"
    hours = float(a.hours if a.hours is not None else C.load_setting(root, HOURS_KEY, HOURS_DEFAULT))
    return now - timedelta(hours=hours), f"關閉滿 {hours:g} 小時"


def candidates(a, root: Path):
    """Returns (items, rule, rows) or None when the projects folder is missing. rows: (item, name, missing)."""
    cut, rule = cutoff(a, root)
    pdir = Path(a.projects_dir) if a.projects_dir else default_projects_dir()
    if not pdir.is_dir():
        out("WARN", f"找不到對話紀錄夾：{pdir}")
        return None
    items = transcripts(pdir, root, a.all_projects)
    names = name_map(root)
    hits = due(items, cut, last_user_activity(root))
    rows = []
    for it in sorted(hits, key=lambda x: x["closed"]):
        nm = names.get(it["id"])
        rows.append((it, nm, extracted(root, nm)))
    return items, rule, rows


def row_text(it: dict, nm: str | None, miss: list[str]) -> str:
    return (f"{it['id'][:8]}｜{nm or '?'}｜關閉 {it['closed']:%Y-%m-%d %H:%M}｜{it['size'] // 1024} KB｜"
            f"{'可收' if not miss else '先補：' + '、'.join(miss)}")


def cmd_list(a, root: Path) -> int:
    got = candidates(a, root)
    if got is None:
        return 1
    items, rule, rows = got
    reasons: dict[str, int] = {}
    for it, nm, miss in rows:
        if not miss or a.all:
            print(row_text(it, nm, miss))
        for m in miss:
            reasons[m] = reasons.get(m, 0) + 1
    ready = sum(1 for *_, m in rows if not m)
    if reasons and not a.all:
        # card L####: the full list was 24.5KB in 1 lead term; rows to fix are counted, --all lists them
        out("OK", f"先補 {len(rows) - ready} 份：" + "、".join(f"{k} {v}" for k, v in reasons.items()) + "；逐筆看加 --all")
    out("OK", f"對話紀錄 {len(items)} 份；{rule}且之後有回來 {len(rows)} 份；原話與最後回覆已抽 {ready} 份")
    if rows:
        out("OK", "收法：python archive.py run 乾跑，確認後加 --apply（見 README「run」）")
    return 0


def clean_env(root: Path) -> dict[str, str]:
    """Same filter as launch.py run_inner: drop CLAUDE* (nested-session markers) and launch.CLEAR_ENV (paid API path)."""
    p = root / LAUNCH_PY
    spec = importlib.util.spec_from_file_location("ai_launch", p)
    if not spec or not p.is_file():
        raise C.CardError(f"找不到 {LAUNCH_PY}，無法取 CLEAR_ENV")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    clear = tuple(x.upper() for x in mod.CLEAR_ENV)
    return {k: v for k, v in os.environ.items() if not (k.upper().startswith("CLAUDE") or k.upper() in clear)}


def claude_cmd() -> list[str] | None:
    exe = os.environ.get("AI_CLAUDE_BIN") or shutil.which("claude")   # AI_CLAUDE_BIN: tests only, same as launch.py
    if not exe:
        return None
    return [sys.executable, exe] if exe.lower().endswith(".py") else [exe]


def call(cmd: list[str], cwd: Path, env: dict[str, str]) -> tuple[int, str]:
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
    try:
        p = subprocess.run(cmd, cwd=str(cwd), env=env, stdin=subprocess.DEVNULL, capture_output=True,
                           timeout=STEP_TIMEOUT, creationflags=flags)
    except subprocess.TimeoutExpired:
        return -1, f"逾時 {STEP_TIMEOUT} 秒"
    except OSError as e:
        return -1, str(e)
    text = (p.stdout + b"\n" + p.stderr).decode("utf-8", errors="replace").strip()
    return p.returncode, " ".join(ANSI_RE.sub("", text).split())


def write_log(root: Path, fields: list[str]) -> None:
    d = root / LOG_DIR
    d.mkdir(parents=True, exist_ok=True)
    t = C.now()
    line = "\t".join([t.strftime("%Y-%m-%d %H:%M:%S")] + [f.replace("\t", " ") for f in fields]) + "\n"
    with open(d / f"{t:%Y%m%d}.log", "a", encoding="utf-8", newline="\n") as fh:
        fh.write(line)


def archive_one(root: Path, base: list[str], env: dict[str, str], sid: str, name: str) -> tuple[bool, str]:
    """resume in background with Remote Control, then stop it. Returns (ok, detail)."""
    rc, txt = call(base + ["--bg", "--resume", sid, "--remote-control", name], root, env)
    m = BG_RE.search(txt)
    if rc != 0 or not m:
        return False, f"第 1 步（接回背景）不符預期：rc={rc}｜{txt[:200]}"
    short = m.group(1)
    rc, txt = call(base + ["stop", short], root, env)
    if rc != 0 or not re.search(rf"\bstopped\s+{re.escape(short)}\b", txt):
        return False, f"第 2 步（停 {short}）不符預期：rc={rc}｜{txt[:200]}；背景 session {short} 可能還在，手動 claude stop {short}"
    return True, short


def records(root: Path, args: list[str]) -> tuple[int, str]:
    p = RECORDS_PY
    if not p.is_file():
        return -1, f"找不到 {RECORDS_PY}"
    try:
        r = subprocess.run([sys.executable, str(p), "--root", str(root), *args], cwd=str(root),
                           stdin=subprocess.DEVNULL, capture_output=True, timeout=STEP_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired) as e:
        return -1, type(e).__name__
    lines = r.stdout.decode("utf-8", errors="replace").strip().splitlines()
    return r.returncode, lines[-1] if lines else ""


def extract(root: Path, pre: list[tuple], apply: bool) -> bool:
    """ct-16: collect user words and build sessions/<name>.md before archiving. False = stop (exit 2).
    records.py session exits 1 when the last-reply file is missing; the skeleton is still written (card L####)."""
    steps = []
    if any("原話未彙整（records.py collect）" in m for *_, m in pre):
        steps.append(["collect", "--apply"])
    names = dict.fromkeys(nm for _, nm, m in pre if "缺 sessions 紀錄（records.py session）" in m)  # 1 name may own 2 transcripts
    steps += [["session", nm, "--apply"] for nm in names]
    for s in steps:
        shown = "records.py " + " ".join(s)
        if not apply:
            out("OK", f"乾跑：收之前會先跑 {shown}")
            continue
        rc, last = records(root, s)
        if rc == 0 or (rc == 1 and s[0] == "session"):
            out("OK" if rc == 0 else "WARN", f"已抽：{shown}｜{last}")
            continue
        out("FAIL", f"抽取失敗：{shown}｜rc={rc}｜{last}")
        write_log(root, ["-", "run", "FAIL", f"抽取失敗：{shown} rc={rc}"])
        return False
    return True


def cmd_run(a, root: Path) -> int:
    got = candidates(a, root)
    if got is None:
        return 1
    _, rule, rows = got
    refs = card_refs(root)
    own = mangle(root).lower()
    pre = []
    for it, nm, miss in rows:
        if not nm:
            out("SKIP", row_text(it, nm, miss))
        elif nm in refs:
            out("SKIP", f"{it['id'][:8]}｜{nm}｜卡的 owner 或 previous 還指著它")
        elif it["project"].lower() != own:
            out("SKIP", f"{it['id'][:8]}｜{nm}｜專案夾 {it['project']} 不是根目錄，原 cwd 不明")
        else:
            pre.append((it, nm, miss))
    if len(pre) > a.max:
        out("OK", f"可收 {len(pre)} 筆，這次只做前 {a.max} 筆（--max）")
        pre = pre[:a.max]
    if not extract(root, pre, a.apply):
        return 2
    todo = []
    for it, nm, _ in pre:
        miss = extracted(root, nm) if a.apply else []
        if miss:
            out("SKIP", f"{row_text(it, nm, miss)}（抽完仍缺）")
        else:
            todo.append((it, nm))
    if not a.apply:
        for it, nm in todo:
            out("OK", f"乾跑：會收 {it['id'][:8]}｜{nm}：claude --bg --resume {it['id']} --remote-control {nm} → claude stop <短 id>")
        out("OK", f"乾跑：{len(todo)} 筆；加 --apply 才執行")
        return 0
    if not todo:
        write_log(root, ["-", "run", "OK", f"{rule}；已收 0 筆"])
        out("OK", "沒有可收的")
        return 0
    base = claude_cmd()
    if not base:
        out("FAIL", "找不到 claude（PATH 裡沒有）")
        return 2
    env = clean_env(root)
    done = 0
    for it, nm in todo:
        ok, detail = archive_one(root, base, env, it["id"], nm)
        write_log(root, [it["id"], nm, "OK" if ok else "FAIL", detail])
        if not ok:
            out("FAIL", f"{it['id'][:8]}｜{nm}｜{detail}")
            out("STOP", f"停在這一筆；已收 {done} 筆，後面 {len(todo) - done - 1} 筆未做")
            return 2
        done += 1
        out("OK", f"已收 {it['id'][:8]}｜{nm}（背景 {detail} 已停）")
    write_log(root, ["-", "run", "OK", f"{rule}；已收 {done} 筆"])
    out("OK", f"已收 {done} 筆；紀錄：{LOG_DIR}/{C.now():%Y%m%d}.log")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="archive.py", description="列出該封存的舊 session")
    ap.add_argument("--root", type=Path, default=None)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("list", "run"):
        s = sub.add_parser(name)
        s.add_argument("--hours", type=float)
        s.add_argument("--projects-dir")
        s.add_argument("--all-projects", action="store_true")
        if name == "list":
            s.add_argument("--all", action="store_true", help="先補的也逐筆列；預設只列可收的，先補的只計數")
        if name == "run":
            s.add_argument("--max", type=int, default=MAX_DEFAULT, help=f"一次最多收幾筆，預設 {MAX_DEFAULT}")
            s.add_argument("--apply", action="store_true", help="實際執行；沒帶只乾跑")
    a = ap.parse_args(argv)
    try:
        root = a.root.resolve() if a.root else C.find_root(HERE)
        return cmd_run(a, root) if a.cmd == "run" else cmd_list(a, root)
    except C.CardError as e:
        out("FAIL", str(e))
        return 2


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
