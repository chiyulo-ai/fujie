# Purpose: regression tests for lessons/report.py with self-built fixtures (card L####; meta input L####).
# Usage: python -m pytest 20_shared/30_tools/cli/lessons -q -p no:cacheprovider
# Exit: pytest exit codes
import json
import pathlib
import subprocess
import sys

TOOL = pathlib.Path(__file__).resolve().parents[1] / 'report.py'

ROWS = [
    # key, loc, role, recur, dup, cls, prob, fix
    'grep-scope-too-wide\ta.md:1\tbuilder\t\t\tx\tp\tf',
    'grep-scope-too-wide\tb.md:2\treviewer\t再犯\t\tx\tp\tf',
    'grep-scope-too-wide\tc.md:3\tbuilder\t\tcarry\tx\tp\tf',
    'other\td.md:4\tlead\t\t\tx\tp\tf',
]

META = {
    'title': 'TEST 教訓盤點',
    'intro': ['- 說明：測試用'],
    'keys': {
        'grep-scope-too-wide': {'lesson': '範圍太寬', 'handled': '部分', 'suggestion': 'Notes'},
        'cli-usage-guess-retry': {'lesson': '參數靠猜', 'handled': '否', 'suggestion': '程式'},
        'other': {'lesson': '未歸類的單次教訓', 'handled': '個別判', 'suggestion': '見 tsv'},
    },
    'extra': {'cli-usage-guess-retry': ['20_shared/20_work/scratch/X/result.md:29']},
    'lead_extra': [['教訓甲', 'lead.md:1', '否', 'Notes']],
}


def run(tmp_path, rows, meta=META):
    src = tmp_path / 'classified.tsv'
    src.write_bytes(('\n'.join(rows) + '\n').encode('utf-8'))
    m = tmp_path / 'meta.json'
    m.write_text(json.dumps(meta, ensure_ascii=False), encoding='utf-8')
    out = tmp_path / 'report.md'
    p = subprocess.run([sys.executable, str(TOOL), str(src), str(out), '--meta', str(m)], capture_output=True)
    return p, out


def test_counts_and_ranking(tmp_path):
    p, out = run(tmp_path, ROWS)
    assert p.returncode == 0, p.stderr
    assert b'[report] OK keys=2 top=1' in p.stdout
    text = out.read_text(encoding='utf-8')
    # dup row skipped: 2 locs, 1 recurrence, roles counted
    assert '| 1 | grep-scope-too-wide |' in text
    assert '| 2（再犯 1） | builder 1／reviewer 1 |' in text
    # 'other' is excluded from the top table but listed in the full table
    assert '| other | 未歸類的單次教訓 | 1 | 0 | lead 1 | d.md:4 |' in text
    assert '| 教訓甲 | lead.md:1 | 否 | Notes |' in text
    assert '\r\n' not in out.read_bytes().decode('utf-8')


def test_extra_evidence_added(tmp_path):
    p, out = run(tmp_path, ['cli-usage-guess-retry\tx.md:1\tbuilder\t\t\tx\tp\tf'])
    assert p.returncode == 0, p.stderr
    text = out.read_text(encoding='utf-8')
    assert '| cli-usage-guess-retry |' in text
    assert 'scratch/X/result.md:29' in text


def test_unknown_key_fails(tmp_path):
    p, out = run(tmp_path, ['no-such-key\tx.md:1\tbuilder\t\t\tx\tp\tf'])
    assert p.returncode == 1  # matches report.py header and README
    assert b'[report] FAIL' in p.stdout and 'no-such-key'.encode() in p.stdout
    assert not out.exists()


def test_data_not_in_code():
    # F023 (L####): per-key data and private card line refs live in the meta input, not the program
    src = TOOL.read_text(encoding='utf-8')
    for s in ('META = {', 'EXTRA = {', 'LEAD_EXTRA = [', '_L0001_lead.md', 'L0199 MYREPO'):
        assert s not in src


def test_source_stats_from_input(tmp_path):
    # F024 (L####): counts and the input name come from this run, not fixed text
    p, out = run(tmp_path, ROWS)
    text = out.read_text(encoding='utf-8')
    assert text.startswith('# TEST 教訓盤點\n')
    assert '- 輸入：`classified.tsv` 非空 4 列，carry 重複略過 1 列，計次 3 列，2 類；meta 附加依據 0 處' in text
    assert '145 檔' not in text and '1044' not in text
    assert f'report.py {(tmp_path / "classified.tsv").as_posix()} ' in text


def test_meta_missing_field_refused(tmp_path):
    p, out = run(tmp_path, ROWS, meta={'keys': {}})
    assert p.returncode == 1 and b'title' in p.stdout
    assert not out.exists()
