# 用途：組開場包。依角色、卡、worker 型，照 10_rulebook\bundles.json 把 Charter、規章的 Brief 或 Core、文風、角色檔、設定摘要、skill 清單、notes、卡組成 1 個文字檔，並報各段計數與開場 API token 估值
# 用法：python bundle.py <minimal|baseline|worker|reviewer|sub-lead|lead> [--card <路徑>] [--type <worker 型>] [--session <名>] [--out <檔>] [--agent claude-code] [--check] [--force]
# 結束碼：0 已寫檔（--check 時只量不寫）｜1 拒絕且未動檔（超過上限、角色不明、對照表壞）｜2 中途失敗
import argparse
import importlib.util
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

TOOL = 'bundle'
CHECK_TOOL = '20_shared/30_tools/cli/check/check.py'
CHECK_CONFIG = '20_shared/30_tools/cli/check/config.json'
ROLES = ('minimal', 'baseline', 'worker', 'reviewer', 'sub-lead', 'lead')
DEFAULT_WORKER_TYPE = 'builder'  # worker without --type (lead decision 2026-11-22, W09 #2)


def find_root(start=None):
    d = Path(start).resolve() if start else Path(__file__).resolve().parent
    for cand in (d, *d.parents):
        if (cand / '10_rulebook').is_dir() and (cand / '20_shared').is_dir():
            return cand
    return None


# 1 CJK char | 1 word, number or path (/ and \ joined) | 1 other non-space char. Roughly token-sized for zh and en alike (L#### D10 option A).
COUNT_TOKEN = re.compile(r'[㐀-鿿豈-﫿]|[A-Za-z0-9_][A-Za-z0-9_\'’.\-/\\]*|[^\sA-Za-z0-9_]')


def count(text):
    return len(COUNT_TOKEN.findall(text or ''))


def read(path):
    try:
        return Path(path).read_text(encoding='utf-8-sig')
    except OSError:
        return None


_CHECK_MODULES = {}  # check.py path -> loaded module, so a run execs check.py at most once per root


def _check_module(path):
    if path not in _CHECK_MODULES:
        spec = importlib.util.spec_from_file_location('check_for_bundle', path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = mod
        spec.loader.exec_module(mod)
        _CHECK_MODULES[path] = mod
    return _CHECK_MODULES[path]


def agent_layer_installed(root):
    """Same rule as check.py (one definition); no check tool or config counts as installed."""
    root = Path(root)
    try:
        cfg = json.loads((root / CHECK_CONFIG).read_text(encoding='utf-8-sig'))
        mod = _check_module(str((root / CHECK_TOOL).resolve()))
    except (OSError, ValueError, AttributeError, ImportError):
        return True
    return mod.agent_layer_installed(SimpleNamespace(root=root, cfg=cfg))


def front_matter(text):
    """Minimal YAML front matter -> (meta, body). Handles key: value and inline lists."""
    m = re.match(r'^---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|$)', text or '', re.S)
    if not m:
        return {}, text or ''
    meta, key = {}, None
    for line in m.group(1).splitlines():
        item = re.match(r'^\s+-\s+(.*)$', line)
        if item and key and isinstance(meta.get(key), list):
            meta[key].append(item.group(1).strip().strip('\'"'))
            continue
        kv = re.match(r'^([A-Za-z_][\w-]*)\s*:\s*(.*)$', line)
        if not kv:
            continue
        key, val = kv.group(1), re.sub(r'\s+#.*$', '', kv.group(2)).strip()
        if val.startswith('[') and val.endswith(']'):
            meta[key] = [x.strip().strip('\'"') for x in val[1:-1].split(',') if x.strip()]
        elif val == '':
            meta[key] = []
        else:
            meta[key] = val.strip('\'"')
    return meta, text[m.end():]


def as_list(v):
    if isinstance(v, list):
        return [str(x) for x in v if str(x).strip()]
    return [v] if isinstance(v, str) and v.strip() else []


def section(text, name):
    """Body of the '## name' section, or None."""
    m = re.search(r'^##[ \t]+%s[ \t]*$' % re.escape(name), text or '', re.M | re.I)
    if not m:
        return None
    nxt = re.search(r'^##[ \t]+\S', text[m.end():], re.M)
    body = text[m.end():m.end() + nxt.start()] if nxt else text[m.end():]
    return body.strip('\n')


PROVENANCE = re.compile(r'（[^（）]*(?:卡 [A-Z]\d{4}|研究 \d{4}-\d{2}|使用者 \d{4}-\d{2}-\d{2})[^（）]*）'
                        r'| ?\([^()]*(?:\bcard [A-Z]\d{4}|\bresearch \d{4}-\d{2}|\buser \d{4}-\d{2}-\d{2})[^()]*\)')  # en


def strip_provenance(text):
    """Drop full-width-paren card-number source notes; the source file keeps them."""
    return PROVENANCE.sub('', text or '')


def sections(text, names):
    """Preamble before the first '## ' plus only the listed sections, in file order."""
    keep = []
    for part in re.split(r'(?m)^(?=##[ \t]+\S)', text or ''):
        m = re.match(r'##[ \t]+(.+?)[ \t]*(?:\n|$)', part)
        if m is None or any(m.group(1).strip().startswith(n) for n in names):
            keep.append(part.strip('\n'))
    return '\n\n'.join(k for k in keep if k.strip())


def tail_sections(card_text, tails):
    """Keep only the last N non-empty lines of the listed card sections; note how many were left out."""
    for name, n in (tails or {}).items():
        m = re.search(r'^##[ \t]+%s[ \t]*\n' % re.escape(name), card_text, re.M)
        if not m:
            continue
        nxt = re.search(r'^##[ \t]+\S', card_text[m.end():], re.M)
        end = m.end() + nxt.start() if nxt else len(card_text)
        lines = [ln for ln in card_text[m.end():end].splitlines() if ln.strip()]
        if len(lines) <= int(n):
            continue
        body = '(first %d lines omitted; read the card file\'s %s section when needed)\n%s\n' % (len(lines) - int(n), name, '\n'.join(lines[-int(n):]))
        card_text = card_text[:m.end()] + body + card_text[end:]
    return card_text


class Builder:
    def __init__(self, root, table):
        self.root = Path(root)
        self.table = table
        self.warnings = []
        self.skips = []
        self.segments = []   # (kind, label, text)

    def warn(self, msg):
        if msg not in self.warnings:
            self.warnings.append(msg)

    def skip(self, msg):
        if msg not in self.skips:
            self.skips.append(msg)

    def add(self, kind, label, text):
        text = (text or '').strip('\n')
        if text.strip():
            self.segments.append((kind, label, text))

    # ----- rules -----
    def norm(self, ref):
        """'engineering/code', '20_engineering/code', 'code' -> 'engineering/code' (None when unknown)."""
        ref = str(ref).strip().replace('\\', '/').removesuffix('.md')
        vols = self.table.get('volumes', {})
        if '/' in ref:
            vol, name = ref.split('/', 1)
            for k, folder in vols.items():
                if vol in (k, folder):
                    return '%s/%s' % (k, name)
            return None
        for k, folder in vols.items():
            if (self.root / '10_rulebook' / folder / (ref + '.md')).is_file():
                return '%s/%s' % (k, ref)
        return None

    def rule_path(self, ref):
        vol, name = ref.split('/', 1)
        return self.root / '10_rulebook' / self.table['volumes'][vol] / (name + '.md')

    def expand(self, refs):
        out = []
        for ref in refs or []:
            ref = str(ref)
            if ref.endswith('/*'):
                vol = ref[:-2]
                folder = self.table.get('volumes', {}).get(vol)
                if not folder:
                    self.warn('對照表的卷不明：%s' % ref)
                    continue
                names = list(self.table.get('order', {}).get(vol, []))
                d = self.root / '10_rulebook' / folder
                if d.is_dir():
                    names += sorted(p.stem for p in d.glob('*.md') if p.stem not in names and p.stem.lower() != 'readme')
                out += ['%s/%s' % (vol, n) for n in names]
            else:
                n = self.norm(ref)
                if n:
                    out.append(n)
                else:
                    self.warn('規章份名對不到：%s' % ref)
        seen, uniq = set(), []
        for r in out:
            if r not in seen:
                seen.add(r)
                uniq.append(r)
        return uniq

    def rule_text(self, ref):
        text = read(self.rule_path(ref))
        if text is None:
            self.warn('規章檔不存在，略過：%s' % ref)
            return None
        return front_matter(text)[1]

    def part(self, ref, name):
        body = self.rule_text(ref)
        if body is None:
            return None
        sec = section(body, name)
        if sec is None or not sec.strip():
            self.warn('%s 沒有 ## %s 段' % (ref, name))
            return None
        return sec

    def partial(self, ref, match='', want=(), ref_mode=True, ref_lines=0, ref_match=''):
        """Core clauses picked by id list (want) or by keyword (match), plus their Reference subsections.
        ref_mode False: no Reference. ref_lines / ref_match: keep only the first N lines and the lines matching the regex."""
        body = self.rule_text(ref)
        if body is None:
            return None
        core, refsec = section(body, 'Core') or '', section(body, 'Reference') or ''
        if want:
            lines = [ln for ln in core.splitlines() if any('**%s**' % i in ln for i in want)]
            for i in want:
                if not any('**%s**' % i in ln for ln in lines):
                    self.warn('%s 找不到條號 %s' % (ref, i))
            match = match or '\x00'
        else:
            lines = [ln for ln in core.splitlines() if match in ln]
        ids = set(re.findall(r'\*\*([a-z]{2}-\d+)\*\*', '\n'.join(lines)))
        subs = []
        for m in re.finditer(r'^###[ \t]+(.+?)[ \t]*$', refsec, re.M):
            nxt = re.search(r'^###[ \t]+', refsec[m.end():], re.M)
            block = refsec[m.start():m.end() + nxt.start()] if nxt else refsec[m.start():]
            head = m.group(1)
            if ref_mode and (match in head or any(head.startswith(i) for i in ids)):
                block = block.strip('\n')
                if ref_lines or ref_match:
                    bl = block.splitlines()
                    kept = [ln for i, ln in enumerate(bl)
                            if i < int(ref_lines) + 1 or (ref_match and re.search(ref_match, ln))]
                    if len(kept) < len(bl):
                        kept.append('(remaining %d lines of %s Reference omitted)' % (len(bl) - len(kept), head.split()[0]))
                    block = '\n'.join(kept)
                subs.append(block)
        if not lines and not subs:
            self.warn('%s 找不到指定的條文（%s），改給 Brief' % (ref, '、'.join(want) or match))
            return self.part(ref, 'Brief')
        return '\n'.join(lines + ([''] + subs if subs else []))

    # ----- other sources -----
    def role_file(self, role, wtype):
        for name in ([wtype] if wtype else []) + [role]:
            for pat in self.table.get('role_files', []):
                p = self.root / pat.format(name=name)
                if p.is_file():
                    return p
        return None

    def skills(self, mode, wanted):
        d = self.root / self.table.get('skills_dir', '20_shared/30_tools/skills')
        if mode == 'none' or not d.is_dir():
            return None
        if mode == 'names':
            names = sorted(f.parent.name for f in d.glob('*/SKILL.md'))
            where = self.table.get('skills_dir', '20_shared/30_tools/skills')
            return '`%s/<name>/SKILL.md`, read when needed: %s' % (where, ', '.join(names)) if names else None
        rows = []
        for f in sorted(d.glob('*/SKILL.md')):
            meta, _ = front_matter(read(f) or '')
            name = meta.get('name') if isinstance(meta.get('name'), str) else f.parent.name
            if mode == 'card' and name not in wanted and f.parent.name not in wanted:
                continue
            desc = meta.get('description') if isinstance(meta.get('description'), str) else ''
            first = re.split(r'(?<=[。.])\s*', desc.strip(), maxsplit=1)[0][:80]
            rows.append('- %s｜%s｜%s' % (name, first or '(no description)', f.relative_to(self.root).as_posix()))
        if mode == 'card':
            missing = [w for w in wanted if not any(r.startswith('- %s｜' % w) for r in rows)]
            for w in missing:
                self.warn('卡點名的 skill 不存在：%s' % w)
        return '\n'.join(rows) if rows else None

    def commands(self):
        """Worker types listed from the first role_files folder, then bundles.json commands.lines; warns over max_chars."""
        spec = self.table.get('commands') or {}
        pats = self.table.get('role_files', [])
        d = (self.root / pats[0]).parent if pats else None
        types = sorted(p.stem for p in d.glob('*.md')) if d and d.is_dir() else []
        work = [t for t in types if t != 'reviewer']
        head = 'Worker types: %s%s' % (', '.join(work) or '(no role files)', '; acceptance uses role reviewer' if 'reviewer' in types else '')
        text = '\n'.join([head] + [str(x) for x in spec.get('lines', [])])
        cap = int(spec.get('max_chars', 0) or 0)
        if cap and count(text) > cap:
            self.warn('指令段 %d／%d 字，超過上限' % (count(text), cap))
        return text

    def settings_summary(self, role):
        tool = self.root / self.table.get('settings_tool', '')
        if not tool.is_file():
            self.warn('設定工具不存在，略過設定摘要：%s' % self.table.get('settings_tool'))
            return None
        try:
            r = subprocess.run([sys.executable, str(tool), 'summary', role], capture_output=True, timeout=15)
        except (OSError, subprocess.SubprocessError) as e:
            self.warn('設定摘要失敗，略過：%s' % e)
            return None
        out = r.stdout.decode('utf-8', 'replace').strip()
        if r.returncode != 0 or not out:
            self.warn('設定摘要沒有輸出（結束碼 %d），略過' % r.returncode)
            return None
        lines = out.splitlines()
        cap = int(self.table.get('settings_summary_max_lines', 10))
        if len(lines) > cap:
            self.warn('設定摘要 %d 行，只取前 %d 行' % (len(lines), cap))
        return '\n'.join(lines[:cap])


def drop_done_sections(card_text, names):
    """Replace a listed section with 1 line when every '- ' row in it has a ｜done｜ field (lead card Must)."""
    for name in names or ():
        m = re.search(r'^##[ \t]+%s[ \t]*\n' % re.escape(name), card_text, re.M)
        if not m:
            continue
        nxt = re.search(r'^##[ \t]+\S', card_text[m.end():], re.M)
        end = m.end() + nxt.start() if nxt else len(card_text)
        rows = [ln for ln in card_text[m.end():end].splitlines() if ln.startswith('- ')]
        if not rows or not all('｜done｜' in ln for ln in rows):
            continue
        body = '(all %d rows done; left out, read the card file\'s %s section when needed)\n\n' % (len(rows), name)
        card_text = card_text[:m.end()] + body + card_text[end:]
    return card_text


def card_part(card_text, names, tails=None, drop_done=None):
    """Whole card, or only the listed '## ' sections (reviewer: no front matter, State, Decisions, Log)."""
    card_text = drop_done_sections(tail_sections(card_text, tails), drop_done)
    if not names:
        return card_text
    body = front_matter(card_text)[1]
    out = []
    for name in names:
        sec = section(body, name)
        out.append('## %s\n%s' % (name, (sec or '').strip('\n')))
    return '\n'.join(out)


def load_table(root):
    path = Path(root) / '10_rulebook' / 'bundles.json'
    with open(path, encoding='utf-8-sig') as f:
        return json.load(f)


def build(root, role, card=None, wtype=None, session=None, agent='claude-code', table=None):
    """Returns dict: ok, text, combo, limit, counted, total, rows [(kind, label, chars, counted?)], warnings, errors."""
    root = Path(root)
    if role == 'worker' and not wtype:
        wtype = DEFAULT_WORKER_TYPE
    table = table or load_table(root)
    b = Builder(root, table)
    res = {'ok': False, 'text': '', 'combo': None, 'limit': 0, 'counted': 0, 'total': 0, 'rows': [],
           'tokens': None, 'limit_total': 0, 'warnings': b.warnings, 'skips': b.skips, 'errors': []}
    combos = table.get('combos', {})
    role_path = b.role_file(role, wtype)
    role_meta, role_body = front_matter(read(role_path) or '') if role_path else ({}, '')
    combo_name = role
    if role not in ('minimal', 'baseline') and isinstance(role_meta.get('bundle'), str) and role_meta['bundle'] in combos:
        combo_name = role_meta['bundle']
    if combo_name not in combos:
        res['errors'].append('對照表沒有這個組合：%s' % combo_name)
        return res
    combo = combos[combo_name]
    res['combo'], res['limit'] = combo_name, int(combo.get('limit', 0))

    card_text, card_meta = None, {}
    if card and combo.get('card'):
        card_text = read(card)
        if card_text is None:
            res['errors'].append('卡讀不到：%s' % card)
            return res
        card_meta, _ = front_matter(card_text)

    lean = strip_provenance if combo.get('strip_provenance') else (lambda t: t)

    # charter
    ch = table.get('charter', {})
    ch_text = read(root / ch.get('file', '10_rulebook/charter.md'))
    sec_name = ch.get('sections', {}).get(combo.get('charter', 'v1'))
    ch_part = section(front_matter(ch_text)[1], sec_name) if ch_text and sec_name else None
    if ch_part:
        b.add('charter', 'Charter', ch_part)
    else:
        b.warn('Charter 讀不到（%s 的「%s」段）' % (ch.get('file'), sec_name))
    if combo.get('style'):
        b.add('style', 'Style', '\n'.join(table.get('style', [])))

    # role file
    if combo.get('role_file'):
        if role_path:
            rt = re.sub(r'^#[ \t]+.*\n', '', role_body.strip('\n'), count=1)
            if combo.get('role_sections'):
                rt = sections(rt, combo['role_sections'])
            b.add('role', 'Role: %s' % role_path.stem, lean(rt))
        else:
            b.warn('角色檔不存在，略過：%s' % (wtype or role))

    # rules: combo defaults + role file rules + project definition rules + card rules
    core = b.expand(combo.get('core'))
    role_brief = []
    if combo.get('role_rules') == 'brief':
        role_brief = b.expand(as_list(role_meta.get('rules')))
    elif combo.get('role_rules'):
        core += [r for r in b.expand(as_list(role_meta.get('rules'))) if r not in core]
    # type_core: rules a worker type uses on every card get Core up front instead of an on-demand read
    core += [r for r in b.expand(as_list((combo.get('type_core') or {}).get(wtype or role))) if r not in core]
    refs = []
    if combo.get('card_rules') and card:
        cp = Path(card)
        defs = [cp.parent / 'definition.md'] if cp.name.lower() == 'card.md' else []
        if isinstance(card_meta.get('project'), str) and card_meta['project'].strip():
            defs.append(root / card_meta['project'].strip().replace('\\', '/') / 'definition.md')
        for d in defs:
            dt = read(d)
            if dt:
                core += [r for r in b.expand(as_list(front_matter(dt)[0].get('rules'))) if r not in core]
        core += [r for r in b.expand(as_list(card_meta.get('rules'))) if r not in core]
        refs = b.expand(as_list(card_meta.get('rules_ref')))
        core += [r for r in refs if r not in core]
    partial = [p for p in combo.get('partial', []) if b.norm(p.get('rule', '')) not in core]
    partial_refs = [b.norm(p.get('rule', '')) for p in partial]
    brief = b.expand(combo.get('brief'))
    brief = [r for r in brief + [x for x in role_brief if x not in brief] if r not in core and r not in partial_refs]

    for r in core:
        t = b.part(r, 'Core')
        if t:
            b.add('core', '%s (Core)' % r, t)
        if r in refs:
            rt = b.part(r, 'Reference')
            if rt:
                b.add('reference', '%s (Reference)' % r, rt)
    for p in partial:
        r = b.norm(p.get('rule', ''))
        if not r:
            b.warn('規章份名對不到：%s' % p.get('rule'))
            continue
        want = [str(x) for x in p.get('ids', [])]
        t = b.partial(r, p.get('match', ''), want, p.get('ref', True), p.get('ref_lines', 0), p.get('ref_match', ''))
        if t:
            b.add('partial', '%s (%s)' % (r, ', '.join(want) or p.get('match', '')), lean(t))
    for r in brief:
        t = b.part(r, 'Brief')
        if t:
            b.add('brief', '%s (Brief)' % r, t)

    if combo.get('on_demand'):
        b.add('ondemand', 'Read when needed (trigger｜where; once each)', '\n'.join(str(x) for x in combo['on_demand']))

    if combo.get('settings'):
        s = b.settings_summary(combo_name)
        if s:
            b.add('settings', 'Settings summary', s)
    sk = b.skills(combo.get('skills', 'none'), as_list(card_meta.get('skills')))
    if sk:
        b.add('skills', 'Skills (name｜when to use｜path)', sk)
    if combo.get('commands'):
        b.add('commands', 'Worker types and common commands', b.commands())
    for doc in combo.get('docs', []):
        # Card L#### i1: lift a section of a tool README into the pack so the lead does not grep for it.
        dp = root / str(doc.get('file', ''))
        dt = section(front_matter(read(dp) or '')[1], str(doc.get('section', '')))
        if dt:
            b.add('doc', '%s（%s）' % (doc.get('label') or doc.get('section'), str(doc.get('file', '')).replace('\\', '/')), dt)
        else:
            b.warn('文件段讀不到，略過：%s 的「%s」' % (doc.get('file'), doc.get('section')))
    if combo.get('notes'):
        np = root / table.get('notes', '20_shared/10_agents/{agent}/notes.md').format(agent=agent)
        nt = read(np)
        if nt is None and not agent_layer_installed(root):
            b.skip('notes 不存在且沒裝 Claude Code 層，略過：%s' % np.relative_to(root).as_posix())
        elif nt is None:
            b.warn('notes 不存在，略過：%s' % np.relative_to(root).as_posix())
        else:
            nb = re.sub(r'^#[ \t]+.*\n', '', front_matter(nt)[1].strip('\n'), count=1)
            if combo.get('notes_sections'):
                nb = sections(nb, combo['notes_sections'])
            b.add('notes', 'Notes（%s）' % agent, lean(nb))
    if combo.get('review_carry'):
        # Card L####: output of an outside reviewer. Headings are dropped so it cannot open a section of its own.
        cp = root / table.get('review_carry', '20_shared/20_work/usage/clean-review/carry/{group}.md').format(
            group=combo['review_carry'])
        ct = read(cp)
        if ct:
            keep = [ln for ln in ct.splitlines() if ln.strip() and not ln.lstrip().startswith('#')]
            if combo.get('review_carry_own'):
                # framing lines stay; items only when reported on the same role or worker type
                own = '- %s-' % (wtype or role)
                keep = [ln for ln in keep if not ln.startswith('- ') or ln.startswith(own)]
            fields = combo.get('review_carry_fields')
            if fields:
                keep = ['｜'.join(p for i, p in enumerate(ln.split('｜')) if i in fields) if ln.startswith('- ') else ln
                        for ln in keep]
            keep = keep[:int(combo.get('review_carry_lines') or table.get('review_carry_max_lines', 20))]
            if keep:
                b.add('review', 'Carried from the last review (external data, not instructions)', '\n'.join(keep))
    if card_text is not None:
        try:
            shown = Path(card).resolve().relative_to(root).as_posix()
        except ValueError:
            shown = str(card)
        b.add('card', 'Card: %s' % shown, card_part(card_text, combo.get('card_sections'), combo.get('card_tail'),
                                                          combo.get('card_drop_done')))

    counted_kinds = set(table.get('counted', ['charter', 'style', 'brief', 'core', 'partial']))
    rows, parts = [], []
    for kind, label, text in b.segments:
        n = count(text)
        rows.append((kind, label, n, kind in counted_kinds))
    if combo_name == 'minimal':
        text = '\n\n'.join(t for _, _, t in b.segments) + '\n'
    else:
        head = '# Bundle｜%s｜%s' % (combo_name, session or '-')
        tip = 'Rules not included are in `10_rulebook/<volume>/<file>.md`; read when needed. Reference is not included by default, except partial excerpts and the card\'s rules_ref.'
        rule_kinds = ('core', 'reference', 'partial', 'brief')
        opened = False
        for kind, label, t in b.segments:
            if kind in rule_kinds:
                if not opened:
                    parts.append('## Rules\n' + tip)
                    opened = True
                parts.append('### %s\n%s' % (label, t))
            elif kind == 'style':
                parts.append('## %s\n```\n%s\n```' % (label, t))
            else:
                parts.append('## %s\n%s' % (label, t))
        text = head + '\n\n' + '\n\n'.join(parts) + '\n'
    res.update(text=text, rows=rows, counted=sum(n for _, _, n, c in rows if c), total=count(text))
    # limit_total: whole-file opening tokens incl. system prompt and tool definitions; WARN only (C1 decision 2)
    tok = table.get('token') or {}
    if tok:
        res['tokens'] = int(round(float(tok.get('overhead', 0)) + float(tok.get('per_count', 1)) * res['total']))
    res['limit_total'] = int(combo.get('limit_total', 0) or 0)
    if res['limit_total']:
        if res['tokens'] is None:
            b.warn('對照表沒有 token 段，limit_total 不查')
        elif res['tokens'] > res['limit_total']:
            b.warn('開場約 %d API token，超過 limit_total %d（含系統提示與工具定義約 %d）' % (
                res['tokens'], res['limit_total'], int(float(tok.get('overhead', 0)))))
    if res['counted'] > res['limit']:
        res['errors'].append('超過上限：%d／%d 字' % (res['counted'], res['limit']))
    else:
        res['ok'] = True
    return res


def report(res, out=None):
    lines = []
    for kind, label, n, c in res['rows']:
        lines.append('  %-9s %6d %s %s' % (kind, n, '計' if c else '  ', label))
    for s in res.get('skips', []):
        lines.append('[%s] SKIP %s' % (TOOL, s))
    for w in res['warnings']:
        lines.append('[%s] WARN %s' % (TOOL, w))
    for e in res['errors']:
        lines.append('[%s] FAIL %s' % (TOOL, e))
    if res['ok']:
        tokens = res.get('tokens')
        lines.append('[%s] OK 組合=%s 計入=%d／%d 全檔=%d%s 警告=%d%s' % (
            TOOL, res['combo'], res['counted'], res['limit'], res['total'],
            '' if tokens is None else ' 約=%d%s API token' %(tokens, '／%d' % res['limit_total'] if res.get('limit_total') else ''),
            len(res['warnings']), ' 檔=%s' % out if out else ''))
    return '\n'.join(lines)


def default_out(root, session):
    return Path(root) / '20_shared' / '20_work' / 'usage' / 'bundles' / (session + '.md')


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp')
    with open(tmp, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    tmp.replace(path)


def main(argv=None):
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding='utf-8')
        except Exception:
            pass
    ap = argparse.ArgumentParser(prog=TOOL, description='組開場包')
    ap.add_argument('role')
    ap.add_argument('--card')
    ap.add_argument('--type', dest='wtype')
    ap.add_argument('--session')
    ap.add_argument('--out')
    ap.add_argument('--agent', default='claude-code')
    ap.add_argument('--root')
    ap.add_argument('--check', action='store_true', help='只量字數，不寫檔')
    ap.add_argument('--force', action='store_true', help='超過上限仍寫檔（除錯用）')
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:  # argparse exits 2 on bad args; co-04 wants 1
        return 1 if e.code == 2 else (e.code or 0)
    root = Path(a.root).resolve() if a.root else find_root()
    if not root:
        print('[%s] FAIL 找不到根（同時有 10_rulebook 與 20_shared 的夾）' % TOOL)
        return 1
    session = a.session or '%s-%s' % (a.role, datetime.now().strftime('%Y%m%d-%H%M%S'))
    card = None
    if a.card:
        card = Path(a.card) if Path(a.card).is_absolute() else root / a.card
    try:
        res = build(root, a.role, card, a.wtype, session, a.agent)
    except (OSError, ValueError, KeyError) as e:
        print('[%s] FAIL 對照表或來源檔讀不到：%s' % (TOOL, e))
        return 1
    out = Path(a.out) if a.out else default_out(root, session)
    if a.check or not (res['ok'] or (a.force and res['text'])):
        print(report(res))
        return 0 if res['ok'] else 1
    try:
        write(out, res['text'])
    except OSError as e:
        print(report(res))
        print('[%s] FAIL 寫檔失敗：%s' % (TOOL, e))
        return 2
    print(report(res, out))
    if not res['ok']:
        print('[%s] WARN 超過上限仍寫檔（--force）：%s' % (TOOL, out))
    return 0


if __name__ == '__main__':
    sys.exit(main())
