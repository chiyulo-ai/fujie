# denylist.py project_exceptions (card L####, council C4/K5): structure, fail-closed activation, build check. Each test builds its own git root.
import importlib.util
import json
import subprocess
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parents[1] / 'denylist.py'
spec = importlib.util.spec_from_file_location('denylist_pe_under_test', TOOL)
d = importlib.util.module_from_spec(spec)
spec.loader.exec_module(d)
ROLES = ['lead', 'sub-lead', 'worker', 'reviewer', 'baseline']
EXC = 'proj/demo/exceptions.json'
CARD = 'cards/C1.md'
QUOTE = '使用者 01:00：可以推送 demo'


def git(root, *args):
    subprocess.run(['git', '-C', str(root), '-c', 'user.name=t', '-c', 'user.email=t@example.invalid', *args],
                   check=True, capture_output=True)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode('utf-8'))


def exc_doc(review_after='2099-01-01'):
    return json.dumps({'version': 1, 'items': [
        {'id': 'E1', 'roles': ['sub-lead', 'worker'], 'commands': ['git -C x push origin main'],
         'source': '使用者 01:00', 'card': 'C1', 'review_after': review_after}]}, ensure_ascii=False) + '\n'


def listing(root, hold=False, sha=None, quote=QUOTE, extra=None):
    data = {'roles': ROLES, 'items': [], 'allow': [], 'automode': {},
            'project_exceptions': [{'id': 'demo', 'path': EXC, 'sha256': sha or d.file_sha256(root / EXC),
                                    'consent': [{'file': CARD, 'quote': quote}], 'hold': hold}]}
    data.update(extra or {})
    return data


@pytest.fixture
def root(tmp_path):
    r = tmp_path / 'root'
    (r / '10_rulebook').mkdir(parents=True)
    (r / '20_shared').mkdir()
    write(r / EXC, exc_doc())
    write(r / CARD, '## Decisions\n2026-12-01 01:00 ' + QUOTE + '\n')
    return r


def commit_all(root, data):
    write(root / '10_rulebook' / 'denylist.json', json.dumps(data, ensure_ascii=False))
    if not (root / '.git').exists():
        git(root, 'init', '-q')
    git(root, 'add', '-A')
    git(root, 'commit', '-q', '-m', 'x')


def test_pinned_files_fixed_list():
    assert d.PINNED == ('10_rulebook/denylist.json', '20_shared/30_tools/cli/denylist/denylist.py',
                        '20_shared/10_agents/claude-code/hooks/pay_guard.py', '20_shared/10_agents/claude-code/launch/launch.py')
    assert d.EXCEPTION_ITEM_KEYS == ('id', 'roles', 'commands', 'source', 'card', 'review_after')


def test_validate_project_exceptions_structure(root):
    data = listing(root)
    assert d.validate(data) == []
    bad = data['project_exceptions'][0]
    bad.update({'path': 'C:/x/exceptions.json', 'sha256': 'abc', 'consent': [], 'hold': 'yes'})
    errs = d.validate(data)
    assert len(errs) == 4 and all('demo' in e for e in errs)
    assert d.validate({'roles': ROLES, 'project_exceptions': {}}) == ['project_exceptions 要是清單']


def test_project_paths_in_shared_allow_fail_only_after_migration(root):
    legacy = {'roles': ROLES, 'items': [{'id': 'push', 'scope': ['all'], 'guard': [
        {'tools': ['Bash'], 'regex': 'push', 'except_commands': [{'roles': ['worker'], 'regex': 'x'}]}]}],
        'allow': [{'id': 'a', 'scope': ['worker'], 'allow': ['Bash(git -C 20_shared/20_work/scratch/L0366/w push origin main)']}],
        'automode': {'allow': [{'scope': ['worker'], 'text': 'deploy from 30_workspace\\30_projects\\40_brand\\x'}]}}
    assert d.validate(legacy) == []
    legacy['project_exceptions'] = listing(root)['project_exceptions']
    errs = d.validate(legacy)
    assert any('allow a' in e for e in errs) and any('automode.allow' in e for e in errs) \
        and any('except_commands' in e for e in errs) and len(errs) == 3


def test_active_when_committed_not_held_and_role_matches(root):
    commit_all(root, listing(root))
    items, warns = d.active_exceptions(root, d.load(root), 'worker')
    assert warns == [] and [i['id'] for i in items] == ['E1'] and items[0]['exception_set'] == 'demo'
    assert d.active_exceptions(root, d.load(root), 'lead') == ([], [])


def test_hold_turns_exception_off(root):
    commit_all(root, listing(root, hold=True))
    items, warns = d.active_exceptions(root, d.load(root), 'worker')
    assert items == [] and 'hold' in warns[0]


def test_sha256_mismatch_turns_exception_off(root):
    data = listing(root)
    write(root / EXC, exc_doc().replace('origin main', 'origin dev'))
    commit_all(root, data)
    items, warns = d.active_exceptions(root, d.load(root), 'worker')
    assert items == [] and 'sha256 不符' in warns[0]


def test_missing_consent_line_turns_exception_off(root):
    commit_all(root, listing(root, quote='使用者 09:99：沒有這句'))
    items, warns = d.active_exceptions(root, d.load(root), 'worker')
    assert items == [] and 'consent 行找不到' in warns[0]


def test_uncommitted_pin_or_exception_file_turns_exception_off(root):
    data = listing(root)
    commit_all(root, data)
    write(root / '10_rulebook' / 'denylist.json', json.dumps(data, ensure_ascii=False, indent=1))
    items, warns = d.active_exceptions(root, d.load(root), 'worker')
    assert items == [] and '10_rulebook/denylist.json' in warns[0]
    git(root, 'add', '-A')
    git(root, 'commit', '-q', '-m', 'y')
    write(root / '20_shared' / '30_tools' / 'cli' / 'denylist' / 'denylist.py', '# new\n')  # untracked verifier
    items, warns = d.active_exceptions(root, d.load(root), 'worker')
    assert items == [] and 'denylist.py' in warns[0]


def test_no_git_turns_exception_off(root):
    write(root / '10_rulebook' / 'denylist.json', json.dumps(listing(root), ensure_ascii=False))
    items, warns = d.active_exceptions(root, d.load(root), 'worker')
    assert items == [] and warns


def test_broken_exception_file_turns_exception_off(root):
    write(root / EXC, json.dumps({'items': [{'id': 'E1', 'roles': ['worker']}]}))
    commit_all(root, listing(root))
    items, warns = d.active_exceptions(root, d.load(root), 'worker')
    assert items == [] and '例外檔壞了' in warns[0]


def test_sha256_ignores_crlf(tmp_path):
    a, b = tmp_path / 'a.json', tmp_path / 'b.json'
    a.write_bytes(b'{"x": 1}\n')
    b.write_bytes(b'{"x": 1}\r\n')
    assert d.file_sha256(a) == d.file_sha256(b)


def test_review_after_due_warns_but_stays_active(root):
    write(root / EXC, exc_doc(review_after='2026-01-01'))
    commit_all(root, listing(root))
    lines = d.exception_report(root, d.load(root), today='2026-12-03')
    assert any(' OK ' in x and 'E1' in x for x in lines) and any('review_after 2026-01-01' in x for x in lines)


def test_check_fails_when_role_file_allow_has_project_path(root):
    sd = root / '20_shared' / '10_agents' / 'claude-code' / 'launch' / 'settings'
    sd.mkdir(parents=True)
    write(root / '.claude' / 'settings.json', '{"permissions": {"deny": []}}')
    for role in ROLES:
        write(sd / (role + '.settings.json'), '{"permissions": {"denyInsteadOfPrompting": true}}')
    commit_all(root, listing(root, hold=True))
    assert d.run(root, 'build', apply=True)[0] == 0
    assert d.run(root, 'check')[0] == 0
    p = sd / 'worker.settings.json'
    s = json.loads(p.read_text(encoding='utf-8'))
    s['permissions']['allow'].append('Bash(git -C 20_shared/20_work/scratch/L0366/w push origin main)')
    write(p, json.dumps(s))
    code, lines = d.run(root, 'check')
    assert code == 1 and any('含專案或 scratch 卡號路徑' in x for x in lines)


def test_exceptions_command_is_read_only(root, capsys):
    commit_all(root, listing(root, hold=True))
    before = {p: p.stat().st_mtime_ns for p in root.rglob('*') if p.is_file() and '.git' not in p.parts}
    assert d.main(['--root', str(root), 'exceptions', '--role', 'worker']) == 0
    out = capsys.readouterr().out
    assert '[denylist] WARN 專案例外 demo' in out and 'hold' in out
    after = {p: p.stat().st_mtime_ns for p in root.rglob('*') if p.is_file() and '.git' not in p.parts}
    assert before == after
