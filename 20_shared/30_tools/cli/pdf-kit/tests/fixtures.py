"""fixtures.py - build fake PDFs for pdf-kit tests (text pages, fillable form, 1-page Chinese scanned image).
Usage: from fixtures import text_pdf, form_pdf, scan_pdf; or python fixtures.py <out_dir> (also writes scan_truth.txt)
Exit: 0 ok; 2 failure.
"""
import os
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont
from pypdf import PdfWriter
from pypdf.generic import (ArrayObject, DecodedStreamObject, DictionaryObject, FloatObject, NameObject,
                           NumberObject, TextStringObject)

SCAN_TITLE = "範例市中央區里民活動中心 設備維修報告"
SCAN_BODY = [
    "報告日期：2026 年 11 月 26 日，編號 EX-2026-1126-03。",
    "本次巡檢共查 4 項設備，其中冷氣主機壓縮機異音，",
    "已於 11 月 20 日更換軸承；投影機燈泡使用時數達 3,250 小時，",
    "建議於明年 1 月前更換。緊急照明燈 12 具中有 2 具電池老化，",
    "已列入下季採購。飲水機濾心依規定每 6 個月更換，",
    "上次更換為 2026 年 6 月 15 日，本月已完成。",
    "維修總金額新臺幣 18,640 元，由區公所年度預算支應。",
]
SCAN_TABLE = [
    ["項目", "數量", "單價", "小計"],
    ["壓縮機軸承", "1", "6,800", "6,800"],
    ["投影機燈泡", "1", "4,200", "4,200"],
    ["照明燈電池", "2", "1,370", "2,740"],
    ["飲水機濾心", "4", "1,225", "4,900"],
]


def scan_truth():
    rows = ["\t".join(r) for r in SCAN_TABLE]
    return "\n".join([SCAN_TITLE, *SCAN_BODY, *rows]) + "\n"


def _font_obj(w):
    return w._add_object(DictionaryObject({
        NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"), NameObject("/Encoding"): NameObject("/WinAnsiEncoding")}))


def _text_page(w, font, lines):
    page = w.add_blank_page(595, 842)
    page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})})
    ops = ["BT", "/F1 14 Tf", "72 770 Td", "18 TL"]
    for line in lines:
        ops.append("(" + line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)") + ") '")
    ops.append("ET")
    s = DecodedStreamObject()
    s.set_data("\n".join(ops).encode("latin-1"))
    page[NameObject("/Contents")] = w._add_object(s)
    return page


def text_pdf(path, pages, label="doc"):
    w = PdfWriter()
    font = _font_obj(w)
    for i in range(pages):
        _text_page(w, font, [f"{label} page {i + 1} of {pages}", "The quick brown fox jumps over the lazy dog."])
    with open(path, "wb") as f:
        w.write(f)
    return Path(path)


def _ap(w, data):
    s = DecodedStreamObject()
    s.set_data(data)
    s.update({NameObject("/Type"): NameObject("/XObject"), NameObject("/Subtype"): NameObject("/Form"),
              NameObject("/BBox"): ArrayObject([FloatObject(0), FloatObject(0), FloatObject(14), FloatObject(14)])})
    return w._add_object(s)


def form_pdf(path, text_fields=("name", "company", "phone", "amount"), checkbox="agree"):
    w = PdfWriter()
    font = _font_obj(w)
    page = _text_page(w, font, ["Application form"] + list(text_fields) + [checkbox])
    page_ref = page.indirect_reference
    annots, fields = ArrayObject(), ArrayObject()
    for i, name in enumerate(text_fields):
        y = 700 - i * 40
        ref = w._add_object(DictionaryObject({
            NameObject("/Type"): NameObject("/Annot"), NameObject("/Subtype"): NameObject("/Widget"),
            NameObject("/FT"): NameObject("/Tx"), NameObject("/T"): TextStringObject(name),
            NameObject("/Rect"): ArrayObject([FloatObject(180), FloatObject(y), FloatObject(480), FloatObject(y + 22)]),
            NameObject("/F"): NumberObject(4), NameObject("/DA"): TextStringObject("/Helv 11 Tf 0 g"),
            NameObject("/P"): page_ref}))
        annots.append(ref)
        fields.append(ref)
    y = 700 - len(text_fields) * 40
    cb = w._add_object(DictionaryObject({
        NameObject("/Type"): NameObject("/Annot"), NameObject("/Subtype"): NameObject("/Widget"),
        NameObject("/FT"): NameObject("/Btn"), NameObject("/T"): TextStringObject(checkbox),
        NameObject("/Rect"): ArrayObject([FloatObject(180), FloatObject(y), FloatObject(194), FloatObject(y + 14)]),
        NameObject("/F"): NumberObject(4), NameObject("/V"): NameObject("/Off"), NameObject("/AS"): NameObject("/Off"),
        NameObject("/AP"): DictionaryObject({NameObject("/N"): DictionaryObject({
            NameObject("/Yes"): _ap(w, b"0 g 2 2 10 10 re f"), NameObject("/Off"): _ap(w, b"")})}),
        NameObject("/P"): page_ref}))
    annots.append(cb)
    fields.append(cb)
    page[NameObject("/Annots")] = annots
    helv = _font_obj(w)
    w._root_object[NameObject("/AcroForm")] = DictionaryObject({
        NameObject("/Fields"): fields, NameObject("/DA"): TextStringObject("/Helv 0 Tf 0 g"),
        NameObject("/DR"): DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/Helv"): helv})})})
    with open(path, "wb") as f:
        w.write(f)
    return Path(path)


# F028 (L####): CJK font candidates on Windows, macOS, Linux; callers skip the scan fixture when none exists
CJK_FONTS_WIN = ("msjh.ttc", "mingliu.ttc", "kaiu.ttf")
CJK_FONTS_POSIX = (
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/Library/Fonts/Arial Unicode.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/google-noto-cjk/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
)


def cjk_font_path(windir=None, posix=CJK_FONTS_POSIX):
    windir = os.environ.get("WINDIR") if windir is None else windir
    cands = [Path(windir) / "Fonts" / n for n in CJK_FONTS_WIN] if windir else []
    cands += [Path(p) for p in posix]
    for p in cands:
        if p.is_file():
            return p
    raise FileNotFoundError("沒有中文字型（Windows msjh、mingliu、kaiu；macOS PingFang；Linux Noto Sans CJK、wqy）")


def _cjk_font(size):
    return ImageFont.truetype(str(cjk_font_path()), size)


def scan_image(dpi=200):
    k = dpi / 72
    W, H = int(595 * k), int(842 * k)
    img = Image.new("L", (W, H), 248)
    d = ImageDraw.Draw(img)
    title, body = _cjk_font(int(16 * k)), _cjk_font(int(11 * k))
    x, y = int(60 * k), int(70 * k)
    d.text((x, y), SCAN_TITLE, fill=25, font=title)
    y += int(36 * k)
    for line in SCAN_BODY:
        d.text((x, y), line, fill=25, font=body)
        y += int(20 * k)
    y += int(14 * k)
    cols = [0, 150, 220, 330, 440]
    rh = int(22 * k)
    for r, row in enumerate(SCAN_TABLE):
        for c, cell in enumerate(row):
            d.text((x + int((cols[c] + 6) * k), y + r * rh + int(4 * k)), cell, fill=25, font=body)
    for r in range(len(SCAN_TABLE) + 1):
        d.line([(x, y + r * rh), (x + int(cols[-1] * k), y + r * rh)], fill=40, width=2)
    for cx in cols:
        d.line([(x + int(cx * k), y), (x + int(cx * k), y + len(SCAN_TABLE) * rh)], fill=40, width=2)
    return img.rotate(0.6, fillcolor=248, resample=Image.BICUBIC).filter(ImageFilter.GaussianBlur(0.7))


def scan_pdf(path, dpi=200):
    scan_image(dpi).save(path, "PDF", resolution=dpi)
    return Path(path)


def main():
    out = Path(sys.argv[1]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    try:
        scan_pdf(out / "scan_zh.pdf")
        (out / "scan_truth.txt").write_text(scan_truth(), encoding="utf-8", newline="\n")
        text_pdf(out / "a.pdf", 2, "a")
        form_pdf(out / "form.pdf")
    except Exception as e:  # noqa: BLE001
        print(f"[pdf-kit-fixtures] FAIL {e}")
        return 2
    print(f"[pdf-kit-fixtures] OK {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
