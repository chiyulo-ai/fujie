"""Card L#### D4 (a2-F09): accept also closes rev-<id>[-<n>] and old reviewer-<id>[-<n>], through session_stop's permit."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_flow import (FakeProcs, card, launcher, lead, root, run, ss, worker_card,  # noqa: E402,F401
                       )


def reviewer_rec(root, name, t):
    rec = {"session": name, "role": "reviewer", "card": str(t)}
    (root / "20_shared/20_work/usage/launch" / f"{name}.json").write_text(json.dumps(rec), encoding="utf-8")


def setup(root, lead, launcher, ss, monkeypatch, records=True, tag="reviewer"):
    t, cid, sess = worker_card(root, lead, launcher)
    names = [f"{tag}-{cid}", f"{tag}-{cid}-2", f"{tag}-L9999"]
    ps = [{"pid": 100, "ppid": 1, "name": "claude.exe", "cmd": f"claude --name {sess} x"}]
    for i, n in enumerate(names):
        ps.append({"pid": 200 + i, "ppid": 1, "name": "claude.exe", "cmd": f"claude --name {n} x"})
        if records:
            reviewer_rec(root, n, t)
    fp = FakeProcs(ps)
    monkeypatch.setattr(ss, "list_processes", fp.lister)
    monkeypatch.setattr(ss, "kill_tree", fp.killer)
    return t, cid, sess, fp


def test_accept_closes_reviewers(root, lead, launcher, ss, monkeypatch):
    t, cid, sess, fp = setup(root, lead, launcher, ss, monkeypatch)
    card.main(["--root", str(root), "state", str(lead), "--waiting", f"reviewer-{cid} 審 {cid}｜until: 2026-12-02 13:50",
               "--apply"])
    assert run(root, "accept", cid, "--verdict", "ok", "--apply") == 0
    assert fp.killed == [100, 200, 201]
    lc = card.read_card(lead)
    assert card.log_lines(lc)[-1][1] == f"收 {cid}：ok；已關 {sess}、reviewer-{cid}、reviewer-{cid}-2"
    assert lc["state"]["Waiting"] == "" and lc["state"]["Running"] == ""


def test_accept_closes_short_named_reviewers(root, lead, launcher, ss, monkeypatch):
    t, cid, sess, fp = setup(root, lead, launcher, ss, monkeypatch, tag="rev")
    assert run(root, "accept", cid, "--verdict", "ok", "--apply") == 0
    assert fp.killed == [100, 200, 201]
    assert card.log_lines(card.read_card(lead))[-1][1] == f"收 {cid}：ok；已關 {sess}、rev-{cid}、rev-{cid}-2"


def test_reviewer_refused_only_warns(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid, sess, fp = setup(root, lead, launcher, ss, monkeypatch, records=False)
    assert run(root, "accept", cid, "--verdict", "ok", "--apply") == 0
    o = capsys.readouterr().out
    assert f"WARN 不關 reviewer-{cid}：" in o and "沒有啟動紀錄" in o
    assert fp.killed == [100]
    assert card.read_card(t)["head"]["status"] == "done"


def test_dry_run_names_reviewers(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid, sess, fp = setup(root, lead, launcher, ss, monkeypatch)
    before = t.read_bytes()
    assert run(root, "accept", cid, "--verdict", "ok") == 0
    assert f"關 reviewer-{cid}、reviewer-{cid}-2；" in capsys.readouterr().out
    assert fp.killed == [] and t.read_bytes() == before


def test_already_done_still_closes_reviewers(root, lead, launcher, ss, monkeypatch):
    t, cid, sess, fp = setup(root, lead, launcher, ss, monkeypatch)
    card.edit_card(t, lambda ct: ct.set_head("status", "done"), True)
    assert run(root, "accept", cid, "--verdict", "ok", "--apply") == 0
    assert 200 in fp.killed and 201 in fp.killed and 202 not in fp.killed
