"""transcript_digest
用途：把 1 份 Claude Code 對話紀錄檔（.jsonl）裁成 1 份給外部審查者的文字（統計 JSON、前 N 大工具呼叫、重複讀檔、時間線），並遮掉疑似機密、email、磁碟路徑；唯讀。
用法：import transcript_digest as TD; text, info = TD.build(path, max_chars, stats)；或 python transcript_digest.py <紀錄檔 .jsonl> [--max-chars 50000]
結束碼：0 成｜1 找不到或讀不了｜2 中途失敗
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

TOOL = "transcript-digest"
ARG_CHARS = 70
TEXT_CHARS = 50

# Order matters: secrets first, then emails, then paths (a path may contain an email-like user name).
SECRET_PATTERNS = [
    ("anthropic_key", re.compile(r"sk-ant-[A-Za-z0-9_\-]{8,}")),
    ("sk_key", re.compile(r"\bsk-[A-Za-z0-9_\-]{16,}")),
    ("github_token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})")),
    ("aws_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("google_key", re.compile(r"\bAIza[0-9A-Za-z_\-]{30,}")),
    ("slack_token", re.compile(r"\bxox[abprs]-[A-Za-z0-9\-]{10,}")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}")),
    ("bearer", re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._\-]{16,}")),
    ("private_key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]*PRIVATE KEY-----|$)")),
    ("assignment", re.compile(r"(?i)\b(?:api[_-]?key|token|secret|password|passwd|pwd)\b\s*[:=]\s*[\"']?[^\s\"']{6,}")),
    ("long_token", re.compile(r"(?<![A-Za-z0-9])(?=[A-Za-z0-9_\-]*\d)(?=[A-Za-z0-9_\-]*[A-Za-z])[A-Za-z0-9_\-]{40,}(?![A-Za-z0-9])")),
]
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
DISK_PATH = re.compile(r"(?<![A-Za-z])[A-Za-z]:[\\/](?:[^\s\"'<>|*?\\/]+[\\/])*")
HOME_PATH = re.compile(r"(?:~|/home/[^/\s]+|/Users/[^/\s]+)/(?:[^\s\"'/]+/)*")


def redact(text: str, extra: tuple[str, ...] = ()) -> tuple[str, dict]:
    """Mask likely secrets, emails, given extra strings and absolute folder parts. Returns (text, counts by kind)."""
    counts: collections.Counter = collections.Counter()
    for s in extra:
        if s and s in text:
            counts["extra"] += text.count(s)
            text = text.replace(s, "<遮>")
    for kind, rx in SECRET_PATTERNS:
        text, n = rx.subn("<機密>", text)
        counts[kind] += n
    text, n = EMAIL.subn("<email>", text)
    counts["email"] += n
    text, n = DISK_PATH.subn("<路徑>\\\\", text)
    counts["path"] += n
    text, n = HOME_PATH.subn("<路徑>/", text)
    counts["path"] += n
    return text, {k: v for k, v in counts.items() if v}


def _local(ts: str) -> str:
    try:
        t = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return "--:--"
    if t.tzinfo is None:
        t = t.replace(tzinfo=timezone.utc)
    return t.astimezone().strftime("%H:%M")


def _arg(name: str, inp: dict) -> str:
    a = inp.get("command") or inp.get("file_path") or inp.get("pattern") or inp.get("description") or inp.get("to") or ""
    a = " ".join(str(a).split())
    if name in ("Read", "Edit", "Write"):
        a = a.replace("/", "\\").split("\\")[-1]
    return a[:ARG_CHARS]


def _result_len(content) -> int:
    if isinstance(content, str):
        return len(content)
    n = 0
    for b in content or []:
        if isinstance(b, dict) and b.get("type") in ("text", "tool_result"):
            n += len(b.get("text", "") or "") + _result_len(b.get("content"))
    return n


def scan(path: Path, top: int = 10) -> dict:
    """One pass: timeline rows (per API call), top tool calls by result size, repeated reads.
    Timeline format follows <內部草稿>"""
    msgs: "collections.OrderedDict[str, dict]" = collections.OrderedDict()
    calls: dict[str, list] = {}
    reads: collections.Counter = collections.Counter()
    with open(path, encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if not isinstance(d, dict):
                continue
            m = d.get("message") or {}
            if d.get("type") == "assistant" and m.get("id"):
                e = msgs.setdefault(m["id"], {"line": i, "t": _local(d.get("timestamp", "")), "ctx": 0, "out": 0, "acts": []})
                u = m.get("usage") or {}
                if u:
                    e["ctx"] = u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0) + u.get("cache_creation_input_tokens", 0)
                    e["out"] = u.get("output_tokens", 0)
                for b in m.get("content") or []:
                    if not isinstance(b, dict):
                        continue
                    if b.get("type") == "tool_use":
                        inp = b.get("input") or {}
                        arg = _arg(b.get("name", ""), inp)
                        e["acts"].append(f"{b.get('name')}:{arg}")
                        calls[b.get("id")] = [b.get("name"), 0, arg, e["t"]]
                        if b.get("name") == "Read":
                            reads[inp.get("file_path", "").replace("/", "\\").split("\\")[-1]] += 1
                    elif b.get("type") == "text" and (b.get("text") or "").strip():
                        e["acts"].append("TEXT:" + " ".join(b["text"].split())[:TEXT_CHARS])
            elif d.get("type") == "user" and isinstance(m.get("content"), list):
                for b in m["content"]:
                    if isinstance(b, dict) and b.get("type") == "tool_result" and b.get("tool_use_id") in calls:
                        calls[b["tool_use_id"]][1] = _result_len(b.get("content"))
    rows = [f"{e['t']}\t{e['ctx'] // 1000}k\t{e['out']}\t" + " | ".join(e["acts"]) for e in msgs.values()]
    big = sorted(calls.values(), key=lambda x: x[1], reverse=True)[:top]
    return {"timeline": rows,
            "top_calls": [f"{c[3]}\t{c[0]}\t{c[1]:,} 字\t{c[2]}" for c in big if c[1]],
            "repeat_reads": [f"{n}\t{k}" for k, n in reads.most_common() if n > 1]}


def fit_rows(rows: list[str], budget: int) -> list[str]:
    """Keep head and tail rows within budget chars, with one marker line for the cut middle."""
    if sum(len(r) + 1 for r in rows) <= budget:
        return rows
    head, tail, used = [], [], 0
    i, j = 0, len(rows) - 1
    marker = 40
    while i <= j:
        r = rows[i] if len(head) <= len(tail) else rows[j]
        if used + len(r) + 1 + marker > budget:
            break
        used += len(r) + 1
        if len(head) <= len(tail):
            head.append(r)
            i += 1
        else:
            tail.insert(0, r)
            j -= 1
    cut = len(rows) - len(head) - len(tail)
    return head + ([f"…（中間省略 {cut} 列）…"] if cut else []) + tail


def build(path: Path, max_chars: int, stats: dict, extra: tuple[str, ...] = (), top: int = 10) -> tuple[str, dict]:
    """Digest text (redacted, at most max_chars) and info {chars, timeline_rows, timeline_kept, redacted}."""
    s = scan(path, top)
    parts = [
        "## 統計（JSON）", json.dumps(stats, ensure_ascii=False),
        f"## 前 {top} 大工具呼叫（時刻、工具、結果字數、參數）", *(s["top_calls"] or ["無"]),
        "## 重複讀檔（次數、檔名）", *(s["repeat_reads"] or ["無"]),
        "## 時間線（時刻、上下文、輸出 token、動作）",
    ]
    fixed, counts = redact("\n".join(parts), extra)
    budget = max(0, max_chars - len(fixed) - 1)
    red_rows = []
    for r in s["timeline"]:
        rr, c = redact(r, extra)
        red_rows.append(rr)
        for k, v in c.items():
            counts[k] = counts.get(k, 0) + v
    kept = fit_rows(red_rows, budget)
    text = (fixed + "\n" + "\n".join(kept))[:max_chars]
    n_kept = sum(1 for r in kept if not r.startswith("…（中間省略"))
    return text, {"chars": len(text), "timeline_rows": len(red_rows), "timeline_kept": n_kept, "redacted": counts}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="transcript_digest.py", description="對話紀錄檔裁成審查輸入（唯讀）")
    ap.add_argument("path")
    ap.add_argument("--max-chars", type=int, default=50000)
    a = ap.parse_args(argv)
    p = Path(a.path)
    if not p.is_absolute():
        p = (Path.cwd() / p).resolve()
        print(f"[{TOOL}] OK 轉成絕對路徑：{p}")
    if not p.is_file():
        print(f"[{TOOL}] FAIL 找不到紀錄檔：{p}")
        return 1
    try:
        text, info = build(p, a.max_chars, {})
    except OSError as e:
        print(f"[{TOOL}] FAIL 讀不了 {p}：{e}")
        return 2
    print(f"[{TOOL}] OK {info['chars']} 字；時間線 {info['timeline_kept']}/{info['timeline_rows']} 列；遮罩 {info['redacted']}")
    print(text)
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
