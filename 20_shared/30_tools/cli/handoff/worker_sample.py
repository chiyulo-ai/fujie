"""worker_sample
用途：乾淨審查的 worker 抽查（卡 L####）：lead 上任時從前任 lead 任內結案的 worker 挑上下文總和最大的幾個，用 Message Batches API（半價）送 1 批；之後的 takeover 或 --fetch 取回結果，寫進 lead 卡 Log 與 20_shared/20_work/usage/clean-review/workers/<session>.md。
用法：由 clean_review.run() 呼叫 WS.fetch()、WS.submit()；手動取結果：python clean_review.py --card <lead 卡> --fetch-workers [--apply]
結束碼：零件，不單獨執行；回傳值同 clean_review（0 成、乾跑、未到期、未啟用｜1 拒絕且未動檔｜2 中途失敗）
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

import card as C
import usage_stats as US
import transcript_digest as TD
import anthropic_api as AA

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "components" / "spend-ledger"))
import spend_ledger as SL  # noqa: E402

TOOL = "clean-review"
WORKER_MAX_USD = 5.0  # per takeover, on top of the lead review's 1 USD (card L#### D3; 0.5 -> 5, maintainer 2026-11-28, card L####)
BATCH_FACTOR = 0.5  # https://platform.claude.com/docs/en/about-claude/pricing#batch-processing (2026-11-24)
WORKER_DEFAULTS = {"enabled": False, "roles": ["worker", "reviewer"], "input_max_chars": 15000, "max_tokens": 4000}
# max_tokens 2000 -> 4000: all 18 reviews of batch lead<N> hit 2000 (card L#### D2); the setting value wins.
DONE_STATUSES = ("review", "done")
EXPIRE_HOURS = 30  # batches expire after 24 h; keep a margin before giving up on a pending file
API_BASE = "https://api.anthropic.com/v1"
BATCH_REL = "20_shared/20_work/usage/clean-review/batches"
WORKER_OUT_REL = "20_shared/20_work/usage/clean-review/workers"
LINES_PER_WORKER = 0  # card L#### D1: Log gets 1 line per worker (was 4)
TAKEOVER = re.compile(r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}) (?:接手[:：]\s*(\S+)\s*上任|Took over:\s*(\S+))")  # zh/en (card L####)
FAIL_CHARS = 80


def _fail(on_fail, card_path: Path, who: str, reason: str) -> None:
    """Card L#### D9: the caller's hook writes 1 failure line to the lead card Log."""
    if on_fail:
        on_fail(card_path, who, TD.redact(reason)[0])


def emit(level: str, msg: str) -> None:
    print(f"[{TOOL}] {level} {msg}")


def worker_cfg(cfg: dict) -> dict:
    w = dict(WORKER_DEFAULTS)
    if isinstance(cfg.get("workers"), dict):
        w.update(cfg["workers"])
    return w


def term_start(card_path: Path, prev: str) -> datetime | None:
    """Last 'HH:mm 接手：<prev> 上任' in the lead card Log."""
    log = C.read_card(card_path)["sections"].get("Log", "")
    hit = None
    for ln in log.splitlines():
        m = TAKEOVER.match(ln.strip())
        if m and (m.group(2) or m.group(3)) == prev:
            hit = datetime.strptime(m.group(1), "%Y-%m-%d %H:%M")
    return hit


def _card_status(root: Path, ref: str) -> str:
    try:
        p = Path(ref) if ref and Path(ref).is_file() else C.find_card(root, Path(ref).name.split("_")[0])
        return C.read_card(p)["head"].get("status", "")
    except (OSError, C.CardError, ValueError):
        return ""


def pick(root: Path, sessions_dir: Path, start: datetime, end: datetime, roles: list,
         projects: Path | None) -> list[dict]:
    """All sessions with a role in `roles`, last prompt inside [start, end), card review/done; biggest ctx_sum first."""
    found = []
    for mp in sorted(sessions_dir.glob("*.json")):
        if mp.name.endswith(".status.json"):
            continue
        try:
            m = json.loads(mp.read_text(encoding="utf-8"))
            t = datetime.fromisoformat(m.get("last_prompt_at") or "")
        except (OSError, ValueError):
            continue
        if m.get("role") not in roles or not (start <= t < end):
            continue
        if _card_status(root, m.get("card", "")) not in DONE_STATUSES:
            continue
        tp = US.find_transcript(m.get("session_id", ""), projects)
        if tp is None:
            continue
        s = US.summarize(tp)
        found.append({"session": m.get("session") or mp.stem, "path": tp, "stats": s})
    found.sort(key=lambda x: x["stats"]["ctx_sum"], reverse=True)
    return found


def estimate(system: str, text: str, max_tokens: int, model: dict) -> float:
    """F020 (L####): CJK-aware upper estimate (clean_review.est_in), not 1 token per char."""
    import clean_review as CR  # lazy: clean_review imports this module lazily too
    return AA.cost(CR.est_in(system) + CR.est_in(text), max_tokens, model["price_in"], model["price_out"],
                   BATCH_FACTOR)


def _safe(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "_", name)


def allot(found: list[dict], cap: float, max_parts: int) -> tuple[list, list]:
    """Card L#### D8: walk biggest ctx_sum first. A session whose parts all fit is sent whole; otherwise only its
    highest-weight parts that still fit are sent; with none fitting it is dropped. Sets p['send'] (parts, in order)."""
    kept, dropped, total = [], [], 0.0
    for p in found:
        send = []
        for part in sorted(p["parts"], key=lambda x: (-x["w"], x["k"])):
            if len(send) < max_parts and total + sum(x["est"] for x in send) + part["est"] <= cap:
                send.append(part)
        if not send:
            dropped.append(p)
            continue
        p["send"] = sorted(send, key=lambda x: x["k"])
        total += sum(x["est"] for x in send)
        kept.append(p)
    return kept, dropped


def warn_dropped(limit: float, dropped: list[dict]) -> None:
    """Card L####: 1 WARN line for all dropped sessions (was 1 per session)."""
    if dropped:
        emit("WARN", f"超過上限 ${limit:.4f}，不送 {len(dropped)} 個：{'、'.join(p['session'] for p in dropped)}")


def submit(root: Path, card_path: Path, prev: str, cfg: dict, model: dict, system: str, extra: tuple,
           apply: bool, key_rel: str, version: str, sessions_rel: str, projects: Path | None, write_log,
           cap: float | None = None, full: dict | None = None, on_fail=None,
           since: datetime | None = None, until: datetime | None = None) -> int:
    """`cap`: what the term budget leaves for workers; it can only lower WORKER_MAX_USD.
    `full`: card L#### full-conversation mode (built by clean_review.run); None keeps the digest mode.
    `since`/`until`: card L#### backfill window; default last '接手：<prev> 上任' to now."""
    w = worker_cfg(cfg)
    limit = WORKER_MAX_USD if cap is None else max(0.0, min(WORKER_MAX_USD, cap))
    start = since or term_start(card_path, prev)
    if start is None:
        emit("SKIP", f"lead 卡 Log 找不到「接手：{prev} 上任」，不抽查 worker")
        return 0
    end = until or C.now()
    if since or until:
        emit("OK", f"任期窗 {start:%Y-%m-%d %H:%M} – {end:%Y-%m-%d %H:%M}")
    found = pick(root, root / sessions_rel, start, end, list(w["roles"]), projects)
    if not found:
        emit("SKIP", f"{prev} 任內沒有結案的 worker、reviewer 可抽查")
        return 0
    mt = int(w["max_tokens"])
    for p in found:
        if full:
            segs, info = full["build"](p["path"])
            n = len(segs)
            p["parts"] = []
            # Card L#### D3: Q7 checks the worker's own opening bundle; full text with part 1, size table with each.
            blocks = [full["bundle"](p["session"], True), full["bundle"](p["session"], False)] if "bundle" in full \
                else ["", ""]
            for k, seg in enumerate(segs, 1):
                sysk = full["base"] + "\n" + (full["final_rule"] if n == 1 else full["seg_rule"].format(k=k, n=n))
                block = blocks[0] if k == 1 else blocks[1]
                text = full["head"].format(prev=p["session"], k=k, n=n) + "\n" + seg + ("\n\n" + block if block else "")
                p["parts"].append({"k": k, "system": sysk, "text": text, "w": full["weight"](seg),
                                   "est": estimate(sysk, text, mt, model)})
        else:
            text, info = TD.build(p["path"], int(w["input_max_chars"]), p["stats"], extra)
            p["parts"] = [{"k": 1, "system": system, "text": text, "w": 0,
                           "est": estimate(system, text, mt, model)}]
        p["chars"] = info["chars"]
    picks, dropped = allot(found, limit, int(full["max_segments"]) if full else 1)
    warn_dropped(limit, dropped)
    if not picks:
        emit("STOP", f"沒有任何 session 放得進上限 ${limit:.4f}，不送")
        return 1
    reqs, est, by_id, partial = [], 0.0, {}, {}
    for p in picks:
        n, e = len(p["parts"]), sum(x["est"] for x in p["send"])
        est += e
        for part in p["send"]:
            params = {"model": model["model_id"], "max_tokens": mt, "system": part["system"],
                      "messages": [{"role": "user", "content": part["text"]}]}
            if cfg.get("effort"):
                params["output_config"] = {"effort": cfg["effort"]}
            cid = f"{_safe(p['session'])}__s{part['k']}" if full else _safe(p["session"])
            by_id[cid] = [p["session"], part["k"], n]
            reqs.append({"custom_id": cid, "params": params})
        note = ""
        if len(p["send"]) < n:
            partial[p["session"]] = f"{len(p['send'])}/{n}"
            note = f"；只送重點段 {len(p['send'])}/{n}（第 {'、'.join(str(x['k']) for x in p['send'])} 段）"
        emit("OK", f"抽查 {p['session']}：上下文總和 {p['stats']['ctx_sum']:,}；輸入 {p['chars']:,} 字；"
                   f"估計上限 ${e:.4f}（批次半價）{note}")
    if not apply:
        emit("SKIP", "乾跑：抽查不送；帶 --apply 才送")
        return 0
    if not (cfg.get("enabled") and w.get("enabled")):
        emit("SKIP", "設定 common.session.clean_review 的 workers.enabled 未啟用：抽查只乾跑")
        return 0
    key_path = root / key_rel
    if not key_path.is_file():
        emit("WARN", f"金鑰檔不在：{key_rel}，抽查不送")
        _fail(on_fail, card_path, f"抽查 {prev} 任內", f"金鑰檔不在 {key_rel}")
        return 1
    # Card L####: the cross-tool monthly cap; the reserve stays at the worst case until the batch is fetched.
    ok, rid, msg = SL.reserve(root, TOOL, est, SL.month_cap(root), f"{prev} workers")
    if not ok:
        emit("STOP", msg)
        _fail(on_fail, card_path, f"抽查 {prev} 任內", msg)
        return 1
    emit("OK", f"花費帳：{msg}")
    key = AA.read_key(key_path)
    try:
        r = AA.request("POST", f"{API_BASE}/messages/batches", key, version, {"requests": reqs}, 120, auth="bearer")
    except AA.ApiError as e:
        write_log(root, ["worker-submit", prev, model["model_id"], 0, 0, "0.000000", "fail", ""])
        emit("WARN", f"抽查批次送出失敗：{e}")
        _fail(on_fail, card_path, f"抽查 {prev} 任內", f"批次送出失敗 {C.one_line(str(e))[:FAIL_CHARS]}")
        return 2
    finally:
        key = ""
    bid = r.get("id", "")
    rel = f"{BATCH_REL}/{_safe(prev)}.json"
    pending = {"batch_id": bid, "prev": prev, "card": str(card_path), "sessions": [p["session"] for p in picks],
               "custom_ids": [q["custom_id"] for q in reqs], "submitted_at": C.stamp(), "model_id": model["model_id"],
               "price_in": model["price_in"], "price_out": model["price_out"], "est_usd": round(est, 6),
               "dropped": [p["session"] for p in dropped], "by_id": by_id, "partial": partial, "ledger_id": rid}
    try:
        out = root / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(pending, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        line = f"{C.stamp()} 抽查送出：{prev} 任內 {'、'.join(pending['sessions'])}；批次 {bid}；估計上限 ${est:.4f}" + (
            f"；超過上限未送：{'、'.join(pending['dropped'])}" if pending["dropped"] else "") + (
            "；只送重點段：" + "、".join(f"{k} {v}" for k, v in partial.items()) if partial else "")
        C.edit_card(card_path, lambda ct: ct.append("Log", line), True)
    except (OSError, C.CardError) as e:
        emit("WARN", f"抽查批次已送（{bid}），但待取檔或卡寫不進：{e}")
        return 2
    write_log(root, ["worker-submit", prev, model["model_id"], 0, 0, f"{est:.6f}", "ok", rel])
    emit("OK", f"抽查批次已送：{bid}；下次 takeover 或 --fetch-workers 取回")
    return 0


def _text(msg: dict) -> str:
    return "".join(b.get("text", "") for b in msg.get("content") or [] if b.get("type") == "text").strip()


def fetch(root: Path, card_path: Path, apply: bool, key_rel: str, version: str, write_log,
          on_fail=None, carry=None) -> int:
    """Collect every pending batch file. Never sends a new batch.
    `carry`: called with {session: review text} of each collected batch (card L#### D11)."""
    bdir = root / BATCH_REL
    files = sorted(p for p in bdir.glob("*.json")) if bdir.is_dir() else []
    files = [p for p in files if not json.loads(p.read_text(encoding="utf-8")).get("fetched_at")]
    if not files:
        return 0
    if not apply:
        emit("SKIP", f"乾跑：待取的抽查批次 {len(files)} 個，帶 --apply 才取")
        return 0
    key_path = root / key_rel
    if not key_path.is_file():
        emit("WARN", f"金鑰檔不在：{key_rel}，抽查結果不取")
        _fail(on_fail, card_path, "抽查結果", f"金鑰檔不在 {key_rel}")
        return 1
    key = AA.read_key(key_path)
    rc = 0
    try:
        for bp in files:
            rc = max(rc, _fetch_one(root, card_path, bp, key, version, write_log, on_fail, carry))
    finally:
        key = ""
    return rc


def _fetch_one(root: Path, card_path: Path, bp: Path, key: str, version: str, write_log,
               on_fail=None, carry=None) -> int:
    pend = json.loads(bp.read_text(encoding="utf-8"))
    bid = pend.get("batch_id", "")
    try:
        b = AA.request("GET", f"{API_BASE}/messages/batches/{bid}", key, version, None, 120, auth="bearer")
        if b.get("processing_status") != "ended" or not b.get("results_url"):
            age = C.now() - datetime.strptime(pend["submitted_at"], "%Y-%m-%d %H:%M")
            if age > timedelta(hours=EXPIRE_HOURS):
                pend["fetched_at"] = C.stamp()
                pend["result"] = "expired"
                bp.write_text(json.dumps(pend, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
                emit("WARN", f"抽查批次 {bid} 超過 {EXPIRE_HOURS} 小時仍未完成，放棄")
                return 0
            emit("OK", f"抽查批次 {bid} 狀態 {b.get('processing_status')}，下次再取")
            return 0
        url = b["results_url"]
        if not url.startswith(API_BASE + "/"):
            emit("WARN", f"抽查批次 {bid} 的 results_url 不在 {API_BASE}，不取")
            _fail(on_fail, card_path, f"抽查批次 {bid}", "results_url 不在 API 網域，不取")
            return 1
        raw = AA.request_raw("GET", url, key, version, None, 120, auth="bearer")
    except AA.ApiError as e:
        emit("WARN", f"抽查結果取不回：{e}")
        _fail(on_fail, card_path, f"抽查批次 {bid}", f"結果取不回 {C.one_line(str(e))[:FAIL_CHARS]}")
        return 2
    # Older pending files have no by_id: 1 request per session, custom_ids in the order of sessions.
    by_id = pend.get("by_id") or {c: [s, 1, 1] for c, s in zip(pend.get("custom_ids", []), pend.get("sessions", []))}
    ts, lines, spent, got = C.stamp(), [], 0.0, {}
    try:
        for ln in raw.decode("utf-8").splitlines():
            if not ln.strip():
                continue
            d = json.loads(ln)
            cid = d.get("custom_id", "")
            name, k, n = by_id.get(cid, [cid, 1, 1])
            g = got.setdefault(name, {"n": n, "parts": [], "bad": [], "tin": 0, "tout": 0, "cost": 0.0, "stop": []})
            res = d.get("result") or {}
            if res.get("type") != "succeeded":
                g["bad"].append(f"{k}（{res.get('type')}）")
                continue
            msg = res.get("message") or {}
            u = msg.get("usage") or {}
            tin, tout = int(u.get("input_tokens", 0)), int(u.get("output_tokens", 0))
            g["tin"], g["tout"] = g["tin"] + tin, g["tout"] + tout
            g["cost"] += AA.cost(tin, tout, pend["price_in"], pend["price_out"], BATCH_FACTOR)
            g["stop"].append(str(msg.get("stop_reason")))
            # Card L#### D1: a reply cut at max_tokens or without text is not a review; no carry, no resend.
            problem = "max_tokens" if msg.get("stop_reason") == "max_tokens" else ("" if _text(msg) else "空內文")
            if problem:
                g["bad"].append(f"{k}（{problem}）")
                continue
            g["parts"].append((k, _text(msg)))
        reviews = {}
        for name, g in got.items():
            spent += g["cost"]
            if not g["parts"]:
                lines.append(f"{ts} 抽查：{name} 未完成（{'、'.join(g['bad'])}）；花費 ${g['cost']:.4f}")
                emit("FAIL", f"抽查 {name} 沒拿到完整結果：{'、'.join(g['bad'])}；花費 ${g['cost']:.4f}")
                write_log(root, ["worker-fetch", name, pend.get("model_id"), g["tin"], g["tout"], f"{g['cost']:.6f}",
                                 "fail", ""])
                continue
            g["parts"].sort()
            review = g["parts"][0][1] if g["n"] == 1 else "\n\n".join(
                f"## 第 {k}/{g['n']} 段\n{t}" for k, t in g["parts"])
            reviews[name] = review
            part = (pend.get("partial") or {}).get(name)
            notes = (f"- 只送重點段 {part}\n" if part else "") + (
                f"- 未完成的段：{'、'.join(g['bad'])}\n" if g["bad"] else "")
            rel = f"{WORKER_OUT_REL}/{_safe(name)}.md"
            out = root / rel
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(f"# 乾淨審查抽查：{name}（{pend.get('prev')} 任內）\n\n- 時刻：{ts}\n- 批次：{bid}\n"
                           f"- token {g['tin']} 入、{g['tout']} 出；花費 ${g['cost']:.6f}（批次半價）；"
                           f"stop_reason {'、'.join(g['stop'])}\n{notes}\n"
                           f"{review}\n", encoding="utf-8", newline="\n")
            body = [C.one_line(x)[:200] for x in review.splitlines() if x.strip()][:LINES_PER_WORKER]
            lines.append(f"{ts} 抽查：{name}；花費 ${g['cost']:.4f}；全文 {rel}" + (
                f"；未完成的段 {'、'.join(g['bad'])}" if g["bad"] else ""))
            lines += [f"{ts} 抽查審查：{x}" for x in body]
            write_log(root, ["worker-fetch", name, pend.get("model_id"), g["tin"], g["tout"], f"{g['cost']:.6f}", "ok", rel])
        if carry and got:  # card L#### D3: an all-failed batch still overwrites the carry, so old items leave
            carry(reviews)

        def fn(ct: C.CardText):
            for x in lines:
                ct.append("Log", x)
        C.edit_card(card_path, fn, True)
        pend["fetched_at"] = ts
        pend["spent_usd"] = round(spent, 6)
        bp.write_text(json.dumps(pend, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    except (ValueError, OSError, C.CardError) as e:
        emit("WARN", f"抽查結果寫不進：{e}")
        return 2
    warn = SL.settle(root, pend.get("ledger_id", ""), spent)
    if warn:
        emit("WARN", warn)
    emit("OK", f"抽查批次 {bid} 取回：卡 Log {len(lines)} 行；花費 ${spent:.4f}")
    return 0
