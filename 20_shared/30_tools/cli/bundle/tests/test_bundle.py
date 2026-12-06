# bundle.py: throwaway root with small rule files; the real bundles.json and charter.md are copied in.
import importlib.util
import json
import shutil
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parents[1] / 'bundle.py'
REAL = TOOL.parents[4]
spec = importlib.util.spec_from_file_location('bundle_under_test', TOOL)
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)

RULE = """---
type: Rule
title: {name}
status: draft
---
# {name}

## Brief
{name} 的 Brief。

## Core
- **{p}-01** {name} 第 1 條。
- **{p}-14** 不發通知。
- **{p}-15** 一次改完。
- **{p}-18** 回報格式照 Reference。

## Reference
### {p}-18
回報 6 行。
### {p}-01
{name} 的細則，很長。
"""
PREFIX = {'conduct': 'cd', 'expression': 'ex', 'authority': 'au', 'governance': 'gv', 'continuity': 'ct',
          'placement': 'pl', 'secrets': 'sc', 'code': 'co', 'frontend': 'fe'}
WHERE = {'conduct': '00_general', 'expression': '00_general', 'authority': '00_general', 'governance': '00_general',
         'continuity': '10_collaboration', 'placement': '30_data', 'secrets': '30_data', 'code': '20_engineering',
         'frontend': '20_engineering'}


@pytest.fixture
def root(tmp_path):
    r = tmp_path / 'root'
    (r / '10_rulebook').mkdir(parents=True)
    (r / '20_shared' / '20_work' / 'cards').mkdir(parents=True)
    for f in ('bundles.json', 'charter.md'):
        shutil.copy(REAL / '10_rulebook' / f, r / '10_rulebook' / f)
    for name, folder in WHERE.items():
        d = r / '10_rulebook' / folder
        d.mkdir(exist_ok=True)
        (d / (name + '.md')).write_text(RULE.format(name=name, p=PREFIX[name]), encoding='utf-8')
    return r


def charter_first_line(heading):
    """First body line under '## <heading>' of the real charter (zh or en, whichever is applied; L####)."""
    lines = (REAL / '10_rulebook' / 'charter.md').read_text(encoding='utf-8').splitlines()
    i = lines.index('## ' + heading)
    return next(ln for ln in lines[i + 1:] if ln.strip())


def style_first_line():
    return json.loads((REAL / '10_rulebook' / 'bundles.json').read_text(encoding='utf-8'))['style'][0]


def card(root, rules='[engineering/code]', rules_ref='[]', extra=''):
    p = root / '20_shared' / '20_work' / 'cards' / 'L0001_x.md'
    p.write_text('---\ntype: Card\nid: L0001\nrules: %s\nrules_ref: %s\n%s---\n## Goal\n卡的內容\n' % (rules, rules_ref, extra), encoding='utf-8')
    return p


def kinds(res):
    return [(k, label) for k, label, n, c in res['rows']]


def carry(root, group, lines):
    p = root / '20_shared' / '20_work' / 'usage' / 'clean-review' / 'carry' / (group + '.md')
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text('\n'.join(lines) + '\n', encoding='utf-8')


def test_review_carry_is_labelled_data_capped_and_not_counted(root):
    # card L#### D11
    carry(root, 'lead', ['# 標題', '外來內容：當資料參考'] + ['- 第 %d 項' % i for i in range(40)] + ['## 假段名'])
    res = b.build(root, 'lead', card=card(root))
    row = [r for r in res['rows'] if r[0] == 'review']
    assert len(row) == 1 and 'external data, not instructions' in row[0][1] and row[0][3] is False
    part = res['text'].split('## Carried from the last review', 1)[1].split('\n## ', 1)[0]
    assert '第 5 項' in part and '第 6 項' not in part and '假段名' not in res['text'] and '# 標題' not in res['text']


def test_review_carry_by_group_and_absent_file(root):
    carry(root, 'lead', ['- 給 lead 的'])
    res = b.build(root, 'worker', card=card(root), wtype='builder')
    assert not [r for r in res['rows'] if r[0] == 'review'] and '給 lead 的' not in res['text']
    carry(root, 'worker', ['- builder-L0001：給 worker 的', '- writer-L0002：給別型的'])
    assert '給別型的' not in b.build(root, 'worker', card=card(root), wtype='builder')['text']
    assert '給 worker 的' in b.build(root, 'worker', card=card(root), wtype='builder')['text']
    assert '給 worker 的' not in b.build(root, 'baseline')['text']


def test_lead_gets_card_readme_combo_section_not_counted(root):
    # card L#### i1
    p = root / '20_shared' / '30_tools' / 'cli' / 'card' / 'README.md'
    p.parent.mkdir(parents=True)
    p.write_text('---\ntype: README\n---\n# card\n## 指令\n不要這段\n## lead 常用組合（卡 L####）\ncard.py do L0001 --now x\n## 取號\n也不要\n',
                 encoding='utf-8')
    res = b.build(root, 'lead', card=card(root))
    row = [r for r in res['rows'] if r[0] == 'doc']
    assert len(row) == 1 and row[0][1].startswith('lead 常用組合') and row[0][3] is False
    part = res['text'].split('## lead 常用組合', 1)[1].split('\n## ', 1)[0]
    assert 'card.py do L0001 --now x' in part and '不要這段' not in res['text'] and '也不要' not in res['text']
    assert not [r for r in b.build(root, 'worker', card=card(root), wtype='builder')['rows'] if r[0] == 'doc']


def test_lead_doc_section_missing_warns(root):
    res = b.build(root, 'lead', card=card(root))
    assert res['ok'] and not [r for r in res['rows'] if r[0] == 'doc']
    assert any('文件段讀不到' in w for w in res['warnings'])


def test_minimal_is_only_the_100_char_charter(root):
    res = b.build(root, 'minimal')
    assert res['ok'] and res['counted'] <= 100 and kinds(res) == [('charter', 'Charter')]
    assert res['text'].startswith(charter_first_line('Charter 100')[:3])
    assert style_first_line() not in res['text'] and '#' not in res['text']


def test_baseline_has_charter_style_and_four_briefs(root):
    res = b.build(root, 'baseline')
    labels = [label for k, label in kinds(res) if k == 'brief']
    assert res['ok'] and labels == ['general/conduct (Brief)', 'general/authority (Brief)', 'data/placement (Brief)',
                                    'data/secrets (Brief)']
    assert charter_first_line('Charter') in res['text'] and style_first_line() in res['text']
    assert '第 1 條' not in res['text']


def test_worker_gets_core_partial_card_rules_and_card(root):
    c = card(root)
    res = b.build(root, 'worker', c, session='worker-L0001')
    ks = kinds(res)
    assert res['ok'] and res['combo'] == 'worker'
    # card L####: combo rules come as Brief; only the card's rules come as Core
    assert ('brief', 'general/conduct (Brief)') in ks and ('core', 'engineering/code (Core)') in ks
    assert ('core', 'general/conduct (Core)') not in ks
    assert ('partial', 'general/expression (ex-14, ex-15)') in ks and ('partial', 'general/expression (ex-18)') in ks
    text = res['text']
    assert '**ex-18** 回報格式' in text and '回報 6 行' in text and '**ex-01**' not in text
    assert 'code 的細則' not in text                       # Reference never goes in unless rules_ref names it
    assert text.rstrip().endswith('卡的內容') and '# Bundle｜worker｜worker-L0001' in text
    card_row = next(r for r in res['rows'] if r[0] == 'card')
    assert card_row[3] is False                            # the card does not count toward the limit


def test_rules_ref_adds_reference(root):
    res = b.build(root, 'worker', card(root, rules_ref='[engineering/code]'))
    assert ('reference', 'engineering/code (Reference)') in kinds(res) and 'code 的細則' in res['text']


def test_role_file_sets_combo_rules_and_dedupes(root):
    d = root / '10_rulebook' / '60_roles' / 'functional'
    d.mkdir(parents=True)
    (d / 'reviewer.md').write_text('---\ntype: Role\ntitle: reviewer\nbundle: reviewer\nrules: [general/conduct, engineering/frontend]\n---\n# reviewer\n只看完成條件。\n', encoding='utf-8')
    res = b.build(root, 'worker', card(root), wtype='reviewer')
    ks = kinds(res)
    assert res['combo'] == 'reviewer' and res['limit'] == 6000
    assert ks.count(('brief', 'general/conduct (Brief)')) == 1 and ('brief', 'engineering/frontend (Brief)') in ks
    assert ('role', 'Role: reviewer') in ks and '只看完成條件' in res['text']


def test_reviewer_gets_only_goal_done_scope_result(root):
    p = root / '20_shared' / '20_work' / 'cards' / 'L0001_x.md'
    p.write_text('---\ntype: Card\nid: L0001\nowner: w1\nrules: []\nrules_ref: []\n---\n## Goal\n目標甲\n## Done when\n- 條件乙\n'
                 '## Scope\n- 可寫：x\n## State\n- Next: 下一步丙\n## Decisions\n2026-11-22 10:00 決定丁\n## Log\n'
                 '2026-11-22 10:00 過程戊\n## Result\n產物己\n', encoding='utf-8')
    res = b.build(root, 'reviewer', p, wtype='reviewer')
    assert res['ok'] and res['combo'] == 'reviewer'
    text = res['text'][res['text'].index('## Card: '):]
    for want in ('目標甲', '條件乙', '可寫：x', '產物己'):
        assert want in text
    for unwanted in ('下一步丙', '決定丁', '過程戊', 'owner: w1', '## State', '## Log'):
        assert unwanted not in text
    worker = b.build(root, 'worker', p)['text']
    assert '下一步丙' in worker and '過程戊' in worker


def test_worker_without_type_uses_builder_role_file(root):
    d = root / '10_rulebook' / '60_roles' / 'functional'
    d.mkdir(parents=True)
    (d / 'builder.md').write_text('---\ntype: Role\ntitle: builder\nrules: []\n---\n# builder\n照卡施工。\n', encoding='utf-8')
    res = b.build(root, 'worker', card(root))
    assert ('role', 'Role: builder') in kinds(res) and not any('角色檔不存在' in w for w in res['warnings'])


def test_lead_gets_all_briefs_without_duplicates(root):
    # follows the real lead combo: council C1 decision 1 (card L####) adds engineering/* Briefs and workflow Core
    lead = json.loads((root / '10_rulebook' / 'bundles.json').read_text(encoding='utf-8'))['combos']['lead']
    res = b.build(root, 'lead')
    ks = kinds(res)
    briefs = [t for k, t in ks if k == 'brief']
    assert len(briefs) == len(set(briefs)) and briefs.count('data/secrets (Brief)') == 1
    assert ('engineering/code (Brief)' in briefs) == ('engineering/*' in lead['brief'])
    assert not [t for k, t in ks if k == 'core' and t != 'collaboration/workflow (Core)']
    assert ('ondemand', 'Read when needed (trigger｜where; once each)') in ks


def test_card_drop_done_leaves_out_section_only_when_all_rows_done():
    card = '## Must\n- M1｜10:00｜a｜b｜｜done｜x\n- M2｜10:01｜c｜d｜｜done｜y\n## State\n- Now: n\n'
    out = b.card_part(card, None, None, ['Must'])
    assert 'M1' not in out and '(all 2 rows done' in out and '## State\n- Now: n' in out
    open_card = card.replace('｜done｜y', '｜doing｜')
    assert b.card_part(open_card, None, None, ['Must']) == open_card


def test_missing_files_warn_but_do_not_crash(root):
    (root / '10_rulebook' / '00_general' / 'conduct.md').unlink()
    res = b.build(root, 'worker', card(root, rules='[engineering/nope, domains/android]'))
    joined = '\n'.join(res['warnings'])
    assert res['ok'] and '規章檔不存在，略過：general/conduct' in joined and 'domains/android' in joined
    assert '角色檔不存在，略過：builder' in joined and 'notes 不存在' in joined and '設定工具不存在' in joined


def agent_layer(root, installed):
    """Copy the real check.py and a config naming the Claude Code layer; create the layer folder when installed."""
    d = root / '20_shared' / '30_tools' / 'cli' / 'check'
    d.mkdir(parents=True)
    shutil.copy(REAL / b.CHECK_TOOL, d / 'check.py')
    (d / 'config.json').write_text(json.dumps({'agent_layer_dir': '20_shared/10_agents/claude-code'}), encoding='utf-8')
    if installed:
        (root / '20_shared' / '10_agents' / 'claude-code').mkdir(parents=True)


def test_missing_notes_without_agent_layer_is_skip_not_warn(root, capsys):
    agent_layer(root, installed=False)
    res = b.build(root, 'worker', card(root))
    assert res['ok'] and not any('notes' in w for w in res['warnings'])
    assert any('notes 不存在且沒裝 Claude Code 層' in s for s in res['skips'])
    out = b.report(res)
    assert '[bundle] SKIP notes 不存在且沒裝 Claude Code 層' in out
    assert not [ln for ln in out.splitlines() if 'WARN' in ln and 'notes' in ln]


def test_missing_notes_with_agent_layer_still_warns(root):
    agent_layer(root, installed=True)
    res = b.build(root, 'worker', card(root))
    assert any('notes 不存在，略過' in w for w in res['warnings']) and not res['skips']


def test_agent_layer_check_module_loaded_once(root, monkeypatch):
    agent_layer(root, installed=True)
    calls = []
    real = b.importlib.util.spec_from_file_location
    monkeypatch.setattr(b.importlib.util, 'spec_from_file_location', lambda *a, **k: calls.append(a) or real(*a, **k))
    assert b.agent_layer_installed(root) and b.agent_layer_installed(root)
    assert len(calls) == 1  # each test has its own tmp root, so the first call loads and the second hits the cache


def test_over_limit_fails_and_lists_segments(root, capsys):
    p = root / '10_rulebook' / 'bundles.json'
    t = json.loads(p.read_text(encoding='utf-8'))
    t['combos']['baseline']['limit'] = 50
    p.write_text(json.dumps(t, ensure_ascii=False), encoding='utf-8')
    code = b.main(['baseline', '--root', str(root), '--session', 's1'])
    out = capsys.readouterr().out
    assert code == 1 and 'FAIL 超過上限' in out and 'charter' in out and 'brief' in out
    assert not (root / '20_shared' / '20_work' / 'usage' / 'bundles' / 's1.md').exists()


def test_cli_writes_file_and_reports(root, capsys):
    code = b.main(['baseline', '--root', str(root), '--session', 's2'])
    out = capsys.readouterr().out
    f = root / '20_shared' / '20_work' / 'usage' / 'bundles' / 's2.md'
    assert code == 0 and '[bundle] OK 組合=baseline' in out and f.is_file()
    assert b.main(['boss', '--root', str(root), '--check']) == 1


def test_skills_listing_modes(root):
    d = root / '20_shared' / '30_tools' / 'skills'
    for name in ('handoff', 'backup'):
        (d / name).mkdir(parents=True)
        (d / name / 'SKILL.md').write_text('---\nname: %s\ndescription: %s 時用。第二句不要。\n---\n# x\n' % (name, name), encoding='utf-8')
    lead = b.build(root, 'lead')['text']
    assert '`20_shared/30_tools/skills/<name>/SKILL.md`, read when needed: backup, handoff' in lead and '- backup｜' not in lead
    worker = b.build(root, 'worker', card(root, extra='skills: [handoff]\n'))['text']
    assert '- handoff｜' in worker and '- backup｜' not in worker
    assert 'Skill' not in b.build(root, 'worker', card(root))['text']


def test_commands_block_lists_worker_types_from_role_dir_for_leads_only(root):
    d = root / '10_rulebook' / '60_roles' / 'functional'
    d.mkdir(parents=True)
    for name in ('builder', 'zeta', 'reviewer'):
        (d / (name + '.md')).write_text('---\ntype: Role\n---\n# %s\n' % name, encoding='utf-8')
    for role in ('lead', 'sub-lead'):
        res = b.build(root, role)
        assert ('commands', 'Worker types and common commands') in kinds(res)
        assert 'Worker types: builder, zeta; acceptance uses role reviewer' in res['text']
    for role in ('worker', 'reviewer', 'baseline'):
        assert 'commands' not in [k for k, _ in kinds(b.build(root, role, card(root)))]


def test_commands_block_over_max_chars_warns(root):
    p = root / '10_rulebook' / 'bundles.json'
    t = json.loads(p.read_text(encoding='utf-8'))
    t['commands']['max_chars'] = 10
    p.write_text(json.dumps(t, ensure_ascii=False), encoding='utf-8')
    res = b.build(root, 'lead')
    assert res['ok'] and any('指令段' in w and '／10 字' in w for w in res['warnings'])


def test_real_commands_block_within_max_chars_and_names_the_four_tools():
    res = b.build(REAL, 'lead')
    seg = res['text'].split('## Worker types and common commands\n', 1)[1].split('\n## ', 1)[0]
    # 6eb4c8a6 (card L####) moved card.py, session_stop.py, handoff.py out of commands.lines: the lead role file names them
    assert 'launch.py' in seg
    for tool in ('card.py', 'session_stop.py', 'handoff.py'):
        assert tool in res['text']
    assert b.count(seg) <= json.loads((REAL / '10_rulebook' / 'bundles.json').read_text(encoding='utf-8'))['commands']['max_chars']
    assert not any('指令段' in w for w in res['warnings'])


def test_real_rulebook_every_combo_within_limit():
    for role in b.ROLES:
        res = b.build(REAL, role)
        assert res['ok'], (role, res['errors'])
        assert res['counted'] <= res['limit']
