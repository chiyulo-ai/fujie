"""Card W0961 (S-1): status cancel needs --reason and logs it; a blocked verify is written into Open as
`verify 失敗 #n` (count from Log), the 3rd time hints the turn-blocked command. Fake cards folder only."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_flow import card, content, launcher, lead, procs_for, root, run, snapshot, ss  # noqa: E402,F401
from test_state import logs, status, task  # noqa: E402
from test_verify_gate import add_verify  # noqa: E402


@pytest.fixture(autouse=True)
def no_env_card(monkeypatch):
    monkeypatch.delenv("AI_CARD", raising=False)
    monkeypatch.delenv("AI_ROLE", raising=False)


def test_constants():
    assert card.STATUSES == ("todo", "doing", "blocked", "review", "done", "cancel")
    assert card.CLOSED == ("done", "cancel")
    assert (card.VERIFY_FAIL_TAG, card.VERIFY_FAIL_BLOCK_AT) == ("verify 失敗 #", 3)
    assert card.CARD_TOOL_REL == "20_shared/30_tools/cli/card/card.py"


# ---------------------------------------------------------------- cancel

@pytest.mark.parametrize("old,new,ok", [
    ("todo", "cancel", True), ("doing", "cancel", True), ("blocked", "cancel", True), ("review", "cancel", True),
    ("done", "cancel", False), ("cancel", "doing", False), ("cancel", "todo", False), ("cancel", "blocked", False),
])
def test_move_problem_cancel(old, new, ok):
    assert (card.move_problem("task", old, new, "set") == "") is ok


@pytest.mark.parametrize("via", ["set", "do"])
def test_cancel_logs_reason(root, capsys, via):
    p = task(root, "doing")
    extra = ["--now", "取消"] if via == "do" else []
    assert run(root, via, str(p), "--status", "cancel", "--reason", "需求撤回", *extra, "--apply") == 0
    assert status(p) == "cancel"
    assert "取消 doing→cancel：需求撤回" in logs(p)
    assert card.lint_card(p) == []


@pytest.mark.parametrize("via", ["set", "do"])
@pytest.mark.parametrize("reason", [None, " "])
def test_cancel_without_reason_refused(root, capsys, via, reason):
    p = task(root, "todo")
    before = p.read_bytes()
    capsys.readouterr()
    args = [via, str(p), "--status", "cancel", *(["--reason", reason] if reason is not None else []), "--apply"]
    assert run(root, *args) == 1
    assert "--status cancel 要寫理由" in capsys.readouterr().out
    assert p.read_bytes() == before


def test_reason_without_cancel_refused(root, capsys):
    p = task(root, "todo")
    before = p.read_bytes()
    assert run(root, "set", str(p), "--status", "doing", "--reason", "x", "--apply") == 1
    assert "--reason 只配 --status cancel" in capsys.readouterr().out
    assert p.read_bytes() == before


def test_cancel_is_closed(root, capsys):
    p = task(root, "cancel")
    before = p.read_bytes()
    assert run(root, "set", str(p), "--status", "doing", "--apply") == 1
    assert "--force" in capsys.readouterr().out and p.read_bytes() == before


def test_cancel_dry_run_writes_nothing(root, capsys):
    p = task(root, "doing")
    before = p.read_bytes()
    assert run(root, "set", str(p), "--status", "cancel", "--reason", "x") == 0
    assert "乾跑：會在 Log 記 取消 doing→cancel：x" in capsys.readouterr().out
    assert p.read_bytes() == before


@pytest.mark.parametrize("via", ["set", "do"])
@pytest.mark.parametrize("role", ["worker", "reviewer", "baseline"])
def test_cancel_refused_for_worker_roles(root, capsys, monkeypatch, via, role):
    p = task(root, "doing")
    before = p.read_bytes()
    capsys.readouterr()
    monkeypatch.setenv("AI_ROLE", role)
    assert run(root, via, str(p), "--status", "cancel", "--reason", "x", "--apply") == 1
    assert f"--status cancel 只給派工者（AI_ROLE={role}）" in capsys.readouterr().out
    assert p.read_bytes() == before


@pytest.mark.parametrize("via", ["set", "do"])
def test_cancel_refused_for_card_owner(root, capsys, monkeypatch, via):
    # W1016: like self_close_problem, the card's own owner may not cancel it even without a worker AI_ROLE
    p = task(root, "doing")
    card.edit_card(p, lambda ct: ct.set_head("owner", "w-own"), True)
    before = p.read_bytes()
    capsys.readouterr()
    monkeypatch.setenv("AI_ROLE", "lead")
    monkeypatch.setenv("AI_SESSION", "w-own")
    assert run(root, via, str(p), "--status", "cancel", "--reason", "x", "--apply") == 1
    assert "--status cancel 只給派工者（AI_SESSION=w-own 是這張卡的 owner）" in capsys.readouterr().out
    assert p.read_bytes() == before
    monkeypatch.setenv("AI_SESSION", "lead9")
    assert run(root, via, str(p), "--status", "cancel", "--reason", "x", "--apply") == 0
    assert status(p) == "cancel"


def test_cancel_role_problem_free_kinds(monkeypatch):
    monkeypatch.setenv("AI_SESSION", "me")
    assert card.cancel_role_problem("lead", "L1", "me") == ""
    assert card.cancel_role_problem("task", "L1", "me").startswith("--status cancel 只給派工者（AI_SESSION=me")
    assert card.cancel_role_problem("task", "L1", "") == ""


@pytest.mark.parametrize("role", ["lead", "sub-lead", ""])
def test_cancel_allowed_for_dispatchers(root, capsys, monkeypatch, role):
    p = task(root, "doing")
    monkeypatch.setenv("AI_ROLE", role)
    assert run(root, "set", str(p), "--status", "cancel", "--reason", "x", "--apply") == 0
    assert status(p) == "cancel"


def test_worker_may_still_block(root, capsys, monkeypatch):
    p = task(root, "doing")
    monkeypatch.setenv("AI_ROLE", "worker")
    assert run(root, "set", str(p), "--status", "blocked", "--apply") == 0


def test_list_status_cancel(root, capsys):
    task(root, "cancel")
    capsys.readouterr()
    assert run(root, "list", "--status", "cancel") == 0
    assert "t-cancel" in capsys.readouterr().out


# ---------------------------------------------------------------- verify failure write-back

def fail_done(root, p, capsys, apply=True):
    capsys.readouterr()
    rc = run(root, "set", str(p), "--status", "done", *(["--apply"] if apply else []))
    return rc, capsys.readouterr().out


def test_verify_fail_writes_open_and_log(root, lead, capsys):
    card.edit_card(lead, lambda ct: ct.set_state("Open", "問 A 的事"), True)
    add_verify(root, lead, 2, lines=25)
    rc, o = fail_done(root, lead, capsys)
    assert rc == 1 and "已在卡 Open 記 verify 失敗 #1（末 20 行）" in o
    c = card.read_card(lead)
    assert c["head"]["status"] != "done"
    op = c["state"]["Open"]
    assert op.startswith("問 A 的事；〔verify 失敗 #1（") and op.endswith("line25〕")
    assert "結束碼 2）：line6｜line7｜" in op and "line5｜" not in op
    assert any(x.startswith("verify 失敗 #1：結束碼 2（") for x in logs(lead))
    assert card.lint_card(lead) == []


def test_verify_fail_counts_and_hints_blocked_at_3(root, lead, capsys):
    add_verify(root, lead, 1, lines=3)
    for n in (1, 2):
        rc, o = fail_done(root, lead, capsys)
        assert rc == 1 and f"verify 失敗 #{n}" in o and "轉 blocked" not in o
    rc, o = fail_done(root, lead, capsys)
    cid = card.read_card(lead)["head"]["id"]
    assert f"同卡第 3 次 verify 失敗：轉 blocked（不自動改）：python 20_shared/30_tools/cli/card/card.py set {cid} " \
           f"--status blocked --apply" in o
    c = card.read_card(lead)
    assert c["state"]["Open"].count("〔verify 失敗 #") == 1 and "〔verify 失敗 #3（" in c["state"]["Open"]
    assert c["head"]["status"] != "blocked"  # hint only
    assert [x.split("：")[0] for x in logs(lead) if x.startswith("verify 失敗 #")] == \
           ["verify 失敗 #1", "verify 失敗 #2", "verify 失敗 #3"]


def test_verify_fail_dry_run_writes_nothing(root, lead, capsys):
    add_verify(root, lead, 1, lines=3)
    before = lead.read_bytes()
    rc, o = fail_done(root, lead, capsys, apply=False)
    assert rc == 1 and "乾跑：會在卡 Open 記 verify 失敗 #1" in o and "FAIL 未動檔" in o
    assert lead.read_bytes() == before


def test_verify_not_run_is_recorded(root, lead, capsys):
    add_verify(root, lead, 0, cmd="python -c 1;2")
    rc, o = fail_done(root, lead, capsys)
    assert rc == 1 and "驗法含 shell 符號" in card.read_card(lead)["state"]["Open"]


def test_verify_fail_open_keeps_cap():
    tail = [f"x{i:03d}" * 30 for i in range(20)]
    op = card.verify_fail_open("前文；〔verify 失敗 #1（01:00，結束碼 1）：old〕", 2, "02:00", "結束碼 1", tail, 300)
    assert len(op) <= 300 and op.startswith("前文；〔verify 失敗 #2（02:00，結束碼 1）：…")
    assert "old" not in op and op.endswith("x019〕")


def test_verify_fail_open_strips_brackets():
    op = card.verify_fail_open("", 1, "01:00", "結束碼 1", ["a〔b〕c"], 1000)
    assert op == "〔verify 失敗 #1（01:00，結束碼 1）：a[b]c〕"
