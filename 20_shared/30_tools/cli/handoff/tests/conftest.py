"""Shared test setup for handoff.

Card L#### D3: `start` now refuses when the pre-handoff check fails. Tests written before that
assume ct-07 step 1 is done, so this writes the outgoing owner's last reply before each `start`.
Tests of the refusal itself mark `@pytest.mark.strict_check` to skip this.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import handoff  # noqa: E402


def pytest_configure(config):
    config.addinivalue_line("markers", "strict_check: start runs the pre-handoff check as is")


@pytest.fixture(autouse=True)
def _no_session_identity(monkeypatch):
    # card.py refuses --owner from worker sessions; tests must not inherit the caller's identity.
    monkeypatch.delenv("AI_SESSION", raising=False)
    monkeypatch.delenv("AI_ROLE", raising=False)


@pytest.fixture(autouse=True)
def _last_reply_before_start(request, monkeypatch):
    if request.node.get_closest_marker("strict_check"):
        return
    real = handoff.cmd_start

    def start(a, root):
        p = handoff.C.find_card(root, a.card)
        old = a.as_ or handoff.C.read_card(p)["head"].get("owner", "")
        if old:
            r = handoff.last_reply_path(root, old)
            if not r.is_file():
                r.parent.mkdir(parents=True, exist_ok=True)
                r.write_bytes("測試：最後回覆\n未提交：無\n".encode("utf-8"))
        return real(a, root)
    monkeypatch.setattr(handoff, "cmd_start", start)
