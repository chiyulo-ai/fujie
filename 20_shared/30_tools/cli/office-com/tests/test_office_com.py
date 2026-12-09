"""test_office_com.py - office-com regression: xlsx recalc, docx tracked edits + author, arg refusals.
Usage: python -m pytest -p no:cacheprovider 20_shared/30_tools/cli/office-com/tests -q --tb=line
Exit: pytest codes. Office tests open private Excel/Word instances on tmp files only; they run only with
RUN_OFFICE_TESTS=1 (slow: 40-105s) and are skipped when Office COM is absent.
"""
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

TOOL_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOL_DIR))
import office_com  # noqa: E402

SCRIPT = TOOL_DIR / "office_com.py"


def _has_office():
    try:
        import winreg
        for progid in ("Excel.Application", "Word.Application"):
            winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, progid))
        import win32com.client  # noqa: F401
        return True
    except Exception:
        return False


# Opt-in like mic.test.mjs: real Excel/Word COM takes 40-105s, so the default run skips it with the reason.
RUN_OFFICE = os.environ.get("RUN_OFFICE_TESTS") == "1"
if not RUN_OFFICE:
    office = pytest.mark.skip(reason="需設 RUN_OFFICE_TESTS=1 才跑（真開 Excel、Word COM，40–105s）")
else:
    office = pytest.mark.skipif(not _has_office(), reason="Microsoft 365 COM not available")


def run(*args):
    p = subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True)
    return p.returncode, p.stdout.decode("utf-8", "replace") + p.stderr.decode("utf-8", "replace")


def make_xlsx(path):
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Data Sheet"
    ws.append(["item", "qty", "price", "amount"])
    for i in range(1, 6):
        ws.append([f"x{i}", i, 100 * i, f"=B{i + 1}*C{i + 1}"])
    ws["D7"] = "=SUM(D2:D6)"
    s2 = wb.create_sheet("Sum")
    s2["A1"] = "='Data Sheet'!D7*2"
    wb.save(path)


def make_docx(path):
    from docx import Document
    doc = Document()
    for runs in (["Contract (fake)"], ["Price: NT$ ", "1,000,000", " incl. tax."],
                 ["Deadline: 2026-12-", "31."], ["Subcontracting is allowed."]):
        p = doc.add_paragraph()
        for t in runs:
            p.add_run(t)
    doc.save(path)


EDITS = [["1,000,000", "1,200,000"], ["2026-12-31", "2027-01-31"],
         ["Subcontracting is allowed.", "Subcontracting is not allowed."]]


def office_procs():
    return office_com._pids("EXCEL.EXE") | office_com._pids("WINWORD.EXE")


def test_missing_author_refused(tmp_path):
    src = tmp_path / "in.docx"
    make_docx(src)
    edits = tmp_path / "e.json"
    edits.write_text(json.dumps(EDITS), encoding="utf-8")
    out = tmp_path / "out.docx"
    rc, text = run("docx-track", src, out, "--edits", edits, "--apply")
    assert rc == 1
    assert "[office-com] FAIL --author is required" in text
    assert not out.exists()


@pytest.mark.parametrize("blank", ["", "  "])
def test_blank_author_allowed_dry_run(tmp_path, blank):
    # L#### D4: user 2026-11-26 -> --author "" is accepted
    src = tmp_path / "in.docx"
    make_docx(src)
    edits = tmp_path / "e.json"
    edits.write_text(json.dumps(EDITS), encoding="utf-8")
    out = tmp_path / "out.docx"
    rc, text = run("docx-track", src, out, "--edits", edits, "--author", blank)
    assert rc == 0, text
    assert "author=(blank)" in text and not out.exists()


def test_set_author_blank(tmp_path):
    p = tmp_path / "a.docx"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("word/document.xml", '<w:ins w:author="Real Name"/><w:del w:author="Real Name"/>')
        z.writestr("docProps/core.xml", "<cp:lastModifiedBy>Real Name</cp:lastModifiedBy>")
    office_com.set_author(p, "")
    with zipfile.ZipFile(p) as z:
        assert z.read("word/document.xml") == b'<w:ins w:author=""/><w:del w:author=""/>'
        assert z.read("docProps/core.xml") == b"<cp:lastModifiedBy></cp:lastModifiedBy>"


@office
def test_docx_track_blank_author(tmp_path):
    procs = office_procs()
    src = tmp_path / "in.docx"
    make_docx(src)
    edits = tmp_path / "e.json"
    edits.write_text(json.dumps(EDITS), encoding="utf-8")
    out = tmp_path / "out.docx"
    rc, text = run("docx-track", src, out, "--edits", edits, "--author", "", "--apply")
    assert rc == 0, text
    rc, text = run("docx-check", out)
    assert rc == 0, text
    info = json.loads(next(l for l in text.splitlines() if l.startswith("{")))
    assert info["revisions"] == 6 and info["authors"] == [""]
    assert office_procs() <= procs


def test_docx_track_dry_run_writes_nothing(tmp_path):
    src = tmp_path / "in.docx"
    make_docx(src)
    edits = tmp_path / "e.json"
    edits.write_text(json.dumps(EDITS), encoding="utf-8")
    out = tmp_path / "out.docx"
    before = sorted(p.name for p in tmp_path.iterdir())
    rc, text = run("docx-track", src, out, "--edits", edits, "--author", "Tester")
    assert rc == 0 and "SKIP dry-run" in text
    assert sorted(p.name for p in tmp_path.iterdir()) == before


def test_set_author_rewrites_all_parts(tmp_path):
    p = tmp_path / "a.docx"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("word/document.xml", '<w:ins w:id="1" w:author="Real Name" w:date="x"/>'
                                        '<w:del w:author="Real Name"/>')
        z.writestr("word/people.xml", '<w15:person w15:author="Real Name">'
                                      '<w15:presenceInfo w15:providerId="AD" w15:userId="u@x"/></w15:person>')
        z.writestr("docProps/core.xml", "<cp:lastModifiedBy>Real Name</cp:lastModifiedBy>")
    office_com.set_author(p, "A&B")
    with zipfile.ZipFile(p) as z:
        blob = b"".join(z.read(n) for n in z.namelist())
    assert b"Real Name" not in blob and b"presenceInfo" not in blob
    assert blob.count(b"A&amp;B") == 4


def test_set_author_keeps_existing_reviewers(tmp_path):
    p = tmp_path / "a.docx"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("word/document.xml", '<w:ins w:author="Other Reviewer"/><w:del w:author="New One"/>')
    office_com.set_author(p, "Me", keep={b"Other Reviewer"})
    with zipfile.ZipFile(p) as z:
        xml = z.read("word/document.xml")
    assert xml == b'<w:ins w:author="Other Reviewer"/><w:del w:author="Me"/>'


@office
def test_xlsx_recalc_fills_cached_values(tmp_path):
    procs = office_procs()
    x = tmp_path / "t.xlsx"
    make_xlsx(x)
    assert len(office_com.scan_errors(x)["no_cached_value"]) == 7
    rc, text = run("xlsx-recalc", x)
    assert rc == 0 and "SKIP dry-run" in text
    rc, text = run("xlsx-recalc", x, "--apply")
    assert rc == 0, text
    rep = json.loads(next(l for l in text.splitlines() if l.startswith("{")))
    assert rep["total_formulas"] == 7 and rep["total_errors"] == 0 and rep["no_cached_value"] == []
    from openpyxl import load_workbook
    v = load_workbook(x, data_only=True)
    assert v["Data Sheet"]["D7"].value == 5500 and v["Sum"]["A1"].value == 11000
    assert load_workbook(x)["Data Sheet"]["D7"].value == "=SUM(D2:D6)"
    assert office_procs() <= procs


# Word's default revision author (signed-in account) as Word itself writes it into w:author:
# a tracked insertion in an unsaved blank document, read back via Document.WordOpenXML.
# Nothing is saved; the value travels only through the captured stdout pipe.
_DEFAULT_AUTHOR_SNIPPET = (
    "import re, sys; sys.path.insert(0, sys.argv[1]); import office_com\n"
    "o = office_com._Office('Word.Application', 'WINWORD.EXE')\n"
    "with o as app:\n"
    "    d = app.Documents.Add()\n"
    "    d.TrackRevisions = True\n"
    "    d.Content.InsertAfter('probe')\n"
    "    xml = d.WordOpenXML\n"
    "    d.Close(SaveChanges=0)\n"
    "a = sorted(set(re.findall(r'w:author=\"([^\"]*)\"', xml)))\n"
    "sys.stdout.buffer.write(a[0].encode('utf-8') if len(a) == 1 else b'')\n")


def _word_default_author():
    """Raw (XML-escaped) w:author Word writes when no author is forced; memory only."""
    p = subprocess.run([sys.executable, "-c", _DEFAULT_AUTHOR_SNIPPET, str(TOOL_DIR)], capture_output=True)
    if p.returncode != 0 or not p.stdout:
        pytest.fail(f"cannot read Word default w:author (rc={p.returncode}); leak check not possible")
    return p.stdout


@office
def test_docx_track_revisions_and_author(tmp_path):
    procs = office_procs()
    src = tmp_path / "in.docx"
    make_docx(src)
    edits = tmp_path / "e.json"
    edits.write_text(json.dumps(EDITS), encoding="utf-8")
    out = tmp_path / "out.docx"
    rc, text = run("docx-track", src, out, "--edits", edits, "--author", "Reviewer-T", "--apply")
    assert rc == 0, text
    # subprocess: in-process Word.Quit raises a handled RPC_E 0x800706be that pytest's faulthandler dumps
    rc, text = run("docx-check", out)
    assert rc == 0, text
    info = json.loads(next(l for l in text.splitlines() if l.startswith("{")))
    assert info["revisions"] == 6 and info["authors"] == ["Reviewer-T"]
    with zipfile.ZipFile(out) as z:
        parts = {n: z.read(n) for n in z.namelist() if n.endswith(".xml")}
    import re
    authors = {m for b in parts.values() for m in re.findall(rb'(?:w|w15):author="([^"]*)"', b)}
    assert authors == {b"Reviewer-T"}
    core = parts["docProps/core.xml"]
    last_mod = re.search(rb"<cp:lastModifiedBy>([^<]*)</cp:lastModifiedBy>", core)
    creator = re.search(rb"<dc:creator>([^<]*)</dc:creator>", core)
    with zipfile.ZipFile(src) as z:
        src_creator = re.search(rb"<dc:creator>([^<]*)</dc:creator>", z.read("docProps/core.xml"))
    # set_author rewrites lastModifiedBy; dc:creator is left as in the source file.
    assert last_mod and last_mod.group(1) == b"Reviewer-T"
    assert creator and src_creator and creator.group(1) == src_creator.group(1)
    signed_in = _word_default_author()
    assert signed_in != b"Reviewer-T", "default author equals the forced name; leak check not meaningful"
    # booleans only, so pytest's assertion rewriting never prints the name
    core_clean = last_mod.group(1) != signed_in and creator.group(1) != signed_in
    assert core_clean, "signed-in name in core.xml (value not shown)"
    leaked = [n for n, b in parts.items() if signed_in in b]
    assert leaked == [], "signed-in name found in parts (value not shown)"
    assert office_procs() <= procs
