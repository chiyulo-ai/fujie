"""handoff.py check fails when State Running lists a card that is already done. Scratch cards only."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import handoff  # noqa: E402

C = handoff.C


@pytest.fixture()
def root(tmp_path, monkeypatch):
    (tmp_path / "10_rulebook").mkdir()
    (tmp_path / "20_shared" / "20_work" / "cards").mkdir(parents=True)
    monkeypatch.setenv("AI_MACHINE", "testbox")
    monkeypatch.setattr(handoff, "git_dirty", lambda root: [])
    return tmp_path


def new(root, kind, name):
    assert C.main(["--root", str(root), "new", "--kind", kind, "--title", name, "--name", name, "--apply"]) == 0
    return next(C.cards_dir(root).glob(f"*_{name}.md"))


def test_check_fails_on_running_done_card(root, capsys):
    lead = new(root, "lead", "lead")
    task = new(root, "task", "t")
    tid = task.name.split("_")[0]
    C.main(["--root", str(root), "set", str(lead), "--owner", "lead1", "--apply"])
    C.main(["--root", str(root), "state", str(lead), "--now", "a", "--next", "b",
            "--running", f"{tid} builder-{tid}", "--apply"])
    p = handoff.last_reply_path(root, "lead1")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("未提交：無\n", encoding="utf-8")
    capsys.readouterr()
    assert handoff.main(["--root", str(root), "check", str(lead)]) == 0  # task still todo: no FAIL
    C.edit_card(task, lambda ct: ct.set_head("status", "done"), True)
    capsys.readouterr()
    assert handoff.main(["--root", str(root), "check", str(lead)]) == 1
    o = capsys.readouterr().out
    assert f"[handoff] FAIL Running 列到已 done 的卡：{tid} builder-{tid}" in o
