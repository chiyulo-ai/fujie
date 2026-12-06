"""accept must not crash on bad launch records or unreadable process lists; it warns and still accepts."""
from test_flow import (FakeProcs, card, launcher, lead, procs_for, root, run, ss,  # noqa: F401
                       worker_card)

LAUNCH = "20_shared/20_work/usage/launch"


def test_accept_with_bad_launch_records(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid, sess = worker_card(root, lead, launcher)
    card.edit_card(t, lambda ct: ct.set_head("owner", "builder"), True)
    d = root / LAUNCH
    (d / f"{sess}.json").write_text('{"role": "worker", "card": 123}', encoding="utf-8")
    (d / "empty-1.json").write_text("", encoding="utf-8")
    (d / "list-1.json").write_text("[1]", encoding="utf-8")
    fp = FakeProcs([{"pid": 100, "ppid": 1, "name": "claude.exe", "cmd": f"claude --name {sess} x"},
                    {"pid": 101, "ppid": 1, "name": "claude.exe", "cmd": "claude --name empty-1 x"},
                    {"pid": 102, "ppid": 1, "name": "claude.exe", "cmd": "claude --name list-1 x"}])
    monkeypatch.setattr(ss, "list_processes", fp.lister)
    monkeypatch.setattr(ss, "kill_tree", fp.killer)
    assert run(root, "accept", cid, "--verdict", "ok", "--apply") == 0
    assert "不關 session" in capsys.readouterr().out
    assert fp.killed == []
    assert card.read_card(t)["head"]["status"] == "done"


def test_accept_with_unreadable_process_list(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid, sess = worker_card(root, lead, launcher)
    monkeypatch.setattr(ss, "list_processes", lambda: ss.parse_ps_json("許".encode("cp950") + b'"}'))
    monkeypatch.setattr(ss, "kill_tree", lambda *a, **k: None)
    assert run(root, "accept", cid, "--verdict", "ok", "--apply") == 0
    o = capsys.readouterr().out
    assert "WARN" in o and "不關 session" in o
    assert card.read_card(t)["head"]["status"] == "done"
