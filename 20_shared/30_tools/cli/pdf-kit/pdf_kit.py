"""pdf_kit.py
Purpose: PDF info (pages, text or scanned, form), merge, split, form list/fill, text, page images. pypdf + pypdfium2 only.
Usage: python pdf_kit.py info <in.pdf> | text <in.pdf> [--out out.txt] [--apply] | form-list <in.pdf>
       python pdf_kit.py merge <out.pdf> <in1.pdf> <in2.pdf> ... [--apply]
       python pdf_kit.py split <in.pdf> <out_dir> --ranges 1-3,4,5-9 [--apply]
       python pdf_kit.py form-fill <in.pdf> <out.pdf> --values values.json [--apply]
       python pdf_kit.py to-images <in.pdf> <out_dir> [--pages 1-5] [--dpi 150] [--max-px 1600] [--tiles 1] [--apply]
Exit codes: 0 ok (incl. dry run); 1 refused before writing (bad args, missing file, unknown field, bad range); 2 failure (read/write error, page count or read-back mismatch).
"""
import argparse
import json
import logging
import sys
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from pypdf.generic import BooleanObject, NameObject

TOOL = "pdf-kit"
TEXT_MIN_CHARS = 20  # a page with fewer extracted chars than this counts as having no text layer


class Refused(Exception):
    pass


def say(level, msg):
    print(f"[{TOOL}] {level} {msg}")


def emit(obj):
    print(json.dumps(obj, ensure_ascii=False))


def abspath(p):
    path = Path(p)
    if not path.is_absolute():
        path = path.resolve()
        say("OK", f"路徑 {p} → {path}")
    return path


def need_file(p):
    path = abspath(p)
    if not path.is_file():
        raise Refused(f"找不到檔案 {path}")
    return path


def parse_ranges(spec, total):
    """'1-3,5' -> [[0,1,2],[4]] (1-based input, 0-based output)."""
    groups = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        a, _, b = part.partition("-")
        try:
            lo, hi = int(a), int(b or a)
        except ValueError:
            raise Refused(f"頁碼範圍看不懂：{part}")
        if not 1 <= lo <= hi <= total:
            raise Refused(f"頁碼範圍超出 1–{total}：{part}")
        groups.append(list(range(lo - 1, hi)))
    if not groups:
        raise Refused("沒有頁碼範圍")
    return groups


def page_has_image(page):
    try:
        xobj = page["/Resources"].get_object().get("/XObject")
    except (KeyError, AttributeError):
        return False
    if not xobj:
        return False
    return any(x.get_object().get("/Subtype") == "/Image" for x in xobj.get_object().values())


def page_kinds(reader):
    out = []
    for i, page in enumerate(reader.pages):
        chars = len("".join((page.extract_text() or "").split()))
        img = page_has_image(page)
        kind = "text" if chars >= TEXT_MIN_CHARS else ("scanned" if img else "empty")
        out.append({"page": i + 1, "kind": kind, "text_chars": chars, "image": img})
    return out


def doc_kind(pages):
    kinds = {p["kind"] for p in pages} - {"empty"}
    if not kinds:
        return "empty"
    return kinds.pop() if len(kinds) == 1 else "mixed"


def cmd_info(a):
    src = need_file(a.input)
    r = PdfReader(src)
    if r.is_encrypted and not r.decrypt(""):
        say("WARN", f"加密檔，要密碼：{src}")
        emit({"file": str(src), "pages": None, "kind": None, "encrypted": True})
        return 0
    pages = page_kinds(r)
    fields = r.get_fields() or {}
    res = {"file": str(src), "pages": len(r.pages), "kind": doc_kind(pages), "form_fields": len(fields),
           "encrypted": r.is_encrypted, "per_page": pages}
    say("OK", f"{len(r.pages)} 頁，{res['kind']}，表單欄位 {len(fields)}")
    emit(res)
    return 0


def cmd_text(a):
    src = need_file(a.input)
    r = PdfReader(src)
    parts = [f"=== page {i + 1} ===\n{(p.extract_text() or '').strip()}\n" for i, p in enumerate(r.pages)]
    text = "\n".join(parts)
    empty = [i + 1 for i, p in enumerate(page_kinds(r)) if p["kind"] != "text"]
    if empty:
        say("WARN", f"沒有文字層的頁（要轉圖讀）：{empty}")
    if not a.out:
        print(text)
        return 0
    out = abspath(a.out)
    if not a.apply:
        say("OK", f"乾跑：會寫 {out}（{len(text)} 字），加 --apply 才寫")
        return 0
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8", newline="\n")
    say("OK", f"已寫 {out}（{len(text)} 字）")
    return 0


def cmd_merge(a):
    out = abspath(a.output)
    srcs = [need_file(p) for p in a.inputs]
    if out in srcs:
        raise Refused("輸出檔不能是輸入檔之一")
    counts = [len(PdfReader(s).pages) for s in srcs]
    expect = sum(counts)
    plan = [{"file": str(s), "pages": c} for s, c in zip(srcs, counts)]
    if not a.apply:
        say("OK", f"乾跑：{len(srcs)} 檔共 {expect} 頁 → {out}，加 --apply 才寫")
        emit({"output": str(out), "expect_pages": expect, "inputs": plan})
        return 0
    w = PdfWriter()
    for s in srcs:
        w.append(str(s))
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "wb") as f:
        w.write(f)
    got = len(PdfReader(out).pages)
    emit({"output": str(out), "expect_pages": expect, "got_pages": got, "inputs": plan})
    if got != expect:
        say("FAIL", f"頁數不符：預期 {expect}，實得 {got}")
        return 2
    say("OK", f"已合併 {out}，{got} 頁，核對相符")
    return 0


def cmd_split(a):
    src = need_file(a.input)
    outdir = abspath(a.out_dir)
    r = PdfReader(src)
    groups = parse_ranges(a.ranges, len(r.pages))
    plan = []
    for g in groups:
        tag = f"p{g[0] + 1}" if len(g) == 1 else f"p{g[0] + 1}-{g[-1] + 1}"
        plan.append({"file": str(outdir / f"{src.stem}_{tag}.pdf"), "pages": len(g), "range": tag})
    if not a.apply:
        say("OK", f"乾跑：會切成 {len(plan)} 檔到 {outdir}，加 --apply 才寫")
        emit({"source_pages": len(r.pages), "outputs": plan})
        return 0
    outdir.mkdir(parents=True, exist_ok=True)
    bad = []
    for g, item in zip(groups, plan):
        w = PdfWriter()
        for i in g:
            w.add_page(r.pages[i])
        with open(item["file"], "wb") as f:
            w.write(f)
        item["got_pages"] = len(PdfReader(item["file"]).pages)
        if item["got_pages"] != item["pages"]:
            bad.append(item["file"])
    emit({"source_pages": len(r.pages), "outputs": plan})
    if bad:
        say("FAIL", f"頁數不符：{bad}")
        return 2
    say("OK", f"已切成 {len(plan)} 檔，各檔頁數核對相符")
    return 0


def field_list(r):
    pages = {}
    for pi, page in enumerate(r.pages):
        for annot in page.get("/Annots") or []:
            obj = annot.get_object()
            name = obj.get("/T") or (obj.get("/Parent") and obj["/Parent"].get_object().get("/T"))
            if name is not None:
                pages.setdefault(str(name), pi + 1)
    out = []
    for name, f in (r.get_fields() or {}).items():
        item = {"name": name, "type": str(f.get("/FT", "")), "value": f.get("/V"), "page": pages.get(name)}
        states = f.get("/_States_")
        if states:
            item["states"] = [str(s) for s in states]
        opts = f.get("/Opt")
        if opts:
            item["options"] = [str(o[0] if isinstance(o, list) else o) for o in opts]
        if item["value"] is not None:
            item["value"] = str(item["value"])
        out.append(item)
    return out


def cmd_form_list(a):
    src = need_file(a.input)
    fields = field_list(PdfReader(src))
    say("OK" if fields else "WARN", f"{len(fields)} 個可填欄位" + ("" if fields else "（不可填表單，本工具不處理）"))
    emit(fields)
    return 0


def cmd_form_fill(a):
    src = need_file(a.input)
    out = abspath(a.output)
    if out == src:
        raise Refused("輸出檔不能是輸入檔")
    vals_path = need_file(a.values)
    values = json.loads(vals_path.read_text(encoding="utf-8"))
    if not isinstance(values, dict):
        raise Refused("values.json 要是 {欄位名: 值}")
    fields = {f["name"]: f for f in field_list(PdfReader(src))}
    unknown = [k for k in values if k not in fields]
    if unknown:
        raise Refused(f"沒有這些欄位：{unknown}；先跑 form-list")
    for k, v in values.items():
        allowed = fields[k].get("states") or fields[k].get("options")
        if allowed and str(v) not in allowed:
            raise Refused(f"欄位 {k} 的值 {v} 不在可選值 {allowed}")
    if not a.apply:
        say("OK", f"乾跑：會填 {len(values)} 欄 → {out}，加 --apply 才寫")
        emit({"output": str(out), "values": values})
        return 0
    # pypdf warns on CJK values; appearance is left to the viewer via NeedAppearances
    logging.getLogger("pypdf").setLevel(logging.ERROR)
    w = PdfWriter(clone_from=str(src))
    for page in w.pages:
        w.update_page_form_field_values(page, {k: str(v) for k, v in values.items()}, auto_regenerate=False)
    w._root_object["/AcroForm"][NameObject("/NeedAppearances")] = BooleanObject(True)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "wb") as f:
        w.write(f)
    back = {f["name"]: f["value"] for f in field_list(PdfReader(out))}
    diff = {k: {"want": str(v), "got": back.get(k)} for k, v in values.items() if back.get(k) != str(v)}
    emit({"output": str(out), "filled": len(values), "mismatch": diff})
    if diff:
        say("FAIL", f"讀回不符 {len(diff)} 欄")
        return 2
    say("OK", f"已填 {len(values)} 欄，讀回核對相符：{out}")
    return 0


def cmd_to_images(a):
    import pypdfium2 as pdfium

    src = need_file(a.input)
    outdir = abspath(a.out_dir)
    if a.tiles < 1 or a.dpi < 36 or a.max_px < 200:
        raise Refused("--tiles ≥ 1、--dpi ≥ 36、--max-px ≥ 200")
    doc = pdfium.PdfDocument(str(src))
    total = len(doc)
    idx = [i for g in parse_ranges(a.pages or f"1-{total}", total) for i in g]
    names = []
    for i in idx:
        for t in range(a.tiles):
            names.append(outdir / (f"p{i + 1:03d}.png" if a.tiles == 1 else f"p{i + 1:03d}_{t + 1}.png"))
    if not a.apply:
        say("OK", f"乾跑：{len(idx)} 頁 → {len(names)} 張圖到 {outdir}（{a.dpi} dpi，長邊 ≤ {a.max_px}px），加 --apply 才寫")
        emit({"pages": [i + 1 for i in idx], "images": [str(n) for n in names]})
        doc.close()
        return 0
    outdir.mkdir(parents=True, exist_ok=True)
    made = []
    n = 0
    for i in idx:
        img = doc[i].render(scale=a.dpi / 72).to_pil()
        w, h = img.size
        step = h / a.tiles
        overlap = int(step * 0.05) if a.tiles > 1 else 0
        for t in range(a.tiles):
            top, bot = max(0, int(t * step) - overlap), min(h, int((t + 1) * step) + overlap)
            tile = img.crop((0, top, w, bot))
            if max(tile.size) > a.max_px:
                k = a.max_px / max(tile.size)
                tile = tile.resize((max(1, int(tile.width * k)), max(1, int(tile.height * k))))
            tile.save(names[n])
            made.append({"page": i + 1, "file": str(names[n]), "size": list(tile.size)})
            n += 1
    doc.close()
    emit({"images": made})
    say("OK", f"已出 {len(made)} 張圖到 {outdir}")
    return 0


def build_parser():
    p = argparse.ArgumentParser(prog="pdf_kit.py", description="PDF 工具（pypdf＋pypdfium2）")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("info"); s.add_argument("input"); s.set_defaults(fn=cmd_info)
    s = sub.add_parser("text"); s.add_argument("input"); s.add_argument("--out"); s.add_argument("--apply", action="store_true"); s.set_defaults(fn=cmd_text)
    s = sub.add_parser("merge"); s.add_argument("output"); s.add_argument("inputs", nargs="+"); s.add_argument("--apply", action="store_true"); s.set_defaults(fn=cmd_merge)
    s = sub.add_parser("split"); s.add_argument("input"); s.add_argument("out_dir"); s.add_argument("--ranges", required=True); s.add_argument("--apply", action="store_true"); s.set_defaults(fn=cmd_split)
    s = sub.add_parser("form-list"); s.add_argument("input"); s.set_defaults(fn=cmd_form_list)
    s = sub.add_parser("form-fill"); s.add_argument("input"); s.add_argument("output"); s.add_argument("--values", required=True); s.add_argument("--apply", action="store_true"); s.set_defaults(fn=cmd_form_fill)
    s = sub.add_parser("to-images"); s.add_argument("input"); s.add_argument("out_dir"); s.add_argument("--pages")
    s.add_argument("--dpi", type=int, default=150); s.add_argument("--max-px", type=int, default=1600); s.add_argument("--tiles", type=int, default=1)
    s.add_argument("--apply", action="store_true"); s.set_defaults(fn=cmd_to_images)
    return p


def main(argv=None):
    try:
        a = build_parser().parse_args(argv)
    except SystemExit as e:
        return 0 if e.code == 0 else 1
    try:
        return a.fn(a)
    except Refused as e:
        say("FAIL", f"拒絕，未寫檔：{e}")
        return 1
    except Exception as e:  # noqa: BLE001 - report any library error as mid-way failure
        say("FAIL", f"{type(e).__name__}: {e}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
