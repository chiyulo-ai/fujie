"""Exit-code regression for clean_review and handoff (co-04: bad arguments are a refusal, exit 1)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import clean_review as CR  # noqa: E402
import handoff  # noqa: E402


def test_bad_args_exit_1():
    assert CR.main(["--no-such-flag"]) == 1
    try:
        rc = handoff.main(["no-such-cmd"])
    except SystemExit as e:
        rc = e.code
    assert rc == 1
