# Purpose: build a lessons report.md from classified.tsv plus a per-key meta JSON (card L####; moved by L####; data split out by L####).
# Usage: python 20_shared/30_tools/cli/lessons/report.py <classified.tsv> <out report.md> --meta <meta.json>
# Exit codes: 0 ok; 1 refused (bad input, unreadable file, key not in meta), no output file written
import argparse, collections, json, pathlib, sys

TOOL = 'report'
R = '20_shared/20_work/usage/clean-review/'
NO_ACTION = ('已處理', '不處理', 'handled', 'wontfix')  # zh/en (card L####)
META_FIELDS = ('title', 'keys')  # required; intro, extra, decide, lead_extra, unread are optional


class Refuse(Exception):
    pass


def find_root(start):
    for p in [start, *start.parents]:
        if (p / '10_rulebook').is_dir() and (p / '20_shared').is_dir():
            return p
    return None


def shown(p, root):
    """Repo-relative POSIX path when p is inside the repo (co-19); else absolute."""
    try:
        return p.relative_to(root).as_posix() if root else p.as_posix()
    except ValueError:
        return p.as_posix()


def short(loc):
    return loc.replace(R + 'workers/', 'w/').replace(R, 'cr/').replace('20_shared/20_work/', '')


def load_meta(path):
    try:
        meta = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError) as e:
        raise Refuse(f'meta 讀不到或不是 JSON：{path}：{e}')
    missing = [f for f in META_FIELDS if f not in meta]
    if missing:
        raise Refuse(f'meta 缺欄位：{"、".join(missing)}')
    return meta


def read_rows(src):
    try:
        text = src.read_text(encoding='utf-8')
    except OSError as e:
        raise Refuse(f'輸入讀不到：{src}：{e}')
    g = collections.defaultdict(list)
    total = dup = 0
    for line in text.splitlines():
        if not line.strip():
            continue
        total += 1
        key, loc, role, recur, carry = (line.split('\t') + [''] * 8)[:5]
        if carry:
            dup += 1
            continue
        g[key].append((loc, role, recur))
    return g, total, dup


def build(src, out, meta_path, meta):
    g, total, dup = read_rows(src)
    keys, extra = meta['keys'], meta.get('extra', {})
    unknown = sorted(k for k in g if k not in keys)
    if unknown:
        raise Refuse(f'key 不在 meta：{"、".join(unknown)}')
    rows = []
    for key, items in g.items():
        k = keys[key]
        locs = [l for l, _, _ in items] + extra.get(key, [])
        roles = collections.Counter(r for _, r, _ in items)
        rec = sum(1 for _, _, x in items if x)
        rows.append((key, k['lesson'], '／'.join(f'{a} {b}' for a, b in roles.most_common()), len(locs), rec, locs,
                     k['handled'], k['suggestion']))
    rows.sort(key=lambda r: -r[3])
    top = [r for r in rows if r[0] != 'other' and r[3] >= 2 and not r[6].startswith(NO_ACTION)][:20]
    n_extra = sum(len(extra.get(r[0], [])) for r in rows)
    L = [f'# {meta["title"]}', '']
    # F024 (L####): command and counts come from this run's input, not fixed text
    root = find_root(pathlib.Path(__file__).resolve().parent)
    L.append(f'- 產生：`python 20_shared/30_tools/cli/lessons/report.py {shown(src, root)} {shown(out, root)} --meta {shown(meta_path, root)}`')
    L.append(f'- 輸入：`{src.name}` 非空 {total} 列，carry 重複略過 {dup} 列，計次 {total - dup} 列，{len(rows)} 類；meta 附加依據 {n_extra} 處')
    L += meta.get('intro', [])
    L += ['', '## 結論：未處理且出現 2 次以上，前 20 項', '',
          '| # | key | 教訓 | 次數 | 角色 | 已處理否 | 建議歸類 |', '|---|---|---|---|---|---|---|']
    for i, r in enumerate(top, 1):
        L.append(f'| {i} | {r[0]} | {r[1]} | {r[3]}（再犯 {r[4]}） | {r[2]} | {r[6]} | {r[7]} |')
    if meta.get('decide'):
        L += ['', '## 要先決定的'] + meta['decide']
    L += ['', '## 全表', '',
          '| key | 教訓 | 次數 | 再犯 | 角色 | 依據（cr/＝usage/clean-review/，w/＝其下 workers/；檔:行） | 已處理否 | 建議歸類 | 可回復 |',
          '|---|---|---|---|---|---|---|---|---|']
    for r in rows:
        ev = '; '.join(short(x) for x in r[5])
        L.append(f'| {r[0]} | {r[1]} | {r[3]} | {r[4]} | {r[2]} | {ev} | {r[6]} | {r[7]} | 是 |')
    if meta.get('lead_extra'):
        L += ['', '## lead 卡與待併清單的教訓（clean-review 以外）', '', '| 教訓 | 依據 | 已處理否 | 建議歸類 |', '|---|---|---|---|']
        L += ['| ' + ' | '.join(t) + ' |' for t in meta['lead_extra']]
    if meta.get('unread'):
        L += ['', '## 沒讀到的、不確定的'] + meta['unread']
    return L, rows, top


def main(argv=None):
    ap = argparse.ArgumentParser(prog='report.py', description='教訓統計報告')
    ap.add_argument('tsv', help='classified.tsv')
    ap.add_argument('out', help='輸出 report.md（整檔覆寫）')
    ap.add_argument('--meta', required=True, help='每個 key 的教訓、已處理否、建議與報告固定文字（JSON）')
    a = ap.parse_args(argv)
    src, out, meta_path = (pathlib.Path(p).resolve() for p in (a.tsv, a.out, a.meta))
    try:
        L, rows, top = build(src, out, meta_path, load_meta(meta_path))
    except Refuse as e:
        print(f'[{TOOL}] FAIL {e}')
        return 1
    out.write_text('\n'.join(L) + '\n', encoding='utf-8', newline='\n')
    print(f'[{TOOL}] OK keys={len(rows)} top={len(top)} -> {out}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
