"""library 用途：參考資料庫（80_library 或專案的 reference）的來源清單產生、檢查與新增。
用法：python library.py {index [--apply] | check [--today YYYY-MM-DD] [--orphans] | add <代號> [--file 路徑 ...] [--access open] [--apply]} [--root 夾]
結束碼：0 沒有 FAIL｜1 有 FAIL，或參數錯、找不到根（未動檔）｜2 寫檔中途失敗
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

TOOL = "library"
HERE = Path(__file__).resolve().parent

ACCESS_VALUES = ["open", "personal-copy", "paid", "link-only"]
KIND_VALUES = ["spec", "standard", "whitepaper", "paper", "book", "article", "doc",
               "tool", "skill", "role", "dataset"]
STATUS_VALUES = ["draft", "stable", "deprecated"]
REQUIRED = ["type", "title", "description", "kind", "publisher", "resource", "retrieved",
            "license", "access", "status", "stale_after", "verified"]
NONE_WORDS = {"", "none", "null", "~"}
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
KEY_ORDER = ["type", "title", "description", "kind", "publisher", "version", "published",
             "resource", "retrieved", "license", "access", "files", "status", "superseded_by",
             "stale_after", "generated", "verified", "sources", "tags"]
INDEX_HEADER = "| 代號 | 名稱 | 種類 | 版本 | 授權 | 取用方式 | 狀態 | 下次檢查日 | 哪幾條規章引用 |"


# ---------- front matter: a small YAML subset (scalars, flow lists/maps, block lists) ----------

class FrontMatterError(ValueError):
    pass


def split_front_matter(text: str) -> tuple[str | None, str]:
    text = text.lstrip("﻿")
    if not text.startswith("---"):
        return None, text
    lines = text.splitlines(keepends=True)
    if lines[0].strip() != "---":
        return None, text
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            return "".join(lines[1:i]), "".join(lines[i + 1:])
    raise FrontMatterError("檔頭沒有結束的 ---")


def _strip_comment(s: str) -> str:
    quote, esc = None, False
    for i, ch in enumerate(s):
        if quote:
            if esc:
                esc = False
            elif ch == "\\" and quote == '"':
                esc = True
            elif ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch == "#" and (i == 0 or s[i - 1] in " \t"):
            return s[:i].rstrip()
    return s


def _split_top(s: str) -> list[str]:
    parts, depth, quote, buf, esc = [], 0, None, [], False
    for ch in s:
        if quote:
            buf.append(ch)
            if esc:
                esc = False
            elif ch == "\\" and quote == '"':
                esc = True
            elif ch == quote:
                quote = None
            continue
        if ch in "\"'":
            quote = ch
        elif ch in "[{":
            depth += 1
        elif ch in "]}":
            depth -= 1
        elif ch == "," and depth == 0:
            parts.append("".join(buf))
            buf = []
            continue
        buf.append(ch)
    if quote or depth:
        raise FrontMatterError(f"括號或引號沒有成對：{s}")
    if "".join(buf).strip():
        parts.append("".join(buf))
    return [p.strip() for p in parts]


def _split_key(s: str) -> tuple[str, str]:
    m = re.match(r"^([A-Za-z_][\w-]*)\s*:(?:\s+|$)(.*)$", s, re.S)
    if not m:
        raise FrontMatterError(f"不是 key: value：{s}")
    return m.group(1), m.group(2).strip()


def parse_value(s: str):
    s = s.strip()
    if s.startswith("[") and s.endswith("]"):
        return [parse_value(p) for p in _split_top(s[1:-1])]
    if s.startswith("{") and s.endswith("}"):
        out = {}
        for p in _split_top(s[1:-1]):
            k, v = _split_key(p)
            out[k] = parse_value(v)
        return out
    if len(s) >= 2 and s[0] == s[-1] == '"':
        return re.sub(r'\\(.)', r"\1", s[1:-1])
    if len(s) >= 2 and s[0] == s[-1] == "'":
        return s[1:-1].replace("''", "'")
    if s.lower() in NONE_WORDS:
        return None
    if s.lower() in ("true", "false"):
        return s.lower() == "true"
    if re.fullmatch(r"-?\d+", s):
        return int(s)
    return s


def parse_front_matter(fm: str) -> dict:
    data: dict = {}
    key = None
    for raw in fm.splitlines():
        line = _strip_comment(raw.rstrip())
        if not line.strip():
            continue
        if line[0] in " \t" or line.startswith("-"):
            item = line.strip()
            if key is None or not item.startswith("-"):
                raise FrontMatterError(f"無法解析：{raw}")
            if data[key] is None:
                data[key] = []
            if not isinstance(data[key], list):
                raise FrontMatterError(f"{key} 同時有值與清單")
            data[key].append(parse_value(item[1:].strip()))
            continue
        k, v = _split_key(line)
        if k in data:
            raise FrontMatterError(f"欄位重複：{k}")
        data[k] = parse_value(v) if v else None
        key = k
    return data


_PLAIN_RE = re.compile(r"^[^\s\"'\[\]{},#&*!|>%@`][^\[\]{},#\"]*$")


def dump_scalar(v) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    s = str(v)
    needs = (not _PLAIN_RE.match(s) or s != s.strip() or ": " in s or s.endswith(":")
             or s.lower() in NONE_WORDS | {"true", "false", "yes", "no", "on", "off"}
             or re.fullmatch(r"[-+]?\d+(\.\d+)*([eE][-+]?\d+)?", s))
    if needs:
        return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'
    return s


def dump_flow(v) -> str:
    if isinstance(v, dict):
        return "{" + ", ".join(f"{k}: {dump_flow(x)}" for k, x in v.items()) + "}"
    if isinstance(v, list):
        return "[" + ", ".join(dump_flow(x) for x in v) + "]"
    return dump_scalar(v)


def dump_front_matter(data: dict) -> str:
    keys = [k for k in KEY_ORDER if k in data] + [k for k in data if k not in KEY_ORDER]
    out = []
    for k in keys:
        v = data[k]
        if isinstance(v, list) and v and all(isinstance(x, dict) for x in v):
            out.append(f"{k}:")
            out.extend(f"  - {dump_flow(x)}" for x in v)
        else:
            out.append(f"{k}: {dump_flow(v)}")
    return "---\n" + "\n".join(out) + "\n---\n"


# ---------- layout ----------

def find_root(start: Path) -> Path | None:
    for p in [start, *start.parents]:
        if (p / "10_rulebook").is_dir() and (p / "20_shared").is_dir():
            return p
    return None


@dataclass
class Layout:
    library: Path      # 80_library or <project>/reference
    scan_root: Path    # where citing Markdown lives
    lib_name: str      # path segment used in links
    citing_label: str  # header word for the citation column

    @property
    def index_file(self) -> Path:
        return self.library / "index.md"


def resolve_layout(root_arg: str | None) -> Layout | None:
    if root_arg:
        p = Path(root_arg).resolve()
        if (p / "10_rulebook").is_dir() and (p / "20_shared").is_dir():
            return Layout(p / "10_rulebook" / "80_library", p / "10_rulebook", "80_library", "規章")
        if p.name == "80_library" and p.parent.name == "10_rulebook":
            return Layout(p, p.parent, "80_library", "規章")
        if not p.is_dir():
            return None
        return Layout(p / "reference", p, "reference", "專案檔")
    root = find_root(HERE)
    if root is None:
        return None
    return Layout(root / "10_rulebook" / "80_library", root / "10_rulebook", "80_library", "規章")


# ---------- cards ----------

@dataclass
class Card:
    id: str
    path: Path
    data: dict = field(default_factory=dict)
    body: str = ""
    error: str | None = None


def load_cards(lay: Layout) -> list[Card]:
    cards = []
    for sp in sorted((lay.library / "external").glob("*/source.md")):
        c = Card(sp.parent.name, sp)
        try:
            fm, body = split_front_matter(sp.read_text(encoding="utf-8"))
            if fm is None:
                raise FrontMatterError("沒有檔頭")
            c.data, c.body = parse_front_matter(fm), body
        except (FrontMatterError, UnicodeDecodeError) as e:
            c.error = str(e)
        cards.append(c)
    return cards


def sha256_of(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def is_verified(data: dict) -> bool:
    v = data.get("verified")
    if isinstance(v, dict):
        v = [v]
    return bool(isinstance(v, list) and any(isinstance(x, dict) and x.get("by") and x.get("at") for x in v))


def parse_date(v) -> dt.date | None:
    if v is None:
        return None
    try:
        return dt.date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


# ---------- citations ----------

LINK_RE = re.compile(r"\]\(\s*<?([^)\s>]+)")


def citing_files(lay: Layout) -> list[Path]:
    out = []
    for p in sorted(lay.scan_root.rglob("*.md")):
        try:
            p.relative_to(lay.library)
            continue
        except ValueError:
            pass
        rel = p.relative_to(lay.scan_root).as_posix()
        if any(part.startswith(".") for part in rel.split("/")):
            continue
        out.append(p)
    return out


def find_citations(lay: Layout) -> tuple[dict[str, list[str]], list[str]]:
    """Return {card id: [label, ...]} and broken-link messages."""
    target_re = re.compile(rf"(?:^|[\\/]){re.escape(lay.lib_name)}[\\/]+external[\\/]+([A-Za-z0-9._-]+)")
    cites: dict[str, list[str]] = {}
    broken: list[str] = []
    for p in citing_files(lay):
        try:
            text = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        rel = p.relative_to(lay.scan_root).with_suffix("").as_posix()
        clause = None
        in_fm = text.lstrip("﻿").startswith("---")
        for n, line in enumerate(text.splitlines()):
            if n > 0 and in_fm and line.strip() == "---":
                in_fm = False
                continue
            h = re.match(r"^###\s+([A-Za-z]{1,4}-\d+)\b", line)
            if h:
                clause = h.group(1)
            elif re.match(r"^#{1,2}\s", line):
                clause = None
            item = re.match(r"^\s*-\s+\*\*([A-Za-z]{1,4}-\d+)\*\*", line)
            here = item.group(1) if item else clause
            targets = LINK_RE.findall(line)
            if in_fm and "resource" in line:
                targets += re.findall(r"resource:\s*\"?([^\s,}\"]+)", line)
            for t in targets:
                m = target_re.search(t)
                if not m:
                    continue
                label = f"{rel}#{here}" if here else rel
                lst = cites.setdefault(m.group(1), [])
                if label not in lst:
                    lst.append(label)
                if "://" not in t and not t.startswith("/"):
                    dest = (p.parent / t.split("#", 1)[0]).resolve()
                    if not dest.exists():
                        broken.append(f"{p.relative_to(lay.scan_root).as_posix()} 第 {n + 1} 行：{t} 不存在")
    return cites, broken


# ---------- index ----------

def _cell(v) -> str:
    if v is None or v == "":
        return "—"
    return str(v).replace("|", "／").replace("\n", " ")


def render_index(lay: Layout, cards: list[Card], cites: dict[str, list[str]]) -> str:
    head = (f"---\ntype: Index\ntitle: 參考資料來源清單\n"
            f"description: {lay.lib_name} 的來源總表；由 library.py index --apply 產生\nstatus: draft\n---\n")
    lines = [head, "# 參考資料來源清單", "",
             "- 由 `library.py index --apply` 從各 `external/<代號>/source.md` 產生。不手改。",
             f"- 共 {len(cards)} 筆。狀態寫「未查證」的：網址或授權還沒有人核對。",
             f"- 最後一欄由程式從{lay.citing_label}裡指向 `{lay.lib_name}/external/<代號>` 的連結算出。", "",
             INDEX_HEADER.replace("哪幾條規章引用", f"哪幾條{lay.citing_label}引用"),
             "|---|---|---|---|---|---|---|---|---|"]
    for c in cards:
        d = c.data
        status = _cell(d.get("status")) if not c.error else "檔頭錯"
        if not c.error and not is_verified(d):
            status += "／未查證"
        refs = "、".join(cites.get(c.id, [])) or "—"
        lines.append("| " + " | ".join([
            f"[{c.id}](external/{c.id}/source.md)", _cell(d.get("title")), _cell(d.get("kind")),
            _cell(d.get("version")), _cell(d.get("license")), _cell(d.get("access")), status,
            _cell(d.get("stale_after")), refs]) + " |")
    return "\n".join(lines) + "\n"


def cmd_index(lay: Layout, apply: bool) -> int:
    if not lay.library.is_dir():
        print(f"[{TOOL}] STOP 找不到參考資料庫：{lay.library}")
        return 1
    cards = load_cards(lay)
    cites, _ = find_citations(lay)
    text = render_index(lay, cards, cites)
    old = lay.index_file.read_text(encoding="utf-8") if lay.index_file.is_file() else None
    if old == text:
        print(f"[{TOOL}] OK index.md 已是最新（{len(cards)} 筆）")
        return 0
    if not apply:
        print(f"[{TOOL}] OK 乾跑：index.md 會更新（{len(cards)} 筆）。加 --apply 寫入")
        return 0
    lay.index_file.write_text(text, encoding="utf-8", newline="\n")
    print(f"[{TOOL}] OK 已寫 {lay.index_file}（{len(cards)} 筆）")
    return 0


# ---------- check ----------

def git_ignored(path: Path) -> bool | None:
    try:
        r = subprocess.run(["git", "check-ignore", "-q", str(path)], cwd=path.parent,
                           capture_output=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode in (0, 1):
        return r.returncode == 0
    return None


def check_card(c: Card, today: dt.date) -> tuple[list[str], list[str]]:
    fails, warns = [], []
    if c.error:
        return [f"{c.id}：檔頭無法解析（{c.error}）"], []
    d = c.data
    if not ID_RE.match(c.id):
        fails.append(f"{c.id}：代號只能用小寫英數與連字號")
    missing = [k for k in REQUIRED if k not in d or (d[k] is None and k not in ("stale_after", "verified"))]
    if missing:
        fails.append(f"{c.id}：缺欄 {', '.join(missing)}")
    if d.get("type") not in (None, "Source"):
        fails.append(f"{c.id}：type 應為 Source")
    access = d.get("access")
    if access is not None and access not in ACCESS_VALUES:
        fails.append(f"{c.id}：access 值不認得：{access}")
    if d.get("status") is not None and d.get("status") not in STATUS_VALUES:
        fails.append(f"{c.id}：status 值不認得：{d.get('status')}")
    if d.get("kind") is not None and d.get("kind") not in KIND_VALUES:
        warns.append(f"{c.id}：kind 不在清單：{d.get('kind')}")
    files = d.get("files") or []
    if not isinstance(files, list):
        fails.append(f"{c.id}：files 應為清單")
        files = []
    if access in ("open", "personal-copy", "paid") and not files:
        fails.append(f"{c.id}：access={access} 但 files 沒有原檔")
    listed = set()
    for f in files:
        if not isinstance(f, dict) or not f.get("path"):
            fails.append(f"{c.id}：files 有 1 筆缺 path")
            continue
        rel = str(f["path"]).replace("\\", "/")
        listed.add(rel)
        fp = c.path.parent / rel
        git_flag = f.get("git", access == "open")
        for k in ("sha256", "bytes"):
            if f.get(k) in (None, ""):
                fails.append(f"{c.id}：{rel} 缺 {k}")
        if not fp.is_file():
            (fails if git_flag else warns).append(f"{c.id}：原檔不存在 {rel}")
            continue
        size = fp.stat().st_size
        if f.get("bytes") not in (None, "") and size != f.get("bytes"):
            fails.append(f"{c.id}：{rel} 大小不符（記 {f.get('bytes')}，實際 {size}）")
        if f.get("sha256") and sha256_of(fp) != str(f["sha256"]).lower():
            fails.append(f"{c.id}：{rel} sha256 不符")
        if git_flag is False and git_ignored(fp) is False:
            warns.append(f"{c.id}：{rel} 標 git: false，但沒有列入 .gitignore")
    for sub in ("original", "private"):
        base = c.path.parent / sub
        if base.is_dir():
            for fp in sorted(base.rglob("*")):
                rel = fp.relative_to(c.path.parent).as_posix()
                if fp.is_file() and rel not in listed and fp.name != ".gitkeep":
                    warns.append(f"{c.id}：{rel} 沒有登記在 files")
    if d.get("stale_after") is not None:
        sa = parse_date(d.get("stale_after"))
        if sa is None:
            warns.append(f"{c.id}：stale_after 看不懂：{d.get('stale_after')}")
        elif sa <= today:
            warns.append(f"{c.id}：已到檢查期（stale_after {sa.isoformat()}）")
    return fails, warns


def cmd_check(lay: Layout, today: dt.date, orphans: bool = False) -> int:
    if not lay.library.is_dir():
        print(f"[{TOOL}] STOP 找不到參考資料庫：{lay.library}")
        return 1
    cards = load_cards(lay)
    fails, warns = [], []
    for c in cards:
        f, w = check_card(c, today)
        fails += f
        warns += w
    cites, broken = find_citations(lay)
    warns += [f"斷連結：{b}" for b in broken]
    known = {c.id for c in cards}
    for cid, labels in sorted(cites.items()):
        if cid not in known:
            warns.append(f"引用了不存在的來源 {cid}：{'、'.join(labels)}")
    for c in cards if orphans else []:
        if c.id not in cites:
            warns.append(f"孤兒：{c.id} 沒有{lay.citing_label}引用（留著要寫理由，或移除）")
    current = render_index(lay, cards, cites)
    old = lay.index_file.read_text(encoding="utf-8") if lay.index_file.is_file() else None
    if old != current:
        warns.append("index.md 不是最新：跑 library.py index --apply")
    for m in fails:
        print(f"[{TOOL}] FAIL {m}")
    for m in warns:
        print(f"[{TOOL}] WARN {m}")
    status = "FAIL" if fails else ("WARN" if warns else "OK")
    print(f"[{TOOL}] {status} 來源卡 {len(cards)} 張；錯 {len(fails)} 項、提醒 {len(warns)} 項")
    return 1 if fails else 0


# ---------- add ----------

def add_months(d: dt.date, months: int) -> dt.date:
    y, m = divmod(d.month - 1 + months, 12)
    y, m = d.year + y, m + 1
    for day in (d.day, 30, 29, 28):
        try:
            return dt.date(y, m, day)
        except ValueError:
            continue
    return d


def default_stale(kind: str, today: dt.date) -> str | None:
    if kind in ("whitepaper", "paper", "book", "article"):
        return None
    return add_months(today, 12 if kind == "standard" else 6).isoformat()


def cmd_add(lay: Layout, a: argparse.Namespace, today: dt.date) -> int:
    if not ID_RE.match(a.id):
        print(f"[{TOOL}] STOP 代號只能用小寫英數與連字號：{a.id}")
        return 1
    if a.access not in ACCESS_VALUES or a.kind not in KIND_VALUES:
        print(f"[{TOOL}] STOP access 或 kind 不認得")
        return 1
    if a.file and a.access == "link-only":
        print(f"[{TOOL}] STOP link-only 不放原檔；有原檔請改 --access")
        return 1
    dest = lay.library / "external" / a.id
    card = dest / "source.md"
    if card.exists():
        print(f"[{TOOL}] FAIL 已有來源卡：{card}（改版請手改 files，再跑 check）")
        return 1
    sub = "original" if a.access == "open" else "private"
    files, copies = [], []
    for raw in a.file or []:
        src = Path(raw).resolve()
        if not src.is_file():
            print(f"[{TOOL}] STOP 找不到檔：{src}")
            return 1
        try:
            rel = src.relative_to(dest).as_posix()
        except ValueError:
            rel = f"{sub}/{src.name}"
            copies.append((src, dest / rel))
        files.append({"path": rel, "sha256": sha256_of(src), "bytes": src.stat().st_size,
                      "git": a.access == "open"})
    data = {
        "type": "Source", "title": a.title or a.id, "description": "TODO 是什麼；什麼時候讀",
        "kind": a.kind, "publisher": a.publisher or "TODO", "version": a.version,
        "published": None, "resource": a.resource or "TODO", "retrieved": today.isoformat(),
        "license": a.license or "unknown", "access": a.access,
    }
    if files:
        data["files"] = files
    data.update({"status": "draft", "stale_after": default_stale(a.kind, today),
                 "generated": {"by": "library.py", "at": today.isoformat()}, "verified": None,
                 "sources": [{"resource": a.resource or "TODO"}], "tags": []})
    text = dump_front_matter(data) + f"# {data['title']}\n\n## 用在哪\n- TODO\n"
    print(f"[{TOOL}] OK {'寫入' if a.apply else '乾跑'}：{card}")
    for s, t in copies:
        print(f"[{TOOL}] OK {'複製' if a.apply else '會複製'} {s} → {t}")
    if not a.apply:
        print(text, end="")
        print(f"[{TOOL}] OK 加 --apply 才寫入")
        return 0
    dest.mkdir(parents=True, exist_ok=True)
    for s, t in copies:
        t.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(s, t)
    card.write_text(text, encoding="utf-8", newline="\n")
    if a.access != "open":
        print(f"[{TOOL}] WARN access={a.access}：原檔放 private/，不進 git；確認 .gitignore 有 external/*/private/")
    print(f"[{TOOL}] OK 改完 TODO 欄，再跑 index --apply 與 check")
    return 0


# ---------- main ----------

def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--root", help="AI 根、80_library，或專案夾（用它的 reference\\）")
    common.add_argument("--today", help="測試用：當作今天的日期 YYYY-MM-DD")
    p = argparse.ArgumentParser(prog="library.py", description="參考資料庫工具", parents=[common])
    sp = p.add_subparsers(dest="cmd", required=True)
    pi = sp.add_parser("index", parents=[common], help="從 source.md 產生 index.md")
    pi.add_argument("--apply", action="store_true")
    pc = sp.add_parser("check", parents=[common], help="檢查來源卡、原檔雜湊、檢查期")
    pc.add_argument("--orphans", action="store_true", help="另列沒有任何引用的來源卡（WARN）")
    pa = sp.add_parser("add", parents=[common], help="建來源卡骨架（預設乾跑）")
    pa.add_argument("id")
    pa.add_argument("--file", action="append", help="原檔路徑，可重複")
    pa.add_argument("--access", default="open", help="open｜personal-copy｜paid｜link-only")
    pa.add_argument("--kind", default="spec")
    pa.add_argument("--title")
    pa.add_argument("--publisher")
    pa.add_argument("--version")
    pa.add_argument("--resource")
    pa.add_argument("--license")
    pa.add_argument("--apply", action="store_true")
    return p


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        a = build_parser().parse_args(argv)
    except SystemExit as e:
        return 0 if e.code == 0 else 1
    try:
        today = dt.date.fromisoformat(a.today) if a.today else dt.date.today()
    except ValueError:
        print(f"[{TOOL}] STOP --today 格式錯：{a.today}")
        return 1
    lay = resolve_layout(a.root)
    if lay is None:
        print(f"[{TOOL}] STOP 找不到根（--root {a.root}）")
        return 1
    if a.cmd == "index":
        return cmd_index(lay, a.apply)
    if a.cmd == "check":
        return cmd_check(lay, today, a.orphans)
    return cmd_add(lay, a, today)


if __name__ == "__main__":
    sys.exit(main())
