"""card L####: usage review fixes in card.py (lint takes card IDs, state --value, do refuses model names)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import card  # noqa: E402


@pytest.fixture()
def root(tmp_path, monkeypatch):
    (tmp_path / "10_rulebook").mkdir()
    (tmp_path / "20_shared" / "20_work" / "cards").mkdir(parents=True)
    monkeypatch.setenv("AI_MACHINE", "testbox")
    monkeypatch.delenv("AI_ROOT", raising=False)
    return tmp_path


def run(root, *args):
    return card.main(["--root", str(root), *args])


def new_task(root, name="t1"):
    assert run(root, "new", "--kind", "task", "--title", "測試卡", "--name", name, "--apply") == 0
    p = sorted(card.cards_dir(root).glob(f"*_{name}.md"))[0]
    return p, card.read_card(p)["head"]["id"]


def test_lint_takes_card_id(root, capsys):
    p, cid = new_task(root)
    assert run(root, "lint", cid) == 0
    assert "查 1 張，0 張不合格" in capsys.readouterr().out
    assert run(root, "lint", str(p)) == 0  # path still works
    assert run(root, "lint", "L9999") == 1
    assert "找不到卡 L9999" in capsys.readouterr().out


def test_state_value_is_text(root):
    p, cid = new_task(root)
    assert run(root, "state", cid, "--field", "Running", "--value", "L0001 跑測試", "--apply") == 0
    assert card.read_card(p)["state"]["Running"] == "L0001 跑測試"


@pytest.mark.parametrize("opt", ["--decision", "--log", "--now"])
def test_do_refuses_model_name_before_write(root, capsys, opt):
    p, cid = new_task(root)
    before = p.read_bytes()
    assert run(root, "do", cid, opt, "派 Opus 5.5 high 做", "--apply") == 1
    out = capsys.readouterr().out
    assert "寫了型號 Opus 5.5" in out and "改寫成等級" in out and "未動檔" in out
    assert p.read_bytes() == before


@pytest.mark.parametrize("body,hint", [
    ("14:53 card L0001 Review: Pass\nPass: D1 ok\n", True),
    ("14:53 card L0001 Review: Pass\n1. 補測試\n", False),
    ("14:53 card L0001 Review: 1 to fix\n1. 補測試\n", False),
])
def test_show_brief_pass_hint(root, capsys, body, hint):
    p, cid = new_task(root)
    rv = card.cards_dir(root) / "reviews"
    rv.mkdir()
    (rv / f"{cid}.md").write_text("---\ntype: Review\n---\n" + body, encoding="utf-8")
    capsys.readouterr()
    assert run(root, "show", cid, "--brief") == 0
    assert ("→ 審查 Pass、無待修" in capsys.readouterr().out) is hint


def test_do_tier_words_pass(root):
    p, cid = new_task(root)
    assert run(root, "do", cid, "--decision", "派 strong/medium 做", "--apply") == 0
    assert "strong/medium" in p.read_text(encoding="utf-8")
