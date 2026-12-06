"""Purpose: card must: count a lead card's ## Must list with the same rules as check.py must-list (card L####, report A3).
Usage: python card.py must [<lead card id>] --summary [--json]   (read-only; default card = the one open main lead card)
Exit codes: 0 summary printed (also when items are unfinished) | 2 FAIL (card not found, check.py cannot load)
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import card as C

PROBE_RE = re.compile(r"probe:\s*path\s+`?([^`｜；，。\s]+)`?")  # the only copy; stop_gate reads the "probes" field
SUMMARY_FMT = "必交 {n} 項中完成 {done}、blocked {blocked}、未做 {left}"


def add_parser(sub) -> None:
    s = sub.add_parser("must", help="lead 卡 Must 段：印「必交 N 項中完成 M、blocked K、未做 J」（唯讀，判法同 check.py must-list）")
    s.add_argument("id", nargs="?", help="lead 卡號或路徑（預設：唯一一張未結案的主 lead 卡）")
    s.add_argument("--summary", action="store_true", help="印總結首行與未完成項（預設也是這個）")
    s.add_argument("--json", action="store_true", help="改印 1 行 JSON（stop_gate 用）")


def _check(root: Path):
    flow = C._card_do("card_flow")
    chk = flow.load_check(root)
    return chk, chk.Ctx(root, chk.load_config())


def evaluate(root: Path, path: Path) -> dict:
    """Public API. {'card', 'n', 'done', 'blocked', 'left', 'summary', 'unfinished',
    'items': [{id, what, status, target, ok, why, probe}],
    'probes': paths named by `probe: path <p>` in State Waiting and in blocked Must items}."""
    chk, ctx = _check(root)
    cfg = ctx.cfg["must_list"]
    ratio = ctx.setting(cfg["target_ratio_setting"], cfg["target_ratio"])
    if not isinstance(ratio, (int, float)) or isinstance(ratio, bool) or not 0 < ratio <= 1:
        ratio = cfg["target_ratio"]
    row_re = re.compile(cfg["row"])
    cd = C.read_card(path)
    body = cd["sections"].get(cfg["section"], "")
    items = []
    for ln in re.sub(r"<!--.*?-->", "", body, flags=re.S).splitlines():
        s = ln.strip()
        if not s:
            continue
        m = row_re.match(s)
        if not m:
            items.append({"id": "?", "what": s[:40], "status": "", "target": "", "ok": False,
                          "why": "格式不對", "probe": ""})
            continue
        mid, _, what, _, target, status, ev = (x.strip() for x in m.groups())
        ok, why = False, status or "狀態空"
        if status == cfg["done"]:
            if not (chk.has_evidence(ctx, ev) or chk.must_path_hit(ctx, ev)):
                why = "done 但證據沒有指令、路徑或 commit hash"
            elif target and not chk.must_reached(ev, target, ratio):
                why = f"done 但證據未達 target {target} × {ratio}"
            else:
                ok, why = True, "done"
        elif status not in cfg["status"]:
            why = f"狀態 {status or '（空）'} 不合"
        pm = PROBE_RE.search(s)
        items.append({"id": mid, "what": what, "status": status, "target": target, "ok": ok, "why": why,
                      "probe": pm.group(1) if pm else ""})
    n = len(items)
    done = sum(1 for x in items if x["ok"])
    blocked = sum(1 for x in items if not x["ok"] and x["status"] == "blocked")
    res = {"card": C.rel_win(root, path), "n": n, "done": done, "blocked": blocked, "left": n - done - blocked,
           "summary": SUMMARY_FMT.format(n=n, done=done, blocked=blocked, left=n - done - blocked), "items": items}
    res["unfinished"] = unfinished_text(res)
    probes = PROBE_RE.findall(cd["state"].get("Waiting") or cd["state"].get("waiting") or "")
    probes += [x["probe"] for x in items if x["status"] == "blocked" and x["probe"]]
    res["probes"] = list(dict.fromkeys(probes))
    return res


def unfinished_text(res: dict) -> str:
    return "、".join(f"{x['id']} {x['what']}（{x['why']}{'；target ' + x['target'] if x['target'] else ''}）"
                    for x in res["items"] if not x["ok"])


def cmd_must(a, root: Path) -> int:
    path = C.find_card(root, a.id) if a.id else C._card_do("card_flow").lead_card(root, None)
    try:
        res = evaluate(root, path)
    except (ImportError, OSError, KeyError, AttributeError, SyntaxError) as e:
        raise C.CardError(f"Must 判定跑不起來：{type(e).__name__}: {e}") from e
    if a.json:
        print(json.dumps(res, ensure_ascii=False))
        return 0
    C.out("OK", f"{res['card']}：{res['summary']}")
    if res["unfinished"]:
        C.out("WARN", f"未完成：{res['unfinished']}")
    return 0
