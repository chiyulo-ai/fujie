"""Card-id regexes accept both old machine prefixes (L, X) and role prefixes (W, S, M).

Usage: python -m pytest -p no:cacheprovider 20_shared/30_tools/cli/card/tests/test_role_prefix_regex.py
Exit codes: pytest's (0 all passed, 1 failures).
"""
import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

CLI = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(CLI / "card"))
import card  # noqa: E402
import card_check  # noqa: E402


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.parametrize("cid", ["L0930", "X0001", "W0931", "S0932", "M0933"])
def test_card_regexes_accept_old_and_new(cid):
    assert card.ID_RE.match(cid)
    assert card.RETURN_RE.search(f"lead 退回 {cid} 補 D3")
    assert card_check.WAIT_RE.search(f"等 {cid} 交件")
    assert card_check.DISPOSE_RE.search(f"轉給 {cid}")
    cfg = json.loads((CLI / "check" / "config.json").read_text(encoding="utf-8"))
    assert re.match(_find(cfg, "id_pattern"), cid)
    assert re.match(_find(cfg, "card_dir_pattern"), cid)


def _find(obj, key):
    if isinstance(obj, dict):
        if key in obj:
            return obj[key]
        for v in obj.values():
            r = _find(v, key)
            if r is not None:
                return r
    return None


@pytest.mark.parametrize("cid", ["L0930", "W0931", "M0933"])
def test_bundle_and_denylist_regexes(cid):
    bundle = _load("bundle_t", CLI / "bundle" / "bundle.py")
    deny = _load("denylist_t", CLI / "denylist" / "denylist.py")
    assert bundle.PROVENANCE.search(f"規則（卡 {cid}）")
    assert deny.PROJECT_PATH_RE.search(f"20_shared/20_work/scratch/{cid}/x.md")
