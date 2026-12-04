import hashlib
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import library as L  # noqa: E402


def make_ai(tmp_path: Path) -> Path:
    root = tmp_path / "ai"
    (root / "20_shared").mkdir(parents=True)
    (root / "10_rulebook" / "80_library" / "external").mkdir(parents=True)
    return root


def write_card(lib: Path, cid: str, **over) -> Path:
    data = {
        "type": "Source", "title": f"T {cid}", "description": "what; when", "kind": "spec",
        "publisher": "P", "version": "1.0", "resource": "https://example.org/x#a", "retrieved": "2026-11-01",
        "license": "MIT", "access": "link-only", "status": "stable", "stale_after": "2027-01-01",
        "verified": [{"by": "human:owner", "at": "2026-11-02"}],
    }
    data.update(over)
    data = {k: v for k, v in data.items() if v is not ...}
    d = lib / "external" / cid
    d.mkdir(parents=True, exist_ok=True)
    p = d / "source.md"
    p.write_text(L.dump_front_matter(data) + f"# {cid}\n", encoding="utf-8")
    return p


def run(capsys, *args):
    code = L.main(list(args))
    return code, capsys.readouterr().out


# ---------- front matter ----------

def test_round_trip():
    data = {"type": "Source", "version": "0.3", "stale_after": None, "title": "a: b, c",
            "files": [{"path": "original/x.md", "sha256": "ab", "bytes": 12, "git": True}],
            "tags": ["x", "y"], "verified": {"by": "human:owner", "at": "2026-11-22"},
            "resource": "https://e.org/p?q=1#frag", "note": 'he said "hi"'}
    fm, _ = L.split_front_matter(L.dump_front_matter(data) + "body")
    assert L.parse_front_matter(fm) == data


def test_parse_comments_and_quotes():
    fm = 'a: x # comment\nb: "1.0"\nc: [1, "two, three"]\nd:\n  - {k: v}\n'
    assert L.parse_front_matter(fm) == {"a": "x", "b": "1.0", "c": [1, "two, three"], "d": [{"k": "v"}]}


def test_parse_duplicate_key_errors():
    with pytest.raises(L.FrontMatterError):
        L.parse_front_matter("a: 1\na: 2\n")


# ---------- index ----------

def test_index_dry_run_then_apply(tmp_path, capsys):
    root = make_ai(tmp_path)
    lib = root / "10_rulebook" / "80_library"
    write_card(lib, "okf")
    vol = root / "10_rulebook" / "20_engineering"
    vol.mkdir()
    (vol / "frontend.md").write_text(
        "---\ntype: Rule\ntitle: F\nstatus: draft\n---\n## Core\n- **fe-01** x.\n## Reference\n### fe-01\n"
        "- see [OKF](../80_library/external/okf/source.md)\n", encoding="utf-8")
    code, out = run(capsys, "index", "--root", str(root))
    assert code == 0 and "乾跑" in out
    assert not (lib / "index.md").exists()
    code, out = run(capsys, "index", "--apply", "--root", str(root))
    assert code == 0
    text = (lib / "index.md").read_text(encoding="utf-8")
    assert "[okf](external/okf/source.md)" in text
    assert "20_engineering/frontend#fe-01" in text
    code, out = run(capsys, "index", "--apply", "--root", str(root))
    assert "已是最新" in out


def test_index_marks_unverified(tmp_path, capsys):
    root = make_ai(tmp_path)
    lib = root / "10_rulebook" / "80_library"
    write_card(lib, "x", verified=None, status="draft")
    run(capsys, "index", "--apply", "--root", str(root))
    assert "draft／未查證" in (lib / "index.md").read_text(encoding="utf-8")


def test_citation_from_core_item_and_front_matter(tmp_path):
    root = make_ai(tmp_path)
    lib = root / "10_rulebook" / "80_library"
    write_card(lib, "a")
    write_card(lib, "b")
    (root / "10_rulebook" / "30_data").mkdir()
    (root / "10_rulebook" / "30_data" / "sources.md").write_text(
        "---\ntype: Rule\nsources:\n  - {id: b, resource: ../80_library/external/b/source.md}\n---\n"
        "- **sr-02** use [a](../80_library/external/a/source.md)\n", encoding="utf-8")
    lay = L.resolve_layout(str(root))
    cites, broken = L.find_citations(lay)
    assert cites["a"] == ["30_data/sources#sr-02"]
    assert cites["b"] == ["30_data/sources"]
    assert broken == []


# ---------- check ----------

def test_check_clean(tmp_path, capsys):
    root = make_ai(tmp_path)
    write_card(root / "10_rulebook" / "80_library", "ok")
    run(capsys, "index", "--apply", "--root", str(root))
    code, out = run(capsys, "check", "--root", str(root), "--today", "2026-11-22")
    assert code == 0 and "OK 來源卡 1 張" in out


def test_check_orphans_opt_in(tmp_path, capsys):
    root = make_ai(tmp_path)
    lib = root / "10_rulebook" / "80_library"
    write_card(lib, "used")
    write_card(lib, "lonely")
    (root / "10_rulebook" / "r.md").write_text("[u](80_library/external/used/source.md)\n", encoding="utf-8")
    run(capsys, "index", "--apply", "--root", str(root))
    code, out = run(capsys, "check", "--root", str(root), "--today", "2026-11-22")
    assert code == 0 and "孤兒" not in out
    code, out = run(capsys, "check", "--orphans", "--root", str(root), "--today", "2026-11-22")
    assert code == 0 and "WARN 孤兒：lonely" in out and "孤兒：used" not in out


def test_check_missing_field_fails(tmp_path, capsys):
    root = make_ai(tmp_path)
    write_card(root / "10_rulebook" / "80_library", "bad", license=..., description=None)
    code, out = run(capsys, "check", "--root", str(root), "--today", "2026-11-22")
    assert code == 1
    assert "缺欄 description, license" in out


def test_check_hash_and_size(tmp_path, capsys):
    root = make_ai(tmp_path)
    lib = root / "10_rulebook" / "80_library"
    d = lib / "external" / "spec"
    (d / "original").mkdir(parents=True)
    (d / "original" / "SPEC.md").write_bytes(b"hello")
    good = hashlib.sha256(b"hello").hexdigest()
    write_card(lib, "spec", access="open",
               files=[{"path": "original/SPEC.md", "sha256": good, "bytes": 5, "git": True}])
    run(capsys, "index", "--apply", "--root", str(root))
    assert run(capsys, "check", "--root", str(root), "--today", "2026-11-22")[0] == 0
    (d / "original" / "SPEC.md").write_bytes(b"hellO!")
    code, out = run(capsys, "check", "--root", str(root), "--today", "2026-11-22")
    assert code == 1 and "大小不符" in out and "sha256 不符" in out


def test_check_missing_original(tmp_path, capsys):
    root = make_ai(tmp_path)
    lib = root / "10_rulebook" / "80_library"
    write_card(lib, "gone", access="open", files=[{"path": "original/x.pdf", "sha256": "a", "bytes": 1, "git": True}])
    write_card(lib, "priv", access="paid", files=[{"path": "private/y.pdf", "sha256": "a", "bytes": 1, "git": False}])
    code, out = run(capsys, "check", "--root", str(root), "--today", "2026-11-22")
    assert code == 1
    assert "FAIL gone：原檔不存在 original/x.pdf" in out
    assert "WARN priv：原檔不存在 private/y.pdf" in out


def test_check_stale_is_warn(tmp_path, capsys):
    root = make_ai(tmp_path)
    write_card(root / "10_rulebook" / "80_library", "old", stale_after="2026-01-01")
    run(capsys, "index", "--apply", "--root", str(root))
    code, out = run(capsys, "check", "--root", str(root), "--today", "2026-11-22")
    assert code == 0 and "WARN old：已到檢查期" in out


def test_check_unlisted_file_and_stale_index(tmp_path, capsys):
    root = make_ai(tmp_path)
    lib = root / "10_rulebook" / "80_library"
    write_card(lib, "c")
    (lib / "external" / "c" / "original").mkdir()
    (lib / "external" / "c" / "original" / "extra.txt").write_text("x", encoding="utf-8")
    code, out = run(capsys, "check", "--root", str(root), "--today", "2026-11-22")
    assert code == 0
    assert "original/extra.txt 沒有登記" in out and "index.md 不是最新" in out


def test_check_broken_link_warns(tmp_path, capsys):
    root = make_ai(tmp_path)
    (root / "10_rulebook" / "x.md").write_text("[n](80_library/external/nope/source.md)\n", encoding="utf-8")
    code, out = run(capsys, "check", "--root", str(root), "--today", "2026-11-22")
    assert code == 0 and "斷連結" in out and "不存在的來源 nope" in out


def test_check_unparsable_card_fails(tmp_path, capsys):
    root = make_ai(tmp_path)
    d = root / "10_rulebook" / "80_library" / "external" / "broken"
    d.mkdir(parents=True)
    (d / "source.md").write_text("no front matter\n", encoding="utf-8")
    code, out = run(capsys, "check", "--root", str(root))
    assert code == 1 and "檔頭無法解析" in out


# ---------- add ----------

def test_add_dry_run_writes_nothing(tmp_path, capsys):
    root = make_ai(tmp_path)
    src = tmp_path / "SPEC.md"
    src.write_text("spec", encoding="utf-8")
    code, out = run(capsys, "add", "new-spec", "--file", str(src), "--root", str(root), "--today", "2026-11-22")
    assert code == 0 and "乾跑" in out and "type: Source" in out
    assert not (root / "10_rulebook" / "80_library" / "external" / "new-spec").exists()


def test_add_apply_then_check(tmp_path, capsys):
    root = make_ai(tmp_path)
    src = tmp_path / "SPEC.md"
    src.write_bytes(b"spec text")
    code, _ = run(capsys, "add", "new-spec", "--file", str(src), "--apply", "--root", str(root),
                  "--today", "2026-11-22", "--resource", "https://e.org", "--license", "MIT")
    assert code == 0
    d = root / "10_rulebook" / "80_library" / "external" / "new-spec"
    assert (d / "original" / "SPEC.md").read_bytes() == b"spec text"
    data = L.parse_front_matter(L.split_front_matter((d / "source.md").read_text(encoding="utf-8"))[0])
    f = data["files"][0]
    assert f == {"path": "original/SPEC.md", "sha256": hashlib.sha256(b"spec text").hexdigest(), "bytes": 9, "git": True}
    assert data["stale_after"] == "2027-05-22" and data["verified"] is None and data["status"] == "draft"
    run(capsys, "index", "--apply", "--root", str(root))
    assert run(capsys, "check", "--root", str(root), "--today", "2026-11-22")[0] == 0
    code, out = run(capsys, "add", "new-spec", "--apply", "--root", str(root))
    assert code == 1 and "已有來源卡" in out


def test_add_paid_goes_private(tmp_path, capsys):
    root = make_ai(tmp_path)
    src = tmp_path / "report.pdf"
    src.write_bytes(b"%PDF")
    code, _ = run(capsys, "add", "rpt", "--file", str(src), "--access", "paid", "--kind", "whitepaper",
                  "--apply", "--root", str(root), "--today", "2026-11-22")
    assert code == 0
    d = root / "10_rulebook" / "80_library" / "external" / "rpt"
    assert (d / "private" / "report.pdf").is_file()
    text = (d / "source.md").read_text(encoding="utf-8")
    assert "git: false" in text and "stale_after: null" in text


def test_add_rejects_bad_id_and_link_only_file(tmp_path, capsys):
    root = make_ai(tmp_path)
    src = tmp_path / "a.md"
    src.write_text("a", encoding="utf-8")
    assert run(capsys, "add", "Bad_ID", "--root", str(root))[0] == 1
    assert run(capsys, "add", "ok", "--file", str(src), "--access", "link-only", "--root", str(root))[0] == 1


# ---------- project root ----------

def test_project_reference(tmp_path, capsys):
    proj = tmp_path / "proj"
    lib = proj / "reference"
    write_card(lib, "vendor-api")
    (proj / "docs").mkdir()
    (proj / "docs" / "plan.md").write_text("[api](../reference/external/vendor-api/source.md)\n", encoding="utf-8")
    code, _ = run(capsys, "index", "--apply", "--root", str(proj))
    assert code == 0
    text = (lib / "index.md").read_text(encoding="utf-8")
    assert "哪幾條專案檔引用" in text and "docs/plan" in text
    assert run(capsys, "check", "--root", str(proj), "--today", "2026-11-22")[0] == 0


def test_missing_library_stops(tmp_path, capsys):
    proj = tmp_path / "empty"
    proj.mkdir()
    code, out = run(capsys, "check", "--root", str(proj))
    assert code == 1 and "STOP" in out


def test_bad_args_exit_1(capsys):
    assert L.main(["nope"]) == 1
