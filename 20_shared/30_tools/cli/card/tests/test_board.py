"""Cards W0947 (S-8), W1029: card.py board — checklist × card status, read-only. Fixtures are built in tmp_path only.
Usage: python -m pytest tests/test_board.py -q -p no:cacheprovider
Exit: pytest exit codes."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import card  # noqa: E402
import card_board as B  # noqa: E402

CARD = "---\ntype: Card\nid: {id}\ntitle: t{id}\nstatus: {st}\nowner: o\n---\n## State\n- Now: now {id}\n"
PLAN = """# 大事表
## A
- [x] 1 做完的｜W0001
- [ ] 2 卡已完未勾｜W0002
- [x] 3 勾了卡未完 W0003｜x
## B
- [ ] 4 沒卡號的事
- [ ] 5 卡不存在 L9999
- [ ] 6 卡擋住｜W0004
- [x] 7 照 L9998 規則做｜W0001 owner
"""


@pytest.fixture()
def root(tmp_path, monkeypatch):
    (tmp_path / "10_rulebook").mkdir()
    cards = tmp_path / "20_shared" / "20_work" / "cards"
    cards.mkdir(parents=True)
    for cid, st in [("W0001", "done"), ("W0002", "done"), ("W0003", "doing"), ("W0004", "blocked"),
                    ("W0005", "review")]:
        (cards / f"{cid}_x.md").write_text(CARD.format(id=cid, st=st), encoding="utf-8")
    (cards / "_template.md").write_text(CARD.format(id="<id>", st="todo"), encoding="utf-8")
    (tmp_path / "plan.md").write_text(PLAN, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    return tmp_path


@pytest.fixture()
def res(root):
    return B.build(root / "plan.md", card.cards_dir(root), orphans=True)


def flag(res, num):
    return next(i["flag"] for i in res["items"] if i["num"] == num)


def test_counts(res):
    assert (res["done"], res["total"]) == (3, 7)
    assert [(s["section"], s["done"], s["total"]) for s in res["sections"]] == [("A", 2, 3), ("B", 1, 4)]


def test_flags(res):
    assert [flag(res, str(n)) for n in range(1, 8)] == [
        "", "卡已 done 未打勾", "已打勾但卡未 done", "無卡號", "找不到卡 L9999", "卡 blocked", ""]


def test_owner_and_now(res):
    it = res["items"][0]
    assert it["owner"] == "W0001" and it["cards"][0]["now"] == "now W0001"


def test_empty_now(root):
    (card.cards_dir(root) / "W0006_x.md").write_text("---\nid: W0006\nstatus: todo\n---\n- Now:\n- Next: n\n",
                                                     encoding="utf-8")
    assert B.read_cards(card.cards_dir(root))["W0006"]["now"] == ""


def test_orphans(res):
    assert [o["id"] for o in res["orphans"]] == ["W0005"]


def test_constants():
    assert (B.DONE, B.ACTIVE, B.SEP) == ({"done", "cancel"}, {"doing", "review", "blocked"}, "｜")
    assert (B.COND_MARK, B.BOARD_REL) == ("後開", "20_shared/20_work/board.md")
    assert set(getattr(card, "CLOSED", ("done",))) <= B.DONE  # ai has no cancel status; fujie CLOSED = DONE


def test_condition_id_not_tracked():
    # W1029 (report §6): `｜W0940 …後開` is a precondition, not the tracked card
    items = B.parse_checklist("- [ ] 8 個人站 L0823 恢復｜W0940 調高上限後開\n"
                              "- [ ] 9 只等條件｜W0940 收件後開\n"
                              "- [ ] 10 追蹤加條件｜W0002 owner，W0940 後開\n"
                              "- [ ] 11 一般｜W0003 builder\n"
                              "- [ ] 12 後台｜W0002 後台 lead\n"
                              "- [ ] 13 後端｜W0003 後端組\n"
                              "- [ ] 14 之後｜W0004 之後補 Log\n")
    assert [(i["refs"], i["waits"]) for i in items] == [
        (["L0823"], ["W0940"]), ([], ["W0940"]), (["W0002"], ["W0940"]), (["W0003"], []),
        (["W0002"], []), (["W0003"], []), (["W0004"], [])]  # review D4: bare 後 is not a condition


def test_condition_mark_anchored():
    # W1056: 後開 counts only when no CJK char follows it; 之後開始做、後開會 are plain words
    items = B.parse_checklist("- [ ] 1 之後開始｜W0005 之後開始做\n"
                              "- [ ] 2 開會｜W0006 確認後開會\n"
                              "- [ ] 3 句末｜W0940 收件後開。\n"
                              "- [ ] 4 括號｜W0002 owner（W0940 收件後開）\n")
    assert [(i["refs"], i["waits"]) for i in items] == [
        (["W0005"], []), (["W0006"], []), ([], ["W0940"]), (["W0002"], ["W0940"])]


def test_user_items_no_card(root):
    # W1029 ruling 4: user items carry no card id, flagged 無卡號 only
    (root / "u.md").write_text("## 待使用者\n- [ ] 公司線 5 平台本人查\n- [ ] GitHub 推送｜使用者\n", encoding="utf-8")
    res = B.build(root / "u.md", card.cards_dir(root), orphans=False)
    assert [(i["refs"], i["flag"]) for i in res["items"]] == [([], "無卡號"), ([], "無卡號")]


def test_cli_default_board(root, capsys):
    # W1029 ruling 2: no argument reads the fixed checklist 20_shared/20_work/board.md
    assert card.main(["--root", str(root), "board"]) == 1
    assert "FAIL 找不到大事表" in capsys.readouterr().out
    (root / B.BOARD_REL).write_text(PLAN, encoding="utf-8")
    before = {p: p.stat().st_mtime_ns for p in root.rglob("*") if p.is_file()}
    assert card.main(["--root", str(root), "board", "--format", "json"]) == 0
    j = json.loads(capsys.readouterr().out)
    assert (j["checklist"], j["done"], j["total"]) == ("20_shared/20_work/board.md", 3, 7)
    assert {p: p.stat().st_mtime_ns for p in root.rglob("*") if p.is_file()} == before


def test_cancel_counts_closed(root):
    # W0961: a cancelled card is closed like done, so its unchecked item is flagged
    (card.cards_dir(root) / "W0002_x.md").write_text(CARD.format(id="W0002", st="cancel"), encoding="utf-8")
    res = B.build(root / "plan.md", card.cards_dir(root), orphans=True)
    assert flag(res, "2") == "卡已 done 未打勾"


def test_cli_formats_and_read_only(root, capsys):
    before = {p: p.stat().st_mtime_ns for p in root.rglob("*") if p.is_file()}
    assert card.main(["--root", str(root), "board", "plan.md", "--orphans"]) == 0
    md = capsys.readouterr().out
    assert "完成 3/7" in md and "| W0005 | review |" in md
    assert "# 進度表：plan.md\n" in md  # W0961: title is repo-root relative (W0947 review nit)
    assert card.main(["--root", str(root), "board", "plan.md", "--format", "html", "--orphans"]) == 0
    h = capsys.readouterr().out
    assert "<progress value='3' max='7'>" in h and "<td>W0005</td>" in h
    assert card.main(["--root", str(root), "board", "plan.md", "--format", "json"]) == 0
    j = json.loads(capsys.readouterr().out)
    assert (j["done"], j["total"], j["orphans"]) == (3, 7, [])
    after = {p: p.stat().st_mtime_ns for p in root.rglob("*") if p.is_file()}
    assert after == before


def test_cli_cards_option(root, tmp_path_factory, capsys):
    other = tmp_path_factory.mktemp("cards")
    assert card.main(["--root", str(root), "board", "plan.md", "--format", "json", "--cards", str(other)]) == 0
    j = json.loads(capsys.readouterr().out)
    assert all(not it["cards"] for it in j["items"])


def test_cli_missing_checklist(root, capsys):
    assert card.main(["--root", str(root), "board", "nope.md"]) == 1
    assert "FAIL 找不到大事表" in capsys.readouterr().out
