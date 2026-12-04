# bundle.py strip_provenance: Chinese and English source notes are both stripped (card L####).
import importlib.util
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parents[1] / 'bundle.py'
spec = importlib.util.spec_from_file_location('bundle_en_under_test', TOOL)
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)


@pytest.mark.parametrize('src,want', [
    ('- **co-01** 檔頭寫 3 項（卡 L0123）。', '- **co-01** 檔頭寫 3 項。'),
    ('- **co-01** 檔頭寫 3 項（使用者 2026-11-30）。', '- **co-01** 檔頭寫 3 項。'),
    ('- **co-01** Header has 3 items (card L0123).', '- **co-01** Header has 3 items.'),
    ('- **co-01** Header has 3 items (research 2026-11, user 2026-11-30).', '- **co-01** Header has 3 items.'),
    ('- **co-01** Keep (the default) text.', '- **co-01** Keep (the default) text.'),
])
def test_strip_provenance_zh_en(src, want):
    assert b.strip_provenance(src) == want
