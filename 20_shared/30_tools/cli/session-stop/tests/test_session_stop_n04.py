"""Card L####: main lead owner closes an earlier lead of the same card that already handed over."""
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


def lead_card(root, owner="lead41", previous="lead40", running=""):
    C.main(["--root", str(root), "new", "--kind", "lead", "--title", "t", "--name", "lead", "--apply"])
    p = next(C.cards_dir(root).glob("*_lead.md"))
    C.main(["--root", str(root), "set", str(p), "--owner", owner, "--previous", previous, "--apply"])
    if running:
        C.edit_card(p, lambda ct: ct.set_state("Running", running), True)
    return p


def rec(root, session, card, epoch, role="lead"):
    d = root / "20_shared" / "20_work" / "usage" / "launch"
    d.mkdir(parents=True, exist_ok=True)
    data = {"session": session, "role": role, "card": str(card), "started_epoch": epoch}
    (d / f"{session}.json").write_text(json.dumps(data), encoding="utf-8")


PROCS = [
    {"pid": 1, "ppid": 0, "name": "explorer.exe", "cmd": "explorer"},
    {"pid": 31, "ppid": 1, "name": "claude.exe", "cmd": "claude.exe -n lead31"},
    {"pid": 40, "ppid": 1, "name": "claude.exe", "cmd": "claude.exe -n lead40"},
    {"pid": 41, "ppid": 1, "name": "claude.exe", "cmd": "claude.exe -n lead41"},
    {"pid": 42, "ppid": 41, "name": "pwsh.exe", "cmd": "pwsh -c tool"},
]


def args(name, card, caller, apply=False):
    return argparse.Namespace(name=name, card=str(card), as_=caller, apply=apply)


def setup(root, **kw):
    p = lead_card(root, **kw)
    for n, e in (("lead31", 100), ("lead37", 200), ("lead40", 300), ("lead41", 400)):
        rec(root, n, p, e)
    return p


def test_old_lead_dry_run_and_apply(root, capsys):
    p = setup(root)
    killed = []
    state = {"procs": list(PROCS)}

    def killer(procs, pid):
        killed.append(pid)
        state["procs"] = [x for x in procs if x["pid"] != pid]

    assert S.stop(args("lead31", p, "lead41"), root, lambda: state["procs"], killer, self_pid=42) == 0
    o = capsys.readouterr().out
    assert not killed and "乾跑：會關 lead31 pid=31（lead 關已交棒的舊 lead）" in o
    assert S.stop(args("lead31", p, "lead41", True), root, lambda: state["procs"], killer, self_pid=42) == 0
    assert killed == [31]
    c = C.read_card(p)
    assert c["head"]["previous"] == "lead40"
    assert C.log_lines(c)[-1][1] == "已關 session lead31（pid 31，由 lead41）"


def test_old_lead_gone_is_skip(root, capsys):
    p = setup(root)
    assert S.stop(args("lead37", p, "lead41"), root, lambda: PROCS, None, self_pid=42) == 0
    assert "SKIP lead37 的行程已不在" in capsys.readouterr().out


def refused(capsys, a, root, procs=PROCS):
    assert S.stop(a, root, lambda: procs, None, self_pid=42) == 1
    return capsys.readouterr().out


def test_refuses_standby_previous(root, capsys):
    # stop() lets the owner close previous by the older rule (同一張卡的前任); the new branch itself refuses it
    p = setup(root)
    c = C.read_card(p)
    ok, why = S.permit_old_lead(root, c, "lead40", "lead41", S.launch_record(root, "lead40"))
    assert not ok and "是總 lead 卡的 owner 或 previous" in why


def test_refuses_current_owner(root, capsys):
    p = setup(root)
    assert "不關自己" in refused(capsys, args("lead41", p, "lead41"), root)
    assert "不是這張 lead 卡的 owner" in refused(capsys, args("lead41", p, "lead40"), root)


def test_refuses_running(root, capsys):
    p = setup(root, running="L0001 lead31；L0260 builder-L0260")
    assert "在卡的 Running" in refused(capsys, args("lead31", p, "lead41"), root)


def test_refuses_newer_than_caller(root, capsys):
    p = setup(root)
    rec(root, "lead31", p, 500)
    assert "不比 lead41 早啟動" in refused(capsys, args("lead31", p, "lead41"), root)


def test_refuses_missing_epoch(root, capsys):
    p = setup(root)
    (root / "20_shared/20_work/usage/launch/lead41.json").unlink()
    assert "沒有 started_epoch" in refused(capsys, args("lead31", p, "lead41"), root)


def test_refuses_other_card(root, capsys):
    p = setup(root)
    rec(root, "lead31", root / "20_shared/20_work/cards/L9999_other.md", 100)
    assert "只收 worker、reviewer" in refused(capsys, args("lead31", p, "lead41"), root)
