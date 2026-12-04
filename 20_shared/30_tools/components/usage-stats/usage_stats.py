"""usage_stats
用途：把 1 份 Claude Code 對話紀錄檔（.jsonl）算成用量數字；不用模型、唯讀。
用法：import usage_stats; usage_stats.summarize(path) -> dict；或 python usage_stats.py <紀錄檔 .jsonl 或 session id>
結束碼：0 成｜1 找不到或讀不了｜2 中途失敗
"""
from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

TOOL = "usage-stats"


def projects_dir() -> Path:
    return Path.home() / ".claude" / "projects"


def find_transcript(session_id: str, projects: Path | None = None) -> Path | None:
    """Locate <session_id>.jsonl under ~/.claude/projects/*/ (projects dir can be passed for tests)."""
    base = projects or projects_dir()
    if not session_id or not base.is_dir():
        return None
    hits = sorted(base.glob(f"*/{session_id}.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True)
    return hits[0] if hits else None


def _text_len(content) -> int:
    if isinstance(content, str):
        return len(content)
    n = 0
    for b in content or []:
        if isinstance(b, dict):
            if b.get("type") == "text":
                n += len(b.get("text", ""))
            elif b.get("type") == "tool_result":
                n += _text_len(b.get("content"))
    return n


def summarize(path: Path, top: int = 3) -> dict:
    """Counts follow <內部草稿> so numbers stay comparable across reviews."""
    usage, tools, reads, prompts, calls, ends = {}, collections.Counter(), collections.Counter(), 0, {}, set()
    with open(path, encoding="utf-8") as f:
        for line in f:
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if not isinstance(d, dict):
                continue
            m = d.get("message") or {}
            if d.get("type") == "assistant":
                u = m.get("usage") or {}
                if m.get("id") and u:
                    ctx = u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0) + u.get("cache_creation_input_tokens", 0)
                    usage[m["id"]] = (ctx, u.get("output_tokens", 0))
                # A turn ends at end_turn; typed prompts undercount turns started by cross-session messages (card L####).
                if m.get("id") and m.get("stop_reason") == "end_turn":
                    ends.add(m["id"])
                for b in m.get("content") or []:
                    if isinstance(b, dict) and b.get("type") == "tool_use":
                        inp = b.get("input") or {}
                        tools[b.get("name")] += 1
                        calls[b.get("id")] = [b.get("name"), 0]
                        if b.get("name") == "Read":
                            reads[inp.get("file_path", "")] += 1
            elif d.get("type") == "user":
                c = m.get("content")
                if isinstance(c, list) and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in c):
                    for b in c:
                        if isinstance(b, dict) and b.get("type") == "tool_result" and b.get("tool_use_id") in calls:
                            calls[b["tool_use_id"]][1] = _text_len(b.get("content"))
                else:
                    txt = c if isinstance(c, str) else " ".join(
                        b.get("text", "") for b in c or [] if isinstance(b, dict) and b.get("type") == "text")
                    if not d.get("isMeta") and txt.strip():
                        prompts += 1
    seq = list(usage.values())
    big = sorted(calls.values(), key=lambda x: x[1], reverse=True)[:top]
    return {
        "user_prompts": prompts,
        "turns": len(ends),
        "api_calls": len(seq),
        "tool_calls": sum(tools.values()),
        "tools": [[n, c] for n, c in tools.most_common()],
        "ctx_start": seq[0][0] if seq else 0,
        "ctx_max": max((s[0] for s in seq), default=0),
        "ctx_sum": sum(s[0] for s in seq),
        "output_tokens": sum(s[1] for s in seq),
        "top_outputs": [[n, c] for n, c in big if c],
        "repeat_reads": sum(1 for v in reads.values() if v > 1),
    }


def one_line(s: dict) -> str:
    """Card Log line body (Taiwanese wording)."""
    tl = "、".join(f"{n} {c}" for n, c in s["tools"][:3])
    big = "、".join(f"{n} {c:,} 字" for n, c in s["top_outputs"])
    return (f"使用者輸入 {s['user_prompts']}、API {s['api_calls']}、工具 {s['tool_calls']}（{tl}）；"
            f"對話 {s['ctx_start']:,} → {s['ctx_max']:,}；輸出 {s['output_tokens']:,} token；"
            f"上下文總和 {s['ctx_sum']:,}；最大輸出 {big or '無'}；重複讀檔 {s['repeat_reads']} 個")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usage_stats.py", description="對話用量統計（唯讀）")
    ap.add_argument("target", help="紀錄檔 .jsonl 路徑或 session id")
    a = ap.parse_args(argv)
    p = Path(a.target)
    if not p.is_file():
        p = find_transcript(a.target)
    if p is None or not p.is_file():
        print(f"[{TOOL}] FAIL 找不到紀錄檔：{a.target}")
        return 1
    try:
        s = summarize(p)
    except OSError as e:
        print(f"[{TOOL}] FAIL 讀不了 {p}：{e}")
        return 2
    print(f"[{TOOL}] OK {p}")
    print(json.dumps(s, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
