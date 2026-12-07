"""Card W0947 (S-1): verify blocks the move to done (accept, set/do --status done); --skip-verify passes with a Log line.
Fake cards folder and process table only; verify scripts are written into the test's own tmp root."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_flow import (card, launcher, lead, procs_for, root, run, snapshot, ss,  # noqa: E402,F401
                       worker_card)


def add_verify(root, p, code: int, lines: int = 25, cmd: str | None = None) -> None:
    script = root / f"v{code}.py"
    script.write_text("import sys\n" + "".join(f"print('line{i}')\n" for i in range(1, lines + 1))
                      + f"sys.exit({code})\n", encoding="utf-8")
    cmd = cmd or f'"{sys.executable}" {script.name}'
    p.write_text(p.read_text(encoding="utf-8").replace("created:", f"{card.VERIFY_KEY}: {cmd}\ncreated:", 1),
                 encoding="utf-8")


def fake_procs(monkeypatch, ss, sess):
    fp = procs_for(sess)
    monkeypatch.setattr(ss, "list_processes", fp.lister)
    monkeypatch.setattr(ss, "kill_tree", fp.killer)
    return fp


def test_constants():
    assert (card.VERIFY_BLOCK_TAIL_LINES, card.VERIFY_TAIL_LINES) == (20, 5)


def test_accept_refuses_on_nonzero_and_prints_last_20(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid, sess = worker_card(root, lead, launcher)
    add_verify(root, t, 3)
    fp = fake_procs(monkeypatch, ss, sess)
    before = snapshot(root)
    capsys.readouterr()
    assert run(root, "accept", cid, "--verdict", "ok", "--apply") == 1
    o = capsys.readouterr().out
    assert "FAIL 驗法結束碼 3，不可到 done" in o
    tail = [ln.split("｜")[-1] for ln in o.splitlines() if "驗法輸出｜" in ln]
    assert tail == [f"line{i}" for i in range(6, 26)]
    # W0961: the refusal is recorded in the task card's Open and Log; nothing else changes
    assert "--skip-verify" in o and "FAIL status 未改（verify 失敗已記卡 Open 與 Log）" in o
    after = snapshot(root)
    assert {k for k in set(before) | set(after) if before.get(k) != after.get(k)} == {t}
    assert fp.killed == []
    tc = card.read_card(t)
    assert tc["head"]["status"] == "review" and "〔verify 失敗 #1" in tc["state"]["Open"]


def test_accept_dry_run_also_refuses(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid, sess = worker_card(root, lead, launcher)
    add_verify(root, t, 1, lines=2)
    fake_procs(monkeypatch, ss, sess)
    assert run(root, "accept", cid, "--verdict", "ok") == 1


def test_accept_passes_on_zero(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid, sess = worker_card(root, lead, launcher)
    add_verify(root, t, 0)
    fake_procs(monkeypatch, ss, sess)
    assert run(root, "accept", cid, "--verdict", "ok", "--verbose", "--apply") == 0
    assert "OK 驗法結束碼 0" in capsys.readouterr().out
    tc = card.read_card(t)
    assert tc["head"]["status"] == "done"
    assert not any("略過驗法" in x for _, x in card.log_lines(tc))


def test_accept_skip_verify_logs_reason(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid, sess = worker_card(root, lead, launcher)
    add_verify(root, t, 3)
    fake_procs(monkeypatch, ss, sess)
    assert run(root, "accept", cid, "--verdict", "ok", "--skip-verify", "外部服務停機", "--apply") == 0
    tc = card.read_card(t)
    assert tc["head"]["status"] == "done"
    logs = [x for _, x in card.log_lines(tc)]
    assert any(x.startswith("略過驗法（") and x.endswith("）：外部服務停機") for x in logs)
    assert "驗法輸出" not in capsys.readouterr().out  # skipped, not run


def test_accept_skip_verify_needs_reason(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid, sess = worker_card(root, lead, launcher)
    add_verify(root, t, 0)
    fake_procs(monkeypatch, ss, sess)
    assert run(root, "accept", cid, "--verdict", "ok", "--skip-verify", " ", "--apply") == 1
    assert "--skip-verify 要寫理由" in capsys.readouterr().out


def test_accept_refuses_unrunnable_verify(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid, sess = worker_card(root, lead, launcher)
    add_verify(root, t, 0, cmd="echo $HOME")
    fake_procs(monkeypatch, ss, sess)
    assert run(root, "accept", cid, "--verdict", "ok", "--apply") == 1
    o = capsys.readouterr().out
    assert "FAIL 驗法含 shell 符號" in o and "不跑，不可到 done：echo $HOME" in o
    assert card.read_card(t)["head"]["status"] == "review"


def test_accept_without_verify_unchanged(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid, sess = worker_card(root, lead, launcher)
    fake_procs(monkeypatch, ss, sess)
    assert run(root, "accept", cid, "--verdict", "ok", "--skip-verify", "x", "--verbose", "--apply") == 0
    assert "卡沒有 verify：--skip-verify 不記" in capsys.readouterr().out
    assert not any("略過驗法" in x for _, x in card.log_lines(card.read_card(t)))


def test_set_done_blocks_and_skips(root, lead, capsys):
    """lead / project cards may go done through set / do; the same gate applies."""
    add_verify(root, lead, 2, lines=3)
    before = lead.read_bytes()
    assert run(root, "set", lead.name[:5], "--status", "done", "--apply") == 1
    o = capsys.readouterr().out
    assert "FAIL 驗法結束碼 2，不可到 done" in o and "FAIL status 未改" in o
    assert card.read_card(lead)["head"]["status"] != "done" and lead.read_bytes() != before  # W0961 record
    assert run(root, "set", lead.name[:5], "--status", "done", "--skip-verify", "人工驗過", "--apply") == 0
    c = card.read_card(lead)
    assert c["head"]["status"] == "done"
    assert card.log_lines(c)[-1][1].endswith("）：人工驗過")


def test_do_done_blocks_and_skips(root, lead, capsys):
    add_verify(root, lead, 2, lines=3)
    before = lead.read_bytes()
    assert run(root, "do", lead.name[:5], "--status", "done", "--apply") == 1
    assert "FAIL 驗法結束碼 2，不可到 done" in capsys.readouterr().out
    assert card.read_card(lead)["head"]["status"] != "done" and lead.read_bytes() != before  # W0961 record
    assert run(root, "do", lead.name[:5], "--status", "done", "--skip-verify", "人工驗過", "--apply") == 0
    c = card.read_card(lead)
    assert c["head"]["status"] == "done"
    assert any(x.endswith("）：人工驗過") for _, x in card.log_lines(c))


def test_review_still_warns_only(root, lead, launcher, capsys):
    t, cid, _ = worker_card(root, lead, launcher, status="doing")
    add_verify(root, t, 3)
    capsys.readouterr()
    assert run(root, "set", cid, "--status", "review", "--apply") == 0
    o = capsys.readouterr().out
    assert "WARN 驗法結束碼 3（不擋）" in o
    assert len([ln for ln in o.splitlines() if "驗法輸出｜" in ln]) == 5
    assert card.read_card(t)["head"]["status"] == "review"
