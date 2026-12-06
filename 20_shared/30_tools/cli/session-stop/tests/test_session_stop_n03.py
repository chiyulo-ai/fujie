import argparse
import json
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


def new_card(root, kind, short, owner=""):
    C.main(["--root", str(root), "new", "--kind", kind, "--title", "t", "--name", short, "--apply"])
    p = next(C.cards_dir(root).glob(f"*_{short}.md"))
    if owner:
        C.main(["--root", str(root), "set", str(p), "--owner", owner, "--apply"])
    return p


def launch_rec(root, session, role, card):
    d = root / "20_shared" / "20_work" / "usage" / "launch"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{session}.json").write_text(json.dumps({"session": session, "role": role, "card": str(card)}),
                                       encoding="utf-8")


def set_status(p, status):
    C.edit_card(p, lambda ct: ct.set_head("status", status), True)


def run(root, lead, name):
    a = argparse.Namespace(name=name, card=str(lead), as_="lead", apply=True)
    return S.stop(a, root, lister=lambda: [], killer=lambda procs, pid: None, self_pid=1)


def test_gone_process_with_done_card_is_skip(root, capsys):
    lead = new_card(root, "lead", "lead", "lead")
    w = new_card(root, "task", "w")
    set_status(w, "done")
    launch_rec(root, "builder-L0001", "worker", w)
    before = lead.read_bytes()
    assert run(root, lead, "builder-L0001") == 0
    o = capsys.readouterr().out
    assert "SKIP" in o and "已 done" in o
    assert lead.read_bytes() == before


def test_gone_process_with_open_card_skips(root, capsys):
    # gone is SKIP, exit 0, even when the target's card is not done
    lead = new_card(root, "lead", "lead", "lead")
    w = new_card(root, "task", "w")
    set_status(w, "review")
    launch_rec(root, "builder-L0001", "worker", w)
    assert run(root, lead, "builder-L0001") == 0
    assert "SKIP builder-L0001 的行程已不在" in capsys.readouterr().out
