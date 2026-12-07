"""Purpose: card checks: problem reports (Result partial / blocked / failed, status blocked) get one read-only check card (report B1-B3, C3).
Usage: python card.py checks [<lead card id>] [--json] [--apply]   (default card = the one open main lead card; --apply writes drafts and the pending mark)
Exit codes: 0 listed (also when checks are needed) | 2 FAIL (card not found)
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import re
from datetime import datetime, timedelta
from pathlib import Path

import card as C

FIELD = "checked_by"
PENDING = "pending"
PROBLEM_RE = re.compile(r"^\s*(?:\d{1,2}:\d{2}\s+)?(?:\S+\s+)?(partial|blocked|failed)(?=[\s:：，,]|$)")
TIME_RE = re.compile(r"^\s*\d{1,2}:\d{2}\s+")
PARTIAL_RE = re.compile(r"^\s*(?:\S+\s+)?partial(?=[\s:：，,]|$)")
PROGRESS_STATUSES = ("todo", "doing")
TEMPLATE = Path(__file__).resolve().parent / "check_template.md"
DRAFT_DIR_REL = Path("20_shared") / "20_work" / "scratch" / "check-drafts"
CARD_TOOL_REL = "20_shared/30_tools/cli/card/card.py"
TIER = "strong/medium"
RUN_SEP = "；"
# rule 4b (stop_gate reads `checks --json`) no longer asks for a check card when the problem is handled
# Chinese and English labels both match
WAIT_RE = re.compile(r"待使用者|等\s*[A-Z]\d{4}|waiting on (?:user|[A-Z]\d{4})", re.I)
# 「已轉 L#### 處理 L####」 hands the card to a sub-lead; L#### was still dispatched
DISPOSE_RE = re.compile(r"處置|不另?開檢查卡|免開|轉給?\s*[A-Z]\d{4}|\bresolved\b|no check card|handed to [A-Z]\d{4}", re.I)
REJECT_LOG = ("退回：", "rejected:", "Rejected:")
SEND_LOG = "送審（"  # the task card Log line `card.py send-review` writes (card_flow.cmd_send_review)
REVIEW_WAIT_KEY = "common.card.review_wait_minutes"
REVIEW_WAIT_DEFAULT = 60
LOG_TIME_RE = re.compile(r"^\s*(\d{4}-\d{2}-\d{2} \d{2}:\d{2})")
REVIEW_DIR_REL = Path("20_shared") / "20_work" / "cards" / "reviews"
# the dispatch line `card.py dispatch` writes on the worker card names the dispatching lead card
DISPATCH_RE = re.compile(r"派工（([A-Z]\d{4,})[\s）]")


def add_parser(sub) -> None:
    s = sub.add_parser("checks", help="列要開檢查卡的卡：lead 卡 Running 上的卡＋帶 checked_by: pending 的卡（--apply 寫草稿與 pending 標記）")
    s.add_argument("id", nargs="?", help="lead 卡號或路徑（預設：唯一一張未結案的主 lead 卡）")
    s.add_argument("--json", action="store_true", help="改印 1 行 JSON（stop_gate 用）")
    s.add_argument("--apply", action="store_true", help="寫檢查卡草稿、原卡標 checked_by: pending#<key>")


def problem(c: dict) -> str:
    """Problem text of a read card, '' when none: Result first line (HH:mm dropped) when it says partial /
    blocked / failed; else Open when status is blocked."""
    res = next((ln.strip() for ln in c["sections"].get("Result", "").split("\n") if ln.strip()), "")
    if PROBLEM_RE.match(res):
        return TIME_RE.sub("", res)
    if c["head"].get("status") == "blocked":
        return "blocked：" + (C.one_line(c["state"].get("Open") or "") or "（Open 空）")
    return ""


def issue_key(cid: str, text: str) -> str:
    return hashlib.sha1(f"{cid}\n{text}".encode("utf-8")).hexdigest()[:8]


def parse_mark(v) -> tuple[str, str]:
    s = str(v or "").strip()
    who, _, key = s.partition("#")
    return who.strip(), key.strip()


def need(root: Path, path: Path) -> dict | None:
    """Public API. None when the card reports no problem or a check card for this problem exists.
    Else {'id', 'key', 'problem', 'pending', 'card', 'draft', 'cmd'}."""
    c = C.read_card(path)
    cid = c["head"].get("id") or path.stem.split("_")[0]
    text = problem(c)
    if not text:
        return None
    key = issue_key(cid, text)
    who, mkey = parse_mark(c["head"].get(FIELD))
    if mkey == key and who and who != PENDING:
        return None
    draft = root / DRAFT_DIR_REL / f"{cid}-{key}.md"
    cmd = (f'python {CARD_TOOL_REL} dispatch --from {C.rel_win(root, draft)} --title "檢查 {cid}：問題是否成立" '
           f"--short check-{cid.lower()}-{key} --tier {TIER} --checks {cid} --apply")
    return {"id": cid, "key": key, "problem": text, "pending": who == PENDING and mkey == key,
            "card": C.rel_win(root, path), "draft": C.rel_win(root, draft), "cmd": cmd}


def log_time(line: str) -> datetime | None:
    m = LOG_TIME_RE.match(line)
    return datetime.strptime(m.group(1), "%Y-%m-%d %H:%M") if m else None


def review_wait(root: Path) -> float:
    v = C.load_setting(root, REVIEW_WAIT_KEY, REVIEW_WAIT_DEFAULT)
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0 else REVIEW_WAIT_DEFAULT


def find_lead(root: Path) -> Path | None:
    """The open main lead card, None when there is none or several (lead_card's own OK line is swallowed)."""
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            return C._card_do("card_flow").lead_card(root, None)
    except Exception:  # noqa: BLE001 - trigger never raises; no lead card just means no lead Log to read
        return None


def waived(root: Path, path: Path, lead: Path | None) -> str:
    """Why a reported problem needs no check card ('' = it still does): accepted (done), rejected (doing with a
    退回 Log line), reviewer opened (review file exists, or a 送審 Log line younger than review_wait minutes), Open / Waiting waits on the user or another card, or the
    lead card's Log has a disposition line naming this card. Reject counts only while the card is back at doing (the
    next report moves it on); a review file counts only when written after the last reject (a later round is new)."""
    c = C.read_card(path)
    cid = c["head"].get("id") or path.stem.split("_")[0]
    status = c["head"].get("status")
    if status == "done":
        return "已 accept"
    log = c["sections"].get("Log", "").split("\n")
    rejects = [ln for ln in log if any(k in ln for k in REJECT_LOG)]
    if status == "doing" and rejects:
        return "已 reject"
    # partial on a card still at todo / doing is progress (a report moves the card to review)
    if status in PROGRESS_STATUSES and PARTIAL_RE.match(problem(c)):
        return f"進度 partial（status {status}）"
    rv = root / REVIEW_DIR_REL / f"{cid}.md"
    if rv.is_file():
        last = log_time(rejects[-1]) if rejects else None
        if last is None or datetime.fromtimestamp(rv.stat().st_mtime) >= last:
            return "已開 reviewer"
    # the stop gate can run between send-review and the reviewer's first write; the waiver expires after review_wait
    sends = [ln for ln in log if SEND_LOG in ln]
    if sends:
        last, sent = (log_time(rejects[-1]) if rejects else None), log_time(sends[-1])
        if last is None or (sent is not None and sent >= last):
            if sent is None or C.now() - sent <= timedelta(minutes=review_wait(root)):
                return "已送審"
    for k in ("Open", "Waiting"):
        m = WAIT_RE.search(c["state"].get(k) or "")
        if m:
            return f"{k} 寫「{m.group(0)}」"
    if lead is not None and lead.resolve() != path.resolve():
        try:
            log = C.read_card(lead)["sections"].get("Log", "")
        except (OSError, UnicodeDecodeError):
            log = ""
        if any(cid in ln and DISPOSE_RE.search(ln) for ln in log.split("\n")):
            return "lead 卡 Log 已寫處置"
    return ""


def render_draft(info: dict) -> str:
    tpl = TEMPLATE.read_text(encoding="utf-8").replace("\r\n", "\n")
    for k in ("card", "key", "problem"):
        tpl = tpl.replace(f"<{k}>", info["id"] if k == "card" else info[k])
    return tpl.replace("<card_path>", info["card"].replace("\\", "/"))


def stage(root: Path, path: Path, info: dict) -> None:
    """Write the draft and mark the card pending#<key> (same draft path on a repeat: no second card)."""
    C.atomic_write(root / DRAFT_DIR_REL / Path(info["draft"]).name, render_draft(info))
    if not info["pending"]:
        C.edit_card(path, lambda ct: ct.set_head(FIELD, f"{PENDING}#{info['key']}"), True)
        info["pending"] = True


def trigger(root: Path, path: Path, apply: bool) -> dict | None:
    """Called after accept / do / set wrote the card. Prints what to dispatch; never raises."""
    try:
        info = need(root, path)
        if not info:
            return None
        why = waived(root, path, find_lead(root))
        if why:
            C.out("SKIP", f"{info['id']} 不開檢查卡：{why}")
            return None
        if not apply:
            C.out("WARN", f"{info['id']} 回報有問題（{info['problem'][:60]}）：--apply 後會產檢查卡草稿 {info['draft']}")
            return info
        stage(root, path, info)
    except (OSError, C.CardError, UnicodeDecodeError) as e:
        C.out("WARN", f"檢查卡草稿沒寫成，不擋本動作：{type(e).__name__}: {e}；之後跑 card.py checks --apply")
        return None
    C.out("WARN", f"{info['id']} 回報有問題，要開檢查卡（不等使用者）：{info['cmd']}")
    return info


def mark_dispatched(path: Path, new_id: str, key: str) -> None:
    def fn(ct: C.CardText):
        ct.set_head(FIELD, f"{new_id}#{key}")
        ct.append("Log", f"{C.stamp()} 開檢查卡 {new_id}（問題 key {key}）")
    C.edit_card(path, fn, True)


def dispatcher(c: dict) -> str:
    """Id of the lead card that dispatched this read card (last 派工 Log line), '' when none."""
    ids = DISPATCH_RE.findall(c["sections"].get("Log", ""))
    return ids[-1] if ids else ""


def candidates(root: Path, lead: Path) -> list[Path]:
    """Cards on the lead card's Running plus cards marked checked_by: pending that this lead card dispatched.
    Card L####: a pending card dispatched by sub-lead L#### was asked of L#### and the main lead;
    a pending card with no 派工 line goes to the main lead only."""
    out: list[Path] = []
    lc = C.read_card(lead)
    lid = lc["head"].get("id") or lead.stem.split("_")[0]
    # not find_lead(): it returns the caller's own card under AI_CARD; main vs sub-lead by short name as card_flow
    is_main = lc["head"].get("kind") == "lead" and not lead.stem.split("_", 1)[-1].startswith("lead-")
    run = lc["state"].get("Running") or ""
    for item in run.split(RUN_SEP):
        ref = item.strip().split(" ")[0] if item.strip() else ""
        if C.ID_RE.match(ref):
            try:
                out.append(C.find_card(root, ref))
            except C.CardError:
                continue
    for p in C.all_cards(root):
        try:
            c = C.read_card(p)
        except (OSError, UnicodeDecodeError):
            continue
        if parse_mark(c["head"].get(FIELD))[0] != PENDING:
            continue
        by = dispatcher(c)
        if by == lid or (not by and is_main):
            out.append(p)
    return list(dict.fromkeys(q.resolve() for q in out))


def cmd_checks(a, root: Path) -> int:
    lead = C.find_card(root, a.id) if a.id else C._card_do("card_flow").lead_card(root, None)
    found, skipped = [], []
    for p in candidates(root, lead):
        try:
            info = need(root, p)
            why = waived(root, p, lead) if info else ""
        except (OSError, UnicodeDecodeError):
            continue
        if why:
            skipped.append({"id": info["id"], "key": info["key"], "why": why})
            continue
        if info:
            if a.apply:
                stage(root, p, info)
            found.append(info)
    if a.json:
        print(json.dumps({"lead": C.rel_win(root, lead), "need": found, "waived": skipped}, ensure_ascii=False))
        return 0
    for x in skipped:
        C.out("SKIP", f"{x['id']} 不開檢查卡：{x['why']}")
    if not found:
        C.out("OK", "沒有要開檢查卡的卡")
        return 0
    for x in found:
        C.out("WARN", f"{x['id']}：{x['problem'][:80]}")
        C.out("WARN", f"  派：{x['cmd']}" if a.apply else f"  草稿未寫：加 --apply 寫 {x['draft']}，再照印出的指令派")
    return 0
