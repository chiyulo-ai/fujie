import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bundle  # noqa: E402


@pytest.mark.parametrize('text, want', [
    ('', 0),
    (None, 0),
    (' \n\t ', 0),
    # CJK: 1 char = 1
    ('中文字數', 4),
    ('先查證再下結論', 7),
    # CJK punctuation and other symbols: 1 char = 1
    ('中文，標點。', 6),
    ('〔check: co-header〕', 5),
    # English: 1 word = 1
    ('Verify before you conclude', 4),
    ("don't stop", 2),
    ('co-01 header', 2),
    ('end.', 1),
    # mixed
    ('用 Python 3 寫', 4),
    ('寫進卡的Notes', 5),
    ('rm -rf', 3),
    ('**bold**', 5),
    # paths and numbers: 1 path or number = 1
    ('20_shared/30_tools/cli/bundle/bundle.py', 1),
    ('20_shared\\30_tools\\cli\\bundle', 1),
    ('`10_rulebook\\denylist.json`', 3),
    ('2026-12-02 09:54', 4),
    ('上限 6000 字', 4),
    ('3.14', 1),
])
def test_count_fixed_values(text, want):
    assert bundle.count(text) == want


def test_count_never_exceeds_non_space_chars():
    samples = ['中文 English 混排，含 path/to/file.py 與 1,000 個 token。', 'a b c', '！？「」', 'x\\y/z-w']
    for s in samples:
        assert bundle.count(s) <= len(re.sub(r'\s+', '', s))


def test_english_counts_far_below_char_count():
    en = 'Check first, then conclude; mark anything unchecked as unverified.'
    assert bundle.count(en) == 11 and len(re.sub(r'\s+', '', en)) == 58
