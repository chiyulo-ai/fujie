"""check
用途：AI 一致性檢查（目錄、命名、編碼、檔頭、規章、卡、角色、登記表、型號、舊路徑、文風、排程、git 追蹤範圍）。
用法：python check.py [--only <名>[,<名>]] [--precommit] [--strict] [--verbose] [--json] [--list] [--sync-registry [--apply]] [--save-baseline] [--paths <檔或夾>...] [--secrets <檔或夾或->...] [檔...]
結束碼：0 沒有 FAIL｜1 有 FAIL、--secrets 查到疑似機密，或拒絕未動檔（參數錯、找不到根、沒裝 gitleaks、路徑不在）｜2 中途失敗（gitleaks 執行錯）
"""
from __future__ import annotations

import argparse
import fnmatch
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import Callable

TOOL = "check"
HERE = Path(__file__).resolve().parent
CONFIG_FILE = HERE / "config.json"
ALLOW_STALE_FILE = HERE / "allow-old-path.txt"
DETAIL_CAP = 30
# -4: these print at most N details even when run alone (stale-paths output was 13.8% of lead<N>)
SHORT_CAP = {"stale-paths": 5}
MISSING = object()

OK, WARN, FAIL, SKIP = "OK", "WARN", "FAIL", "SKIP"


@dataclass
class Result:
    name: str
    status: str
    summary: str
    details: list[str] = field(default_factory=list)


# ---------- root, config, helpers ----------

def find_root(start: Path) -> Path | None:
    for p in [start, *start.parents]:
        if (p / "10_rulebook").is_dir() and (p / "20_shared").is_dir():
            return p
    return None


def load_config(path: Path = CONFIG_FILE) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def load_allow(path: Path = ALLOW_STALE_FILE) -> list[str]:
    if not path.is_file():
        return []
    return [ln.strip().replace("\\", "/") for ln in path.read_text(encoding="utf-8").splitlines()
            if ln.strip() and not ln.strip().startswith("#")]


def allowed(rel: str, pats: list[str]) -> bool:
    for p in pats:
        if p.endswith("/**"):
            if rel.startswith(p[:-2]) or fnmatch.fnmatchcase(rel, p[:-2] + "*"):
                return True
        elif fnmatch.fnmatchcase(rel, p):
            return True
    return False


def name_match(name: str, pats: list[str]) -> bool:
    low = name.lower()
    return any(fnmatch.fnmatchcase(low, p.lower()) for p in pats)


def path_match(rel: str, pats: list[str]) -> bool:
    """Pattern with '/' matches the whole relative path (prefix when it ends with '/' or '/*'); else the file name."""
    for p in pats:
        if "/" in p:
            q = p[:-1] if p.endswith("/*") else p
            if q.endswith("/") and rel.startswith(q):
                return True
            if fnmatch.fnmatchcase(rel, p):
                return True
        elif name_match(PurePosixPath(rel).name, [p]):
            return True
    return False


def under(rel: str, prefixes: list[str]) -> bool:
    return any(rel == p.rstrip("/") or rel.startswith(p) for p in prefixes)


BUNDLE_FILE = HERE.parent / "bundle" / "bundle.py"
_bundle_count: Callable[[str], int] | None = None


def count_words(s: str) -> int:
    """Rule length = bundle.py count (CJK char + English word; L####), so limits mean the same in zh and en."""
    global _bundle_count
    if _bundle_count is None:
        spec = importlib.util.spec_from_file_location("ai_bundle_count", BUNDLE_FILE)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _bundle_count = mod.count
    return _bundle_count(s)


def natural_key(s: str) -> list:
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", s)]


def unfenced(lines: list[str]) -> list[str]:
    """Drop fenced code blocks (examples)."""
    out, fence = [], False
    for ln in lines:
        if ln.lstrip().startswith("```"):
            fence = not fence
            continue
        if not fence:
            out.append(ln)
    return out


def numbered_unfenced(text: str) -> list[tuple[int, str]]:
    out, fence = [], False
    for i, ln in enumerate(text.splitlines(), 1):
        if ln.lstrip().startswith("```"):
            fence = not fence
            continue
        if not fence:
            out.append((i, ln))
    return out


INLINE_CODE = re.compile(r"`[^`\n]*`")


class Ctx:
    def __init__(self, root: Path, cfg: dict, files: list[str] | None = None):
        self.root = root
        self.cfg = cfg
        self.files = set(files) if files is not None else None
        self._versioned: list[str] | None = None
        self._settings_mod = None
        self._settings_cache: dict[str, object] = {}
        self._raw: dict[str, bytes | None] = {}
        self.no_git = False
        self.projects = False
        self.commit_msg: Path | None = None
        self.banned_paths: list[str] | None = None
        # --staged: file contents and sizes come from the index (git cat-file :<path>), never the work tree,
        # so the hook needs no stash of other sessions' unstaged edits
        self.staged = False
        self._size: dict[str, int | None] = {}
        self._index: list[str] | None = None
        self._index_set: set[str] = set()
        self._preloaded = False

    def git(self, *args: str) -> str | None:
        if not (self.root / ".git").exists():
            return None
        try:
            r = subprocess.run(["git", "-C", str(self.root), "-c", "core.quotepath=off", *args],
                               capture_output=True, timeout=60)
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return None
        if r.returncode != 0:
            return None
        return r.stdout.decode("utf-8", errors="replace")

    def versioned(self) -> list[str]:
        """Files git would commit: tracked + untracked-not-ignored (posix, relative)."""
        if self._versioned is None and self.staged:
            # what the commit will hold (index entries, gitlinks excluded) + untracked-not-ignored on disk:
            # the same view the stash-based pre-commit run used to see
            self._versioned = sorted(set(self.index_files()) | {
                f for f in (self.git("ls-files", "-z", "--others", "--exclude-standard") or "").split("\0")
                if f and (self.root / f).is_file()})
        if self._versioned is None:
            out = self.git("ls-files", "-z", "--cached", "--others", "--exclude-standard")
            if out is None:
                self.no_git = True
                self._versioned = walk_files(self.root, set(self.cfg.get("third_party_dir_names", [])) | {".git"})
            else:
                self._versioned = sorted({f for f in out.split("\0") if f and (self.root / f).is_file()})
        return self._versioned

    def scoped(self) -> list[str]:
        """File-scoped checks: only files given on the command line, else all versioned files."""
        vf = self.versioned()
        if self.files is None:
            return vf
        known = set(vf)
        return [f for f in vf if f in self.files] + sorted(
            f for f in self.files if f not in known and (self.root / f).is_file())

    def readable(self, rel: str) -> bool:
        pre = self.cfg.get("no_read_prefixes", [])
        if under(rel, pre):
            # the folder's own README is the tracked entry doc; everything else stays unread
            return any(rel == p + n for p in pre for n in self.cfg.get("no_read_allow_names", []))
        return not name_match(PurePosixPath(rel).name, self.cfg.get("no_read_names", []))

    def index_files(self) -> list[str]:
        """Index entries except gitlinks (posix, relative); [] when git is missing."""
        if self._index is None:
            out = self.git("ls-files", "-z", "-s") or ""
            self._index = []
            for ent in out.split("\0"):
                meta, _, path = ent.partition("\t")
                if path and not meta.startswith("160000"):
                    self._index.append(path)
            self._index_set = set(self._index)
        return self._index

    def staged_paths(self) -> list[str]:
        """Paths the next commit adds or changes (same filter as pre-commit's get_staged_files)."""
        out = self.git("diff", "--staged", "--name-only", "--no-ext-diff", "-z", "--diff-filter=ACMRTUXB") or ""
        return [f for f in out.split("\0") if f]

    def _cat(self, rels: list[str], content: bool) -> dict[str, tuple[int, bytes | None]]:
        """One git cat-file --batch(-check) call for :<path> objects: {rel: (size, bytes or None)}."""
        rels = [r for r in rels if "\n" not in r]
        if not rels:
            return {}
        try:
            r = subprocess.run(["git", "-C", str(self.root), "cat-file", "--batch" if content else "--batch-check"],
                               input="".join(f":{x}\n" for x in rels).encode("utf-8"), capture_output=True, timeout=120)
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return {}
        buf, pos, res = r.stdout, 0, {}
        for rel in rels:
            nl = buf.find(b"\n", pos)
            if nl < 0:
                break
            head = buf[pos:nl].split()
            pos = nl + 1
            if len(head) != 3 or head[1] != b"blob":
                continue  # "<name> missing" or not a blob
            size = int(head[2])
            data = None
            if content:
                data = buf[pos:pos + size]
                pos += size + 1
            res[rel] = (size, data)
        return res

    def _preload(self) -> None:
        """Fill the raw and size caches for all scoped index files in one call each."""
        if self._preloaded:
            return
        self._preloaded = True
        self.index_files()
        want = [f for f in self.scoped() if f in self._index_set]
        for rel, (size, _) in self._cat(want, False).items():
            self._size[rel] = size
        cap = self.cfg.get("max_text_bytes", 2_000_000)
        body = [f for f in want if self.readable(f) and (self._size.get(f) or 0) <= cap]
        got = self._cat(body, True)
        for rel in want:
            if self.readable(rel):
                self._raw.setdefault(rel, got[rel][1] if rel in got else None)

    def size(self, rel: str) -> int | None:
        """Byte size of what will be committed (index blob under --staged, else the work-tree file)."""
        if self.staged:
            self._preload()
            if rel not in self._size and rel in self._index_set:
                self._size[rel] = next((s for s, _ in self._cat([rel], False).values()), None)
            if rel in self._index_set:
                return self._size.get(rel)
        try:
            return (self.root / rel).stat().st_size
        except OSError:
            return None

    def head(self, rel: str, n: int = 8192) -> bytes | None:
        """First n bytes (index blob under --staged); None when unreadable."""
        if self.staged:
            self._preload()
            if rel in self._index_set:
                if not self.readable(rel):
                    return None
                data = self.raw(rel)
                if data is None:  # above max_text_bytes: raw skips it, the binary test still needs the head
                    data = next((d for _, d in self._cat([rel], True).values()), None)
                return None if data is None else data[:n]
        try:
            with (self.root / rel).open("rb") as fh:
                return fh.read(n)
        except OSError:
            return None

    def raw(self, rel: str) -> bytes | None:
        if rel in self._raw:
            return self._raw[rel]
        if self.staged:
            self._preload()
            if rel in self._raw:
                return self._raw[rel]
            if rel in self._index_set:
                data = None
                if self.readable(rel) and (self.size(rel) or 0) <= self.cfg.get("max_text_bytes", 2_000_000):
                    data = next((d for _, d in self._cat([rel], True).values()), None)
                self._raw[rel] = data
                return data
        data = None
        if self.readable(rel):
            p = self.root / rel
            try:
                if p.stat().st_size <= self.cfg.get("max_text_bytes", 2_000_000):
                    data = p.read_bytes()
            except OSError:
                data = None
        self._raw[rel] = data
        return data

    def text(self, rel: str) -> str | None:
        data = self.raw(rel)
        if data is None or b"\0" in data[:8192]:
            return None
        return data.decode("utf-8", errors="replace")

    def setting(self, sid: str | None, default=None):
        """Value from the settings tables via cli/settings load_value; default when absent."""
        if not sid:
            return default
        if sid not in self._settings_cache:
            val = MISSING
            mod = self.settings_module()
            if mod is not None:
                try:
                    val = mod.load_value(sid, root=self.root, default=MISSING)
                except Exception:
                    val = MISSING
            self._settings_cache[sid] = val
        val = self._settings_cache[sid]
        return default if val is MISSING else val

    def settings_module(self):
        if self._settings_mod is None:
            p = self.root / "20_shared/30_tools/cli/settings/settings.py"
            self._settings_mod = False
            if p.is_file():
                try:
                    spec = importlib.util.spec_from_file_location(f"ai_settings_{id(self)}", p)
                    mod = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(mod)
                    self._settings_mod = mod
                except Exception:
                    self._settings_mod = False
        return self._settings_mod or None

    def cfg_list(self, key: str) -> list[str]:
        val = self.setting(self.cfg.get(key + "_setting"))
        if isinstance(val, list) and all(isinstance(x, str) for x in val):
            return val
        return self.cfg[key]


def walk_files(root: Path, skip_names: set[str]) -> list[str]:
    res: list[str] = []
    stack = [root]
    while stack:
        d = stack.pop()
        try:
            entries = list(os.scandir(d))
        except OSError:
            continue
        for e in entries:
            if e.is_dir(follow_symlinks=False):
                if e.name not in skip_names:
                    stack.append(Path(e.path))
            elif e.is_file(follow_symlinks=False):
                res.append(Path(e.path).relative_to(root).as_posix())
    return sorted(res)


def third_party(ctx: Ctx, rel: str) -> bool:
    return bool(set(ctx.cfg["third_party_dir_names"]).intersection(rel.split("/")[:-1]))


# ---------- front matter and sections ----------

FM_LINE = re.compile(r"^([A-Za-z_][\w-]*)\s*:\s*(.*)$")


def parse_front_matter(text: str) -> dict[str, str] | None:
    """Minimal YAML front matter: top-level `key: value` lines. None when absent or unclosed."""
    lines = text.lstrip("﻿").splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    fm: dict[str, str] = {}
    for line in lines[1:]:
        if line.strip() == "---":
            return fm
        m = FM_LINE.match(line)
        if m:
            val = m.group(2)
            if not val.startswith(("'", '"')):
                val = re.sub(r"\s+#.*$", "", val)
            fm[m.group(1)] = val.strip().strip("'\"")
    return None


def body_after_front_matter(text: str) -> list[str]:
    lines = text.lstrip("﻿").splitlines()
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                return lines[i + 1:]
    return lines


def sections(lines: list[str], level: str = "## ") -> list[tuple[str, int, list[str]]]:
    """Split by headings of the given level: (title, start index, body lines). Ignores fenced code."""
    out: list[tuple[str, int, list[str]]] = []
    fence = False
    for i, line in enumerate(lines):
        if line.lstrip().startswith("```"):
            fence = not fence
        if not fence and line.startswith(level):
            out.append((line[len(level):].strip(), i, []))
        elif out:
            out[-1][2].append(line)
    return out


# ---------- registry of checks ----------

CHECKS: dict[str, Callable[[Ctx], Result]] = {}

HINT_MARK = "改法："
# One line per check, appended to a FAIL summary (also WARN turned FAIL by --strict) so an AI can fix it unaided.
FIX_HINTS: dict[str, str] = {
    "root-allowlist": "把列出的項移進對應的夾，或改設定 common.layout.root_allowlist（要 lead 同意）",
    "autoload-files": "列出的指示檔改名或移出（內容併進規章或角色檔），.claude/skills、.claude/agents 移到 20_shared",
    "filename-chars": "改名成只含 ASCII 英數字與 - _ .，再全倉找舊名改引用",
    "text-encoding": "用編輯工具或程式另存成 UTF-8 無 BOM，行尾照原檔",
    "md-frontmatter": "照細項補檔頭：type、title、status 填值，status 用值域內的值，deprecated 補 superseded_by",
    "md-body": "# 標題留 1 個、不跳級，清單符號改成 -",
    "path-sep": "倉內路徑的 \\ 改成 /",
    "git-forbidden-files": "git rm --cached <檔> 移出追蹤，樣式補進 .gitignore；大檔改放倉外",
    "rule-format": "照細項逐處改規章：檔頭、3 段標題、條號字首不重複、Brief／Core 字數條數、Reference 小標對到條號",
    "rule-xref": "細項列的條號或 <卷>/<份> 改成存在的，或先建該條",
    "settings-ref": "照細項把設定 id 改成設定表裡有的，或在設定表補該 id；再跑 settings.py check",
    "origins": "在 10_rulebook/origins/<卷>.md 第 1 表給每個條號補 1 列、刪重複列",
    "verified-stale": "審過列出的規章後更新審查標記",
    "enforcement-registry": "在 10_rulebook/enforcement.json 補登記，或把登記的實作與測試路徑改成存在的",
    "registry-consistency": "把 10_rulebook/denylist.json 該項 rules 改成跟 10_rulebook/enforcement.json 同名登記一樣（enforcement.json 是唯一來源）",
    "no-model-names": "具體型號改寫成等級名（strong、medium 等），型號只留在設定表",
    "banned-words": "照細項把禁用詞換成設定 common.reply.banned_words 外的說法，一次改完",
    "stale-paths": "舊路徑改成新路徑；真要保留的寫進 allow-old-path.txt",
    "role-file": "補檔頭 type、tier、rules 與 用在、不用在、做事步驟 3 段；tier 只用 4 個等級名",
    "role-registry": "在來源名冊給每個外來角色補 1 列，網址、commit、授權、狀態填值",
    "scratch-stale": "lead 用 safe-delete 清列出的卡號夾",
    "card-schema": "照細項改卡格式，改完跑 card.py lint <卡檔> 確認",
    "report-format": "Result 首行改成 `HH:mm <卡號> <done｜partial｜blocked｜failed｜unknown>: <結果>`，partial 寫「N 項中完成 M」；用 card.py do <卡號> --result-from <檔> --apply",
    "must-list": "使用者 Log 行標 M 號或〔無交辦〕，done 項補證據，有 target 的項做到 target × 比例",
    "scope-write": "Scope 外的檔撤回提交，或請 lead 用 card.py scope 加可寫路徑",
    "card-moves": "照 wf-02 轉換表改 status；收件與退回由派工的 lead 做",
    "test-deletions": "還原刪掉的斷言或測試；確定要刪，把原因寫進 Result 的 Deviations",
    "evidence": "Result 證據行補 commit hash、測試指令與通過數、或存在的交付路徑",
    "handoff": "owner 填接手者名，且不同於 previous",
    "decisions-append": "Decisions 舊行還原原文，修正寫成新的 1 行；搬舊行用 card.py trim",
    "reply-shape": "回覆首行用系統給的 HH:mm，行數壓到設定上限內",
    "launch-settings": "照細項在角色設定檔補不停頓那組鍵值（lead、sub-lead 另補開、關 session 的放行規則）",
    "schedule": "排程照設定 common.schedule.registered 增刪，或把新排程登記進該設定（要使用者同意）",
    "machine-rules": "在 50_machines/<機器>/rules.md 補用途、shell、路徑、電源、更新 5 個小節",
    "ar-dep-direction": "共用的程式抽成元件放 20_shared，專案去引用它，不反向",
    "co-header": "檔頭前 10 行補 用途、用法、結束碼 3 行",
    "co-no-abs-path": "改成從檔案位置往上找 repo 根再接相對路徑，路徑常數集中 1 處",
    "co-bat-ascii": ".bat、.cmd 只留 ASCII，非 ASCII 路徑在執行時算",
    "te-no-real-path": "測試自建暫存夾（tmp_path），路徑用參數傳入",
    "fe-no-external": "外部資源下載進倉內，改用相對路徑載入",
    "review-required": "card.py send-review <卡號> 開 reviewer，審過再 card.py accept",
    "fe-no-innerhtml":"改 textContent，或 createElement 再 append；固定 HTML 改用 <template> 複製",
    "be-loopback-only": "主機改成 127.0.0.1",
    "settings-planned-used": "確認已落實後把該設定 status 改 applied",
    "dl-pinned-deps": "每個依賴寫死版本：requirements 用 ==，package.json 去掉 ^ ~ * > < latest",
    "dl-commit-msg": "首行改成 <類型>:<範圍>-<改了什麼>，例 fix:check-W0950 FAIL 附改法",
    "denylist": "照細項改 10_rulebook/denylist.json 或各家權限設定讓兩邊一致，再跑 denylist.py check",
    "bundles": "照細項刪減該組合超字數的段落，再跑 bundle.py <組合> --check",
    "bundle-triggers": "該份規章加進 brief，或在 on_demand 寫觸發點（該檔或該卷資料夾）",
    "source-card": "照細項補來源卡必填欄、更新原檔雜湊或檢查期，再跑 library.py check",
    "library-index": "跑 library.py index --apply 重產 index.md",
    "recheck-due": "回查後改寫或刪掉到期的日期",
    "readme-drift": "同夾 README.md 補上用法、參數、結束碼的變動",
}
REGISTRY_HINT = "修好登記表：檔要在、是合法 JSON、頂層有 entries 陣列"
CRASH_HINT = "用 --only <名> -v 重跑看錯誤；修不了記進卡的 Open 報 lead"


def with_hint(r: Result) -> Result:
    """Append the check's fix line to a FAIL summary unless the summary already carries one."""
    if r.status != FAIL or HINT_MARK in r.summary:
        return r
    hint = FIX_HINTS.get(r.name)
    return Result(r.name, r.status, f"{r.summary}；{HINT_MARK}{hint}", r.details) if hint else r


def check(fn: Callable[[Ctx], Result]) -> Callable[[Ctx], Result]:
    """Register a check; its registry name is the function name with '_' -> '-'."""
    CHECKS[fn.__name__.replace("_", "-")] = fn
    return fn


def result(name: str, details: list[str], ok_msg: str, fail_msg: str, status: str = FAIL) -> Result:
    if details:
        return Result(name, status, fail_msg, details)
    return Result(name, OK, ok_msg)


def top_count(items: list[str]) -> str:
    c: dict[str, int] = {}
    for it in items:
        k = "/".join(it.split("/")[:2])
        c[k] = c.get(k, 0) + 1
    return "、".join(f"{k} {n}" for k, n in sorted(c.items(), key=lambda x: -x[1])[:4])


# ===== data volume =====

@check
def root_allowlist(ctx: Ctx) -> Result:
    """根目錄只有白名單內的夾與檔（設定 common.layout.root_allowlist）；--precommit 只看暫存區要提交的頂層項。"""
    allow = ctx.cfg_list("root_allowlist")
    # an untracked file in the root is not part of the commit; it must not block other sessions
    names = sorted({f.split("/")[0] for f in ctx.staged_paths()}) if ctx.staged else os.listdir(ctx.root)
    extra = sorted(n for n in names if n not in allow)
    return result("root-allowlist", [f"不在白名單：{n}" for n in extra], f"根目錄 {len(names)} 項都在白名單內",
                  f"根目錄有 {len(extra)} 項不在白名單：{'、'.join(extra)}")


@check
def autoload_files(ctx: Ctx) -> Result:
    """夾內沒有會自動載入的指示檔與 .claude/skills、.claude/agents（封存、垃圾夾、第三方套件除外）。"""
    names = ctx.cfg_list("autoload_files")
    dirs = ctx.cfg["autoload_dirs"]
    hits: set[str] = set()
    for rel in ctx.versioned():
        if under(rel, ctx.cfg["autoload_exempt_prefixes"]) or third_party(ctx, rel):
            continue
        if PurePosixPath(rel).name in names:
            hits.add(rel)
        for d in dirs:
            if rel.startswith(d + "/"):
                hits.add(d)
            elif f"/{d}/" in rel:
                hits.add(rel[: rel.index(f"/{d}/") + len(d) + 1])
    for d in dirs:
        if (ctx.root / d).is_dir():
            hits.add(d)
    return result("autoload-files", sorted(hits), "沒有自動載入檔",
                  f"{len(hits)} 處自動載入檔：{'、'.join(sorted(hits)[:5])}")


@check
def filename_chars(ctx: Ctx) -> Result:
    """檔名與夾名只用 ASCII 英數字與 - _ .（例外：設定 common.layout.naming_exempt_paths）；30_workspace 只列 WARN。"""
    pat = re.compile(ctx.cfg["naming_pattern"])
    exempt = ctx.cfg_list("naming_exempt_paths")
    warn_pre = ctx.cfg.get("naming_warn_prefixes", [])
    bad: list[str] = []
    soft: list[str] = []
    seen: set[str] = set()
    for rel in ctx.scoped():
        if under(rel, exempt) or third_party(ctx, rel):
            continue
        parts = rel.split("/")
        for i, part in enumerate(parts):
            sub = "/".join(parts[: i + 1])
            if sub in seen:
                break
            if not pat.match(part):
                seen.add(sub)
                (soft if under(sub, warn_pre) else bad).append(sub)
                break
    if bad:
        return Result("filename-chars", FAIL, f"{len(bad)} 個名稱不合規（{top_count(bad)}）"
                      + (f"；30_workspace 另 {len(soft)} 個只列提醒" if soft else ""), bad + soft)
    if soft:
        return Result("filename-chars", WARN, f"30_workspace {len(soft)} 個名稱不合規（{top_count(soft)}；只列提醒，不改名）", soft)
    return Result("filename-chars", OK, "檔名與夾名都合規")


@check
def text_encoding(ctx: Ctx) -> Result:
    """文字檔是 UTF-8 無 BOM。"""
    exts = set(ctx.cfg["text_exts"])
    bad: list[str] = []
    n = 0
    for rel in ctx.scoped():
        if PurePosixPath(rel).suffix.lower() not in exts or under(rel, ctx.cfg["text_exempt_prefixes"]) \
                or third_party(ctx, rel):
            continue
        data = ctx.raw(rel)
        if data is None:
            continue
        n += 1
        if data.startswith(b"\xef\xbb\xbf"):
            if rel not in ctx.cfg.get("text_bom_allow", []):
                bad.append(f"{rel}：有 BOM")
            continue
        try:
            data.decode("utf-8")
        except UnicodeDecodeError as e:
            bad.append(f"{rel}：不是 UTF-8（位元組 {e.start}）")
    return result("text-encoding", bad, f"{n} 個文字檔都是 UTF-8 無 BOM", f"{len(bad)}/{n} 個文字檔編碼不合規")


def md_scope(ctx: Ctx, rel: str, project_dirs: set[str] | None = None) -> bool:
    """System-written docs only (formats fm-02 Reference): rulebook, 20_shared entry docs, workspace entry docs."""
    cfg = ctx.cfg
    if not rel.endswith(".md") or under(rel, cfg["md_exempt_prefixes"]) or third_party(ctx, rel):
        return False
    if set(cfg["md_exempt_dir_names"]).intersection(rel.split("/")[:-1]):
        return False
    sc = cfg["md_scope"]
    name = PurePosixPath(rel).name
    parent = str(PurePosixPath(rel).parent)
    if under(rel, sc["full_prefixes"]):
        return True
    if rel.startswith(sc["shared_prefix"]):
        return name in sc["shared_names"] or under(rel, sc["shared_dirs"])
    if rel.startswith(sc["workspace_prefix"]):
        if name not in sc["workspace_names"]:
            return False
        if len(rel.split("/")) <= sc["workspace_zone_depth"]:
            return True
        return project_dirs is not None and parent in project_dirs
    return False


def project_dirs(ctx: Ctx) -> set[str]:
    """Workspace dirs that hold a definition.md or card.md (project roots)."""
    sc = ctx.cfg["md_scope"]
    marks = set(sc["project_markers"])
    return {str(PurePosixPath(r).parent) for r in ctx.versioned()
            if r.startswith(sc["workspace_prefix"]) and PurePosixPath(r).name in marks}


@check
def md_frontmatter(ctx: Ctx) -> Result:
    """系統自己寫的 .md（適用範圍見 formats fm-02 Reference）有可解析的檔頭；type、title、status 有值；status 在值域；deprecated 要有 superseded_by。"""
    cfg = ctx.cfg
    errs: list[str] = []
    pdirs = project_dirs(ctx)
    files = [r for r in ctx.scoped() if md_scope(ctx, r, pdirs)]
    for rel in files:
        fm = parse_front_matter(ctx.text(rel) or "")
        if fm is None:
            errs.append(f"{rel}：沒有檔頭")
            continue
        miss = [k for k in cfg["front_matter_required"] if not fm.get(k)]
        if miss:
            errs.append(f"{rel}：檔頭缺 {'、'.join(miss)}")
        st = fm.get("status")
        dom = status_domain(cfg, fm.get("type", ""))
        if st and dom and st not in dom:
            errs.append(f"{rel}：type {fm.get('type')} 的 status 值 {st} 不在 {'｜'.join(dom)}")
        if st == "deprecated" and not fm.get("superseded_by"):
            errs.append(f"{rel}：deprecated 缺 superseded_by")
    badf = sorted({e.split("：")[0] for e in errs})
    return result("md-frontmatter", errs, f"{len(files)} 份 Markdown 檔頭齊全",
                  f"{len(badf)}/{len(files)} 份檔頭有問題（{top_count(badf)}）")


def changed_md(ctx: Ctx) -> tuple[list[str], str]:
    """Files for WARN-only style checks: given files; else work tree vs HEAD + untracked; no git = all."""
    if ctx.files is not None:
        return [r for r in ctx.scoped() if r.endswith(".md")], "指定檔"
    diff = ctx.git("diff", "--name-only", "-z", "--diff-filter=ACMR", "HEAD")
    new = ctx.git("ls-files", "-z", "--others", "--exclude-standard")
    if diff is None or new is None:
        return [r for r in ctx.versioned() if r.endswith(".md")], "全部（沒有 git）"
    got = {f for f in (diff + new).split("\0") if f.endswith(".md") and (ctx.root / f).is_file()}
    return sorted(got), "相對 HEAD 有改動的檔"


HEADING = re.compile(r"^(#{1,6})\s")
BAD_BULLET = re.compile(r"^\s*([*+])\s+\S")
THEMATIC_BREAK = re.compile(r"^\s*([*+-])(\s*\1){2,}\s*$")


def numbered_body(text: str) -> list[tuple[int, str]]:
    """(line number, line) after front matter, fenced code dropped."""
    lines = text.lstrip("﻿").splitlines()
    skip = 0
    if lines and lines[0].strip() == "---":
        skip = next((i + 1 for i in range(1, len(lines)) if lines[i].strip() == "---"), 0)
    return [(n + skip, ln) for n, ln in numbered_unfenced("\n".join(lines[skip:]))]


@check
def md_body(ctx: Ctx) -> Result:
    """fm-16（只 WARN）：Markdown 內文 # 標題至多 1 個、不跳級、清單用 -；只看改動的檔（給檔時看給的檔）。"""
    files, how = changed_md(ctx)
    pdirs = project_dirs(ctx)
    files = [r for r in files if md_scope(ctx, r, pdirs)]
    warns: list[str] = []
    for rel in files:
        h1, prev = 0, 0
        for n, ln in numbered_body(ctx.text(rel) or ""):
            m = HEADING.match(ln)
            if m:
                lv = len(m.group(1))
                h1 += lv == 1
                if lv == 1 and h1 == 2:
                    warns.append(f"{rel}:{n} 第 2 個 # 標題")
                if (prev and lv > prev + 1) or (not prev and lv > 2):
                    warns.append(f"{rel}:{n} 標題跳級（{'#' * prev or '開頭'} → {'#' * lv}）")
                prev = lv
            elif BAD_BULLET.match(ln) and not THEMATIC_BREAK.match(ln):
                warns.append(f"{rel}:{n} 清單用 {BAD_BULLET.match(ln).group(1)}，應用 -")
    return result("md-body", warns, f"{how} {len(files)} 份 Markdown 內文骨架合 fm-16",
                  f"{how} {len(files)} 份中 {len({w.split(':')[0] for w in warns})} 份內文骨架不合 fm-16", WARN)


@check
def path_sep(ctx: Ctx) -> Result:
    """pl-16（只 WARN）：倉內路徑用 /，不用 \\；歷史檔（卡、審查）不看；只看改動的檔（給檔時看給的檔）。"""
    sc = ctx.cfg["path_sep"]
    files, how = changed_md(ctx)
    pdirs = project_dirs(ctx)
    files = [r for r in files if md_scope(ctx, r, pdirs) and not under(r, sc["skip_prefixes"])]
    pat = re.compile(r"(?<![\w.-])(?:" + "|".join(map(re.escape, sc["path_heads"])) + r")(?=[\\/])[^\s`'\"<>|]*\\")
    warns: list[str] = []
    for rel in files:
        for n, ln in numbered_body(ctx.text(rel) or ""):
            m = pat.search(ln)
            if m:
                warns.append(f"{rel}:{n} {m.group(0)}")
    return result("path-sep", warns, f"{how} {len(files)} 份倉內路徑都用 /",
                  f"{how} {len(files)} 份中 {len({w.split(':')[0] for w in warns})} 份倉內路徑用 \\", WARN)


def status_domain(cfg: dict, typ: str) -> list[str] | None:
    """Allowed status values for a front-matter type (formats fm-04); None = only non-empty required."""
    for row in cfg["status_by_type"]:
        if any(typ == t or (row.get("prefix") and typ.startswith(t)) for t in row["types"]):
            return row["values"]
    return None


@check
def git_forbidden_files(ctx: Ctx) -> Result:
    """機密、帳密夾等不進 git 的樣式（設定 common.git.untracked_patterns）與超過 common.git.max_file_mb 的檔不在 git 追蹤範圍內。"""
    cfg = ctx.cfg
    pats = ctx.cfg_list("untracked_patterns")
    mb = ctx.setting(cfg.get("max_file_mb_setting"))
    limit = int(float(mb) * 1_000_000) if isinstance(mb, (int, float)) else None
    fails: list[str] = []
    warns: list[str] = [] if limit else [f"讀不到設定 {cfg.get('max_file_mb_setting')}：沒查單檔大小"]
    files = ctx.scoped()
    for rel in files:
        if path_match(rel, pats) and not path_match(rel, cfg["untracked_allow"]):
            fails.append(f"{rel}：符合不進 git 的樣式")
            continue
        size = ctx.size(rel)
        if size is None:
            continue
        if limit and size > limit:
            fails.append(f"{rel}：{size:,} B，上限 {limit:,} B")
            continue
        if not ctx.readable(rel) or PurePosixPath(rel).suffix.lower() in cfg["binary_allow_exts"]:
            continue
        if path_match(rel, cfg.get("binary_allow_paths", [])):
            continue
        head = ctx.head(rel)
        if head is None:
            continue
        if b"\0" in head:
            warns.append(f"{rel}：二進位（{size:,} B）")
    if ctx.no_git:
        warns.insert(0, "沒有 git：改查全夾檔案")
    if fails:
        return Result("git-forbidden-files", FAIL, f"{len(fails)} 檔不該進 git", fails + warns)
    if warns:
        return Result("git-forbidden-files", WARN, f"{len(warns)} 檔二進位要確認", warns)
    return Result("git-forbidden-files", OK, f"{len(files)} 檔都可進 git")


# ===== rules =====

RULE_ITEM = re.compile(r"^- \*\*([a-z]{2})-(\d{2,3})\*\*\s*(.*)$")
MARKER_ANY = re.compile(r"〔[^〕]*〕")


def all_rule_files(ctx: Ctx, scoped: bool = True) -> list[tuple[str, str, str]]:
    """(rel, volume dir, stem) for Markdown files directly in the 5 volume dirs."""
    vols = ctx.cfg["rule_volumes"]
    out = []
    for rel in (ctx.scoped() if scoped else ctx.versioned()):
        parts = rel.split("/")
        if len(parts) == 3 and parts[0] == "10_rulebook" and parts[1] in vols and parts[2].endswith(".md") \
                and parts[2] != "README.md":
            out.append((rel, parts[1], parts[2][:-3]))
    return out


def core_ids(text: str) -> list[str]:
    by = {t: body for t, _, body in sections(body_after_front_matter(text))}
    return [f"{m.group(1)}-{m.group(2)}" for ln in by.get("Core", []) if (m := RULE_ITEM.match(ln))]


def check_rule_file(ctx: Ctx, rel: str, vol: str, stem: str) -> list[str]:
    cfg = ctx.cfg
    errs: list[str] = []
    spec = cfg["rule_volumes"][vol]
    prefix = spec["files"].get(stem)
    if prefix is None:
        errs.append(f"{rel}：份名 {stem} 不在 {vol} 的清單（{'、'.join(spec['files'])}）")
    text = ctx.text(rel) or ""
    fm = parse_front_matter(text)
    if fm is None:
        return errs + [f"{rel}：沒有檔頭"]
    for k in ("type", "title", "volume", "status", "verified"):
        if not fm.get(k):
            errs.append(f"{rel}：檔頭缺 {k}")
    if fm.get("type") and fm["type"] != "Rule":
        errs.append(f"{rel}：type 應為 Rule，現為 {fm['type']}")
    if fm.get("volume") and fm["volume"] != spec["volume"]:
        errs.append(f"{rel}：volume 應為 {spec['volume']}，現為 {fm['volume']}")
    if fm.get("status") and fm["status"] not in cfg["rule_status_values"]:
        errs.append(f"{rel}：status 值 {fm['status']} 不在 {'｜'.join(cfg['rule_status_values'])}")
    secs = sections(body_after_front_matter(text))
    titles = [t for t, _, _ in secs]
    if titles != ["Brief", "Core", "Reference"]:
        errs.append(f"{rel}：二級標題應為 Brief、Core、Reference 依序，現為 {'、'.join(titles) or '無'}")
    by = {t: body for t, _, body in secs}
    if "Brief" in by:
        n = count_words("\n".join(re.sub(r"^\s*[-*]\s+", "", ln) for ln in by["Brief"]))
        if n > cfg["brief_max_chars"]:
            errs.append(f"{rel}：Brief {n} 字，上限 {cfg['brief_max_chars']}")
        if n == 0:
            errs.append(f"{rel}：Brief 是空的")
    ids: list[str] = []
    if "Core" in by:
        chars = 0
        for ln in by["Core"]:
            if not ln.strip():
                continue
            m = RULE_ITEM.match(ln)
            if m:
                ids.append(f"{m.group(1)}-{m.group(2)}")
                if prefix and m.group(1) != prefix:
                    errs.append(f"{rel}：條號 {ids[-1]} 字首應為 {prefix}")
                chars += count_words(MARKER_ANY.sub("", m.group(3)))
            elif ln.startswith((" ", "\t")):
                chars += count_words(MARKER_ANY.sub("", ln))
            else:
                errs.append(f"{rel}：Core 有非條文行：{ln.strip()[:40]}")
        dup = sorted({i for i in ids if ids.count(i) > 1})
        if dup:
            errs.append(f"{rel}：條號重複 {'、'.join(dup)}")
        if not cfg["core_min_items"] <= len(ids) <= cfg["core_max_items"]:
            errs.append(f"{rel}：Core {len(ids)} 條，應 {cfg['core_min_items']}–{cfg['core_max_items']} 條")
        if chars > cfg["core_max_chars"]:
            errs.append(f"{rel}：Core {chars} 字，上限 {cfg['core_max_chars']}")
    if "Reference" in by:
        # headings that look like rule ids must match Core; other headings (設定、可加的程式檢查…) are allowed
        for ln in unfenced(by["Reference"]):
            if not ln.startswith("### "):
                continue
            for r in re.findall(r"(?<![\w-])([a-z]{2}-\d+)(?![\w-])", ln[4:]):
                if r not in ids:
                    errs.append(f"{rel}：Reference 的 {r} 在 Core 沒有")
    return errs


@check
def rule_format(ctx: Ctx) -> Result:
    """規章檔：檔頭、3 段標題、條號字首與不重複、Brief 與 Core 的字數與條數、Reference 小標對得到條號。"""
    files = all_rule_files(ctx)
    if not files:
        return Result("rule-format", OK if ctx.files is not None else WARN, "沒有規章檔可查")
    errs = [e for rel, vol, stem in files for e in check_rule_file(ctx, rel, vol, stem)]
    bad = len({e.split("：")[0] for e in errs})
    return result("rule-format", errs, f"{len(files)} 份規章格式正確", f"{bad}/{len(files)} 份有問題，共 {len(errs)} 處")


def rule_index(ctx: Ctx) -> tuple[dict[str, str], dict[str, str]]:
    """rule id -> rel; '<volume>/<stem>' -> rel."""
    ids: dict[str, str] = {}
    parts: dict[str, str] = {}
    for rel, vol, stem in all_rule_files(ctx, scoped=False):
        parts[f"{ctx.cfg['rule_volumes'][vol]['volume']}/{stem}"] = rel
        for i in core_ids(ctx.text(rel) or ""):
            ids.setdefault(i, rel)
    return ids, parts


@check
def rule_xref(ctx: Ctx) -> Result:
    """規章與卡裡出現的條號與 <卷>/<份> 都存在。"""
    cfg = ctx.cfg
    ids, parts = rule_index(ctx)
    prefixes = {p for v in cfg["rule_volumes"].values() for p in v["files"].values()}
    vols = "|".join(v["volume"] for v in cfg["rule_volumes"].values())
    id_re = re.compile(r"(?<![\w-])(" + "|".join(sorted(prefixes)) + r")-(\d{2,3})(?![\w-])")
    part_re = re.compile(r"(?<![\w/])(" + vols + r")/([a-z][a-z-]*)(?![\w/-])")
    old_re = re.compile(r"(?<![A-Za-z])(?:" + "|".join(re.escape(p) for p in cfg["old_id_prefixes"]) + r")\s?[a-z]{2}-\d")
    errs: list[str] = []
    for rel in ctx.scoped():
        if not rel.endswith(".md") or not under(rel, cfg["rule_xref_scan_prefixes"]) \
                or under(rel, cfg["rule_xref_skip_prefixes"]):
            continue
        text = ctx.text(rel) or ""
        fm = parse_front_matter(text) or {}
        if fm.get("type") == "Card" and fm.get("status") == "done":
            continue  # closed cards keep ids as they were
        for lineno, ln in numbered_unfenced(text):
            # a line that says 已撤, or cites an id as 舊/原 <id>, is history: its ids need not exist
            retired_line = any(w in ln for w in cfg["retired_words"]) or bool(old_re.search(ln))
            for m in id_re.finditer(ln):
                rid = f"{m.group(1)}-{m.group(2)}"
                if rid not in ids and not retired_line:
                    errs.append(f"{rel}:{lineno} 條號 {rid} 不存在")
            for m in part_re.finditer(ln):
                key = f"{m.group(1)}/{m.group(2)}"
                if key not in parts:
                    errs.append(f"{rel}:{lineno} {key} 不存在")
    return result("rule-xref", errs, f"條號 {len(ids)} 個、份 {len(parts)} 份，引用都對得上",
                  f"{len(errs)} 處引用不存在")


VENDOR_SKIP = "未裝，略過"
SETTING_REF = re.compile(r"(?:設定|[Ss]etting)\s*`([a-z][\w-]*(?:\.[\w-]+){2,})`")


@check
def settings_ref(ctx: Ctx) -> Result:
    """規章寫的「照設定 `<id>`」都查得到；並呼叫 settings.py check 驗子表。"""
    tool = run_tool(ctx, "settings-ref")
    if tool.status == SKIP:
        return tool
    errs: list[str] = []
    n = 0
    for rel, _, _ in all_rule_files(ctx):
        for lineno, ln in numbered_unfenced(ctx.text(rel) or ""):
            for m in SETTING_REF.finditer(ln):
                n += 1
                if ctx.setting(m.group(1), MISSING) is MISSING:
                    errs.append(f"{rel}:{lineno} 設定 {m.group(1)} 查不到")
    skipped = 0
    if tool.status == WARN:
        # settings.py marks refs into an uninstalled vendor layer as WARN; for this package alone that is expected
        rest = [d for d in tool.details if not d.endswith(tool.summary)]
        if rest and all(VENDOR_SKIP in d for d in rest):
            skipped = len(rest)
            tool = Result(tool.name, OK, tool.summary.replace(" WARN ", " OK ", 1))
    details = errs + ([f"settings.py：{tool.summary}"] + tool.details if tool.status != OK else [])
    if errs or tool.status == FAIL:
        return Result("settings-ref", FAIL, f"{len(errs)}/{n} 個設定引用查不到；settings.py {tool.status}", details)
    if tool.status == WARN:
        return Result("settings-ref", WARN, f"{n} 個設定引用都查得到；settings.py WARN", details)
    note = f"；{skipped} 筆在未裝的廠商層，略過" if skipped else ""
    return Result("settings-ref", OK, f"{n} 個設定引用都查得到；{tool.summary}{note}")


@check
def origins(ctx: Ctx) -> Result:
    """每個條號在 origins/<卷>.md 第 1 表恰有 1 列。"""
    cfg = ctx.cfg
    errs: list[str] = []
    warns: list[str] = []
    by_vol: dict[str, list[str]] = {}
    for rel, vol, _ in all_rule_files(ctx, scoped=False):
        by_vol.setdefault(cfg["rule_volumes"][vol]["volume"], []).extend(core_ids(ctx.text(rel) or ""))
    for vol, ids in sorted(by_vol.items()):
        orel = f"{cfg['origins_dir']}{vol}.md"
        text = ctx.text(orel)
        if text is None:
            errs.append(f"{orel}：不存在")
            continue
        rows: list[str] = []
        retired: set[str] = set()
        started = False
        for ln in unfenced(body_after_front_matter(text)):
            if ln.lstrip().startswith("|"):
                started = True
                cell = ln.strip().strip("|").split("|")[0].strip().strip("*` ")
                if re.fullmatch(r"[a-z]{2}-\d{2,3}", cell):
                    rows.append(cell)
                    if any(w in ln for w in cfg["retired_words"]):
                        retired.add(cell)
            elif started and ln.startswith("## "):
                break  # table 1 may be split into sub-tables under ### headings; stop at the next ## section
        for i in ids:
            c = rows.count(i)
            if c != 1:
                errs.append(f"{orel}：{i} 有 {c} 列")
        for i in sorted(set(rows) - set(ids) - retired, key=natural_key):
            warns.append(f"{orel}：{i} 在規章 Core 沒有")
    if errs:
        return Result("origins", FAIL, f"{len(errs)} 處出處不對", errs + warns)
    if warns:
        return Result("origins", WARN, f"{len(warns)} 列對不到條文", warns)
    return Result("origins", OK, f"{sum(map(len, by_vol.values()))} 條都有 1 列出處")


@check
def verified_stale(ctx: Ctx) -> Result:
    """列出未審與審後又改過的規章（只列不算錯）。"""
    unrev: list[str] = []
    stale: list[str] = []
    files = all_rule_files(ctx, scoped=False)
    dirty = set((ctx.git("status", "--porcelain", "--", "10_rulebook") or "").replace("\r", "").split("\n"))
    dirty_paths = {ln[3:].strip().strip('"') for ln in dirty if ln}
    for rel, _, _ in files:
        fm = parse_front_matter(ctx.text(rel) or "") or {}
        m = re.search(r"\bat:\s*([0-9]{4}-[0-9]{2}-[0-9]{2})", fm.get("verified", ""))
        if not m:
            unrev.append(f"{rel}：未審")
            continue
        last = (ctx.git("log", "-1", "--format=%cs", "--", rel) or "").strip()
        if rel in dirty_paths or (last and last > m.group(1)):
            stale.append(f"{rel}：審於 {m.group(1)}，之後改過（{last or '未提交'}）")
    return Result("verified-stale", OK, f"規章 {len(files)} 份：未審 {len(unrev)}、審後改過 {len(stale)}", stale + unrev)


MARKER = re.compile(r"〔\s*(guard|check)\s*(?:[:：]\s*([A-Za-z0-9_.\-]*))?\s*〕")


def collect_markers(ctx: Ctx) -> tuple[dict[str, dict], list[str]]:
    """name -> {kind:set, rules:set, files:set}; plus bare markers without a name."""
    cfg = ctx.cfg
    marks: dict[str, dict] = {}
    bare: list[str] = []
    for rel in ctx.versioned():
        if not rel.endswith(".md") or not under(rel, cfg["marker_scan_prefixes"]) \
                or under(rel, cfg["marker_skip_prefixes"]):
            continue
        for lineno, ln in numbered_unfenced(ctx.text(rel) or ""):
            ms = list(MARKER.finditer(ln))
            if not ms:
                continue
            item = RULE_ITEM.match(ln)
            rid = f"{item.group(1)}-{item.group(2)}" if item else None
            for m in ms:
                if not m.group(2):
                    if rid:  # a nameless marker only matters on a rule line; prose may name the marker form
                        bare.append(f"{rel}:{lineno} 標記沒有登記名：{m.group(0)}")
                    continue
                d = marks.setdefault(m.group(2), {"kind": set(), "rules": set(), "files": set()})
                d["kind"].add(m.group(1))
                d["files"].add(rel)
                if rid:
                    d["rules"].add(rid)
    return marks, bare


def load_registry(ctx: Ctx) -> tuple[dict | None, str | None]:
    p = ctx.root / ctx.cfg["registry"]
    if not p.is_file():
        return None, f"{ctx.cfg['registry']} 不存在"
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except ValueError as e:
        return None, f"{ctx.cfg['registry']} 不是合法 JSON：{e}"
    if not isinstance(data, dict) or not isinstance(data.get("entries"), list):
        return None, f"{ctx.cfg['registry']} 缺 entries 陣列"
    return data, None


def as_list(v) -> list[str]:
    if v is None:
        return []
    return [v] if isinstance(v, str) else [x for x in v if isinstance(x, str)]


def agent_layer_installed(ctx: Ctx) -> bool:
    """The Claude Code layer ships as a separate package laid over this one; absent means not installed."""
    rel = ctx.cfg.get("agent_layer_dir")
    return not rel or (ctx.root / rel).is_dir()


@check
def enforcement_registry(ctx: Ctx) -> Result:
    """規章的 guard、check 標記都有登記；登記的實作與測試存在；沒有條文引用的登記列 WARN。"""
    data, err = load_registry(ctx)
    if err:
        return Result("enforcement-registry", FAIL, f"{err}；{HINT_MARK}{REGISTRY_HINT}")
    marks, bare = collect_markers(ctx)
    fails: list[str] = list(bare)
    warns: list[str] = []
    seen: dict[str, dict] = {}
    layer = None if agent_layer_installed(ctx) else ctx.cfg.get("agent_layer_dir", "").rstrip("/") + "/"
    skipped = 0
    for i, e in enumerate(data["entries"]):
        name = e.get("name") if isinstance(e, dict) else None
        if not name:
            fails.append(f"第 {i + 1} 筆缺 name")
            continue
        if name in seen:
            fails.append(f"{name}：登記重複")
        seen[name] = e
        for k in ("kind", "rules", "impl", "test", "how"):
            if k not in e:
                fails.append(f"{name}：缺欄位 {k}")
        if e.get("kind") not in ("guard", "check"):
            fails.append(f"{name}：kind 應為 guard 或 check")
        for k in ("impl", "test"):
            for path in as_list(e.get(k)):
                rel, _, frag = path.partition("#")
                if layer and rel.startswith(layer):
                    skipped += 1  # lives in the optional Claude Code layer package
                    continue
                if not (ctx.root / rel).exists():
                    fails.append(f"{name}：{k} 不存在 {rel}")
                elif rel.endswith("cli/check/check.py") and frag and frag not in CHECKS:
                    fails.append(f"{name}：check.py 沒有這項檢查 {frag}")
    for name, m in sorted(marks.items()):
        if name not in seen:
            fails.append(f"{name}：條文標了但沒登記（{'、'.join(sorted(m['rules'], key=natural_key)) or '、'.join(sorted(m['files']))}）")
        elif seen[name].get("kind") not in m["kind"]:
            fails.append(f"{name}：條文標 {'／'.join(sorted(m['kind']))}，登記為 {seen[name].get('kind')}")
        elif sorted(as_list(seen[name].get("rules")), key=natural_key) != sorted(m["rules"], key=natural_key):
            warns.append(f"{name}：rules 欄與條文標記不同（跑 --sync-registry）")
    for name in seen:
        if name not in marks and not seen[name].get("marker_exempt"):
            warns.append(f"{name}：沒有條文引用（或在登記列加 marker_exempt 寫理由）")
    n = len(data["entries"])
    if skipped:
        n = f"{n} 筆（{skipped} 個路徑在未裝的 Claude Code 層，略過）"
    else:
        n = f"{n} 筆"
    if fails:
        return Result("enforcement-registry", FAIL,
                      f"登記 {n}、標記 {len(marks)} 個；{len(fails)} 處錯、{len(warns)} 處提醒", fails + warns)
    if warns:
        return Result("enforcement-registry", WARN, f"登記 {n}；{len(warns)} 處提醒", warns)
    return Result("enforcement-registry", OK, f"登記 {n}、標記 {len(marks)} 個都對得上")


@check
def registry_consistency(ctx: Ctx) -> Result:
    """denylist.json 各項的 rules 跟 enforcement.json 同名登記一致（enforcement.json 是唯一來源）；rules 要是條號。"""
    name = "registry-consistency"
    data, err = load_registry(ctx)
    if err:
        return Result(name, FAIL, err)
    rel = ctx.cfg.get("denylist_registry", "10_rulebook/denylist.json")
    p = ctx.root / rel
    if not p.is_file():
        return Result(name, SKIP, f"{rel} 不存在")
    try:
        items = json.loads(p.read_text(encoding="utf-8")).get("items") or []
    except (ValueError, AttributeError) as e:
        return Result(name, FAIL, f"{rel} 不是合法 JSON：{e}")
    reg = {e.get("name"): e for e in data["entries"] if isinstance(e, dict)}
    rule_id = re.compile(r"^[a-z]{2}-\d{2}$")
    fails: list[str] = []
    same = 0
    for it in items:
        if not isinstance(it, dict) or not it.get("id"):
            continue
        gid, rules = it["id"], as_list(it.get("rules"))
        bad = [r for r in rules if not rule_id.match(r)]
        if bad:
            fails.append(f"{gid}：rules 不是條號 {bad}")
        if gid in reg:
            same += 1
            want = sorted(as_list(reg[gid].get("rules")), key=natural_key)
            have = sorted(rules, key=natural_key)
            if have != want:
                fails.append(f"{gid}：denylist {have}，enforcement {want}")
    return result(name, fails, f"同名 {same} 項 rules 一致、全是條號", f"同名 {same} 項；{len(fails)} 處不一致")


def collect_strings(node, keys: set[str], under_key: bool = False) -> list[str]:
    out: list[str] = []
    if isinstance(node, dict):
        for k, v in node.items():
            out += collect_strings(v, keys, k.lower() in keys)
    elif isinstance(node, list):
        for v in node:
            out += collect_strings(v, keys, under_key)
    elif isinstance(node, str) and under_key:
        out.append(node)
    return out


def model_patterns(ctx: Ctx) -> tuple[list[re.Pattern], str | None]:
    pats = [re.compile(p, re.IGNORECASE) for p in ctx.cfg["model_fallback_patterns"]]
    names: set[str] = set()
    for f in sorted(ctx.root.glob(ctx.cfg["model_files_glob"])):
        if f.parent.name.startswith("_"):
            continue
        try:
            names.update(collect_strings(json.loads(f.read_text(encoding="utf-8")), set(ctx.cfg["model_keys"])))
        except (OSError, ValueError):
            continue
    tiers = {"frontier", "strong", "standard", "light"}
    names = {n.strip() for n in names if len(n.strip()) >= 3 and re.search(r"\d", n) and n.strip().lower() not in tiers
             and not re.fullmatch(r"[\d\s.:/\-]+", n.strip())}
    for n in sorted(names, key=len, reverse=True):
        pats.append(re.compile(r"(?<![\w.\-])" + re.escape(n) + r"(?![\w])", re.IGNORECASE))
    warn = None if names else f"讀不到型號清單（{ctx.cfg['model_files_glob']}），只用內建樣式"
    return pats, warn


@check
def no_model_names(ctx: Ctx) -> Result:
    """規章、角色檔、卡裡不出現具體型號。"""
    pats, warn = model_patterns(ctx)
    cfg = ctx.cfg
    hits: list[str] = []
    for rel in ctx.scoped():
        is_card = rel.startswith(cfg["card"]["project_prefix"]) and rel.endswith("/" + cfg["card"]["project_card_name"])
        if not (under(rel, cfg["model_scan_prefixes"]) or is_card) or under(rel, cfg["model_skip_prefixes"]):
            continue
        if PurePosixPath(rel).suffix.lower() not in (".md", ".json", ".yaml", ".yml", ".txt"):
            continue
        for lineno, ln in enumerate((ctx.text(rel) or "").splitlines(), 1):
            for p in pats:
                m = p.search(ln)
                if m:
                    hits.append(f"{rel}:{lineno} 型號 {m.group(0)}")
                    break
    if hits:
        return Result("no-model-names", FAIL, f"{len(hits)} 處寫了型號" + (f"；{warn}" if warn else ""), hits)
    if warn and not agent_layer_installed(ctx):
        return Result("no-model-names", OK, f"沒有型號；型號清單在未裝的 Claude Code 層（{ctx.cfg['agent_layer_dir']}），只用內建樣式")
    if warn:
        return Result("no-model-names", WARN, f"沒有型號；{warn}")
    return Result("no-model-names", OK, "沒有型號")


@check
def banned_words(ctx: Ctx) -> Result:
    """10_rulebook 的 Markdown 禁用詞（設定 common.reply.banned_words）：列出全部命中與統計，只報告不擋。"""
    cfg = ctx.cfg
    words = ctx.cfg_list("banned_words")
    hits: list[str] = []
    count = {w: 0 for w in words}
    files: set[str] = set()
    if ctx.banned_paths is not None:
        targets = [(label, read_text_file(p)) for label, p in banned_targets(ctx)]
    else:
        targets = [(rel, ctx.text(rel)) for rel in ctx.scoped()
                   if rel.endswith(".md") and under(rel, cfg["banned_scan_prefixes"])
                   and not under(rel, cfg["banned_skip_prefixes"])]
    for rel, text in targets:
        if text is None and ctx.banned_paths is not None:
            hits.append(f"{rel}：讀不到")
            continue
        for lineno, ln in numbered_unfenced(text or ""):
            plain = INLINE_CODE.sub("", ln)
            found = [w for w in words if w in plain]
            for w in found:
                count[w] += plain.count(w)
            if found:
                files.add(rel)
                hits.append(f"{rel}:{lineno} {'、'.join(found)}：{ln.strip()[:40]}")
    total = sum(count.values())
    stat = "、".join(f"{w} {n}" for w, n in count.items() if n)
    return result("banned-words", hits, "沒有禁用詞", f"{len(files)} 檔 {total} 處禁用詞（{stat}）；一次改完", status=WARN)


def read_text_file(p: Path) -> str | None:
    try:
        data = p.read_bytes()
    except OSError:
        return None
    return None if b"\0" in data[:8192] else data.decode("utf-8", errors="replace")


def banned_targets(ctx: Ctx) -> list[tuple[str, Path]]:
    """Files given by --paths (files or folders, inside or outside the root); folders expand to text files."""
    exts = set(ctx.cfg["banned_path_exts"])
    out: list[tuple[str, Path]] = []
    for raw in ctx.banned_paths or []:
        p = Path(raw)
        p = p if p.is_absolute() else Path.cwd() / p
        cands = [p] if p.is_file() else sorted(q for q in p.rglob("*") if q.is_file() and q.suffix.lower() in exts) \
            if p.is_dir() else []
        if not cands:
            out.append((f"{raw}（不存在）", p))
        for q in cands:
            try:
                label = q.resolve().relative_to(ctx.root.resolve()).as_posix()
            except ValueError:
                label = str(q)
            if not ctx.readable(label):
                continue
            out.append((label, q))
    return out


@check
def stale_paths(ctx: Ctx) -> Result:
    """非封存、非垃圾夾、非底稿、非 build 的文字檔裡不出現舊路徑。"""
    cfg = ctx.cfg
    pats = {k: re.compile(v) for k, v in cfg["stale_patterns"].items()}
    allow = load_allow()
    hits: list[str] = []
    files = 0
    count: dict[str, int] = {}
    for rel in ctx.scoped():
        if under(rel, cfg["stale_skip_prefixes"]) or allowed(rel, allow):
            continue
        text = ctx.text(rel)
        if text is None:
            continue
        found = False
        for lineno, ln in enumerate(text.splitlines(), 1):
            for k, p in pats.items():
                if p.search(ln):
                    hits.append(f"{rel}:{lineno} {k}")
                    count[k] = count.get(k, 0) + 1
                    found = True
        files += found
    stat = "、".join(f"{k} {n}" for k, n in sorted(count.items(), key=lambda x: -x[1]))
    return result("stale-paths", hits, "沒有舊路徑", f"{files} 檔 {len(hits)} 處舊路徑（{stat}）")


# ===== roles =====

def role_files(ctx: Ctx) -> list[str]:
    cfg = ctx.cfg
    return [r for r in ctx.versioned() if r.startswith(cfg["role_dir"]) and r.endswith(".md")
            and not under(r, cfg["role_skip"]) and PurePosixPath(r).name != "README.md"]


@check
def role_file(ctx: Ctx) -> Result:
    """60_roles 的角色檔：檔頭（type、tier、rules）與用在、不用在、做事步驟 3 段；tier 只用 4 個等級名。"""
    cfg = ctx.cfg
    tier_re = re.compile(cfg["role_tier_pattern"])
    errs: list[str] = []
    files = role_files(ctx)
    for rel in files:
        text = ctx.text(rel) or ""
        fm = parse_front_matter(text)
        if fm is None:
            errs.append(f"{rel}：沒有檔頭")
            continue
        for k in ("type", "title", "status"):
            if not fm.get(k):
                errs.append(f"{rel}：檔頭缺 {k}")
        if not fm.get("tier"):
            errs.append(f"{rel}：缺等級（tier）")
        elif not tier_re.match(fm["tier"]):
            errs.append(f"{rel}：tier {fm['tier']} 不是 4 個等級名之一（可加 /effort）")
        if "rules" not in fm:
            errs.append(f"{rel}：缺預設規章（rules）")
        titles = [t for t, _, _ in sections(body_after_front_matter(text))]
        for part, alts in cfg["role_parts"].items():
            if not any(any(t.startswith(a) for a in alts) for t in titles):
                errs.append(f"{rel}：缺「{part}」段")
    bad = len({e.split("：")[0] for e in errs})
    return result("role-file", errs, f"{len(files)} 份角色檔格式正確", f"{bad}/{len(files)} 份角色檔有問題")


def md_tables(lines: list[str]) -> list[tuple[list[str], list[list[str]]]]:
    tables, cur = [], None
    for ln in unfenced(lines):
        s = ln.strip()
        if s.startswith("|"):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if cur is None:
                cur = (cells, [])
            elif not all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                cur[1].append(cells)
        elif cur is not None:
            tables.append(cur)
            cur = None
    if cur is not None:
        tables.append(cur)
    return tables


@check
def role_registry(ctx: Ctx) -> Result:
    """imported 底下每個角色在來源名冊有 1 列；網址、commit、授權、狀態不空。"""
    cfg = ctx.cfg
    text = ctx.text(cfg["role_registry"])
    if text is None:
        return Result("role-registry", FAIL, f"{cfg['role_registry']} 不存在")
    imported = sorted({p.name for p in (ctx.root / cfg["role_registry"]).parent.iterdir() if p.is_dir()})
    need = cfg["role_registry_required"]
    # each entry is "中|English": either header name satisfies it
    table = next((t for t in md_tables(body_after_front_matter(text))
                  if all(any(a in t[0] for a in h.split("|")) for h in need)), None)
    if table is None:
        return Result("role-registry", FAIL, f"名冊沒有含 {'、'.join(h.split('|')[0] for h in need)} 欄的表")
    head, rows = table
    rows = [r for r in rows if r and r[0] and not r[0].startswith("（")]
    names = [r[0].strip("`* ") for r in rows]
    errs = [f"{n}：名冊有 {names.count(n)} 列" for n in imported if names.count(n) != 1]
    for r in rows:
        for h in need:
            i = head.index(next(a for a in h.split("|") if a in head))
            if i >= len(r) or not r[i]:
                errs.append(f"{r[0]}：{head[i]} 是空的")
    return result("role-registry", errs, f"外來角色 {len(imported)} 個、名冊 {len(rows)} 列，都對得上",
                  f"{len(errs)} 處名冊不對")


# ===== cards =====

def card_files(ctx: Ctx, scoped: bool = True) -> list[str]:
    c = ctx.cfg["card"]
    out = []
    for rel in (ctx.scoped() if scoped else ctx.versioned()):
        name = PurePosixPath(rel).name
        if set(c.get("skip_dir_names", [])).intersection(rel.split("/")[:-1]):
            continue
        if under(rel, c["dirs"]) and name.endswith(".md"):
            if name in c["skip_names"] or name.startswith(tuple(c["skip_name_prefixes"])):
                continue
            out.append(rel)
        elif rel.startswith(c["project_prefix"]) and name == c["project_card_name"]:
            out.append(rel)
    return out


LOG_STAMP_RE = re.compile(r"^(?:[-*]\s+)?(\d{4}-\d{2}-\d{2} \d{2}:\d{2})\b")


def card_closed_at(text: str):
    """Newest Log stamp of a card: the Log is append-only, so it is the time the card was last closed."""
    stamps = []
    for title, _, body in sections(body_after_front_matter(text)):
        if title == "Log":
            for line in body:
                m = LOG_STAMP_RE.match(line)
                if m:
                    try:
                        stamps.append(datetime.strptime(m.group(1), "%Y-%m-%d %H:%M"))
                    except ValueError:
                        pass
    return max(stamps) if stamps else None


@check
def scratch_stale(ctx: Ctx) -> Result:
    """scratch/<卡號>/ 的卡已 done 或 closed 且超過 N 天（設定 common.card.scratch_stale_days）列 WARN；日期夾只列不判；不刪（K35）。"""
    c = ctx.cfg["scratch_stale"]
    sdir = ctx.root / c["dir"]
    if not sdir.is_dir():
        return Result("scratch-stale", OK, f"沒有 {c['dir']}")
    days = ctx.setting(c["days_setting"], c["days"])
    if not isinstance(days, (int, float)) or isinstance(days, bool) or days < 0:
        days = c["days"]
    card_re, date_re = re.compile(c["card_dir_pattern"]), re.compile(c["date_dir_pattern"])
    cdir = ctx.root / c["cards_dir"]
    cards = {}
    if cdir.is_dir():
        for p in cdir.glob("*.md"):
            m = re.match(r"^([A-Z]\d{4,})_", p.name)
            if m:
                cards.setdefault(m.group(1), p)
    now = datetime.now()
    hits, dates, other, n = [], 0, 0, 0
    for name in sorted(e.name for e in os.scandir(sdir) if e.is_dir(follow_symlinks=False)):
        if date_re.match(name):
            dates += 1
            continue
        m = card_re.match(name)
        if not m:
            other += 1
            continue
        n += 1
        cp = cards.get(m.group(1))
        if cp is None:
            hits.append(f"{name}：找不到卡 {m.group(1)}（{c['cards_dir']}）")
            continue
        try:
            text = cp.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        status = (parse_front_matter(text) or {}).get("status", "")
        if status not in c["closed_status"]:
            continue
        at = card_closed_at(text) or datetime.fromtimestamp(cp.stat().st_mtime)
        age = (now - at).days
        if (now - at).total_seconds() >= days * 86400:
            hits.append(f"{name}：卡 {status}，最後紀錄 {at:%Y-%m-%d}（{age} 天）")
    tail = f"；日期夾 {dates} 個只列不判" + (f"；其他 {other} 個不認得" if other else "")
    return result("scratch-stale", hits, f"{n} 個卡號夾都沒有過期（{days} 天）{tail}",
                  f"{len(hits)}/{n} 個卡號夾的卡已結案超過 {days} 天或找不到卡，lead 用 safe-delete 清{tail}",
                  status=WARN)


LIST_RE = re.compile(r"^\[.*\]$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
STAMP_RE = re.compile(r"^(?:[-*]\s+)?\d{4}-\d{2}-\d{2} \d{2}:\d{2}\b")


def check_card(ctx: Ctx, rel: str) -> list[str]:
    c = ctx.cfg["card"]
    text = ctx.text(rel) or ""
    fm = parse_front_matter(text)
    if fm is None:
        return [f"{rel}：沒有檔頭"]
    errs = [f"{rel}：檔頭缺 {k}" for k in c["required_keys"] if k not in fm]
    if fm.get("type", "Card") != "Card":
        errs.append(f"{rel}：type 應為 Card")
    if "id" in fm and not re.match(c["id_pattern"], fm["id"]):
        errs.append(f"{rel}：id {fm['id'] or '（空）'} 格式不對（{c['id_pattern']}，例 W0931）")
    for k in ("kind", "status", "drive"):
        if k in fm and fm[k] not in c[k]:
            errs.append(f"{rel}：{k} 值 {fm[k] or '（空）'} 不在 {'｜'.join(c[k])}")
    if "title" in fm and not fm["title"]:
        errs.append(f"{rel}：title 是空的")
    if "tier" in fm and not re.match(c["tier_pattern"], fm["tier"]):
        errs.append(f"{rel}：tier {fm['tier'] or '（空）'} 應寫成 等級/effort")
    for k in ("rules", "rules_ref"):
        if k in fm and not LIST_RE.match(fm[k]):
            errs.append(f"{rel}：{k} 應為 [..] 清單")
    if "created" in fm and not DATE_RE.match(fm["created"]):
        errs.append(f"{rel}：created 應為 YYYY-MM-DD")
    name = PurePosixPath(rel).name
    if name != c["project_card_name"] and fm.get("id") and not name.startswith(fm["id"] + "_"):
        errs.append(f"{rel}：檔名應以 {fm['id']}_ 開頭")
    secs = sections(body_after_front_matter(text))
    titles = [t for t, _, _ in secs]
    miss = [s for s in c["sections"] if s not in titles]
    if miss:
        errs.append(f"{rel}：缺段落 {'、'.join(miss)}")
    by = {t: body for t, _, body in secs}
    if "State" in by:
        lines = [ln for ln in by["State"] if ln.strip()]
        keys = [m.group(1) for ln in lines if (m := re.match(r"^- (\w+):", ln))]
        lack = [k for k in c["state_items"] if k not in keys]
        if lack:
            errs.append(f"{rel}：State 缺 {'、'.join(lack)}")
        if len(lines) > c["state_max_lines"]:
            errs.append(f"{rel}：State {len(lines)} 行，上限 {c['state_max_lines']}")
    for sec in ("Decisions", "Log"):
        for ln in by.get(sec, []):
            if ln.strip() and not ln.startswith((" ", "\t")) and not STAMP_RE.match(ln):
                errs.append(f"{rel}：{sec} 的行應以 YYYY-MM-DD HH:mm 開頭：{ln.strip()[:30]}")
                break
    return errs


LINT_ARGV_MAX = 24000  # chars of path arguments per card.py lint call; below the Windows 32767 limit


def arg_batches(args: list[str], limit: int) -> list[list[str]]:
    """Split args into consecutive batches whose joined length (1 space each) stays within limit."""
    batches: list[list[str]] = []
    cur: list[str] = []
    size = 0
    for a in args:
        if cur and size + len(a) + 1 > limit:
            batches.append(cur)
            cur, size = [], 0
        cur.append(a)
        size += len(a) + 1
    if cur:
        batches.append(cur)
    return batches


@check
def card_schema(ctx: Ctx) -> Result:
    """卡照共同約定第 7 節：有 cli/card/card.py 就用它的 lint，否則用內建規則。"""
    files = card_files(ctx)
    lint = ctx.root / ctx.cfg["card"]["lint_tool"]
    if lint.is_file():
        if not files:
            return Result("card-schema", OK, "沒有卡（card.py lint）")
        tmp = None
        try:
            paths = [str(ctx.root / f) for f in files]
            if ctx.staged:
                # card.py lint reads files by path: hand it the staged blobs, same relative paths, under scratch
                tmp_parent = ctx.root / ctx.cfg["staged_tmp_dir"]
                tmp_parent.mkdir(parents=True, exist_ok=True)
                tmp = Path(tempfile.mkdtemp(prefix="check-staged-", dir=tmp_parent))
                paths = []
                for f in files:
                    dst = tmp / f
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    dst.write_bytes(ctx.raw(f) or b"")
                    paths.append(str(dst))
            # L####: Windows caps a command line at 32767 chars; 800+ absolute card paths overflow it (WinError 206)
            text, rc, last = "", 0, ""
            for batch in arg_batches(paths, LINT_ARGV_MAX):
                r = subprocess.run([sys.executable, "-X", "utf8", str(lint), "lint", *batch],
                                   capture_output=True, cwd=str(ctx.root), timeout=300,
                                   env=dict(os.environ, PYTHONIOENCODING="utf-8"))
                part = (r.stdout + r.stderr).decode("utf-8", errors="replace")
                text += part if part.endswith("\n") or not part else part + "\n"
                rc = rc or r.returncode
                if r.returncode:
                    part_out = [ln.rstrip() for ln in part.splitlines() if ln.strip()]
                    last = part_out[-1] if part_out else last
            if tmp is not None:
                text = text.replace(str(tmp) + os.sep, "（暫存區）").replace(str(tmp) + "/", "（暫存區）")
            out = [ln.rstrip() for ln in text.splitlines() if ln.strip()]
            last = last or (out[-1] if out else "")
            bad = [ln for ln in out if not ln.startswith("[card] OK")]
            if rc == 0:
                return Result("card-schema", OK, f"{len(files)} 張卡格式正確（card.py lint）")
            return Result("card-schema", FAIL, f"card.py lint：{last[:120]}", bad[:200])
        except subprocess.TimeoutExpired:
            return Result("card-schema", FAIL, "card.py lint 逾時")
        finally:
            if tmp is not None:
                shutil.rmtree(tmp, ignore_errors=True)
    errs = [e for rel in files for e in check_card(ctx, rel)]
    bad = len({e.split("：")[0] for e in errs})
    return result("card-schema", errs, f"{len(files)} 張卡格式正確", f"{bad}/{len(files)} 張卡有問題，共 {len(errs)} 處")


def card_parts(ctx: Ctx, rel: str) -> tuple[dict[str, str], dict[str, list[str]]]:
    text = ctx.text(rel) or ""
    fm = parse_front_matter(text) or {}
    return fm, {t: body for t, _, body in sections(body_after_front_matter(text))}


def has_evidence(ctx: Ctx, text: str) -> bool:
    return any(re.search(p, text) for p in ctx.cfg["report_evidence"]["patterns"])


def review_files(ctx: Ctx) -> list[str]:
    d = ctx.cfg["report_evidence"]["review_dir"]
    return [r for r in ctx.scoped() if r.startswith(d) and r.endswith(".md") and "/" not in r[len(d):]
            and not PurePosixPath(r).name.startswith(("_", "."))]


@check
def report_format(ctx: Ctx) -> Result:
    """卡的 Result 段第 1 行照回報首行格式、partial 首行含「N 項中完成 M」（不合 FAIL）；首行 done 時證據行、審查結果檔的「過」行要含指令、路徑或 commit hash，Result 行數超過上限（不合 WARN）。"""
    pat = re.compile(ctx.cfg["report_first_line"])
    ev = ctx.cfg["report_evidence"]
    part = ctx.cfg["report_partial"]
    ev_line, pass_line = re.compile(ev["evidence_line"]), re.compile(ev["pass_line"])
    max_lines = int(ctx.setting(ev.get("max_lines_setting"), ev["max_lines"]))
    errs: list[str] = []
    warns: list[str] = []
    n = 0
    for rel in card_files(ctx):
        _, by = card_parts(ctx, rel)
        lines = [ln.strip() for ln in by.get("Result", []) if ln.strip()]
        if not lines:
            continue
        n += 1
        if len(lines) > max_lines:
            warns.append(f"{rel}：Result {len(lines)} 行，上限 {max_lines} 行。{ev['fix_long']}")
        if not pat.match(lines[0]):
            errs.append(f"{rel}：Result 首行「{lines[0][:40]}」")
            continue
        if re.search(part["first_line"], lines[0]) and not re.search(part["count"], lines[0]):
            errs.append(f"{rel}：partial 首行缺「N 項中完成 M」「{lines[0][:40]}」。{part['fix']}")
            continue
        if not re.search(ev["done_first_line"], lines[0]):
            continue
        hit = next((ln for ln in lines[1:] if ev_line.match(ln)), None)
        if hit is None:
            # older Result layouts (before ex-18) put evidence on the first line or an 產物 line
            if not has_evidence(ctx, "\n".join(lines)):
                warns.append(f"{rel}：done 但 Result 沒有證據行，也沒有指令、路徑或 commit hash。{ev['fix']}")
        elif not has_evidence(ctx, ev_line.sub("", hit, count=1)):
            warns.append(f"{rel}：證據行「{hit[:40]}」沒有指令、路徑或 commit hash。{ev['fix']}")
    m = 0
    for rel in review_files(ctx):
        body = (ctx.text(rel) or "").splitlines()
        for ln in body:
            s = ln.strip()
            if pass_line.match(s):
                m += 1
                if not has_evidence(ctx, pass_line.sub("", s, count=1)):
                    warns.append(f"{rel}：「過」行「{s[:40]}」沒有指令、路徑或 commit hash。{ev['fix_review']}")
                break
    if errs:
        return Result("report-format", FAIL, f"{len(errs)}/{n} 張卡的 Result 首行不合格式"
                      + (f"；證據不可驗 {len(warns)} 處" if warns else ""), errs + warns)
    return result("report-format", warns, f"{n} 張卡的 Result 首行格式正確；{m} 份審查結果的「過」行可驗",
                  f"{len(warns)} 處證據不可驗（{n} 張卡、{m} 份審查結果）", status=WARN)


NUM = r"(\d+(?:\.\d+)?)"


def must_reached(evidence: str, target: str, ratio: float) -> bool:
    """Evidence holds a number in the target's unit >= target * ratio; in 'a/b unit' only a counts."""
    m = re.fullmatch(NUM + r"\s*(\S+)", target)
    if not m:
        return False
    goal, unit = float(m.group(1)), re.escape(m.group(2))
    tail = rf"\s*{unit}(?![A-Za-z])"
    got = [float(x) for x in re.findall(NUM + r"\s*/\s*\d+(?:\.\d+)?" + tail, evidence, re.I)]
    rest = re.sub(NUM + r"\s*/\s*\d+(?:\.\d+)?" + tail, " ", evidence, flags=re.I)
    got += [float(x) for x in re.findall(r"(?<![\d./])" + NUM + tail, rest, re.I)]
    return any(v >= goal * ratio for v in got)


def must_path_hit(ctx: Ctx, evidence: str) -> bool:
    for tok in re.split(r"[\s；，、。（）()「」]+", evidence):
        tok = tok.strip("`'\"：:")
        if len(tok) >= 3 and ".." not in tok and (ctx.root / tok).exists():
            return True
    return False


@check
def must_list(ctx: Ctx) -> Result:
    """lead 卡的 Must 段（A1）：起始日後的使用者 Log 行要標 M 號或〔無交辦〕；done 項要有證據；有 target 的 done 項要達 target × 比例（common.must.target_ratio）。"""
    c = ctx.cfg["must_list"]
    ratio = ctx.setting(c["target_ratio_setting"], c["target_ratio"])
    if not isinstance(ratio, (int, float)) or isinstance(ratio, bool) or not 0 < ratio <= 1:
        ratio = c["target_ratio"]
    start = str(ctx.setting(c["start_date_setting"], c["start_date"]))
    row_re = re.compile(c["row"])
    user_re, tag_re = re.compile(c["user_line"]), re.compile(c["tagged"])
    errs: list[str] = []
    n = items = 0
    for rel in card_files(ctx):
        fm, by = card_parts(ctx, rel)
        if fm.get("kind") not in c["kinds"]:
            continue
        n += 1
        for ln in by.get("Log", []):
            m = user_re.match(ln.strip())
            if m and m.group(1) >= start and not tag_re.search(ln):
                errs.append(f"{rel}：使用者 Log 行沒標 M 號或〔無交辦〕「{ln.strip()[:40]}」。{c['fix_log']}")
        seen: set[str] = set()
        body = "\n".join(by.get(c["section"], []))
        for ln in re.sub(r"<!--.*?-->", "", body, flags=re.S).splitlines():
            s = ln.strip()
            if not s:
                continue
            items += 1
            m = row_re.match(s)
            if not m:
                errs.append(f"{rel}：Must 行格式不對「{s[:40]}」。{c['fix_row']}")
                continue
            mid, _, _, _, target, status, ev = (x.strip() for x in m.groups())
            if mid in seen:
                errs.append(f"{rel}：Must 的 {mid} 重複")
            seen.add(mid)
            if status not in c["status"]:
                errs.append(f"{rel}：{mid} 狀態 {status or '（空）'} 不在 {'｜'.join(c['status'])}")
                continue
            if target and not re.fullmatch(NUM + r"\s*\S+", target):
                errs.append(f"{rel}：{mid} target「{target}」應為 數字＋單位")
                continue
            if status != c["done"]:
                continue
            if not (has_evidence(ctx, ev) or must_path_hit(ctx, ev)):
                errs.append(f"{rel}：{mid} done 但證據「{ev[:30]}」沒有指令、路徑或 commit hash")
            elif target and not must_reached(ev, target, ratio):
                errs.append(f"{rel}：{mid} done 但證據未達 target {target} × {ratio}「{ev[:30]}」")
    return result("must-list", errs, f"{n} 張 lead 卡、{items} 項必交格式與證據正確（起始日 {start}）",
                  f"{len(errs)} 處不合（{n} 張 lead 卡、{items} 項）")


def scope_writable(by: dict[str, list[str]], pat: re.Pattern, cid: str = "", holders: list[str] = ()) -> list[str] | None:
    toks: list[str] = []
    seen = False
    for ln in by.get("Scope", []):
        m = pat.match(ln)
        if m:
            seen = True
            toks += [t.strip().replace("\\", "/") for t in re.findall(r"`([^`\n]+)`", ln[m.end():])]
    for h in holders:
        toks = [t.replace(h, cid) for t in toks]
    return [t for t in toks if t] if seen else None


def in_scope(path: str, allow: list[str]) -> bool:
    name = PurePosixPath(path).name
    for a in allow:
        a = a.strip("/") + ("/" if a.endswith("/") else "")
        if any(ch in a for ch in "*?["):
            if fnmatch.fnmatch(path, a) or fnmatch.fnmatch(path, a.rstrip("/") + "/*"):
                return True
        elif a.endswith("/"):
            if path.startswith(a):
                return True
        elif "/" not in a:
            if name == a or path.startswith(a + "/"):
                return True
        elif path == a or path.startswith(a + "/"):
            return True
    return False


def card_commit_files(ctx: Ctx, skip_ids: set[str]) -> dict[str, set[str]] | None:
    """Card id -> files of its commits (1 git log call).

    A commit belongs to a card when its message names the card or it touches the card file, and that
    leaves exactly 1 card once skip_ids (lead cards) are dropped; batch commits over many cards are not judged.
    """
    out = ctx.git("log", "--no-merges", "--format=%x01%H%x00%B%x02", "--name-only")
    if out is None:
        return None
    sw = ctx.cfg["scope_write"]
    id_re = re.compile(sw["id_in_message"])
    card_re = re.compile(sw["card_file"])
    by: dict[str, list[tuple[str, list[str]]]] = {}
    for chunk in out.split("\x01")[1:]:
        head, _, names = chunk.partition("\x02")
        sha, _, msg = head.partition("\x00")
        files = [f.strip() for f in names.splitlines() if f.strip()]
        ids = set(id_re.findall(msg))
        ids |= {m.group(1) for f in files if (m := card_re.match(f))}
        ids -= skip_ids
        if len(ids) == 1:
            by.setdefault(ids.pop(), []).append((sha, files))
    return by


def review_cutoff(ctx: Ctx, rel: str) -> str | None:
    """Newest commit that put 'status: review' into the card; later commits (lead applying the card's patch) are not the card's."""
    out = ctx.git("log", "--no-merges", "--format=%x01%H", "-p", "--unified=0", "-G^status: review", "--", rel)
    for chunk in (out or "").split("\x01")[1:]:
        sha, _, diff = chunk.partition("\n")
        if re.search(r"^\+status: review\s*$", diff, re.M):
            return sha.strip()
    return None


@check
def scope_write(ctx: Ctx) -> Result:
    """status 是 review 的卡：提交訊息含卡號、或改到該卡檔的提交，改到的檔要在 Scope「可寫」內（卡夾不判）；不合 WARN。"""
    sw = ctx.cfg["scope_write"]
    pat = re.compile(sw["writable_line"])
    cards = []
    for rel in card_files(ctx):
        fm, by = card_parts(ctx, rel)
        if fm.get("status") in sw["status"] and fm.get("id"):
            cards.append((rel, fm["id"], by))
    if not cards:
        return Result("scope-write", OK, f"沒有 {'、'.join(sw['status'])} 的卡")
    leads = set()
    for rel in card_files(ctx, scoped=False):
        fm, _ = card_parts(ctx, rel)
        if fm.get("kind") in sw["skip_kinds"] and fm.get("id"):
            leads.add(fm["id"])
    commits = card_commit_files(ctx, leads)
    if commits is None:
        return Result("scope-write", SKIP, "讀不到 git log")
    hits: list[str] = []
    bad = nos = 0
    for rel, cid, by in cards:
        allow = scope_writable(by, pat, cid, sw["id_placeholders"])
        if not allow:
            nos += 1
            continue
        mine = commits.get(cid, [])
        cut = review_cutoff(ctx, rel)
        idx = next((i for i, (sha, _) in enumerate(mine) if sha == cut), None)
        if idx is not None:
            mine = mine[idx:]
        files = {f for _, fs in mine for f in fs}
        out = sorted(f for f in files if not f.startswith(tuple(sw["exempt_prefixes"])) and not in_scope(f, allow))
        if out:
            bad += 1
            hits += [f"{rel}：不在 Scope 可寫內：{f}" for f in out]
    tail = f"；{nos} 張沒有「可寫」不判" if nos else ""
    return result("scope-write", hits, f"{len(cards)} 張 review 的卡提交的檔都在 Scope 可寫內{tail}",
                  f"{bad}/{len(cards)} 張卡提交了 Scope 可寫外的檔，共 {len(hits)} 個{tail}", status=WARN)


def review_missing(ctx: Ctx, cid: str, mod) -> str:
    """'' when cards/reviews/<cid>.md exists with a real verdict as its first body line (card.py review_problem when loadable)."""
    if mod is not None and hasattr(mod, "review_problem"):
        return mod.review_problem(ctx.root, cid)
    rel = f"{ctx.cfg['report_evidence']['review_dir']}{cid}.md"
    text = ctx.text(rel)
    if text is None:
        return f"審查結果檔不在：{rel}"
    first = next((ln.strip() for ln in body_after_front_matter(text) if ln.strip()), "")
    return "" if first else f"審查結果檔是空的：{rel}"


@check
def review_required(ctx: Ctx) -> Result:
    """task 卡的提交（歸屬同 scope-write）改到設定 common.review.required_paths 的路徑，要有 cards/reviews/<卡號>.md 且首行是審查結論；done 缺 FAIL，review 缺 WARN（wf-11）。"""
    rr = ctx.setting("common.review.required_paths")
    if not isinstance(rr, dict) or not rr.get("paths"):
        return Result("review-required", SKIP, "讀不到設定 common.review.required_paths")
    cards = []
    leads = set()
    for rel in card_files(ctx, scoped=False):
        fm, _ = card_parts(ctx, rel)
        if not fm.get("id"):
            continue
        if fm.get("kind") in ctx.cfg["scope_write"]["skip_kinds"]:
            leads.add(fm["id"])
        elif fm.get("kind") == "task" and fm.get("status") in ("review", "done"):
            cards.append((fm["id"], fm["status"]))
    if not cards:
        return Result("review-required", OK, "沒有 review、done 的 task 卡")
    commits = card_commit_files(ctx, leads)
    if commits is None:
        return Result("review-required", SKIP, "讀不到 git log")
    mod = load_card_module(ctx)
    fails: list[str] = []
    warns: list[str] = []
    need = 0
    for cid, status in cards:
        files = sorted({f for _, fs in commits.get(cid, []) for f in fs})
        hit = next((f for f in files if path_match(f, rr["paths"]) and not path_match(f, rr.get("except", []))), None)
        if not hit:
            continue
        need += 1
        why = review_missing(ctx, cid, mod)
        if why:
            msg = f"{cid}（{status}）改到 {hit}，{why}；改法：card.py send-review {cid} 開 reviewer，審過再 card.py accept"
            (fails if status == "done" else warns).append(msg)
    ok = f"{len(cards)} 張 review、done 的 task 卡中 {need} 張改到必審路徑，都有審查結果"
    if fails:
        return Result("review-required", FAIL, f"{len(fails)} 張 done 的卡改到必審路徑沒審查結果", fails + warns)
    return result("review-required", warns, ok, f"{len(warns)} 張 review 的卡改到必審路徑還沒審查結果", status=WARN)


def load_card_module(ctx: Ctx):
    """card.py as a module, for its wf-02 tables (SET_MOVES, FLOW_MOVES, FREE_KINDS, STATUSES); None when absent."""
    p = ctx.root / ctx.cfg["card"]["lint_tool"]
    if not p.is_file():
        return None
    try:
        spec = importlib.util.spec_from_file_location(f"ai_card_{id(ctx)}", p)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    except Exception:
        return None


def log_entries(body: list[str], since: str) -> list[tuple[str, str]]:
    """(stamp, text) of Log lines stamped at or after since."""
    out = []
    for line in body:
        m = LOG_STAMP_RE.match(line)
        if m and m.group(1) >= since:
            out.append((m.group(1), line[m.end():].strip()))
    return out


def status_changes(ctx: Ctx, since: str) -> dict[str, list[tuple[str, str, str]]] | None:
    """Card path -> (commit, old, new) for each commit since `since` that changed its front-matter status (1 git log call).
    A commit can hold several set moves, so old -> new may span more than 1 table row."""
    out = ctx.git("log", "--no-merges", "--format=%x01%h", "-p", "--unified=0", "--no-renames",
                  "-G^status:", f"--since={since}", "--", *ctx.cfg["card"]["dirs"])
    if out is None:
        return None
    res: dict[str, list[tuple[str, str, str]]] = {}
    for chunk in out.split("\x01")[1:]:
        sha, _, diff = chunk.partition("\n")
        for part in re.split(r"^diff --git ", diff, flags=re.M)[1:]:
            m = re.match(r"a/(\S+) b/(\S+)", part)
            old = re.search(r"^-status:[ \t]*(\S*)", part, re.M)
            new = re.search(r"^\+status:[ \t]*(\S*)", part, re.M)
            if m and old and new and old.group(1) != new.group(1):
                res.setdefault(m.group(2), []).append((sha.strip(), old.group(1), new.group(1)))
    return res


def table_reach(mod, start: str) -> set[str]:
    """Statuses reachable from start by set/do moves and reject (not accept): wf-02 rows other than review -> done.
    Open statuses may go to blocked and cancel; closed ones (done, cancel; card.py CLOSED) go nowhere (S-1)."""
    closed = set(getattr(mod, "CLOSED", ("done",)))
    edges = set(mod.SET_MOVES) | set(mod.FLOW_MOVES.get("reject", set()))
    edges |= {(s, t) for s in mod.STATUSES if s not in closed for t in ("blocked", "cancel")
              if t in mod.STATUSES and t != s}
    seen, todo = {start}, [start]
    while todo:
        cur = todo.pop()
        for a, b in edges:
            if a == cur and b not in seen:
                seen.add(b)
                todo.append(b)
    return seen


@check
def card_moves(ctx: Ctx) -> Result:
    """事後找閘門擋不到的卡狀態轉換（wf-02）：(a) 卡 owner 自己收件或退回，(b) 收件的 lead 卡不是派工的 lead 卡，(c) 轉換表外的轉換；WARN。"""
    cm = ctx.cfg["card_moves"]
    mod = load_card_module(ctx)
    if mod is None:
        return Result("card-moves", SKIP, f"讀不到 {ctx.cfg['card']['lint_tool']} 的轉換表")
    since = cm["since"]
    acc_re, dis_re, frc_re = re.compile(cm["accept_log"]), re.compile(cm["dispatch_log"]), re.compile(cm["force_log"])
    lacc_re, lrej_re = re.compile(cm["lead_accept_log"]), re.compile(cm["lead_reject_log"])
    accepted_by: dict[str, set[str]] = {}   # task card id -> lead card ids that logged 收
    rejected_by: dict[str, set[str]] = {}   # task card id -> owners of lead cards that logged 退回
    tasks = []
    for rel in card_files(ctx, scoped=False):
        fm, by = card_parts(ctx, rel)
        entries = log_entries(by.get("Log", []), since)
        if fm.get("kind") == cm["lead_kind"]:
            for _, t in entries:
                if m := lacc_re.match(t):
                    accepted_by.setdefault(m.group(1), set()).add(fm.get("id", ""))
                if (m := lrej_re.match(t)) and fm.get("owner"):
                    rejected_by.setdefault(m.group(1), set()).add(fm["owner"])
        elif fm.get("kind") not in mod.FREE_KINDS and fm.get("id"):
            # a move is often committed later than its Log line (aa206909), so (c) matches against the whole Log
            tasks.append((rel, fm, entries, log_entries(by.get("Log", []), "")))
    scoped = set(card_files(ctx))
    changes = status_changes(ctx, since)
    hits: list[str] = []
    n = Counter()
    for rel, fm, entries, whole in tasks:
        if rel not in scoped:
            continue
        cid, owner = fm["id"], fm.get("owner", "")
        callers = [m.group(1) for _, t in entries if (m := acc_re.match(t))]
        mine: list[str] = []
        if owner and owner in callers:
            mine.append(f"(a) 收件者 {owner} 是卡 owner")
        if owner and owner in rejected_by.get(cid, set()):
            mine.append(f"(a) 退回的 lead 卡 owner {owner} 是卡 owner")
        dispatchers = {m.group(1) for _, t in entries if (m := dis_re.match(t))}
        acc = accepted_by.get(cid, set())
        if dispatchers and acc and not acc & dispatchers:
            mine.append(f"(b) 收件 lead 卡 {'、'.join(sorted(acc))} 不是派工的 {'、'.join(sorted(dispatchers))}")
        forced = [(m.group(1), m.group(2)) for _, t in whole if (m := frc_re.match(t))]
        accepts = sum(1 for _, t in whole if acc_re.match(t))
        to_done = 0
        for sha, old, new in (changes or {}).get(rel, []):
            if old not in mod.STATUSES or new in table_reach(mod, old):
                continue
            if new == "done" and "review" in table_reach(mod, old):
                to_done += 1
                if to_done > accepts:
                    mine.append(f"(c) {sha} {old}→{new} 沒有對應的收件 Log")
                continue
            if any(fo == old and new in table_reach(mod, fn) for fo, fn in forced):
                continue
            mine.append(f"(c) {sha} {old}→{new} 不在轉換表、Log 沒有強制轉換")
        for x in mine:
            n[x[:3]] += 1
            hits.append(f"{rel}：{x}")
    tail = "；讀不到 git log，(c) 沒判" if changes is None else ""
    kinds = "、".join(f"{k} {v}" for k, v in sorted(n.items()))
    return result("card-moves", hits, f"{len(tasks)} 張任務卡 {since} 後的轉換都在表內{tail}",
                  f"{len(hits)} 筆轉換不合 wf-02（{kinds}）{tail}", status=WARN)


def deleted_test_lines(diff: str, assert_re: re.Pattern) -> list[str]:
    """From `git show --unified=0` output: deleted test files and deleted assertion / test-def lines under tests/."""
    hits: list[str] = []
    path, gone, hunk = "", False, False
    for ln in diff.splitlines():
        if ln.startswith("diff --git "):
            path, gone, hunk = "", False, False
        elif ln.startswith("@@"):
            hunk = True
        elif not hunk and ln.startswith("--- "):
            path = ln[4:].strip()
            path = path[2:] if path.startswith("a/") else path
        elif not hunk and ln.startswith("+++ "):
            gone = ln[4:].strip() == "/dev/null"
            if gone and in_tests(path):
                hits.append(f"{path} 整檔刪除")
        elif hunk and ln.startswith("-") and not gone and in_tests(path):
            if assert_re.match(ln[1:]):
                hits.append(f"{path} 刪：{ln[1:].strip()[:60]}")
    return hits


@check
def test_deletions(ctx: Ctx) -> Result:
    """status 是 review 的卡：該卡的提交在 tests/ 下刪了斷言、測試函式或整個測試檔，列 WARN（SE16、EV20）。"""
    c, sw = ctx.cfg["test_deletions"], ctx.cfg["scope_write"]
    assert_re = re.compile(c["assert_line"])
    cards = [(rel, fm["id"]) for rel in card_files(ctx)
             for fm, _ in [card_parts(ctx, rel)] if fm.get("status") in c["status"] and fm.get("id")]
    if not cards:
        return Result("test-deletions", OK, f"沒有 {'、'.join(c['status'])} 的卡")
    leads = {fm["id"] for rel in card_files(ctx, scoped=False)
             for fm, _ in [card_parts(ctx, rel)] if fm.get("kind") in sw["skip_kinds"] and fm.get("id")}
    commits = card_commit_files(ctx, leads)
    if commits is None:
        return Result("test-deletions", SKIP, "讀不到 git log")
    hits: list[str] = []
    for rel, cid in cards:
        mine = commits.get(cid, [])
        cut = review_cutoff(ctx, rel)
        idx = next((i for i, (sha, _) in enumerate(mine) if sha == cut), None)
        if idx is not None:
            mine = mine[idx:]
        for sha, files in mine:
            if not any(in_tests(f) for f in files):
                continue
            diff = ctx.git("show", "--no-color", "--format=", "--unified=0", sha) or ""
            hits += [f"{rel}：{sha[:8]} {h}" for h in deleted_test_lines(diff, assert_re)]
    return result("test-deletions", hits, f"{len(cards)} 張 review 的卡沒有刪測試或斷言",
                  f"{len(hits)} 處刪了測試或斷言：reviewer 確認不是改測試配合結果", status=WARN)


LINE_SUFFIX = re.compile(r":\d+(?:-\d+)?$")


@check
def evidence(ctx: Ctx) -> Result:
    """status 是 review 或 done 的卡：Result 不空，且含提交 hash、測試結果或存在的路徑。"""
    cfg = ctx.cfg
    pats = [re.compile(p) for p in cfg["evidence_patterns"]]
    errs: list[str] = []
    n = 0
    for rel in card_files(ctx):
        fm, by = card_parts(ctx, rel)
        if fm.get("status") not in cfg["evidence_status"]:
            continue
        n += 1
        body = "\n".join(by.get("Result", [])).strip()
        if not body:
            errs.append(f"{rel}：{fm.get('status')} 但 Result 是空的")
            continue
        if any(p.search(body) for p in pats):
            continue
        # `path:12` / `path:3-8` (L#### D2 c): drop the line suffix before exists()
        paths = [LINE_SUFFIX.sub("", t.strip()) for t in re.findall(r"`([^`\n]+)`", body)]
        if any((ctx.root / t.replace("\\", "/")).exists() or Path(t).is_absolute() and Path(t).exists() for t in paths):
            continue
        errs.append(f"{rel}：Result 沒有提交 hash、測試結果或存在的路徑")
    return result("evidence", errs, f"{n} 張 review／done 的卡都附證據", f"{len(errs)}/{n} 張卡缺證據")


@check
def handoff(ctx: Ctx) -> Result:
    """previous 有值的卡：owner 有值且和 previous 不同。"""
    errs: list[str] = []
    n = 0
    for rel in card_files(ctx):
        fm, _ = card_parts(ctx, rel)
        prev = fm.get("previous", "")
        if not prev:
            continue
        n += 1
        if not fm.get("owner"):
            errs.append(f"{rel}：previous {prev} 但 owner 是空的")
        elif fm["owner"] == prev:
            errs.append(f"{rel}：owner 與 previous 同為 {prev}")
    return result("handoff", errs, f"交棒中的卡 {n} 張都對", f"{len(errs)} 張卡交棒欄位不對")


def git_blobs(ctx: Ctx, names: list[str]) -> dict[str, bytes]:
    """One git cat-file --batch call for object names (e.g. HEAD:<path>, :<path>); missing ones are left out."""
    names = [n for n in names if "\n" not in n]
    if not names or not (ctx.root / ".git").exists():
        return {}
    try:
        r = subprocess.run(["git", "-C", str(ctx.root), "cat-file", "--batch"],
                           input="".join(n + "\n" for n in names).encode("utf-8"), capture_output=True, timeout=120)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return {}
    buf, pos, res = r.stdout, 0, {}
    for n in names:
        nl = buf.find(b"\n", pos)
        if nl < 0:
            break
        head = buf[pos:nl].split()
        pos = nl + 1
        if len(head) != 3 or head[1] != b"blob":
            continue
        size = int(head[2])
        res[n] = buf[pos:pos + size]
        pos += size + 1
    return res


def decision_lines(data: bytes | None) -> list[str]:
    if data is None:
        return []
    text = data.decode("utf-8", errors="replace")
    by = {t: body for t, _, body in sections(body_after_front_matter(text))}
    return [ln.rstrip() for ln in by.get("Decisions", []) if ln.strip()]


@check
def decisions_append(ctx: Ctx) -> Result:
    """卡的 Decisions 只加不改：暫存區對 HEAD，舊行不見了列 WARN；card.py trim 搬進 cards/history/_<卡檔名> 的新增行不算。"""
    name = "decisions-append"
    if ctx.git("rev-parse", "--verify", "-q", "HEAD") is None:
        return Result(name, SKIP, "沒有 git 或還沒有提交")
    out = ctx.git("diff", "--cached", "--name-only", "--no-renames", "--no-ext-diff", "-z", "HEAD") or ""
    changed = {f for f in out.split("\0") if f}
    cards = [rel for rel in card_files(ctx) if rel in changed]
    if not cards:
        return Result(name, OK, "暫存區沒有改動的卡")
    hist_dir = ctx.cfg["card"]["dirs"][0] + "history/_"
    want = []
    for rel in cards:
        h = hist_dir + PurePosixPath(rel).name
        want += [f"HEAD:{rel}", f":{rel}", f"HEAD:{h}", f":{h}"]
    blobs = git_blobs(ctx, want)
    errs: list[str] = []
    for rel in cards:
        h = hist_dir + PurePosixPath(rel).name
        if f"HEAD:{rel}" not in blobs or f":{rel}" not in blobs:
            continue  # new card, or deleted from the index
        gone = Counter(decision_lines(blobs[f"HEAD:{rel}"])) - Counter(decision_lines(blobs[f":{rel}"]))
        moved = Counter(decision_lines(blobs.get(f":{h}"))) - Counter(decision_lines(blobs.get(f"HEAD:{h}")))
        for ln in (gone - moved).elements():
            errs.append(f"{rel}：Decisions 少了「{ln[:60]}」")
    bad = len({e.split("：")[0] for e in errs})
    return result(name, errs, f"改動的卡 {len(cards)} 張，Decisions 只加不改",
                  f"{bad}/{len(cards)} 張卡的 Decisions 有行遭刪或改，共 {len(errs)} 行", WARN)


@check
def reply_shape(ctx: Ctx) -> Result:
    """存下的最後回覆（跳過檔頭）：首行 HH:mm、行數（設定 common.reply.max_lines）；
    worker、reviewer 改照 common.reply.worker_final_max_lines 與 worker_final_regex；只統計。"""
    cfg = ctx.cfg
    limit = ctx.setting(cfg.get("reply_max_lines_setting"), cfg["reply_max_lines"])
    wlimit = ctx.setting(cfg.get("worker_final_lines_setting"), None)
    wpat = ctx.setting(cfg.get("worker_final_regex_setting"), None)
    try:
        wrx = re.compile(wpat) if isinstance(wpat, str) and wpat else None
    except re.error:
        wrx = None
    wroles = set(cfg.get("worker_reply_roles", []))
    files = sorted({p for g in cfg["reply_globs"] for p in ctx.root.glob(g) if p.is_file()})
    if not files:
        return Result("reply-shape", SKIP, "沒有存下的回覆（records/sessions、records/raw 的 *.last.md）")
    no_time, too_long, bad_form = [], [], []
    for p in files:
        text = p.read_text(encoding="utf-8", errors="replace")
        fm = parse_front_matter(text) or {}
        lines = [ln for ln in body_after_front_matter(text) if ln.strip()]
        rel = p.relative_to(ctx.root).as_posix()
        # role: front matter `role`, else the session name before "-" or the first digit (builder-L####, lead<N>)
        role = fm.get("role") or re.split(r"[-\d]", fm.get("session") or p.name.split(".")[0], maxsplit=1)[0]
        worker = role in wroles
        cap = wlimit if worker and isinstance(wlimit, int) else limit
        if not lines or not re.match(r"^\d{2}:\d{2}\b", lines[0].strip()):
            no_time.append(f"{rel}：首行不是 HH:mm")
        if isinstance(cap, int) and len(lines) > cap:
            too_long.append(f"{rel}：{len(lines)} 行（上限 {cap}）")
        if worker and wrx and lines and not all(wrx.search(ln.strip()) for ln in lines):
            bad_form.append(f"{rel}：不合 worker 最後回覆樣式")
    return Result("reply-shape", OK,
                  f"回覆 {len(files)} 份：首行缺 HH:mm {len(no_time)}、超過上限 {len(too_long)}、"
                  f"worker 樣式不合 {len(bad_form)}（只統計）", no_time + too_long + bad_form)


# ===== launch, schedule, machines =====

def dig(d, dotted: str):
    for k in dotted.split("."):
        if not isinstance(d, dict) or k not in d:
            return MISSING
        d = d[k]
    return d


@check
def launch_settings(ctx: Ctx) -> Result:
    """每個角色設定檔 JSON 可解析，有不停頓那組鍵值；lead、sub-lead 另有開、關 session 的 3 種放行規則。"""
    cfg = ctx.cfg
    files = sorted(ctx.root.glob(cfg["launch_settings_glob"]))
    if not files and not agent_layer_installed(ctx):
        return Result("launch-settings", SKIP, f"沒裝 Claude Code 層（{cfg['agent_layer_dir']}）")
    if not files:
        return Result("launch-settings", FAIL, f"沒有角色設定檔（{cfg['launch_settings_glob']}）")
    errs: list[str] = []
    for f in files:
        rel = f.relative_to(ctx.root).as_posix()
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            errs.append(f"{rel}：JSON 解析失敗 {e}")
            continue
        for key, want in cfg["launch_required"].items():
            got = dig(data, key)
            if got != want:
                errs.append(f"{rel}：{key} 應為 {json.dumps(want)}，現為 {'（缺）' if got is MISSING else json.dumps(got)}")
        role = f.name.split(".")[0]
        if role not in cfg["launch_allow_roles"]:
            continue  # only lead and sub-lead open and close sessions
        allow = "\n".join(as_list(dig(data, "autoMode.allow")) if dig(data, "autoMode.allow") is not MISSING else [])
        for kw in cfg["launch_allow_keywords"]:
            if kw not in allow:
                errs.append(f"{rel}：autoMode.allow 缺「{kw}」那條")
    return result("launch-settings", errs, f"{len(files)} 個角色設定檔都有不停頓設定", f"{len(errs)} 處不停頓設定缺漏")


def registered_schedules(val, machine: str) -> list[str] | None:
    if isinstance(val, dict):
        val = val.get(machine, [])
    if not isinstance(val, list):
        return None
    out = []
    for x in val:
        if isinstance(x, str):
            out.append(x)
        elif isinstance(x, dict):
            if x.get("machine") not in (None, machine):
                continue
            name = x.get("name") or x.get("task")
            if name:
                out.append(name)
    return out


def windows_tasks(prefix: str) -> list[str] | None:
    cmd = f"Get-ScheduledTask -TaskName '{prefix}*' -ErrorAction SilentlyContinue | ForEach-Object TaskName"
    for exe in ("pwsh", "powershell"):
        try:
            r = subprocess.run([exe, "-NoProfile", "-NonInteractive", "-Command", cmd], capture_output=True, timeout=60)
        except (FileNotFoundError, subprocess.TimeoutExpired):
            continue
        return [ln.strip() for ln in r.stdout.decode("utf-8", errors="replace").splitlines() if ln.strip()]
    return None


@check
def schedule(ctx: Ctx) -> Result:
    """這台機器上本系統建的排程（名字以 AI- 開頭）和設定 common.schedule.registered 一致；筆電最多 1 個。"""
    cfg = ctx.cfg
    if os.name != "nt":
        return Result("schedule", SKIP, "目前只查 Windows 排程")
    actual = windows_tasks(cfg["schedule_prefix"])
    if actual is None:
        return Result("schedule", SKIP, "找不到 PowerShell，無法列排程")
    errs: list[str] = []
    if len(actual) > cfg["laptop_max_schedules"]:
        errs.append(f"筆電有 {len(actual)} 個排程，上限 {cfg['laptop_max_schedules']}（mc-06）：{'、'.join(actual)}")
    reg = registered_schedules(ctx.setting(cfg["schedule_setting"]), "laptop")
    if reg is None:
        details = errs + [f"設定 {cfg['schedule_setting']} 不存在或格式不明；本機排程：{'、'.join(actual) or '無'}"]
        return Result("schedule", FAIL if errs else WARN, f"沒有登記清單；本機 {len(actual)} 個", details)
    for n in sorted(set(actual) - set(reg)):
        errs.append(f"{n}：本機有、沒登記")
    for n in sorted(set(reg) - set(actual)):
        errs.append(f"{n}：登記了、本機沒有")
    return result("schedule", errs, f"本機 {len(actual)} 個排程與登記一致", f"{len(errs)} 處排程與登記不一致")


@check
def machine_rules(ctx: Ctx) -> Result:
    """50_machines 底下每個機器夾有 rules.md，且含用途、shell、路徑、電源、更新 5 個小節。"""
    cfg = ctx.cfg
    base = ctx.root / cfg["machines_dir"]
    if not base.is_dir():
        return Result("machine-rules", FAIL, f"{cfg['machines_dir']} 不存在")
    machines = sorted(p for p in base.iterdir() if p.is_dir() and not p.name.startswith(("_", ".")))
    errs: list[str] = []
    for m in machines:
        rel = f"{cfg['machines_dir']}{m.name}/rules.md"
        text = ctx.text(rel)
        if text is None:
            errs.append(f"{rel}：不存在")
            continue
        heads = [ln.lstrip("#").strip().lower() for ln in unfenced(text.splitlines()) if re.match(r"^#{2,4} ", ln)]
        # each entry is "中|English": either name in a heading satisfies it
        miss = [s.split("|")[0] for s in cfg["machine_sections"]
                if not any(a.lower() in h for a in s.split("|") for h in heads)]
        if miss:
            errs.append(f"{rel}：缺小節 {'、'.join(miss)}")
    return result("machine-rules", errs, f"{len(machines)} 台機器規則齊全", f"{len(errs)} 台機器規則不齊")


# ===== engineering (regex scans; WARN list, scope 30_tools and 10_agents; --projects adds projects) =====

def eng_files(ctx: Ctx, exts: set[str] | None = None) -> list[str]:
    cfg = ctx.cfg
    prefixes = list(cfg["eng_scan_prefixes"]) + ([cfg["eng_projects_prefix"]] if ctx.projects else [])
    exts = exts if exts is not None else set(cfg["code_exts"])
    return [r for r in ctx.scoped() if under(r, prefixes) and PurePosixPath(r).suffix.lower() in exts
            and not third_party(ctx, r)]


def in_tests(rel: str) -> bool:
    return "tests" in rel.split("/")[:-1]


def regex_scan(ctx: Ctx, name: str, files: list[str], pats: list[re.Pattern], what: str) -> Result:
    hits: list[str] = []
    for rel in files:
        for lineno, ln in enumerate((ctx.text(rel) or "").splitlines(), 1):
            m = next((p.search(ln) for p in pats if p.search(ln)), None)
            if m:
                hits.append(f"{rel}:{lineno} {m.group(0)[:50]}")
    return result(name, hits, f"{len(files)} 檔沒有{what}", f"{len({h.split(':')[0] for h in hits})} 檔 {len(hits)} 處{what}",
                  status=WARN)


ABS_STR = re.compile(r"""["'](?:[A-Za-z]:[\\/]|/home/|/Users/)""")


@check
def ar_dep_direction(ctx: Ctx) -> Result:
    """components 底下的程式不引用 30_workspace、30_projects。"""
    files = [r for r in eng_files(ctx) if r.startswith("20_shared/30_tools/components/")]
    return regex_scan(ctx, "ar-dep-direction", files, [re.compile(r"30_workspace|30_projects")], "引用專案")


@check
def co_header(ctx: Ctx) -> Result:
    """程式檔前 10 行有用途、用法、結束碼（Purpose:、Usage:、Exit codes: 或 用途、用法、結束碼）。"""
    keys = [("Purpose:", "用途"), ("Usage:", "用法"), ("Exit codes:", "結束碼")]
    files = [r for r in eng_files(ctx) if not in_tests(r) and PurePosixPath(r).name not in ("__init__.py", "conftest.py")]
    bad: list[str] = []
    for rel in files:
        head = "\n".join((ctx.text(rel) or "").splitlines()[:10])
        miss = [k[1] for k in keys if not any(x in head for x in k)]
        if miss:
            bad.append(f"{rel}：缺 {'、'.join(miss)}")
    return result("co-header", bad, f"{len(files)} 個程式檔檔頭齊全", f"{len(bad)}/{len(files)} 個程式檔檔頭缺項", status=WARN)


@check
def co_no_abs_path(ctx: Ctx) -> Result:
    """程式檔（tests 除外）的字串不以磁碟代號、/home/、/Users/ 開頭。"""
    allow = ctx.cfg.get("co_abs_path_allow", [])
    files = [r for r in eng_files(ctx) if not in_tests(r) and PurePosixPath(r).suffix not in (".bat", ".cmd")
             and not path_match(r, allow)]
    return regex_scan(ctx, "co-no-abs-path", files, [ABS_STR], "寫死絕對路徑")


@check
def co_bat_ascii(ctx: Ctx) -> Result:
    """.bat、.cmd 只用 ASCII。"""
    bad = []
    files = [r for r in ctx.scoped() if PurePosixPath(r).suffix.lower() in (".bat", ".cmd")
             and not under(r, ctx.cfg["text_exempt_prefixes"]) and not third_party(ctx, r)]
    for rel in files:
        data = ctx.raw(rel) or b""
        if any(b > 127 for b in data):
            bad.append(rel)
    return result("co-bat-ascii", bad, f"{len(files)} 個 .bat／.cmd 都是 ASCII", f"{len(bad)} 個 .bat／.cmd 含非 ASCII")


@check
def te_no_real_path(ctx: Ctx) -> Result:
    """tests 的程式不用真路徑：磁碟代號開頭的字串、/home/、/Users/、Path.home()、expanduser(、40_identity。"""
    allow = ctx.cfg.get("te_real_path_allow", [])
    files = [r for r in eng_files(ctx) if in_tests(r) and "/tests/smoke/" not in r and not path_match(r, allow)]
    pats = [ABS_STR, re.compile(r"Path\.home\(\)|expanduser\(|40_identity")]
    return regex_scan(ctx, "te-no-real-path", files, pats, "用到真路徑")


@check
def fe_no_external(ctx: Ctx) -> Result:
    """.html、.css 不載入外部的 script、link、iframe、@import、url()。"""
    files = eng_files(ctx, {".html", ".htm", ".css"})
    ext = r"""["']?(?:https?:)?//"""
    pats = [re.compile(r"<(?:script|iframe)\b[^>]*\bsrc\s*=\s*" + ext, re.I),
            re.compile(r"<link\b[^>]*\bhref\s*=\s*" + ext, re.I),
            re.compile(r"@import\s+(?:url\()?" + ext, re.I), re.compile(r"url\(\s*" + ext, re.I)]
    return regex_scan(ctx, "fe-no-external", files, pats, "外部載入")


INNER_HTML = [re.compile(r"""\.(?:innerHTML|outerHTML)\s*\+?=(?!=)(?!\s*(['"`])\1\s*(?:;|$))"""),
              re.compile(r"\binsertAdjacentHTML\s*\("), re.compile(r"\bdocument\.write(?:ln)?\s*\(")]


@check
def fe_no_innerhtml(ctx: Ctx) -> Result:
    """.html、.htm、.js、.mjs（tests 除外）不把內容塞進 innerHTML、outerHTML、insertAdjacentHTML、document.write；清成空字串不算。首期只 WARN。"""
    files = [r for r in eng_files(ctx, {".html", ".htm", ".js", ".mjs"}) if not in_tests(r)]
    return regex_scan(ctx, "fe-no-innerhtml", files, INNER_HTML, "用 innerHTML 類寫法塞內容")


@check
def be_loopback_only(ctx: Ctx) -> Result:
    """bind、listen、serve、run、*Server 類呼叫不綁全部介面：主機不給空字串或 0.0.0.0；host= 與 --host、--bind 同。"""
    files = [r for r in eng_files(ctx) if not in_tests(r)]
    any_host = r"""(?:""|''|["']0\.0\.0\.0["'])"""
    call = r"\b(?:bind|listen|serve|run|create_server|start_server|make_server|\w*Server)\s*\("
    # only bind-like calls: a plain ("", x) tuple elsewhere is a default value, not an address (K26)
    pats = [re.compile(call + r"\s*\(?\s*" + any_host), re.compile(call + r"""[^)]*["']0\.0\.0\.0["']"""),
            re.compile(r"\bhost\s*=\s*" + any_host), re.compile(r"--(?:host|bind)[ =]0\.0\.0\.0")]
    return regex_scan(ctx, "be-loopback-only", files, pats, "綁到全部介面")


def setting_at_pattern(at: str) -> str | None:
    """where.at to an fnmatch pattern: drop the trailing （note）, <placeholder> -> *; None when not a path."""
    at = re.sub(r"（[^）]*）\s*$", "", at or "").strip().rstrip("/")
    if not at or "/" not in at and "." not in at or re.search(r"\s", at):
        return None
    return re.sub(r"<[^>]*>", "*", at)


@check
def settings_planned_used(ctx: Ctx) -> Result:
    """設定 status planned，但 where.at 指的程式（tests 除外）已寫到這個 id：多半已落實，status 要改 applied（K11；只列 WARN，不改設定）。"""
    prefix = ctx.cfg["settings_tables_prefix"]
    exts = set(ctx.cfg["code_exts"])
    vf = ctx.versioned()
    code = [r for r in vf if PurePosixPath(r).suffix.lower() in exts and not in_tests(r)
            and not third_party(ctx, r) and ctx.readable(r)]
    hits: list[str] = []
    n = 0
    for rel in vf:
        if not (rel.startswith(prefix) and rel.endswith(".json")):
            continue
        try:
            entries = json.loads(ctx.text(rel) or "{}").get("entries", [])
        except (ValueError, AttributeError):
            continue
        for e in entries:
            if not isinstance(e, dict) or e.get("status") != "planned" or not e.get("id"):
                continue
            n += 1
            sid = e["id"]
            pats = [p for w in (e.get("where") or []) if isinstance(w, dict)
                    for p in [setting_at_pattern(str(w.get("at") or ""))] if p]
            used = [r for r in code if any(fnmatch.fnmatchcase(r, p) or fnmatch.fnmatchcase(r, p + "/*") for p in pats)
                    and sid in (ctx.text(r) or "")]
            if used:
                hits.append(f"{sid}：{used[0]}" + (f" 等 {len(used)} 檔" if len(used) > 1 else ""))
    return result("settings-planned-used", hits, f"{n} 筆 planned 設定的 where.at 程式都沒讀到該 id",
                  f"{len(hits)}/{n} 筆 planned 設定已有程式讀它", status=WARN)


@check
def dl_pinned_deps(ctx: Ctx) -> Result:
    """requirements*.txt 每行有 ==；package.json 的版本不用 ^ ~ * > < latest。"""
    prefixes = list(ctx.cfg["eng_scan_prefixes"]) + ([ctx.cfg["eng_projects_prefix"]] if ctx.projects else [])
    bad: list[str] = []
    n = 0
    for rel in ctx.scoped():
        name = PurePosixPath(rel).name
        if not under(rel, prefixes) or third_party(ctx, rel):
            continue
        if re.fullmatch(r"requirements.*\.txt", name):
            n += 1
            for lineno, ln in enumerate((ctx.text(rel) or "").splitlines(), 1):
                s = ln.split("#")[0].strip()
                if s and not s.startswith("-") and "==" not in s:
                    bad.append(f"{rel}:{lineno} {s}")
        elif name == "package.json":
            n += 1
            try:
                data = json.loads(ctx.text(rel) or "{}")
            except ValueError:
                bad.append(f"{rel}：JSON 解析失敗")
                continue
            for sec in ("dependencies", "devDependencies", "optionalDependencies"):
                for pkg, ver in (data.get(sec) or {}).items():
                    if isinstance(ver, str) and (ver[:1] in "^~*><" or ver in ("latest", "")):
                        bad.append(f"{rel}：{pkg} {ver}")
    return result("dl-pinned-deps", bad, f"{n} 個依賴檔都鎖版本", f"{len(bad)} 個依賴沒鎖版本", status=WARN)


@check
def dl_commit_msg(ctx: Ctx) -> Result:
    """提交訊息首行 <類型>:<範圍>-<改了什麼>（commit-msg 階段查訊息檔；平時查最後 1 筆提交）。"""
    if ctx.commit_msg is not None:
        try:
            first = next((ln.strip() for ln in ctx.commit_msg.read_text(encoding="utf-8", errors="replace").splitlines()
                          if ln.strip() and not ln.startswith("#")), "")
        except OSError as e:
            return Result("dl-commit-msg", FAIL, f"讀不到訊息檔：{e}")
        status = FAIL
    else:
        first = (ctx.git("log", "-1", "--format=%s") or "").strip()
        if not first:
            return Result("dl-commit-msg", SKIP, "還沒有提交")
        status = WARN
    if re.match(ctx.cfg["commit_msg_pattern"], first):
        return Result("dl-commit-msg", OK, f"首行合格式：{first[:60]}")
    return Result("dl-commit-msg", status, f"首行不合 <類型>:<範圍>-<改了什麼>：{first[:60]}")


# ===== external tools =====

def run_tool(ctx: Ctx, name: str) -> Result:
    spec = ctx.cfg["tools"][name]
    path = ctx.root / spec["path"]
    if not path.is_file():
        return Result(name, SKIP, f"{spec['path']} 還不存在")
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    statuses: list[str] = []
    summaries: list[str] = []
    details: list[str] = []
    for args in spec["runs"]:
        label = " ".join(args)
        try:
            r = subprocess.run([sys.executable, "-X", "utf8", str(path), *args], capture_output=True,
                               cwd=str(ctx.root), timeout=300, env=env)
        except subprocess.TimeoutExpired:
            statuses.append(FAIL)
            summaries.append(f"{label} 逾時 300s")
            details.append(f"{label}：逾時 300s")
            continue
        lines = [ln.rstrip() for ln in (r.stdout + r.stderr).decode("utf-8", errors="replace").splitlines() if ln.strip()]
        last = lines[-1].strip() if lines else "（沒有輸出）"
        flagged = [f"{label}：{ln.strip()}" for ln in lines if re.search(r"\b(FAIL|WARN|STOP)\b", ln)]
        stale = [m for m in spec.get("fail_if", []) if any(m in ln for ln in lines)]
        if r.returncode != 0 or stale:
            statuses.append(FAIL)
            details += flagged or [f"{label}：{ln}" for ln in lines[-5:]]
            summaries.append(f"{label} 結束碼 {r.returncode}：{last[:100]}")
        elif flagged:
            statuses.append(WARN)
            details += flagged
            summaries.append(last[:100])
        else:
            statuses.append(OK)
            summaries.append(last[:100])
    st = FAIL if FAIL in statuses else WARN if WARN in statuses else OK
    n = len(summaries)
    if st == OK:
        summary = summaries[0] if n == 1 else f"{n} 次都 OK"
    else:
        bad = [s for s, x in zip(summaries, statuses) if x != OK]
        summary = bad[0] if n == 1 else f"{n} 次中 {len(bad)} 次有狀況：" + "；".join(bad)[:200]
    return Result(name, st, summary, details)


@check
def denylist(ctx: Ctx) -> Result:
    """呼叫 cli/denylist/denylist.py check：禁止清單與各家權限設定一致；沒裝 Claude Code 層時無設定檔可比，SKIP。"""
    if not agent_layer_installed(ctx):
        return Result("denylist", SKIP, f"沒裝 Claude Code 層（{ctx.cfg['agent_layer_dir']}），設定檔不比對")
    return run_tool(ctx, "denylist")


@check
def bundles(ctx: Ctx) -> Result:
    """呼叫 cli/bundle/bundle.py <組合> --check：6 種組合的字數不超過上限。"""
    return run_tool(ctx, "bundles")


@check
def bundle_triggers(ctx: Ctx) -> Result:
    """派卡角色的開場包（config bundle_triggers.groups）：每份規章不是開場就給（core、partial、brief、type_core），就是 on_demand 有觸發點（寫到該檔或該卷資料夾）。"""
    c = ctx.cfg["bundle_triggers"]
    text = ctx.text(c["table"])
    if text is None:
        return Result("bundle-triggers", SKIP, f"沒有 {c['table']}")
    try:
        table = json.loads(text)
    except ValueError as e:
        return Result("bundle-triggers", FAIL, f"{c['table']} 不是合法 JSON：{e}")
    vols = table.get("volumes", {})
    rules: list[tuple[str, str, str]] = []  # (vol, folder, stem)
    for vol, folder in vols.items():
        d = ctx.root / c["rule_root"] / folder
        if d.is_dir():
            rules += [(vol, folder, f.stem) for f in sorted(d.glob("*.md")) if f.stem.lower() != "readme"]
    hits, n = [], 0
    for g in c["groups"]:
        b = table.get("combos", {}).get(g)
        if not isinstance(b, dict):
            hits.append(f"{g}：bundles.json 沒有這組")
            continue
        refs = [*b.get("core", []), *b.get("brief", []), *(x.get("rule", "") for x in b.get("partial", []))]
        refs += [r for v in (b.get("type_core") or {}).values() for r in v]
        given = set()
        for r in refs:
            vol, _, name = str(r).partition("/")
            given |= {(vol, s) for v2, _, s in rules if v2 == vol and name in ("*", s)}
        od = "\n".join(b.get("on_demand", [])).replace("\\\\", "/").replace("\\", "/")
        for vol, folder, stem in rules:
            n += 1
            if (vol, stem) in given:
                continue
            # the file itself, or the whole volume folder (path ending right after the folder)
            if f"{folder}/{stem}.md" in od or re.search(rf"{re.escape(c['rule_root'])}/{re.escape(folder)}/(?![\w.-])", od):
                continue
            hits.append(f"{g}：{vol}/{stem} 開場沒給，on_demand 也沒觸發點")
    return result("bundle-triggers", hits, f"{len(c['groups'])} 組 {n} 份規章都有給或有觸發點",
                  f"{len(hits)} 份規章沒有觸發點：加進 brief，或在 on_demand 寫到該檔／該卷資料夾", status=WARN)


@check
def source_card(ctx: Ctx) -> Result:
    """呼叫 cli/library/library.py check：來源卡必填欄、原檔雜湊、檢查期。"""
    return run_tool(ctx, "source-card")


@check
def library_index(ctx: Ctx) -> Result:
    """呼叫 cli/library/library.py index（乾跑）：index.md 是程式產生的最新版。"""
    return run_tool(ctx, "library-index")


def today():
    """Separate so tests can pin the date."""
    return datetime.now().date()


@check
def recheck_due(ctx: Ctx) -> Result:
    """未結案的卡裡「YYYY-MM-DD 回查」到期（今天或更早）列 WARN；Decisions、Log 不掃（PR9）。"""
    c = ctx.cfg["recheck_due"]
    closed = set(ctx.cfg["scratch_stale"]["closed_status"])
    pat = re.compile(c["pattern"])
    skip = set(c["skip_sections"])
    now = today()
    hits, n = [], 0
    for rel in card_files(ctx):
        text = ctx.text(rel)
        if text is None or (parse_front_matter(text) or {}).get("status", "") in closed:
            continue
        n += 1
        lines = body_after_front_matter(text)
        for title, start, body in sections(lines):
            if title in skip:
                continue
            for i, ln in enumerate(body):
                for m in pat.finditer(ln):
                    try:
                        due = datetime.strptime(m.group(1), "%Y-%m-%d").date()
                    except ValueError:
                        continue
                    if due <= now:
                        hits.append(f"{rel} {title} 段：{m.group(0)}（{ln.strip()[:80]}）")
    return result("recheck-due", hits, f"{n} 張未結案的卡沒有到期的回查",
                  f"{len(hits)} 處回查已到期：回查後改寫或刪掉日期", status=WARN)


def commit_changes(ctx: Ctx, limit: int) -> list[tuple[str, list[str]]] | None:
    """[(label, changed paths)]: the staged set under --staged, else the last `limit` non-merge commits."""
    if ctx.staged:
        return [("暫存區", ctx.staged_paths())]
    out = ctx.git("log", f"-n{limit}", "--no-merges", "--name-only", "--format=@@%h")
    if out is None:
        return None
    res: list[tuple[str, list[str]]] = []
    for ln in out.splitlines():
        if ln.startswith("@@"):
            res.append((ln[2:], []))
        elif ln.strip() and res:
            res[-1][1].append(ln.strip())
    return res


@check
def readme_drift(ctx: Ctx) -> Result:
    """同一提交改了工具夾的程式（tests/ 除外）、同夾 README.md 沒改，列 WARN（BE5）；之後的提交改過該 README 就不列；看最近 N 個提交，--precommit 看暫存區。"""
    c = ctx.cfg["readme_drift"]
    commits = commit_changes(ctx, int(c["commits"]))
    if commits is None:
        return Result("readme-drift", SKIP, "沒有 git")
    exts = tuple(c["code_exts"])
    # entries without a reason, or with a hash under 7 chars (would match many commits), are not honoured
    ignore = [h for h, why in c.get("ignore_commits", {}).items() if str(why).strip() and len(h) >= 7]
    hits = []
    caught_up: set[str] = set()  # tools whose README a newer commit already updated
    for label, paths in commits:  # newest first
        if any(label.startswith(h) or h.startswith(label) for h in ignore):
            continue
        code, docs = set(), set()
        for p in paths:
            for pre in c["tool_prefixes"]:
                if not p.startswith(pre):
                    continue
                parts = p[len(pre):].split("/")
                if len(parts) < 2:
                    continue
                tool = pre + parts[0]
                if parts[-1] == "README.md" and len(parts) == 2:
                    docs.add(tool)
                elif p.endswith(exts) and "tests" not in parts[1:-1]:
                    code.add(tool)
        for tool in sorted(code - docs - caught_up):
            if (ctx.root / tool / "README.md").is_file():
                hits.append(f"{label}：改了 {tool}/ 的程式，{tool}/README.md 沒改")
        caught_up |= docs
    return result("readme-drift", hits, f"{len(commits)} 個提交沒有程式改了、README 沒改的工具夾",
                  f"{len(hits)} 處程式改了、README 沒改：確認用法、參數、結束碼是否要更新", status=WARN)


# ---------- warn ratchet (AB12) ----------

def warn_counts(results: list[Result], skip: list[str] = ()) -> dict[str, int]:
    return {r.name: max(len(r.details), 1) for r in results if r.status == WARN and r.name not in skip}


def warn_ratchet(ctx: Ctx, results: list[Result], save: bool) -> Result:
    """Compare WARN detail counts with the baseline file; --save-baseline writes the current counts."""
    p = ctx.root / ctx.cfg["warn_baseline"]
    # checks that only look at changed files vary with the work tree, so they stay out of the baseline
    now = warn_counts(results, ctx.cfg.get("warn_ratchet_skip", []))
    old = None
    if p.is_file():
        try:
            old = json.loads(p.read_text(encoding="utf-8"))
        except ValueError:
            old = None
    if save:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(dict(sorted(now.items())), ensure_ascii=False, indent=2) + "\n",
                     encoding="utf-8", newline="\n")
    saved = f"；已寫基準 {ctx.cfg['warn_baseline']}（{len(now)} 項）" if save else ""
    if not isinstance(old, dict):
        if save:
            return Result("warn-ratchet", OK, "已建 WARN 基準" + saved)
        return Result("warn-ratchet", SKIP, f"沒有可讀的基準 {ctx.cfg['warn_baseline']}（--save-baseline 建）")
    up = [f"{k}：{old.get(k, 0)} → {v}" for k, v in sorted(now.items()) if v > old.get(k, 0)]
    if up:
        return Result("warn-ratchet", WARN, f"{len(up)} 項 WARN 比基準多（只降不升）：先修，或確認後 --save-baseline" + saved, up)
    down = sum(1 for k, v in old.items() if now.get(k, 0) < v)
    return Result("warn-ratchet", OK, f"WARN 沒有比基準多；{down} 項減少（--save-baseline 更新基準）" + saved)


# ---------- secrets before external send (PR15) ----------

def scan_secrets(root: Path, cfg: dict, paths: list[str]) -> int:
    """Run gitleaks on files, folders or stdin ("-") before sending them outside; no own scanner."""
    exe = shutil.which("gitleaks")
    if exe is None:
        print(f"[{TOOL}] STOP 找不到 gitleaks（登記在 tools.external）；沒掃，不要送；{HINT_MARK}裝 gitleaks 並放進 PATH 後重跑")
        return 1  # co-04: refused before scanning anything
    conf = root / cfg["gitleaks_config"]
    base = [exe, "--no-banner", "--redact", "--exit-code", "1", "--log-level", "warn", "-v"]
    if conf.is_file():
        base += ["--config", str(conf)]
    found = 0
    for item in paths:
        if item == "-":
            r = subprocess.run([exe, "stdin", *base[1:]], input=sys.stdin.buffer.read(), capture_output=True, timeout=300)
            label = "stdin"
        else:
            p = Path(item)
            p = p if p.is_absolute() else Path.cwd() / p
            print(f"[{TOOL}] OK 掃 {p}")
            if not p.exists():
                print(f"[{TOOL}] FAIL 不存在：{p}；{HINT_MARK}改給存在的檔或夾，或用 - 從 stdin 送")
                return 1
            r = subprocess.run([exe, "dir", *base[1:], str(p)], capture_output=True, timeout=300)
            label = str(p)
        text = (r.stdout + r.stderr).decode("utf-8", errors="replace")
        if r.returncode == 1:
            found += 1
            print(f"[{TOOL}] WARN {label} 疑似有機密：拿掉該值再送；真金鑰報使用者換（data/secrets）")
            for ln in text.splitlines():
                if ln.strip().startswith(("Finding:", "RuleID:", "File:", "Line:")):
                    print(f"    {ln.strip()}")
        elif r.returncode != 0:
            print(f"[{TOOL}] FAIL gitleaks 結束碼 {r.returncode}：{text.strip()[:200]}；{HINT_MARK}照錯誤訊息修參數或 gitleaks 安裝後重跑")
            return 2
    status = "WARN" if found else "OK"
    print(f"[{TOOL}] {status} 送外部前掃機密：{len(paths)} 項中 {found} 項有疑似機密")
    return 1 if found else 0


# ---------- sync registry ----------

def sync_registry(ctx: Ctx, apply: bool) -> int:
    data, err = load_registry(ctx)
    if err:
        print(f"[{TOOL}] FAIL {err}；{HINT_MARK}{REGISTRY_HINT}")
        return 1
    marks, bare = collect_markers(ctx)
    changed = 0
    names = set()
    for e in data["entries"]:
        name = e.get("name")
        if e.get("marker_exempt") and name not in marks:
            continue  # cited only in prose on purpose; keep its hand-written rules
        names.add(name)
        new = sorted(marks.get(name, {}).get("rules", set()), key=natural_key)
        old = as_list(e.get("rules"))
        if new != old:
            changed += 1
            print(f"[{TOOL}] OK {name}：rules {old} → {new}")
            e["rules"] = new
    missing = sorted(n for n in marks if n not in names)
    for n in missing:
        m = marks[n]
        print(f"[{TOOL}] WARN 標了但沒登記：{'／'.join(sorted(m['kind']))}: {n}（"
              f"{'、'.join(sorted(m['rules'], key=natural_key)) or '—'}；{'、'.join(sorted(m['files']))}）")
    for b in bare:
        print(f"[{TOOL}] WARN {b}")
    unref = [n for n in sorted(names) if n not in marks]
    if unref:
        print(f"[{TOOL}] WARN 登記了但沒有條文引用：{'、'.join(unref)}")
    if apply and changed:
        p = ctx.root / ctx.cfg["registry"]
        p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    mode = "已寫入" if apply else "乾跑（加 --apply 才寫入）"
    print(f"[{TOOL}] {'WARN' if missing else 'OK'} 同步登記表：改 {changed} 筆，{mode}；標了但沒登記 {len(missing)} 個")
    return 0


# ---------- main ----------

def rel_args(root: Path, files: list[str]) -> list[str]:
    out = []
    for f in files:
        p = Path(f)
        p = p if p.is_absolute() else Path.cwd() / p
        try:
            out.append(p.resolve().relative_to(root.resolve()).as_posix())
        except ValueError:
            continue
    return out


RUN_LOG_FILES_CAP = 50


def log_run(ctx: Ctx, a, results: list[Result], counts: dict[str, int]) -> None:
    """Append 1 JSON line per run (W1044 R1); a write failure goes to stderr only so stdout stays parseable."""
    rel = ctx.cfg.get("run_log")
    if not rel:
        return
    files = sorted(ctx.files) if ctx.files is not None else None
    rec = {
        "ts": datetime.now().isoformat(timespec="seconds"),
        "mode": "precommit" if a.precommit else ("commit-msg" if a.commit_msg else ("full" if not (a.only or a.files or a.paths) else "partial")),
        "checks": {r.name: r.status for r in results},
        "counts": counts,
        "files": files if files is None else files[:RUN_LOG_FILES_CAP],
        "files_total": None if files is None else len(files),
    }
    p = ctx.root / rel
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except OSError as e:
        print(f"[{TOOL}] WARN 執行紀錄寫不進 {rel}：{e}", file=sys.stderr)


def main(argv: list[str] | None = None, root: Path | None = None, cfg: dict | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="check.py", description="AI 一致性檢查")
    ap.add_argument("--only", action="append", default=[], help="只跑這幾項（逗號分隔或重複給）")
    ap.add_argument("--strict", action="store_true", help="WARN 也算 FAIL")
    ap.add_argument("--json", action="store_true", help="輸出 JSON")
    ap.add_argument("--list", action="store_true", help="列出全部檢查項")
    ap.add_argument("--precommit", action="store_true", help="只跑提交前的子集（config.json 的 precommit_checks）；內容讀暫存區，不給檔＝查暫存區有增改的檔")
    ap.add_argument("--all-details", "--all", dest="all_details", action="store_true",
                    help="細項全列（預設每項最多 30 行；只跑 1 項時全列，stale-paths 例外：最多 5 行）")
    ap.add_argument("--verbose", "-v", action="store_true", help="OK、SKIP 的項與 WARN 的細項也印（預設只印 WARN 標題、FAIL 與細項、總計；--only 也印 WARN 細項）")
    ap.add_argument("--sync-registry", action="store_true", help="把條文標記的條號回填登記表的 rules 欄")
    ap.add_argument("--apply", action="store_true", help="配 --sync-registry：實際寫入")
    ap.add_argument("--projects", action="store_true", help="工程類檢查連 30_workspace/30_projects 一起掃")
    ap.add_argument("--commit-msg", help="提交訊息檔（pre-commit 的 commit-msg 階段）；只跑 dl-commit-msg")
    ap.add_argument("--paths", nargs="+", metavar="檔或夾", help="banned-words 改掃這些檔或夾（夾內或夾外皆可）；只跑 banned-words")
    ap.add_argument("--save-baseline", action="store_true", help="全量跑完把各項 WARN 細項數寫進基準檔（config.json 的 warn_baseline）")
    ap.add_argument("--secrets", nargs="+", metavar="檔或夾或-", help="送外部前用 gitleaks 掃這些檔、夾或 stdin（-）；只做這件")
    ap.add_argument("files", nargs="*", help="只查這些檔（pre-commit 傳入）；不給＝全夾")
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:  # argparse exits 2 on bad args; co-04 wants 1
        return 1 if e.code == 2 else (e.code or 0)
    if a.commit_msg:
        a.only = a.only or ["dl-commit-msg"]
    if a.paths:
        a.only = a.only or ["banned-words"]
    if a.list:
        for n, fn in CHECKS.items():
            print(f"{n}\t{(fn.__doc__ or '').strip()}")
        return 0
    root = root or find_root(HERE)
    if root is None:
        print(f"[{TOOL}] FAIL 找不到根（同時有 10_rulebook 與 20_shared 的夾）；{HINT_MARK}在 repo 內的 check.py 執行，或確認這 2 個夾都在")
        return 1
    cfg = cfg or load_config()
    if a.secrets:
        return scan_secrets(root, cfg, a.secrets)
    names = [n.strip() for o in a.only for n in o.split(",") if n.strip()]
    if a.save_baseline and (names or a.files or a.precommit):
        print(f"[{TOOL}] FAIL --save-baseline 只配全量跑；{HINT_MARK}拿掉 --only、--precommit 與檔名再跑")
        return 1
    if a.precommit:
        names = names or list(cfg["precommit_checks"])
    unknown = [n for n in names if n not in CHECKS]
    if unknown:
        print(f"[{TOOL}] FAIL 沒有這項檢查：{'、'.join(unknown)}；{HINT_MARK}用 --list 列出的名字")
        return 1
    ctx = Ctx(root, cfg, rel_args(root, a.files) if a.files else None)
    ctx.projects = a.projects
    ctx.commit_msg = Path(a.commit_msg) if a.commit_msg else None
    if a.precommit and (root / ".git").exists():
        ctx.staged = True
        if ctx.files is None:
            ctx.files = set(ctx.staged_paths())
    ctx.banned_paths = a.paths or None
    if a.sync_registry:
        return sync_registry(ctx, a.apply)
    results: list[Result] = []
    for n in names or list(CHECKS):
        try:
            r = CHECKS[n](ctx)
        except Exception as e:  # one broken check must not hide the rest
            r = Result(n, FAIL, f"檢查本身出錯：{type(e).__name__}: {e}；{HINT_MARK}{CRASH_HINT}")
        if a.strict and r.status == WARN and r.name not in cfg.get("strict_keep_warn", []):
            r = Result(r.name, FAIL, "（strict）" + r.summary, r.details)
        results.append(with_hint(r))
    if not (names or a.files or a.precommit):
        results.append(warn_ratchet(ctx, results, a.save_baseline))
    counts = {s: sum(r.status == s for r in results) for s in (OK, WARN, FAIL, SKIP)}
    final = FAIL if counts[FAIL] else (WARN if counts[WARN] else OK)
    log_run(ctx, a, results, counts)
    summary = f"共 {len(results)} 項：OK {counts[OK]}、WARN {counts[WARN]}、FAIL {counts[FAIL]}、SKIP {counts[SKIP]}"
    if a.json:
        print(json.dumps({"results": [r.__dict__ for r in results], "status": final, "summary": summary},
                         ensure_ascii=False, indent=2))
    else:
        single = len(results) == 1
        cap = None if (a.all_details or single) else DETAIL_CAP
        for r in results:
            if not a.verbose and r.status not in (WARN, FAIL):
                continue
            print(f"[{TOOL}] {r.status} {r.name}：{r.summary}")
            if r.status == FAIL or (a.verbose or a.only) and (r.status == WARN or single):
                rcap = cap if a.all_details or r.name not in SHORT_CAP else min(SHORT_CAP[r.name], cap or SHORT_CAP[r.name])
                shown = r.details if rcap is None else r.details[:rcap]
                for d in shown:
                    print(f"    {d}")
                if len(shown) < len(r.details):
                    how = f"--only {r.name} --all" if r.name in SHORT_CAP else f"--only {r.name}"
                    print(f"    …其餘 {len(r.details) - len(shown)} 筆，共 {len(r.details)} 筆（{how} 看全部）")
        print(f"[{TOOL}] {final} {summary}")
    return 1 if counts[FAIL] else 0


if __name__ == "__main__":
    sys.exit(main())
