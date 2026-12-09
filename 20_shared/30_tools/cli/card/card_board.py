"""Purpose: card board — 大事表（GFM task list）× 卡狀態 → 進度表（md / html / json）；唯讀，只報落差不改檔。
Usage: python card.py board [<大事表.md>] [--format md|html|json] [--orphans] [--cards <卡夾>]  (default 20_shared/20_work/board.md)
Exit codes: 0 printed | 1 checklist not found (nothing written)
Checklist: `- [ ] <n> <事>｜<追蹤卡號> <owner>`; the tracked card is the card id after the last ｜, else any id in the text.
An id in the last segment followed (before the next id) by 後開 with no CJK char after it (`｜W0940 …後開`) is a condition (waits), never the tracked card.
"""
from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

import card as C

TASK_RE = re.compile(r"^\s*[-*]\s+\[([ xX])\]\s+(.*)$")
NUM_RE = re.compile(r"^(\d+)\s+")
CARD_RE = re.compile(r"(?<![A-Za-z0-9])([LMSWX]\d{4})(?![0-9])")
DONE = {"done", "cancel"}  # closed statuses (card.CLOSED)
ACTIVE = {"doing", "review", "blocked"}
SEP = "｜"
COND_MARK = "後開"  # `｜W0940 …後開`: the id is a precondition; bare 後 (後台、後端) is not
# 後開 followed by a CJK char is a plain word (之後開始做、後開會), not the condition mark (W1056)
COND_RE = re.compile(re.escape(COND_MARK) + r"(?![㐀-鿿])")
BOARD_REL = "20_shared/20_work/board.md"  # fixed checklist path, not configurable


def add_parser(sub) -> None:
    s = sub.add_parser("board", help="大事表 × 卡狀態 → 進度表（唯讀；報打勾與卡 status 的落差）")
    s.add_argument("checklist", nargs="?", help=f"大事表 .md（GFM task list；預設 {BOARD_REL}）")
    s.add_argument("--format", choices=["md", "html", "json"], default="md")
    s.add_argument("--orphans", action="store_true", help="另列 doing/review/blocked 但大事表沒提到的卡")
    s.add_argument("--cards", help="卡夾（預設 20_shared/20_work/cards；只讀第 1 層）")


def read_cards(cards_dir: Path) -> dict:
    """{id: {id, status, owner, title, now, path}} from front matter + State Now."""
    res = {}
    if not cards_dir.is_dir():
        return res
    for p in sorted(cards_dir.glob("*_*.md")):
        if p.name.startswith("_"):
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        fm = {}
        m = re.match(r"^---\r?\n(.*?)\r?\n---", text, re.S)
        if m:
            for ln in m.group(1).splitlines():
                k, sep, v = ln.partition(":")
                if sep:
                    fm[k.strip()] = v.strip()
        cid = fm.get("id") or p.name.split("_", 1)[0]
        nm = re.search(r"^- Now:[ \t]*(.*)$", text, re.M)
        res[cid] = {"id": cid, "status": fm.get("status", ""), "owner": fm.get("owner", ""),
                    "title": fm.get("title", ""), "now": (nm.group(1).strip() if nm else ""),
                    "path": p.as_posix()}
    return res


def split_refs(owner: str, body: str) -> tuple:
    """(tracked ids, condition ids). Owner-segment ids win; else body ids minus conditions."""
    track, waits = [], []
    ms = list(CARD_RE.finditer(owner))
    for k, m in enumerate(ms):
        tail = owner[m.end():ms[k + 1].start() if k + 1 < len(ms) else len(owner)]
        (waits if COND_RE.search(tail) else track).append(m.group(1))
    if not track:
        track = [r for r in CARD_RE.findall(body) if r not in waits]
    return list(dict.fromkeys(track)), list(dict.fromkeys(waits))


def parse_checklist(text: str) -> list:
    """[{section, checked, num, text, owner, refs, waits, line}]"""
    items, section = [], ""
    for i, ln in enumerate(text.splitlines(), 1):
        if ln.startswith("## "):
            section = ln[3:].strip()
            continue
        m = TASK_RE.match(ln)
        if not m:
            continue
        body = m.group(2).strip()
        nm = NUM_RE.match(body)
        num = nm.group(1) if nm else ""
        if nm:
            body = body[nm.end():]
        owner = body.rsplit(SEP, 1)[1].strip() if SEP in body else ""
        refs, waits = split_refs(owner, body)
        items.append({"section": section, "checked": m.group(1) != " ", "num": num, "text": body,
                      "owner": owner, "refs": refs, "waits": waits, "line": i})
    return items


def judge(item: dict, cards: dict) -> str:
    """Drift between checkbox and card status; '' = consistent."""
    found = [cards[r] for r in item["refs"] if r in cards]
    missing = [r for r in item["refs"] if r not in cards]
    flags = []
    if missing:
        flags.append("找不到卡 " + "、".join(missing))
    if not item["refs"]:
        flags.append("無卡號")
    if found:
        all_done = all(c["status"] in DONE for c in found)
        if item["checked"] and not all_done:
            flags.append("已打勾但卡未 done")
        if not item["checked"] and all_done:
            flags.append("卡已 done 未打勾")
        if any(c["status"] == "blocked" for c in found):
            flags.append("卡 blocked")
    return "；".join(flags)


def shown_path(path: Path, root: Path | None) -> str:
    """Repo-root relative posix path for titles (W0947 review nit); absolute when outside the root."""
    if root is not None:
        try:
            return path.resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            pass
    return path.as_posix()


def build(checklist: Path, cards_dir: Path, orphans: bool, root: Path | None = None) -> dict:
    cards = read_cards(cards_dir)
    items = parse_checklist(checklist.read_text(encoding="utf-8"))
    for it in items:
        it["cards"] = [{k: cards[r][k] for k in ("id", "status", "owner", "now")} for r in it["refs"] if r in cards]
        it["flag"] = judge(it, cards)
    sections: dict = {}
    for it in items:
        s = sections.setdefault(it["section"], [0, 0])
        s[0] += it["checked"]
        s[1] += 1
    res = {"checklist": shown_path(checklist, root), "done": sum(it["checked"] for it in items), "total": len(items),
           "sections": [{"section": k, "done": v[0], "total": v[1]} for k, v in sections.items()],
           "items": items, "orphans": []}
    if orphans:
        used = {r for it in items for r in it["refs"]}
        res["orphans"] = [{k: c[k] for k in ("id", "status", "owner", "title")}
                          for c in cards.values() if c["status"] in ACTIVE and c["id"] not in used]
    return res


def cell(s: str) -> str:
    return s.replace("|", "\\|").replace("\n", " ")


def to_md(res: dict) -> str:
    rows = [f"# 進度表：{res['checklist']}", "", f"完成 {res['done']}/{res['total']}", ""]
    rows += ["| 區 | 完成 |", "|---|---|"] + [f"| {cell(s['section'])} | {s['done']}/{s['total']} |"
                                             for s in res["sections"]]
    rows += ["", "| # | ☑ | 項目 | 卡 | 卡狀態 | 卡 Now | 落差 |", "|---|---|---|---|---|---|---|"]
    for it in res["items"]:
        cs = it["cards"]
        rows.append("| {} | {} | {} | {} | {} | {} | {} |".format(
            it["num"], "x" if it["checked"] else " ", cell(it["text"][:60]),
            "、".join(c["id"] for c in cs), "、".join(c["status"] for c in cs),
            cell("；".join(c["now"][:40] for c in cs)), cell(it["flag"])))
    if res["orphans"]:
        rows += ["", "## 進行中但不在大事表", "", "| 卡 | 狀態 | owner | title |", "|---|---|---|---|"]
        rows += [f"| {o['id']} | {o['status']} | {cell(o['owner'])} | {cell(o['title'])} |" for o in res["orphans"]]
    return "\n".join(rows) + "\n"


def to_html(res: dict) -> str:
    e = html.escape
    rows = "".join(
        "<tr class='{}'><td>{}</td><td>{}</td><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>".format(
            "warn" if it["flag"] else ("ok" if it["checked"] else ""), e(it["num"]), "☑" if it["checked"] else "☐",
            e(it["text"]), e("、".join(f"{c['id']} {c['status']}" for c in it["cards"])),
            e("；".join(c["now"] for c in it["cards"])), e(it["flag"]))
        for it in res["items"])
    orph = "".join(f"<tr><td>{e(o['id'])}</td><td>{e(o['status'])}</td><td>{e(o['owner'])}</td>"
                   f"<td>{e(o['title'])}</td></tr>" for o in res["orphans"])
    pct = round(100 * res["done"] / res["total"]) if res["total"] else 0
    return ("<!doctype html><meta charset='utf-8'><title>進度表</title><style>"
            "body{font-family:sans-serif;margin:1em}table{border-collapse:collapse}td,th{border:1px solid #ccc;"
            "padding:4px;vertical-align:top}.ok{color:#888}.warn{background:#fff3cd}progress{width:20em}</style>"
            f"<h1>進度表</h1><p>{e(res['checklist'])}：完成 {res['done']}/{res['total']} "
            f"<progress value='{res['done']}' max='{res['total'] or 1}'></progress> {pct}%</p>"
            "<table><tr><th>#</th><th>☑</th><th>項目</th><th>卡</th><th>卡 Now</th><th>落差</th></tr>"
            f"{rows}</table>"
            + (f"<h2>進行中但不在大事表</h2><table><tr><th>卡</th><th>狀態</th><th>owner</th><th>title</th></tr>"
               f"{orph}</table>" if orph else "") + "\n")


def cmd_board(a, root: Path) -> int:
    cl = Path(a.checklist) if a.checklist else root / BOARD_REL
    if not cl.is_absolute():
        cl = (Path.cwd() / cl).resolve()
    if not cl.is_file():
        raise C.CardError(f"找不到大事表 {cl}")
    cards = Path(a.cards) if a.cards else C.cards_dir(root)
    if not cards.is_absolute():
        cards = (Path.cwd() / cards).resolve()
    res = build(cl, cards, a.orphans, root)
    render = {"md": to_md, "html": to_html, "json": lambda r: json.dumps(r, ensure_ascii=False, indent=1) + "\n"}
    sys.stdout.write(render[a.format](res))
    return 0
