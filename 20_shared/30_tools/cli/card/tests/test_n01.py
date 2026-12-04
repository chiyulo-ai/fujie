"""Card L####: check on review (D1), tool-filled Result time (D1), usage example on bad arguments (D2)."""
import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import card  # noqa: E402
import card_do  # noqa: E402

T0 = datetime(2026, 11, 28, 16, 42)
FAKE_CHECK = '''import sys
print("[check] WARN report-format：1/1 張卡的 Result 首行不合格式")
print("[check] WARN 共 4 項：OK 3、WARN 1　args=" + " ".join(sys.argv[1:]))
sys.exit(0)
'''


@pytest.fixture()
def root(tmp_path, monkeypatch):
    (tmp_path / "10_rulebook").mkdir()
    (tmp_path / "20_shared" / "20_work" / "cards").mkdir(parents=True)
    monkeypatch.setenv("AI_MACHINE", "testbox")
    monkeypatch.delenv("AI_ROOT", raising=False)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(card, "now", lambda: T0)
    return tmp_path


def run(root, *args):
    return card.main(["--root", str(root), *args])


def new_task(root):
    assert run(root, "new", "--kind", "task", "--title", "測試", "--name", "t1", "--apply") == 0
    p = next(card.cards_dir(root).glob("*_t1.md"))
    # card L#### D1: moves to review run the evidence check first; these tests cover the later card checks
    card.edit_card(p, lambda ct: ct.set_section("Result", ["done: x", "證據：abc1234"]), True)
    return p


def fake_check(root):
    p = root / card.CHECK_TOOL_REL
    p.parent.mkdir(parents=True)
    p.write_text(FAKE_CHECK, encoding="utf-8")


def test_review_runs_card_checks(root, capsys, monkeypatch):
    fake_check(root)
    # the fake check.py has no evidence(); the L#### evidence gate is tested in test_do.py
    monkeypatch.setattr(card._card_do("card_flow"), "evidence_problems", lambda *a, **k: [])
    p = new_task(root)
    cid = p.stem.split("_")[0]
    assert run(root, "set", cid, "--status", "doing", "--apply") == 0  # wf-02: todo -> doing -> review
    capsys.readouterr()
    assert run(root, "set", cid, "--status", "review", "--apply") == 0
    o = capsys.readouterr().out
    assert "[card] OK 交件前 check（card-schema,report-format,evidence,handoff；不擋）：[check] WARN 共 4 項" in o
    assert f"args=--only {card.REVIEW_CHECKS} 20_shared/20_work/cards/{p.name}" in o
    assert run(root, "do", cid, "--status", "review", "--log", "交件", "--apply") == 0
    assert "交件前 check" in capsys.readouterr().out
    assert run(root, "do", cid, "--status", "doing", "--force", "測試", "--apply") == 0
    assert "交件前 check" not in capsys.readouterr().out


def test_review_check_missing_tool_skips(root, capsys):
    p = new_task(root)
    assert run(root, "set", str(p), "--status", "doing", "--apply") == 0
    capsys.readouterr()
    assert run(root, "set", str(p), "--status", "review", "--apply") == 0
    assert "[card] SKIP 交件前 check：找不到" in capsys.readouterr().out


def test_result_time_filled_by_tool(root, capsys):
    p = new_task(root)
    cid = p.stem.split("_")[0]
    src = root / "result.md"
    src.write_text(f"09:99 {cid} done：做完\n證據：abc1234；pytest 3 passed\n", encoding="utf-8")
    assert run(root, "do", cid, "--result-from", str(src), "--apply") == 0
    body = card.read_card(p)["sections"]["Result"].strip().split("\n")
    assert body == [f"16:42 {cid} done：做完", "證據：abc1234；pytest 3 passed"]
    assert run(root, "do", cid, "--result", f"{cid} done：第 2 版", "--apply") == 0
    assert card.read_card(p)["sections"]["Result"].strip() == f"16:42 {cid} done：第 2 版"
    assert card.lint_card(p) == []
    assert p.read_text(encoding="utf-8").endswith("\n")


def test_result_line_strips_any_time():
    assert card_do.result_lines("2026-11-28 15:00 L1 done：x", T0) == ["16:42 L1 done：x"]
    assert card_do.result_lines("L1 done：x\n證據：y", T0) == ["16:42 L1 done：x", "證據：y"]


def test_bad_args_print_example(root, capsys):
    with pytest.raises(SystemExit) as e:
        run(root, "trim", "L0001", "--before", "x")
    assert e.value.code == 1  # co-04: refused, nothing changed
    o = capsys.readouterr().out
    assert "[card] FAIL 參數錯：" in o
    assert "[card] FAIL 正確用法：python card.py trim L0001 --log-before" in o
    with pytest.raises(SystemExit):
        run(root, "do")
    assert "正確用法：python card.py do L0001" in capsys.readouterr().out


def test_card_error_prints_example(root, capsys):
    p = new_task(root)
    capsys.readouterr()
    assert run(root, "set", str(p), "--apply") == 1  # co-04: refused, nothing changed
    o = capsys.readouterr().out
    assert "[card] FAIL 沒有要改的欄位" in o and "[card] FAIL 正確用法：python card.py set" in o
