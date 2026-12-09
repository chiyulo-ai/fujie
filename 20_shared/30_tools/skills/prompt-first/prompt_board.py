# Purpose: build a prompt-first board HTML: target page layout, each region shows only "[mark] name" chip; click to enlarge its prompt text.
# Usage:   python 20_shared/30_tools/skills/prompt-first/prompt_board.py --md <prompt.md> [--md ...] [--layout <page.html>] --out <board.html> [--apply]
#          Regions in the layout carry data-pf="E2" (or id="E2"); unplaced sections go to the floating list.
# Exit codes: 0 OK (dry run or written); 1 refused (bad input, no sections, out exists without --force); 2 failed midway.
import argparse
import html
import json
import re
import sys
from pathlib import Path

TOOL = 'prompt-board'
SECTION_RE = re.compile(r'^## \[([A-Za-z]+\d+[a-z]?)\][ \t]*(.*?)[ \t]*$\n?(.*?)(?=^## |\Z)', re.S | re.M)
BLANK_LAYOUT = '<!doctype html>\n<html lang="zh-Hant">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width,initial-scale=1">\n<title>prompt-first</title>\n</head>\n<body>\n</body>\n</html>\n'

CSS = '''<style id="pf-style">
.pf-chip{display:flex;align-items:center;gap:8px;min-height:32px;padding:0 8px;cursor:pointer;font:12px/1.4 system-ui,"Microsoft JhengHei",sans-serif;background:rgba(20,24,21,.85);color:#e4ece5;border:1px solid #4a5c4e;box-sizing:border-box;width:100%}
.pf-chip:hover{filter:brightness(1.15)}
.pf-mk{font:700 13px/1 Consolas,Menlo,monospace;background:#f2c14e;color:#111;padding:3px 6px;flex:none;white-space:nowrap}
.pf-t{font-weight:700;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.pf-go{margin-left:auto;font-size:11px;opacity:.6;white-space:nowrap}
#pf-list{position:fixed;right:2vw;top:2vh;width:min(34vw,460px);max-height:84vh;display:flex;flex-direction:column;z-index:2147483000;background:rgba(20,24,21,.92);border:1px solid #4a5c4e;color:#e4ece5;font:12px/1.4 system-ui,"Microsoft JhengHei",sans-serif}
#pf-list>header{display:flex;gap:8px;align-items:center;padding:6px 8px;cursor:pointer}
#pf-list.col>.pf-items{display:none}
#pf-list .pf-items{overflow:auto}
#pf-list .pf-chip{border-width:1px 0 0;background:none}
#pf-bk{position:fixed;inset:0;z-index:2147483001;background:rgba(0,0,0,.45);opacity:0;pointer-events:none;transition:opacity .35s}
#pf-bk.on{opacity:1;pointer-events:auto}
#pf-x{position:fixed;z-index:2147483002;display:none;flex-direction:column;overflow:hidden;background:#fffdf7;color:#22201d;border:1px solid #3a3733;box-shadow:0 20px 60px rgba(0,0,0,.5);font:14px/1.75 system-ui,"Microsoft JhengHei",sans-serif;transition:left .35s cubic-bezier(.16,1,.3,1),top .35s cubic-bezier(.16,1,.3,1),width .35s cubic-bezier(.16,1,.3,1),height .35s cubic-bezier(.16,1,.3,1)}
#pf-x header{display:flex;align-items:center;gap:8px;padding:0 10px;height:34px;flex:none;cursor:pointer;border-bottom:1px solid #3a3733}
#pf-x .pf-bd{padding:14px 16px 18px;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere;flex:1;min-height:0}
</style>
'''

JS = r'''<script id="pf-script">
(()=>{
const DATA=/*PF_DATA*/;
const X=document.createElement("div"),BK=document.createElement("div");X.id="pf-x";BK.id="pf-bk";
let cur=null,from=null,busy=null;
const R=r=>{X.style.left=r.left+"px";X.style.top=r.top+"px";X.style.width=r.width+"px";X.style.height=r.height+"px"};
function target(){
  const vw=innerWidth,vh=innerHeight,w=Math.min(vw*.92,880);
  X.style.transition="none";X.style.width=w+"px";X.style.height="auto";
  const bd=X.querySelector(".pf-bd");bd.style.flex="none";bd.style.overflow="visible";
  const h=Math.min(vh*.88,X.getBoundingClientRect().height);
  bd.style.flex="";bd.style.overflow="";
  return {left:(vw-w)/2,top:(vh-h)/2,width:w,height:h};
}
function open(k,el){
  if(cur)return;cur=k;from=el;clearTimeout(busy);
  X.innerHTML='<header><span class="pf-mk"></span><span class="pf-t"></span><span class="pf-go">× 收合（Esc）</span></header><div class="pf-bd"></div>';
  X.querySelector(".pf-mk").textContent="["+k+"]";X.querySelector(".pf-t").textContent=DATA[k].t;X.querySelector(".pf-bd").textContent=DATA[k].b;
  X.querySelector("header").onclick=close;X.style.display="flex";
  const t=target();X.style.transition="none";R(el.getBoundingClientRect());X.getBoundingClientRect();
  X.style.transition="";BK.classList.add("on");requestAnimationFrame(()=>R(t));
}
function close(){
  if(!cur)return;cur=null;BK.classList.remove("on");R(from.getBoundingClientRect());
  busy=setTimeout(()=>{X.style.display="none"},380);
}
function chip(k){
  const c=document.createElement("div");c.className="pf-chip";c.dataset.pfKey=k;
  c.innerHTML='<span class="pf-mk"></span><span class="pf-t"></span><span class="pf-go">點開</span>';
  c.children[0].textContent="["+k+"]";c.children[1].textContent=DATA[k].t;
  c.onclick=e=>{e.preventDefault();e.stopPropagation();open(k,c)};
  return c;
}
const placed=new Set();
document.querySelectorAll("[data-pf]").forEach(el=>{
  const ks=el.dataset.pf.split(/[\s,]+/).filter(k=>DATA[k]);if(!ks.length)return;
  el.replaceChildren(...ks.map(chip));el.classList.add("pf-host");ks.forEach(k=>placed.add(k));
});
Object.keys(DATA).forEach(k=>{
  if(placed.has(k))return;const el=document.getElementById(k);
  if(el&&!el.closest("#pf-list")){el.replaceChildren(chip(k));el.classList.add("pf-host");placed.add(k)}
});
const rest=Object.keys(DATA).filter(k=>!placed.has(k));
if(rest.length){
  const L=document.createElement("aside");L.id="pf-list";
  L.innerHTML='<header><span class="pf-mk">全域</span><span></span></header><div class="pf-items"></div>';
  L.querySelector("header span:last-child").textContent=rest.join(" ")+"（點開）";
  L.querySelector("header").onclick=()=>L.classList.toggle("col");
  if(placed.size)L.classList.add("col");
  rest.forEach(k=>L.querySelector(".pf-items").append(chip(k)));document.body.append(L);
}
document.body.append(BK,X);BK.onclick=close;
addEventListener("keydown",e=>{if(e.key==="Escape")close()});
addEventListener("resize",()=>{if(cur){X.style.transition="none";R(target())}});
})();
</script>
'''


def say(level, msg):
    print('[%s] %s %s' % (TOOL, level, msg))


def absolute(p):
    q = Path(p)
    if not q.is_absolute():
        q = (Path.cwd() / q).resolve()
        say('OK', '路徑轉絕對：%s → %s' % (p, q))
    return q


def parse_sections(text):
    """Return {mark: {"t": name, "b": body}} in file order; later duplicates are reported by caller."""
    out = []
    for m in SECTION_RE.finditer(text.replace('\r\n', '\n')):
        out.append((m.group(1), m.group(2), m.group(3).strip()))
    return out


def build(md_texts, layout_text):
    data, dups = {}, []
    for text in md_texts:
        for k, t, b in parse_sections(text):
            if k in data:
                dups.append(k)
            data[k] = {'t': t, 'b': b}
    blob = json.dumps(data, ensure_ascii=False).replace('</', '<\\/')
    page = layout_text
    for old in re.findall(r'<style id="pf-style">.*?</style>\n?|<script id="pf-script">.*?</script>\n?', page, re.S):
        page = page.replace(old, '')
    css, js = CSS, JS.replace('/*PF_DATA*/', blob)
    page = page.replace('</head>', css + '</head>', 1) if re.search(r'</head>', page, re.I) else css + page
    i = page.lower().rfind('</body>')
    page = page[:i] + js + page[i:] if i >= 0 else page + js
    return page, data, dups


def placed_marks(layout_text, marks):
    hits = set()
    for v in re.findall(r'data-pf\s*=\s*["\']([^"\']*)["\']', layout_text):
        hits.update(x for x in re.split(r'[\s,]+', v) if x in marks)
    for v in re.findall(r'\bid\s*=\s*["\']([^"\']*)["\']', layout_text):
        if v in marks:
            hits.add(v)
    return hits


def main():
    ap = argparse.ArgumentParser(description='由提示詞 md 產提示詞先決樣板 HTML')
    ap.add_argument('--md', action='append', required=True, help='提示詞 md；各區用「## [E1] 區名」開頭，可多個')
    ap.add_argument('--layout', help='目標頁 HTML；要放的區加 data-pf="E2"（或 id="E2"）；省略則用空白頁、全部進浮動清單')
    ap.add_argument('--out', required=True, help='產出的樣板 HTML')
    ap.add_argument('--force', action='store_true', help='--out 已存在時覆寫')
    ap.add_argument('--apply', action='store_true', help='真的寫檔；不加只乾跑')
    a = ap.parse_args()
    try:
        mds = [absolute(p) for p in a.md]
        layout = absolute(a.layout) if a.layout else None
        out = absolute(a.out)
        for p in mds + ([layout] if layout else []):
            if not p.is_file():
                say('FAIL', '找不到檔案：%s' % p)
                return 1
        if out.exists() and not a.force:
            say('FAIL', '產出檔已存在，要覆寫加 --force：%s' % out)
            return 1
        if layout and out.resolve() == layout.resolve():
            say('FAIL', '產出檔不可與版面檔相同：%s' % out)
            return 1
        md_texts = [p.read_text(encoding='utf-8-sig') for p in mds]
        layout_text = layout.read_text(encoding='utf-8-sig') if layout else BLANK_LAYOUT
        page, data, dups = build(md_texts, layout_text)
        if not data:
            say('FAIL', 'md 裡沒有「## [標記] 區名」的段落')
            return 1
        for k in dups:
            say('WARN', '標記重複，用後出現的：[%s]' % k)
        placed = placed_marks(layout_text, data)
        rest = [k for k in data if k not in placed]
        say('OK', '區段 %d 個：%s' % (len(data), ' '.join(data)))
        say('OK', '放在版面上 %d 個；進浮動清單 %d 個：%s' % (len(placed), len(rest), ' '.join(rest) or '無'))
        if not a.apply:
            say('SKIP', '乾跑，未寫檔；加 --apply 寫到 %s' % out)
            return 0
        out.parent.mkdir(parents=True, exist_ok=True)
        with open(out, 'w', encoding='utf-8', newline='\n') as f:
            f.write(page)
        say('OK', '已寫 %s' % out)
        return 0
    except Exception as e:  # noqa: BLE001
        say('FAIL', '中途失敗：%s' % e)
        return 2


if __name__ == '__main__':
    sys.exit(main())
