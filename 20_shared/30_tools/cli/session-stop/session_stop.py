"""session-stop
Purpose: end one Claude Code session process found by session name; only the same card's predecessor, the successor the caller opened, or (lead card owner) a launcher-started worker/reviewer, or (main lead card owner) a sub-lead with no running children or an earlier lead of the same card that already handed over.
Usage: python session_stop.py (--name <session> [--name …] | --all-closed-cards) --card <card id|path> | --stale-predecessors (each card's owner closes its predecessor past the standby max) [--as <caller session>; default the owner of a lead --card] [--apply] [--root DIR]
Exit codes: 0 OK (dry run included; SKIP whenever the target process is gone) | 1 refused (not permitted, ambiguous, self) | 2 still running after stop; batch = worst of all
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "card"))
import card as C  # noqa: E402

TOOL = "session-stop"
NAME_RE = re.compile(r"""(?:^|\s)(?:-n|--name)(?:=|\s+)(?:"([^"]*)"|'([^']*)'|(\S+))""")
CLAUDE_RE = re.compile(r"""(?:^|[\\/\s"])claude(?:\.exe|\.cmd|\.js)?(?:["\s]|$)""", re.I)
SHELLS = {"pwsh.exe", "powershell.exe", "cmd.exe", "pwsh", "bash", "sh", "zsh"}
LAUNCH_REL = Path("20_shared/20_work/usage/launch")
LEAD_STOPPABLE = ("worker", "reviewer")
SUB_LEAD_PREFIX = ("sub-",)  # launch.py names sub-<line>-<term>; old sub-lead-<scope> starts with it too
SUB_LEAD_WHY = "lead 關 sub-lead"
OLD_LEAD_WHY = "lead 關已交棒的舊 lead"
RUN_SEP = "；"  # card_flow.RUN_SEP


def out(level: str, msg: str) -> None:
    C.out(level, msg, TOOL)


# ---------------------------------------------------------------- processes

def parse_ps_json(raw: bytes) -> list[dict]:
    """Win32_Process JSON from pwsh -> [{pid, ppid, name, cmd}]; unreadable output -> WARN and []."""
    try:
        data = json.loads(raw.decode("utf-8", errors="replace") or "[]")
        if isinstance(data, dict):
            data = [data]
        return [{"pid": int(d["ProcessId"]), "ppid": int(d.get("ParentProcessId") or 0),
                 "name": d.get("Name") or "", "cmd": d.get("CommandLine") or ""} for d in data]
    except (ValueError, TypeError, KeyError, AttributeError) as e:
        out("WARN", f"行程清單讀不懂，當作沒有行程：{type(e).__name__} {e}")
        return []


def list_processes() -> list[dict]:
    """[{pid, ppid, name, cmd}] for every process visible to this user."""
    if os.name == "nt":
        exe = shutil.which("pwsh") or shutil.which("powershell")
        if not exe:
            return []
        # Without this pwsh writes the console code page (cp950); a CJK trail byte 0x5C reads as a bad JSON escape
        ps = ("[Console]::OutputEncoding = [Text.Encoding]::UTF8; "
              "Get-CimInstance Win32_Process | Select-Object ProcessId,ParentProcessId,Name,CommandLine "
              "| ConvertTo-Json -Compress")
        r = subprocess.run([exe, "-NoProfile", "-NonInteractive", "-Command", ps],
                           capture_output=True, timeout=60)
        return parse_ps_json(r.stdout)
    if not Path("/proc").is_dir():
        return ps_processes()
    res = []
    for d in Path("/proc").iterdir():
        if not d.name.isdigit():
            continue
        try:
            raw = (d / "cmdline").read_bytes()
            stat = (d / "stat").read_text()
            name = (d / "comm").read_text().strip()
        except OSError:
            continue
        args = [x.decode("utf-8", "replace") for x in raw.split(b"\0") if x]
        cmd = " ".join(f'"{x}"' if " " in x else x for x in args)
        ppid = int(stat[stat.rfind(")") + 2:].split()[1])
        res.append({"pid": int(d.name), "ppid": ppid, "name": name, "cmd": cmd})
    return res


def ps_processes(run=subprocess.run) -> list[dict]:
    """F029 (L####): macOS/BSD have no /proc; use POSIX ps. comm and args go in separate calls (both may hold spaces)."""
    def rows(fields: str) -> dict[int, list[str]]:
        r = run(["ps", "-axo", fields], capture_output=True, timeout=60)
        if r.returncode != 0:
            raise OSError(f"ps 結束碼 {r.returncode}")
        res = {}
        for line in r.stdout.decode("utf-8", "replace").splitlines():
            parts = line.split(None, 2 if fields.count("=") == 3 else 1)
            if parts and parts[0].isdigit():
                res[int(parts[0])] = parts[1:]
        return res
    main_rows, names = rows("pid=,ppid=,args="), rows("pid=,comm=")
    res = []
    for pid, v in main_rows.items():
        if not v or not v[0].isdigit():
            continue
        name = (names.get(pid) or [""])[0].strip()
        res.append({"pid": pid, "ppid": int(v[0]), "name": name.rsplit("/", 1)[-1], "cmd": (v[1] if len(v) > 1 else "").strip()})
    return res


def session_name(cmd: str) -> str | None:
    m = NAME_RE.search(cmd or "")
    if not m:
        return None
    return next(g for g in m.groups() if g is not None)


def is_claude(p: dict) -> bool:
    return p["name"].lower().startswith("claude") or bool(CLAUDE_RE.search(p["cmd"] or ""))


def gone_message(name: str, why: str = "") -> str:
    """W06: the one sentence for 'no process found' (stop and card.py accept both print it)."""
    return (f"{name} 的行程已不在或不是 Claude 行程{f'（{why}）' if why else ''}；"
            f"Claude 不用關，非 Claude agent 請手動關")


def ancestors(procs: list[dict], pid: int) -> set[int]:
    by = {p["pid"]: p for p in procs}
    seen, cur = set(), pid
    while cur in by and cur not in seen:
        seen.add(cur)
        cur = by[cur]["ppid"]
    seen.add(pid)
    return seen


def descendants(procs: list[dict], pid: int) -> list[int]:
    res, queue = [], [pid]
    while queue:
        x = queue.pop()
        for p in procs:
            if p["ppid"] == x and p["pid"] not in res and p["pid"] != pid:
                res.append(p["pid"])
                queue.append(p["pid"])
    return res


def kill_tree(procs: list[dict], pid: int) -> None:
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, timeout=30)
        return
    pids = [pid] + descendants(procs, pid)
    for sig in (signal.SIGTERM, signal.SIGKILL):
        for x in pids:
            try:
                os.kill(x, sig)
            except (ProcessLookupError, PermissionError):
                pass
        time.sleep(2)


# ---------------------------------------------------------------- permission

def permit(c: dict, target: str, caller: str, root: Path | None = None) -> tuple[bool, str]:
    h = c["head"]
    owner, prev = h.get("owner", ""), h.get("previous", "")
    if not target or not caller:
        return False, "要給 --name 與 --as"
    if target == caller:
        return False, "不關自己"
    if owner == caller and prev == target:
        return True, "同一張卡的前任"
    texts = [t for _, t in C.log_lines(c)]
    # Chinese and English Log labels both count
    if owner == caller and any(t.startswith((f"放行關前任：{target}", f"Release predecessor: {target}")) for t in texts):
        return True, "已放行的前任"
    if prev == caller and owner == target and any(
            t.startswith((f"交棒：{caller} → {target}", f"Handoff: {caller} → {target}")) for t in texts):
        return True, "自己開的接手者"
    base = f"{target} 不是這張卡的前任，也不是 {caller} 開的接手者（owner={owner or '空'}，previous={prev or '空'}）"
    if root is None:
        return False, base
    ok, why = permit_lead(root, c, target, caller)
    return (True, why) if ok else (False, f"{base}；{why}")


def launch_record(root: Path, target: str) -> dict | None:
    if C.BAD_NAME_RE.search(target) or target in (".", ".."):
        return None
    p = root / LAUNCH_REL / f"{target}.json"
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def lead_holders(root: Path) -> set[str]:
    """owner and previous of every lead card."""
    res = set()
    for p in C.all_cards(root):
        try:
            h = C.read_card(p)["head"]
        except (OSError, UnicodeDecodeError):
            continue
        if h.get("kind") == "lead":
            res |= {h.get("owner") or "", h.get("previous") or ""}
    res.discard("")
    return res


def permit_lead(root: Path, c: dict, target: str, caller: str) -> tuple[bool, str]:
    """Lead closes a worker or reviewer the launcher started."""
    h = c["head"]
    if h.get("kind") != "lead":
        return False, "lead 條件不成立：--card 不是 lead 卡"
    if h.get("owner", "") != caller:
        return False, f"lead 條件不成立：{caller} 不是這張 lead 卡的 owner"
    rec = launch_record(root, target)
    if rec is None:
        return False, f"lead 條件不成立：沒有啟動紀錄 {(LAUNCH_REL / (target + '.json')).as_posix()}"
    rec_session = rec.get("session", target)
    if rec_session != target:
        return False, f"lead 條件不成立：啟動紀錄的 session 名和對象不一致（紀錄={rec_session}，對象={target}）"
    role = rec.get("role", "")
    if role == "sub-lead" and target.startswith(SUB_LEAD_PREFIX):
        return permit_sub_lead(root, c, target, rec)
    if role == "lead" and same_card(rec.get("card"), c):
        return permit_old_lead(root, c, target, caller, rec)
    if role not in LEAD_STOPPABLE:
        return False, f"lead 條件不成立：{target} 的 role={role or '空'}，只收 {'、'.join(LEAD_STOPPABLE)}"
    if target in lead_holders(root):
        return False, f"lead 條件不成立：{target} 是 lead 卡的 owner 或 previous"
    return True, f"lead 關自己派的 {role}"


def is_sub_lead_card(p: Path) -> bool:
    """Sub-lead cards have short name lead-<x>; the main lead card's is plain 'lead' (card_flow.lead_card)."""
    return p.stem.split("_", 1)[-1].startswith("lead-")


def is_sub_lead(p: Path, head: dict) -> bool:
    """Card L#### (a3-F04): kind lead is required; task cards may also use a lead- short name."""
    return head.get("kind") == "lead" and is_sub_lead_card(p)


def sub_lead_card(root: Path, rec: dict) -> Path | None:
    ref = rec.get("card")
    if not ref:
        return None
    try:
        p = C.find_card(root, str(ref))
        ok = is_sub_lead(p, C.read_card(p)["head"])
    except (OSError, UnicodeDecodeError, C.CardError):
        return None
    return p if ok else None


def main_lead_holders(root: Path) -> set[str]:
    res = set()
    for p in C.all_cards(root):
        try:
            h = C.read_card(p)["head"]
        except (OSError, UnicodeDecodeError):
            continue
        if h.get("kind") == "lead" and not is_sub_lead(p, h):
            res |= {h.get("owner") or "", h.get("previous") or ""}
    res.discard("")
    return res


def permit_sub_lead(root: Path, c: dict, target: str, rec: dict) -> tuple[bool, str]:
    """Main lead closes a sub-lead the launcher started; running children are checked in stop()."""
    if is_sub_lead(Path(c["path"]), c["head"]):
        return False, "lead 條件不成立：只有總 lead 卡的 owner 能關 sub-lead（--card 是 sub-lead 卡）"
    if sub_lead_card(root, rec) is None:
        return False, f"lead 條件不成立：{target} 的啟動紀錄的卡不是 sub-lead 卡（card={rec.get('card') or '空'}）"
    if target in main_lead_holders(root):
        return False, f"lead 條件不成立：{target} 是總 lead 卡的 owner 或 previous"
    return True, SUB_LEAD_WHY


def same_card(ref, c: dict) -> bool:
    if not ref:
        return False
    try:
        return Path(str(ref)).resolve() == Path(c["path"]).resolve()
    except (OSError, ValueError):
        return False


def running_names(running: str) -> set[str]:
    return {item.split()[1] for item in (running or "").split(RUN_SEP) if len(item.split()) >= 2}


def permit_old_lead(root: Path, c: dict, target: str, caller: str, rec: dict) -> tuple[bool, str]:
    """Main lead owner closes an earlier lead of the same card that already handed over.
    Handed over = not owner/previous of any main lead card and launched before the caller."""
    if is_sub_lead(Path(c["path"]), c["head"]):
        return False, "lead 條件不成立：舊 lead 只由總 lead 卡的 owner 關（--card 是 sub-lead 卡）"
    if target in main_lead_holders(root):
        return False, f"lead 條件不成立：{target} 是總 lead 卡的 owner 或 previous（現任或待命中，走 release）"
    if target in running_names(c["state"].get("Running", "")):
        return False, f"lead 條件不成立：{target} 在卡的 Running"
    mine = launch_record(root, caller)
    t_old, t_me = rec.get("started_epoch"), (mine or {}).get("started_epoch")
    if not isinstance(t_old, (int, float)) or not isinstance(t_me, (int, float)):
        return False, f"lead 條件不成立：{target} 或 {caller} 的啟動紀錄沒有 started_epoch，判不出先後"
    if t_old >= t_me:
        return False, f"lead 條件不成立：{target} 不比 {caller} 早啟動，不是已交棒的舊 lead"
    return True, OLD_LEAD_WHY


def running_children(running: str, procs: list[dict]) -> list[str]:
    """Sessions in a lead card's Running ('<card> <session>' items, card_flow.dispatch) that still have a claude process."""
    live = {session_name(p["cmd"]) for p in procs if is_claude(p)}
    names = []
    for item in (running or "").split(RUN_SEP):
        parts = item.split()
        if len(parts) >= 2 and parts[1] in live and parts[1] not in names:
            names.append(parts[1])
    return names


def pick(procs: list[dict], target: str, self_pid: int) -> tuple[dict | None, str]:
    hits = [p for p in procs if is_claude(p) and session_name(p["cmd"]) == target]
    if not hits:
        return None, gone_message(target)
    if len(hits) > 1:
        return None, f"{target} 對到 {len(hits)} 個行程：{', '.join(str(p['pid']) for p in hits)}"
    if hits[0]["pid"] in ancestors(procs, self_pid):
        return None, f"{target}（pid {hits[0]['pid']}）是呼叫者自己"
    return hits[0], ""


def launcher_shell(procs: list[dict], p: dict, self_pid: int) -> dict | None:
    """Outer shell started by the launcher (so its terminal window closes too)."""
    par = next((x for x in procs if x["pid"] == p["ppid"]), None)
    if not par or par["name"].lower() not in SHELLS or par["pid"] in ancestors(procs, self_pid):
        return None
    return par if "launch" in (par["cmd"] or "").lower() else None


def closed_card_of(root: Path, target: str) -> str | None:
    """Card file name when target's launch record points at a card with status done; else None."""
    rec = launch_record(root, target)
    if not rec or not rec.get("card"):
        return None
    try:
        cp = C.find_card(root, str(rec["card"]))
        status = C.read_card(cp)["head"].get("status", "")
    except (OSError, UnicodeDecodeError, C.CardError):
        return None
    return cp.name if str(status).lower() == "done" else None


UNTIL_RE = re.compile(r"\s*[｜|]\s*until\s*[:：]")
WAIT_SEP = "、"


def drop_running(running: str, name: str) -> str:
    """Running without '<card> <name>' items (card_flow.dispatch format)."""
    keep = [x.strip() for x in (running or "").split(RUN_SEP)
            if x.strip() and x.strip() != name and (len(x.split()) < 2 or x.split()[1] != name)]
    return RUN_SEP.join(keep)


def drop_waiting(waiting: str, name: str) -> str:
    """Waiting ('<a>、<b>｜until: <time>') without the items naming `name`; '' when no item is left."""
    m = UNTIL_RE.search(waiting or "")
    head, tail = ((waiting or "")[:m.start()], (waiting or "")[m.start():]) if m else (waiting or "", "")
    word = re.compile(r"(?<![\w-])" + re.escape(name) + r"(?![\w-])")
    items = [x.strip() for x in head.split(WAIT_SEP) if x.strip()]
    keep = [x for x in items if not word.search(x)]
    if len(keep) == len(items):
        return C.one_line(waiting or "")
    return (WAIT_SEP.join(keep) + tail).strip() if keep else ""


def clear_lead_state(ct: C.CardText, c: dict, name: str) -> list[str]:
    """Card L#### D2 (a2-F19): a closed session leaves the lead card's Waiting and Running; returns items changed."""
    if c["head"].get("kind") != "lead":
        return []
    i, end = ct._span("State")
    cur = {}
    for ln in ct.lines[i + 1:end]:
        m = re.match(r"^- (Waiting|Running):\s?(.*)$", ln)
        if m:
            cur[m.group(1)] = m.group(2)
    new = {"Waiting": drop_waiting(cur.get("Waiting", ""), name), "Running": drop_running(cur.get("Running", ""), name)}
    changed = [k for k in ("Waiting", "Running") if k in cur and new[k] != C.one_line(cur[k])]
    for k in changed:
        ct.set_state(k, new[k])
    return changed


def clear_after_stop(cp: Path, c: dict, name: str) -> None:
    """Separate card edit for the paths that write no Log line here (batch, accept, process already gone)."""
    if c["head"].get("kind") != "lead":
        return
    changed: list[str] = []
    try:
        C.edit_card(cp, lambda ct: changed.extend(clear_lead_state(ct, c, name)), True)
    except (OSError, C.CardError) as e:
        out("WARN", f"lead 卡 Waiting、Running 沒清掉 {name}：{e}")
        return
    if changed:
        out("OK", f"lead 卡 {cp.name} 的 {'、'.join(changed)} 已拿掉 {name}")


def stop(a, root: Path, lister=list_processes, killer=kill_tree, self_pid: int | None = None,
         procs: list[dict] | None = None, note: bool = True) -> int:
    """procs: process list already taken (batch); note=False leaves the card Log to the caller."""
    self_pid = self_pid or os.getpid()
    cp = C.find_card(root, a.card)
    c = C.read_card(cp)
    ok, why = permit(c, a.name, a.as_, root)
    if not ok:
        out("STOP", f"拒：{why}")
        return 1
    procs = procs if procs is not None else lister()
    if not any(is_claude(x) and session_name(x["cmd"]) == a.name for x in procs):
        # a permitted target whose process is gone needs no stop; SKIP so handoff chains go on
        done = closed_card_of(root, a.name)
        out("SKIP", gone_message(a.name, f"卡 {done} 已 done" if done else why))
        if a.apply:
            clear_after_stop(cp, c, a.name)
        return 0
    p, err = pick(procs, a.name, self_pid)
    if p is None:
        out("STOP", f"拒：{err}")
        return 1
    if why == SUB_LEAD_WHY:
        sc = sub_lead_card(root, launch_record(root, a.name) or {})
        kids_live = running_children(C.read_card(sc)["state"].get("Running", ""), procs) if sc else []
        if kids_live:
            out("FAIL", f"不關 {a.name}：底下還有在跑的 session：{'、'.join(kids_live)}（{sc.name} 的 Running）")
            return 1
    shell = launcher_shell(procs, p, self_pid)
    top = shell or p
    kids = descendants(procs, top["pid"])
    desc = f"{a.name} pid={p['pid']}（{why}）｜子行程 {len(kids)} 個｜外層殼 {'pid=' + str(shell['pid']) if shell else '無'}"
    if not a.apply:
        out("OK", f"乾跑：會關 {desc}；加 --apply 才關")
        return 0
    killer(procs, top["pid"])
    alive = {x["pid"]: x for x in lister()}
    left = [x for x in [p] + ([shell] if shell else []) if x["pid"] in alive and alive[x["pid"]]["cmd"] == x["cmd"]]
    if left:
        out("FAIL", f"停後仍在：pid {', '.join(str(x['pid']) for x in left)}")
        return 2
    if not note:
        out("OK", f"已關 {desc}")
        clear_after_stop(cp, c, a.name)
        return 0
    line = f"{C.stamp()} 已關 session {a.name}（pid {p['pid']}，由 {a.as_}）"
    changed: list[str] = []

    def fn(ct: C.CardText):
        if c["head"].get("previous") == a.name:
            ct.set_head("previous", "")
        changed.extend(clear_lead_state(ct, c, a.name))
        ct.append("Log", line)
    C.edit_card(cp, fn, True)
    out("OK", f"已關 {desc}；卡 Log：{line}{'；' + '、'.join(changed) + ' 已拿掉 ' + a.name if changed else ''}")
    return 0


def closed_card_sessions(root: Path) -> list[str]:
    """Launcher-started worker/reviewer sessions whose card is done (status: done)."""
    d = root / LAUNCH_REL
    res = []
    for f in sorted(d.glob("*.json")) if d.is_dir() else []:
        if f.name.endswith((".settings.json", ".spec.json")):
            continue
        rec = launch_record(root, f.stem)
        if not rec or rec.get("role") not in LEAD_STOPPABLE or not rec.get("card"):
            continue
        try:
            status = C.read_card(Path(rec["card"]))["head"].get("status", "")
        except (OSError, UnicodeDecodeError, C.CardError):
            continue
        if str(status).lower() == "done":
            res.append(rec.get("session") or f.stem)
    return res


def stop_many(a, root: Path, lister=list_processes, killer=kill_tree, self_pid: int | None = None) -> int:
    """Each target goes through stop() on its own; one process scan up front, one card Log line at the end."""
    procs = lister()
    if a.all_closed_cards:
        live = {session_name(p["cmd"]) for p in procs if is_claude(p)}
        closed = closed_card_sessions(root)
        names = [n for n in closed if n in live]
        out("OK", f"結案卡的 worker、reviewer {len(closed)} 個，行程還在 {len(names)} 個")
    else:
        names = list(dict.fromkeys(a.name))
    codes = {}
    for name in names:
        sub = argparse.Namespace(**{**vars(a), "name": name})
        codes[name] = stop(sub, root, lister, killer, self_pid, procs=procs, note=False)
    worst = max(codes.values(), default=0)
    done = [n for n, c in codes.items() if c == 0 and a.apply]
    ok_n = sum(1 for c in codes.values() if c == 0)
    out("OK" if worst == 0 else "WARN", f"共 {len(names)} 個：{'已關' if a.apply else '乾跑可關'} {ok_n}、"
        f"拒 {sum(1 for c in codes.values() if c == 1)}、停後仍在 {sum(1 for c in codes.values() if c == 2)}")
    if done:
        cp = C.find_card(root, a.card)
        prev = C.read_card(cp)["head"].get("previous")
        line = f"{C.stamp()} 已關 session {'、'.join(done)}（{len(done)} 個，由 {a.as_}）"

        def fn(ct: C.CardText):
            if prev in done:
                ct.set_head("previous", "")
            ct.append("Log", line)
        C.edit_card(cp, fn, True)
        out("OK", f"卡 Log：{line}")
    return worst


STANDBY_KEY = "common.session.standby_minutes"  # handoff.STANDBY_KEY; {"min": 20, "max": 55}
STANDBY_MAX_DEFAULT = 55
HANDOFF_PREFIXES = ("交棒：", "Handoff: ")


def standby_max(root: Path) -> int:
    v = C.load_setting(root, STANDBY_KEY, None)
    try:
        return int(v.get("max", STANDBY_MAX_DEFAULT)) if isinstance(v, dict) else STANDBY_MAX_DEFAULT
    except (TypeError, ValueError):
        return STANDBY_MAX_DEFAULT


def stale_predecessors(root: Path, ref, cap: int) -> list[tuple[str, Path, str, int]]:
    """(previous, card, owner, minutes) for cards whose previous handed over to the owner at least cap minutes ago
    (release only prints the stop command, so an idle successor could leave the predecessor open for hours)."""
    res = []
    for p in C.all_cards(root):
        try:
            c = C.read_card(p)
        except (OSError, UnicodeDecodeError):
            continue
        prev, owner = c["head"].get("previous", ""), c["head"].get("owner", "")
        if not prev or not owner or prev == owner:
            continue
        marks = [s for s, t in C.log_lines(c) if t.startswith(tuple(f"{x}{prev} → {owner}" for x in HANDOFF_PREFIXES))]
        if not marks:
            continue
        try:
            mins = int((ref - datetime.strptime(marks[-1], "%Y-%m-%d %H:%M")).total_seconds() // 60)
        except ValueError:
            continue
        if mins >= cap:
            res.append((prev, p, owner, mins))
    return res


def stop_stale(a, root: Path, lister=list_processes, killer=kill_tree, ref=None) -> int:
    """Close every predecessor on standby past the max; the successor (card owner) is the caller."""
    cap = standby_max(root)
    found = stale_predecessors(root, ref or C.now(), cap)
    if not found:
        out("OK", f"沒有待命超過 {cap} 分的前任")
        return 0
    procs = lister()
    codes = []
    for prev, p, owner, mins in found:
        out("WARN", f"{p.name}：前任 {prev} 待命 {mins} 分，超過 {cap} 分")
        sub = argparse.Namespace(name=prev, card=str(p), as_=owner, apply=a.apply)
        codes.append(stop(sub, root, lister, killer, procs=procs))
    return max(codes)


def default_caller(root: Path, card: str) -> str:
    """--as left out -> the owner of a lead --card; other cards still need --as ('' = refused)."""
    h = C.read_card(C.find_card(root, card))["head"]
    owner = h.get("owner", "")
    if h.get("kind") == "lead" and owner:
        out("OK", f"--as 沒給，取 lead 卡 owner：{owner}")
        return owner
    out("STOP", "拒：--as 沒給，且 --card 不是有 owner 的 lead 卡；給 --as <自己的 session 名>")
    return ""


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="session_stop.py", description="依 session 名結束行程")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--name", action="append", help="要關的 session 名；可重複給，逐個關")
    g.add_argument("--all-closed-cards", action="store_true",
                   help="關全部卡已結案（status: done）、行程還在、啟動器開的 worker、reviewer")
    g.add_argument("--stale-predecessors", action="store_true",
                   help="關全部卡上待命超過 common.session.standby_minutes max 分的前任（由該卡 owner 關）")
    ap.add_argument("--card", help="卡號或卡的路徑；lead 關 worker 時給 lead 卡（--stale-predecessors 不用）")
    ap.add_argument("--as", dest="as_", help="呼叫者自己的 session 名（--card 是 lead 卡時預設它的 owner）")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--root", type=Path, default=None)
    a = ap.parse_args(argv)
    bad = [n for n in a.name or [] if re.search(r"[*?\[\]\s]", n)]
    if bad:
        out("STOP", f"拒：--name 不收萬用字元與空白：{'、'.join(bad)}")
        return 1
    try:
        root = a.root.resolve() if a.root else C.find_root(HERE)
        if a.stale_predecessors:
            return stop_stale(a, root)
        if not a.card:
            out("STOP", "拒：要給 --card")
            return 1
        if not a.as_:
            a.as_ = default_caller(root, a.card)
            if not a.as_:
                return 1
        if a.name and len(a.name) == 1:
            a.name = a.name[0]
            return stop(a, root)
        return stop_many(a, root)
    except C.CardError as e:
        out("FAIL", str(e))
        return 1


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
