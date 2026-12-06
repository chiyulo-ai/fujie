"""patch_stage.py tests: a throwaway git repo (10_rulebook + 20_shared) in tmp_path; no real data."""
from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("patch_stage_mod", HERE.parent / "patch_stage.py")
ps = importlib.util.module_from_spec(SPEC)
sys.modules["patch_stage_mod"] = ps
SPEC.loader.exec_module(ps)

RULE = "10_rulebook/a.md"
FLAT = "10_rulebook%2Fa.md"


def git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                   check=True, capture_output=True)


@pytest.fixture
def root(tmp_path: Path) -> Path:
    r = tmp_path / "root"
    (r / "10_rulebook").mkdir(parents=True)
    (r / "20_shared" / "20_work" / "scratch").mkdir(parents=True)
    (r / RULE).write_bytes(b"line1\nline2\nline3\n")
    (r / ".gitignore").write_bytes(b"20_shared/20_work/scratch/*\n")
    (r / ".gitattributes").write_bytes(b"* -text\n")  # same as the real root; no CRLF conversion
    git(r, "init", "-q")
    git(r, "add", "-A")
    git(r, "commit", "-q", "-m", "init")
    return r


def run(root: Path, *args: str) -> int:
    return ps.main(["--root", str(root), *args])


def stage(root: Path) -> Path:
    return root / "20_shared/20_work/scratch/LT01/stage"


def test_export_dry_run_writes_nothing(root):
    assert run(root, "export", "--card", "LT01", str(root / RULE)) == 0
    assert not stage(root).exists()


def test_export_copies_head_bytes(root):
    (root / RULE).write_bytes(b"dirty worktree\n")
    assert run(root, "export", "--card", "LT01", str(root / RULE), "--apply") == 0
    assert (stage(root) / FLAT).read_bytes() == b"line1\nline2\nline3\n"


def test_export_refuses_file_not_in_head(root):
    assert run(root, "export", "--card", "LT01", str(root / "10_rulebook/new.md"), "--apply") == 1
    assert not stage(root).exists()


def test_make_patch_passes_check(root, capsys):
    run(root, "export", "--card", "LT01", str(root / RULE), "--apply")
    (stage(root) / FLAT).write_bytes(b"line1\nLINE2\nline3\n")
    new = stage(root) / "10_rulebook%2Fb.md"
    new.write_bytes(b"new\n")
    assert run(root, "make", "--card", "LT01", "--apply") == 0
    patch = root / "20_shared/20_work/scratch/LT01/p1.patch"
    text = patch.read_text(encoding="utf-8")
    assert "-line2\n+LINE2\n" in text and "new file mode 100644" in text
    assert "git apply --check 過" in capsys.readouterr().out
    assert run(root, "check", str(patch)) == 0
    assert not (root / "20_shared/20_work/scratch/LT01/.patch-stage.index").exists()
    git(root, "apply", str(patch))
    assert (root / RULE).read_bytes() == b"line1\nLINE2\nline3\n"


def test_make_dry_run_does_not_write(root):
    run(root, "export", "--card", "LT01", str(root / RULE), "--apply")
    (stage(root) / FLAT).write_bytes(b"x\n")
    assert run(root, "make", "--card", "LT01") == 0
    assert not (root / "20_shared/20_work/scratch/LT01/p1.patch").exists()


def test_make_refuses_when_no_change(root):
    run(root, "export", "--card", "LT01", str(root / RULE), "--apply")
    assert run(root, "make", "--card", "LT01", "--apply") == 1


def test_check_fails_after_tree_changes(root, capsys):
    run(root, "export", "--card", "LT01", str(root / RULE), "--apply")
    (stage(root) / FLAT).write_bytes(b"line1\nLINE2\nline3\n")
    assert run(root, "make", "--card", "LT01", "--apply") == 0
    (root / RULE).write_bytes(b"line1\nother\nline3\n")
    capsys.readouterr()
    assert run(root, "check", str(root / "20_shared/20_work/scratch/LT01/p1.patch")) == 1
    assert "FAIL" in capsys.readouterr().out


def test_bad_card_name_refused(root):
    assert run(root, "export", "--card", "../x", str(root / RULE), "--apply") == 1


DENY_GLOBS = ["**/10_rulebook/*.md", "**/10_rulebook/*.json", "**/10_rulebook/60_roles/**",
              "**/.claude/**", "**/20_shared/10_agents/**"]
TARGETS = ["10_rulebook/a.md", "10_rulebook/denylist.json", "10_rulebook/60_roles/functional/builder.md",
           ".claude/settings.json", "20_shared/10_agents/claude-code/launch/settings/worker.json"]


def test_flat_stage_path_misses_deny_globs():
    from pathlib import PurePosixPath
    if not hasattr(PurePosixPath, "full_match"):  # F145 (L####): full_match is Python 3.13+
        pytest.skip("PurePosixPath.full_match 要 Python 3.13 以上")
    base = "20_shared/20_work/scratch/LT01/stage/"
    for rel in TARGETS:
        nested = PurePosixPath(base + rel)
        flat = PurePosixPath(base + ps.flat_name(rel))
        assert any(nested.full_match(g) for g in DENY_GLOBS), rel  # old layout was denied
        assert not any(flat.full_match(g) for g in DENY_GLOBS), rel


@pytest.mark.parametrize("rel", ["10_rulebook/a.md", "a/b%2Fc.md", "x%25y/z.md", "top.md", "a/__init__.py"])
def test_flat_name_round_trip(rel):
    assert "/" not in ps.flat_name(rel)
    assert ps.from_flat(ps.flat_name(rel)) == rel


def test_make_accepts_nested_stage_copy(root):
    nested = stage(root) / RULE
    nested.parent.mkdir(parents=True)
    nested.write_bytes(b"line1\nLINE2\nline3\n")
    assert run(root, "make", "--card", "LT01", "--apply") == 0
    git(root, "apply", str(root / "20_shared/20_work/scratch/LT01/p1.patch"))
    assert (root / RULE).read_bytes() == b"line1\nLINE2\nline3\n"


def test_make_fails_on_duplicate_target(root, capsys):
    run(root, "export", "--card", "LT01", str(root / RULE), "--apply")
    nested = stage(root) / RULE
    nested.parent.mkdir(parents=True)
    nested.write_bytes(b"dup\n")
    assert run(root, "make", "--card", "LT01", "--apply") == 2
    assert "同一檔" in capsys.readouterr().out
    assert not (root / "20_shared/20_work/scratch/LT01/p1.patch").exists()


def test_paste_keeps_only_patches_that_check(root, capsys):
    # a batch of handed-over patches where some no longer apply on the moved HEAD
    run(root, "export", "--card", "LT01", str(root / RULE), "--apply")
    (stage(root) / FLAT).write_bytes(b"line1\nLINE2\nline3\n")
    run(root, "make", "--card", "LT01", "--apply")
    good = root / "20_shared/20_work/scratch/LT01/p1.patch"
    bad = root / "20_shared/20_work/scratch/LT01/bad.patch"
    bad.write_bytes(good.read_bytes().replace(b"-line2", b"-gone2"))
    out = root / "20_shared/20_work/scratch/LT01/paste.txt"
    assert run(root, "paste", "--out", str(out), str(good), str(bad)) == 1
    assert not out.exists()
    assert run(root, "paste", "--out", str(out), str(good), str(bad), "--apply") == 1
    o = capsys.readouterr().out
    assert "不進貼上檔" in o and "bad.patch" in o and "1 行過 check，1 份不過" in o
    assert out.read_bytes() == b"git apply 20_shared/20_work/scratch/LT01/p1.patch\n"


def test_constants():
    assert ps.SCRATCH_REL == "20_shared/20_work/scratch"
    assert ps.TOOL == "[patch-stage]"
