"""git-hooks/pre-commit, commit-msg (card L####): run in a temp repo via core.hooksPath; nothing outside tmp_path is written."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
TOOL = HERE.parent
ROOT = next(p for p in HERE.parents if (p / "10_rulebook").is_dir() and (p / "20_shared").is_dir())
CHECK_REL = "20_shared/30_tools/cli/check"
# composed at runtime so this source file itself holds no key-shaped string
FAKE_KEY = "gh" + "p_" + "Zq7Xw2Lm9Rt4Vb8Nc1Kd6Hs3Jf5Pg0Ty2Ue7"
GOOD_MSG = "test:hooks-commit"



def find_sh() -> str | None:
    """sh on PATH, else Git for Windows' bin/sh.exe found above `git --exec-path` (PowerShell has no sh on PATH)."""
    found = shutil.which("sh")
    if found:
        return found
    r = subprocess.run(["git", "--exec-path"], capture_output=True)
    if r.returncode != 0:
        return None
    for p in Path(r.stdout.decode().strip()).parents:
        if (p / "bin" / "sh.exe").is_file():
            return str(p / "bin" / "sh.exe")
    return None


SH = find_sh()


def git(repo: Path, *a: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), "-c", "user.email=t@example.invalid", "-c", "user.name=t", *a],
                          capture_output=True, check=check)


def w(repo: Path, rel: str, data: bytes | str) -> None:
    p = repo / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data.encode("utf-8") if isinstance(data, str) else data)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    # missing tools fail, not skip: a skipped run would hide that the fake-secret test never ran (review L####)
    assert shutil.which("gitleaks"), "gitleaks not on PATH"
    assert SH, "sh not found (PATH or Git for Windows bin/sh.exe)"
    for n in ("pre-commit", "commit-msg"):
        syn = subprocess.run([SH, "-n", str(TOOL / "git-hooks" / n)], capture_output=True)
        assert syn.returncode == 0, syn.stderr
    r = tmp_path / "repo"
    for d in ("10_rulebook", "20_shared", "30_workspace", "90_archive"):
        (r / d).mkdir(parents=True)
    w(r, "README.md", "---\ntype: Readme\ntitle: t\nstatus: draft\n---\n")
    w(r, "10_rulebook/enforcement.json", '{"entries": []}\n')
    w(r, "10_rulebook/50_settings/agents/x/models.json", '{"models": [{"id": "fake-model-9"}]}\n')
    # settings stub: check.py loads cli/settings/settings.py for common.git.max_file_mb
    w(r, "20_shared/30_tools/cli/settings/settings.py",
      "def load_value(sid, root=None, default=None):\n    return {'common.git.max_file_mb': 5}.get(sid, default)\n")
    shutil.copy2(ROOT / ".gitleaks.toml", r / ".gitleaks.toml")
    for n in ("check.py", "config.json"):
        w(r, f"{CHECK_REL}/{n}", (TOOL / n).read_bytes())
    for n in ("pre-commit", "commit-msg"):
        w(r, f"{CHECK_REL}/git-hooks/{n}", (TOOL / "git-hooks" / n).read_bytes())
    git(r, "init", "-q")
    git(r, "add", "-A")
    git(r, "commit", "-q", "-m", "init:x-y", "--no-verify")
    git(r, "config", "core.hooksPath", f"{CHECK_REL}/git-hooks")
    return r


def commit(repo: Path, msg: str = GOOD_MSG) -> subprocess.CompletedProcess:
    return git(repo, "commit", "-q", "-m", msg, check=False)


def head(repo: Path) -> str:
    return git(repo, "rev-parse", "HEAD").stdout.decode().strip()


def test_clean_commit_passes_and_unstaged_edit_kept(repo):
    w(repo, "20_shared/a.txt", "staged\n")
    git(repo, "add", "20_shared/a.txt")
    w(repo, "README.md", "---\ntype: Readme\ntitle: other session\nstatus: draft\n---\n")
    before = (repo / "README.md").read_bytes()
    r = commit(repo)
    assert r.returncode == 0, (r.stdout + r.stderr).decode("utf-8", "replace")
    assert git(repo, "show", "--name-only", "--format=", "HEAD").stdout.decode().split() == ["20_shared/a.txt"]
    assert (repo / "README.md").read_bytes() == before
    assert git(repo, "status", "--porcelain", "--untracked-files=no").stdout.decode().strip() == "M README.md"


def test_fake_secret_blocked(repo):
    w(repo, "20_shared/leak.txt", f"token = {FAKE_KEY}\n")
    git(repo, "add", "20_shared/leak.txt")
    old = head(repo)
    r = commit(repo)
    assert r.returncode != 0 and head(repo) == old
    out = r.stdout + r.stderr
    assert b"leaks found: 1" in out and b"[check]" not in out  # gitleaks stopped it before check.py ran


def test_secret_only_in_worktree_not_blocked(repo):
    w(repo, "20_shared/a.txt", "clean\n")
    git(repo, "add", "20_shared/a.txt")
    w(repo, "20_shared/a.txt", f"token = {FAKE_KEY}\n")  # unstaged: not part of the commit
    r = commit(repo)
    assert r.returncode == 0, (r.stdout + r.stderr).decode("utf-8", "replace")


def test_check_fail_on_staged_content_blocks(repo):
    w(repo, "20_shared/a.txt", b"\xef\xbb\xbfx\n")
    git(repo, "add", "20_shared/a.txt")
    w(repo, "20_shared/a.txt", b"x\n")
    old = head(repo)
    r = commit(repo)
    assert r.returncode != 0 and head(repo) == old
    assert "有 BOM" in (r.stdout + r.stderr).decode("utf-8", "replace")


def test_missing_gitleaks_stops_with_hint(repo):
    # F089 (L####): without gitleaks on PATH the hook names it and exits 1
    git_dir = str(Path(shutil.which("git")).parent)
    import os
    if shutil.which("gitleaks", path=os.pathsep.join([git_dir, str(Path(SH).parent)])):
        pytest.skip("gitleaks 與 git 同夾，無法造出缺 gitleaks 的 PATH")
    env = {**os.environ, "PATH": os.pathsep.join([str(Path(SH).parent), git_dir])}
    p = subprocess.run([SH, f"{CHECK_REL}/git-hooks/pre-commit"], cwd=repo, env=env, capture_output=True)
    assert p.returncode == 1 and b"STOP" in p.stdout and "gitleaks".encode() in p.stdout, p.stdout + p.stderr


def test_hooks_probe_python3_then_python():
    # F090 (L####): both hooks pick python3 or python by a version probe, never a bare python
    for n in ("pre-commit", "commit-msg"):
        src = (TOOL / "git-hooks" / n).read_text(encoding="utf-8")
        assert "for c in python3 python; do" in src and 'exec "$PY" -X utf8' in src and "exec python " not in src


def test_bad_commit_msg_blocked(repo):
    w(repo, "20_shared/a.txt", "x\n")
    git(repo, "add", "20_shared/a.txt")
    old = head(repo)
    r = commit(repo, "bad message")
    assert r.returncode != 0 and head(repo) == old
    assert "dl-commit-msg" in (r.stdout + r.stderr).decode("utf-8", "replace")
