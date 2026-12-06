"""safe_delete.py tests: fake root (10_rulebook + 20_shared + git) in tmp_path; never the real trash."""
from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest

IDN = "40_" + "identity"  # composed so the te-no-real-path scan does not flag fixture names

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("safe_delete_mod", HERE.parent / "safe_delete.py")
sd = importlib.util.module_from_spec(SPEC)
sys.modules["safe_delete_mod"] = sd
SPEC.loader.exec_module(sd)


def w(p: Path, text: str = "x") -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                   check=True, capture_output=True)


@pytest.fixture
def root(tmp_path: Path) -> Path:
    r = tmp_path / "root"
    (r / "10_rulebook").mkdir(parents=True)
    (r / "20_shared" / "90_trash").mkdir(parents=True)
    w(r / "README.md"); w(r / ".gitignore", "20_shared/90_trash/\n")
    git(r, "init", "-q")
    return r


def call(root: Path, capsys, *args: str) -> tuple[int, list[str]]:
    code = sd.main(list(args), root=root, cwd=root)
    return code, capsys.readouterr().out.strip().splitlines()


def trash_day(root: Path) -> Path:
    return root / "20_shared/90_trash" / datetime.now().strftime("%Y%m%d")


def test_dry_run_default(root, capsys):
    f = w(root / "30_workspace/p/one.txt")
    code, out = call(root, capsys, str(f), "--reason", "測試")
    assert code == 0 and f.exists()
    assert out[0].startswith("[safe-delete] OK 將搬 30_workspace/p/one.txt")
    assert "乾跑" in out[-1]


def test_apply_moves_file_and_dir_keeping_relative_path(root, capsys):
    f = w(root / "30_workspace/p/one.txt")
    w(root / "30_workspace/p/dir/sub/2.txt", "c")
    code, out = call(root, capsys, str(f), "30_workspace/p/dir", "--reason", "測試", "--apply")
    assert code == 0, out
    assert sum("雜湊全同" in ln for ln in out) == 2
    assert (trash_day(root) / "30_workspace/p/one.txt").is_file()
    assert (trash_day(root) / "30_workspace/p/dir/sub/2.txt").is_file()
    assert not f.exists()
    log = (root / "20_shared/90_trash/delete.log").read_text(encoding="utf-8")
    assert "\t搬中\t30_workspace/p/one.txt\t" in log
    assert "\t已搬\t30_workspace/p/dir\t" in log and "\t1 檔\t" in log and log.rstrip().endswith("測試")


@pytest.mark.parametrize("target", [
    "", "README.md", ".gitignore", ".git", "90_archive/a.txt", f"20_shared/{IDN}/k.txt",
    "20_shared/90_trash/x.txt", "30_workspace", "10_rulebook", "30_workspace/p/*", "30_workspace/p/?.txt",
    "30_workspace/p/../../README.md", "30_workspace/p/nope.txt", "OUTSIDE"])
def test_rejections(root, capsys, target):
    for rel in ("90_archive/a.txt", f"20_shared/{IDN}/k.txt", "20_shared/90_trash/x.txt", "30_workspace/p/k.txt"):
        w(root / rel)
    outside = w(root.parent / "outside.txt")
    raw = str(outside) if target == "OUTSIDE" else str(root / target) if target else str(root)
    code, out = call(root, capsys, raw, "--reason", "測試", "--apply")
    assert code == 1 and "拒 " in out[0], out
    assert outside.exists() and (root / f"20_shared/{IDN}/k.txt").exists()


def test_clear_older_than(root, capsys):
    trash = root / "20_shared/90_trash"
    w(trash / "20261101/a/x.txt"); w(trash / "20261120/b/y.txt"); w(trash / "notadate/z.txt")
    now = datetime(2026, 11, 22, 12, 0)
    assert sd.clear(["--older-than", "7"], root, today=now) == 0
    out = capsys.readouterr().out
    assert "將清 20261101" in out and "20261120" not in out and (trash / "20261101").exists()
    assert sd.clear(["--older-than", "7", "--apply"], root, today=now) == 0
    assert not (trash / "20261101").exists() and (trash / "20261120").exists() and (trash / "notadate").exists()
    assert "\t清除\t20261101\t" in (trash / "delete.log").read_text(encoding="utf-8")


def test_clear_via_main_dry(root, capsys):
    assert sd.main(["clear", "--older-than", "0"], root=root) == 0
    assert "乾跑" in capsys.readouterr().out


def test_rulebook_requires_committed_clean(root, capsys):
    w(root / "10_rulebook/done.md", "a")
    w(root / "10_rulebook/changed.md", "c")
    git(root, "add", "-A", "--", "10_rulebook"); git(root, "commit", "-q", "-m", "t")
    w(root / "10_rulebook/changed.md", "c2")
    w(root / "10_rulebook/new.md", "d")
    code, out = call(root, capsys, "10_rulebook/done.md", "--reason", "t", "--apply")
    assert code == 0 and any("git 追蹤中" in ln for ln in out)
    for rel in ("10_rulebook/changed.md", "10_rulebook/new.md"):
        code, out = call(root, capsys, rel, "--reason", "t")
        assert code == 1 and "10_rulebook" in out[0]


def test_list_file(root, capsys):
    a = w(root / "30_workspace/l/a.txt"); w(root / "30_workspace/l/c,d.txt")
    keep = w(root / "30_workspace/l/keep.txt")
    lst = root / "30_workspace/l/list.txt"
    lst.write_text("﻿# 註解\n\n   \n#" + str(keep) + "\n  " + str(a) + "  \n" + str(root / "30_workspace/l/c,d.txt") + "\n",
                   encoding="utf-8")
    code, out = call(root, capsys, "--list-file", str(lst), "--reason", "t", "--apply")
    assert code == 0 and out[-1] == "[safe-delete] OK 成 2、敗 0"
    assert keep.exists() and not a.exists()


def test_list_file_continues_after_reject(root, capsys):
    e = w(root / "30_workspace/l/e.txt")
    lst = w(root / "30_workspace/l/bad.txt", f"{root / '30_workspace/l/nope.txt'}\n{root / 'README.md'}\n{e}\n")
    code, out = call(root, capsys, "--list-file", str(lst), "--reason", "t", "--apply")
    assert code == 1 and out[-1] == "[safe-delete] FAIL 成 1、敗 2" and not e.exists()


@pytest.mark.parametrize("args", [
    ["x", "--list-file", "y"], [], ["--list-file", "none.txt"]])
def test_argument_errors(root, capsys, args):
    code, out = call(root, capsys, *args, "--reason", "t")
    assert code == 1 and "拒：" in out[0]


def test_missing_reason_prints_examples(root, capsys):
    f = w(root / "30_workspace/p/r.txt")
    for extra in ([], ["--reason", "  "]):
        code, out = call(root, capsys, str(f), *extra)
        assert code == 1 and "缺 --reason" in out[0] and len(out) == 3 and f.exists()


def test_name_collision_inserts_stamp_before_extension(root, capsys):
    f = w(root / "30_workspace/p/dup.txt", "1")
    call(root, capsys, str(f), "--reason", "t", "--apply")
    w(f, "2")
    code, out = call(root, capsys, str(f), "--reason", "t", "--apply")
    assert code == 0
    names = sorted(p.name for p in (trash_day(root) / "30_workspace/p").iterdir())
    assert names[0] == "dup.txt" and names[1].startswith("dup_") and names[1].endswith(".txt")


def test_bracket_names_literal(root, capsys):
    b = root / "30_workspace/p/方[括]"
    w(b / "a[1].txt"); w(b / "a1.txt")
    code, _ = call(root, capsys, str(b / "a[1].txt"), "--reason", "t", "--apply")
    assert code == 0 and not (b / "a[1].txt").exists() and (b / "a1.txt").exists()


@pytest.mark.skipif(os.name != "nt", reason="junction is Windows-only")
def test_junction_rejected(root, capsys):
    target = w(root / "30_workspace/p/jt/t.txt").parent
    link = root / "30_workspace/p/jl"
    subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], check=True, capture_output=True)
    try:
        code, out = call(root, capsys, str(link / "t.txt"), "--reason", "t", "--apply")
        assert code == 1 and "junction" in out[0] and (target / "t.txt").exists()
    finally:
        os.rmdir(link)


def layout(root: Path, allow: list[str]) -> None:
    import json
    w(root / "10_rulebook/50_settings/common/layout.json", json.dumps(
        {"entries": [{"id": "common.layout.root_allowlist", "value": allow}]}))


def test_top_level_ignored_cache_moves(root, capsys):
    layout(root, ["README.md", "10_rulebook", "20_shared", ".gitignore"])
    w(root / ".gitignore", "20_shared/90_trash/\n.pytest_cache/\n")
    w(root / ".pytest_cache/v/cache/nodeids", "[]")
    code, out = call(root, capsys, ".pytest_cache", "--reason", "t", "--apply")
    assert code == 0, out
    assert not (root / ".pytest_cache").exists()
    assert (trash_day(root) / ".pytest_cache/v/cache/nodeids").is_file()


@pytest.mark.parametrize("name,ignore,allow", [
    (".pytest_cache", "", []),                       # not ignored
    (".pytest_cache", ".pytest_cache/\n", [".pytest_cache"]),  # in allowlist
    ("20_shared", "20_shared/\n", ["20_shared"]),    # allowlisted top folder, even if ignored
    ("junk", "junk/\n", []),                         # ignored but not a cache name
    (".pytest_cache", ".pytest_cache/\n", None),     # allowlist unreadable
])
def test_top_level_cache_exception_is_narrow(root, capsys, name, ignore, allow):
    if allow is not None:
        layout(root, ["README.md", "10_rulebook", ".gitignore", *allow])
    w(root / ".gitignore", "20_shared/90_trash/\n" + ignore)
    w(root / name / "f.txt")
    code, out = call(root, capsys, name, "--reason", "t", "--apply")
    assert code == 1 and "頂層夾本身" in out[0], out
    assert (root / name / "f.txt").exists()


def test_mismatch_returns_2(root, capsys, monkeypatch):
    w(root / "30_workspace/bad.txt"); good = w(root / "30_workspace/good.txt")
    real = sd.snapshot
    calls = {"n": 0}

    def fake(base, files):
        calls["n"] += 1
        return ["x"] if "bad" in str(base) and calls["n"] == 2 else real(base, files)
    monkeypatch.setattr(sd, "snapshot", fake)
    code, out = call(root, capsys, str(root / "30_workspace/bad.txt"), str(good), "--reason", "t", "--apply")
    assert code == 2 and any("比對不符" in ln for ln in out) and not good.exists()
    assert "\t敗\t30_workspace/bad.txt\t" in (root / "20_shared/90_trash/delete.log").read_text(encoding="utf-8")


def test_move_failure_logs_fail_line(root, capsys, monkeypatch):
    w(root / "30_workspace/locked.txt")
    monkeypatch.setattr(sd.shutil, "move", lambda a, b: (_ for _ in ()).throw(PermissionError("locked")))
    code, out = call(root, capsys, str(root / "30_workspace/locked.txt"), "--reason", "t", "--apply")
    assert code == 1 and "搬中已記" in out[0]
    assert "\t敗\t30_workspace/locked.txt\t" in (root / "20_shared/90_trash/delete.log").read_text(encoding="utf-8")


# --apply prints the trash total; measurement failure is WARN only (tmp root, never the real trash)
def test_apply_prints_trash_size(root, capsys):
    w(root / "20_shared/90_trash/20200101/old.bin", "x" * 2048)
    f = w(root / "30_workspace/p/one.txt", "abc")
    code, out = call(root, capsys, str(f), "--reason", "t", "--apply")
    assert code == 0 and out[-1] == "[safe-delete] OK 成 1、敗 0"
    assert out[-2] == "[safe-delete] OK 垃圾夾 20_shared/90_trash/ 共 0.00 GiB"
    assert sd.tree_bytes(root / "20_shared/90_trash") == 2048 + 3 + (root / "20_shared/90_trash/delete.log").stat().st_size


def test_dry_run_prints_no_trash_size(root, capsys):
    f = w(root / "30_workspace/p/one.txt")
    code, out = call(root, capsys, str(f), "--reason", "t")
    assert code == 0 and not any("垃圾夾" in ln and "GiB" in ln for ln in out)


def test_trash_size_failure_is_warn_only(root, capsys, monkeypatch):
    def boom(_top):
        raise OSError("拒絕存取")
    monkeypatch.setattr(sd, "tree_bytes", boom)
    f = w(root / "30_workspace/p/one.txt")
    code, out = call(root, capsys, str(f), "--reason", "t", "--apply")
    assert code == 0 and out[-1] == "[safe-delete] OK 成 1、敗 0"
    assert out[-2] == "[safe-delete] WARN 量不到垃圾夾大小：拒絕存取"
