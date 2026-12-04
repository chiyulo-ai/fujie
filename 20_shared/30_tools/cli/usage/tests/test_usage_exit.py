"""Exit-code regression for usage_screen (header and co-04: bad arguments exit 1)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import usage_screen as us  # noqa: E402


def test_bad_args_exit_1(tmp_path):
    assert us.main(["--timeout", "notanumber"], root=tmp_path) == 1
