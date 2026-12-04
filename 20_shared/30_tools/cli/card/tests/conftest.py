"""Card L####: tests run without the caller's session identity, so the self-close guard sees an empty env
unless a test sets AI_SESSION / AI_ROLE itself (the launcher sets both in real sessions)."""
import pytest


@pytest.fixture(autouse=True)
def _no_session_identity(monkeypatch):
    monkeypatch.delenv("AI_SESSION", raising=False)
    monkeypatch.delenv("AI_ROLE", raising=False)
