"""Tests for the root pre-commit config and gitleaks setup (guards secret-scan, pre-commit-check)."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "10_rulebook").is_dir() and (p / "20_shared").is_dir())
# composed at runtime so this source file itself holds no key-shaped string
FAKE_KEY = "gh" + "p_" + "Zq7Xw2Lm9Rt4Vb8Nc1Kd6Hs3Jf5Pg0Ty2Ue7"


def test_config_lists_hooks():
    text = (ROOT / ".pre-commit-config.yaml").read_text(encoding="utf-8")
    for hook in ("id: gitleaks", "id: check-structure", "id: commit-msg", "--precommit --strict", "repo: local"):
        assert hook in text


def git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


def gitleaks_staged(repo: Path) -> int:
    r = subprocess.run(["gitleaks", "git", "--pre-commit", "--staged", "--no-banner", "--redact",
                        "--config", str(ROOT / ".gitleaks.toml"), str(repo)], capture_output=True)
    return r.returncode


@pytest.mark.skipif(shutil.which("gitleaks") is None, reason="gitleaks not installed")
def test_gitleaks_blocks_staged_secret_and_allows_fixture(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q")
    (repo / "ok.txt").write_text("hello\n", encoding="utf-8")
    git(repo, "add", "ok.txt")
    assert gitleaks_staged(repo) == 0
    (repo / "fixtures_ok").mkdir()
    fx = repo / "tool" / "tests" / "fixtures"
    fx.mkdir(parents=True)
    (fx / "token.txt").write_text(f"token = {FAKE_KEY}\n", encoding="utf-8")
    git(repo, "add", "-A")
    assert gitleaks_staged(repo) == 0
    (repo / "leak.py").write_text(f'TOKEN = "{FAKE_KEY}"\n', encoding="utf-8")
    git(repo, "add", "leak.py")
    assert gitleaks_staged(repo) == 1
