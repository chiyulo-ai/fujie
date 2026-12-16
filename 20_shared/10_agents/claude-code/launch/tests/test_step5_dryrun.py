# Purpose: 端到端：本機 HEAD 乾淨 clone → settings check → launch.py lead --dry-run（未啟用與啟用 .claude/settings.json 各 1 次），比對 command 行的必要旗標。不開真 session。
# Usage: 由 run_tests.py 帶到；單跑 python -m pytest -p no:cacheprovider tests/test_step5_dryrun.py。來源：環境變數 FUJIE_SRC（本機 git 夾），沒給就用根本身；不是 fujie 的 git 夾就 skip。不連網：只 clone 本機路徑；claude 換成假檔（AI_CLAUDE_BIN），不開 session、不花額度。
# Exit codes: pytest 慣例：0 全過（含 skip）、1 有不過。
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[5]   # <root>/20_shared/10_agents/claude-code/launch/tests/<this>
LAUNCH_REL = '20_shared/10_agents/claude-code/launch/launch.py'
SETTINGS_REL = '20_shared/30_tools/cli/settings/settings.py'
EXAMPLE_REL = '.claude/settings.example.json'
EFFORTS = ('low', 'medium', 'high', 'xhigh', 'max')
FAKE_CLAUDE = 'import sys\nsys.exit(0)\n'   # never reached by --dry-run; guards against a real session if it were


def title(path):
    try:
        return Path(path, 'README.md').read_text(encoding='utf-8').splitlines()[0].strip()
    except (OSError, IndexError):
        return ''


def git_source():
    """Local fujie git folder with a HEAD; skip when there is none."""
    if not shutil.which('git'):
        pytest.skip('沒有 git')
    src = Path(os.environ.get('FUJIE_SRC') or ROOT)
    if title(src) != '# fujie' or subprocess.run(['git', '-C', str(src), 'rev-parse', 'HEAD'], capture_output=True).returncode != 0:
        pytest.skip('不是 fujie 的本機 git 夾（設 FUJIE_SRC）')
    return src.resolve()


def py(cwd, env, *args):
    r = subprocess.run([sys.executable, *args], cwd=str(cwd), env=env, capture_output=True, timeout=300)
    return r.returncode, r.stdout.decode('utf-8', 'replace') + r.stderr.decode('utf-8', 'replace')


def clean_env(root, fake=None):
    env = {k: v for k, v in os.environ.items()
           if not (k.startswith('AI_') or k.startswith('CLAUDE') or k in ('CC_ROOT', 'ANTHROPIC_API_KEY', 'ANTHROPIC_AUTH_TOKEN'))}
    env.update(AI_ROOT=str(root), PYTHONIOENCODING='utf-8', GIT_TERMINAL_PROMPT='0', PYTHONDONTWRITEBYTECODE='1')
    if fake:
        env['AI_CLAUDE_BIN'] = str(fake)
    return env


SNAPSHOT_SKIP = {'.git', '__pycache__'}   # git internals and Python bytecode are not launcher writes


def snapshot(root):
    """Work-tree files with size and mtime: dry run must not write."""
    return {p.relative_to(root).as_posix(): (p.stat().st_size, p.stat().st_mtime_ns) for p in root.rglob('*')
            if p.is_file() and not SNAPSHOT_SKIP.intersection(p.relative_to(root).parts)}


TOKEN_RE = re.compile(r'"((?:[^"\\]|\\.)*)"|(\S+)')


def tokens(cmdline):
    """Undo launch.quote(): args with spaces or quotes are wrapped in "..." with \\" inside."""
    return [m.group(1).replace('\\"', '"') if m.group(1) is not None else m.group(2) for m in TOKEN_RE.finditer(cmdline)]


def test_tokens_undo_quote():
    assert tokens('--a x "b c" "" "say \\"hi\\"" dir\\sub\\f.md') == ['--a', 'x', 'b c', '', 'say "hi"', 'dir\\sub\\f.md']


def test_snapshot_skips_git_and_bytecode(tmp_path):
    (tmp_path / 'a.txt').write_text('x', encoding='utf-8')
    before = snapshot(tmp_path)
    for d in ('.git', 'x/__pycache__'):
        (tmp_path / d).mkdir(parents=True)
        (tmp_path / d / 'f').write_text('y', encoding='utf-8')
    assert snapshot(tmp_path) == before == {'a.txt': before['a.txt']}
    (tmp_path / 'b.txt').write_text('z', encoding='utf-8')
    assert 'b.txt' in snapshot(tmp_path)


def value(args, flag):
    assert flag in args, 'command 缺 %s' % flag
    i = args.index(flag)
    assert i + 1 < len(args) and not args[i + 1].startswith('--'), '%s 沒帶值' % flag
    return args[i + 1]


def inside(path, root):
    try:
        Path(path).resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


@pytest.fixture(scope='module')
def stack(tmp_path_factory):
    """Fresh clone; returns (fujie root, env for launch.py)."""
    src = git_source()
    base = tmp_path_factory.mktemp('step5')
    fujie = base / 'fujie'
    r = subprocess.run(['git', 'clone', '-q', str(src), str(fujie)], capture_output=True, env=clean_env(base))
    assert r.returncode == 0, r.stderr.decode('utf-8', 'replace')
    code, out = py(fujie, clean_env(fujie), SETTINGS_REL, 'check')
    assert code == 0 and '[settings] OK' in out, out
    fake = base / 'fake_claude.py'
    fake.write_text(FAKE_CLAUDE, encoding='utf-8')
    return fujie, clean_env(fujie, fake)


def test_clone_has_the_layer_and_is_not_opted_in(stack):
    fujie, _ = stack
    for rel in (LAUNCH_REL, '20_shared/10_agents/claude-code/hooks/pay_guard.py', EXAMPLE_REL,
                '10_rulebook/50_settings/agents/claude-code', '10_rulebook/50_settings/index.md'):
        assert (fujie / rel).exists(), 'clone 缺 %s' % rel


@pytest.mark.parametrize('opted_in', [False, True])
def test_dry_run_lead(stack, opted_in):
    fujie, env = stack
    live = fujie / '.claude' / 'settings.json'
    if opted_in:
        shutil.copyfile(fujie / EXAMPLE_REL, live)
    else:
        assert not live.exists(), '出貨版不該帶 .claude/settings.json'
    before = snapshot(fujie)
    code, out = py(fujie, env, LAUNCH_REL, 'lead', '--dry-run')
    assert code == 0, out
    assert snapshot(fujie) == before, '乾跑寫了檔'
    lines = out.splitlines()
    root_line = next((l for l in lines if l.startswith('root=')), '')
    assert Path(root_line[5:]).resolve() == fujie.resolve(), out   # ran against the fresh clone, not this repo
    assert '[launch] OK 乾跑，未開視窗、未寫檔' in lines, out
    project = '[launch] OK .claude/settings.json 在且是合法 JSON' if opted_in else '[launch] SKIP 沒啟用 .claude/settings.json'
    for want in ('[launch] OK 找到 claude CLI：', '[launch] OK hook 檔 ', project):
        assert any(l.startswith(want) for l in lines), '缺預檢 %s\n%s' % (want, out)
    assert '[launch] FAIL' not in out, out
    assert 'billing=subscription' in lines, out
    clear = next((l for l in lines if l.startswith('env 清除=')), '')
    assert 'ANTHROPIC_API_KEY' in clear and 'ANTHROPIC_AUTH_TOKEN' in clear, out

    cmd = next((l for l in lines if l.startswith('command=claude ')), None)
    assert cmd, out
    args = tokens(cmd[len('command=claude '):])
    bundle = value(args, '--append-system-prompt-file')
    assert inside(bundle, fujie) and bundle.endswith('.md'), bundle
    settings = value(args, '--settings')
    assert inside(settings, fujie) and settings.endswith('.settings.json'), settings
    assert value(args, '--permission-mode') == 'auto'
    assert value(args, '--model')
    assert value(args, '--effort') in EFFORTS
    name = value(args, '--name')
    assert re.fullmatch(r'lead\d*', name), name
    assert value(args, '--remote-control')
    for bad in ('-p', '--print', '--dangerously-skip-permissions', '--resume'):
        assert bad not in args, 'command 不該有 %s' % bad
