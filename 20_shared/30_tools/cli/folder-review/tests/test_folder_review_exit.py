"""Exit-code regression for folder_review (co-04: bad arguments are a refusal, exit 1)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import folder_review as FR  # noqa: E402


def test_bad_args_exit_1():
    assert FR.main(["--max-usd", "notanumber"]) == 1
    assert FR.main(["--mode", "nope"]) == 1
