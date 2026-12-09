# Purpose: tests for prompt_board.py (section parse, chip placement data, dry run, refusals).
# Usage:   python -m pytest -p no:cacheprovider 20_shared/30_tools/skills/prompt-first/tests -q
# Exit:    pytest exit codes (0 all pass).
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
TOOL = HERE.parent / 'prompt_board.py'
sys.path.insert(0, str(HERE.parent))
import prompt_board as pb  # noqa: E402

MD = '''# 測試頁提示詞

前言不是區段。

## [E1] 定位
全頁說明。

## [E2] 名字
- 置中大字 </script> 不可斷掉
- 第 2 行

## [F10] 頁尾
最底一列。
'''

LAYOUT = '''<!doctype html>
<html><head><meta charset="utf-8"><title>t</title></head>
<body>
<div class="a" data-pf="E2">原本內容</div>
<footer id="F10">舊頁尾</footer>
</body></html>
'''


def run(*args, cwd):
    p = subprocess.run([sys.executable, str(TOOL), *args], cwd=cwd, capture_output=True)
    return p.returncode, p.stdout.decode('utf-8', 'replace')


def data_of(page):
    m = re.search(r'const DATA=(.*?);\n', page)
    return json.loads(m.group(1).replace('<\\/', '</'))


def test_parse_sections_order_and_body():
    s = pb.parse_sections(MD)
    assert [k for k, _, _ in s] == ['E1', 'E2', 'F10']
    assert [t for _, t, _ in s] == ['定位', '名字', '頁尾']
    assert s[1][2] == '- 置中大字 </script> 不可斷掉\n- 第 2 行'


def test_build_has_all_marks_and_escapes_script():
    page, data, dups = pb.build([MD], LAYOUT)
    assert list(data) == ['E1', 'E2', 'F10'] and dups == []
    assert data_of(page)['E2']['b'].startswith('- 置中大字 </script>')
    assert page.count('</script>') == 1
    assert page.index('pf-style') < page.index('</head>')
    assert page.index('pf-script') < page.index('</body>')


def test_build_is_idempotent_on_own_output():
    page, _, _ = pb.build([MD], LAYOUT)
    again, _, _ = pb.build([MD], page)
    assert again == page


def test_placed_marks_data_pf_and_id():
    assert pb.placed_marks(LAYOUT, {'E1': 1, 'E2': 1, 'F10': 1}) == {'E2', 'F10'}


def test_duplicate_mark_later_wins():
    _, data, dups = pb.build([MD, '## [E1] 新定位\n新內容\n'], LAYOUT)
    assert dups == ['E1'] and data['E1'] == {'t': '新定位', 'b': '新內容'}


def test_cli_dry_run_writes_nothing(tmp_path):
    (tmp_path / 'p.md').write_text(MD, encoding='utf-8')
    (tmp_path / 'l.html').write_text(LAYOUT, encoding='utf-8')
    before = sorted(x.name for x in tmp_path.iterdir())
    code, out = run('--md', 'p.md', '--layout', 'l.html', '--out', 'b.html', cwd=tmp_path)
    assert code == 0
    assert '[prompt-board] SKIP' in out and '路徑轉絕對' in out
    assert '進浮動清單 1 個：E1' in out
    assert sorted(x.name for x in tmp_path.iterdir()) == before


def test_cli_apply_and_refuse_existing(tmp_path):
    (tmp_path / 'p.md').write_text(MD, encoding='utf-8')
    code, out = run('--md', 'p.md', '--out', 'b.html', '--apply', cwd=tmp_path)
    assert code == 0, out
    page = (tmp_path / 'b.html').read_text(encoding='utf-8')
    assert list(data_of(page)) == ['E1', 'E2', 'F10']
    assert not (tmp_path / 'b.html').read_bytes().startswith(b'\xef\xbb\xbf')
    code, out = run('--md', 'p.md', '--out', 'b.html', '--apply', cwd=tmp_path)
    assert code == 1 and '已存在' in out
    code, out = run('--md', 'p.md', '--out', 'b.html', '--apply', '--force', cwd=tmp_path)
    assert code == 0


@pytest.mark.parametrize('md,msg', [('# 沒有區段\n', '沒有'), (None, '找不到')])
def test_cli_refusals(tmp_path, md, msg):
    if md is not None:
        (tmp_path / 'p.md').write_text(md, encoding='utf-8')
    code, out = run('--md', 'p.md', '--out', 'b.html', '--apply', cwd=tmp_path)
    assert code == 1 and msg in out and not (tmp_path / 'b.html').exists()
