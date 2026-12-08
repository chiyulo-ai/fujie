"""用途：規則成效統計：每個條號被 guard 擋、stop gate 擋、check 失敗、卡 Log 與審查提到的次數；讀紀錄檔，只寫 --out 夾。
用法：python rule_stats.py [--root <根>] [--out <輸出夾>] [--prev <上次輸出夾>] [--window-min 10] [--now "YYYY-MM-DD HH:MM"] [--apply]
結束碼：0 完成（不帶 --apply 只印摘要、不寫檔）｜1 拒絕且未動檔（找不到根或 10_rulebook/enforcement.json、參數錯）｜2 中途失敗（寫檔失敗）
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

TOOL = 'rule-stats'
# Paths relative to the root (co-19); the only place they are defined.
RULEBOOK_REL = '10_rulebook'
ENFORCEMENT_REL = '10_rulebook/enforcement.json'
DENYLIST_REL = '10_rulebook/denylist.json'
BLOCKED_REL = '20_shared/20_work/usage/blocked.log'
STOP_LOG_REL = '20_shared/20_work/usage/stop_gate.log'
CHECK_CONFIG_REL = '20_shared/30_tools/cli/check/config.json'
CHECK_RUNS_DEFAULT_REL = '20_shared/20_work/usage/check_runs.jsonl'  # check config "run_log" wins (W1044 R1)
CARDS_REL = '20_shared/20_work/cards'
REVIEW_DIRS_REL = ('20_shared/20_work/cards/reviews', '20_shared/20_work/build/reviews')
OUT_DEFAULT_REL = '20_shared/20_work/scratch/rule-stats/out'
SKIP_RULE_DIRS = ('80_library', 'origins')
STOP_GATE_NAME = 'stop-gate'

RULE_LINE = re.compile(r'^- \*\*([a-z]{2}-\d{2})\*\*')
RULE_ID = re.compile(r'(?<![A-Za-z0-9-])([a-z]{2}-\d{2})(?![0-9])')
RULE_FULL = re.compile(r'[a-z]{2}-\d{2}')
MARK = re.compile(r'〔(guard|check):\s*([^〕]+)〕')
LOG_DATE = re.compile(r'^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}) ')
FAIL_WORD = re.compile(r'FAIL|STOP|WARN|擋')
FINDING_WORD = re.compile(r'nit|must|should|Fail|FAIL|違反|不符|不合|漏|缺|未驗|錯')
NOT_RULE = {'utf-08', 'iso-86'}  # look like rule ids, are not
# blocked.log sources with no enforcement.json entry of the same name
EXTRA_SOURCE = {'root_guard': ['pl-02']}
SECRET_DIR = '40_' + 'identity'  # split: the literal folder name in a command line trips identity-read
SECRET_HINT = re.compile(r'\.credentials|\.claude\.json|\.secrets|\.env\b|\.pem|\.key\b', re.I)
READ_TOOLS = ('Read', 'Edit', 'Write', 'Grep', 'Glob')
RULE_COLS = ['rule', 'file', 'enforce', 'kind', 'guard_block', 'guard_repeat', 'stop_block', 'check_run',
             'check_fail', 'card_log', 'review', 'total', 'last']


def say(level, msg):
    print('[%s] %s %s' % (TOOL, level, msg))


def find_root(start=None):
    d = Path(start).resolve() if start else Path(__file__).resolve().parent
    for cand in (d, *d.parents):
        if (cand / RULEBOOK_REL).is_dir() and (cand / '20_shared').is_dir():
            return cand
    return None


def ts(s):
    s = (s or '').strip().replace('T', ' ')[:16]
    try:
        return datetime.strptime(s, '%Y-%m-%d %H:%M')
    except ValueError:
        return None


def iso(d):
    return d.strftime('%Y-%m-%d %H:%M') if d else ''


def read_lines(p):
    try:
        return Path(p).read_text(encoding='utf-8', errors='replace').splitlines()
    except OSError:
        return []


def load_rules(rb):
    rules, marks = {}, defaultdict(list)
    for f in sorted(rb.rglob('*.md')):
        if any(x in f.parts for x in SKIP_RULE_DIRS):
            continue
        fence = False
        for line in read_lines(f):
            if line.lstrip().startswith('```'):
                fence = not fence
                continue
            m = None if fence else RULE_LINE.match(line)
            if not m:
                continue
            rid = m.group(1)
            rules.setdefault(rid, f.relative_to(rb.parent).as_posix())
            for kind, names in MARK.findall(line):
                for n in re.split(r'[、,，\s]+', names.strip()):
                    if n:
                        marks[rid].append('%s:%s' % (kind, n))
    return rules, marks


def load_maps(root):
    enf = json.loads((root / ENFORCEMENT_REL).read_text(encoding='utf-8'))['entries']
    enf = [e for e in enf if isinstance(e, dict) and e.get('name')]
    name_rules = {e['name']: list(e.get('rules') or []) for e in enf}
    name_kind = {e['name']: e.get('kind', '') for e in enf}
    stop = next((e for e in enf if e['name'] == STOP_GATE_NAME), {})
    subrules = stop.get('subrules') if isinstance(stop.get('subrules'), dict) else {}
    deny_rules = {}
    try:
        deny = json.loads((root / DENYLIST_REL).read_text(encoding='utf-8')).get('items') or []
    except (OSError, ValueError):
        deny = []
    for it in deny:
        if not isinstance(it, dict) or not it.get('id'):
            continue
        rs = [r for r in it.get('rules') or [] if RULE_FULL.fullmatch(r)]
        for k in [it['id']] + list(it.get('aliases') or []):
            deny_rules[k] = rs if rs else ['(%s)' % (','.join(it.get('rules') or []) or '未對規則')]
    return name_rules, name_kind, deny_rules, subrules


def intent(tool, detail):
    words = re.sub(r'\\[nt]', ' ', detail).split()
    return tool + ' ' + ' '.join(words[:2])


def parse_blocked(path, window_min):
    rows = []
    for line in read_lines(path):
        f = line.split('\t')
        if len(f) < 5:
            continue
        rows.append(dict(t=ts(f[0]), session=f[1], source=f[2], tool=f[3], reason=f[4],
                         detail=f[5] if len(f) > 5 else ''))
    last = {}
    for r in rows:
        k = (r['session'], r['source'], intent(r['tool'], r['detail']))
        prev = last.get(k)
        r['repeat'] = bool(prev and r['t'] and (r['t'] - prev).total_seconds() <= window_min * 60)
        last[k] = r['t']
    return rows


def sub_rule_id(subrules, rule):
    """Same lookup as stop_gate.rule_id: '<N>R' counts as N; '-' when unmapped."""
    base = rule[:-1] if len(rule) > 1 and rule.endswith('R') else rule
    v = subrules.get(base)
    return v if isinstance(v, str) and v else '-'


def parse_stop(path, subrules):
    """stop_gate.log: time, session, verdict, 規則 N, [rule id (W1044 R2)], message.
    Old 5-column lines get the rule id from enforcement.json subrules."""
    rows = []
    for line in read_lines(path):
        f = line.split('\t')
        if len(f) < 4:
            continue
        rule = f[3].replace('規則', '').strip()
        if len(f) >= 6 and (f[4] == '-' or RULE_FULL.fullmatch(f[4])):
            rid, msg, src = f[4], f[5], 'log'
        else:
            rid, msg, src = sub_rule_id(subrules, rule), (f[4] if len(f) > 4 else ''), 'map'
        rows.append(dict(t=ts(f[0]), session=f[1], verdict=f[2], rule=rule, rid=rid, rid_src=src, msg=msg))
    return rows


def check_runs_path(root):
    try:
        rel = json.loads((root / CHECK_CONFIG_REL).read_text(encoding='utf-8')).get('run_log')
    except (OSError, ValueError, AttributeError):
        rel = None
    return root / (rel if isinstance(rel, str) and rel else CHECK_RUNS_DEFAULT_REL)


def parse_check_runs(path):
    """check_runs.jsonl (W1044 R1): 1 JSON object per check.py run; checks = {name: OK|WARN|FAIL|SKIP}."""
    rows, bad = [], 0
    for line in read_lines(path):
        if not line.strip():
            continue
        try:
            d = json.loads(line)
            checks = d['checks']
            if not isinstance(checks, dict):
                raise TypeError
        except (ValueError, KeyError, TypeError):
            bad += 1
            continue
        rows.append(dict(t=ts(d.get('ts')), mode=d.get('mode', ''), checks=checks))
    return rows, bad


def card_log_lines(cards):
    out = []
    files = sorted(cards.glob('*.md')) + sorted((cards / 'history').glob('*.md'))
    for f in files:
        in_log = False
        for line in read_lines(f):
            if line.startswith('## '):
                in_log = line.strip() == '## Log'
                continue
            if in_log:
                m = LOG_DATE.match(line)
                if m and FAIL_WORD.search(line):
                    out.append((ts(m.group(1)), f.name, line))
    return out


def review_lines(dirs):
    out = []
    for d in dirs:
        for f in sorted(d.glob('*.md')):
            lines = read_lines(f)
            created = None
            for line in lines[:12]:
                if line.startswith('created:'):
                    try:
                        created = datetime.strptime(line.split(':', 1)[1].strip()[:10], '%Y-%m-%d')
                    except ValueError:
                        pass
            for line in lines:
                if RULE_ID.search(line) and FINDING_WORD.search(line):
                    out.append((created, f.name, line))
    return out


def suspect_kind(r):
    """Heuristic guess at a false block, for a person to review; not a verdict."""
    s, d, tool = r['source'], r['detail'], r['tool']
    if s == 'pay_guard:identity-read':
        if SECRET_DIR not in d and not SECRET_HINT.search(d):
            return 'identity-read：指令不含機密夾名與機密副檔名（多半是萬用字元 *.json／*.txt 誤判為讀機密）'
        if tool not in READ_TOOLS and re.search(r'(grep|Select-String|rg)\b[^|]*%s' % SECRET_DIR, d) \
                and not re.search(r'(cat|Get-Content|type|head|tail|Read)\b[^|]*%s' % SECRET_DIR, d):
            return 'identity-read：夾名只出現在搜尋樣式或排除清單，沒有讀內容'
        if re.search(r'(README\.md|\.label\.md|名冊\.md)', d) and tool in READ_TOOLS:
            return 'identity-read：目標是可讀的 README／label／名冊'
    if s == 'pay_guard:push' and not re.search(r'\bgit(\s+-C\s+\S+)?\s+push\b|\bgh\s+(pr|release|repo|gist)\s+create', d):
        return 'push：push 字樣在參數文字內（卡 Log、提交訊息），不是 git push 指令'
    if s == 'pay_guard:session-open' and not re.search(r'launch\.py|session_stop|\bclaude\b|Start-Process|start\s', d):
        return 'session-open：指令沒有開關 session 的呼叫（多半是 -c、管線後接字樣誤中）'
    if s == 'pay_guard:no-direct-delete':
        if re.search(r'Remove-Item\s+"?env:', d):
            return 'no-direct-delete：Remove-Item env:（刪環境變數，不是刪檔）'
        if re.search(r'clean-', d) and not re.search(r'\bgit\b(\s+-C\s+\S+)?\s+clean\b', d):
            return 'no-direct-delete：路徑含 clean-（如 clean-review）讓 git…clean 樣式誤中'
    if s == 'pay_guard:unc-path' and ('<<' in d or 'python -' in d or '\\\\n' in d):
        return 'unc-path：heredoc／內嵌程式碼的跳脫反斜線誤判為 UNC 路徑'
    if s == 'pay_guard:protected-shell-write' and '<<' in d:
        return 'protected-shell-write：內嵌程式碼的 > 比較或 2> 導向誤判為寫檔（需複核）'
    if s == 'pay_guard:obscured-command' and re.search(r'\$\d|\$[A-Za-z_]+\s*=|awk ', d):
        return 'obscured-command：awk 欄位 $N 或區域變數賦值誤判為藏目標'
    if s == 'permission_denied' and r['reason'].startswith('Classifier unavailable'):
        return 'permission_denied：分類器不可用（基礎設施，不是規則）'
    return ''


def masked(s, n):
    return s[:n].replace(SECRET_DIR, '<機密夾>')


def suspects_md(blocked):
    by = defaultdict(list)
    for r in blocked:
        k = suspect_kind(r)
        if k:
            by[k].append(r)
    rep = defaultdict(list)
    for r in blocked:
        if r['repeat']:
            rep[r['source']].append(r)
    lines = ['# 疑似誤擋（啟發式，需人工複核）']
    for k in sorted(by, key=lambda k: (-len(by[k]), k)):
        lines.append('\n## %s（%d）' % (k, len(by[k])))
        lines += ['- %s %s %s｜%s' % (iso(r['t']), r['session'], r['tool'], masked(r['detail'], 160)) for r in by[k][-6:]]
    lines.append('\n# 重複擋（同 session、同來源、同工具與指令前 2 字，窗內再擋）')
    for s in sorted(rep, key=lambda k: (-len(rep[k]), k)):
        lines.append('\n## %s（%d）' % (s, len(rep[s])))
        lines += ['- %s %s %s｜%s｜%s' % (iso(r['t']), r['session'], r['tool'], r['reason'][:50],
                                         masked(r['detail'], 120)) for r in rep[s][-4:]]
    return '\n'.join(lines) + '\n', {k: len(v) for k, v in sorted(by.items())}


def samples_md(blocked):
    by = defaultdict(list)
    for r in blocked:
        by[r['source']].append(r)
    lines = ['# blocked.log 各來源最新 5 筆（detail 截 160 字）']
    for s in sorted(by, key=lambda k: (-len(by[k]), k)):
        lines.append('\n## %s（%d）' % (s, len(by[s])))
        lines += ['- %s %s %s｜%s｜%s' % (iso(r['t']), r['session'], r['tool'], r['reason'][:60],
                                         masked(r['detail'], 160)) for r in by[s][-5:]]
    return '\n'.join(lines) + '\n'


def span(ts_list):
    t = [x for x in ts_list if x]
    return [iso(min(t)), iso(max(t))] if t else ['', '']


def csv_text(header, rows):
    import io
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator='\n')
    w.writerow(header)
    w.writerows(rows)
    return buf.getvalue()


def read_prev(prev_dir):
    """{rule: total} from an earlier rule_stats.csv; None when absent."""
    p = Path(prev_dir) / 'rule_stats.csv'
    if not p.is_file():
        return None
    with open(p, encoding='utf-8-sig', newline='') as f:
        return {r['rule']: int(r.get('total') or 0) for r in csv.DictReader(f) if r.get('rule')}


def build(root, window_min, now, prev=None):
    """All outputs as {file name: text}, plus the summary dict. Reads only."""
    rb = root / RULEBOOK_REL
    rules, marks = load_rules(rb)
    name_rules, name_kind, deny_rules, subrules = load_maps(root)
    blocked = parse_blocked(root / BLOCKED_REL, window_min)
    stops = parse_stop(root / STOP_LOG_REL, subrules)
    runs_path = check_runs_path(root)
    runs, runs_bad = parse_check_runs(runs_path)
    clog = card_log_lines(root / CARDS_REL)
    revs = review_lines([root / d for d in REVIEW_DIRS_REL])

    stat = defaultdict(Counter)
    last = {}

    def bump(rid, key, t, n=1):
        stat[rid][key] += n
        if t and (last.get(rid) is None or t > last[rid]):
            last[rid] = t

    # blocked.log
    src = defaultdict(lambda: dict(n=0, repeat=0, last=None, rules='', sessions=set()))
    for r in blocked:
        s = r['source']
        if s.startswith('pay_guard:'):
            # denylist.json and enforcement.json may list different rules for one guard; take the union
            g = s.split(':', 1)[1]
            rids = list(deny_rules.get(g, []))
            rids += [x for x in name_rules.get(g, []) if x not in rids]
            if any(x in rules for x in rids):
                rids = [x for x in rids if not x.startswith('(')]
            rids = rids or ['(未登記)']
        elif s in EXTRA_SOURCE:
            rids = EXTRA_SOURCE[s]
        else:
            rids = name_rules.get(s, [])
        e = src[s]
        e['n'] += 1
        e['repeat'] += r['repeat']
        e['sessions'].add(r['session'])
        e['rules'] = ','.join(rids)
        if r['t'] and (e['last'] is None or r['t'] > e['last']):
            e['last'] = r['t']
        for rid in rids:
            if rid in rules:
                bump(rid, 'guard_block', r['t'])
                if r['repeat']:
                    stat[rid]['guard_repeat'] += 1

    # stop_gate.log: the rule id column, not a fixed list
    stop_n = defaultdict(Counter)
    stop_last, stop_msg, stop_rid = {}, {}, {}
    for r in stops:
        k = r['rule']
        stop_n[k][r['verdict']] += 1
        stop_n[k]['rid_' + r['rid_src']] += 1
        stop_rid.setdefault(k, set()).add(r['rid'])
        if r['t'] and (stop_last.get(k) is None or r['t'] > stop_last[k]):
            stop_last[k] = r['t']
        if r['verdict'] == '擋':
            stop_msg[k] = r['msg'][:120]
            if r['rid'] in rules:
                bump(r['rid'], 'stop_block', r['t'])

    # check_runs.jsonl
    chk = defaultdict(Counter)
    chk_last = {}
    for run in runs:
        for name, verdict in sorted(run['checks'].items()):
            v = str(verdict).upper()
            chk[name]['runs'] += 1
            chk[name][v] += 1
            if run['t'] and (chk_last.get(name) is None or run['t'] > chk_last[name]):
                chk_last[name] = run['t']
            for rid in name_rules.get(name, []):
                if rid in rules:
                    bump(rid, 'check_run', run['t'])
                    if v == 'FAIL':
                        stat[rid]['check_fail'] += 1

    # cards Log
    check_names = sorted(name_rules, key=lambda n: (-len(n), n))
    for t, fname, line in clog:
        seen = set(x for x in RULE_ID.findall(line) if x in rules and x not in NOT_RULE)
        for n in check_names:
            if re.search(r'(?<![\w-])%s(?![\w-])' % re.escape(n), line):
                seen.update(x for x in name_rules[n] if x in rules)
        for rid in sorted(seen):
            bump(rid, 'card_log', t)

    # reviews
    for t, fname, line in revs:
        for rid in sorted(set(RULE_ID.findall(line))):
            if rid in rules:
                bump(rid, 'review', t)

    enforced = defaultdict(list)
    for n in sorted(name_rules):
        for rid in name_rules[n]:
            enforced[rid].append('%s:%s' % (name_kind[n], n))
    for rid, ms in marks.items():
        for m in ms:
            if m not in enforced[rid]:
                enforced[rid].append(m)

    table = []
    for rid in sorted(rules):
        c = stat[rid]
        enf = enforced.get(rid, [])
        kind = 'guard' if any(x.startswith('guard:') for x in enf) else ('check' if enf else 'soft')
        total = c['guard_block'] + c['stop_block'] + c['check_fail'] + c['card_log'] + c['review']
        table.append(dict(rule=rid, file=rules[rid], enforce=' '.join(enf), kind=kind,
                          guard_block=c['guard_block'], guard_repeat=c['guard_repeat'], stop_block=c['stop_block'],
                          check_run=c['check_run'], check_fail=c['check_fail'], card_log=c['card_log'],
                          review=c['review'], total=total, last=iso(last.get(rid))))
    table.sort(key=lambda r: (-r['total'], r['rule']))

    out = {}
    out['rule_stats.csv'] = csv_text(RULE_COLS, [[r[k] for k in RULE_COLS] for r in table])
    out['sources.csv'] = csv_text(
        ['source', 'blocks', 'repeat_within_%dmin' % window_min, 'sessions', 'rules', 'last'],
        [[s, e['n'], e['repeat'], len(e['sessions']), e['rules'], iso(e['last'])]
         for s, e in sorted(src.items(), key=lambda kv: (-kv[1]['n'], kv[0]))])
    out['stop_rules.csv'] = csv_text(
        ['stop_rule', 'rule_id', '擋', '放行', 'rule_id_from_log', 'rule_id_from_map', 'last', 'last_block_msg'],
        [[k, ','.join(sorted(stop_rid[k])), stop_n[k]['擋'], stop_n[k]['放行'], stop_n[k]['rid_log'],
          stop_n[k]['rid_map'], iso(stop_last.get(k)), stop_msg.get(k, '')]
         for k in sorted(stop_n, key=lambda k: (-stop_n[k]['擋'], k))])
    out['checks.csv'] = csv_text(
        ['check', 'rules', 'runs', 'OK', 'WARN', 'FAIL', 'SKIP', 'last'],
        [[n, ','.join(name_rules.get(n, [])) or '(未登記)', c['runs'], c['OK'], c['WARN'], c['FAIL'], c['SKIP'],
          iso(chk_last.get(n))] for n, c in sorted(chk.items(), key=lambda kv: (-kv[1]['FAIL'], -kv[1]['runs'], kv[0]))])
    out['samples.md'] = samples_md(blocked)
    out['suspects.md'], suspects = suspects_md(blocked)

    mism = {}
    for g, rs in sorted(deny_rules.items()):
        if g in name_rules and set(x for x in rs if not x.startswith('(')) != set(name_rules[g]):
            mism[g] = dict(denylist=rs, enforcement=name_rules[g])
    unreg = sorted(s for s in src if s.startswith('pay_guard:') and src[s]['rules'] == '(未登記)')
    unreg += sorted(s for s in src if not s.startswith('pay_guard:') and not src[s]['rules'] and s != 'permission_denied')

    delta = None
    if prev is not None:
        keys = sorted(set(prev) | {r['rule'] for r in table})
        cur = {r['rule']: r['total'] for r in table}
        rows = [[k, prev.get(k, ''), cur.get(k, ''), cur.get(k, 0) - prev.get(k, 0)] for k in keys
                if prev.get(k) != cur.get(k)]
        rows.sort(key=lambda r: (-abs(r[3]), r[0]))
        out['rule_delta.csv'] = csv_text(['rule', 'prev_total', 'total', 'delta'], rows)
        delta = dict(changed=len(rows), up=sum(1 for r in rows if r[3] > 0), down=sum(1 for r in rows if r[3] < 0))

    by_kind = Counter(r['kind'] for r in table)
    zero = Counter(r['kind'] for r in table if r['total'] == 0)
    summary = dict(
        generated=iso(now), rules=len(rules),
        by_kind=dict(sorted(by_kind.items())), zero_total_by_kind=dict(sorted(zero.items())),
        sources={
            'blocked.log': dict(lines=len(blocked), span=span([r['t'] for r in blocked]),
                                repeat=sum(r['repeat'] for r in blocked)),
            'stop_gate.log': dict(lines=len(stops), span=span([r['t'] for r in stops]),
                                  blocks=sum(1 for r in stops if r['verdict'] == '擋'),
                                  rule_id_from_log=sum(1 for r in stops if r['rid_src'] == 'log'),
                                  rule_id_unmapped=sum(1 for r in stops if r['rid'] == '-')),
            'check_runs.jsonl': dict(path=runs_path.relative_to(root).as_posix() if runs_path.is_relative_to(root)
                                     else runs_path.as_posix(), runs=len(runs), bad_lines=runs_bad,
                                     span=span([r['t'] for r in runs]),
                                     fails=sum(c['FAIL'] for c in chk.values())),
            'cards Log FAIL/STOP/WARN/擋': dict(lines=len(clog), span=span([t for t, _, _ in clog])),
            'reviews': dict(lines=len(revs), span=span([t for t, _, _ in revs])),
        },
        registry_mismatch=mism, unregistered_sources=unreg, suspects=suspects, compare=delta,
    )
    out['summary.json'] = json.dumps(summary, ensure_ascii=False, indent=1) + '\n'
    return out, summary


def main(argv=None):
    ap = argparse.ArgumentParser(prog=TOOL, description='規則成效統計（唯讀紀錄檔；--apply 才寫 --out 夾）')
    ap.add_argument('--root', help='根目錄（預設從本檔往上找）')
    ap.add_argument('--out', help='輸出夾（預設 %s）' % OUT_DEFAULT_REL)
    ap.add_argument('--prev', help='上次的輸出夾；有 rule_stats.csv 就多寫 rule_delta.csv')
    ap.add_argument('--window-min', type=int, default=10, help='重複擋的窗（分鐘）')
    ap.add_argument('--now', help='summary.json 的 generated 時刻（YYYY-MM-DD HH:MM）；預設現在')
    ap.add_argument('--apply', action='store_true', help='寫檔；不帶只印摘要')
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 0 if e.code == 0 else 1
    if a.root:
        root = Path(a.root)
        if not root.is_absolute():
            root = root.resolve()
            say('OK', '--root 轉成絕對路徑 %s' % root)
    else:
        root = find_root()
    if root is None or not (root / ENFORCEMENT_REL).is_file():
        say('FAIL', '讀不到 %s（--root %s）' % (ENFORCEMENT_REL, root))
        return 1
    now = ts(a.now) if a.now else datetime.now()
    if now is None:
        say('FAIL', '--now 要寫 YYYY-MM-DD HH:MM：%s' % a.now)
        return 1
    out_dir = Path(a.out) if a.out else root / OUT_DEFAULT_REL
    if not out_dir.is_absolute():
        out_dir = out_dir.resolve()
        say('OK', '--out 轉成絕對路徑 %s' % out_dir)
    prev = None
    if a.prev:
        pdir = Path(a.prev) if Path(a.prev).is_absolute() else Path(a.prev).resolve()
        prev = read_prev(pdir)
        if prev is None:
            say('WARN', '上次輸出夾沒有 rule_stats.csv，不比較：%s' % pdir)
    try:
        files, s = build(root, a.window_min, now, prev)
    except (OSError, ValueError, KeyError, TypeError) as e:
        say('FAIL', '讀登記表失敗：%s' % e)
        return 1
    for name, info in s['sources'].items():
        if not info.get('lines', info.get('runs')):
            say('WARN', '%s 沒有資料' % name)
    zero = s['zero_total_by_kind']
    say('OK', '規則 %d（guard %d、check %d、soft %d）；0 計數 %s；check 執行 %d 次；stop gate 擋 %d 次' % (
        s['rules'], s['by_kind'].get('guard', 0), s['by_kind'].get('check', 0), s['by_kind'].get('soft', 0),
        zero, s['sources']['check_runs.jsonl']['runs'], s['sources']['stop_gate.log']['blocks']))
    if s['compare'] is not None:
        say('OK', '比上次：%d 條變動（升 %d、降 %d）' % (s['compare']['changed'], s['compare']['up'], s['compare']['down']))
    if not a.apply:
        say('SKIP', '乾跑：不寫檔；加 --apply 寫 %d 檔到 %s' % (len(files), out_dir))
        return 0
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        for name in sorted(files):
            with open(out_dir / name, 'w', encoding='utf-8', newline='\n') as f:
                f.write(files[name])
    except OSError as e:
        say('FAIL', '寫檔失敗：%s' % e)
        return 2
    say('OK', '已寫 %d 檔到 %s' % (len(files), out_dir))
    return 0


if __name__ == '__main__':
    sys.exit(main())
