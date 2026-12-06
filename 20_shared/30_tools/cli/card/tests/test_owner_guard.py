"""A worker must not rewrite owner; accept still closes the worker when owner was rewritten."""
import pytest

from test_flow import (FakeProcs, card, launcher, lead, procs_for, root, run, ss,  # noqa: F401
                       worker_card)


def test_worker_cannot_set_owner_to_role_name(root, lead, launcher, monkeypatch, capsys):
    t, cid, sess = worker_card(root, lead, launcher, status="doing")
    monkeypatch.setenv("AI_SESSION", sess)
    monkeypatch.setenv("AI_ROLE", "worker")
    before = t.read_bytes()
    assert run(root, "do", cid, "--owner", "builder", "--apply") == 1
    assert "worker 不改" in capsys.readouterr().out
    assert t.read_bytes() == before
    assert run(root, "set", cid, "--owner", "builder", "--apply") == 1
    assert t.read_bytes() == before
    # own session name and other fields still pass
    assert run(root, "do", cid, "--owner", sess, "--now", "x", "--apply") == 0


def test_lead_may_still_set_owner(root, lead, launcher, monkeypatch):
    t, cid, sess = worker_card(root, lead, launcher, status="doing")
    monkeypatch.setenv("AI_ROLE", "lead")
    monkeypatch.setenv("AI_SESSION", "lead17")
    assert run(root, "do", cid, "--owner", "builder-x", "--apply") == 0
    assert card.read_card(t)["head"]["owner"] == "builder-x"


def test_accept_falls_back_to_launch_record(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid, sess = worker_card(root, lead, launcher)
    card.edit_card(t, lambda ct: ct.set_head("owner", "builder"), True)
    fp = procs_for(sess)
    monkeypatch.setattr(ss, "list_processes", fp.lister)
    monkeypatch.setattr(ss, "kill_tree", fp.killer)
    capsys.readouterr()
    assert run(root, "accept", cid, "--verdict", "ok", "--apply") == 0
    o = capsys.readouterr().out
    assert f"照啟動紀錄改關 {sess}" in o and f"已關 {sess}" in o
    assert fp.killed == [100]
    assert card.read_card(t)["head"]["status"] == "done"


def test_accept_no_fallback_when_ambiguous(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid, sess = worker_card(root, lead, launcher)
    card.edit_card(t, lambda ct: ct.set_head("owner", "builder"), True)
    other = f"{sess}-2"
    (root / "20_shared/20_work/usage/launch" / f"{other}.json").write_text(
        (root / "20_shared/20_work/usage/launch" / f"{sess}.json").read_text(encoding="utf-8").replace(sess, other),
        encoding="utf-8")
    fp = FakeProcs([{"pid": 100, "ppid": 1, "name": "claude.exe", "cmd": f"claude --name {sess} x"},
                    {"pid": 200, "ppid": 1, "name": "claude.exe", "cmd": f"claude --name {other} x"}])
    monkeypatch.setattr(ss, "list_processes", fp.lister)
    monkeypatch.setattr(ss, "kill_tree", fp.killer)
    assert run(root, "accept", cid, "--verdict", "ok", "--apply") == 0
    assert fp.killed == []
    assert "不關 session" in capsys.readouterr().out
