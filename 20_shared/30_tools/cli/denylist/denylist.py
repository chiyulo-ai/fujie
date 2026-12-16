# 用途：由單一禁止清單 10_rulebook\denylist.json 產生 5 份角色設定檔的 permissions 與 autoMode 段、.claude\settings.json 的 deny 段；並比對是否一致
# 用法：python denylist.py build [--apply]｜python denylist.py check｜python denylist.py show <project|lead|sub-lead|worker|reviewer|baseline>｜python denylist.py exceptions [--role 角色]
# 結束碼：0 一致或已寫入（build 不帶 --apply 只列差異；--apply 後產生器不管的鍵仍不符只印 WARN；exceptions 只列狀態；check 時沒裝 Claude Code 層只驗清單格式並印 SKIP）｜1 拒絕且未動檔（不一致、清單或設定檔讀不到）｜2 中途失敗
import argparse
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path
from types import SimpleNamespace

TOOL = 'denylist'
PROJECT = 'project'
AUTOMODE_KEYS = ('environment', 'allow', 'soft_deny', 'hard_deny')
PROJECT_FORBIDDEN = ('autoMode', 'autoContinueAtUsageLimit', 'hooks', 'statusLine', 'askUserQuestionTimeout')
# Pin and verifier files: any uncommitted change here turns every project exception off (C4 decision 4).
PINNED = ('10_rulebook/denylist.json', '20_shared/30_tools/cli/denylist/denylist.py',
          '20_shared/10_agents/claude-code/hooks/pay_guard.py', '20_shared/10_agents/claude-code/launch/launch.py')
# Once project_exceptions exists, shared allow rules must not name a project folder or a scratch card folder.
PROJECT_PATH_RE = re.compile(r'30_projects[/\\]|scratch[/\\][A-Z]\d', re.I)
SHA_RE = re.compile(r'^[0-9a-f]{64}$')
EXCEPTION_ITEM_KEYS = ('id', 'roles', 'commands', 'source', 'card', 'review_after')
# The Claude Code layer ships as a separate package laid over this one; check.py owns the installed test,
# loaded from this tool's own repo; the config is read from the root under check.
CHECK_TOOL = '20_shared/30_tools/cli/check/check.py'
CHECK_CONFIG = '20_shared/30_tools/cli/check/config.json'
_check_module = None


def find_root(start=None):
    d = Path(start).resolve() if start else Path(__file__).resolve().parent
    for cand in (d, *d.parents):
        if (cand / '10_rulebook').is_dir() and (cand / '20_shared').is_dir():
            return cand
    return None


def load(root):
    with open(Path(root) / '10_rulebook' / 'denylist.json', encoding='utf-8-sig') as f:
        return json.load(f)


def targets(data):
    return [PROJECT] + list(data.get('roles', []))


def in_scope(scope, target):
    scope = scope or []
    if 'all' in scope:
        return True
    if 'roles' in scope:
        return target != PROJECT
    return target in scope


def uniq(seq):
    seen, out = set(), []
    for x in seq:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


def deny_for(data, target):
    out = []
    for item in data.get('items', []):
        if not in_scope(item.get('scope'), target):
            continue
        if 'deny_roles' in item and target not in item['deny_roles']:
            continue
        out += item.get('deny', [])
    return uniq(out)


def allow_for(data, target):
    out = []
    for entry in data.get('allow', []):
        if in_scope(entry.get('scope'), target):
            out += entry.get('allow', [])
    return uniq(out)


def automode_for(data, target):
    am = {}
    for key in AUTOMODE_KEYS:
        texts = [e['text'] for e in data.get('automode', {}).get(key, []) if in_scope(e.get('scope'), target)]
        am[key] = ['$defaults'] + uniq(texts)
    return am


def required_settings(data, target):
    out = {}
    for item in data.get('items', []):
        if in_scope(item.get('scope'), target):
            out.update(item.get('settings', {}))
    return out


def launch_env(data, target):
    out = {}
    for item in data.get('items', []):
        if in_scope(item.get('scope'), target):
            out.update(item.get('env', {}))
    return out


def guards_for(data, target):
    """Hook checks for one role: [(item, guard), ...]. Used by pay_guard.py."""
    out = []
    for item in data.get('items', []):
        if not in_scope(item.get('scope'), target):
            continue
        for g in item.get('guard', []):
            if 'roles' in g and target not in g['roles']:
                continue
            out.append((item, g))
    return out


def compute(data, target):
    if target == PROJECT:
        return {'permissions': {'deny': deny_for(data, target)}}
    return {'permissions': {'allow': allow_for(data, target), 'deny': deny_for(data, target)},
            'autoMode': automode_for(data, target), 'settings': required_settings(data, target)}


def settings_path(root, target):
    root = Path(root)
    if target == PROJECT:
        return root / '.claude' / 'settings.json'
    return root / '20_shared' / '10_agents' / 'claude-code' / 'launch' / 'settings' / (target + '.settings.json')


def setting_files(root, data):
    """(target, file) pairs to generate and compare. The project settings are opt-in: the shipped example
    is always kept in step, and the user's own copy too once it exists."""
    out = []
    for t in targets(data):
        paths = [settings_path(root, t)]
        if t == PROJECT:
            example = Path(root) / '.claude' / 'settings.example.json'
            if example.is_file():
                paths = [example] + [p for p in paths if p.is_file()]
        out += [(t, p) for p in paths]
    return out


def check_module():
    global _check_module
    if _check_module is None:
        spec = importlib.util.spec_from_file_location('check_for_denylist', find_root() / CHECK_TOOL)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = mod
        spec.loader.exec_module(mod)
        _check_module = mod
    return _check_module


def check_config(root):
    try:
        with open(Path(root) / CHECK_CONFIG, encoding='utf-8-sig') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def agent_layer_dir(root):
    return check_config(root).get('agent_layer_dir') or ''


def agent_layer_installed(root):
    return check_module().agent_layer_installed(SimpleNamespace(root=Path(root), cfg=check_config(root)))


def apply_to(settings, target, want):
    """Returns a new settings dict with the generated parts replaced; other keys stay."""
    out = json.loads(json.dumps(settings))
    perms = out.setdefault('permissions', {})
    perms['deny'] = want['permissions']['deny']
    if target != PROJECT:
        perms['allow'] = want['permissions']['allow']
        am = out.setdefault('autoMode', {})
        for key in AUTOMODE_KEYS:
            am[key] = want['autoMode'][key]
        for k, v in want['settings'].items():
            out[k] = v
    return out


def diff(settings, target, want):
    """Human-readable differences between a settings dict and the generated parts."""
    out = []
    perms = settings.get('permissions', {}) if isinstance(settings.get('permissions'), dict) else {}

    def cmp(label, have, need):
        have, need = list(have or []), list(need or [])
        miss = [x for x in need if x not in have]
        extra = [x for x in have if x not in need]
        if miss:
            out.append('%s 缺 %d 條：%s' % (label, len(miss), '；'.join(short(x) for x in miss[:5]) + (' …' if len(miss) > 5 else '')))
        if extra:
            out.append('%s 多 %d 條：%s' % (label, len(extra), '；'.join(short(x) for x in extra[:5]) + (' …' if len(extra) > 5 else '')))
        if not miss and not extra and have != need:
            out.append('%s 順序不同' % label)
    cmp('permissions.deny', perms.get('deny'), want['permissions']['deny'])
    if target == PROJECT:
        for k in PROJECT_FORBIDDEN:
            if k in settings:
                out.append('專案設定不該有 %s（只留保護型設定）' % k)
        for k in ('denyInsteadOfPrompting', 'ask', 'defaultMode'):
            if k in perms:
                out.append('專案設定不該有 permissions.%s' % k)
        return out
    cmp('permissions.allow', perms.get('allow'), want['permissions']['allow'])
    am = settings.get('autoMode', {}) if isinstance(settings.get('autoMode'), dict) else {}
    for key in AUTOMODE_KEYS:
        cmp('autoMode.' + key, am.get(key), want['autoMode'][key])
    for k, v in want['settings'].items():
        if settings.get(k) != v:
            out.append('%s 應為 %s' % (k, json.dumps(v)))
    if perms.get('denyInsteadOfPrompting') is not True:
        out.append('permissions.denyInsteadOfPrompting 應為 true')
    return out


def short(s, n=60):
    s = re.sub(r'\s+', ' ', str(s))
    return s if len(s) <= n else s[:n] + '…'


def read_settings(path):
    with open(path, encoding='utf-8-sig') as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError('不是 JSON 物件')
    return data


def write_settings(path, data):
    tmp = Path(str(path) + '.tmp')
    with open(tmp, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write('\n')
    tmp.replace(path)


def validate(data):
    """Structural problems in denylist.json: duplicate ids, bad regex, unknown scope words."""
    errs, seen = [], set()
    words = set(data.get('roles', [])) | {'all', 'roles', PROJECT}
    for item in data.get('items', []):
        iid = item.get('id')
        if not iid or iid in seen:
            errs.append('項目 id 缺或重複：%s' % iid)
        seen.add(iid)
        for w in item.get('scope', []) + item.get('deny_roles', []):
            if w not in words:
                errs.append('%s 的 scope 不明：%s' % (iid, w))
        for g in item.get('guard', []):
            if 'regex' in g:
                try:
                    re.compile(g['regex'])
                except re.error as e:
                    errs.append('%s 的 regex 壞了：%s' % (iid, e))
            elif g.get('kind') not in ('outside-root', 'paths', 'only-paths', 'card-scope', 'agent-types', 'agent-quota', 'schedule-script'):
                errs.append('%s 的 guard 種類不明：%s' % (iid, g.get('kind')))
    return errs + validate_exceptions(data)


def validate_exceptions(data):
    """project_exceptions structure, plus the build check that shared allow rules hold no project paths."""
    if 'project_exceptions' not in data:
        return []
    pe = data['project_exceptions']
    if not isinstance(pe, list):
        return ['project_exceptions 要是清單']
    errs, seen = [], set()
    for e in pe:
        if not isinstance(e, dict):
            errs.append('project_exceptions 的項目要是物件')
            continue
        eid = e.get('id')
        if not eid or eid in seen:
            errs.append('project_exceptions id 缺或重複：%s' % eid)
        seen.add(eid)
        p = e.get('path')
        if not isinstance(p, str) or not p or p.startswith('/') or re.match(r'^[A-Za-z]:', p) or '\\' in p \
                or '..' in p.split('/'):
            errs.append('%s 的 path 要相對根、用 /：%s' % (eid, p))
        if not SHA_RE.match(str(e.get('sha256', ''))):
            errs.append('%s 的 sha256 要 64 位小寫 hex' % eid)
        c = e.get('consent')
        if not isinstance(c, list) or not c or not all(isinstance(x, dict) and x.get('file') and x.get('quote') for x in c):
            errs.append('%s 的 consent 要至少 1 筆 {file, quote}' % eid)
        if not isinstance(e.get('hold'), bool):
            errs.append('%s 的 hold 要是 true 或 false' % eid)
    for entry in data.get('allow', []):
        for rule in entry.get('allow', []):
            if PROJECT_PATH_RE.search(rule):
                errs.append('allow %s 含專案或 scratch 卡號路徑：%s；專案例外放專案的 exceptions.json' % (entry.get('id'), short(rule)))
    for x in data.get('automode', {}).get('allow', []):
        if PROJECT_PATH_RE.search(x.get('text', '')):
            errs.append('automode.allow 含專案或 scratch 卡號路徑：%s；專案例外放專案的 exceptions.json' % short(x.get('text', '')))
    for item in data.get('items', []):
        for g in item.get('guard', []):
            if g.get('except_commands'):
                errs.append('%s 的 guard 有 except_commands；專案例外放專案的 exceptions.json' % item.get('id'))
    return errs


def file_sha256(path):
    """sha256 of the file with CRLF folded to LF, so a checkout that changes line endings keeps the pin."""
    return hashlib.sha256(Path(path).read_bytes().replace(b'\r\n', b'\n')).hexdigest()


def git_dirty(root, rels):
    """Paths among rels with uncommitted or untracked changes; None when git cannot tell (treated as dirty)."""
    try:
        r = subprocess.run(['git', '-C', str(root), 'status', '--porcelain', '--untracked-files=all', '--', *rels],
                           capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    return [ln[3:].strip().strip('"') for ln in r.stdout.decode('utf-8', 'replace').splitlines() if ln.strip()]


def read_exception_file(path):
    with open(path, encoding='utf-8-sig') as f:
        doc = json.load(f)
    items = doc.get('items') if isinstance(doc, dict) else None
    if not isinstance(items, list):
        raise ValueError('沒有 items 清單')
    for it in items:
        miss = [k for k in EXCEPTION_ITEM_KEYS if not (isinstance(it, dict) and it.get(k))]
        if miss:
            raise ValueError('項目 %s 缺欄：%s' % (it.get('id') if isinstance(it, dict) else it, '、'.join(miss)))
    return items


def exception_status(root, entry, dirty):
    """(in force, reason) for one project_exceptions entry. Any doubt = not in force."""
    if entry.get('hold') is not False:
        return False, 'hold'
    path = Path(root) / entry['path']
    if not path.is_file():
        return False, '例外檔不存在'
    if file_sha256(path) != entry['sha256']:
        return False, 'sha256 不符（現值 %s）' % file_sha256(path)
    for c in entry['consent']:
        try:
            text = (Path(root) / c['file']).read_text(encoding='utf-8-sig')
        except OSError:
            return False, 'consent 檔讀不到：%s' % c['file']
        if c['quote'] not in text:
            return False, 'consent 行找不到：%s' % c['file']
    if dirty is None:
        return False, 'git 狀態讀不到'
    mine = [x for x in dirty if x in PINNED or x == entry['path']]
    if mine:
        return False, '釘點或驗證檔有未提交改動：%s' % '、'.join(mine)
    try:
        read_exception_file(path)
    except (OSError, ValueError) as e:
        return False, '例外檔壞了：%s' % e
    return True, '生效'


def active_exceptions(root, data, role=None):
    """Exception items in force (for launch.py and pay_guard.py). Returns (items, warnings); fail-closed."""
    pe = data.get('project_exceptions') or []
    if not pe:
        return [], []
    if validate_exceptions(data):
        return [], ['project_exceptions 結構壞，全部不生效']
    dirty = git_dirty(root, list(PINNED) + [e['path'] for e in pe])
    items, warns = [], []
    for e in pe:
        ok, why = exception_status(root, e, dirty)
        if not ok:
            warns.append('%s（%s）不生效：%s' % (e['id'], e['path'], why))
            continue
        for it in read_exception_file(Path(root) / e['path']):
            if role and role not in it.get('roles', []):
                continue
            items.append(dict(it, exception_set=e['id'], file=e['path']))
    return items, warns


def exception_report(root, data, role=None, today=None):
    """Status lines for the exceptions subcommand and for check/build (WARN only; hold is a normal state)."""
    lines = []
    items, warns = active_exceptions(root, data, role)
    for w in warns:
        lines.append('[%s] WARN 專案例外 %s' % (TOOL, w))
    today = today or date.today().isoformat()
    for it in items:
        lines.append('[%s] OK 專案例外 %s/%s 生效（%s）' % (TOOL, it['exception_set'], it['id'], '、'.join(it.get('roles', []))))
        if str(it.get('review_after')) <= today:
            lines.append('[%s] WARN 專案例外 %s/%s 已到 review_after %s，請 lead 複查（不失效）' % (
                TOOL, it['exception_set'], it['id'], it['review_after']))
    return lines


def run(root, mode, apply=False):
    """mode: build or check. Returns (exit code, lines)."""
    lines = []
    try:
        data = load(root)
    except (OSError, ValueError) as e:
        return 1, ['[%s] FAIL 清單讀不到：%s' % (TOOL, e)]
    errs = validate(data)
    if errs:
        return 1, ['[%s] FAIL %s' % (TOOL, e) for e in errs]
    if mode == 'check' and not agent_layer_installed(root):
        return 0, ['[%s] SKIP 沒裝 Claude Code 層（%s），設定檔不比對；清單格式 OK（項目 %d）' % (
            TOOL, agent_layer_dir(root), len(data.get('items', [])))]
    plan, bad = [], 0
    for t, path in setting_files(root, data):
        try:
            cur = read_settings(path)
        except (OSError, ValueError) as e:
            lines.append('[%s] FAIL %s 設定檔讀不到：%s（%s）' % (TOOL, t, path, e))
            bad += 1
            continue
        want = compute(data, t)
        d = diff(cur, t, want)
        plan.append((t, path, cur, want, d))
    if bad:
        return 1, lines
    if 'project_exceptions' in data:
        for t, path, cur, want, d in plan:
            perms = cur.get('permissions') if isinstance(cur.get('permissions'), dict) else {}
            hits = [x for x in perms.get('allow') or [] if PROJECT_PATH_RE.search(str(x))]
            if hits:
                d.append('permissions.allow 含專案或 scratch 卡號路徑 %d 條：%s' % (len(hits), short(hits[0])))
        lines += exception_report(root, data)
    changed = [p for p in plan if p[4]]
    for t, path, cur, want, d in plan:
        for x in d:
            lines.append('[%s] %s %s：%s' % (TOOL, 'WARN' if mode == 'build' else 'FAIL', t, x))
    if mode == 'check':
        if changed:
            lines.append('[%s] FAIL %d 個設定檔與清單不一致；跑 build --apply' % (TOOL, len(changed)))
            return 1, lines
        lines.append('[%s] OK %d 個設定檔與清單一致（項目 %d）' % (TOOL, len(plan), len(data.get('items', []))))
        return 0, lines
    if not apply:
        lines.append('[%s] OK 乾跑：%d 個設定檔要改，未動；加 --apply 才寫入' % (TOOL, len(changed)))
        return 0, lines
    try:
        for t, path, cur, want, d in plan:
            new = apply_to(cur, t, want)
            if new != cur:
                write_settings(path, new)
                lines.append('[%s] OK 已寫 %s' % (TOOL, path))
    except OSError as e:
        lines.append('[%s] FAIL 寫檔失敗：%s' % (TOOL, e))
        return 2, lines
    left = []
    for t, path in setting_files(root, data):
        cur = read_settings(path)
        left += ['%s：%s' % (t, x) for x in diff(cur, t, compute(data, t))]
    for x in left:
        lines.append('[%s] WARN 產生器不管的鍵仍不符，手動改：%s' % (TOOL, x))
    lines.append('[%s] OK 已套用；permissions.deny 條數：%s' % (
        TOOL, '、'.join('%s %d' % (t, len(deny_for(data, t))) for t in targets(data))))
    # F016 (L####): files were written, so 1 (refused, nothing changed) does not apply; leftovers stay WARN
    return 0, lines


def main(argv=None):
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding='utf-8')
        except Exception:
            pass
    ap = argparse.ArgumentParser(prog=TOOL)
    ap.add_argument('--root')
    sub = ap.add_subparsers(dest='cmd', required=True)
    b = sub.add_parser('build')
    b.add_argument('--apply', action='store_true')
    sub.add_parser('check')
    s = sub.add_parser('show')
    s.add_argument('target')
    x = sub.add_parser('exceptions')
    x.add_argument('--role')
    a = ap.parse_args(argv)
    root = Path(a.root).resolve() if a.root else find_root()
    if not root:
        print('[%s] FAIL 找不到根（同時有 10_rulebook 與 20_shared 的夾）' % TOOL)
        return 1
    if a.root:
        print('[%s] OK 根：%s' % (TOOL, root))
    if a.cmd == 'exceptions':
        try:
            data = load(root)
        except (OSError, ValueError) as e:
            print('[%s] FAIL 清單讀不到：%s' % (TOOL, e))
            return 1
        errs = validate_exceptions(data)
        if errs:
            print('\n'.join('[%s] FAIL %s' % (TOOL, e) for e in errs))
            return 1
        lines = exception_report(root, data, a.role)
        print('\n'.join(lines) if lines else '[%s] SKIP 清單沒有 project_exceptions' % TOOL)
        return 0
    if a.cmd == 'show':
        try:
            data = load(root)
        except (OSError, ValueError) as e:
            print('[%s] FAIL 清單讀不到：%s' % (TOOL, e))
            return 1
        if a.target not in targets(data):
            print('[%s] FAIL 對象不明：%s（可用：%s）' % (TOOL, a.target, '、'.join(targets(data))))
            return 1
        out = compute(data, a.target)
        if a.target != PROJECT:
            out['env'] = launch_env(data, a.target)
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0
    code, lines = run(root, a.cmd, getattr(a, 'apply', False))
    print('\n'.join(lines))
    return code


if __name__ == '__main__':
    sys.exit(main())
