"""test_pdf_kit.py - regression tests for pdf_kit.py; all fixtures are built in pytest tmp_path.
Usage: python -m pytest -p no:cacheprovider 20_shared/30_tools/cli/pdf-kit/tests -q --tb=line
Exit: pytest exit codes (0 all passed).
"""
import json
import sys
from pathlib import Path

import pytest
from pypdf import PdfReader

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import fixtures  # noqa: E402
import pdf_kit  # noqa: E402


def run(capsys, *args):
    code = pdf_kit.main([str(a) for a in args])
    out = capsys.readouterr().out
    js = [json.loads(l) for l in out.splitlines() if l[:1] in ("[", "{") and not l.startswith("[pdf-kit]")]
    return code, out, (js[-1] if js else None)


def snapshot(d):
    return {p: p.stat().st_mtime_ns for p in Path(d).rglob("*")}


class Docs(dict):
    """F028 (L####): without a CJK font only tests that use docs['scan'] skip; the rest still run."""
    def __missing__(self, key):
        if key == "scan":
            pytest.skip("沒有中文字型，跳過掃描檔測試")
        raise KeyError(key)


@pytest.fixture
def docs(tmp_path):
    d = Docs({
        "a": fixtures.text_pdf(tmp_path / "a.pdf", 2, "a"),
        "b": fixtures.text_pdf(tmp_path / "b.pdf", 3, "b"),
        "c": fixtures.text_pdf(tmp_path / "c.pdf", 4, "c"),
        "form": fixtures.form_pdf(tmp_path / "form.pdf"),
        "dir": tmp_path,
    })
    try:
        d["scan"] = fixtures.scan_pdf(tmp_path / "scan.pdf")
    except FileNotFoundError:
        pass
    return d


def test_info_text_vs_scanned(capsys, docs):
    code, out, res = run(capsys, "info", docs["a"])
    assert code == 0 and res["kind"] == "text" and res["pages"] == 2 and res["form_fields"] == 0
    code, out, res = run(capsys, "info", docs["scan"])
    assert code == 0 and res["kind"] == "scanned" and res["pages"] == 1
    assert res["per_page"][0]["image"] is True and res["per_page"][0]["text_chars"] < pdf_kit.TEXT_MIN_CHARS
    code, out, res = run(capsys, "info", docs["form"])
    assert res["form_fields"] == 5


def test_merge_page_count_and_order(capsys, docs):
    out_pdf = docs["dir"] / "out" / "merged.pdf"
    code, out, res = run(capsys, "merge", out_pdf, docs["a"], docs["b"], docs["c"], "--apply")
    assert code == 0 and res["got_pages"] == res["expect_pages"] == 9
    r = PdfReader(out_pdf)
    firsts = [r.pages[i].extract_text().split("\n")[0] for i in (0, 2, 5, 8)]
    assert firsts == ["a page 1 of 2", "b page 1 of 3", "c page 1 of 4", "c page 4 of 4"]


def test_split_ranges_page_count(capsys, docs):
    outdir = docs["dir"] / "parts"
    code, out, res = run(capsys, "split", docs["c"], outdir, "--ranges", "1-2,3,4", "--apply")
    assert code == 0
    assert [o["got_pages"] for o in res["outputs"]] == [2, 1, 1]
    assert sorted(p.name for p in outdir.iterdir()) == ["c_p1-2.pdf", "c_p3.pdf", "c_p4.pdf"]


def test_split_bad_range_refused(capsys, docs):
    code, out, _ = run(capsys, "split", docs["a"], docs["dir"] / "x", "--ranges", "1-5", "--apply")
    assert code == 1 and "超出" in out and not (docs["dir"] / "x").exists()


def test_form_list_then_fill_read_back(capsys, docs):
    code, out, fields = run(capsys, "form-list", docs["form"])
    names = {f["name"]: f for f in fields}
    assert set(names) == {"name", "company", "phone", "amount", "agree"}
    assert "/Yes" in names["agree"]["states"] and names["name"]["page"] == 1
    vals = docs["dir"] / "values.json"
    want = {"name": "林小明", "company": "測試有限公司", "phone": "07-1234567", "amount": "18,640", "agree": "/Yes"}
    vals.write_text(json.dumps(want, ensure_ascii=False), encoding="utf-8")
    out_pdf = docs["dir"] / "filled.pdf"
    code, out, res = run(capsys, "form-fill", docs["form"], out_pdf, "--values", vals, "--apply")
    assert code == 0 and res["mismatch"] == {}
    back = {k: str(v.get("/V")) for k, v in PdfReader(out_pdf).get_fields().items()}
    assert back == want


def test_form_fill_unknown_field_refused(capsys, docs):
    vals = docs["dir"] / "bad.json"
    vals.write_text('{"nope": "x"}', encoding="utf-8")
    out_pdf = docs["dir"] / "filled.pdf"
    code, out, _ = run(capsys, "form-fill", docs["form"], out_pdf, "--values", vals, "--apply")
    assert code == 1 and "nope" in out and not out_pdf.exists()


def test_dry_run_writes_nothing(capsys, docs):
    d = docs["dir"]
    vals = d / "values.json"
    vals.write_text('{"name": "x"}', encoding="utf-8")
    before = snapshot(d)
    assert run(capsys, "merge", d / "m.pdf", docs["a"], docs["b"])[0] == 0
    assert run(capsys, "split", docs["c"], d / "parts", "--ranges", "1,2")[0] == 0
    assert run(capsys, "form-fill", docs["form"], d / "f.pdf", "--values", vals)[0] == 0
    assert run(capsys, "to-images", docs["scan"], d / "img")[0] == 0
    assert run(capsys, "text", docs["a"], "--out", d / "a.txt")[0] == 0
    assert snapshot(d) == before


def test_to_images_size_and_tiles(capsys, docs):
    outdir = docs["dir"] / "img"
    code, out, res = run(capsys, "to-images", docs["scan"], outdir, "--dpi", "150", "--apply")
    assert code == 0 and len(res["images"]) == 1
    from PIL import Image
    with Image.open(outdir / "p001.png") as im:
        assert max(im.size) <= 1600 and im.size[1] > im.size[0]
    code, out, res = run(capsys, "to-images", docs["scan"], outdir, "--tiles", "2", "--apply")
    assert code == 0 and [Path(i["file"]).name for i in res["images"]] == ["p001_1.png", "p001_2.png"]


def test_text_extract_and_warn_scanned(capsys, docs):
    out_txt = docs["dir"] / "a.txt"
    code, out, _ = run(capsys, "text", docs["a"], "--out", out_txt, "--apply")
    assert code == 0 and "a page 2 of 2" in out_txt.read_text(encoding="utf-8")
    code, out, _ = run(capsys, "text", docs["scan"])
    assert code == 0 and "WARN" in out


def test_missing_file_refused(capsys, docs):
    code, out, _ = run(capsys, "info", docs["dir"] / "none.pdf")
    assert code == 1 and "找不到" in out


def test_info_encrypted_reports_without_crash(capsys, docs):
    from pypdf import PdfWriter
    w = PdfWriter(clone_from=str(docs["a"]))
    w.encrypt(user_password="pw", algorithm="RC4-128")
    enc = docs["dir"] / "enc.pdf"
    with open(enc, "wb") as f:
        w.write(f)
    code, out, res = run(capsys, "info", enc)
    assert code == 0 and res["encrypted"] is True and res["pages"] is None


def test_fixed_constants():
    assert pdf_kit.TEXT_MIN_CHARS == 20
    p = pdf_kit.build_parser().parse_args(["to-images", "x.pdf", "o"])
    assert (p.dpi, p.max_px, p.tiles, p.apply) == (150, 1600, 1, False)


def test_cjk_font_search_cross_platform(tmp_path):
    """F028 (L####): no WINDIR -> POSIX candidates; none found -> FileNotFoundError (scan tests skip, others run)."""
    f = tmp_path / "NotoSansCJK-Regular.ttc"
    with pytest.raises(FileNotFoundError):
        fixtures.cjk_font_path(windir="", posix=(str(f),))
    f.write_bytes(b"x")
    assert fixtures.cjk_font_path(windir="", posix=(str(f),)) == f
    d = Docs({})
    with pytest.raises(pytest.skip.Exception):
        d["scan"]
