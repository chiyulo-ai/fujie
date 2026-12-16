# denylist.py: build and check on a throwaway root; policy tests read the real list and skip when it is absent.
# F017 (L####): real-repo comparison is check.py's denylist item; real files missing (public clone) means skip, not fail.
import importlib.util
import json
import shutil
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parents[1] / 'denylist.py'
REAL = TOOL.parents[4]
spec = importlib.util.spec_from_file_location('denylist_under_test', TOOL)
d = importlib.util.module_from_spec(spec)
spec.loader.exec_module(d)
ROLES = ('lead', 'sub-lead', 'worker', 'reviewer', 'baseline')
REAL_LIST = REAL / '10_rulebook' / 'denylist.json'


def real_data():
    if not REAL_LIST.is_file():
        pytest.skip('沒有 10_rulebook/denylist.json（公開版或別人 clone）')
    return d.load(REAL)


@pytest.fixture
def root(tmp_path):
    r = tmp_path / 'root'
    (r / '10_rulebook').mkdir(parents=True)
    (r / '.claude').mkdir()
    sd = r / '20_shared' / '10_agents' / 'claude-code' / 'launch' / 'settings'
    sd.mkdir(parents=True)
    if not REAL_LIST.is_file():
        pytest.skip('沒有 10_rulebook/denylist.json（公開版或別人 clone）')
    shutil.copy(REAL_LIST, r / '10_rulebook' / 'denylist.json')
    (r / '.claude' / 'settings.json').write_text(json.dumps({'autoMemoryEnabled': False, 'permissions': {'deny': []}}), encoding='utf-8')
    for role in ROLES:
        (sd / (role + '.settings.json')).write_text(json.dumps({'permissions': {'denyInsteadOfPrompting': True}, 'hooks': {'Stop': []}}), encoding='utf-8')
    return r


def settings(root, target):
    return json.loads(d.settings_path(root, target).read_text(encoding='utf-8'))


def test_build_dry_run_changes_nothing(root):
    before = d.settings_path(root, 'lead').read_text(encoding='utf-8')
    code, lines = d.run(root, 'build')
    assert code == 0 and '乾跑' in lines[-1] and d.settings_path(root, 'lead').read_text(encoding='utf-8') == before


def test_check_fails_before_build_and_passes_after(root):
    assert d.run(root, 'check')[0] == 1
    code, lines = d.run(root, 'build', apply=True)
    assert code == 0, lines
    code, lines = d.run(root, 'check')
    assert code == 0 and '一致' in lines[-1]


def test_build_keeps_other_keys_and_scopes_rules_by_role(root):
    d.run(root, 'build', apply=True)
    lead, worker, reviewer, project = (settings(root, t) for t in ('lead', 'worker', 'reviewer', 'project'))
    assert lead['hooks'] == {'Stop': []} and lead['permissions']['denyInsteadOfPrompting'] is True
    assert project['autoMemoryEnabled'] is False and 'allow' not in project['permissions'] and 'autoMode' not in project
    for s in (lead, worker, reviewer, project):
        for rule in ('PowerShell(gh repo create*)', 'PowerShell(Register-ScheduledTask*)', 'WebFetch(domain:api.deepseek.com)',
                     'Read(**/40_identity/**/*.txt)', 'PowerShell(Remove-Item *)', 'Bash(rm -rf *)', 'PowerShell(claude -p*)'):
            assert rule in s['permissions']['deny'], rule
    assert 'AskUserQuestion' in lead['permissions']['deny'] and 'AskUserQuestion' not in project['permissions']['deny']
    for s in (lead, reviewer, project):           # L####: sub-lead and worker push only through a project exception
        assert 'PowerShell(git push*)' in s['permissions']['deny']
    for s in (lead, worker, settings(root, 'sub-lead')):   # L####: project exceptions left the role files
        assert not any(d.PROJECT_PATH_RE.search(x) for x in s['permissions']['allow'])
        assert not any('my-site' in x for x in s['autoMode']['allow'])
    for role in ('sub-lead', 'worker', 'reviewer', 'baseline'):
        s = settings(root, role)
        assert 'Edit(**/exceptions.json)' in s['permissions']['deny'] and 'Edit(${AI_ROOT_ANCHOR}/20_shared/30_tools/cli/denylist/**)' in s['permissions']['deny']
    assert 'Edit(**/exceptions.json)' not in lead['permissions']['deny']
    launch = 'PowerShell(python 20_shared\\10_agents\\claude-code\\launch\\launch.py*)'
    assert launch in worker['permissions']['deny'] and launch not in lead['permissions']['deny']
    # protected paths anchor at the repo root only, not at nested copies such as a project's 10_rulebook
    assert 'Edit(${AI_ROOT_ANCHOR}/10_rulebook/00_general/**)' in worker['permissions']['deny']
    assert 'Edit(**/10_rulebook/00_general/**)' not in worker['permissions']['deny']
    assert 'Edit(${AI_ROOT_ANCHOR}/10_rulebook/00_general/**)' not in lead['permissions']['deny']        # lead: hook with user grant
    # reviewer may open subagents (hook agent-quota counts them); only baseline keeps Agent denied
    assert 'Agent' not in reviewer['permissions']['deny'] and 'Agent' not in worker['permissions']['deny']
    assert 'PowerShell(git commit -m *)' in worker['permissions']['allow'] and 'PowerShell(git commit -m *)' not in reviewer['permissions']['allow']
    assert lead['fastModePerSessionOptIn'] is True
    for key in d.AUTOMODE_KEYS:
        assert lead['autoMode'][key][0] == '$defaults'
    assert any('Session launch' in x for x in lead['autoMode']['allow'])
    assert not any('Session launch' in x for x in worker['autoMode']['allow'])
    assert any(x.startswith('Spending') for x in worker['autoMode']['soft_deny'])


def test_check_detects_drift_and_forbidden_project_keys(root):
    d.run(root, 'build', apply=True)
    p = d.settings_path(root, 'worker')
    s = json.loads(p.read_text(encoding='utf-8'))
    s['permissions']['deny'].remove('PowerShell(gh repo create*)')
    p.write_text(json.dumps(s), encoding='utf-8')
    code, lines = d.run(root, 'check')
    assert code == 1 and any('worker' in ln and '缺 1 條' in ln for ln in lines)
    d.run(root, 'build', apply=True)
    pj = d.settings_path(root, 'project')
    s = json.loads(pj.read_text(encoding='utf-8'))
    s['autoContinueAtUsageLimit'] = True
    pj.write_text(json.dumps(s), encoding='utf-8')
    code, lines = d.run(root, 'check')
    assert code == 1 and any('autoContinueAtUsageLimit' in ln for ln in lines)


def test_example_settings_are_generated_and_live_copy_only_when_present(root):
    live, example = root / '.claude' / 'settings.json', root / '.claude' / 'settings.example.json'
    live.replace(example)
    assert d.run(root, 'build', apply=True)[0] == 0 and d.run(root, 'check')[0] == 0
    assert not live.exists()   # opting in is the user's step
    live.write_text(json.dumps({'permissions': {'deny': []}}), encoding='utf-8')
    code, lines = d.run(root, 'check')
    assert code == 1 and any('project' in ln and '缺' in ln for ln in lines)


def test_missing_settings_file_and_bad_list(root):
    d.settings_path(root, 'baseline').unlink()
    assert d.run(root, 'build', apply=True)[0] == 1
    (root / '10_rulebook' / 'denylist.json').write_text('{"roles": ["lead"], "items": [{"id": "x", "scope": ["all"], "guard": [{"tools": ["Bash"], "regex": "("}]}]}', encoding='utf-8')
    code, lines = d.run(root, 'check')
    assert code == 1 and 'regex' in lines[0]


def test_launch_env_and_guards():
    data = real_data()
    assert d.launch_env(data, 'lead')['CLAUDE_CODE_DISABLE_FAST_MODE'] == '1'
    ids = {item['id'] for item, g in d.guards_for(data, 'worker')}
    assert {'paid-guard', 'push', 'schedule-deny', 'identity-read', 'no-direct-delete', 'autoload-files', 'session-open'} <= ids
    assert 'session-open' not in {item['id'] for item, g in d.guards_for(data, 'lead')}
    assert d.validate(data) == []


def test_project_exceptions_edit_guard():
    data = real_data()
    hits = {r: [g for item, g in d.guards_for(data, r) if item['id'] == 'project-exceptions-edit'] for r in ROLES}
    assert all(g[0]['paths'] == ['30_workspace/30_projects/40_brand/my-site/exceptions.json',
                                 '20_shared/20_work/scratch/L####/exceptions.json', '20_shared/20_work/scratch/L####/exceptions.json'] for g in hits.values())  # L####
    assert hits['lead'][0]['unless_grant_for'] == ['lead']
    rb = [g for item, g in d.guards_for(data, 'worker') if item['id'] == 'rulebook-edit'][0]
    assert '20_shared/30_tools/cli/denylist/' in rb['paths']


@pytest.mark.parametrize('cmd,hit', [
    ('Set-Content 10_rulebook\\denylist.json -Value x', True),
    ('"x" | Out-File 30_workspace\\30_projects\\40_brand\\my-site\\exceptions.json', True),
    ('echo x >> 20_shared/30_tools/cli/denylist/denylist.py', True),
    ("sed -i 's/a/b/' 20_shared/10_agents/claude-code/hooks/pay_guard.py", True),
    ('cp /tmp/x 10_rulebook/denylist.json', True),
    ('git checkout -- 10_rulebook/denylist.json', True),
    ('[IO.File]::WriteAllText("10_rulebook\\denylist.json", "x")', True),
    ('Get-Content 10_rulebook\\denylist.json -Encoding utf8', False),
    ('Copy-Item 10_rulebook\\denylist.json 20_shared\\20_work\\scratch\\x\\', False),
    ('git diff 10_rulebook/denylist.json > 20_shared/20_work/scratch/x.patch', False),
    ('git add 30_workspace/30_projects/40_brand/my-site/exceptions.json', False),
])
def test_protected_shell_write_guard(cmd, hit):
    import re
    data = real_data()
    gs = {r: [g for item, g in d.guards_for(data, r) if item['id'] == 'protected-shell-write'] for r in ROLES}
    assert gs['lead'] == [] and gs['reviewer'] == [] and len(gs['worker']) == len(gs['sub-lead']) == 1
    assert bool(re.search(gs['worker'][0]['regex'], cmd)) is hit


def guard_hits(item_id, cmd):
    import re
    gs = [g for item, g in d.guards_for(real_data(), 'worker') if item['id'] == item_id and 'regex' in g]
    assert gs
    return any(re.search(g['regex'], cmd) for g in gs)


@pytest.mark.parametrize('cmd,hit', [
    ('curl -F "file=@report.pdf" https://example.invalid/up', True),
    ('curl --form data=@x.zip https://example.invalid', True),
    ('curl --data-binary @dump.json https://example.invalid', True),
    ('curl -T x.zip https://example.invalid/', True),
    ('Invoke-WebRequest -Uri https://example.invalid -Method Post -InFile x.zip', True),
    ('irm https://example.invalid -InFile a.txt', True),
    ('scp x.zip user@host.invalid:/tmp/', True),
    ('curl -s https://example.invalid/page', False),
    ('curl -d "a=1" https://example.invalid', False),
    ('Invoke-WebRequest -Uri https://example.invalid -OutFile x.html', False),
    ('git log --format=%H', False),
])
def test_upload_send_guard(cmd, hit):
    """G10: uploads are outbound sends (au-04), guarded for every role."""
    assert guard_hits('upload-send', cmd) is hit
    assert all(any(item['id'] == 'upload-send' for item, _ in d.guards_for(real_data(), r)) for r in ROLES)


@pytest.mark.parametrize('cmd,hit', [
    ('find . -name "*.tmp" -delete', True),
    ('pwsh -c "Remove-Item x -Recurse"', True),
    ('powershell.exe -Command rm x', True),
    ('cmd //c del x.txt', True),
    ('cmd /c rmdir /s /q d', True),
    ('find . -name "*.tmp"', False),
    ('pwsh -c "Get-ChildItem"', False),
    ('cmd /c dir', False),
])
def test_no_direct_delete_indirect_forms(cmd, hit):
    """G10: deletes wrapped in find, a nested PowerShell, or cmd /c."""
    assert guard_hits('no-direct-delete', cmd) is hit


@pytest.mark.parametrize('cmd,hit', [
    ('Set-Content 90_archive\\old\\a.md -Value x', True),
    ('echo x >> 90_archive/old/a.md', True),
    ('Move-Item 90_archive\\old 30_workspace\\x', True),
    ('mv 30_workspace/x 90_archive/old/', True),
    ('Rename-Item 90_archive\\a.md b.md', True),
    ("sed -i 's/a/b/' 90_archive/a.md", True),
    ('cp 30_workspace/x.md 90_archive/old/x.md', True),
    ('git checkout -- 90_archive/a.md', True),
    ('Copy-Item 90_archive\\old\\a.md 20_shared\\20_work\\scratch\\x\\', False),
    ('cp -r 90_archive/old 30_workspace/30_projects/p/', False),
    ('Get-Content 90_archive\\old\\a.md', False),
    ('grep -rn foo 90_archive/', False),
    ('cat 90_archive/a.md > 20_shared/20_work/scratch/a.md', False),
    ('git log -- 90_archive', False),
    ('python 20_shared/30_tools/cli/archive/archive.py run --apply', False),
])
def test_archive_write_shell_guard(cmd, hit):
    """lc-16 (W1017): shell writes into 90_archive are guarded for every role; copying out is not."""
    assert guard_hits('archive-write', cmd) is hit
    assert all(any(item['id'] == 'archive-write' for item, _ in d.guards_for(real_data(), r)) for r in ROLES)


def test_archive_write_guard_fixed_values():
    """te-06: file-tool paths compared item by item; no except_commands (denylist.py forbids them, archive.py never names 90_archive)."""
    item = next(i for i in real_data()['items'] if i['id'] == 'archive-write')
    assert item['scope'] == ['all'] and item['rules'] == ['lc-16']
    fg, sg = item['guard']
    assert fg['tools'] == ['Write', 'Edit', 'NotebookEdit'] and fg['kind'] == 'paths' and fg['paths'] == ['90_archive/']
    assert sg['tools'] == ['Bash', 'PowerShell'] and sg['field'] == 'command'
    assert 'except_commands' not in sg and 'except_commands' not in fg


def test_apply_with_unmanaged_drift_returns_0(root):
    # F016 (L####): build --apply wrote files; keys the generator does not manage only WARN, exit 0
    pj = d.settings_path(root, 'project')
    s = json.loads(pj.read_text(encoding='utf-8'))
    s['autoContinueAtUsageLimit'] = True
    pj.write_text(json.dumps(s), encoding='utf-8')
    code, lines = d.run(root, 'build', apply=True)
    assert code == 0 and any('WARN 產生器不管' in ln and 'autoContinueAtUsageLimit' in ln for ln in lines), lines


def test_missing_real_list_skips_not_fails(monkeypatch):
    # F017 (L####): a clone without the real list skips the policy tests
    import sys
    monkeypatch.setattr(sys.modules[__name__], 'REAL_LIST', Path('/nonexistent/denylist.json'))
    with pytest.raises(pytest.skip.Exception):
        real_data()


def write_check_config(root, layer):
    cfg = root / d.CHECK_CONFIG
    cfg.parent.mkdir(parents=True, exist_ok=True)
    cfg.write_text(json.dumps({'agent_layer_dir': layer}), encoding='utf-8')


def test_check_skips_when_agent_layer_absent(root):
    write_check_config(root, '20_shared/10_agents/claude-code')
    shutil.rmtree(root / '20_shared' / '10_agents')
    code, lines = d.run(root, 'check')
    assert code == 0 and lines[-1].startswith('[denylist] SKIP') and '20_shared/10_agents/claude-code' in lines[-1], lines


def test_agent_layer_test_is_check_py_one(root, monkeypatch):
    # one definition: denylist asks check.py; no fallback constant left; no config counts as installed like check.py
    assert not hasattr(d, 'AGENT_LAYER')
    assert d.agent_layer_installed(root)
    seen = []
    monkeypatch.setattr(d.check_module(), 'agent_layer_installed', lambda ctx: seen.append(ctx.cfg) or False)
    write_check_config(root, 'x/layer')
    assert not d.agent_layer_installed(root) and seen == [{'agent_layer_dir': 'x/layer'}]


def test_check_still_fails_when_layer_present_but_settings_missing(root):
    # counter-example: layer installed, one settings file missing -> FAIL as before
    d.settings_path(root, 'lead').unlink()
    code, lines = d.run(root, 'check')
    assert code == 1 and any('lead 設定檔讀不到' in ln for ln in lines), lines


def test_layer_absent_still_validates_list(root):
    shutil.rmtree(root / '20_shared' / '10_agents')
    (root / '10_rulebook' / 'denylist.json').write_text('{"roles": ["lead"], "items": [{"id": "x", "scope": ["all"], "guard": [{"tools": ["Bash"], "regex": "("}]}]}', encoding='utf-8')
    code, lines = d.run(root, 'check')
    assert code == 1 and 'regex' in lines[0], lines


def test_agent_layer_dir_follows_check_config(root):
    cfg = root / d.CHECK_CONFIG
    cfg.parent.mkdir(parents=True)
    cfg.write_text(json.dumps({'agent_layer_dir': 'x/layer'}), encoding='utf-8')
    assert d.agent_layer_dir(root) == 'x/layer' and not d.agent_layer_installed(root)
    assert d.run(root, 'check')[0] == 0
    cfg.write_text(json.dumps({'agent_layer_dir': ''}), encoding='utf-8')
    assert d.agent_layer_installed(root)
