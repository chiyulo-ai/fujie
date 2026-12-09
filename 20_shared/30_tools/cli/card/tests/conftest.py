"""Card L####: tests run without the caller's session identity, so the self-close guard sees an empty env
unless a test sets AI_SESSION / AI_ROLE itself (the launcher sets both in real sessions).
git_repo: copies a session-wide template .git (init + user + hooksPath) instead of 4 git calls per test."""
import shutil
import subprocess
from pathlib import Path

import pytest


@pytest.fixture(scope="session")
def _git_template(tmp_path_factory) -> Path:
    t = tmp_path_factory.mktemp("git-template")
    for args in (["init", "-q"], ["config", "user.email", "t@example.invalid"], ["config", "user.name", "t"],
                 ["config", "core.hooksPath", ".git/hooks"]):
        subprocess.run(["git", *args], cwd=t, capture_output=True, check=True)
    return t / ".git"


@pytest.fixture()
def git_repo(_git_template):
    """Call with a folder: makes it a fresh git repo with the same config as the 4-call setup."""
    def make(path: Path) -> Path:
        shutil.copytree(_git_template, Path(path) / ".git")
        return Path(path)
    return make


@pytest.fixture(autouse=True)
def _no_session_identity(monkeypatch):
    monkeypatch.delenv("AI_SESSION", raising=False)
    monkeypatch.delenv("AI_ROLE", raising=False)
