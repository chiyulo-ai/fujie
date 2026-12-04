# bundle.py limit_total and token estimate (card L####, council C1 decision 2): throwaway root; the table is built here.
import importlib.util
import json
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parents[1] / 'bundle.py'
spec = importlib.util.spec_from_file_location('bundle_total_under_test', TOOL)
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)

TIP = "Rules not included are in `10_rulebook/<volume>/<file>.md`; read when needed. Reference is not included by default, except partial excerpts and the card's rules_ref."


def table(token=True, **combo):
    c = {'limit': 9000, 'charter': 'v1', 'style': False, 'core': [], 'partial': [], 'brief': ['general/conduct'],
         'role_file': False, 'role_rules': False, 'card': False, 'card_rules': False, 'settings': False,
         'skills': 'none', 'notes': False}
    c.update(combo)
    t = {'volumes': {'general': '00_general'}, 'order': {'general': ['conduct']},
         'charter': {'file': '10_rulebook/charter.md', 'sections': {'v1': 'Charter'}},
         'role_files': [], 'counted': ['charter', 'style', 'brief', 'core', 'partial'], 'combos': {'worker': c}}
    if token:
        t['token'] = {'per_count': 1.5, 'overhead': 100}
    return t


@pytest.fixture
def root(tmp_path):
    r = tmp_path / 'root'
    files = {'10_rulebook/charter.md': '# charter\n\n## Charter\n1. 求證。\n',
             '10_rulebook/00_general/conduct.md': '# conduct\n\n## Brief\n先查再下結論。\n',
             '20_shared/.keep': ''}
    for rel, text in files.items():
        p = r / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding='utf-8', newline='\n')
    return r


def run_main(root, t, capsys, *args):
    (root / '10_rulebook' / 'bundles.json').write_text(json.dumps(t, ensure_ascii=False), encoding='utf-8')
    code = b.main(['worker', '--root', str(root), '--session', 's', *args])
    return code, capsys.readouterr().out


def test_token_estimate_is_overhead_plus_ratio_times_whole_file(root):
    res = b.build(root, 'worker', table=table())
    assert res['ok'] and res['total'] > 0
    assert res['tokens'] == int(round(100 + 1.5 * res['total']))


def test_over_limit_total_only_warns_and_still_writes(root, capsys):
    code, out = run_main(root, table(limit_total=101), capsys)
    assert code == 0 and (root / '20_shared/20_work/usage/bundles/s.md').is_file()
    assert '[bundle] WARN 開場約' in out and '超過 limit_total 101' in out and '約 100' in out
    assert '／101 API token' in out


def test_under_limit_total_no_warning(root):
    res = b.build(root, 'worker', table=table(limit_total=100000))
    assert res['ok'] and res['limit_total'] == 100000 and not res['warnings']


def test_limit_total_without_token_section_warns_and_skips(root, capsys):
    code, out = run_main(root, table(token=False, limit_total=10), capsys, '--check')
    assert code == 0 and 'token 段' in out and '約=' not in out


def test_no_limit_total_reports_tokens_without_cap(root, capsys):
    code, out = run_main(root, table(), capsys, '--check')
    assert code == 0 and ' token ' in out
    res = b.build(root, 'worker', table=table())
    assert res['limit_total'] == 0 and not res['warnings']
    assert '約=%d API token' % res['tokens'] in b.report(res)


def test_counted_limit_still_fails(root, capsys):
    code, out = run_main(root, table(limit=1), capsys, '--check')
    assert code == 1 and 'FAIL 超過上限' in out


def test_force_over_limit_writes_and_exits_0(root, capsys):
    # co-04: 1 means refused with nothing changed; --force wrote the file, so 0 + WARN
    code, out = run_main(root, table(limit=1), capsys, '--force')
    assert code == 0 and 'WARN 超過上限仍寫檔' in out
    assert (root / '20_shared/20_work/usage/bundles/s.md').is_file()


def test_bad_args_exit_1(root):
    assert b.main(['worker', '--no-such-flag']) == 1


def test_header_tip_states_reference_exceptions(root):
    res = b.build(root, 'worker', table=table())
    assert TIP in res['text']
