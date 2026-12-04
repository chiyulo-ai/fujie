# cc_update.py: fixtures built here in tmp_path; no network (fetch is replaced or --input-dir is used).
import importlib.util
import json
import subprocess
import sys
import urllib.error
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parent.parent / 'cc_update.py'
spec = importlib.util.spec_from_file_location('cc_update', TOOL)
cc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cc)

CHANGELOG_V1 = """# Claude Code changelog

**2.1.2**

December 2, 2026

* Fixed a thing

**2.1.1**

December 1, 2026

* Added a thing
"""
CHANGELOG_V2 = CHANGELOG_V1.replace('# Claude Code changelog\n', '# Claude Code changelog\n\n**2.1.3**\n\nDecember 3, 2026\n\n* Added `Interrupt` hook event\n* Improved colors\n')
CODE_V1 = """# Claude Code Docs

- [Overview](https://code.claude.com/docs/en/overview.md): Intro.
- [Hooks](https://code.claude.com/docs/en/hooks.md): Hooks reference.
- [SDK hooks](https://code.claude.com/docs/en/agent-sdk/hooks.md): SDK hooks.
"""
CODE_V2 = CODE_V1.replace('Hooks reference.', 'Hooks reference, with Interrupt.') + \
    '- [Mods](https://code.claude.com/docs/en/mods.md): New page.\n'
PLATFORM = '# Claude\n\n- [Documentation](https://platform.claude.com/docs/en/home.md)\n'
MODELS_V1 = '# Models\n\n| Opus 5 | active |\n| Haiku 5 | active |\n'
MODELS_V2 = MODELS_V1.replace('| Haiku 5 | active |', '| Haiku 5 | deprecated |')
KB = """# index

## A. Claude Code（基底 https://code.claude.com/docs/en/）

### Getting started
- Overview｜overview｜摘→cc-more.md
- Hooks｜hooks｜摘→cc-config.md

### Agent SDK（基底同上，路徑前綴 agent-sdk/）
- overview、hooks｜2 頁｜摘→cc-sdk.md

## B. Claude Platform（基底 https://platform.claude.com/docs/en/）
- Documentation｜home｜摘→pf-build.md
- Models overview｜models/overview｜摘→pf-models.md
"""
SOURCES = {
    'sources': [
        {'name': 'changelog.md', 'url': 'https://code.claude.com/docs/en/changelog.md', 'kind': 'changelog'},
        {'name': 'code-llms.txt', 'url': 'https://code.claude.com/docs/llms.txt', 'kind': 'index'},
        {'name': 'platform-llms.txt', 'url': 'https://platform.claude.com/llms.txt', 'kind': 'index'},
        {'name': 'models.md', 'url': 'https://platform.claude.com/docs/en/models/overview.md', 'kind': 'page'},
    ],
    'workflow_keywords': ['hook', 'deprecat'],
}


def put(d, changelog, code, models=MODELS_V1, platform=PLATFORM):
    d.mkdir(parents=True, exist_ok=True)
    for name, text in [('changelog.md', changelog), ('code-llms.txt', code),
                       ('platform-llms.txt', platform), ('models.md', models)]:
        (d / name).write_text(text, encoding='utf-8')
    return d


@pytest.fixture
def env(tmp_path):
    kb = tmp_path / 'index.md'
    kb.write_text(KB, encoding='utf-8')
    (tmp_path / 'sources.json').write_text(json.dumps(SOURCES), encoding='utf-8')
    return tmp_path, kb


def run(env, inp, *extra):
    tmp, kb = env
    cmd = [sys.executable, str(TOOL), '--data-dir', str(tmp / 'data'), '--kb-index', str(kb),
           '--log-dir', str(tmp / 'logs'), '--sources', str(tmp / 'sources.json'), *extra]
    if inp is not None:
        cmd += ['--input-dir', str(inp)]
    r = subprocess.run(cmd, capture_output=True)
    return r.returncode, r.stdout.decode('utf-8')


def files(d):
    return sorted(str(p.relative_to(d)) for p in d.rglob('*')) if d.exists() else []


def test_dry_run_writes_nothing(env):
    tmp, _ = env
    code, out = run(env, put(tmp / 'in1', CHANGELOG_V1, CODE_V1))
    assert code == 0 and '乾跑' in out and '首次建基準：2 版，最新 2.1.2' in out and '首次建基準：4 行' in out
    assert files(tmp / 'data') == [] and files(tmp / 'logs') == []


def test_baseline_then_diff_kb_mapping_and_workflow(env):
    tmp, _ = env
    assert run(env, put(tmp / 'in1', CHANGELOG_V1, CODE_V1), '--apply')[0] == 0
    code, out = run(env, put(tmp / 'in2', CHANGELOG_V2, CODE_V2, MODELS_V2), '--apply', '--force')
    assert code == 0
    diff = next((tmp / 'data' / 'diffs').glob('*.md')).read_text(encoding='utf-8')
    assert '#### 新版 2.1.3' in diff and '#### 新版 2.1.2' not in diff
    assert '- 新增｜Mods｜https://code.claude.com/docs/en/mods.md｜New page.｜影響：index.md 未列' in diff
    assert '- 改描述｜Hooks｜https://code.claude.com/docs/en/hooks.md｜Hooks reference, with Interrupt.｜影響：cc-config.md' in diff
    assert '- 影響：pf-models.md；+1 行、-1 行' in diff and '+| Haiku 5 | deprecated |' in diff
    wf = diff.split('### 影響使用者工作流')[2].split('### changelog.md')[0]  # section of the second run
    assert '- 2.1.3｜* Added `Interrupt` hook event' in wf
    assert '- Hooks｜Hooks reference, with Interrupt.' in wf
    assert '- models.md｜| Haiku 5 | deprecated |' in wf
    assert 'Improved colors' not in wf and 'Mods' not in wf
    assert '首次建基準' in diff  # first run kept in the same day's file
    assert '差異 5 項' in (tmp / 'data' / 'latest.md').read_text(encoding='utf-8')
    assert (tmp / 'data' / 'snapshots' / 'models.md').read_text(encoding='utf-8') == MODELS_V2
    assert len(list((tmp / 'logs').glob('*.log'))) == 1


def test_same_day_rerun_skips_and_due(env):
    tmp, _ = env
    assert run(env, None, '--due')[0] == 1
    inp = put(tmp / 'in1', CHANGELOG_V1, CODE_V1)
    run(env, inp, '--apply')
    before = {p: p.stat().st_mtime_ns for p in (tmp / 'data').rglob('*')}
    code, out = run(env, inp, '--apply')
    assert code == 0 and '[cc-update] SKIP' in out
    code, out = run(env, None, '--due')
    assert code == 0 and '[cc-update] OK 今天已跑' in out
    assert {p: p.stat().st_mtime_ns for p in (tmp / 'data').rglob('*')} == before


def test_due_missing_message(env):
    code, out = run(env, None, '--due')
    assert code == 1 and '[cc-update] WARN 今天未跑（上次 無）' in out


def test_unchanged_reports_no_diff(env):
    tmp, _ = env
    inp = put(tmp / 'in1', CHANGELOG_V1, CODE_V1)
    run(env, inp, '--apply')
    code, out = run(env, inp, '--force')
    assert code == 0 and '差異 0 項' in out and out.count('- 無變動') == 4 and '- 無命中' in out


def test_unrecognized_format_fails_without_writing(env):
    tmp, _ = env
    code, out = run(env, put(tmp / 'in1', 'no versions here\n', CODE_V1), '--apply')
    assert code == 2 and '格式認不得' in out and files(tmp / 'data') == []


def test_bad_sources_file_refused(env):
    tmp, _ = env
    (tmp / 'sources.json').write_text(json.dumps({'sources': [{'name': 'a', 'url': 'u', 'kind': 'x'}]}), encoding='utf-8')
    code, out = run(env, put(tmp / 'in1', CHANGELOG_V1, CODE_V1), '--apply')
    assert code == 1 and '來源清單讀不了' in out and files(tmp / 'data') == []


def test_no_network_returns_2(env, monkeypatch, capsys):
    tmp, kb = env

    def boom(url):
        raise urllib.error.URLError('getaddrinfo failed')
    monkeypatch.setattr(cc, 'fetch', boom)
    monkeypatch.setattr(sys, 'argv', ['cc_update.py', '--apply', '--data-dir', str(tmp / 'data'),
                                      '--kb-index', str(kb), '--log-dir', str(tmp / 'logs'),
                                      '--sources', str(tmp / 'sources.json')])
    assert cc.main() == 2
    out = capsys.readouterr().out
    assert '[cc-update] FAIL 連不上 https://code.claude.com/docs/en/changelog.md：getaddrinfo failed' in out
    assert files(tmp / 'data') == []


def test_kb_index_parse_prefix_and_bases():
    assert cc.parse_kb_index(KB) == {
        'https://code.claude.com/docs/en/overview': '摘→cc-more.md',
        'https://code.claude.com/docs/en/hooks': '摘→cc-config.md',
        'https://code.claude.com/docs/en/agent-sdk/overview': '摘→cc-sdk.md',
        'https://code.claude.com/docs/en/agent-sdk/hooks': '摘→cc-sdk.md',
        'https://platform.claude.com/docs/en/home': '摘→pf-build.md',
        'https://platform.claude.com/docs/en/models/overview': '摘→pf-models.md',
    }


def test_shipped_sources_fixed_values():
    sources, kws = cc.load_sources(cc.SOURCES_FILE)
    assert [(s['name'], s['url'], s['kind']) for s in sources] == [
        ('changelog.md', 'https://code.claude.com/docs/en/changelog.md', 'changelog'),
        ('code-llms.txt', 'https://code.claude.com/docs/llms.txt', 'index'),
        ('platform-llms.txt', 'https://platform.claude.com/llms.txt', 'index'),
        ('platform-release-notes.md', 'https://platform.claude.com/docs/en/release-notes/overview.md', 'page'),
        ('models-overview.md', 'https://platform.claude.com/docs/en/models/overview.md', 'page'),
        ('model-deprecations.md', 'https://platform.claude.com/docs/en/about-claude/model-deprecations.md', 'page'),
        ('pricing.md', 'https://platform.claude.com/docs/en/about-claude/pricing.md', 'page'),
        ('claudedev-llms.txt', 'https://claude.dev/llms.txt', 'index'),
    ]
    assert 'hook' in kws and 'deprecat' in kws and all(k == k.lower() for k in kws)


def test_constants_fixed_values():
    assert (cc.PAUSE_S, cc.TIMEOUT_S, cc.PAGE_DIFF_MAX, cc.WORKFLOW_MAX) == (2, 30, 200, 60)
    assert cc.DATA_DIR_REL == '20_shared/20_work/usage/cc-update'
    assert cc.KB_INDEX_REL == '10_rulebook/80_library/notes/claude-kb/index.md'
    assert cc.LOG_DIR_REL == '20_shared/20_work/usage/logs/cc-update'
    assert cc.KINDS == ('changelog', 'index', 'page')


def test_index_line_formats():
    got = cc.parse_index('- [A](https://x/a.md): d1\n- [B](https://x/b.md) - d2\n- [C](https://x/c.md)\n')
    assert got == {'https://x/a.md': ('A', 'd1'), 'https://x/b.md': ('B', 'd2'), 'https://x/c.md': ('C', '')}


def test_index_claudedev_post_line():
    # claude.dev/llms.txt post line as fetched 2026-12-03: meta, nested markdown link, then summary.
    url = 'https://claude.dev/blog/solving-code-review-at-anthropic/'
    line = (f'- [How the Claude Code team does code review]({url}): 2026-10-15 · engineering · 14 min · '
            '[markdown](https://claude.dev/blog/solving-code-review-at-anthropic.md) — How do you review code?\n')
    got = cc.parse_index('# claude.dev\n\n## posts\n' + line)
    assert list(got) == [url]
    assert got[url][0] == 'How the Claude Code team does code review'
    assert got[url][1].startswith('2026-10-15 · engineering')


def test_remind_text_window_and_state(tmp_path):
    # card L####: reminder from 05:00 until today's run is in; unreadable state counts as not run
    from datetime import datetime
    d = tmp_path / 'data'
    assert cc.remind_text(d, datetime(2026, 12, 3, 4, 59)) == ''
    assert cc.remind_text(d, datetime(2026, 12, 3, 5, 0)) == cc.REMIND_TEXT
    d.mkdir()
    (d / 'state.json').write_text(json.dumps({'fetched': '2026-12-02'}), encoding='utf-8')
    assert cc.remind_text(d, datetime(2026, 12, 3, 23, 0)) == cc.REMIND_TEXT  # yesterday's run does not count
    (d / 'state.json').write_text(json.dumps({'fetched': '2026-12-03'}), encoding='utf-8')
    assert cc.remind_text(d, datetime(2026, 12, 3, 6, 0)) == ''
    (d / 'state.json').write_text('{bad', encoding='utf-8')
    assert cc.remind_text(d, datetime(2026, 12, 3, 6, 0)) == cc.REMIND_TEXT


def test_remind_fixed_values():
    assert cc.REMIND_FROM_HOUR == 5
    assert cc.REMIND_TEXT == 'cc-update 今天未跑：照 skill whats-new 跑'
