"""Card L#### D1-2: dispatch / accept / reject take --now, --next, --log for the lead card; accept passes --as to session_stop."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_flow import (FakeProcs, card, content, launcher, lead, procs_for, root, run,  # noqa: E402,F401
                       snapshot, ss, worker_card)


def last_logs(p, n):
    return [t for _, t in card.log_lines(card.read_card(p))[-n:]]


def test_dispatch_log(root, lead, launcher, capsys):
    c = content(root)
    assert run(root, "dispatch", "--from", str(c), "--title", "x", "--name", "job", "--launcher", str(launcher),
               "--log", "派工理由：測試", "--apply") == 0
    a, b = last_logs(lead, 2)
    assert a.startswith("派 ") and b == "派工理由：測試"
    assert card.lint_card(lead) == []


def test_accept_log_and_as_passed(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid, sess = worker_card(root, lead, launcher)
    fp = procs_for(sess)
    monkeypatch.setattr(ss, "list_processes", fp.lister)
    monkeypatch.setattr(ss, "kill_tree", fp.killer)
    seen = []
    real = ss.stop
    monkeypatch.setattr(ss, "stop", lambda a, *r, **k: seen.append(a.as_) or real(a, *r, **k))
    assert run(root, "accept", cid, "--verdict", "ok", "--now", "n", "--next", "x", "--log", "附記",
               "--apply") == 0
    assert seen == ["lead17"] and fp.killed == [100]
    assert last_logs(lead, 2) == [f"收 {cid}：ok；已關 {sess}", "附記"]
    st = card.read_card(lead)["state"]
    assert st["Now"] == "n" and st["Next"] == "x"


def test_reject_now_next_log(root, lead, launcher, capsys):
    t, cid, sess = worker_card(root, lead, launcher)
    assert run(root, "reject", cid, "--reason", "D1 沒過", "--now", "退 1 張", "--next", "等重交",
               "--log", "附記", "--apply") == 0
    st = card.read_card(lead)["state"]
    assert st["Now"] == "退 1 張" and st["Next"] == "等重交"
    assert last_logs(lead, 2) == [f"退回 {cid}：D1 沒過", "附記"]
    assert card.read_card(t)["head"]["status"] == "doing"
    assert card.lint_card(lead) == []


def test_reject_dry_run_writes_nothing(root, lead, launcher, capsys):
    t, cid, sess = worker_card(root, lead, launcher)
    before = snapshot(root)
    assert run(root, "reject", cid, "--reason", "r", "--now", "n", "--log", "l") == 0
    assert "改 Now" in capsys.readouterr().out
    assert snapshot(root) == before


def test_reject_refuses_bad_lead_state(root, lead, launcher, capsys):
    t, cid, sess = worker_card(root, lead, launcher)
    before = snapshot(root)
    assert run(root, "reject", cid, "--reason", "r", "--now", "字" * 2000, "--apply") == 1
    assert "未動檔" in capsys.readouterr().out
    assert snapshot(root) == before
