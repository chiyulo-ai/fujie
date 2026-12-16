"""run-tests 用途：找出全夾的測試並依序跑（pytest 以夾為 1 組；*.test.mjs 用 node；*.test.ps1 用 pwsh）。
用法：python run_tests.py [--projects] [--filter <路徑子字串>] [--timeout <秒>] [--jobs <組數>] [--list] [--json]
結束碼：0 全過｜1 有不過｜2 參數錯或找不到根
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

TOOL = "run-tests"
HERE = Path(__file__).resolve().parent
CONFIG_FILE = HERE / "config.json"
LOCAL_NAME = "config.local.json"   # machine-only additions, not in git


def load_config(path: Path) -> dict:
    """Shared config plus optional config.local.json beside it (lists appended, exclude merged)."""
    cfg = json.loads(path.read_text(encoding="utf-8"))
    local = path.with_name(LOCAL_NAME)
    if local.is_file():
        extra = json.loads(local.read_text(encoding="utf-8"))
        cfg["extra_test_dirs"] = list(cfg.get("extra_test_dirs", [])) + list(extra.get("extra_test_dirs", []))
        cfg["exclude"] = {**cfg.get("exclude", {}), **extra.get("exclude", {})}
    return cfg
PY_PATTERNS = (re.compile(r"^test_.*\.py$"), re.compile(r"^.*_test\.py$"))
NODE_PATTERNS = (re.compile(r"^.*\.test\.m?js$"),)
PWSH_PATTERNS = (re.compile(r"^.*\.test\.ps1$", re.IGNORECASE),)


@dataclass
class Group:
    rel: str            # posix path relative to root (dir for pytest, file otherwise)
    kind: str           # pytest | node | pwsh
    files: list[str] = field(default_factory=list)  # pytest: files in this dir
    skip: str = ""


def find_root(start: Path) -> Path | None:
    for p in [start, *start.parents]:
        if (p / "10_rulebook").is_dir() and (p / "20_shared").is_dir():
            return p
    return None


def kind_of(name: str) -> str | None:
    if any(p.match(name) for p in PWSH_PATTERNS):
        return "pwsh"
    if any(p.match(name) for p in NODE_PATTERNS):
        return "node"
    if any(p.match(name) for p in PY_PATTERNS):
        return "pytest"
    return None


def has_skip_marker(path: Path, marker: str) -> bool:
    try:
        with path.open(encoding="utf-8", errors="replace") as fh:
            head = "".join(fh.readline() for _ in range(3))
    except OSError:
        return False
    return re.search(marker, head) is not None


def skip_dir(rel: str, cfg: dict, projects: bool) -> bool:
    parts = rel.split("/")
    if set(parts) & set(cfg["skip_dir_names"]):
        return True
    prefixes = list(cfg["skip_dir_prefixes"]) + ([] if projects else [cfg["projects_prefix"]])
    return any(rel == p or rel.startswith(p + "/") for p in prefixes)


def discover(root: Path, cfg: dict, projects: bool = False) -> list[Group]:
    """Walk the tree, pruning skipped dirs; collect test files inside `tests` dirs."""
    groups: dict[str, Group] = {}
    extra = set(cfg.get("extra_test_dirs", []))
    stack = [root]
    while stack:
        d = stack.pop()
        rel_d = "" if d == root else d.relative_to(root).as_posix()
        in_tests = "tests" in rel_d.split("/") or rel_d in extra
        try:
            entries = list(os.scandir(d))
        except OSError:
            continue
        for e in entries:
            rel = f"{rel_d}/{e.name}" if rel_d else e.name
            if e.is_dir(follow_symlinks=False):
                if getattr(e, "is_junction", lambda: False)():
                    continue
                if not skip_dir(rel, cfg, projects):
                    stack.append(Path(e.path))
            elif in_tests and e.is_file(follow_symlinks=False):
                k = kind_of(e.name)
                if k is None:
                    continue
                if k == "pytest":
                    g = groups.setdefault(rel_d, Group(rel_d, "pytest"))
                    if has_skip_marker(Path(e.path), cfg["skip_marker"]):
                        continue
                    g.files.append(rel)
                else:
                    groups[rel] = Group(rel, k, [rel])
    out = []
    for g in groups.values():
        if g.rel in cfg.get("exclude", {}):
            g.skip = "排除：" + cfg["exclude"][g.rel]
        elif g.kind == "pytest" and not g.files:
            g.skip = "檔頭標 DO-NOT-RUN"
        elif g.kind != "pytest" and has_skip_marker(root / g.rel, cfg["skip_marker"]):
            g.skip = "檔頭標 DO-NOT-RUN"
        out.append(g)
    return sorted(out, key=lambda g: g.rel)


def pwsh_tmp_param(path: Path, names: list[str]) -> str | None:
    try:
        head = path.read_text(encoding="utf-8", errors="replace")[:4000]
    except OSError:
        return None
    m = re.search(r"param\s*\((.*?)\)\s*(?:\n|$)", head, re.IGNORECASE | re.DOTALL)
    if not m:
        return None
    for n in names:
        if re.search(r"\$" + n + r"\b", m.group(1), re.IGNORECASE):
            return "-" + n
    return None


def command(root: Path, g: Group, cfg: dict, tmp: Path) -> tuple[list[str], dict[str, str]]:
    env: dict[str, str] = {}
    if g.kind == "pytest":
        argv = [sys.executable, "-X", "utf8", "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider",
                *[str(root / f) for f in g.files]]
    elif g.kind == "node":
        argv = ["node", "--test", str(root / g.rel)]
    else:
        argv = ["pwsh", "-NoProfile", "-File", str(root / g.rel)]
        p = pwsh_tmp_param(root / g.rel, cfg.get("pwsh_tmp_params", []))
        if p:
            argv += [p, str(tmp)]
    name = cfg.get("env_tmp", {}).get(g.rel)
    if name:
        env[name] = str(tmp)
    return argv, env


def kill_tree(pid: int) -> None:
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(pid)], capture_output=True)
    else:
        try:
            os.killpg(pid, 9)
        except OSError:
            pass


# F153 (L####): a missing node/pwsh (common on Linux/macOS) is SKIP with the reason, not FAIL
NO_INTERPRETER = 99


def run_group(root: Path, g: Group, cfg: dict, tmp: Path, timeout: int) -> tuple[int, str, float]:
    argv, extra_env = command(root, g, cfg, tmp)
    if shutil.which(argv[0]) is None and not Path(argv[0]).is_file():
        return NO_INTERPRETER, f"找不到 {argv[0]}", 0.0
    env = dict(os.environ, TEMP=str(tmp), TMP=str(tmp), RUN_TESTS_TMP=str(tmp), PYTHONIOENCODING="utf-8", **extra_env)
    cwd = root / g.rel if g.kind == "pytest" else (root / g.rel).parent
    t0 = time.monotonic()
    kw = {"start_new_session": True} if os.name != "nt" else {}
    p = subprocess.Popen(argv, cwd=str(cwd), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **kw)
    try:
        out, _ = p.communicate(timeout=timeout)
        code = p.returncode
    except subprocess.TimeoutExpired:
        kill_tree(p.pid)
        out, _ = p.communicate()
        code = -1
    return code, (out or b"").decode("utf-8", errors="replace"), time.monotonic() - t0


FAIL_LINE = re.compile(r"^\s*(不過|FAIL)\b|^FAILED |^E |^not ok |^# fail [1-9]|\[-\]")


def run_one(root: Path, g: Group, cfg: dict, tmp: Path, timeout: int) -> tuple[dict, list[str]]:
    """One group -> (result row, lines to print). Each group gets its own tmp dir, so groups can run side by side."""
    if g.skip:
        return {"group": g.rel, "kind": g.kind, "status": "SKIP", "note": g.skip}, [f"[{TOOL}] SKIP {g.rel}：{g.skip}"]
    tmp.mkdir(parents=True, exist_ok=True)
    code, out, sec = run_group(root, g, cfg, tmp, timeout)
    if code == NO_INTERPRETER:
        note = f"{out}，未裝直譯器"
        return {"group": g.rel, "kind": g.kind, "status": "SKIP", "note": note}, [f"[{TOOL}] SKIP {g.rel}：{note}"]
    status = "OK" if code == 0 else "FAIL"
    note = f"{g.kind}，{sec:.0f}s" if code != -1 else f"逾時 {timeout}s，已停子行程樹"
    if code not in (0, -1):
        note += f"，結束碼 {code}"
    lines = out.splitlines()
    full = os.environ.get("RUN_TESTS_FULL_OUTPUT") == "1"  # CI logs: keep the whole traceback
    tail = (lines if full else [ln for ln in lines if FAIL_LINE.search(ln)][:15] + lines[-3:]) if status == "FAIL" else []
    row = {"group": g.rel, "kind": g.kind, "status": status, "note": note, "tail": tail}
    return row, [f"[{TOOL}] {status} {g.rel}（{note}）", *[f"    {ln}" for ln in tail]]


def main(argv: list[str] | None = None, root: Path | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="run_tests.py", description="全夾測試的單一入口")
    ap.add_argument("--projects", action="store_true", help="連 30_workspace 底下的專案測試一起跑")
    ap.add_argument("--filter", help="只跑相對路徑含這段字的組")
    ap.add_argument("--timeout", type=int, help="每組逾時秒數（預設照 config.json）")
    ap.add_argument("--jobs", type=int, default=1, help="同時跑幾組（預設 1：逐組序列）")
    ap.add_argument("--list", action="store_true", help="只列出會跑哪些組")
    ap.add_argument("--json", action="store_true", help="輸出 JSON")
    a = ap.parse_args(argv)
    if a.timeout is not None and a.timeout < 1:
        print(f"[{TOOL}] FAIL --timeout 須 ≥1")
        return 2
    if a.jobs < 1:
        print(f"[{TOOL}] FAIL --jobs 須 ≥1")
        return 2
    root = root or find_root(HERE)
    if root is None:
        print(f"[{TOOL}] FAIL 找不到根（同時有 10_rulebook 與 20_shared 的夾）")
        return 2
    cfg = load_config(CONFIG_FILE)
    groups = discover(root, cfg, a.projects)
    if a.filter:
        groups = [g for g in groups if a.filter.replace("\\", "/") in g.rel]
    if a.list:
        for g in groups:
            print(f"[{TOOL}] {'SKIP' if g.skip else 'OK'} {g.kind} {g.rel}" + (f"：{g.skip}" if g.skip else ""))
        print(f"[{TOOL}] OK 共 {len(groups)} 組")
        return 0
    timeout = a.timeout or cfg["default_timeout_sec"]
    # outside the root: tests that build a fake root and expect "no root found" must not walk up into ours
    run_dir = Path(tempfile.gettempdir()) / "ai-run-tests" / ("r" + uuid.uuid4().hex[:6])
    results = []
    counts = {"OK": 0, "FAIL": 0, "SKIP": 0}
    started = time.monotonic()
    try:
        def job(ig: tuple[int, Group]) -> tuple[dict, list[str]]:
            return run_one(root, ig[1], cfg, run_dir / f"{ig[0]:02d}", timeout)

        # map keeps group order in the output; with --jobs 1 it runs one group at a time as before
        with ThreadPoolExecutor(max_workers=a.jobs) as pool:
            for row, lines in pool.map(job, enumerate(groups, 1)):
                counts[row["status"]] += 1
                results.append(row)
                if not a.json:
                    for ln in lines:
                        print(ln, flush=True)
    finally:
        # run_dir is this tool's own temp dir: removing it directly is allowed (placement pl-08)
        shutil.rmtree(run_dir, ignore_errors=True)
    final = "FAIL" if counts["FAIL"] else "OK"
    summary = f"總計：過 {counts['OK']}、不過 {counts['FAIL']}、略過 {counts['SKIP']}（{time.monotonic() - started:.0f}s）"
    if a.json:
        print(json.dumps({"results": results, "status": final, "summary": summary}, ensure_ascii=False, indent=2))
    else:
        print(f"[{TOOL}] {final} {summary}")
    return 1 if counts["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
