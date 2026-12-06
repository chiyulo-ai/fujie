"""card.py: depends + list --ready, Done when defaults from the template (--no-dod), --json on list/show, search."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import card  # noqa: E402

TPL_DOD = "- 共通｜測試全過"


@pytest.fixture()
def root(tmp_path, monkeypatch):
    (tmp_path / "10_rulebook").mkdir()
    (tmp_path / "20_shared" / "20_work" / "cards").mkdir(parents=True)
    monkeypatch.setenv("AI_MACHINE", "testbox")
    monkeypatch.delenv("AI_ROOT", raising=False)
    return tmp_path


def run(root, *args):
    return card.main(["--root", str(root), *args])


def new_task(root, name, extra=()):
    assert run(root, "new", "--kind", "task", "--title", name, "--short", name, *extra, "--apply") == 0
    return sorted(card.cards_dir(root).glob(f"*_{name}.md"))[0]


def set_head(p: Path, old: str, new: str):
    p.write_text(p.read_text(encoding="utf-8").replace(old, new, 1), encoding="utf-8", newline="\n")


def with_template(root):
    tpl = card.BUILTIN_TEMPLATE.replace("## Done when\n", f"## Done when\n{TPL_DOD}\n")
    (card.cards_dir(root) / "_template.md").write_text(tpl, encoding="utf-8", newline="\n")


def ids(p_list):
    return [card.read_card(p)["head"]["id"] for p in p_list]


# ---------------------------------------------------------------- depends + list --ready

def test_list_ready_needs_all_depends_done(root, capsys):
    a, b, c = new_task(root, "a"), new_task(root, "b"), new_task(root, "c")
    ia, ib, ic = ids([a, b, c])
    set_head(b, "created:", f"depends: [{ia}]\ncreated:")
    set_head(c, "created:", f"depends: [{ia}, {ib}]\ncreated:")
    capsys.readouterr()
    assert run(root, "list", "--ready", "--json") == 0
    assert [r["id"] for r in json.loads(capsys.readouterr().out)] == [ia]
    set_head(a, "status: todo", "status: done")
    run(root, "list", "--ready", "--json")
    assert [r["id"] for r in json.loads(capsys.readouterr().out)] == [ib]
    set_head(b, "status: todo", "status: done")
    run(root, "list", "--ready")
    o = capsys.readouterr().out
    assert f"{ic}｜task｜todo" in o and "1 張" in o


def test_list_ready_unknown_depends_is_not_ready(root, capsys):
    a = new_task(root, "a")
    set_head(a, "created:", "depends: [Z9999]\ncreated:")
    capsys.readouterr()
    run(root, "list", "--ready", "--json")
    assert json.loads(capsys.readouterr().out) == []


def test_list_ready_skips_non_todo(root, capsys):
    a = new_task(root, "a")
    set_head(a, "status: todo", "status: doing")
    capsys.readouterr()
    run(root, "list", "--ready", "--json")
    assert json.loads(capsys.readouterr().out) == []


def test_lint_depends(root):
    a = new_task(root, "a")
    set_head(a, "created:", "depends: [L0001, bad]\ncreated:")
    assert card.lint_card(a) == ["depends 的卡號格式錯：bad"]
    set_head(a, "depends: [L0001, bad]", "depends: L0001")
    assert any("depends 應為清單" in x for x in card.lint_card(a))
    set_head(a, "depends: L0001", "depends: []")
    assert card.lint_card(a) == []


# ---------------------------------------------------------------- Done when defaults

def test_new_appends_template_dod_after_done(root):
    with_template(root)
    p = new_task(root, "a", ("--done", "- D1 測試過"))
    assert card.read_card(p)["sections"]["Done when"] == f"- D1 測試過\n{TPL_DOD}"
    assert card.lint_card(p) == []


def test_new_without_done_keeps_template_dod(root):
    with_template(root)
    p = new_task(root, "a")
    assert card.read_card(p)["sections"]["Done when"] == TPL_DOD


def test_new_no_dod(root):
    with_template(root)
    p = new_task(root, "a", ("--done", "- D1", "--no-dod"))
    assert card.read_card(p)["sections"]["Done when"] == "- D1"
    q = new_task(root, "b", ("--no-dod",))
    assert card.read_card(q)["sections"]["Done when"] == ""
    assert card.lint_card(q) == []


def test_repo_template_dod_is_one_line():
    """The shipped template: 1 common Done when line (plan_trigger counts Done when lines), depends: []."""
    tpl = Path(__file__).resolve().parents[4] / "20_work" / "cards" / "_template.md"
    c_fm, body = card.split_front(tpl.read_text(encoding="utf-8"))
    assert card.parse_head(c_fm)["depends"] == []
    lines = body.split("\n")
    i = lines.index("## Done when")
    j = next(k for k in range(i + 1, len(lines)) if lines[k].startswith("## "))
    assert [x for x in lines[i + 1:j] if x.strip()] == [
        "- 共通｜測試全過；Result 照 ex-18，Evidence 寫 commit、測試指令與通過數、交付路徑（te-08）"]


# ---------------------------------------------------------------- --json

def test_list_json_fields(root, capsys):
    a = new_task(root, "a")
    capsys.readouterr()
    assert run(root, "list", "--json") == 0
    rows = json.loads(capsys.readouterr().out)
    assert rows == [{"id": ids([a])[0], "kind": "task", "status": "todo", "owner": "", "title": "a",
                     "depends": [], "path": str(a)}]


def test_show_json(root, capsys):
    a = new_task(root, "a", ("--now", "做 x"))
    capsys.readouterr()
    assert run(root, "show", ids([a])[0], "--json") == 0
    d = json.loads(capsys.readouterr().out)
    assert d["path"] == str(a) and d["head"]["kind"] == "task" and d["state"]["Now"] == "做 x"
    assert set(d["sections"]) == set(card.SECTIONS)


# ---------------------------------------------------------------- search

def test_search_finds_log_and_result(root, capsys):
    a, b = new_task(root, "a"), new_task(root, "b")
    set_head(a, "## Result", "2026-12-06 10:00 決定用 SQLite\n## Result\n證據：sqlite 測試 3 passed")
    capsys.readouterr()
    assert run(root, "search", "sqlite") == 0
    o = capsys.readouterr().out
    assert str(a) in o and str(b) not in o
    assert "決定用 SQLite" in o and "3 passed" in o and "1 張含「sqlite」" in o


def test_search_max_lines_and_json(root, capsys):
    a = new_task(root, "a")
    set_head(a, "## Result", "\n".join(f"2026-12-06 10:0{i} hit{i}" for i in range(5)) + "\n## Result")
    capsys.readouterr()
    run(root, "search", "hit", "--max-lines", "2")
    o = capsys.readouterr().out
    assert "hit1" in o and "hit2" not in o and "（另 3 行）" in o
    run(root, "search", "hit", "--json")
    d = json.loads(capsys.readouterr().out)
    assert len(d) == 1 and len(d[0]["lines"]) == 5 and d[0]["lines"][0]["text"].endswith("hit0")


def test_search_no_hit(root, capsys):
    new_task(root, "a")
    capsys.readouterr()
    assert run(root, "search", "不存在的字") == 0
    assert "0 張" in capsys.readouterr().out
