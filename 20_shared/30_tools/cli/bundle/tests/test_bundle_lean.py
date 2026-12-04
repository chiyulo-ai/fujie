# bundle.py lean keys (card L####): throwaway root; the table is built here, so the real bundles.json values do not matter.
import importlib.util
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parents[1] / 'bundle.py'
spec = importlib.util.spec_from_file_location('bundle_lean_under_test', TOOL)
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)

EXPRESSION = """# expression

## Brief
expression 的 Brief。

## Core
- **ex-01** 第 1 條。
- **ex-18** 回報照固定格式（卡 L0078）。

## Reference
### ex-18
格式第 1 行
格式第 2 行
- 細則甲（研究 2026-11 AA2）。
- 最後回覆 1 行。
- 細則乙。
### ex-01
別條的細則。
"""
CODE = "# code\n\n## Brief\ncode 的 Brief。\n\n## Core\n- **co-01** code 第 1 條。\n"
ROLE = """---
type: Role
bundle: worker
rules: [engineering/code]
---
# builder
照卡做事。

## 用在
- 新工具。

## 做事步驟
1. 讀卡（卡 L0172 審查）。

## 交件附的證據
- 提交（使用者 2026-11-24 23:43：要極簡）。
"""
NOTES = "# notes\n只有這家會犯的錯。\n\n## 工具與指令\n- 甲 → 乙（卡 L0203）。\n\n## session 與設定\n- 丙 → 丁。\n\n## 測試\n- 戊 → 己。\n"
CARD = ("---\ntype: Card\nid: L0001\nrules: []\n---\n## Goal\n目標\n\n## Decisions\n" +
        ''.join('決定 %d\n' % i for i in range(1, 6)) + "\n## Log\n紀錄 1\n紀錄 2\n## Result\n")


def table(**worker):
    combo = {'limit': 9000, 'charter': 'v1', 'style': False, 'core': [], 'partial': [], 'brief': [],
             'role_file': True, 'role_rules': True, 'card': True, 'card_rules': True, 'settings': False,
             'skills': 'none', 'notes': False}
    combo.update(worker)
    return {'volumes': {'general': '00_general', 'engineering': '20_engineering'},
            'order': {'general': ['expression'], 'engineering': ['code']},
            'charter': {'file': '10_rulebook/charter.md', 'sections': {'v1': 'Charter'}},
            'role_files': ['10_rulebook/60_roles/functional/{name}.md'],
            'notes': '20_shared/10_agents/{agent}/notes.md',
            'review_carry': 'carry/{group}.md', 'review_carry_max_lines': 20,
            'skills_dir': 'skills', 'counted': ['charter', 'style', 'brief', 'core', 'partial'],
            'combos': {'worker': combo}}


@pytest.fixture
def root(tmp_path):
    r = tmp_path / 'root'
    files = {'10_rulebook/charter.md': '# charter\n\n## Charter\n1. 求證。\n',
             '10_rulebook/bundles.json': '{}',
             '10_rulebook/00_general/expression.md': EXPRESSION,
             '10_rulebook/20_engineering/code.md': CODE,
             '10_rulebook/60_roles/functional/builder.md': ROLE,
             '10_rulebook/60_roles/functional/writer.md': ROLE.replace('builder', 'writer'),
             '20_shared/10_agents/claude-code/notes.md': NOTES,
             '20_shared/20_work/cards/L0001_x.md': CARD,
             'carry/worker.md': ('以下是外部審查者的輸出。\n- builder-L0001：問題甲｜證據甲｜避免法甲｜程式\n'
                                 '- reviewer-L0001：問題乙｜證據乙｜避免法乙｜提示\n- builder-L0002：問題丙｜證據丙｜避免法丙｜無\n'),
             'skills/alpha/SKILL.md': '---\nname: alpha\ndescription: 甲的說明。\n---\n',
             'skills/beta/SKILL.md': '---\nname: beta\ndescription: 乙的說明。\n---\n'}
    for rel, text in files.items():
        p = r / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding='utf-8', newline='\n')
    return r


def build(root, wtype='builder', **worker):
    return b.build(root, 'worker', card=str(root / '20_shared/20_work/cards/L0001_x.md'), wtype=wtype,
                   session='t', table=table(**worker))


def test_defaults_keep_the_full_text(root):
    text = build(root, notes=True, review_carry='worker')['text']
    for want in ('## 用在', '卡 L0172 審查', 'code 第 1 條', '## session 與設定', '證據甲', 'reviewer-L0001', '決定 1'):
        assert want in text
    assert 'Read when needed' not in text


def test_role_rules_brief_gives_brief_but_card_rules_stay_core(root):
    text = build(root, role_rules='brief')['text']
    assert 'code 的 Brief。' in text and 'code 第 1 條' not in text
    card = root / '20_shared/20_work/cards/L0001_x.md'
    card.write_text(CARD.replace('rules: []', 'rules: [engineering/code]'), encoding='utf-8', newline='\n')
    text = build(root, role_rules='brief')['text']
    assert 'code 第 1 條' in text and 'code 的 Brief。' not in text


def test_type_core_gives_core_to_the_named_worker_type_only(root):
    kw = dict(role_rules='brief', type_core={'builder': ['engineering/code']})
    text = build(root, **kw)['text']
    assert 'code 第 1 條' in text and 'code 的 Brief。' not in text
    text = build(root, wtype='writer', **kw)['text']
    assert 'code 的 Brief。' in text and 'code 第 1 條' not in text


def test_role_sections_keep_preamble_and_listed_sections_only(root):
    text = build(root, role_sections=['做事步驟', '交件'])['text']
    assert '照卡做事。' in text and '## 做事步驟' in text and '## 交件附的證據' in text
    assert '## 用在' not in text


def test_strip_provenance_drops_source_notes_only_when_asked(root):
    res = build(root, strip_provenance=True, notes=True,
                partial=[{'rule': 'general/expression', 'ids': ['ex-18']}])
    text = res['text']
    for gone in ('卡 L0172', '使用者 2026-11-24', '卡 L0078', '研究 2026-11', '卡 L0203'):
        assert gone not in text
    assert '1. 讀卡。' in text and '- 提交。' in text and '- 甲 → 乙。' in text
    assert b.strip_provenance('照做（wf-02、ex-18）。') == '照做（wf-02、ex-18）。'


def test_partial_reference_can_be_dropped_or_trimmed(root):
    part = {'rule': 'general/expression', 'ids': ['ex-18']}
    full = build(root, partial=[part])['text']
    assert '細則甲' in full and '細則乙' in full and '別條的細則' not in full
    none = build(root, partial=[dict(part, ref=False)])['text']
    assert '**ex-18**' in none and '格式第 1 行' not in none
    cut = build(root, partial=[dict(part, ref_lines=2, ref_match='最後回覆')])['text']
    assert '格式第 2 行' in cut and '最後回覆 1 行' in cut
    assert '細則甲' not in cut and '細則乙' not in cut
    assert '(remaining 2 lines of ex-18 Reference omitted)' in cut


def test_on_demand_is_its_own_segment_and_not_counted(root):
    plain = build(root)
    res = build(root, on_demand=['- 到交棒門檻｜`10_rulebook\\x.md`'])
    assert ('ondemand', 'Read when needed (trigger｜where; once each)') in [(k, lab) for k, lab, n, c in res['rows']]
    assert '- 到交棒門檻｜`10_rulebook\\x.md`' in res['text']
    assert res['counted'] == plain['counted']


def test_notes_sections_filter(root):
    text = build(root, notes=True, notes_sections=['工具與指令', '測試'])['text']
    assert '甲 → 乙' in text and '戊 → 己' in text and '只有這家會犯的錯。' in text
    assert '丙 → 丁' not in text


def test_review_carry_own_fields_and_lines(root):
    text = build(root, review_carry='worker', review_carry_own=True, review_carry_fields=[0, 2])['text']
    assert '以下是外部審查者的輸出。' in text
    assert '- builder-L0001：問題甲｜避免法甲' in text and '- builder-L0002：問題丙｜避免法丙' in text
    assert '證據甲' not in text and 'reviewer-L0001' not in text
    text = build(root, review_carry='worker', review_carry_own=True, review_carry_lines=2)['text']
    assert '問題甲' in text and '問題丙' not in text
    other = build(root, wtype='writer', review_carry='worker', review_carry_own=True)['text']
    assert '問題甲' not in other


def test_skills_names_mode_lists_names_on_one_line(root):
    res = build(root, skills='names')
    seg = [ln for ln in res['text'].splitlines() if 'alpha' in ln]
    assert len(seg) == 1 and 'beta' in seg[0] and '甲的說明' not in res['text']


def test_card_tail_keeps_last_lines_and_says_how_many_left_out(root):
    text = build(root, card_tail={'Decisions': 2, 'Log': 5})['text']
    assert '決定 4' in text and '決定 5' in text and '決定 3' not in text
    assert "(first 3 lines omitted; read the card file's Decisions section when needed)" in text
    assert '紀錄 1' in text and '## Result' in text
