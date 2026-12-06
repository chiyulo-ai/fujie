"""records Purpose: gather the user's own words into dated pending files, finalize cleaned files with an index, and scaffold per-session records.
Usage: python records.py [--root DIR] collect [--since YYYY-MM-DD] [--transcripts DIR] | finalize <YYYY-MM-DD> | session <name>  (writers need --apply)
Exit codes: 0 OK | 1 WARN (nothing to do, pending not cleaned yet, missing pieces) | 2 FAIL (bad arguments, files missing)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "card"))
import card as C  # noqa: E402

TOOL = "records"
STATE_NAME = ".collected.json"
TIME_FORMATS = ("%Y%m%d-%H%M%S", "%Y%m%d-%H%M", "%Y%m%dT%H%M%S", "%Y-%m-%dT%H-%M-%S",
                "%Y-%m-%d_%H%M%S", "%Y-%m-%d_%H%M", "%Y%m%d%H%M%S")
# Text starting with these tags is injected by the system, not typed by the user.
SYSTEM_PREFIXES = (
    "<task-notification", "<scheduled-task", "<cross-session-message", "<teammate-message",
    "<agent-message", "<system-reminder", "<command-message", "<command-name",
    "<local-command-stdout", "<local-command-stderr", "<local-command-caveat",
    "<user-prompt-submit-hook", "Caveat: The messages below were generated", "[Request interrupted by user",
)
HEAD_RE = re.compile(r"^### (\d{2}:\d{2})｜(.*)$")
# First prompts written by the launcher; templates live in first_prompts.py, shared with launch.py (card L####).
# Whole-text match only, so a user line with extra words before or after is kept.
sys.path.insert(0, str(HERE))
import first_prompts as FP  # noqa: E402

LAUNCH_RES = FP.all_regexes()
# --prompt overrides (e.g. a lead's resume notice) are kept by launch.py as the last argv item of this file.
LAUNCH_SPEC = "20_shared/20_work/usage/launch/{session}.spec.json"


def out(level: str, msg: str) -> None:
    C.out(level, msg, TOOL)


def rec_dir(root: Path) -> Path:
    return root / "20_shared" / "20_work" / "records"


def is_system_text(text: str) -> bool:
    return text.lstrip().startswith(SYSTEM_PREFIXES)


def spec_prompt(root: Path, session: str) -> str | None:
    if not session or re.search(r"[\\/:*?\"<>|]", session):
        return None
    p = root / LAUNCH_SPEC.format(session=session)
    try:
        argv = json.loads(p.read_text(encoding="utf-8")).get("argv") or []
    except (OSError, ValueError, AttributeError):
        return None
    return argv[-1] if argv and isinstance(argv[-1], str) else None


def is_launch_text(text: str, spec_text: str | None) -> bool:
    """True when the text is a launcher first prompt: a launch.py template, or this session's recorded --prompt."""
    t = one_para(text)
    if any(r.fullmatch(t) for r in LAUNCH_RES):
        return True
    return bool(spec_text) and t == one_para(spec_text)


def one_para(text: str) -> str:
    """Keep the message as one paragraph: collapse blank lines, keep line breaks inside."""
    lines = [ln.rstrip() for ln in text.replace("\r\n", "\n").strip().split("\n")]
    return "\n".join(ln for ln in lines if ln.strip())


# ---------------------------------------------------------------- state

def load_state(root: Path) -> dict:
    p = rec_dir(root) / "raw" / STATE_NAME
    if p.is_file():
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            return {"files": list(d.get("files", [])), "keys": list(d.get("keys", []))}
        except ValueError:
            pass
    return {"files": [], "keys": []}


def save_state(root: Path, st: dict) -> None:
    C.atomic_write(rec_dir(root) / "raw" / STATE_NAME, json.dumps(st, ensure_ascii=False, indent=0) + "\n")


# ---------------------------------------------------------------- source 1: hook raw files

def raw_time(path: Path, head: dict) -> datetime:
    for k in ("time", "ts", "timestamp"):
        v = str(head.get(k, "")).strip()
        if v:
            try:
                return datetime.fromisoformat(v.replace("Z", "+00:00")).astimezone().replace(tzinfo=None)
            except ValueError:
                pass
    for fmt in TIME_FORMATS:
        try:
            return datetime.strptime(path.stem, fmt)
        except ValueError:
            continue
    return datetime.fromtimestamp(path.stat().st_mtime)


def raw_entries(root: Path, collected: set[str]) -> list[dict]:
    """One entry per hook file raw/<session>/<time>.md not yet collected."""
    base = rec_dir(root) / "raw"
    res = []
    if not base.is_dir():
        return res
    for sd in sorted(d for d in base.iterdir() if d.is_dir()):
        for f in sorted(sd.glob("*.md")):
            rel = f.relative_to(base).as_posix()
            if rel in collected or f.name.startswith("last"):
                continue
            fm, body = C.split_front(f.read_text(encoding="utf-8", errors="replace"))
            head = C.parse_head(fm) if fm else {}
            text = one_para(body)
            session = str(head.get("session") or sd.name)
            launch = bool(text) and is_launch_text(text, spec_prompt(root, session))
            res.append({"time": raw_time(f, head), "session": session, "text": text, "file": rel, "key": None,
                        "launch": launch, "skip": not text or is_system_text(text) or launch})
    return res


# ---------------------------------------------------------------- source 2: transcripts

def _user_text(rec: dict) -> str | None:
    """User-typed text from one transcript record (Claude Code jsonl, or generic {role, content})."""
    if rec.get("isMeta") or rec.get("isSidechain") or "toolUseResult" in rec:
        return None
    msg = rec.get("message") if isinstance(rec.get("message"), dict) else rec
    if rec.get("type", "user") != "user" or msg.get("role", "user") != "user":
        return None
    content = msg.get("content")
    if isinstance(content, str):
        text = content
    elif isinstance(content, list):
        if any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content):
            return None
        text = "\n".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")
    else:
        return None
    if not text.strip() or is_system_text(text):
        return None
    return text


def _parse_ts(s: str, fallback: datetime) -> datetime:
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00")).astimezone().replace(tzinfo=None)
    except (ValueError, TypeError):
        return fallback


def transcript_entries(tdir: Path, keys: set[str], agent: str | None) -> list[dict]:
    res = []
    for f in sorted(tdir.glob("*.jsonl")):  # top level only: subagent transcripts live in subfolders
        fallback = datetime.fromtimestamp(f.stat().st_mtime)
        title = ""
        rows = []
        with open(f, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(rec, dict):
                    continue
                if rec.get("customTitle"):
                    title = str(rec["customTitle"])
                t = _user_text(rec)
                if t is not None:
                    rows.append((rec, t))
        session = title or (f"{agent}-{f.stem}" if agent else f.stem)
        for rec, t in rows:
            key = hashlib.sha1(f"{f.stem}\n{rec.get('timestamp', '')}\n{t}".encode("utf-8")).hexdigest()[:16]
            if key in keys:
                continue
            launch = is_launch_text(t, None)
            res.append({"time": _parse_ts(rec.get("timestamp", ""), fallback), "session": session,
                        "text": one_para(t), "file": None, "key": key, "launch": launch, "skip": launch})
    return res


# ---------------------------------------------------------------- pending / final files

def front(type_: str, title: str, status: str) -> str:
    return f"---\ntype: {type_}\ntitle: {title}\nstatus: {status}\n---\n"


def block(e: dict) -> str:
    return f"### {e['time'].strftime('%H:%M')}｜{e['session']}\n{e['text']}\n"


def cmd_collect(a, root: Path) -> int:
    st = load_state(root)
    since = None
    if a.since:
        try:
            since = datetime.strptime(a.since, "%Y-%m-%d")
        except ValueError as e:
            raise C.CardError(f"--since 應為 YYYY-MM-DD：{a.since}") from e
    entries = raw_entries(root, set(st["files"]))
    if a.transcripts:
        td = Path(a.transcripts)
        if not td.is_dir():
            raise C.CardError(f"對話紀錄夾不存在：{td}")
        entries += transcript_entries(td, set(st["keys"]), a.agent)
    if since:
        entries = [e for e in entries if e["time"] >= since]
    keep = sorted((e for e in entries if not e["skip"]), key=lambda e: e["time"])
    by_day: dict[str, list[dict]] = {}
    for e in keep:
        by_day.setdefault(e["time"].strftime("%Y-%m-%d"), []).append(e)
    udir = rec_dir(root) / "user"
    for day, es in sorted(by_day.items()):
        p = udir / f"{day}.pending.md"
        verb = "會寫" if not a.apply else "已寫"
        out("OK", f"{verb} {p}：{len(es)} 則")
        if a.apply:
            if p.is_file():
                text = p.read_text(encoding="utf-8").rstrip("\n") + "\n\n"
            else:
                text = front("User Words Pending", f"使用者原話待整理 {day}", "pending") + f"# {day} 待整理\n\n"
            text += "\n".join(block(e) for e in es)
            C.atomic_write(p, text)
    n_launch = sum(1 for e in entries if e["launch"])
    if n_launch:
        out("OK", f"略過啟動器首句 {n_launch} 則（照樣記進 {STATE_NAME}）")
    if a.apply:
        st["files"] += [e["file"] for e in entries if e["file"]]
        st["keys"] += [e["key"] for e in entries if e["key"]]
        save_state(root, st)
    if not keep:
        out("OK", "沒有新的原話")
        return 0
    if not a.apply:
        out("OK", f"乾跑：共 {len(keep)} 則；加 --apply 才寫")
    return 0


def parse_blocks(body: str) -> list[dict]:
    blocks, cur = [], None
    for ln in body.split("\n"):
        m = HEAD_RE.match(ln)
        if m:
            parts = m.group(2).split("｜")
            cur = {"time": m.group(1), "session": parts[0].strip(),
                   "topic": parts[1].strip() if len(parts) > 1 else "",
                   "card": parts[2].strip() if len(parts) > 2 else "", "lines": []}
            blocks.append(cur)
        elif cur is not None:
            cur["lines"].append(ln)
    for b in blocks:
        b["text"] = "\n".join(b.pop("lines")).strip("\n")
    return blocks


def render_block(b: dict) -> str:
    parts = [b["time"], b["session"]]
    if b["topic"] or b["card"]:
        parts.append(b["topic"] or "（未填）")
    if b["card"]:
        parts.append(b["card"])
    return f"### {'｜'.join(parts)}\n{b['text']}\n"


def build_index(udir: Path) -> str:
    rows = []
    for f in sorted(udir.glob("????-??-??.md")):
        _, body = C.split_front(f.read_text(encoding="utf-8"))
        for b in parse_blocks(body):
            rows.append(f"| {f.stem} {b['time']} | {b['topic'] or '（未填）'} | {b['card'] or '-'} | "
                        f"[{f.name}]({f.name}) |")
    return (front("Index", "使用者原話索引", "active") + "# 使用者原話索引\n\n"
            "| 時刻 | 主題 | 影響哪張卡 | 檔 |\n|---|---|---|---|\n" + "\n".join(rows) + ("\n" if rows else ""))


def cmd_finalize(a, root: Path) -> int:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", a.date):
        raise C.CardError(f"日期應為 YYYY-MM-DD：{a.date}")
    udir = rec_dir(root) / "user"
    pend = udir / f"{a.date}.pending.md"
    if not pend.is_file():
        raise C.CardError(f"沒有待整理檔：{pend}")
    fm, body = C.split_front(pend.read_text(encoding="utf-8"))
    head = C.parse_head(fm) if fm else {}
    if head.get("status") != "cleaned" and not a.force:
        out("WARN", f"{pend.name} 的 status 不是 cleaned（還沒整理）；整理後改 status: cleaned，或加 --force")
        return 1
    blocks = parse_blocks(body)
    if not blocks:
        raise C.CardError(f"{pend.name} 沒有任何「### HH:mm｜session」段")
    no_topic = [b["time"] for b in blocks if not b["topic"]]
    final = udir / f"{a.date}.md"
    if final.is_file():
        _, old_body = C.split_front(final.read_text(encoding="utf-8"))
        old = parse_blocks(old_body)
        seen = {(b["time"], b["session"], b["text"]) for b in old}
        blocks = old + [b for b in blocks if (b["time"], b["session"], b["text"]) not in seen]
    blocks.sort(key=lambda b: b["time"])
    text = front("User Words", f"使用者原話 {a.date}", "active") + f"# {a.date}\n\n" + "\n".join(render_block(b) for b in blocks)
    if no_topic:
        out("WARN", f"{len(no_topic)} 則沒填主題：{', '.join(no_topic[:5])}")
    if not a.apply:
        out("OK", f"乾跑：會寫 {final}（{len(blocks)} 則）、更新 index.md、刪 {pend.name}；加 --apply 才寫")
        return 0
    C.atomic_write(final, text)
    C.atomic_write(udir / "index.md", build_index(udir))
    pend.unlink()
    out("OK", f"已寫 {final}（{len(blocks)} 則），已更新 index.md，已刪 {pend.name}")
    return 0


def last_reply_file(root: Path, session: str) -> Path:
    return rec_dir(root) / "raw" / f"{session}.last.md"


def cmd_session(a, root: Path) -> int:
    if re.search(r"[\\/:*?\"<>|\s]", a.name):
        raise C.CardError(f"session 名含不合法字元：{a.name}")
    dest = rec_dir(root) / "sessions" / f"{a.name}.md"
    lr = last_reply_file(root, a.name)
    reply = lr.read_text(encoding="utf-8", errors="replace") if lr.is_file() else ""
    reply_body = C.split_front(reply)[1].strip()
    level = "OK"
    if not reply_body:
        level = "WARN"
        out("WARN", f"沒有最後回覆檔：{lr}")
    if dest.is_file():
        old = dest.read_text(encoding="utf-8")
        i = old.find("\n## 最後回覆")
        text = (old[:i] if i >= 0 else old.rstrip("\n")) + "\n## 最後回覆\n" + (reply_body or "（缺）") + "\n"
        verb = "更新最後回覆"
    else:
        text = (front("Session Record", a.name, "active") + f"# {a.name}\n\n## 前情\n"
                + "- \n" * 5 + "\n## 最後回覆\n" + (reply_body or "（缺）") + "\n")
        verb = "建"
    if not a.apply:
        out(level, f"乾跑：會{verb} {dest}；加 --apply 才寫")
        return 1 if level == "WARN" else 0
    C.atomic_write(dest, text)
    out(level, f"已{verb} {dest}；前情 5 行由 light 級模型補")
    return 1 if level == "WARN" else 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="records.py", description="使用者原話與 session 紀錄")
    ap.add_argument("--root", type=Path, default=None)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("collect", help="未整理的原文彙成 user/<日期>.pending.md")
    s.add_argument("--since")
    s.add_argument("--transcripts", help="沒有 hook 的 AI：對話紀錄夾（*.jsonl）")
    s.add_argument("--agent", help="對話紀錄所屬的 AI 名（當 session 名字首）")
    s.add_argument("--apply", action="store_true")
    s = sub.add_parser("finalize", help="整理好的 pending 轉成 user/<日期>.md 並更新索引")
    s.add_argument("date")
    s.add_argument("--force", action="store_true")
    s.add_argument("--apply", action="store_true")
    s = sub.add_parser("session", help="建 sessions/<名>.md 骨架")
    s.add_argument("name")
    s.add_argument("--apply", action="store_true")
    return ap


def main(argv: list[str] | None = None) -> int:
    a = build_parser().parse_args(argv)
    try:
        root = a.root.resolve() if a.root else C.find_root(HERE)
        return {"collect": cmd_collect, "finalize": cmd_finalize, "session": cmd_session}[a.cmd](a, root)
    except C.CardError as e:
        out("FAIL", str(e))
        return 2


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
