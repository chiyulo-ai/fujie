"""patch-stage
用途：worker 不能直接改的檔，在 scratch 副本改、由副本與 HEAD 的差出 patch、對現行樹 git apply --check 並印 --stat。
用法：python patch_stage.py export --card <卡號> <檔>... [--apply]｜make --card <卡號> [--name <名>] [--apply]｜check <patch>｜paste --out <貼上檔> <patch>... [--apply]
結束碼：0 成功｜1 拒絕且未動檔、check 不過｜2 中途失敗（git 錯誤、寫檔失敗）
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

TOOL = "[patch-stage]"
SCRATCH_REL = "20_shared/20_work/scratch"
CARD_RE = re.compile(r"^[A-Za-z0-9_-]+$")


class GitError(Exception):
    pass


def say(level: str, msg: str) -> None:
    print(f"{TOOL} {level} {msg}")


def find_root(start: Path) -> Path | None:
    for p in [start, *start.parents]:
        if (p / "10_rulebook").is_dir() and (p / "20_shared").is_dir():
            return p
    return None


def git(root: Path, *args: str, env: dict | None = None, data: bytes | None = None) -> bytes:
    r = subprocess.run(["git", "-C", str(root), *args], input=data, capture_output=True, env=env)
    if r.returncode != 0:
        raise GitError(f"git {' '.join(args[:2])}：{r.stderr.decode('utf-8', 'replace').strip()}")
    return r.stdout


def stage_dir(root: Path, card: str) -> Path:
    return root / SCRATCH_REL / card / "stage"


# Stage copies use one flat file name per target ("/" -> "%2F", "%" -> "%25"): permissions.deny
# globs such as Edit(**/10_rulebook/*.json) match any path containing the folder name, so a
# copy at stage/10_rulebook/x.json would be denied too (card L####).
FLAT_RE = re.compile(r"%(25|2F)")


def flat_name(rel: str) -> str:
    return rel.replace("%", "%25").replace("/", "%2F")


def from_flat(name: str) -> str:
    return FLAT_RE.sub(lambda m: "%" if m.group(1) == "25" else "/", name)


def to_rel(root: Path, arg: str) -> str | None:
    p = Path(arg)
    if not p.is_absolute():
        p = (Path.cwd() / p).resolve()
        say("OK", f"相對路徑轉成 {p}")
    try:
        return p.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return None


def head_blob(root: Path, rel: str) -> tuple[str, str] | None:
    out = git(root, "ls-tree", "-z", "HEAD", "--", rel).split(b"\0")[0].decode("utf-8")
    if not out:
        return None
    meta, _ = out.split("\t", 1)
    mode, kind, sha = meta.split()
    return (mode, sha) if kind == "blob" else None


def cmd_export(root: Path, card: str, files: list[str], apply: bool) -> int:
    dest = stage_dir(root, card)
    plan = []
    for f in files:
        rel = to_rel(root, f)
        if rel is None:
            say("FAIL", f"{f} 不在根目錄 {root} 內")
            return 1
        if head_blob(root, rel) is None:
            say("FAIL", f"{rel} 不在 HEAD；新檔直接寫在 {dest.as_posix()}/{flat_name(rel)}")
            return 1
        plan.append(rel)
    for rel in plan:
        out = dest / flat_name(rel)
        if apply:
            dest.mkdir(parents=True, exist_ok=True)
            out.write_bytes(git(root, "show", f"HEAD:{rel}"))
        say("OK", f"{'匯出' if apply else '乾跑，會匯出'} HEAD:{rel} -> {out.as_posix()}")
    if not apply:
        say("SKIP", "乾跑；加 --apply 才寫檔")
    return 0


def build_patch(root: Path, card: str) -> tuple[bytes, list[str]]:
    dest = stage_dir(root, card)
    files: dict[str, Path] = {}
    for p in sorted(dest.rglob("*")):
        if not p.is_file():
            continue
        rel = from_flat(p.relative_to(dest).as_posix())
        if rel in files:
            raise GitError(f"stage 有 2 個副本對到同一檔 {rel}：{files[rel].name}、{p.name}")
        files[rel] = p
    rels = sorted(files)
    if not rels:
        return b"", []
    idx = root / SCRATCH_REL / card / ".patch-stage.index"
    env = {**os.environ, "GIT_INDEX_FILE": str(idx)}
    try:
        git(root, "read-tree", "HEAD", env=env)
        for rel in rels:
            mode = (head_blob(root, rel) or ("100644", ""))[0]
            sha = git(root, "hash-object", "-w", "--path", rel, str(files[rel])).decode().strip()
            git(root, "update-index", "--add", "--cacheinfo", f"{mode},{sha},{rel}", env=env)
        diff = git(root, "diff", "--cached", "--binary", "--no-color", "HEAD", "--", *rels, env=env)
    finally:
        idx.unlink(missing_ok=True)
    return diff, rels


def check_bytes(root: Path, patch: bytes) -> int:
    r = subprocess.run(["git", "-C", str(root), "apply", "--check", "-"], input=patch, capture_output=True)
    if r.returncode != 0:
        say("FAIL", "git apply --check 不過：" + r.stderr.decode("utf-8", "replace").strip().replace("\n", "｜"))
        return 1
    say("OK", "git apply --check 過")
    for line in git(root, "apply", "--stat", "-", data=patch).decode("utf-8", "replace").splitlines():
        say("OK", "stat " + line.strip())
    return 0


def cmd_make(root: Path, card: str, name: str, apply: bool) -> int:
    diff, rels = build_patch(root, card)
    if not rels:
        say("FAIL", f"{stage_dir(root, card).as_posix()} 沒有檔；先 export")
        return 1
    if not diff:
        say("FAIL", f"副本 {len(rels)} 檔與 HEAD 相同，沒有差")
        return 1
    rc = check_bytes(root, diff)
    out = root / SCRATCH_REL / card / f"{name}.patch"
    if apply:
        out.write_bytes(diff)
        say("OK", f"寫 {out.as_posix()}（{len(diff)} bytes）")
    else:
        say("SKIP", f"乾跑；加 --apply 才寫 {out.as_posix()}")
    return rc


def cmd_check(root: Path, patch_arg: str) -> int:
    p = Path(patch_arg)
    if not p.is_absolute():
        p = (Path.cwd() / p).resolve()
        say("OK", f"相對路徑轉成 {p}")
    if not p.is_file():
        say("FAIL", f"找不到 {p}")
        return 1
    return check_bytes(root, p.read_bytes())


def cmd_paste(root: Path, out_arg: str, patches: list[str], apply: bool) -> int:
    """Card L####: pasted patches failed on a moved HEAD, so: the user's paste file gets one
    `git apply` line per patch that passes --check against the tree right now; failures are listed, not written."""
    ok, bad = [], []
    for arg in patches:
        p = Path(arg) if Path(arg).is_absolute() else (Path.cwd() / arg).resolve()
        r = subprocess.run(["git", "-C", str(root), "apply", "--check", str(p)], capture_output=True) \
            if p.is_file() else None
        if r is None or r.returncode != 0:
            why = "找不到檔" if r is None else r.stderr.decode("utf-8", "replace").strip().replace("\n", "｜")
            say("FAIL", f"不進貼上檔：{p.as_posix()}：{why}")
            bad.append(p)
            continue
        try:
            shown = p.relative_to(root.resolve()).as_posix()
        except ValueError:
            shown = p.as_posix()
        ok.append(f"git apply {shown}")
    out = Path(out_arg) if Path(out_arg).is_absolute() else (Path.cwd() / out_arg).resolve()
    say("OK", f"貼上檔 {out.as_posix()}：{len(ok)} 行過 check，{len(bad)} 份不過")
    if apply and ok:
        out.write_text("\n".join(ok) + "\n", encoding="utf-8", newline="\n")
        say("OK", f"已寫 {out.as_posix()}")
    elif not apply:
        say("SKIP", "乾跑；加 --apply 才寫")
    return 1 if bad else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="patch_stage.py", description="副本改、出 patch、git apply --check")
    ap.add_argument("--root", help="git 根目錄；預設由本檔位置往上找")
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("export", help="從 HEAD 匯出指定檔到 scratch/<卡號>/stage/<平面檔名>")
    e.add_argument("--card", required=True)
    e.add_argument("files", nargs="+")
    e.add_argument("--apply", action="store_true")
    m = sub.add_parser("make", help="由副本與 HEAD 的差產出 patch，並 check、stat")
    m.add_argument("--card", required=True)
    m.add_argument("--name", default="p1")
    m.add_argument("--apply", action="store_true")
    c = sub.add_parser("check", help="對現行樹 git apply --check 並印 --stat")
    c.add_argument("patch")
    s = sub.add_parser("paste", help="多份 patch 逐份對現行樹 check，過的才寫進使用者貼上檔")
    s.add_argument("--out", required=True)
    s.add_argument("patches", nargs="+")
    s.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)
    root = Path(a.root).resolve() if a.root else find_root(Path(__file__).resolve().parent)
    if root is None:
        say("FAIL", "找不到根目錄（同時有 10_rulebook 與 20_shared 的夾）")
        return 1
    for v in (getattr(a, "card", None), getattr(a, "name", None)):
        if v is not None and not CARD_RE.match(v):
            say("FAIL", f"{v} 只能用英數、底線、連字號")
            return 1
    try:
        if a.cmd == "export":
            return cmd_export(root, a.card, a.files, a.apply)
        if a.cmd == "make":
            return cmd_make(root, a.card, a.name, a.apply)
        if a.cmd == "paste":
            return cmd_paste(root, a.out, a.patches, a.apply)
        return cmd_check(root, a.patch)
    except (GitError, OSError) as ex:
        say("FAIL", str(ex))
        return 2


if __name__ == "__main__":
    sys.exit(main())
