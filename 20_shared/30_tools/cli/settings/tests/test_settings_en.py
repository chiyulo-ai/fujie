"""settings.py check: disposition accepts Chinese and English values (card L####). Fixtures under tmp_path."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import settings as S  # noqa: E402
from test_settings import entry, root, run, write  # noqa: E402,F401  (root is a fixture)


@pytest.mark.parametrize("disp", ["採用", "adopt"])
def test_disposition_zh_en(root, capsys, disp):
    write(root, "legacy/x.json", "legacy.x", [
        entry("legacy.x.a", status="legacy", disposition=disp, adopted_as="common.quota.wrap"),
    ])
    S.main(["--root", str(root), "index", "--apply"])
    run(root, "check")
    assert "legacy.x.a：disposition" not in capsys.readouterr().out
