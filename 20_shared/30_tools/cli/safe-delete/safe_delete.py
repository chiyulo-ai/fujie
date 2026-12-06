"""safe-delete 用途：刪＝搬進 20_shared/90_trash/<YYYYMMDD>/<原相對路徑>；搬前後比對檔數、大小、SHA256，記 delete.log。
用法：python safe_delete.py <路徑>... --reason <一句> [--apply]｜--list-file <清單檔> --reason <一句> [--apply]｜clear --older-than <天> [--apply]（清垃圾，只給使用者用）
結束碼：0 全成｜1 有拒或敗、參數錯｜2 中途失敗（log 寫不進、搬後比對不符）
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

TOOL = "safe-delete"
HERE = Path(__file__).resolve().parent
TRASH_REL = "20_shared/90_trash"
# Whole subtree refused
DENY = [".git", "90_archive", "20_shared/40_identity", TRASH_REL, "README.md", ".gitignore", ".gitattributes"]
# Allowed only when committed and clean (git is the way back)
GUARDED = "10_rulebook"
# Top-level folders that may still be moved: tool caches only, and only when outside the root allowlist and git-ignored
CACHE_NAMES = {".pytest_cache", "__pycache__", ".mypy_cache", ".ruff_cache"}
LAYOUT_REL = "10_rulebook/50_settings/common/layout.json"
ALLOWLIST_ID = "common.layout.root_allowlist"


def find_root(start: Path) -> Path | None:
    for p in [start, *start.parents]:
        if (p / "10_rulebook").is_dir() and (p / "20_shared").is_dir():
            return p
    return None


def emit(status: str, msg: str) -> None:
    print(f"[{TOOL}] {status} {msg}")


def under(rel: str, d: str) -> bool:
    r, d = rel.lower(), d.lower()
    return r == d or r.startswith(d + "/")


def is_reparse(p: Path) -> bool:
    try:
        st = os.lstat(p)
    except OSError:
        return False
    if stat.S_ISLNK(st.st_mode):
        return True
    return bool(getattr(st, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))


def file_list(p: Path) -> list[Path]:
    if p.is_dir():
        return sorted(f for f in p.rglob("*") if f.is_file())
    return [p]


def snapshot(base: Path, files: list[Path]) -> list[str]:
    out = []
    for f in files:
        h = hashlib.sha256(f.read_bytes()).hexdigest()
        rel = f.relative_to(base).as_posix() if f != base else ""
        out.append(f"{rel}|{f.stat().st_size}|{h}")
    return sorted(out)


def git_lines(root: Path, *args: str) -> list[str] | None:
    if not (root / ".git").exists():
        return None
    try:
        r = subprocess.run(["git", "-C", str(root), "--literal-pathspecs", "-c", "core.quotepath=off", *args],
                           capture_output=True)
    except FileNotFoundError:
        return None
    return [ln for ln in r.stdout.decode("utf-8", errors="replace").splitlines() if ln.strip()]


def write_log(log: Path, line: str) -> bool:
    """Append with retries (other sessions may hold the file), then read back to confirm."""
    data = (line + "\n").encode("utf-8")
    for _ in range(100):
        try:
            log.parent.mkdir(parents=True, exist_ok=True)
            with open(log, "ab") as fh:
                fh.write(data)
            break
        except OSError:
            time.sleep(0.05)
    else:
        return False
    for _ in range(50):
        try:
            return line in log.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            time.sleep(0.05)
    return False


def root_allowlist(root: Path) -> set[str] | None:
    try:
        data = json.loads((root / LAYOUT_REL).read_text(encoding="utf-8"))
        val = next(e["value"] for e in data["entries"] if e.get("id") == ALLOWLIST_ID)
        return {str(v).lower() for v in val}
    except (OSError, ValueError, KeyError, TypeError, StopIteration):
        return None


def stray_cache(root: Path, name: str) -> bool:
    """Top-level cache folder that should not exist: cache name, not in allowlist, git-ignored."""
    if name.lower() not in CACHE_NAMES:
        return False
    allow = root_allowlist(root)
    if allow is None or name.lower() in allow:
        return False
    if not (root / ".git").exists():
        return False
    try:
        r = subprocess.run(["git", "-C", str(root), "check-ignore", "-q", "--", name], capture_output=True)
    except FileNotFoundError:
        return False
    return r.returncode == 0


def reject_reason(root: Path, raw: str, cwd: Path) -> tuple[str | None, Path | None, str | None]:
    """Return (why, full path, rel posix). why is None when the path may be moved."""
    if any(c in raw for c in "*?"):
        return "含萬用字元", None, None
    if ".." in raw.replace("\\", "/").split("/"):
        return "含 ..", None, None
    p = Path(raw)
    full = Path(os.path.abspath(p if p.is_absolute() else cwd / p))
    try:
        rel = full.relative_to(root).as_posix()
    except ValueError:
        return "不在本夾內", None, None
    if rel in ("", "."):
        return "是根目錄本身", None, None
    if not os.path.lexists(full):
        return "不存在", full, rel
    if "/" not in rel and full.is_dir() and not stray_cache(root, rel):
        return "頂層夾本身", full, rel
    for d in DENY:
        if under(rel, d):
            return f"受保護（{d}）", full, rel
    cur = full
    while len(cur.parts) > len(root.parts):
        if is_reparse(cur):
            return f"路徑含 junction／symlink（{cur}）", full, rel
        cur = cur.parent
    if under(rel, GUARDED):
        if rel.lower() == GUARDED.lower():
            return f"受保護（{GUARDED} 本身）", full, rel
        n = len(file_list(full))
        tracked = git_lines(root, "ls-files", "--", rel)
        if tracked is None:
            return f"受保護（{GUARDED}：無 git，無法確認已提交）", full, rel
        changed = git_lines(root, "status", "--porcelain", "--ignored", "--", rel) or []
        if n == 0 or len(tracked) != n or changed:
            return (f"受保護（{GUARDED}：須已提交且無改動、無未追蹤；檔 {n}、追蹤 {len(tracked)}、異動 {len(changed)}）",
                    full, rel)
    return None, full, rel


def dest_for(trash: Path, rel: str, full: Path, now: datetime) -> Path:
    dest = trash / now.strftime("%Y%m%d") / rel
    if os.path.lexists(dest):
        stamp = "_" + now.strftime("%H%M%S") + f"{now.microsecond // 1000:03d}"
        if full.is_file() and dest.suffix:
            dest = dest.with_name(dest.stem + stamp + dest.suffix)
        else:
            dest = dest.with_name(dest.name + stamp)
    return dest


def tree_bytes(top: Path) -> int:
    """Total size of regular files under top; symlinks and junctions are not followed. Raises OSError."""
    def fail(e: OSError) -> None:
        raise e
    total = 0
    for d, _, names in os.walk(top, onerror=fail):
        for n in names:
            st = os.lstat(os.path.join(d, n))
            if stat.S_ISREG(st.st_mode):
                total += st.st_size
    return total


def report_trash_size(trash: Path) -> None:
    # Informational only; a failed measurement never changes the exit code
    try:
        if not trash.is_dir():
            raise OSError(f"不是資料夾：{trash}")
        emit("OK", f"垃圾夾 {TRASH_REL}/ 共 {tree_bytes(trash) / 1024 ** 3:.2f} GiB")
    except OSError as e:
        emit("WARN", f"量不到垃圾夾大小：{' '.join(str(e).split())}")


def read_list_file(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8-sig")
    return [ln.strip() for ln in text.splitlines() if ln.strip() and not ln.strip().startswith("#")]


def clear(argv: list[str], root: Path | None, today: datetime | None = None) -> int:
    """Empty trash day folders older than N days. For the user only (lifecycle: clearing trash is the user's call)."""
    ap = argparse.ArgumentParser(prog="safe_delete.py clear", description="清垃圾夾（只給使用者用）")
    ap.add_argument("--older-than", type=int, required=True, help="清掉幾天以前的日期夾")
    ap.add_argument("--apply", action="store_true", help="實際刪；不給＝乾跑")
    a = ap.parse_args(argv)
    if a.older_than < 0:
        emit("FAIL", "拒：--older-than 須 ≥0")
        return 1
    root = root or find_root(HERE)
    if root is None:
        emit("FAIL", "拒：找不到根（同時有 10_rulebook 與 20_shared 的夾）")
        return 1
    trash = Path(os.path.abspath(root)) / TRASH_REL
    today = today or datetime.now()
    cutoff = today.date().toordinal() - a.older_than
    targets = []
    for d in sorted(trash.iterdir()) if trash.is_dir() else []:
        if not d.is_dir() or is_reparse(d):
            continue
        try:
            day = datetime.strptime(d.name, "%Y%m%d").date()
        except ValueError:
            continue
        if day.toordinal() < cutoff:
            targets.append(d)
    log = trash / "delete.log"
    for d in targets:
        files = file_list(d)
        size = sum(f.stat().st_size for f in files)
        if not a.apply:
            emit("OK", f"將清 {d.name}（{len(files)} 檔，{size} B）")
            continue
        shutil.rmtree(d)
        if not write_log(log, f"{datetime.now():%Y-%m-%d %H:%M:%S}\t清除\t{d.name}\t{len(files)} 檔\t{size} B\t--older-than {a.older_than}"):
            emit("WARN", f"delete.log 未記到清除 {d.name}")
        emit("OK", f"已清 {d.name}（{len(files)} 檔，{size} B）")
    emit("OK", f"{'已清' if a.apply else '將清'} {len(targets)} 個日期夾（早於 {a.older_than} 天）"
         + ("" if a.apply else "；乾跑，加 --apply 才刪"))
    return 0


def main(argv: list[str] | None = None, root: Path | None = None, cwd: Path | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["clear"]:
        return clear(argv[1:], root)
    ap = argparse.ArgumentParser(prog="safe_delete.py", description="刪檔：搬進垃圾夾，可回復")
    ap.add_argument("paths", nargs="*", help="要刪的檔或夾")
    ap.add_argument("--list-file", help="清單檔（UTF-8，1 行 1 路徑；空行與 # 開頭的行略過）")
    ap.add_argument("--reason", default="", help="原因（必填，記進 delete.log）")
    ap.add_argument("--apply", action="store_true", help="實際搬；不給＝乾跑")
    a = ap.parse_args(argv)
    cwd = cwd or Path.cwd()
    if not a.reason.strip():
        emit("FAIL", "拒：缺 --reason")
        print(f'python "{HERE / "safe_delete.py"}" "<路徑>" --reason "<一句>" [--apply]')
        print(f'python "{HERE / "safe_delete.py"}" --list-file "<清單檔>" --reason "<一句>" [--apply]')
        return 1
    if a.paths and a.list_file:
        emit("FAIL", "拒：路徑與 --list-file 只能給一種")
        return 1
    if not a.paths and not a.list_file:
        emit("FAIL", "拒：須給路徑或 --list-file")
        return 1
    root = root or find_root(HERE)
    if root is None:
        emit("FAIL", "拒：找不到根（同時有 10_rulebook 與 20_shared 的夾）")
        return 1
    root = Path(os.path.abspath(root))
    paths = list(a.paths)
    if a.list_file:
        lf = Path(a.list_file.strip(" \"'"))
        lf = lf if lf.is_absolute() else cwd / lf
        if not lf.is_file():
            emit("FAIL", f"拒：清單檔不存在 {lf}")
            return 1
        paths = read_list_file(lf)
        if not paths:
            emit("FAIL", f"拒：清單檔沒有路徑 {lf}")
            return 1
    trash = root / TRASH_REL
    log = trash / "delete.log"
    good = bad = 0
    mismatch = False
    for raw in (p.strip(" \"'") for p in paths):
        if not raw:
            continue
        why, full, rel = reject_reason(root, raw, cwd)
        if why:
            emit("FAIL", f"拒 {raw}：{why}")
            bad += 1
            continue
        in_move = False
        base = ""
        dest = None
        try:
            files = file_list(full)
            size = sum(f.stat().st_size for f in files)
            now = datetime.now()
            dest = dest_for(trash, rel, full, now)
            tracked = bool(git_lines(root, "ls-files", "--", rel))
            note = "，git 追蹤中" if tracked else ""
            if not a.apply:
                emit("OK", f"將搬 {rel} → {dest}（{len(files)} 檔，{size} B{note}）")
                good += 1
                continue
            before = snapshot(full, files)
            dest.parent.mkdir(parents=True, exist_ok=True)
            base = f"{rel}\t{dest}\t{len(files)} 檔\t{size} B\t{a.reason}"
            if not write_log(log, f"{now:%Y-%m-%d %H:%M:%S}\t搬中\t{base}"):
                emit("STOP", f"{rel}：delete.log 寫不進「搬中」，未搬")
                return 2
            in_move = True
            shutil.move(str(full), str(dest))
            dfiles = file_list(dest)
            after = snapshot(dest, dfiles)
            dsize = sum(f.stat().st_size for f in dfiles)
            if len(dfiles) != len(files) or dsize != size or before != after:
                msg = f"搬後比對不符（前 {len(files)} 檔 {size} B，後 {len(dfiles)} 檔 {dsize} B）"
                if not write_log(log, f"{datetime.now():%Y-%m-%d %H:%M:%S}\t敗\t{base}\t{msg}"):
                    emit("WARN", "敗行未記到 delete.log")
                emit("STOP", f"{rel}：{msg}；目的 {dest}")
                mismatch = True
                bad += 1
                continue
            in_move = False
            line = f"{datetime.now():%Y-%m-%d %H:%M:%S}\t已搬\t{base}"
            if not write_log(log, line):
                emit("WARN", f"delete.log 未記到 {rel} → {dest}；請手補一行：{line}")
            emit("OK", f"已搬 {rel} → {dest}（{len(files)} 檔，{size} B，雜湊全同）")
            if tracked:
                emit("OK", f'git 追蹤中：提交時 git add -A -- ":(literal){rel}"')
            good += 1
        except Exception as e:  # report and continue with the next path
            msg = " ".join(str(e).split())
            if in_move:
                logged = write_log(log, f"{datetime.now():%Y-%m-%d %H:%M:%S}\t敗\t{base}\t{msg}")
                emit("FAIL", f"敗 {raw}：{msg}；{'搬中已記，' if logged else ''}請查垃圾夾 {dest}")
            else:
                emit("FAIL", f"敗 {raw}：{msg}")
            bad += 1
    if a.apply:
        report_trash_size(trash)
    emit("FAIL" if bad else "OK", f"成 {good}、敗 {bad}" + ("" if a.apply else "（乾跑；加 --apply 才搬）"))
    if mismatch:
        return 2
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
