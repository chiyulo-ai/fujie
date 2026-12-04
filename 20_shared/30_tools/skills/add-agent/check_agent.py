# 用途：檢查新接的 AI 廠商是否照 add-agent skill 交齊：2 夾、佔位字、禁止清單對應、缺口表、冒煙測試、登記（唯讀）
# 用法：python check_agent.py <vendor> [--root <根>]｜python check_agent.py --list-deny [--root <根>]
# 結束碼：0 全 OK、冒煙全 PASS（可有其他 WARN）｜1 有 FAIL 或冒煙有未跑項（未跑只印 WARN）｜2 參數錯、找不到根、denylist.json 讀不了
"""Read-only checker for the add-agent skill. Standard library only."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

TOOL = "check_agent"
AGENTS_REL = "20_shared/10_agents"
SETTINGS_REL = "10_rulebook/50_settings/agents"
DENYLIST_REL = "10_rulebook/denylist.json"
AGENTS_README_REL = "20_shared/10_agents/README.md"
AGENT_FILES = ("README.md", "launch.md", "denylist-map.md", "gaps.md", "smoke-test.md", "notes.md")
SETTING_TABLES = ("limits", "launch", "permissions", "hooks", "handoff", "models")
PLACEHOLDER = re.compile(r"<家名?>|<vendor>|<區>|<名>")
VENDOR_ID = re.compile(r"^[a-z0-9][a-z0-9\-]*$")


def say(level: str, msg: str) -> None:
    print(f"[{TOOL}] {level} {msg}")


def find_root(start: Path) -> Path | None:
    for d in [start, *start.parents]:
        if (d / "10_rulebook").is_dir() and (d / "20_shared").is_dir():
            return d
    return None


def deny_ids(root: Path) -> list[tuple[str, str]]:
    """(id, name) of every denylist item, allow item and project exception."""
    data = json.loads((root / DENYLIST_REL).read_text(encoding="utf-8"))
    out = []
    for key in ("items", "allow", "project_exceptions"):
        for x in data.get(key) or []:
            if isinstance(x, dict) and x.get("id"):
                out.append((x["id"], x.get("name") or key))
    return out


def table_rows(text: str) -> list[list[str]]:
    """Markdown table body rows as cell lists; header and separator rows dropped."""
    rows, in_table = [], False
    for line in text.splitlines():
        s = line.strip()
        if not s.startswith("|"):
            in_table = False
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if not in_table:
            in_table = True  # header row
            continue
        if all(re.fullmatch(r":?-+:?", c) for c in cells if c):
            continue
        rows.append(cells)
    return rows


def check(root: Path, vendor: str) -> tuple[int, int]:
    fails = warns = 0

    def fail(m):
        nonlocal fails
        fails += 1
        say("FAIL", m)

    def warn(m):
        nonlocal warns
        warns += 1
        say("WARN", m)

    adir = root / AGENTS_REL / vendor
    sdir = root / SETTINGS_REL / vendor
    files = [adir / f for f in AGENT_FILES] + [sdir / f"{t}.json" for t in SETTING_TABLES]

    # step 1: folders and files
    missing = [p for p in files if not p.is_file()]
    for p in missing:
        fail(f"步驟 1 缺檔：{p.relative_to(root).as_posix()}")
    if not missing:
        say("OK", f"步驟 1 2 夾 {len(files)} 檔齊")

    # placeholders left from the templates
    hits = 0
    for p in files:
        if not p.is_file():
            continue
        for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if PLACEHOLDER.search(line):
                hits += 1
                fail(f"佔位字未換：{p.relative_to(root).as_posix()}:{n}：{line.strip()[:60]}")
    if not hits:
        say("OK", "佔位字 0")

    # step 2: settings tables named after the vendor
    bad = 0
    for t in SETTING_TABLES:
        p = sdir / f"{t}.json"
        if not p.is_file():
            continue
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except ValueError as e:
            bad += 1
            fail(f"步驟 2 JSON 讀不了：{p.relative_to(root).as_posix()}：{e}")
            continue
        if d.get("table") != f"{vendor}.{t}":
            bad += 1
            fail(f"步驟 2 {p.relative_to(root).as_posix()} 的 table 要是 {vendor}.{t}")
        if not d.get("entries"):
            bad += 1
            fail(f"步驟 2 {p.relative_to(root).as_posix()} 沒有 entries")
    if not bad:
        say("OK", "步驟 2 子表名與筆數；欄位另跑 settings.py check")

    # step 3: denylist map covers every id
    mp = adir / "denylist-map.md"
    if mp.is_file():
        rows = {r[0].strip("`"): r for r in table_rows(mp.read_text(encoding="utf-8")) if r}
        ids = deny_ids(root)
        gaps = 0
        for i, name in ids:
            r = rows.get(i)
            if r is None:
                gaps += 1
                fail(f"步驟 3 denylist-map 缺 {i}（{name[:30]}）")
            elif len(r) < 4 or not r[2] or not r[3]:
                gaps += 1
                fail(f"步驟 3 denylist-map 的 {i} 機制或實測欄空白")
        known = {i for i, _ in ids}
        for i in rows:
            if i not in known:
                warn(f"步驟 3 denylist-map 有 {i}，denylist.json 沒有；刪列或註明")
        if not gaps:
            say("OK", f"步驟 3 denylist-map 對到 {len(ids)} 項")

    # step 4: every gap has a substitute
    gp = adir / "gaps.md"
    if gp.is_file():
        empty = [r[0] for r in table_rows(gp.read_text(encoding="utf-8")) if len(r) < 3 or not r[-1]]
        for e in empty:
            fail(f"步驟 4 gaps 的 {e} 沒寫代替做法")
        if not empty:
            say("OK", "步驟 4 gaps 每列有代替做法")

    # step 7: PASS ok; FAIL is a failure; anything else (blank, 未跑) means not run yet
    pending = 0
    sp = adir / "smoke-test.md"
    if sp.is_file():
        rows = table_rows(sp.read_text(encoding="utf-8"))
        smoke_fail = 0
        for r in rows:
            if r[-1].startswith("FAIL"):
                smoke_fail += 1
                fail(f"步驟 7 冒煙測試 #{r[0]} {r[1] if len(r) > 1 else ''} 失敗：{r[-1]}")
            elif not r[-1].startswith("PASS"):
                pending += 1
        if pending:
            warn(f"步驟 7 冒煙測試 {pending} 項未跑（還沒接真廠商時屬預期；跑完前不算完成）")
        if rows and not pending and not smoke_fail:
            say("OK", f"步驟 7 冒煙測試 {len(rows)} 項 PASS")

    # step 8: registered in the agents README
    rp = root / AGENTS_README_REL
    text = rp.read_text(encoding="utf-8") if rp.is_file() else ""
    if re.search(rf"`{re.escape(vendor)}[\\/]`", text):
        say("OK", f"步驟 8 已登記於 {AGENTS_README_REL}")
    else:
        fail(f"步驟 8 {AGENTS_README_REL} 沒有 `{vendor}/` 這一列")

    level = "FAIL" if fails else ("WARN" if pending else "OK")
    tail = f"；冒煙未跑 {pending} 項，未完成" if pending and not fails else ""
    say(level, f"{vendor}：FAIL {fails}、WARN {warns}{tail}")
    return fails, pending


def main() -> int:
    ap = argparse.ArgumentParser(prog=TOOL, description="檢查新接的 AI 廠商（唯讀）")
    ap.add_argument("vendor", nargs="?", help="廠商 id，英文小寫，例 example-vendor")
    ap.add_argument("--root", help="根（預設：從本檔往上找同時有 10_rulebook 與 20_shared 的夾）")
    ap.add_argument("--list-deny", action="store_true", help="列 denylist.json 的 id 與名稱，填 denylist-map 用")
    a = ap.parse_args()
    if a.root:
        start = Path(a.root).resolve()
        say("OK", f"根：{start}")
    else:
        start = Path(__file__).resolve().parent
    root = find_root(start)
    if root is None:
        say("STOP", f"從 {start} 往上找不到同時有 10_rulebook 與 20_shared 的夾")
        return 2
    try:
        ids = deny_ids(root)
    except (OSError, ValueError) as e:
        say("STOP", f"{DENYLIST_REL} 讀不了：{e}")
        return 2
    if a.list_deny:
        for i, name in ids:
            print(f"| {i} | {name} | | |")
        return 0
    if not a.vendor or not VENDOR_ID.match(a.vendor) or a.vendor.startswith("_"):
        say("STOP", "要給廠商 id：英文小寫、數字、連字號")
        return 2
    fails, pending = check(root, a.vendor)
    return 1 if fails or pending else 0


if __name__ == "__main__":
    sys.exit(main())
