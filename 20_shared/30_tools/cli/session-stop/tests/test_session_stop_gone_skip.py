"""A permitted target whose process is gone is SKIP, exit 0, in dry run and with --apply."""
import argparse
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import session_stop as S  # noqa: E402

C = S.C


@pytest.fixture()
def root(tmp_path, monkeypatch):
    (tmp_path / "10_rulebook").mkdir()
    (tmp_path / "20_shared" / "20_work" / "cards").mkdir(parents=True)
    monkeypatch.setenv("AI_MACHINE", "testbox")
    return tmp_path


@pytest.mark.parametrize("apply", [False, True])
def test_gone_predecessor_is_skip_exit_0(root, capsys, apply):
    C.main(["--root", str(root), "new", "--kind", "task", "--title", "t", "--name", "h", "--apply"])
    p = next(C.cards_dir(root).glob("*_h.md"))
    C.edit_card(p, lambda ct: (ct.set_head("owner", "s-new"), ct.set_head("previous", "s-old")), True)
    a = argparse.Namespace(name="s-old", card=str(p), as_="s-new", apply=apply)
    assert S.stop(a, root, lister=lambda: [], killer=lambda procs, pid: pytest.fail("no kill"), self_pid=1) == 0
    o = capsys.readouterr().out
    assert "[session-stop] SKIP s-old 的行程已不在" in o
    assert "非 Claude agent 請手動關" in o  # W06
