# rule_stats.py tests: every fixture is built in tmp_path; the real tree is never read or written.
import csv
import importlib.util
import json
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parents[1] / 'rule_stats.py'
spec = importlib.util.spec_from_file_location('rule_stats_under_test', TOOL)
rs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rs)
NOW = '2026-12-08 16:00'


def w(root, rel, text):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding='utf-8', newline='\n')


@pytest.fixture
def root(tmp_path):
    r = tmp_path / 'root'
    w(r, '10_rulebook/00_general/a.md',
      '# a\n- **aa-01** One. 〔guard: push〕\n- **aa-02** Two. 〔check: card-schema〕\n'
      '```\n- **aa-09** In a fence, not a rule.\n```\n')
    w(r, '10_rulebook/10_collaboration/b.md',
      '- **bb-01** Stop. 〔guard: stop-gate〕\n- **bb-02** Checkpoint. 〔guard: stop-gate〕\n- **bb-03** Soft.\n')
    w(r, '10_rulebook/80_library/x.md', '- **zz-01** Library, skipped.\n')
    w(r, '10_rulebook/enforcement.json', json.dumps({'entries': [
        {'name': 'push', 'kind': 'guard', 'rules': ['aa-01']},
        {'name': 'card-schema', 'kind': 'check', 'rules': ['aa-02']},
        {'name': 'stop-gate', 'kind': 'guard', 'rules': ['bb-01', 'bb-02'],
         'subrules': {'4s': 'bb-01', '7': 'bb-02', '9': 'bb-03'}}]}, ensure_ascii=False))
    w(r, '10_rulebook/denylist.json', json.dumps({'items': [
        {'id': 'push', 'rules': ['aa-01']}, {'id': 'session-open', 'rules': ['ro']}]}))
    w(r, '20_shared/20_work/usage/blocked.log',
      '2026-12-08T10:00:00\tworker-W1\tpay_guard:push\tBash\tred line\tgit push origin\n'
      '2026-12-08T10:05:00\tworker-W1\tpay_guard:push\tBash\tred line\tgit push origin main\n'
      '2026-12-08T11:00:00\tworker-W2\tpay_guard:session-open\tBash\tsession\techo x\n'
      'bad line\n')
    w(r, '20_shared/20_work/usage/stop_gate.log',
      '2026-12-08T09:00:00\tworker-W1\t擋\t規則 9\tkeep going\n'                    # old: id from map
      '2026-12-08T12:00:00\tworker-W1\t擋\t規則 4s\tbb-01\twrite State\n'           # W1044 column 5
      '2026-12-08T12:30:00\tworker-W1\t擋\t規則 7R\tbb-02\tcheckpoint\n'
      '2026-12-08T13:00:00\tworker-W1\t放行\t規則 1\t-\tnot owner\n')
    w(r, '20_shared/30_tools/cli/check/config.json', json.dumps({'run_log': '20_shared/20_work/usage/runs.jsonl'}))
    w(r, '20_shared/20_work/usage/runs.jsonl',
      json.dumps({'ts': '2026-12-08T14:00:00', 'mode': 'full', 'checks': {'card-schema': 'FAIL', 'zzz': 'OK'}}) + '\n'
      + json.dumps({'ts': '2026-12-08T15:00:00', 'mode': 'partial', 'checks': {'card-schema': 'OK'}}) + '\n'
      + '{not json\n')
    w(r, '20_shared/20_work/cards/W0001_a.md',
      '---\nid: W0001\n---\n## Log\n2026-12-08 10:00 card-schema FAIL\n2026-12-08 10:01 建卡\n## Result\n'
      '2026-12-08 10:02 FAIL aa-01 not in Log\n')
    w(r, '20_shared/20_work/cards/reviews/W0001.md',
      '---\ncreated: 2026-12-07\n---\n10:00 卡 W0001 審查：退\n- nit：違反 bb-03\n- bb-01 fine\n')
    return r


def rows(path):
    with open(path, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def test_path_constants_fixed():
    assert (rs.RULEBOOK_REL, rs.ENFORCEMENT_REL, rs.DENYLIST_REL) == (
        '10_rulebook', '10_rulebook/enforcement.json', '10_rulebook/denylist.json')
    assert (rs.BLOCKED_REL, rs.STOP_LOG_REL, rs.CHECK_RUNS_DEFAULT_REL) == (
        '20_shared/20_work/usage/blocked.log', '20_shared/20_work/usage/stop_gate.log',
        '20_shared/20_work/usage/check_runs.jsonl')
    assert (rs.CHECK_CONFIG_REL, rs.CARDS_REL, rs.OUT_DEFAULT_REL) == (
        '20_shared/30_tools/cli/check/config.json', '20_shared/20_work/cards', '20_shared/20_work/scratch/rule-stats/out')
    assert rs.REVIEW_DIRS_REL == ('20_shared/20_work/cards/reviews', '20_shared/20_work/build/reviews')
    assert (rs.SKIP_RULE_DIRS, rs.STOP_GATE_NAME, rs.EXTRA_SOURCE) == (
        ('80_library', 'origins'), 'stop-gate', {'root_guard': ['pl-02']})


def test_rule_table(root, tmp_path):
    out = tmp_path / 'o'
    assert rs.main(['--root', str(root), '--out', str(out), '--now', NOW, '--apply']) == 0
    t = {r['rule']: r for r in rows(out / 'rule_stats.csv')}
    assert sorted(t) == ['aa-01', 'aa-02', 'bb-01', 'bb-02', 'bb-03']          # fence and 80_library skipped
    pick = lambda rid: {k: t[rid][k] for k in ('guard_block', 'guard_repeat', 'stop_block', 'check_run',
                                                 'check_fail', 'card_log', 'review', 'total', 'kind')}
    assert pick('aa-01') == dict(guard_block='2', guard_repeat='1', stop_block='0', check_run='0', check_fail='0',
                                 card_log='0', review='0', total='2', kind='guard')
    assert pick('aa-02') == dict(guard_block='0', guard_repeat='0', stop_block='0', check_run='2', check_fail='1',
                                 card_log='1', review='0', total='2', kind='check')
    assert pick('bb-01') == dict(guard_block='0', guard_repeat='0', stop_block='1', check_run='0', check_fail='0',
                                 card_log='0', review='0', total='1', kind='guard')   # "bb-01 fine" has no finding word
    assert t['bb-02']['stop_block'] == '1'                                          # 7R counted under 7
    assert (t['bb-03']['stop_block'], t['bb-03']['review'], t['bb-03']['kind']) == ('1', '1', 'soft')
    assert t['aa-01']['last'] == '2026-12-08 10:05'


def test_stop_rule_id_column_and_map(root, tmp_path):
    out = tmp_path / 'o'
    rs.main(['--root', str(root), '--out', str(out), '--now', NOW, '--apply'])
    s = {r['stop_rule']: r for r in rows(out / 'stop_rules.csv')}
    assert (s['9']['rule_id'], s['9']['rule_id_from_map'], s['9']['rule_id_from_log']) == ('bb-03', '1', '0')
    assert (s['4s']['rule_id'], s['4s']['rule_id_from_log']) == ('bb-01', '1')
    assert (s['7R']['rule_id'], s['1']['rule_id'], s['1']['放行']) == ('bb-02', '-', '1')
    summ = json.loads((out / 'summary.json').read_text(encoding='utf-8'))
    assert summ['sources']['stop_gate.log'] == dict(lines=4, span=['2026-12-08 09:00', '2026-12-08 13:00'], blocks=3,
                                                    rule_id_from_log=3, rule_id_unmapped=1)


def test_check_runs(root, tmp_path):
    out = tmp_path / 'o'
    rs.main(['--root', str(root), '--out', str(out), '--now', NOW, '--apply'])
    c = {r['check']: r for r in rows(out / 'checks.csv')}
    assert {k: c['card-schema'][k] for k in ('rules', 'runs', 'OK', 'FAIL', 'last')} == dict(
        rules='aa-02', runs='2', OK='1', FAIL='1', last='2026-12-08 15:00')
    assert c['zzz']['rules'] == '(未登記)'
    summ = json.loads((out / 'summary.json').read_text(encoding='utf-8'))
    assert summ['sources']['check_runs.jsonl'] == dict(path='20_shared/20_work/usage/runs.jsonl', runs=2, bad_lines=1,
                                                       span=['2026-12-08 14:00', '2026-12-08 15:00'], fails=1)
    assert summ['registry_mismatch'] == {} and summ['unregistered_sources'] == []
    assert summ['generated'] == NOW


def test_output_stable(root, tmp_path):
    a, b = tmp_path / 'a', tmp_path / 'b'
    assert rs.main(['--root', str(root), '--out', str(a), '--now', NOW, '--apply']) == 0
    assert rs.main(['--root', str(root), '--out', str(b), '--now', NOW, '--apply']) == 0
    names = sorted(p.name for p in a.iterdir())
    assert names == ['checks.csv', 'rule_stats.csv', 'samples.md', 'sources.csv', 'stop_rules.csv', 'summary.json',
                     'suspects.md']
    for n in names:
        data = (a / n).read_bytes()
        assert data == (b / n).read_bytes(), n
        assert not data.startswith(b'\xef\xbb\xbf') and b'\r\n' not in data, n          # UTF-8 no BOM, LF


def test_dry_run_writes_nothing(root, tmp_path, capsys):
    before = sorted((p.relative_to(tmp_path).as_posix(), p.stat().st_mtime_ns) for p in tmp_path.rglob('*'))
    assert rs.main(['--root', str(root), '--out', str(tmp_path / 'o'), '--now', NOW]) == 0
    after = sorted((p.relative_to(tmp_path).as_posix(), p.stat().st_mtime_ns) for p in tmp_path.rglob('*'))
    assert before == after
    assert '[rule-stats] SKIP 乾跑' in capsys.readouterr().out


def test_prev_delta(root, tmp_path):
    a, b = tmp_path / 'a', tmp_path / 'b'
    rs.main(['--root', str(root), '--out', str(a), '--now', NOW, '--apply'])
    with open(root / '20_shared/20_work/usage/blocked.log', 'a', encoding='utf-8', newline='\n') as f:
        f.write('2026-12-08T16:00:00\tworker-W3\tpay_guard:push\tBash\tred line\tgit push\n')
    assert rs.main(['--root', str(root), '--out', str(b), '--prev', str(a), '--now', NOW, '--apply']) == 0
    assert rows(b / 'rule_delta.csv') == [dict(rule='aa-01', prev_total='2', total='3', delta='1')]
    assert json.loads((b / 'summary.json').read_text(encoding='utf-8'))['compare'] == dict(changed=1, up=1, down=0)


def test_missing_logs_warn_only(tmp_path, capsys):
    r = tmp_path / 'r'
    w(r, '10_rulebook/a.md', '- **aa-01** One.\n')
    w(r, '10_rulebook/enforcement.json', '{"entries": []}')
    (r / '20_shared').mkdir()
    assert rs.main(['--root', str(r), '--out', str(tmp_path / 'o'), '--now', NOW, '--apply']) == 0
    out = capsys.readouterr().out
    assert '[rule-stats] WARN blocked.log 沒有資料' in out and '[rule-stats] WARN check_runs.jsonl 沒有資料' in out


def test_refuse_without_registry(tmp_path, capsys):
    r = tmp_path / 'r'
    (r / '10_rulebook').mkdir(parents=True)
    assert rs.main(['--root', str(r), '--out', str(tmp_path / 'o'), '--apply']) == 1
    assert not (tmp_path / 'o').exists()
    assert '[rule-stats] FAIL' in capsys.readouterr().out
    assert rs.main(['--root', str(r), '--now', 'yesterday']) == 1


def test_bad_now_refused(root, tmp_path, capsys):
    assert rs.main(['--root', str(root), '--out', str(tmp_path / 'o'), '--now', 'bad', '--apply']) == 1
    assert not (tmp_path / 'o').exists()
