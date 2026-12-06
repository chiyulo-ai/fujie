# 用途：查詢與檢查設定子表（10_rulebook/50_settings/**/*.json）；重產總表 index.md 的筆數；印角色摘要
# 用法：python settings.py get <id>｜value <id>｜table <子表>｜find <關鍵字>｜summary <角色>｜check｜index [--apply]  [--root <根>]
# 結束碼：0 OK 或 WARN｜1 FAIL（check 有錯、查無）｜2 STOP（參數錯、找不到根）
"""Settings registry reader and checker. Standard library only.

Importable API (for hooks and other tools; no second copy of any number):
    from settings import load_value, load_entry
    load_value("common.quota.five_hour_checkpoint")  # -> 90
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

TOOL = "settings"
SETTINGS_REL = Path("10_rulebook") / "50_settings"
INDEX_NAME = "index.md"
KINDS = {"value", "list", "map", "trigger", "unset"}
STATUSES = {"legacy", "planned", "applied", "declined", "retired"}
DISPOSITIONS = {"採用", "不採用", "改值", "adopt", "decline", "change value"}  # zh/en (card L####)
REQUIRED_KEYS = ("id", "name", "kind", "value", "status", "implements", "where", "source", "note")
NONEMPTY_KEYS = ("id", "name", "kind", "status", "source")
GROUP_ORDER = ("common", "agents", "machines", "tools", "legacy")
# Summary lines come out in this order (stable sort keeps file order inside a group).
SUMMARY_ORDER = ("common.models.", "common.session.", "common.quota.", "common.autonomy.", "common.records.")
INDEX_BEGIN = "<!-- index:begin -->"
INDEX_END = "<!-- index:end -->"
# Fallbacks used only when the registry itself lacks tools.settings.* (e.g. a broken checkout).
DEFAULTS = {
    "tools.settings.table_max_entries": 40,
    "tools.settings.summary_max_lines": 10,
    "tools.settings.index_max_lines": 60,
    "tools.settings.roles": ["lead", "sub-lead", "worker", "reviewer"],
    "tools.settings.rule_volumes": ["00_general", "10_collaboration", "20_engineering", "30_data", "40_domains"],
}
# settings-ref: setting ids cited in backticks inside rule files. <placeholder> segments match any one segment.
REF_TOKEN = re.compile(r"`([^`\s]+)`")
REF_ID = re.compile(r"^(?:common|claude-code|machines|tools)(?:\.(?:[a-z0-9_\-]+|<[^<>.]+>))+$")
FILE_SUFFIXES = (".md", ".py", ".json", ".ps1", ".sh", ".txt", ".html", ".mjs", ".js", ".css", ".bat", ".toml", ".yaml")


class SettingsError(Exception):
    """Raised for registry problems that stop a lookup (missing root, unknown id)."""


# ---------------------------------------------------------------- root and loading
def find_root(start: Path | None = None) -> Path:
    """Walk up from start (default: this file) to the folder holding both 10_rulebook and 20_shared."""
    here = (start or Path(__file__)).resolve()
    for d in [here, *here.parents]:
        if (d / "10_rulebook").is_dir() and (d / "20_shared").is_dir():
            return d
    raise SettingsError(f"從 {here} 往上找不到同時有 10_rulebook 與 20_shared 的夾")


def settings_dir(root: Path | None = None) -> Path:
    return (root or find_root()) / SETTINGS_REL


def table_files(root: Path | None = None) -> list[Path]:
    base = settings_dir(root)
    if not base.is_dir():
        return []
    files = []
    for p in base.rglob("*.json"):
        rel = p.relative_to(base)
        if any(part.startswith("_") for part in rel.parts):
            continue  # templates and private folders are not tables
        files.append(p)

    def order(p: Path):
        rel = p.relative_to(base)
        g = rel.parts[0]
        return (GROUP_ORDER.index(g) if g in GROUP_ORDER else len(GROUP_ORDER), rel.as_posix())

    return sorted(files, key=order)


def load_tables(root: Path | None = None) -> list[dict]:
    """Return tables as dicts with extra keys _path (relative posix) and _error (parse error or None)."""
    base = settings_dir(root)
    out = []
    for p in table_files(root):
        rel = p.relative_to(base).as_posix()
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("頂層不是物件")
            data["_path"], data["_error"] = rel, None
        except (ValueError, OSError) as ex:
            data = {"_path": rel, "_error": str(ex), "entries": []}
        out.append(data)
    return out


def all_entries(tables: list[dict]) -> list[tuple[dict, dict]]:
    pairs = []
    for t in tables:
        for e in t.get("entries") or []:
            if isinstance(e, dict):
                pairs.append((t, e))
    return pairs


def load_entry(setting_id: str, root: Path | None = None) -> dict:
    for _, e in all_entries(load_tables(root)):
        if e.get("id") == setting_id:
            return e
    raise SettingsError(f"查無 {setting_id}")


def load_value(setting_id: str, root: Path | None = None, default=SettingsError):
    """Return the value of one setting. Raises SettingsError when missing unless default is given."""
    try:
        return load_entry(setting_id, root)["value"]
    except SettingsError:
        if default is SettingsError:
            raise
        return default


def _cfg(entries_by_id: dict, key: str):
    e = entries_by_id.get(key)
    return e["value"] if e and "value" in e else DEFAULTS[key]


# ---------------------------------------------------------------- formatting
def fmt_value(v, role: str | None = None) -> str:
    if role and isinstance(v, dict):
        key = role.replace("-", "_")  # JSON keys are snake_case (sub-lead -> sub_lead)
        for k in (role, key, "other"):
            if k in v:
                v = v[k]
                break
    if v is None:
        return "（不設）"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, str):
        return v
    if isinstance(v, list):
        return "、".join(fmt_value(x) for x in v)
    if isinstance(v, dict):
        return "，".join(f"{k}={fmt_value(x)}" for k, x in v.items())
    return json.dumps(v, ensure_ascii=False)


def raw_value(v) -> str:
    """Machine form for `value`: strings bare, everything else JSON."""
    if isinstance(v, str):
        return v
    return json.dumps(v, ensure_ascii=False)


def short(s: str, n: int = 80) -> str:
    return s if len(s) <= n else s[: n - 1] + "…"


# ---------------------------------------------------------------- check
def check(root: Path | None = None) -> tuple[list[str], list[str], list[str]]:
    """Return (fails, warns, skips)."""
    root = root or find_root()
    tables = load_tables(root)
    fails: list[str] = []
    warns: list[str] = []
    skips: list[str] = []
    if not tables:
        fails.append(f"{SETTINGS_REL.as_posix()} 沒有子表")
        return fails, warns, skips

    by_id: dict[str, dict] = {}
    for t, e in all_entries(tables):
        i = e.get("id")
        if isinstance(i, str) and i:
            if i in by_id:
                fails.append(f"id 重複：{i}（{t['_path']}）")
            else:
                by_id[i] = e

    max_entries = _cfg(by_id, "tools.settings.table_max_entries")
    max_summary = _cfg(by_id, "tools.settings.summary_max_lines")
    roles_ok = set(_cfg(by_id, "tools.settings.roles"))
    role_count = {r: 0 for r in roles_ok}
    table_ids = set()

    for t in tables:
        path = t["_path"]
        if t["_error"]:
            fails.append(f"{path}：JSON 讀不了：{t['_error']}")
            continue
        for k in ("table", "title", "entries"):
            if k not in t:
                fails.append(f"{path}：缺 {k}")
        tid = t.get("table", "")
        if tid in table_ids:
            fails.append(f"{path}：子表 id 重複：{tid}")
        table_ids.add(tid)
        entries = t.get("entries")
        if not isinstance(entries, list):
            fails.append(f"{path}：entries 不是陣列")
            continue
        if len(entries) > max_entries:
            fails.append(f"{path}：{len(entries)} 筆，超過 {max_entries}，要拆")
        is_legacy = path.startswith("legacy/")
        for n, e in enumerate(entries, 1):
            where = f"{path} 第 {n} 筆"
            if not isinstance(e, dict):
                fails.append(f"{where}：不是物件")
                continue
            i = e.get("id") or where
            for k in REQUIRED_KEYS:
                if k not in e:
                    fails.append(f"{i}：缺欄位 {k}")
            for k in NONEMPTY_KEYS:
                if k in e and not e[k]:
                    fails.append(f"{i}：{k} 是空的")
            if isinstance(e.get("id"), str) and tid and not e["id"].startswith(tid + "."):
                fails.append(f"{i}：id 不以子表字首 {tid}. 開頭")
            if "kind" in e and e["kind"] not in KINDS:
                fails.append(f"{i}：kind 不在清單：{e['kind']}")
            if "status" in e and e["status"] not in STATUSES:
                fails.append(f"{i}：status 不在清單：{e['status']}")
            imp = e.get("implements")
            if imp and imp not in by_id:
                fails.append(f"{i}：implements 指不到：{imp}")
            w = e.get("where")
            if "where" in e and not isinstance(w, list):
                fails.append(f"{i}：where 不是陣列")
            elif isinstance(w, list):
                for x in w:
                    if not (isinstance(x, dict) and isinstance(x.get("at"), str) and isinstance(x.get("verify"), str)):
                        fails.append(f"{i}：where 每項要有 at 與 verify")
                        break
            if e.get("kind") == "unset" and e.get("value") is not None:
                warns.append(f"{i}：kind 是 unset 但 value 不是 null")
            for r in e.get("roles") or []:
                if r not in roles_ok:
                    fails.append(f"{i}：roles 不在清單：{r}")
                else:
                    role_count[r] += 1
            if is_legacy:
                if e.get("status") != "legacy":
                    fails.append(f"{i}：legacy 子表的 status 要是 legacy")
                if e.get("disposition") not in DISPOSITIONS:
                    fails.append(f"{i}：disposition 要是 採用、不採用、改值 之一")
            elif e.get("status") == "legacy":
                fails.append(f"{i}：正式子表不放 status legacy")
            adopted = e.get("adopted_as")
            for a in ([adopted] if isinstance(adopted, str) else adopted or []):
                if a not in by_id:
                    fails.append(f"{i}：adopted_as 指不到：{a}")

    for r, c in role_count.items():
        if c > max_summary:
            fails.append(f"角色 {r} 的摘要 {c} 筆，超過 {max_summary}")

    absent: dict[str, int] = {}
    for path, line, ref in settings_refs(root, by_id, table_ids):
        vendor = ref.split(".", 1)[0]
        # vendor tables are an optional layer (shared pack ships without them): 1 SKIP line per vendor, not fail
        if vendor not in ("common", "machines", "tools") and not (settings_dir(root) / "agents" / vendor).is_dir():
            absent[vendor] = absent.get(vendor, 0) + 1
        else:
            fails.append(f"settings-ref：{path}:{line} 引用的 {ref} 設定表查不到")
    for vendor, c in sorted(absent.items()):
        skips.append(f"settings-ref：廠商層 {vendor} 未裝，略過 {c} 處引用")

    idx = settings_dir(root) / INDEX_NAME
    if not idx.is_file():
        fails.append(f"缺 {INDEX_NAME}；跑 index --apply")
    else:
        text = idx.read_text(encoding="utf-8")
        max_lines = _cfg(by_id, "tools.settings.index_max_lines")
        lines = len(text.splitlines())
        if lines > max_lines:
            fails.append(f"{INDEX_NAME} {lines} 行，超過 {max_lines}")
        if render_index(text, tables) != text:
            fails.append(f"{INDEX_NAME} 的子表或筆數過期；跑 index --apply")
    return fails, warns, skips


def settings_refs(root: Path, by_id: dict, table_ids: set) -> list[tuple[str, int, str]]:
    """settings-ref: ids cited in rule volumes that the registry lacks. Returns (relative path, line, id)."""
    known = set(by_id) | set(table_ids)
    volumes = _cfg(by_id, "tools.settings.rule_volumes")
    missing = []
    for vol in volumes:
        d = root / "10_rulebook" / vol
        if not d.is_dir():
            continue
        for p in sorted(d.glob("*.md")):
            for n, text in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
                for tok in REF_TOKEN.findall(text):
                    if tok.endswith(FILE_SUFFIXES) or not REF_ID.match(tok):
                        continue
                    if "<" in tok:
                        pat = re.compile("^" + ".".join("[^.]+" if s.startswith("<") else re.escape(s)
                                                        for s in re.split(r"\.(?![^<]*>)", tok)) + "$")
                        ok = any(pat.match(k) for k in known)
                    else:
                        ok = tok in known
                    if not ok:
                        missing.append((p.relative_to(root).as_posix(), n, tok))
    return missing


# ---------------------------------------------------------------- index
INDEX_TEMPLATE = """---
type: Settings Index
title: 設定總表
status: draft
---
# 設定總表

只列子表。查單筆、單張、關鍵字：`python 20_shared/30_tools/cli/settings/settings.py get|table|find|value|summary`；格式與欄位：`20_shared/30_tools/cli/settings/README.md`。
筆數由 `settings.py index --apply` 產生，不手改。審核順序：common → claude-code → laptop → tools；舊設定的處置：`legacy/review.md`。

{begin}
{end}
"""


def index_rows(tables: list[dict]) -> list[str]:
    rows = ["| 子表 | 管什麼 | 筆數 | 上次審核日 |", "|---|---|---|---|"]
    for t in tables:
        if t.get("_error"):
            continue
        n = len(t.get("entries") or [])
        rows.append(f"| `{t.get('table', t['_path'])}` | {t.get('title', '')} | {n} | {t.get('reviewed', '未審')} |")
    return rows


def render_index(text: str, tables: list[dict]) -> str:
    if INDEX_BEGIN not in text or INDEX_END not in text:
        text = INDEX_TEMPLATE.format(begin=INDEX_BEGIN, end=INDEX_END)
    head, rest = text.split(INDEX_BEGIN, 1)
    _, tail = rest.split(INDEX_END, 1)
    body = "\n".join(index_rows(tables))
    return f"{head}{INDEX_BEGIN}\n{body}\n{INDEX_END}{tail}"


# ---------------------------------------------------------------- summary
def summary(role: str, root: Path | None = None) -> list[str]:
    tables = load_tables(root)
    by_id = {e.get("id"): e for _, e in all_entries(tables)}
    roles_ok = _cfg(by_id, "tools.settings.roles")
    if role not in roles_ok:
        raise SettingsError(f"角色只收 {'、'.join(roles_ok)}：{role}")
    cap = _cfg(by_id, "tools.settings.summary_max_lines")
    picked = [e for _, e in all_entries(tables) if role in (e.get("roles") or [])]
    picked.sort(key=lambda e: next((n for n, p in enumerate(SUMMARY_ORDER) if e["id"].startswith(p)), len(SUMMARY_ORDER)))
    return [f"{e['name']}：{fmt_value(e.get('value'), role)}" for e in picked[:cap]]


def resolve_table(name: str, tables: list[dict]) -> dict | None:
    key = name.replace("\\", "/").removesuffix(".json")
    for t in tables:
        if t.get("table") == name or t["_path"].removesuffix(".json") == key:
            return t
    return None


# ---------------------------------------------------------------- cli
def main(argv: list[str] | None = None) -> int:
    if sys.platform == "win32" and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="settings.py", description="設定子表查詢與檢查")
    ap.add_argument("--root", type=Path, help="根（預設：從本檔往上找同時有 10_rulebook 與 20_shared 的夾）")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, arg in (("get", "id"), ("value", "id"), ("table", "name"), ("find", "keyword"), ("summary", "role")):
        sub.add_parser(name).add_argument(arg)
    sub.add_parser("check")
    p = sub.add_parser("index")
    p.add_argument("--apply", action="store_true", help="寫入 index.md（預設乾跑）")
    try:
        args = ap.parse_args(argv)
    except SystemExit as ex:
        return 0 if ex.code == 0 else 2

    try:
        root = find_root(args.root) if args.root else find_root()
    except SettingsError as ex:
        print(f"[{TOOL}] STOP {ex}")
        return 2

    try:
        if args.cmd == "get":
            print(json.dumps(load_entry(args.id, root), ensure_ascii=False, indent=2))
            return 0
        if args.cmd == "value":
            print(raw_value(load_value(args.id, root)))
            return 0
        if args.cmd == "summary":
            print("\n".join(summary(args.role, root)))
            return 0
    except SettingsError as ex:
        print(f"[{TOOL}] FAIL {ex}")
        return 1

    tables = load_tables(root)
    if args.cmd == "table":
        t = resolve_table(args.name, tables)
        if not t:
            print(f"[{TOOL}] FAIL 查無子表 {args.name}")
            return 1
        print(f"{t.get('table')}｜{t.get('title', '')}｜{len(t.get('entries') or [])} 筆")
        for e in t.get("entries") or []:
            print(f"{e.get('id')}｜{e.get('name')}｜{short(fmt_value(e.get('value')))}｜{e.get('status')}")
        return 0
    if args.cmd == "find":
        kw = args.keyword.lower()
        hits = [e for _, e in all_entries(tables)
                if any(kw in str(e.get(k) or "").lower() for k in ("id", "name", "note"))]
        for e in hits:
            print(f"{e.get('id')}｜{e.get('name')}｜{short(fmt_value(e.get('value')))}")
        if not hits:
            print(f"[{TOOL}] WARN 查無：{args.keyword}")
        return 0
    if args.cmd == "check":
        fails, warns, skips = check(root)
        for s in skips:
            print(f"[{TOOL}] SKIP {s}")
        for w in warns:
            print(f"[{TOOL}] WARN {w}")
        for f in fails:
            print(f"[{TOOL}] FAIL {f}")
        n = sum(len(t.get("entries") or []) for t in tables)
        if fails:
            print(f"[{TOOL}] FAIL {len(fails)} 項；{len(tables)} 張子表、{n} 筆")
            return 1
        print(f"[{TOOL}] {'WARN' if warns else 'OK'} {len(tables)} 張子表、{n} 筆")
        return 0
    if args.cmd == "index":
        idx = settings_dir(root) / INDEX_NAME
        old = idx.read_text(encoding="utf-8") if idx.is_file() else ""
        new = render_index(old, tables)
        if new == old:
            print(f"[{TOOL}] OK {INDEX_NAME} 已是最新")
            return 0
        if not args.apply:
            print(f"[{TOOL}] WARN {INDEX_NAME} 要更新（乾跑；加 --apply 寫入）")
            return 0
        idx.parent.mkdir(parents=True, exist_ok=True)
        idx.write_text(new, encoding="utf-8", newline="\n")
        print(f"[{TOOL}] OK 已寫 {INDEX_NAME}（{len(tables)} 張子表）")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
