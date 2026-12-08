"""check.py --precommit reads the git index, not the work tree; fake roots in tmp_path only."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("check_staged_mod", HERE.parent / "check.py")
check = importlib.util.module_from_spec(SPEC)
sys.modules["check_staged_mod"] = check
SPEC.loader.exec_module(check)
CFG = check.load_config()
IDN = "40_" + "identity"  # composed so te-no-real-path does not flag fixture names
BOM = b"\xef\xbb\xbf"
RUN_LOG = "20_shared/20_work/usage/check_runs.jsonl"  # check.py appends here by design (W1044 R1)


def w(root: Path, rel: str, data: bytes | str = "x\n") -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data.encode("utf-8") if isinstance(data, str) else data)
    return p


def git(root: Path, *a: str) -> str:
    r = subprocess.run(["git", "-C", str(root), "-c", "user.email=t@example.invalid", "-c", "user.name=t", *a],
                       capture_output=True, check=True)
    return r.stdout.decode("utf-8", "replace")


@pytest.fixture
def root(tmp_path: Path) -> Path:
    r = tmp_path / "root"
    for d in ("10_rulebook", "20_shared", "30_workspace", "90_archive"):
        (r / d).mkdir(parents=True)
    w(r, "README.md", "---\ntype: Readme\ntitle: t\nstatus: draft\n---\n")
    w(r, ".gitignore", "20_shared/20_work/usage/\n")  # same as the real repo: check.py's run log (W1044)
    w(r, "10_rulebook/enforcement.json", json.dumps({"entries": []}))
    git(r, "init", "-q")
    git(r, "add", "-A")
    git(r, "commit", "-q", "-m", "init:x-y", "--no-verify")
    return r


def main(root: Path, *argv: str) -> int:
    return check.main(["--precommit", *argv], root=root)


def snapshot(root: Path) -> dict[str, tuple[int, bytes]]:
    return {p.relative_to(root).as_posix(): (p.stat().st_mtime_ns, p.read_bytes())
            for p in root.rglob("*") if p.is_file() and ".git" not in p.relative_to(root).parts
            and p.relative_to(root).as_posix() != RUN_LOG}


def test_staged_bad_worktree_good_fails(root, capsys):
    w(root, "20_shared/a.txt", BOM + b"x\n")
    git(root, "add", "20_shared/a.txt")
    w(root, "20_shared/a.txt", b"x\n")  # fixed on disk, not staged: the commit still carries the BOM
    assert main(root, "--only", "text-encoding") == 1
    assert "20_shared/a.txt：有 BOM" in capsys.readouterr().out


def test_staged_good_worktree_bad_passes_and_worktree_untouched(root, capsys):
    w(root, "20_shared/a.txt", b"x\n")
    git(root, "add", "20_shared/a.txt")
    w(root, "20_shared/a.txt", BOM + b"other session, unstaged\n")
    w(root, "20_shared/b.txt", BOM + b"untracked, not staged\n")
    before = snapshot(root)
    status = git(root, "status", "--porcelain")
    assert main(root, "--only", "text-encoding") == 0, capsys.readouterr().out
    assert snapshot(root) == before and git(root, "status", "--porcelain") == status


def test_root_allowlist_precommit_sees_staged_only(root, capsys):
    # an untracked download in the root (Godot .tpz) blocked every session's commit
    w(root, "Godot_export_templates.tpz", b"zip")
    assert main(root, "--only", "root-allowlist") == 0, capsys.readouterr().out
    assert check.main(["--only", "root-allowlist"], root=root) == 1  # the full run still lists it
    capsys.readouterr()
    git(root, "add", "Godot_export_templates.tpz")
    assert main(root, "--only", "root-allowlist") == 1
    assert "Godot_export_templates.tpz" in capsys.readouterr().out


def test_default_files_are_staged_paths_only(root):
    w(root, "20_shared/staged.txt")
    w(root, "README.md", "changed but not staged\n")
    git(root, "add", "20_shared/staged.txt")
    c = check.Ctx(root, CFG)
    assert c.staged_paths() == ["20_shared/staged.txt"]
    git(root, "rm", "-q", "--cached", "20_shared/staged.txt")
    assert c.staged_paths() == []


def test_ctx_raw_size_head_from_index(root):
    w(root, "20_shared/a.md", "index\n")
    git(root, "add", "20_shared/a.md")
    w(root, "20_shared/a.md", "work tree is longer\n")
    w(root, "20_shared/new.md", "untracked\n")
    c = check.Ctx(root, CFG, ["20_shared/a.md", "20_shared/new.md"])
    c.staged = True
    assert c.raw("20_shared/a.md") == b"index\n" and c.size("20_shared/a.md") == 6
    assert c.head("20_shared/a.md", 3) == b"ind"
    assert c.raw("20_shared/new.md") == b"untracked\n"  # untracked: not in the index, read from disk as before
    assert c.text("README.md").startswith("---")  # index file outside the scoped list: single fetch


def test_deleted_on_disk_still_checked(root):
    w(root, "20_shared/gone.txt", BOM + b"x\n")
    git(root, "add", "20_shared/gone.txt")
    (root / "20_shared/gone.txt").unlink()
    c = check.Ctx(root, CFG, ["20_shared/gone.txt"])
    c.staged = True
    assert "20_shared/gone.txt" in c.versioned()
    assert check.CHECKS["text-encoding"](c).status == "FAIL"


def test_no_read_prefix_not_read_from_index(root):
    rel = f"20_shared/{IDN}/k.txt"
    w(root, rel, "value\n")
    git(root, "add", "-f", rel)
    c = check.Ctx(root, CFG, [rel])
    c.staged = True
    assert c.raw(rel) is None and c.head(rel) is None and c.size(rel) == 6


def test_forbidden_size_and_binary_from_index(root):
    w(root, "20_shared/big.txt", b"y" * 3000)
    w(root, "20_shared/bin.txt", b"a\0b")
    git(root, "add", "20_shared/big.txt", "20_shared/bin.txt")
    w(root, "20_shared/big.txt", b"small\n")
    w(root, "20_shared/bin.txt", b"text now\n")
    c = check.Ctx(root, CFG, ["20_shared/big.txt", "20_shared/bin.txt"])
    c.staged = True
    c._settings_cache[CFG["max_file_mb_setting"]] = 0.002
    r = check.CHECKS["git-forbidden-files"](c)
    text = "\n".join(r.details)
    assert r.status == "FAIL" and "20_shared/big.txt：3,000 B" in text and "20_shared/bin.txt：二進位" in text


def test_card_schema_lints_staged_blob(root):
    lint = ("import sys, pathlib\n"
            "for a in sys.argv[2:]:\n"
            "    p = pathlib.Path(a)\n"
            "    print('[card] FAIL ' + a + ' ' + p.read_text(encoding='utf-8').splitlines()[0])\n"
            "sys.exit(1)\n")
    w(root, CFG["card"]["lint_tool"], lint)
    card = f"{CFG['card']['dirs'][0]}L0001_t.md"
    w(root, card, "STAGED\n")
    git(root, "add", card)
    w(root, card, "WORKTREE\n")
    c = check.Ctx(root, CFG, [card])
    c.staged = True
    r = check.CHECKS["card-schema"](c)
    text = "\n".join(r.details)
    assert r.status == "FAIL" and "STAGED" in text and "WORKTREE" not in text
    assert "（暫存區）" in text and "check-staged-" not in text  # temp path rewritten in the output
    tmp_parent = root / CFG["staged_tmp_dir"]
    assert not any(tmp_parent.glob("check-staged-*"))  # temp copies cleaned up


def test_no_git_falls_back_to_disk(tmp_path, capsys):
    r = tmp_path / "root"
    for d in ("10_rulebook", "20_shared", "30_workspace", "90_archive"):
        (r / d).mkdir(parents=True)
    w(r, "README.md", "---\ntype: Readme\ntitle: t\nstatus: draft\n---\n")
    w(r, "20_shared/a.txt", BOM + b"x\n")
    assert main(r, "--only", "text-encoding") == 1
    assert "20_shared/a.txt：有 BOM" in capsys.readouterr().out
