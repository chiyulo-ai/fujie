"""Tests for card.py dispatch / accept / reject (card_flow.py). Fake cards folder, fake launcher, fake process table; no real session is opened or closed."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import card  # noqa: E402
import card_flow  # noqa: E402

CONTENT = """## Goal
- 做一件事

## Done when
- D1 測試過

## Scope
- 可寫：`x/`
"""

FAKE_LAUNCHER = r'''import json, sys
from pathlib import Path
args = sys.argv[1:]
log = Path(__file__).with_name("calls.json")
calls = json.loads(log.read_text(encoding="utf-8")) if log.exists() else []
calls.append(args)
log.write_text(json.dumps(calls), encoding="utf-8")
if "FAILME" in Path(__file__).read_text(encoding="utf-8").split("#MODE:")[-1]:
    print("[launch] FAIL 開不起來")
    sys.exit(2)
cid = args[args.index("--card") + 1]
print("[launch] OK 已開 %s-%s（strong/medium，pid 1，here）" % (args[args.index("--type") + 1], cid))
#MODE:ok
'''


@pytest.fixture()
def root(tmp_path, monkeypatch):
    (tmp_path / "10_rulebook").mkdir()
    (tmp_path / "20_shared" / "20_work" / "cards").mkdir(parents=True)
    (tmp_path / "20_shared" / "20_work" / "usage" / "launch").mkdir(parents=True)
    monkeypatch.setenv("AI_MACHINE", "testbox")
    monkeypatch.delenv("AI_ROOT", raising=False)
    monkeypatch.delenv("CC_USAGE_DIR", raising=False)
    monkeypatch.chdir(tmp_path)
    return tmp_path


def run(root, *args):
    return card.main(["--root", str(root), *args])


@pytest.fixture()
def lead(root):
    assert run(root, "new", "--kind", "lead", "--title", "lead", "--name", "lead", "--apply") == 0
    p = sorted(card.cards_dir(root).glob("*_lead.md"))[0]
    card.edit_card(p, lambda ct: ct.set_head("owner", "lead17"), True)
    return p


@pytest.fixture()
def launcher(root):
    d = root / "fake"
    d.mkdir()
    p = d / "fake_launcher.py"
    p.write_text(FAKE_LAUNCHER, encoding="utf-8")
    return p


def content(root):
    p = root / "content.md"
    p.write_text(CONTENT, encoding="utf-8")
    return p


def calls(launcher):
    f = launcher.with_name("calls.json")
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else []


def task_cards(root):
    return [p for p in card.all_cards(root) if card.read_card(p)["head"]["kind"] == "task"]


def snapshot(root):
    return {p: p.stat().st_mtime_ns for p in root.rglob("*") if p.is_file()}


# ---------------------------------------------------------------- dispatch

def test_dispatch_dry_run_writes_nothing(root, lead, launcher, capsys):
    c = content(root)
    before = snapshot(root)
    assert run(root, "dispatch", "--from", str(c), "--title", "x", "--launcher", str(launcher)) == 0
    assert "乾跑" in capsys.readouterr().out
    assert snapshot(root) == before
    assert calls(launcher) == []


def test_dispatch_one_call(root, lead, launcher, capsys):
    c = content(root)
    assert run(root, "dispatch", "--from", str(c), "--title", "做事", "--name", "job", "--type", "builder",
               "--launcher", str(launcher), "--apply") == 0
    [t] = task_cards(root)
    tc = card.read_card(t)
    cid = tc["head"]["id"]
    assert card.lint_card(t) == []
    assert tc["sections"]["Goal"] == "- 做一件事"
    assert tc["sections"]["Done when"] == "- D1 測試過"
    assert tc["order"].count("Goal") == 1
    assert calls(launcher) == [["worker", "--card", cid, "--type", "builder"]]
    lc = card.read_card(lead)
    assert lc["state"]["Running"] == f"{cid} builder-{cid}"
    assert card.log_lines(lc)[-1][1] == f"派 {cid}（builder-{cid}）：做事"
    assert card.lint_card(lead) == []


def test_dispatch_non_ascii_title_needs_short(root, lead, launcher, capsys):
    c = content(root)
    before = snapshot(root)
    assert run(root, "dispatch", "--from", str(c), "--title", "做事", "--launcher", str(launcher), "--apply") == 1
    assert "--short" in capsys.readouterr().out
    assert run(root, "dispatch", "--from", str(c), "--title", "x", "--short", "Bad_Name",
               "--launcher", str(launcher), "--apply") == 1
    assert snapshot(root) == before and calls(launcher) == []
    assert run(root, "dispatch", "--from", str(c), "--title", "做事", "--short", "do-job",
               "--launcher", str(launcher), "--apply") == 0
    [t] = task_cards(root)
    assert t.name.isascii() and t.name.endswith("_do-job.md")


def test_dispatch_refuses_duplicate_or_missing_sections(root, lead, launcher, capsys):
    c = root / "bad.md"
    c.write_text("## Goal\n- a\n\n## Goal\n- b\n\n## Scope\n- s\n", encoding="utf-8")
    before = snapshot(root)
    assert run(root, "dispatch", "--from", str(c), "--title", "x", "--launcher", str(launcher), "--apply") == 1
    o = capsys.readouterr().out
    assert "段名重複：Goal" in o and "缺 ## Done when" in o and "未動檔" in o
    assert snapshot(root) == before
    assert calls(launcher) == []


def test_dispatch_launcher_fails_then_resume_without_duplicate(root, lead, launcher, capsys):
    launcher.write_text(FAKE_LAUNCHER.replace("#MODE:ok", "#MODE:FAILME"), encoding="utf-8")
    c = content(root)
    assert run(root, "dispatch", "--from", str(c), "--title", "x", "--name", "job",
               "--launcher", str(launcher), "--apply") == 2
    o = capsys.readouterr().out
    [t] = task_cards(root)
    cid = card.read_card(t)["head"]["id"]
    assert "停在：開 worker" in o and f"已做：建卡 {cid}" in o and f"dispatch --card {cid}" in o
    assert card.read_card(lead)["state"]["Running"] == ""
    launcher.write_text(FAKE_LAUNCHER, encoding="utf-8")
    assert run(root, "dispatch", "--card", cid, "--launcher", str(launcher), "--apply") == 0
    assert len(task_cards(root)) == 1
    assert card.read_card(lead)["state"]["Running"] == f"{cid} builder-{cid}"


def test_dispatch_without_launcher_creates_card_and_prints_manual_steps(root, lead, monkeypatch, capsys):
    # W01: no launcher installed (fujie alone): card + lead Running, manual steps, exit 0
    monkeypatch.delenv("AI_AGENT", raising=False)
    c = content(root)
    assert run(root, "dispatch", "--from", str(c), "--title", "x", "--name", "job") == 0
    assert "沒有啟動器" in capsys.readouterr().out
    assert task_cards(root) == []
    assert run(root, "dispatch", "--from", str(c), "--title", "x", "--name", "job", "--apply") == 0
    o = capsys.readouterr().out
    [t] = task_cards(root)
    cid = card.read_card(t)["head"]["id"]
    assert f"[card] OK 已建卡；沒有啟動器，請手動開 worker：開 1 個 agent session（名稱 builder-{cid}" in o
    assert card.read_card(lead)["state"]["Running"] == f"{cid} builder-{cid}"
    assert card.lint_card(t) == [] and card.lint_card(lead) == []


def test_find_launcher_reads_settings_and_ai_agent(root, monkeypatch):
    a = root / "agents" / "a.py"
    b = root / "agents" / "b.py"
    a.parent.mkdir()
    b.write_text("", encoding="utf-8")
    table = {"vendor-a": "agents/a.py", "vendor-b": "agents/b.py"}
    monkeypatch.setattr(card_flow.C, "load_setting", lambda r, k, d: table if k == card_flow.LAUNCHERS_KEY else d)
    monkeypatch.delenv("AI_AGENT", raising=False)
    assert card_flow.find_launcher(root) == b  # first that exists
    a.write_text("", encoding="utf-8")
    assert card_flow.find_launcher(root) == a
    monkeypatch.setenv("AI_AGENT", "vendor-b")
    assert card_flow.find_launcher(root) == b
    monkeypatch.setattr(card_flow.C, "load_setting", lambda r, k, d: {"vendor-a": "agents/none.py"})
    assert card_flow.find_launcher(root) is None


def test_launchers_default_fixed():
    # te-06
    assert card_flow.LAUNCHERS_DEFAULT == {"claude-code": "20_shared/10_agents/claude-code/launch/launch.py"}


# ---------------------------------------------------------------- accept / reject

class FakeProcs:
    """Stands in for list_processes / kill_tree of session_stop."""

    def __init__(self, procs):
        self.procs = procs
        self.killed = []

    def lister(self):
        return [p for p in self.procs if p["pid"] not in self.killed]

    def killer(self, procs, pid):
        self.killed += [pid] + [p["pid"] for p in procs if p["ppid"] == pid]


@pytest.fixture()
def ss(monkeypatch):
    mod = card_flow.load_session_stop(Path("/nonexistent"))
    monkeypatch.setattr(card_flow, "SS", mod)
    return mod


def worker_card(root, lead, launcher, status="review", result="10:00 done：x\n證據：abc1234；3 passed",
                review=True):
    """review: write a real cards/reviews/<id>.md (card L####: accept needs it)."""
    c = content(root)
    assert run(root, "dispatch", "--from", str(c), "--title", "x", "--name", "job",
               "--launcher", str(launcher), "--apply") == 0
    [t] = task_cards(root)
    cid = card.read_card(t)["head"]["id"]
    sess = f"builder-{cid}"

    def fn(ct):
        ct.set_head("status", status)
        ct.set_head("owner", sess)
        i, end = ct._span("Result")
        ct.lines[i + 1:end] = result.split("\n") + [""]
    card.edit_card(t, fn, True)
    if review:
        rd = card.cards_dir(root) / "reviews"
        rd.mkdir(exist_ok=True)
        (rd / f"{cid}.md").write_text(f"10:30 卡 {cid} 審查：過\n", encoding="utf-8")
    rec = {"session": sess, "role": "worker", "card": str(t)}
    (root / "20_shared/20_work/usage/launch" / f"{sess}.json").write_text(json.dumps(rec), encoding="utf-8")
    return t, cid, sess


def procs_for(sess, git=False):
    ps = [{"pid": 100, "ppid": 1, "name": "claude.exe", "cmd": f"claude --name {sess} x"}]
    if git:
        ps.append({"pid": 101, "ppid": 100, "name": "git.exe", "cmd": "git commit -m x"})
    return FakeProcs(ps)


def test_accept_one_call(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid, sess = worker_card(root, lead, launcher)
    fp = procs_for(sess)
    monkeypatch.setattr(ss, "list_processes", fp.lister)
    monkeypatch.setattr(ss, "kill_tree", fp.killer)
    capsys.readouterr()
    assert run(root, "accept", cid, "--verdict", "D1 過", "--lines", "1", "--apply") == 0
    o = capsys.readouterr().out
    assert "10:00 done：x" in o and "證據：" not in o
    assert fp.killed == [100]
    tc = card.read_card(t)
    assert tc["head"]["status"] == "done"
    # L#### D2: verdict plus the review file path
    assert card.log_lines(tc)[-1][1] == f"收件（lead17）：D1 過；審查 20_shared/20_work/cards/reviews/{cid}.md"
    lc = card.read_card(lead)
    assert lc["state"]["Running"] == ""
    assert card.log_lines(lc)[-1][1] == f"收 {cid}：D1 過；已關 {sess}"
    assert card.lint_card(t) == [] and card.lint_card(lead) == []


def test_accept_short_output_by_default(root, lead, launcher, ss, monkeypatch, capsys):
    """L#### T1: default prints no Result head and no per-step OK lines; --verbose keeps them."""
    t, cid, sess = worker_card(root, lead, launcher)
    fp = procs_for(sess)
    monkeypatch.setattr(ss, "list_processes", fp.lister)
    monkeypatch.setattr(ss, "kill_tree", fp.killer)
    capsys.readouterr()
    assert run(root, "accept", cid, "--verdict", "ok", "--apply") == 0
    o = capsys.readouterr().out
    assert "10:00 done：x" not in o and "Result（前" not in o
    # L#### N4: the accept gate adds 1 total line
    assert [ln for ln in o.splitlines() if ln.strip()] == ["[card] OK 收件檢查%s：過" % "（lint、card-schema、report-format、秘密掃描）",
                                                           f"[card] OK 已收 {cid}；已關 {sess}；lead 卡 {lead.name} Running、Log 已寫"]


def test_accept_verbose_keeps_details(root, lead, launcher, ss, monkeypatch, capsys):
    """L#### T1: --verbose prints the Result head as before."""
    t, cid, sess = worker_card(root, lead, launcher)
    fp = procs_for(sess)
    monkeypatch.setattr(ss, "list_processes", fp.lister)
    monkeypatch.setattr(ss, "kill_tree", fp.killer)
    capsys.readouterr()
    assert run(root, "accept", cid, "--verdict", "ok", "--verbose", "--apply") == 0
    o = capsys.readouterr().out
    assert "10:00 done：x" in o and f"--- {cid} Result（前" in o


def test_accept_clears_waiting_running(root, lead, launcher, ss, monkeypatch):
    """L#### D2: accept empties the task card's Waiting and Running; Now says done."""
    t, cid, sess = worker_card(root, lead, launcher)

    def fn(ct):
        ct.set_state("Now", "交 review")
        ct.set_state("Waiting", "reviewer-x 審查")
        ct.set_state("Running", "pytest 背景")
    card.edit_card(t, fn, True)
    fp = procs_for(sess)
    monkeypatch.setattr(ss, "list_processes", fp.lister)
    monkeypatch.setattr(ss, "kill_tree", fp.killer)
    assert run(root, "accept", cid, "--verdict", "ok", "--apply") == 0
    st = card.read_card(t)["state"]
    assert st["Now"].startswith("done（收件 ") and st["Waiting"] == "" and st["Running"] == ""


def test_send_review_logs_task_card(root, lead, launcher, capsys):
    """L#### D2 / a2-F16: the 送審 line lands on the task card; dry run writes nothing."""
    t, cid, _ = worker_card(root, lead, launcher)
    before = t.read_bytes()
    assert run(root, "send-review", cid, "--reviewer", f"reviewer-{cid}") == 0
    assert t.read_bytes() == before
    assert run(root, "send-review", cid, "--reviewer", f"reviewer-{cid}", "--apply") == 0
    assert card.log_lines(card.read_card(t))[-1][1] == \
        f"送審（reviewer-{cid}）：結果檔 20_shared/20_work/cards/reviews/{cid}.md"
    assert run(root, "send-review", cid, "--reviewer", "a b", "--apply") == 1  # co-04: refused, nothing changed


def test_accept_already_done_finishes_lead_side(root, lead, launcher, ss, monkeypatch, capsys):
    # card L#### #4: a sub-lead set the check card done by hand (Log 收件), the lead's accept then FAILed and the
    # card stayed on the lead's Running; accept now leaves the card as is and does the session / lead-card part
    t, cid, sess = worker_card(root, lead, launcher, status="done")
    fp = procs_for(sess)
    monkeypatch.setattr(ss, "list_processes", fp.lister)
    monkeypatch.setattr(ss, "kill_tree", fp.killer)
    before = content(root).read_text(encoding="utf-8"), t.read_bytes()
    capsys.readouterr()
    assert run(root, "accept", cid, "--verdict", "ok") == 0  # dry run
    o = capsys.readouterr().out
    assert f"[card] SKIP {cid} 已是 done" in o and "FAIL" not in o and t.read_bytes() == before[1]
    assert run(root, "accept", cid, "--verdict", "D1 過", "--apply") == 0
    assert t.read_bytes() == before[1]  # card untouched: no second 收件 line
    assert fp.killed == [100]
    lc = card.read_card(lead)
    assert lc["state"]["Running"] == ""
    assert card.log_lines(lc)[-1][1] == f"收 {cid}：D1 過；已關 {sess}"


def test_accept_already_done_still_warns_evidence(root, lead, launcher, ss, monkeypatch, capsys):
    # review L#### nit 3: a hand-done card without evidence must not be accepted silently; WARN, not a refusal
    t, cid, sess = worker_card(root, lead, launcher, status="done", result="10:00 done：x\n證據：見對話")
    monkeypatch.setattr(ss, "list_processes", procs_for(sess).lister)
    capsys.readouterr()
    assert run(root, "accept", cid, "--verdict", "ok") == 0
    o = capsys.readouterr().out
    assert "[card] WARN" in o and "Result 沒有提交 hash" in o and "[card] FAIL" not in o


def test_accept_dry_run_writes_nothing(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid, sess = worker_card(root, lead, launcher)
    fp = procs_for(sess)
    monkeypatch.setattr(ss, "list_processes", fp.lister)
    monkeypatch.setattr(ss, "kill_tree", fp.killer)
    before = snapshot(root)
    assert run(root, "accept", cid, "--verdict", "ok") == 0
    assert "乾跑" in capsys.readouterr().out
    assert snapshot(root) == before and fp.killed == []


def test_accept_refuses_when_git_child_running(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid, sess = worker_card(root, lead, launcher)
    fp = procs_for(sess, git=True)
    monkeypatch.setattr(ss, "list_processes", fp.lister)
    monkeypatch.setattr(ss, "kill_tree", fp.killer)
    before = snapshot(root)
    assert run(root, "accept", cid, "--verdict", "ok", "--apply") == 1
    o = capsys.readouterr().out
    assert "git 子行程" in o and "pid 101" in o and "未動檔" in o
    assert snapshot(root) == before and fp.killed == []


def test_accept_session_gone_still_closes_card(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid, sess = worker_card(root, lead, launcher)
    fp = FakeProcs([])
    monkeypatch.setattr(ss, "list_processes", fp.lister)
    monkeypatch.setattr(ss, "kill_tree", fp.killer)
    assert run(root, "accept", cid, "--verdict", "ok", "--apply") == 0
    assert "SKIP" in capsys.readouterr().out
    assert card.read_card(t)["head"]["status"] == "done"
    assert card.read_card(lead)["state"]["Running"] == ""


def test_accept_refuses_card_failing_evidence(root, lead, launcher, ss, monkeypatch, capsys):
    """Card L#### row 5: accept runs check.py --only evidence on the card; FAIL refuses, exit 1, nothing written."""
    t, cid, sess = worker_card(root, lead, launcher, result="10:00 done：x\n證據：見對話")
    fp = procs_for(sess)
    monkeypatch.setattr(ss, "list_processes", fp.lister)
    monkeypatch.setattr(ss, "kill_tree", fp.killer)
    before = snapshot(root)
    assert run(root, "accept", cid, "--verdict", "ok", "--apply") == 1
    o = capsys.readouterr().out
    assert "evidence 檢查不過" in o and "未動檔" in o
    assert snapshot(root) == before and fp.killed == []


def test_accept_sets_lead_now_next(root, lead, launcher, ss, monkeypatch, capsys):
    """Card L#### row 2: --now / --next go into the lead card in the same edit as Running and Log."""
    t, cid, sess = worker_card(root, lead, launcher)
    monkeypatch.setattr(ss, "list_processes", FakeProcs([]).lister)
    assert run(root, "accept", cid, "--verdict", "ok", "--now", "收完 1 張", "--next", "派下一張", "--apply") == 0
    st = card.read_card(lead)["state"]
    assert st["Now"] == "收完 1 張" and st["Next"] == "派下一張" and st["Running"] == ""
    assert card.lint_card(lead) == []


def test_dispatch_sets_lead_now_next(root, lead, launcher, capsys):
    c = content(root)
    assert run(root, "dispatch", "--from", str(c), "--title", "x", "--name", "job", "--launcher", str(launcher),
               "--now", "派 1 張", "--next", "等交件", "--apply") == 0
    st = card.read_card(lead)["state"]
    assert st["Now"] == "派 1 張" and st["Next"] == "等交件" and st["Running"]


def test_accept_refuses_empty_result(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid, sess = worker_card(root, lead, launcher, result="")
    monkeypatch.setattr(ss, "list_processes", FakeProcs([]).lister)
    before = snapshot(root)
    assert run(root, "accept", cid, "--verdict", "ok", "--apply") == 1
    assert "Result 是空的" in capsys.readouterr().out
    assert snapshot(root) == before


def test_accept_kill_fails_reports_step(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid, sess = worker_card(root, lead, launcher)
    fp = procs_for(sess)
    monkeypatch.setattr(ss, "list_processes", fp.lister)
    monkeypatch.setattr(ss, "kill_tree", lambda procs, pid: None)
    assert run(root, "accept", cid, "--verdict", "ok", "--apply") == 2
    o = capsys.readouterr().out
    assert f"停在：關 {sess}" in o and f"已做：{cid} 改 done" in o
    assert card.read_card(lead)["state"]["Running"] == f"{cid} {sess}"


def test_reject_one_call(root, lead, launcher, capsys):
    t, cid, sess = worker_card(root, lead, launcher)
    assert run(root, "reject", cid, "--reason", "D2 沒附測試") == 0
    assert card.read_card(t)["head"]["status"] == "review"
    assert run(root, "reject", cid, "--reason", "D2 沒附測試", "--apply") == 0
    tc = card.read_card(t)
    assert tc["head"]["status"] == "doing"
    assert tc["state"]["Next"] == "退回：D2 沒附測試；改完再交 review"
    assert card.log_lines(card.read_card(lead))[-1][1] == f"退回 {cid}：D2 沒附測試"
    assert card.lint_card(t) == []
    o = capsys.readouterr().out
    # L#### D4: one paste-ready SendMessage line
    line = f'SendMessage({{"to": "{sess}", "message": "{cid} rejected, see card"}})'
    assert f"[card] WARN 通知未送（沒有送訊器（環境變數 AI_SEND_CMD 沒設））；照貼：{line}" in o.splitlines()


def test_reject_notice_without_owner(root, lead, launcher, capsys):
    """L####: no program route reaches a live session; reject must say the notice was NOT sent."""
    t, cid, _ = worker_card(root, lead, launcher)
    card.edit_card(t, lambda ct: ct.set_head("owner", ""), True)
    assert run(root, "reject", cid, "--reason", "x", "--apply") == 0
    o = capsys.readouterr().out
    assert "通知 worker：" not in o
    line = f'SendMessage({{"to": "<session>", "message": "{cid} rejected, see card"}})'
    assert f"[card] WARN 通知未送：卡的 owner 是空的；查 lead 卡 Running 找 session，換掉 <session> 照貼：{line}" in o


def test_reject_from_review(root, lead, launcher, capsys):
    """Card L####: reason comes from the review file's first line, so the lead need not read it first."""
    t, cid, _ = worker_card(root, lead, launcher, review=False)
    assert run(root, "reject", cid, "--from-review", "--apply") == 1  # card L#### D3: refused, nothing written
    assert "審查結果檔不在：20_shared/20_work/cards/reviews/" in capsys.readouterr().out
    rd = card.cards_dir(root) / "reviews"
    rd.mkdir(exist_ok=True)
    (rd / f"{cid}.md").write_text(f"---\ntype: Review\n---\n\n18:21 卡 {cid} 審查：要補 2 項\n1. blocking D1\n",
                                  encoding="utf-8")
    assert run(root, "reject", cid, "--from-review", "--reason", "先補 D1", "--apply") == 0
    want = f"先補 D1；18:21 卡 {cid} 審查：要補 2 項（見 20_shared/20_work/cards/reviews/{cid}.md）"
    assert card.read_card(t)["state"]["Next"] == f"退回：{want}；改完再交 review"
    assert run(root, "reject", cid, "--apply") == 1  # card is doing now: refused before the empty reason (L####)


def test_running_helpers():
    assert card_flow.run_add("", "L0001 b-L0001", "L0001") == "L0001 b-L0001"
    assert card_flow.run_add("L0002 x；L0001 old", "L0001 new", "L0001") == "L0002 x；L0001 new"
    assert card_flow.run_drop("L0002 x；L0001 new", "L0001") == "L0002 x"
    assert card_flow.run_drop("L00010 y；L0001 z", "L0001") == "L00010 y"


# ---------------------------------------------------------------- lead default (card L####)

def test_lead_default_skips_sub_lead_cards(root, lead):
    assert run(root, "new", "--kind", "lead", "--title", "marketing", "--name", "lead-marketing", "--apply") == 0
    assert card_flow.lead_card(root, None) == lead


def test_lead_default_fails_when_two_main_leads(root, lead):
    assert run(root, "new", "--kind", "lead", "--title", "lead2", "--name", "lead", "--apply") == 0
    with pytest.raises(card.CardError):
        card_flow.lead_card(root, None)


def test_lead_default_only_sub_leads_fails(root):
    for n in ("lead-a", "lead-b"):
        assert run(root, "new", "--kind", "lead", "--title", n, "--name", n, "--apply") == 0
    with pytest.raises(card.CardError):
        card_flow.lead_card(root, None)


def test_lead_default_single_sub_lead_still_used(root):
    assert run(root, "new", "--kind", "lead", "--title", "a", "--name", "lead-a", "--apply") == 0
    p = card_flow.lead_card(root, None)
    assert p.name.endswith("_lead-a.md")


# ---------------------------------------------------------------- quota Log line (card L####)

def write_quota(root, text=None, age_min=1, five=72.0, seven=75.0):
    p = root / "20_shared/20_work/usage/quota.json"
    if text is None:
        import time
        t = time.time()
        text = json.dumps({"captured_epoch": t - age_min * 60,
                           "five_hour": {"used_percentage": five, "resets_at": t + 3600},
                           "seven_day": {"used_percentage": seven, "resets_at": t + 86400}})
    p.write_text(text, encoding="utf-8")


def worker_log(root):
    [t] = task_cards(root)
    return [b for _, b in card.log_lines(card.read_card(t))]


def test_quota_line_on_dispatch_and_accept(root, lead, launcher, ss, monkeypatch, capsys):
    write_quota(root)
    t, cid, sess = worker_card(root, lead, launcher)
    logs = worker_log(root)
    q = [b for b in logs if b.startswith("開工額度")]
    assert len(q) == 1 and q[0].startswith("開工額度（strong/medium）：5h 72%｜7d 75%｜讀數 ")
    # L#### D2 / a2-F16: the dispatch line sits on the task card, right before the quota line
    i = logs.index(q[0])
    assert logs[i - 1] == f"派工（{card.read_card(lead)['head']['id']} lead17）：開 builder"
    fp = procs_for(sess)
    monkeypatch.setattr(ss, "list_processes", fp.lister)
    monkeypatch.setattr(ss, "kill_tree", fp.killer)
    write_quota(root, five=80.5, seven=76.0)
    assert run(root, "accept", cid, "--verdict", "D1 過", "--apply") == 0
    logs = worker_log(root)
    assert logs[-1] == f"收件（lead17）：D1 過；審查 20_shared/20_work/cards/reviews/{cid}.md"
    assert logs[-2].startswith("收工額度（strong/medium）：5h 80.5%｜7d 76%｜讀數 ")
    assert card.lint_card(t) == []


def test_quota_missing_file_says_unknown(root, lead, launcher, capsys):
    c = content(root)
    assert run(root, "dispatch", "--from", str(c), "--title", "x", "--name", "job",
               "--launcher", str(launcher), "--apply") == 0
    assert "開工額度（strong/medium）：額度未知（讀不到 quota.json）" in worker_log(root)


def test_quota_broken_file_says_unknown(root, lead, launcher, capsys):
    write_quota(root, text="{not json")
    c = content(root)
    assert run(root, "dispatch", "--from", str(c), "--title", "x", "--name", "job",
               "--launcher", str(launcher), "--apply") == 0
    assert "開工額度（strong/medium）：額度未知（讀不到 quota.json）" in worker_log(root)


@pytest.mark.parametrize("text, why", [
    ('{"five_hour": {"used_percentage": 1, "resets_at": 1}}', "沒有讀數時刻"),
    ('[1, 2]', "讀不到 quota.json"),
])
def test_quota_bad_shape_says_unknown(root, text, why):
    write_quota(root, text=text)
    assert card_flow.quota_log(root, "收工", "strong/medium") == f"收工額度（strong/medium）：額度未知（{why}）"


def test_quota_windows_unreadable_says_unknown(root):
    import time
    write_quota(root, text=json.dumps({"captured_epoch": time.time(), "five_hour": "x"}))
    assert card_flow.quota_log(root, "收工", "") == "收工額度（等級未填）：額度未知（5h、7d 都讀不到）"


def test_quota_stale_says_unknown(root):
    write_quota(root, age_min=30)
    s = card_flow.quota_log(root, "開工", "strong/medium")
    assert s.startswith("開工額度（strong/medium）：額度未知（讀數 30 分前，逾 15 分）") or "讀數 29 分前" in s


def test_quota_loader_failure_does_not_block(root, lead, launcher, monkeypatch, capsys):
    def boom():
        raise RuntimeError("x")
    monkeypatch.setattr(card_flow, "load_quota_reader", boom)
    c = content(root)
    assert run(root, "dispatch", "--from", str(c), "--title", "x", "--name", "job",
               "--launcher", str(launcher), "--apply") == 0
    assert "開工額度（strong/medium）：額度未知（RuntimeError）" in worker_log(root)


def test_quota_settings_constants():
    assert card_flow.QUOTA_STALE_KEY == "common.quota.reading_stale_minutes"
    assert card_flow.QUOTA_STALE_DEFAULT == 15
    assert card_flow.QUOTA_WINDOWS == (("five_hour", "5h"), ("seven_day", "7d"))
    assert card_flow.QUOTA_READER_DIR.as_posix().endswith("20_shared/30_tools/components/quota-reader")


def test_quota_does_not_load_agent_hooks(root):
    # card L####: the shared CLI must not import claude-code's hooks/common.py
    # Fresh interpreter: in a combined pytest run other test folders have already put
    # 10_agents modules into this process's sys.modules (card L####).
    import subprocess
    write_quota(root)
    code = (
        "import sys, json\n"
        "from pathlib import Path\n"
        "sys.path.insert(0, sys.argv[1])\n"
        "import card_flow\n"
        "line = card_flow.quota_log(Path(sys.argv[2]), '開工', 'strong/medium')\n"
        "bad = sorted(n for n, m in list(sys.modules.items()) if n.startswith('ai_hooks_common')"
        " or '10_agents' in str(getattr(m, '__file__', '') or ''))\n"
        "sys.stdout.buffer.write(json.dumps({'line': line, 'bad': bad}).encode('utf-8'))\n"
    )
    r = subprocess.run([sys.executable, "-c", code, str(Path(card_flow.__file__).parent), str(root)],
                       capture_output=True, cwd=str(root))
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")
    out = json.loads(r.stdout.decode("utf-8"))
    assert "5h 72%" in out["line"], out["line"]
    assert out["bad"] == []


def test_parallel_dispatch_keeps_both_running(root, lead):
    """#4: two dispatches writing the lead card at once both stay on Running (read-modify-write inside the lock)."""
    import threading
    import time

    def add(item, cid):
        def fn(cur):
            time.sleep(0.3)  # widen the window: the other writer starts while this one holds the read value
            return card_flow.run_add(cur, item, cid)
        return fn

    ts = [threading.Thread(target=card_flow.lead_update, args=(lead, cid, f"派 {cid}", add(f"{cid} builder-{cid}", cid)))
          for cid in ("L0901", "L0902")]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    running = card.read_card(lead)["state"]["Running"]
    assert "L0901 builder-L0901" in running and "L0902 builder-L0902" in running
    assert [x[1] for x in card.log_lines(card.read_card(lead))][-2:] in (["派 L0901", "派 L0902"], ["派 L0902", "派 L0901"])
