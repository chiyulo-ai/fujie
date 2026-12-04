"""Card L#### D2 (a2-F19): closing a session also takes it off the lead card's Waiting and Running."""
import argparse
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import session_stop as S  # noqa: E402
from test_session_stop_n03 import launch_rec, new_card, root, set_status  # noqa: E402,F401  (root is a fixture)

C = S.C
NAME = "reviewer-L0002"


@pytest.mark.parametrize("before, after", [
    ("reviewer-L0002 審 L0002｜until: 2026-12-02 13:50", ""),
    ("builder-L0003、reviewer-L0002、writer-L0004｜until: 2026-12-02 13:50",
     "builder-L0003、writer-L0004｜until: 2026-12-02 13:50"),
    ("reviewer-L0002-2 審第 2 輪｜until: 2026-12-02 13:50", "reviewer-L0002-2 審第 2 輪｜until: 2026-12-02 13:50"),
    ("worker 回報 L0002", "worker 回報 L0002"),
    ("reviewer-L0002", ""),
    ("", ""),
])
def test_drop_waiting(before, after):
    assert S.drop_waiting(before, NAME) == after


@pytest.mark.parametrize("before, after", [
    ("L0001 builder-L0001；L0002 reviewer-L0002；L0003 builder-L0003", "L0001 builder-L0001；L0003 builder-L0003"),
    ("L0002 reviewer-L0002-2", "L0002 reviewer-L0002-2"),
    ("reviewer-L0002", ""),
    ("", ""),
])
def test_drop_running(before, after):
    assert S.drop_running(before, NAME) == after


PROCS = [
    {"pid": 1, "ppid": 0, "name": "explorer.exe", "cmd": "explorer"},
    {"pid": 50, "ppid": 1, "name": "claude.exe", "cmd": f"claude.exe -n {NAME}"},
]


def lead_with_state(root):
    lead = new_card(root, "lead", "lead", "lead")
    C.main(["--root", str(root), "state", str(lead), "--waiting", f"builder-L0003、{NAME}｜until: 2026-12-02 13:50",
            "--running", f"L0003 builder-L0003；L0002 {NAME}", "--apply"])
    w = new_card(root, "task", "w")
    launch_rec(root, NAME, "reviewer", w)
    return lead, w


def args(lead, apply=True):
    return argparse.Namespace(name=NAME, card=str(lead), as_="lead", apply=apply)


def killer_for(state):
    def killer(procs, pid):
        state["procs"] = [x for x in procs if x["pid"] != pid]
    return killer


@pytest.mark.parametrize("note", [True, False])
def test_stop_clears_lead_waiting_and_running(root, capsys, note):
    lead, _ = lead_with_state(root)
    state = {"procs": list(PROCS)}
    assert S.stop(args(lead), root, lambda: state["procs"], killer_for(state), self_pid=1, note=note) == 0
    st = C.read_card(lead)["state"]
    assert st["Waiting"] == "builder-L0003｜until: 2026-12-02 13:50"
    assert st["Running"] == "L0003 builder-L0003"
    assert "已拿掉 reviewer-L0002" in capsys.readouterr().out


def test_dry_run_leaves_lead_card(root):
    lead, _ = lead_with_state(root)
    before = lead.read_bytes()
    assert S.stop(args(lead, apply=False), root, lambda: list(PROCS), None, self_pid=1) == 0
    assert lead.read_bytes() == before


def test_gone_with_done_card_still_clears(root, capsys):
    lead, w = lead_with_state(root)
    set_status(w, "done")
    assert S.stop(args(lead), root, lambda: [], None, self_pid=1) == 0
    st = C.read_card(lead)["state"]
    assert NAME not in st["Waiting"] and NAME not in st["Running"]


def test_task_card_untouched(root):
    lead, w = lead_with_state(root)
    C.main(["--root", str(root), "set", str(w), "--owner", "lead", "--apply"])
    C.main(["--root", str(root), "state", str(w), "--waiting", f"{NAME} 回覆", "--apply"])
    st = {"Waiting": f"{NAME} 回覆"}
    ct = C.CardText(w.read_bytes().decode("utf-8"))
    assert S.clear_lead_state(ct, C.read_card(w), NAME) == []
    assert C.read_card(w)["state"]["Waiting"] == st["Waiting"]
