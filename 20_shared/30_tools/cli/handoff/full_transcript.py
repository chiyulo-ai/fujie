"""full_transcript
用途：把 1 份 Claude Code 對話紀錄檔（.jsonl）抽成給外部審查者的完整對話文字（使用者訊息、助理的可見回覆、工具呼叫與結果），遮罩後分段；另算固定指標；唯讀。只收白名單內的區塊型別，其餘型別整塊丟掉。
用法：import full_transcript as FT; segs, info = FT.build(path, opts, extra); FT.metrics(path, stats)；由 clean_review.py、worker_sample.py 載入
結束碼：零件，不單獨執行（無 CLI）
"""
from __future__ import annotations

import collections
import getpass
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "components" / "transcript-digest"))
import transcript_digest as TD  # noqa: E402

# Whitelist, not blacklist: a block whose type is not listed here is never read, counted by type, or rendered
# (card L#### D3). New block types stay out until someone adds them on purpose.
KEEP_BLOCKS = ("text", "tool_use", "tool_result")
KEEP_ROWS = ("user", "assistant")
# Cut sizes in chars; callers may override through opts (setting common.session.clean_review.full).
DEFAULTS = {"seg_chars": 80000, "user_chars": 6000, "reply_chars": 6000, "arg_chars": 500,
            "result_head": 400, "result_tail": 200}
CUT = "…（省略 {n:,} 字）…"
# Card L#### D10: a tool call that names one of these folders, or a result that mentions one, is not sent at all.
# Matched by the last folder name alone, so a listing of the folder itself, a relative path after a change of
# directory, and a bare mention are all held. Over-holding is the intended side of the error.
DENY_SOURCES = ("30_workspace/10_company", "20_shared/40_identity")
DENY_RX = re.compile(r"(?<![0-9A-Za-z_])(?:%s)(?![0-9A-Za-z_])" % "|".join(
    re.escape(d.rsplit("/", 1)[-1]) for d in DENY_SOURCES), re.IGNORECASE)
WITHHELD = "（來源在限制夾，整段不送）"
# On top of TD.redact (secrets, emails, disk paths). Order: IPv4, IPv6/MAC, then user@host without a TLD.
IPV4 = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])")
IPV6 = re.compile(r"(?<![\w:])(?:[0-9A-Fa-f]{1,4}:){3,7}[0-9A-Fa-f]{1,4}(?![\w:])")
ACCOUNT_AT = re.compile(r"(?<![\w.<>-])[A-Za-z_][\w.-]*@[A-Za-z0-9][\w.-]*")
ACCOUNT_MIN = 4  # shorter names would mask ordinary words
MARK_USER, MARK_FAIL, MARK_API = "] 使用者：", "  結果（失敗，", "] API 錯誤："


def account_names(extra: tuple[str, ...]) -> tuple[str, ...]:
    """Names to mask everywhere: the given strings, the local part of any that is an email, the OS login name."""
    out = list(extra)
    out += [s.split("@", 1)[0] for s in extra if "@" in s]
    try:
        out.append(getpass.getuser())
    except (OSError, KeyError, ImportError):
        pass
    seen = []
    for s in out:
        if s and len(s) >= ACCOUNT_MIN and s not in seen:
            seen.append(s)
    return tuple(sorted(seen, key=len, reverse=True))


def mask(text: str, extra: tuple[str, ...]) -> tuple[str, dict]:
    """TD.redact, then IP addresses and account names."""
    text, counts = TD.redact(text, extra)
    for kind, rx, rep in (("ip", IPV4, "<IP>"), ("ip", IPV6, "<IP>"), ("account", ACCOUNT_AT, "<帳號>")):
        text, n = rx.subn(rep, text)
        if n:
            counts[kind] = counts.get(kind, 0) + n
    return text, counts


def restricted(s) -> bool:
    """True when a string, or any string inside a dict or list, names the last folder of a DENY_SOURCES entry."""
    if isinstance(s, str):
        return bool(DENY_RX.search(s))
    if isinstance(s, dict):
        return any(restricted(k) or restricted(v) for k, v in s.items())
    if isinstance(s, (list, tuple)):
        return any(restricted(v) for v in s)
    return False


def weight(seg: str) -> int:
    """How much a segment is worth reviewing when the budget cannot cover all of them (card L#### D8)."""
    return 3 * seg.count(MARK_USER) + 2 * seg.count(MARK_FAIL) + 2 * seg.count(MARK_API)


def clip(s: str, head: int, tail: int = 0) -> str:
    """Keep head and tail chars; one marker says how much was cut."""
    if len(s) <= head + tail:
        return s
    return s[:head] + CUT.format(n=len(s) - head - tail) + (s[-tail:] if tail else "")


def _local(ts: str) -> str:
    try:
        t = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return "--:--"
    if t.tzinfo is None:
        t = t.replace(tzinfo=timezone.utc)
    return t.astimezone().strftime("%H:%M")


def _result_text(content) -> str:
    """Text of a tool result; only 'text' sub-blocks, anything else is dropped."""
    if isinstance(content, str):
        return content
    return "\n".join(b.get("text") or "" for b in content or []
                     if isinstance(b, dict) and b.get("type") == "text")


def extract(path: Path) -> tuple[list[dict], int]:
    """Events in file order and the number of dropped blocks.
    Event: {t, kind: user|reply|api_error|call|result, text, ctx?, name?, err?, size?}."""
    events, dropped, denied = [], 0, set()
    with open(path, encoding="utf-8") as f:
        for line in f:
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if not isinstance(d, dict) or d.get("type") not in KEEP_ROWS or d.get("isSidechain"):
                continue
            m = d.get("message") or {}
            t, c = _local(d.get("timestamp", "")), m.get("content")
            in_deny = restricted(d.get("cwd"))  # working directory of the row is inside a restricted folder
            if d["type"] == "user" and isinstance(c, str):
                if not d.get("isMeta") and c.strip():
                    events.append({"t": t, "kind": "user", "text": c})
                continue
            u = m.get("usage") or {}
            ctx = u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0) + u.get("cache_creation_input_tokens", 0)
            for b in c or []:
                if not isinstance(b, dict) or b.get("type") not in KEEP_BLOCKS:
                    dropped += 1
                    continue
                bt = b["type"]
                if bt == "text":
                    if not (b.get("text") or "").strip() or d.get("isMeta"):
                        continue
                    if d["type"] == "user":
                        events.append({"t": t, "kind": "user", "text": b["text"]})
                    else:
                        kind = "api_error" if d.get("isApiErrorMessage") else "reply"
                        events.append({"t": t, "kind": kind, "text": b["text"], "ctx": ctx})
                elif bt == "tool_use" and d["type"] == "assistant":
                    arg = json.dumps(b.get("input") or {}, ensure_ascii=False, sort_keys=True)
                    # The parsed input, not its JSON text: an escaped newline there would hide the word boundary.
                    held = in_deny or restricted(b.get("input"))
                    if held:
                        denied.add(b.get("id"))
                    events.append({"t": t, "kind": "call", "name": str(b.get("name")), "ctx": ctx, "key": arg,
                                   "text": WITHHELD if held else arg, "held": held})
                elif bt == "tool_result" and d["type"] == "user":
                    txt = _result_text(b.get("content"))
                    held = in_deny or b.get("tool_use_id") in denied or restricted(txt)
                    events.append({"t": t, "kind": "result", "text": WITHHELD if held else txt, "size": len(txt),
                                   "err": bool(b.get("is_error")), "held": held})
    return events, dropped


def render(e: dict, o: dict, extra: tuple[str, ...]) -> tuple[str, dict]:
    """One event as text. Mask first, cut second, so a cut never leaves part of a secret."""
    txt, counts = mask(e["text"], extra)
    k = e["kind"]
    if k == "user":
        return f"[{e['t']}] 使用者：{clip(txt, o['user_chars'])}", counts
    if k == "reply":
        return f"[{e['t']} {e['ctx'] // 1000}k] 助理：{clip(txt, o['reply_chars'])}", counts
    if k == "api_error":
        return f"[{e['t']}] API 錯誤：{clip(' '.join(txt.split()), o['arg_chars'])}", counts
    if k == "call":
        return f"[{e['t']} {e['ctx'] // 1000}k] 呼叫 {e['name']}：{clip(txt, o['arg_chars'])}", counts
    flag = "失敗，" if e.get("err") else ""
    return f"  結果（{flag}{e['size']:,} 字）：{clip(txt, o['result_head'], o['result_tail'])}", counts


def split(items: list[str], seg_chars: int) -> list[str]:
    """Pack whole events into segments of at most seg_chars; an event longer than that is cut in pieces."""
    segs, cur, used = [], [], 0
    for it in items:
        pieces = [it[i:i + seg_chars] for i in range(0, len(it), seg_chars)] or [""]
        for p in pieces:
            if cur and used + len(p) + 1 > seg_chars:
                segs.append("\n".join(cur))
                cur, used = [], 0
            cur.append(p)
            used += len(p) + 1
    if cur:
        segs.append("\n".join(cur))
    return segs


def build(path: Path, opts: dict | None = None, extra: tuple[str, ...] = ()) -> tuple[list[str], dict]:
    """Segments (redacted) and info {chars, segments, events, dropped_blocks, withheld, redacted}."""
    o = dict(DEFAULTS)
    o.update({k: int(v) for k, v in (opts or {}).items() if k in DEFAULTS})
    events, dropped = extract(path)
    extra = account_names(tuple(extra))
    items, counts = [], collections.Counter()
    for e in events:
        s, c = render(e, o, extra)
        items.append(s)
        counts.update(c)
    segs = split(items, max(1000, o["seg_chars"]))
    return segs, {"chars": sum(len(s) for s in segs), "segments": len(segs), "events": len(events),
                  "dropped_blocks": dropped, "withheld": sum(1 for e in events if e.get("held")),
                  "redacted": dict(counts)}


def metrics(path: Path, stats: dict) -> dict:
    """Fixed per-session numbers for term-over-term comparison (card L#### D2, D12); no model involved."""
    events, _ = extract(path)
    calls = collections.Counter((e["name"], e["key"]) for e in events if e["kind"] == "call")
    n_calls = sum(calls.values())
    prompts = max(1, int(stats.get("user_prompts", 0)))
    # Per-prompt keys stay for old rows; per-turn keys compare across terms where turns start from cross-session
    # messages, not typed prompts (card L#### D4: lead<N> had 1 typed prompt and 19 turns).
    turns = max(1, int(stats.get("turns", 0)))
    ctxs = [e["ctx"] for e in events if e.get("ctx")]
    return {"api_calls": int(stats.get("api_calls", 0)),
            "ctx_start": int(stats.get("ctx_start", 0)),
            "ctx_end": ctxs[-1] if ctxs else 0,
            "ctx_per_prompt": int(stats.get("ctx_sum", 0)) // prompts,
            "calls_per_prompt": round(n_calls / prompts, 1),
            "ctx_per_turn": int(stats.get("ctx_sum", 0)) // turns,
            "calls_per_turn": round(n_calls / turns, 1),
            "tool_fail_pct": round(100 * sum(1 for e in events if e["kind"] == "result" and e.get("err")) / max(1, n_calls), 1),
            "repeat_calls": sum(n - 1 for n in calls.values() if n > 1),
            "api_errors": sum(1 for e in events if e["kind"] == "api_error")}
