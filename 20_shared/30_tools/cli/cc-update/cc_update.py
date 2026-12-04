# Purpose: track official Claude updates (Claude Code, API, models); fetch the sources in sources.json, diff against the last snapshot, write only the differences.
# Usage: python cc_update.py [--apply] [--force] [--due] [--sources FILE] [--data-dir DIR] [--kb-index FILE] [--log-dir DIR] [--input-dir DIR]
#        dry run by default (fetches and prints the diff, writes nothing); --apply writes snapshots, the daily diff file and latest.md; --due only reports whether today's run is done.
# Exit codes: 0 done, skipped (already fetched today), or --due and today's run is done | 1 refused with nothing written, or --due and today's run is missing | 2 failed midway (network, parse, write)
import argparse
import difflib
import hashlib
import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

TOOL = 'cc-update'
HERE = Path(__file__).resolve().parent


def find_root(start):
    for p in [start, *start.parents]:
        if (p / '10_rulebook').is_dir() and (p / '20_shared').is_dir():
            return p
    return None


ROOT = find_root(HERE)
# Path constants, relative to the repo root (co-07, co-19); the source list sits next to this file.
DATA_DIR_REL = '20_shared/20_work/usage/cc-update'
KB_INDEX_REL = '10_rulebook/80_library/notes/claude-kb/index.md'
LOG_DIR_REL = '20_shared/20_work/usage/logs/cc-update'
SOURCES_FILE = HERE / 'sources.json'
KINDS = ('changelog', 'index', 'page')

PAUSE_S = 2
TIMEOUT_S = 30
USER_AGENT = 'cc-update/1.0 (python-urllib)'
PAGE_DIFF_MAX = 200      # diff lines kept per page in the report
WORKFLOW_MAX = 60        # keyword hits kept in the workflow section

REMIND_FROM_HOUR = 5    # card L####: the on-duty lead runs this from 05:00; the reminder lasts until today's run is in
REMIND_TEXT = 'cc-update 今天未跑：照 skill whats-new 跑'

VERSION_RE = re.compile(r'^(?:\*\*|#{1,3} )v?(\d+\.\d+\.\d+)\**\s*$')
LINK_RE = re.compile(r'^- \[(.+?)\]\((\S+?)\)(?::\s*|\s+-\s+)?(.*)$')


def say(level, msg):
    print(f'[{TOOL}] {level} {msg}')


def load_sources(path):
    """Return (sources, keywords); raise ValueError on a bad file."""
    cfg = json.loads(Path(path).read_text(encoding='utf-8'))
    sources = cfg.get('sources')
    if not isinstance(sources, list) or not sources:
        raise ValueError('sources 是空的')
    names = set()
    for s in sources:
        if not (isinstance(s, dict) and s.get('name') and s.get('url') and s.get('kind') in KINDS):
            raise ValueError(f'來源格式不對：{s}')
        if s['name'] in names or '/' in s['name'] or '\\' in s['name']:
            raise ValueError(f'name 重複或含路徑：{s["name"]}')
        names.add(s['name'])
    kws = [k.lower() for k in cfg.get('workflow_keywords', []) if isinstance(k, str) and k]
    return sources, kws


def parse_changelog(text):
    """Return {version: block text} in file order (newest first in the official file)."""
    blocks, cur, lines = {}, None, []
    for line in text.splitlines():
        m = VERSION_RE.match(line.strip())
        if m:
            if cur:
                blocks[cur] = '\n'.join(lines).strip()
            cur, lines = m.group(1), []
        elif cur:
            lines.append(line)
    if cur:
        blocks[cur] = '\n'.join(lines).strip()
    return blocks


def parse_index(text):
    """Return {url: (title, description)} for each '- [title](url)...' line."""
    out = {}
    for line in text.splitlines():
        m = LINK_RE.match(line.strip())
        if m:
            out[m.group(2)] = (m.group(1), m.group(3).strip())
    return out


def parse_kb_index(text):
    """Map page URL (without .md) -> status column of the claude-kb index ('摘→cc-more.md', '未讀…')."""
    out, base, prefix = {}, None, ''
    for line in text.splitlines():
        m = re.search(r'基底 (https?://\S+?/)）', line)
        if m:
            base, prefix = m.group(1), ''
            continue
        m = re.search(r'基底同上，路徑前綴 (\S+?/)）', line)
        if m:
            prefix = m.group(1)
            continue
        if line.startswith('### '):
            prefix = ''
            continue
        if not (base and line.startswith('- ') and '｜' in line):
            continue
        cols = line[2:].split('｜')
        if len(cols) < 3:
            continue
        status = cols[-1].strip()
        paths = cols[0].split('、') if prefix and '、' in cols[0] else [cols[1]]
        for p in paths:
            out[base + prefix + p.strip()] = status
    return out


def kb_target(url, kb):
    status = kb.get(re.sub(r'\.md$', '', url))
    if status is None:
        return 'index.md 未列'
    m = re.search(r'摘→(\S+?\.md)', status)
    return m.group(1) if m else f'index.md：{status}'


def valid(kind, text):
    if kind == 'changelog':
        return bool(parse_changelog(text))
    if kind == 'index':
        return bool(parse_index(text))
    return bool(text.strip())


def fetch(url):
    req = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
    with urllib.request.urlopen(req, timeout=TIMEOUT_S) as r:
        return r.read().decode('utf-8')


def sha(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def report_source(src, old, new, kb):
    """Return (lines, difference count, added text lines for the keyword scan)."""
    kind, out, added_text = src['kind'], [], []
    if old is None:
        if kind == 'changelog':
            vers = list(parse_changelog(new))
            out.append(f'- 首次建基準：{len(vers)} 版，最新 {vers[0]}')
        elif kind == 'index':
            out.append(f'- 首次建基準：{len(parse_index(new))} 頁')
        else:
            out.append(f'- 首次建基準：{len(new.splitlines())} 行')
        return out, 0, added_text
    if old == new:
        return ['- 無變動'], 0, added_text
    if kind == 'changelog':
        o, n = parse_changelog(old), parse_changelog(new)
        added = [v for v in n if v not in o]
        changed = [v for v in n if v in o and o[v] != n[v]]
        removed = [v for v in o if v not in n]
        for v in added:
            out += [f'#### 新版 {v}', '', n[v], '']
            added_text += [f'{v}｜{x.strip()}' for x in n[v].splitlines() if x.strip()]
        for v in changed:
            out += [f'#### 內容有改 {v}', '', n[v], '']
            old_lines = set(o[v].splitlines())
            added_text += [f'{v}｜{x.strip()}' for x in n[v].splitlines() if x.strip() and x not in old_lines]
        if removed:
            out.append('- 移除的版本：' + '、'.join(removed))
        count = len(added) + len(changed) + len(removed)
        if not count:
            out.append('- 版本內容沒變，版本區塊外的文字有改')
            count = 1
        return out, count, added_text
    if kind == 'index':
        o, n = parse_index(old), parse_index(new)
        added = [u for u in n if u not in o]
        removed = [u for u in o if u not in n]
        changed = [u for u in n if u in o and o[u] != n[u]]
        for u in added:
            out.append(f'- 新增｜{n[u][0]}｜{u}｜{n[u][1]}｜影響：{kb_target(u, kb)}')
        for u in changed:
            out.append(f'- 改描述｜{n[u][0]}｜{u}｜{n[u][1]}｜影響：{kb_target(u, kb)}')
        for u in removed:
            out.append(f'- 移除｜{o[u][0]}｜{u}｜影響：{kb_target(u, kb)}')
        added_text += [f'{n[u][0]}｜{n[u][1]}' for u in added + changed]
        count = len(added) + len(removed) + len(changed)
        if not count:
            out.append('- 頁面清單沒變，標題列外的文字有改')
            count = 1
        return out, count, added_text
    diff = [d for d in difflib.unified_diff(old.splitlines(), new.splitlines(), lineterm='', n=0)
            if not d.startswith(('---', '+++', '@@'))]
    out.append(f'- 影響：{kb_target(src["url"], kb)}；+{sum(d.startswith("+") for d in diff)} 行、'
               f'-{sum(d.startswith("-") for d in diff)} 行')
    shown = diff[:PAGE_DIFF_MAX]
    out += ['', '```diff', *shown, '```']
    if len(diff) > PAGE_DIFF_MAX:
        out.append(f'- 另有 {len(diff) - PAGE_DIFF_MAX} 行未列，見快照')
    added_text += [f'{src["name"]}｜{d[1:].strip()}' for d in diff if d.startswith('+') and d[1:].strip()]
    return out, max(1, len(diff)), added_text


def build_report(stamp, sources, olds, news, kb, keywords):
    """Return (markdown text, number of differences)."""
    body, total, added_text = [], 0, []
    for src in sources:
        name = src['name']
        lines, count, text = report_source(src, olds.get(name), news[name], kb)
        body += [f'### {name}（{src["url"]}）', *lines, '']
        total += count
        added_text += text
    hits = [t for t in added_text if any(k in t.lower() for k in keywords)]
    wf = ['### 影響使用者工作流（關鍵字初篩，lead 判斷後告知使用者）']
    if not hits:
        wf.append('- 無命中')
    else:
        wf += [f'- {h}' for h in hits[:WORKFLOW_MAX]]
        if len(hits) > WORKFLOW_MAX:
            wf.append(f'- 另有 {len(hits) - WORKFLOW_MAX} 筆命中未列，見下方各來源')
    return '\n'.join([f'## {stamp}', '', *wf, '', *body]), total


def write_text(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)


def log(log_dir, now, msg):
    log_dir.mkdir(parents=True, exist_ok=True)
    with open(log_dir / f'{now:%Y%m%d}.log', 'a', encoding='utf-8', newline='\n') as f:
        f.write(f'{now:%Y-%m-%d %H:%M:%S}\t{msg}\n')


def resolve(arg, default):
    if arg is None:
        return default
    p = Path(arg)
    if not p.is_absolute():
        p = (Path.cwd() / p).resolve()
        say('OK', f'相對路徑轉為 {p}')
    return p


def read_state(data_dir):
    """state.json as a dict ({} when absent); raises OSError or ValueError when unreadable."""
    p = Path(data_dir) / 'state.json'
    state = json.loads(p.read_text(encoding='utf-8')) if p.exists() else {}
    if not isinstance(state, dict):
        raise ValueError(f'{p} 不是物件')
    return state


def ran_today(state, now):
    return state.get('fetched') == f'{now:%Y-%m-%d}'


def remind_text(data_dir, now):
    """One reminder line for the lead's per-turn hook, or '' (before REMIND_FROM_HOUR, or today's run is in).
    No network; an unreadable state.json counts as not run."""
    if now.hour < REMIND_FROM_HOUR:
        return ''
    try:
        return '' if ran_today(read_state(data_dir), now) else REMIND_TEXT
    except (OSError, ValueError):
        return REMIND_TEXT


def main():
    ap = argparse.ArgumentParser(description='Claude 官方更新追蹤：抓 sources.json 列的來源，只輸出差異')
    ap.add_argument('--apply', action='store_true', help='寫入快照、當日差異檔、latest.md')
    ap.add_argument('--force', action='store_true', help='今天已抓過也重抓')
    ap.add_argument('--due', action='store_true', help='只查今天跑過沒；沒跑回 1')
    ap.add_argument('--sources', help='來源清單，預設本工具夾的 sources.json')
    ap.add_argument('--data-dir', help=f'資料夾，預設 {DATA_DIR_REL}')
    ap.add_argument('--kb-index', help=f'知識庫索引，預設 {KB_INDEX_REL}')
    ap.add_argument('--log-dir', help=f'log 夾，預設 {LOG_DIR_REL}')
    ap.add_argument('--input-dir', help='不連網，改讀此夾內與快照同名的檔（測試、手動下載用）')
    a = ap.parse_args()

    root_paths = (ROOT / DATA_DIR_REL, ROOT / KB_INDEX_REL, ROOT / LOG_DIR_REL) if ROOT else (None,) * 3
    data = resolve(a.data_dir, root_paths[0])
    kb_path = resolve(a.kb_index, root_paths[1])
    log_dir = resolve(a.log_dir, root_paths[2])
    if data is None or kb_path is None or log_dir is None:
        say('FAIL', '找不到 repo 根目錄；請用 --data-dir、--kb-index、--log-dir 指定')
        return 1
    now = datetime.now()
    today = f'{now:%Y-%m-%d}'
    diff_path = data / 'diffs' / f'{now:%Y%m%d}.md'
    state_path = data / 'state.json'
    try:
        state = read_state(data)
    except (OSError, ValueError) as e:
        say('FAIL', f'讀不了 {state_path}：{e}')
        return 1
    if a.due:
        if ran_today(state, now):
            say('OK', f'今天已跑（{state.get("at")}），差異 {state.get("diff_count")} 項；見 {diff_path}')
            return 0
        say('WARN', f'今天未跑（上次 {state.get("at", "無")}）；請跑 python 20_shared/30_tools/cli/cc-update/cc_update.py --apply')
        return 1
    if ran_today(state, now) and not a.force:
        say('SKIP', f'今天（{today}）已抓過；差異見 {diff_path}；要重抓加 --force')
        return 0
    try:
        sources, keywords = load_sources(resolve(a.sources, SOURCES_FILE))
    except (OSError, ValueError) as e:
        say('FAIL', f'來源清單讀不了：{e}')
        return 1

    news = {}
    for i, src in enumerate(sources):
        name, url = src['name'], src['url']
        if a.input_dir:
            p = Path(a.input_dir) / name
            try:
                news[name] = p.read_text(encoding='utf-8')
            except OSError as e:
                say('FAIL', f'讀不了 {p}：{e}')
                return 2
            continue
        if i:
            time.sleep(PAUSE_S)
        try:
            news[name] = fetch(url)
        except (urllib.error.URLError, OSError, UnicodeDecodeError) as e:
            reason = getattr(e, 'reason', e)
            say('FAIL', f'連不上 {url}：{reason}；檢查網路後重跑，沒寫任何檔')
            return 2
        say('OK', f'已抓 {url}（{len(news[name])} 字）')

    for src in sources:
        if not valid(src['kind'], news[src['name']]):
            say('FAIL', f'{src["url"]} 格式認不得（{src["kind"]}）；官方可能改版，沒寫任何檔')
            return 2

    snap = data / 'snapshots'
    olds = {s['name']: (snap / s['name']).read_text(encoding='utf-8')
            for s in sources if (snap / s['name']).exists()}
    try:
        kb = parse_kb_index(kb_path.read_text(encoding='utf-8'))
    except OSError:
        say('WARN', f'讀不到知識庫索引 {kb_path}；影響欄全寫「index.md 未列」')
        kb = {}

    report, count = build_report(f'{now:%Y-%m-%d %H:%M}', sources, olds, news, kb, keywords)
    print(report)
    if not a.apply:
        say('OK', f'乾跑：差異 {count} 項；加 --apply 才寫 {diff_path}')
        return 0

    try:
        for name, text in news.items():
            write_text(snap / name, text)
        prev = diff_path.read_text(encoding='utf-8') if diff_path.exists() else f'# Claude 官方更新差異 {today}\n\n'
        write_text(diff_path, prev + report + '\n')
        head = f'# Claude 官方更新：最新 1 次\n\n- 差異 {count} 項；當日檔 {diff_path.name}\n\n'
        write_text(data / 'latest.md', head + report + '\n')
        write_text(state_path, json.dumps({
            'fetched': today, 'at': f'{now:%Y-%m-%d %H:%M:%S}', 'diff_count': count,
            'sha256': {n: sha(t) for n, t in news.items()},
        }, ensure_ascii=False, indent=2) + '\n')
        log(log_dir, now, f'apply\tdiff={count}\t{diff_path}')
    except OSError as e:
        say('FAIL', f'寫檔中途失敗：{e}；快照可能已部分更新，刪 {state_path} 後加 --force 重跑')
        return 2
    say('OK', f'差異 {count} 項；已寫 {diff_path}、{data / "latest.md"}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
