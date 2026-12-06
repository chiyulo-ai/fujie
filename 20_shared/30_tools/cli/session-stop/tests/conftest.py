"""Shared test setup for session-stop.
card.py refuses --owner from worker sessions, so tests must not inherit the caller's AI_SESSION / AI_ROLE.
Run: python -m pytest 20_shared/30_tools/cli/session-stop/tests -q -p no:cacheprovider
"""
import pytest


@pytest.fixture(autouse=True)
def _no_session_identity(monkeypatch):
    monkeypatch.delenv("AI_SESSION", raising=False)
    monkeypatch.delenv("AI_ROLE", raising=False)
