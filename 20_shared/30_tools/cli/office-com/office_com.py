"""office_com.py Purpose: recalc xlsx, check docx, make tracked edits in docx with local Microsoft 365 via COM (no LibreOffice).
Usage: python office_com.py xlsx-recalc <file.xlsx> [--apply] [--pdf out.pdf]
       python office_com.py docx-check <file.docx> [--pdf out.pdf]
       python office_com.py docx-track <in.docx> <out.docx> --edits edits.json --author <name|""> [--apply]
Exit codes: 0 ok; 1 refused before touching files (bad args, missing --author) or formula errors / no cached values; 2 failure (COM error, edit text not found).
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

TOOL = "office-com"
EXCEL_ERRORS = ["#VALUE!", "#DIV/0!", "#REF!", "#NAME?", "#NULL!", "#NUM!", "#N/A"]
WD_FORMAT_DOCX = 16
WD_EXPORT_PDF = 17
XL_TYPE_PDF = 0


def say(level, msg):
    print(f"[{TOOL}] {level} {msg}")


def _pids(name):
    out = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {name}", "/FO", "CSV", "/NH"],
                         capture_output=True).stdout.decode("mbcs", "replace")
    return {int(l.split('","')[1]) for l in out.splitlines() if l.startswith('"')}


def _settle(name, before, own):
    """Wait for our own Office process to exit; kill only it (never pre-existing ones)."""
    left = set()
    for _ in range(20):
        left = (own - before) & _pids(name)
        if not left:
            return []
        time.sleep(0.5)
    for p in left:
        subprocess.run(["taskkill", "/PID", str(p), "/F"], capture_output=True)
    return sorted(left)


class _Office:
    """DispatchEx a private instance; on exit Quit it and reap only the PIDs it added."""

    def __init__(self, progid, exe):
        self.progid, self.exe, self.killed = progid, exe, []

    def __enter__(self):
        import pythoncom
        import win32com.client as wc
        self.before = _pids(self.exe)
        pythoncom.CoInitialize()
        self.app = wc.DispatchEx(self.progid)
        self.own = _pids(self.exe) - self.before
        self.app.Visible = False
        self.app.DisplayAlerts = 0
        return self.app

    def __exit__(self, *exc):
        import pythoncom
        try:
            self.app.Quit()
        finally:
            del self.app
            pythoncom.CoUninitialize()
            self.killed = _settle(self.exe, self.before, self.own)
        return False


def scan_errors(path):
    from openpyxl import load_workbook
    f_wb = load_workbook(path)
    v_wb = load_workbook(path, data_only=True)
    total, errs, empty = 0, {}, []
    for ws in f_wb.worksheets:
        vs = v_wb[ws.title]
        for row in ws.iter_rows():
            for c in row:
                if isinstance(c.value, str) and c.value.startswith("="):
                    total += 1
                    v = vs[c.coordinate].value
                    if v is None:
                        empty.append(f"{ws.title}!{c.coordinate}")
                    elif isinstance(v, str) and v in EXCEL_ERRORS:
                        errs.setdefault(v, []).append(f"{ws.title}!{c.coordinate}")
    n = sum(map(len, errs.values()))
    return {"status": "errors_found" if n else "success", "total_formulas": total,
            "total_errors": n, "error_summary": errs, "no_cached_value": empty}


def xlsx_recalc(path, pdf=None):
    office = _Office("Excel.Application", "EXCEL.EXE")
    with office as app:
        app.AskToUpdateLinks = False
        app.EnableEvents = False
        wb = app.Workbooks.Open(str(path), UpdateLinks=0, ReadOnly=False, AddToMru=False)
        app.CalculateFull()
        wb.Save()
        if pdf:
            wb.ExportAsFixedFormat(XL_TYPE_PDF, str(pdf))
        wb.Close(SaveChanges=False)
    return office.killed


def docx_check(path, pdf=None):
    office = _Office("Word.Application", "WINWORD.EXE")
    with office as app:
        doc = app.Documents.Open(str(path), ReadOnly=True, AddToRecentFiles=False,
                                 ConfirmConversions=False, OpenAndRepair=False)
        revs = doc.Revisions
        info = {"revisions": revs.Count,
                "authors": sorted({revs.Item(i).Author for i in range(1, revs.Count + 1)}),
                "pages": doc.ComputeStatistics(2)}
        if pdf:
            doc.ExportAsFixedFormat(str(pdf), WD_EXPORT_PDF)
        doc.Close(SaveChanges=0)
    info["leftover_killed"] = office.killed
    return info


def load_edits(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    edits = []
    for e in data:
        old, new = (e["old"], e["new"]) if isinstance(e, dict) else (e[0], e[1])
        if not isinstance(old, str) or not isinstance(new, str) or not old:
            raise ValueError(f"bad edit entry: {e!r}")
        edits.append((old, new))
    return edits


def docx_track(src, dst, edits, author):
    """Copy src to dst, apply edits as tracked revisions in Word, then force revision author."""
    keep = doc_authors(src)
    shutil.copyfile(src, dst)
    miss = []
    office = _Office("Word.Application", "WINWORD.EXE")
    with office as app:
        doc = app.Documents.Open(str(dst), AddToRecentFiles=False)
        doc.TrackRevisions = True
        for old, new in edits:
            f = doc.Content.Find
            # Late-bound Find.Execute silently drops named args: keep positional.
            # FindText, MatchCase, WholeWord, Wildcards, SoundsLike, AllForms, Forward,
            # Wrap(0=stop), Format, ReplaceWith, Replace(1=one)
            if f.Execute(old, True, False, False, False, False, True, 0, False, new, 1) is not True:
                miss.append(old)
        doc.SaveAs2(str(dst), FileFormat=WD_FORMAT_DOCX)
        doc.Close(SaveChanges=0)
    set_author(dst, author, keep)
    return miss, office.killed


_AUTHOR_RX = re.compile(rb'(\b(?:w|w15):author=")([^"]*)(")')
_LASTMOD_RX = re.compile(rb'(<cp:lastModifiedBy>)[^<]*(</cp:lastModifiedBy>)')
_PRESENCE_RX = re.compile(rb'<w15:presenceInfo\b[^>]*/>')


def doc_authors(path):
    """Raw (XML-escaped) author attribute values already in a package."""
    with zipfile.ZipFile(path) as z:
        return {m.group(2) for n in z.namelist() if n.endswith(".xml")
                for m in _AUTHOR_RX.finditer(z.read(n))}


def set_author(path, author, keep=frozenset()):
    """Rewrite revision/comment authors (except those in `keep`), lastModifiedBy and presence info.

    Word takes the author from the signed-in Office account, not app.UserName, so it is
    replaced in the saved package instead of changing the user's Word options. `keep`
    holds authors that were already in the original file (other reviewers' revisions).
    """
    val = (author.replace("&", "&amp;").replace("<", "&lt;").replace('"', "&quot;")).encode("utf-8")

    def sub_author(m):
        return m.group(0) if m.group(2) in keep else m.group(1) + val + m.group(3)

    path = Path(path)
    fd, tmp = tempfile.mkstemp(suffix=".docx", dir=path.parent)
    try:
        with open(fd, "wb") as fh, zipfile.ZipFile(path) as zin, zipfile.ZipFile(fh, "w") as zout:
            for info in zin.infolist():
                data = zin.read(info.filename)
                if info.filename.endswith(".xml"):
                    data = _AUTHOR_RX.sub(sub_author, data)
                    data = _LASTMOD_RX.sub(lambda m: m.group(1) + val + m.group(2), data)
                    data = _PRESENCE_RX.sub(b"", data)
                zout.writestr(info, data)
        Path(tmp).replace(path)
    finally:
        Path(tmp).unlink(missing_ok=True)


def main():
    ap = argparse.ArgumentParser(description="Office via local Microsoft 365 COM")
    ap.add_argument("cmd", choices=["xlsx-recalc", "docx-check", "docx-track"])
    ap.add_argument("file")
    ap.add_argument("out", nargs="?", help="docx-track output path")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--pdf")
    ap.add_argument("--edits", help="docx-track: JSON list of [old, new] or {old, new}")
    ap.add_argument("--author", help='docx-track: revision author written into the file (required; "" = blank)')
    a = ap.parse_args()
    path = Path(a.file).resolve()
    say("OK", f"path {path}")
    if not path.is_file():
        say("FAIL", f"not found: {path}")
        return 1
    pdf = Path(a.pdf).resolve() if a.pdf else None
    try:
        if a.cmd == "xlsx-recalc":
            if not a.apply:
                rep = scan_errors(path)
                say("SKIP", "dry-run; add --apply to recalc and save in Excel")
                print(json.dumps(rep, ensure_ascii=False))
                return 0 if rep["status"] == "success" else 1
            killed = xlsx_recalc(path, pdf)
            rep = scan_errors(path)
            rep["leftover_killed"] = killed
            print(json.dumps(rep, ensure_ascii=False))
            ok = rep["status"] == "success" and not rep["no_cached_value"]
            say("OK" if ok else "FAIL", f"recalc {path}")
            return 0 if ok else 1
        if a.cmd == "docx-check":
            print(json.dumps(docx_check(path, pdf), ensure_ascii=False))
            say("OK", f"checked {path}")
            return 0
        if a.author is None:
            say("FAIL", "--author is required (--author \"\" for blank); Word would otherwise write the signed-in account name")
            return 1
        a.author = a.author.strip()
        if not a.out or not a.edits:
            say("FAIL", "docx-track needs <out.docx> and --edits")
            return 1
        out = Path(a.out).resolve()
        say("OK", f"out {out}")
        if out == path:
            say("FAIL", "out must differ from input")
            return 1
        edits = load_edits(Path(a.edits).resolve())
        if not a.apply:
            say("SKIP", f"dry-run; {len(edits)} edits, author={a.author or '(blank)'}; add --apply to write {out}")
            return 0
        miss, killed = docx_track(path, out, edits, a.author)
        print(json.dumps({"edits": len(edits), "miss": miss, "leftover_killed": killed}, ensure_ascii=False))
        say("FAIL" if miss else "OK", f"{out} miss={len(miss)}")
        return 2 if miss else 0
    except Exception as e:
        say("FAIL", f"{type(e).__name__}: {e}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
