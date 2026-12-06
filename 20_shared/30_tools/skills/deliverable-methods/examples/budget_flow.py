"""Purpose: render a hand-laid flowchart (monthly budget steps) to SVG with the standard library only.
Usage: python budget_flow.py <out.svg>
Exit codes: 0 ok; 2 failed.
"""
import argparse
import os
import sys
from xml.sax.saxutils import escape

FONT = "Microsoft JhengHei, PingFang TC, Noto Sans CJK TC, sans-serif"
W, H = 150, 50          # box half-width/half-height base
# id: (label lines, kind, cx, cy)  kind: start | step | decision | end
NODES = {
    "a": (["月初：寫下當月實領"], "start", 300, 60),
    "b": (["先決定儲蓄金額", "（起步可先存 10%）"], "step", 300, 160),
    "c": (["列出固定支出並加總", "（房租、帳單、保險）"], "step", 300, 260),
    "d": (["變動支出額度", "＝實領－儲蓄－固定支出"], "step", 300, 360),
    "e": (["參考上個月的記帳", "把額度分給各類變動支出"], "step", 300, 460),
    "f": (["儲蓄＋固定支出", "＋各類變動預算＝實領？"], "decision", 300, 580),
    "g": (["月底：逐類比對", "實際與預算"], "step", 300, 710),
    "h": (["有超支的類別？"], "decision", 300, 830),
    "i": (["只處理那一類：調預算", "或改花法"], "step", 680, 830),
    "j": (["下個月照同樣步驟"], "end", 300, 950),
    "k": (["加總超過實領：", "回頭減某一類變動預算"], "step", 680, 580),
}
# from, to, label, route  route: v (straight), h (straight), loop (custom polyline)
EDGES = [
    ("a", "b", ""), ("b", "c", ""), ("c", "d", ""), ("d", "e", ""), ("e", "f", ""),
    ("f", "g", "是"), ("f", "k", "否"), ("g", "h", ""), ("h", "i", "是"), ("h", "j", "否"),
]
LOOPS = [  # polyline points, label
    ([(680, 555), (680, 460), (450, 460)], ""),       # k -> e
    ([(680, 855), (680, 950), (450, 950)], ""),       # i -> j
]


def box_edge(nid, toward):
    _, kind, cx, cy = NODES[nid]
    hw, hh = (170, 55) if kind == "decision" else (W, H - 20 if kind != "step" else H - 10)
    tx, ty = toward
    if abs(tx - cx) > abs(ty - cy):
        return (cx + hw if tx > cx else cx - hw, cy)
    return (cx, cy + hh if ty > cy else cy - hh)


def node_svg(nid):
    lines, kind, cx, cy = NODES[nid]
    if kind == "decision":
        pts = f"{cx},{cy-55} {cx+170},{cy} {cx},{cy+55} {cx-170},{cy}"
        shape = f'<polygon points="{pts}" fill="#FEF3C7" stroke="#B45309" stroke-width="2"/>'
    elif kind in ("start", "end"):
        shape = (f'<rect x="{cx-W}" y="{cy-30}" width="{2*W}" height="60" rx="30" '
                 f'fill="#DBEAFE" stroke="#1D4ED8" stroke-width="2"/>')
    else:
        shape = (f'<rect x="{cx-W}" y="{cy-40}" width="{2*W}" height="80" rx="8" '
                 f'fill="#FFFFFF" stroke="#374151" stroke-width="2"/>')
    y0 = cy - (len(lines) - 1) * 11 + 6
    text = "".join(
        f'<text x="{cx}" y="{y0 + i*22}" text-anchor="middle" font-size="{17 if i == 0 else 15}">{escape(t)}</text>'
        for i, t in enumerate(lines))
    return shape + text


def arrow(points, label=""):
    d = " ".join(f"{x},{y}" for x, y in points)
    out = f'<polyline points="{d}" fill="none" stroke="#374151" stroke-width="2" marker-end="url(#arr)"/>'
    if label:
        (x1, y1), (x2, y2) = points[0], points[1]
        out += (f'<text x="{(x1+x2)/2 + (12 if x1 == x2 else 0)}" y="{(y1+y2)/2 - (8 if y1 == y2 else -5)}" '
                f'font-size="16" fill="#B91C1C" font-weight="bold">{label}</text>')
    return out


def build():
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="860" height="1060" viewBox="0 0 860 1060" '
             f'font-family="{FONT}" fill="#111827">',
             '<defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" '
             'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#374151"/></marker></defs>',
             '<rect width="100%" height="100%" fill="#FFFFFF"/>',
             '<text x="30" y="26" font-size="15" fill="#6B7280">月預算怎麼做：先存再花</text>']
    for a, b, label in EDGES:
        pa, pb = NODES[a], NODES[b]
        parts.append(arrow([box_edge(a, (pb[2], pb[3])), box_edge(b, (pa[2], pa[3]))], label))
    for pts, label in LOOPS:
        parts.append(arrow(pts, label))
    parts += [node_svg(n) for n in NODES]
    parts.append("</svg>")
    return "\n".join(parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    out = os.path.abspath(ap.parse_args().out)
    try:
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "w", encoding="utf-8", newline="\n") as f:
            f.write(build())
    except OSError as e:
        print(f"[budget_flow] FAIL {e}")
        return 2
    print(f"[budget_flow] OK 輸出 {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
