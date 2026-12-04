"""session_stop.permit bilingual Log labels (card L####): Chinese and English lines both count."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import session_stop as S  # noqa: E402
from test_session_stop import make_card, root  # noqa: E402,F401  (root is a fixture)

C = S.C


@pytest.mark.parametrize("ln", ["交棒：s-old → s-new；s-old 待命，不改檔", "Handoff: s-old → s-new; s-old on standby"])
def test_permit_successor_opened_zh_en(root, ln):
    p = make_card(root, "s-new", "s-old", [ln])
    assert S.permit(C.read_card(p), "s-new", "s-old")[0]


@pytest.mark.parametrize("ln", ["放行關前任：s-old（上任 25 分）", "Release predecessor: s-old (25 min in term)"])
def test_permit_after_release_zh_en(root, ln):
    p = make_card(root, "s-new", "", [ln])
    assert S.permit(C.read_card(p), "s-old", "s-new")[0]
