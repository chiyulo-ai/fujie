"""Exit-code regression for library (co-04: refusals with nothing changed exit 1, not 2)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import library as L  # noqa: E402


def test_refusals_exit_1(tmp_path):
    assert L.main(["--no-such-flag"]) == 1
    assert L.main(["check", "--today", "bad-date", "--root", str(tmp_path)]) == 1
    assert L.main(["check", "--root", str(tmp_path / "missing")]) == 1
