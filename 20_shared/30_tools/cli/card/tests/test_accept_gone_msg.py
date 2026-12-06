"""W06: accept with no worker process prints the same 'gone' sentence session_stop.stop() prints."""
from test_flow import (FakeProcs, card, launcher, lead, procs_for, root, run, ss,  # noqa: F401
                       worker_card)


def test_accept_gone_prints_shared_sentence(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid, sess = worker_card(root, lead, launcher)
    fp = FakeProcs([])
    monkeypatch.setattr(ss, "list_processes", fp.lister)
    monkeypatch.setattr(ss, "kill_tree", fp.killer)
    assert run(root, "accept", cid, "--verdict", "ok", "--apply") == 0
    o = capsys.readouterr().out
    assert ss.gone_message(sess) in o
    assert "非 Claude agent 請手動關" in o
    assert "找不到 session" not in o
    assert fp.killed == []
    assert card.read_card(t)["head"]["status"] == "done"
