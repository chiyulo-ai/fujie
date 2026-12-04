"""Card L####: wf-02 status moves enforced by card.py set / do / accept / reject; review file before accept and
reject --from-review; --force with a Log line; reject --new-worker; lead card from AI_CARD. Fake cards folder only."""
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_flow import (card, content, launcher, lead, procs_for, root, run,  # noqa: E402,F401
                       snapshot, ss, worker_card)


@pytest.fixture(autouse=True)
def no_env_card(monkeypatch):
    monkeypatch.delenv("AI_CARD", raising=False)


def task(root, status, kind="task"):
    name = f"{'lead-' if kind == 'lead' else ''}t-{status}"  # lead cards need a lead short name
    assert run(root, "new", "--kind", kind, "--title", f"t {status}", "--name", name, "--apply") == 0
    p = sorted(card.cards_dir(root).glob(f"*_{name}.md"))[-1]
    card.edit_card(p, lambda ct: ct.set_head("status", status), True)
    return p


def with_evidence(p):
    """Result that passes the evidence check run on moves to review (card L#### D1)."""
    card.edit_card(p, lambda ct: ct.set_section("Result", ["done: x", "證據：abc1234"]), True)


def status(p):
    return card.read_card(p)["head"]["status"]


def logs(p):
    return [t for _, t in card.log_lines(card.read_card(p))]


def hold(monkeypatch, ss, sess):
    fp = procs_for(sess)
    monkeypatch.setattr(ss, "list_processes", fp.lister)
    monkeypatch.setattr(ss, "kill_tree", fp.killer)


# ---------------------------------------------------------------- the table itself (te-06)

def test_table_values():
    assert card.SET_MOVES == {("todo", "doing"), ("doing", "review"), ("blocked", "doing"), ("blocked", "todo")}
    assert card.FLOW_MOVES == {"accept": {("review", "done")}, "reject": {("review", "doing")}}
    assert card.FREE_KINDS == ("lead", "project")


@pytest.mark.parametrize("old,new,via,ok", [
    ("todo", "doing", "set", True), ("todo", "review", "set", False), ("todo", "done", "set", False),
    ("doing", "review", "set", True), ("doing", "done", "set", False), ("doing", "todo", "set", False),
    ("review", "done", "set", False), ("review", "doing", "set", False),
    ("doing", "blocked", "set", True), ("review", "blocked", "do", True), ("done", "blocked", "set", False),
    ("blocked", "doing", "do", True), ("blocked", "todo", "set", True), ("blocked", "review", "set", False),
    ("done", "doing", "set", False), ("doing", "doing", "set", True),
    ("review", "done", "accept", True), ("doing", "done", "accept", False), ("todo", "done", "accept", False),
    ("review", "doing", "reject", True), ("done", "doing", "reject", False), ("doing", "doing", "reject", False),
])
def test_move_problem(old, new, via, ok):
    assert (card.move_problem("task", old, new, via) == "") is ok


@pytest.mark.parametrize("kind", ["lead", "project"])
def test_free_kinds_move_freely(kind):
    assert card.move_problem(kind, "todo", "done", "set") == ""
    assert card.move_problem(kind, "doing", "done", "accept") == ""


# ---------------------------------------------------------------- set / do

@pytest.mark.parametrize("old,new", [("todo", "doing"), ("doing", "review"), ("doing", "blocked"),
                                     ("blocked", "doing"), ("blocked", "todo")])
def test_set_legal(root, capsys, old, new):
    p = task(root, old)
    with_evidence(p)
    assert run(root, "set", str(p), "--status", new, "--apply") == 0
    assert status(p) == new


@pytest.mark.parametrize("old,new,hint", [("todo", "review", "照 wf-02 表"), ("doing", "done", "只經 card.py accept"),
                                          ("review", "doing", "card.py reject"), ("done", "doing", "照 wf-02 表"),
                                          ("done", "blocked", "照 wf-02 表")])
def test_set_illegal_writes_nothing(root, capsys, old, new, hint):
    p = task(root, old)
    before = p.read_bytes()
    capsys.readouterr()
    assert run(root, "set", str(p), "--status", new, "--apply") == 1
    o = capsys.readouterr().out
    assert hint in o and "--force" in o and "未動檔" in o
    assert p.read_bytes() == before


def test_set_force_logs_reason(root, capsys):
    p = task(root, "todo")
    with_evidence(p)
    assert run(root, "set", str(p), "--status", "review", "--force", "補登已交件", "--apply") == 0
    assert status(p) == "review"
    assert logs(p)[-1] == "強制轉換 todo→review（set）：補登已交件"


# card L#### (C6 G4 #3): done only via accept; --force and a bad old status do not open set / do to done
@pytest.mark.parametrize("via", ["set", "do"])
@pytest.mark.parametrize("old", ["todo", "doing", "review", "blocked", "bogus"])
def test_set_do_never_done(root, capsys, via, old):
    p = task(root, old)
    before = p.read_bytes()
    capsys.readouterr()
    extra = ["--now", "x"] if via == "do" else []
    assert run(root, via, str(p), "--status", "done", "--force", "使用者口頭結案", *extra, "--apply") == 1
    o = capsys.readouterr().out
    assert "done 只經 card.py accept" in o and "未動檔" in o
    assert p.read_bytes() == before


def test_force_blank_refused(root, capsys):
    p = task(root, "todo")
    assert run(root, "set", str(p), "--status", "review", "--force", " ", "--apply") == 1  # co-04: refused, nothing changed
    assert "--force 要寫理由" in capsys.readouterr().out and status(p) == "todo"


def test_set_lead_card_unchecked(root, capsys):
    p = task(root, "todo", kind="lead")
    assert run(root, "set", str(p), "--status", "done", "--apply") == 0


def test_do_legal(root, capsys):
    p = task(root, "doing")
    assert run(root, "do", str(p), "--status", "review", "--now", "交 review",
               "--result", "L0001 done: x\n證據：abc1234", "--apply") == 0
    assert status(p) == "review"


def test_do_illegal_writes_nothing(root, capsys):
    p = task(root, "doing")
    before = p.read_bytes()
    capsys.readouterr()
    assert run(root, "do", str(p), "--status", "done", "--now", "x", "--apply") == 1
    assert "只經 card.py accept" in capsys.readouterr().out
    assert p.read_bytes() == before


def test_do_force_logs_reason(root, capsys):
    p = task(root, "review")
    assert run(root, "do", str(p), "--status", "doing", "--force", "作者自己撤回", "--apply") == 0
    assert logs(p)[-1] == "強制轉換 review→doing（do）：作者自己撤回"


# ---------------------------------------------------------------- accept

def test_accept_review_with_review_file(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid, sess = worker_card(root, lead, launcher)
    card.edit_card(t, lambda ct: (ct.set_state("Now", "交 review"), ct.set_state("Next", "等 lead 審")), True)
    hold(monkeypatch, ss, sess)
    assert run(root, "accept", cid, "--verdict", "D1 過", "--apply") == 0
    c = card.read_card(t)
    assert c["head"]["status"] == "done"
    # a2-F17: State follows the accept
    assert c["state"]["Now"].startswith("done（收件 ") and c["state"]["Next"] == ""
    assert not any(x.startswith("強制轉換") for x in logs(t))


@pytest.mark.parametrize("old", ["todo", "doing", "blocked"])
def test_accept_not_review_refused(root, lead, launcher, ss, monkeypatch, capsys, old):
    t, cid, sess = worker_card(root, lead, launcher, status=old)
    hold(monkeypatch, ss, sess)
    before = snapshot(root)
    capsys.readouterr()
    assert run(root, "accept", cid, "--verdict", "x", "--apply") == 1
    o = capsys.readouterr().out
    assert f"accept 只收 status=review 的卡（目前 {old}）" in o and "未動檔" in o
    assert snapshot(root) == before


def test_accept_without_review_file_refused(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid, sess = worker_card(root, lead, launcher, review=False)
    hold(monkeypatch, ss, sess)
    before = snapshot(root)
    capsys.readouterr()
    assert run(root, "accept", cid, "--verdict", "x", "--apply") == 1
    o = capsys.readouterr().out
    assert f"審查結果檔不在：20_shared/20_work/cards/reviews/{cid}.md" in o
    assert "補救：派 reviewer 寫" in o and "--no-review" in o
    assert snapshot(root) == before


def test_accept_force_no_longer_skips_review(root, lead, launcher, ss, monkeypatch, capsys):
    # card L#### (C6 G4 #4): --force is only for moves outside the table, not for "not reviewed"
    t, cid, sess = worker_card(root, lead, launcher, review=False)
    hold(monkeypatch, ss, sess)
    capsys.readouterr()
    assert run(root, "accept", cid, "--verdict", "x", "--force", "分析卡不審", "--apply") == 1
    assert "審查結果檔不在" in capsys.readouterr().out and status(t) == "review"


@pytest.mark.parametrize("body", ["", "---\ntype: Review\n---\n\n", f"10:30 卡 X 審查：<結論>\n", "10:30 卡 X 審查：\n",
                                  "審查中\n"])
def test_accept_stub_review_refused(root, lead, launcher, ss, monkeypatch, capsys, body):
    t, cid, sess = worker_card(root, lead, launcher)
    (card.cards_dir(root) / "reviews" / f"{cid}.md").write_text(body, encoding="utf-8")
    hold(monkeypatch, ss, sess)
    capsys.readouterr()
    assert run(root, "accept", cid, "--verdict", "x", "--apply") == 1
    assert "審查結果檔是佔位" in capsys.readouterr().out
    assert status(t) == "review"


@pytest.mark.parametrize("first,stub", [
    ("", True), ("審查中", True), ("10:30 卡 X 審查：", True), ("10:30 卡 X 審查:", True),
    ("10:30 卡 X 審查：<結論>", True), ("10:30 卡 X 審查：TODO", True), ("10:30 卡 X 審查：…", True),
    ("10:30 卡 X 審查：過，TODO 已清", False), ("10:30 卡 X 審查：要補 <args> 說明", False),
    ("12:12 card L1 Review: 1 to fix", False), ("10:30 審查 合格", False)])
def test_review_stub_whole_verdict_only(first, stub):
    assert card.review_stub(first) is stub


def test_accept_review_mentioning_todo_passes(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid, sess = worker_card(root, lead, launcher)
    (card.cards_dir(root) / "reviews" / f"{cid}.md").write_text(f"10:30 卡 {cid} 審查：過，原 TODO 已清\n",
                                                               encoding="utf-8")
    hold(monkeypatch, ss, sess)
    assert run(root, "accept", cid, "--verdict", "x", "--apply") == 0
    assert status(t) == "done"


def test_accept_no_review(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid, sess = worker_card(root, lead, launcher, review=False)
    hold(monkeypatch, ss, sess)
    capsys.readouterr()
    assert run(root, "accept", cid, "--verdict", "x", "--no-review", "分析卡不審", "--apply") == 0
    assert status(t) == "done"
    assert any(x.startswith("不審收件（審查結果檔不在") and x.endswith("：分析卡不審") for x in logs(t))
    assert not any(x.startswith("強制轉換") for x in logs(t))
    assert "必審範圍" not in capsys.readouterr().out


def test_accept_no_review_blank_refused(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid, sess = worker_card(root, lead, launcher, review=False)
    hold(monkeypatch, ss, sess)
    assert run(root, "accept", cid, "--verdict", "x", "--no-review", " ", "--apply") == 1  # co-04: refused, nothing changed
    assert "--no-review 要寫理由" in capsys.readouterr().out and status(t) == "review"


def test_accept_no_review_must_review_scope_warns(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid, sess = worker_card(root, lead, launcher, review=False)
    card.edit_card(t, lambda ct: ct.set_section("Scope", ["- 可寫：`20_shared/10_agents/claude-code/hooks/`"]), True)
    hold(monkeypatch, ss, sess)
    capsys.readouterr()
    assert run(root, "accept", cid, "--verdict", "x", "--no-review", "小改", "--apply") == 0
    assert "WARN Scope 含 wf-11 必審範圍" in capsys.readouterr().out and status(t) == "done"


def test_accept_no_review_with_review_file_not_logged(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid, sess = worker_card(root, lead, launcher)
    hold(monkeypatch, ss, sess)
    capsys.readouterr()
    assert run(root, "accept", cid, "--verdict", "x", "--no-review", "多帶", "--apply") == 0
    assert "--no-review 不記" in capsys.readouterr().out
    assert not any(x.startswith("不審收件") for x in logs(t))


# ---------------------------------------------------------------- self-close guard (card L####, C6 G4 #2)

@pytest.mark.parametrize("env", [{"AI_SESSION": "OWNER"}, {"AI_ROLE": "worker"}, {"AI_ROLE": "reviewer"},
                                 {"AI_ROLE": "baseline"}])
def test_accept_self_close_refused(root, lead, launcher, ss, monkeypatch, capsys, env):
    t, cid, sess = worker_card(root, lead, launcher)
    hold(monkeypatch, ss, sess)
    for k, v in env.items():
        monkeypatch.setenv(k, sess if v == "OWNER" else v)
    before = snapshot(root)
    capsys.readouterr()
    assert run(root, "accept", cid, "--verdict", "x", "--force", "自己收", "--apply") == 1
    o = capsys.readouterr().out
    assert "accept 不可自收" in o and f"請派工者執行 card.py accept {cid}" in o and "未動檔" in o
    assert snapshot(root) == before


@pytest.mark.parametrize("env", [{"AI_SESSION": "OWNER"}, {"AI_ROLE": "worker"}])
def test_reject_self_close_refused(root, lead, launcher, ss, monkeypatch, capsys, env):
    t, cid, sess = worker_card(root, lead, launcher)
    for k, v in env.items():
        monkeypatch.setenv(k, sess if v == "OWNER" else v)
    before = snapshot(root)
    capsys.readouterr()
    assert run(root, "reject", cid, "--reason", "自己退", "--apply") == 1
    assert "reject 不可自收" in capsys.readouterr().out
    assert snapshot(root) == before


@pytest.mark.parametrize("env", [{}, {"AI_ROLE": "lead", "AI_SESSION": "lead9"},
                                 {"AI_ROLE": "sub-lead", "AI_SESSION": "lead-x"}])
def test_accept_dispatcher_passes(root, lead, launcher, ss, monkeypatch, capsys, env):
    t, cid, sess = worker_card(root, lead, launcher)
    hold(monkeypatch, ss, sess)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    assert run(root, "accept", cid, "--verdict", "x", "--apply") == 0
    assert status(t) == "done"


def test_self_close_skips_free_kinds(monkeypatch):
    monkeypatch.setenv("AI_ROLE", "worker")
    monkeypatch.setenv("AI_SESSION", "me")
    assert card.self_close_problem("lead", "me", "accept", "L1") == ""
    assert card.self_close_problem("task", "me", "accept", "L1").startswith("accept 不可自收")
    assert card.NO_CLOSE_ROLES == ("worker", "reviewer", "baseline")


def test_accept_force_from_doing(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid, sess = worker_card(root, lead, launcher, status="doing")
    hold(monkeypatch, ss, sess)
    assert run(root, "accept", cid, "--verdict", "x", "--force", "使用者要求直接結", "--apply") == 0
    assert "強制轉換 doing→done（accept）：使用者要求直接結" in logs(t)


def test_accept_lead_kind_from_doing(root, lead, launcher, ss, monkeypatch, capsys):
    sub = task(root, "doing", kind="lead")
    card.edit_card(sub, lambda ct: ct.set_section("Result", ["10:00 L done：x", "證據：abc1234；3 passed"]), True)
    assert run(root, "accept", str(sub), "--verdict", "sub-lead 收", "--lead", str(lead), "--apply") == 0
    assert status(sub) == "done"


# ---------------------------------------------------------------- reject

def test_reject_review(root, lead, launcher, capsys):
    t, cid, _ = worker_card(root, lead, launcher)
    assert run(root, "reject", cid, "--reason", "補 D2", "--apply") == 0
    assert status(t) == "doing"


def test_reject_review_empty_reason_fails(root, lead, launcher, capsys):
    t, cid, _ = worker_card(root, lead, launcher)
    before = snapshot(root)
    capsys.readouterr()
    assert run(root, "reject", cid, "--apply") == 1  # review card, no --reason, no --from-review
    assert "--reason 是空的" in capsys.readouterr().out
    assert snapshot(root) == before and status(t) == "review"


def test_reject_done_refused(root, lead, launcher, capsys):
    t, cid, _ = worker_card(root, lead, launcher, status="done")
    before = snapshot(root)
    capsys.readouterr()
    assert run(root, "reject", cid, "--reason", "x", "--apply") == 1
    assert "reject 只收 status=review 的卡（目前 done）" in capsys.readouterr().out
    assert snapshot(root) == before


def test_reject_done_forced(root, lead, launcher, capsys):
    t, cid, _ = worker_card(root, lead, launcher, status="done")
    assert run(root, "reject", cid, "--reason", "結案後發現漏項", "--force", "使用者要重開", "--apply") == 0
    assert status(t) == "doing" and "強制轉換 done→doing（reject）：使用者要重開" in logs(t)


def test_reject_from_review_stub_refused(root, lead, launcher, capsys):
    t, cid, _ = worker_card(root, lead, launcher)
    (card.cards_dir(root) / "reviews" / f"{cid}.md").write_text("10:30 卡 X 審查：<結論>\n", encoding="utf-8")
    capsys.readouterr()
    assert run(root, "reject", cid, "--from-review", "--apply") == 1
    o = capsys.readouterr().out
    assert "審查結果檔是佔位" in o and "補救：" in o
    assert status(t) == "review"


def test_reject_new_worker_clears_owner(root, lead, launcher, capsys):
    t, cid, sess = worker_card(root, lead, launcher)
    capsys.readouterr()
    assert run(root, "reject", cid, "--reason", "換人", "--new-worker", "--apply") == 0
    o = capsys.readouterr().out
    h = card.read_card(t)["head"]
    assert h["status"] == "doing" and h["owner"] == ""
    assert f"card.py dispatch --card {cid} --lead" in o and f"原 session {sess} 未關" in o
    assert logs(t)[-1] == "退回（換人）：換人"


# ---------------------------------------------------------------- lead card from AI_CARD (a3-F06)

def test_reject_writes_callers_sub_lead_card(root, lead, launcher, monkeypatch, capsys):
    t, cid, _ = worker_card(root, lead, launcher)
    assert run(root, "new", "--kind", "lead", "--title", "sub", "--name", "lead-games", "--apply") == 0
    sub = sorted(card.cards_dir(root).glob("*_lead-games.md"))[0]
    monkeypatch.setenv("AI_CARD", str(sub))
    n_main = len(logs(lead))
    assert run(root, "reject", cid, "--reason", "補", "--apply") == 0
    assert logs(sub)[-1] == f"退回 {cid}：補" and len(logs(lead)) == n_main


def test_ai_card_task_or_outside_root_ignored(root, lead, launcher, monkeypatch, tmp_path_factory, capsys):
    t, cid, _ = worker_card(root, lead, launcher)
    monkeypatch.setenv("AI_CARD", str(t))  # a worker's own task card is not a lead card
    assert card_flowmod().lead_card(root, None) == lead
    other = tmp_path_factory.mktemp("elsewhere") / "L0999_lead.md"
    other.write_text(lead.read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setenv("AI_CARD", str(other))
    assert card_flowmod().lead_card(root, None) == lead


def card_flowmod():
    import card_flow
    return card_flow


# ---------------------------------------------------------------- stats exception counts (card L####, C6 G4 #6)

def test_stats_exception_counts(root, capsys):
    p = task(root, "doing")
    card.edit_card(p, lambda ct: [ct.append("Log", ln) for ln in (
        "2026-12-02 10:00 強制轉換 review→doing（do）：作者撤回",
        "2026-12-02 10:01 強制轉換 review→doing（do）：再撤回",
        "2026-12-02 10:02 強制轉換 doing→done（accept）：使用者要結",
        "2026-12-02 10:03 不審收件（審查結果檔不在：x）：分析卡",
        "2026-12-02 10:04 退回未附審查（審查結果檔不在：x）：急",
        "2026-12-02 10:05 備註：不審收件 不算（不在行首）")], True)
    lp = task(root, "doing", kind="lead")
    card.edit_card(lp, lambda ct: ct.append("Log", "2026-12-02 10:06 不審收件（x）：lead 卡不算"), True)
    capsys.readouterr()
    assert run(root, "stats") == 0
    o = capsys.readouterr().out
    assert "強制轉換 review→doing（do）｜2 次" in o and "強制轉換 doing→done（accept）｜1 次" in o
    assert "不審收件｜1 次" in o and "退回未附審查｜1 次" in o
    assert "例外：強制轉換 3 次，不審收件 1 次，退回未附審查 1 次" in o


# ---------------------------------------------------------------- binding to the wf-02 table (C6 G4 #5)

VIAS = ("set", "do", "accept", "reject")


def wf02_table(text: str) -> tuple[list[str], list[list[str]]]:
    """Header cells and rows of the status table under ### wf-02 (the first table after 'Who changes status')."""
    sec = text.split("### wf-02", 1)[1].split("\n### ", 1)[0]
    rows = [ln for ln in sec.split("\n") if ln.startswith("|")]
    cells = [[c.strip() for c in ln.strip().strip("|").split("|")] for ln in rows]
    cells = [r for r in cells if not all(set(c) <= set("-: ") for c in r)]
    return cells[0], cells[1:]


def table_moves(header: list[str], rows: list[list[str]]) -> tuple[set, set]:
    """(old, new, via) allowed by the table, and the free kinds; rows only reachable by --force are skipped."""
    ci, vi = header.index("Change"), header.index("Via")
    moves, free = set(), set()
    for r in rows:
        change, via = r[ci], r[vi]
        ticks = set(re.findall(r"`([^`]+)`", via))
        words = set(re.findall(r"[a-z-]+", change))
        if {"lead", "project"} & words and "→" not in change:
            free |= {"lead", "project"} & words
            continue
        if "--force" in via or "→" not in change:
            continue
        left, right = change.split("→", 1)
        new = next(s for s in card.STATUSES if s in re.findall(r"[a-z]+", right))
        lw = re.findall(r"[a-z]+", left)
        olds = [s for s in card.STATUSES if s != "done"] if "any" in lw else [s for s in card.STATUSES if s in lw]
        for v in ticks & set(VIAS):
            moves |= {(o, new, v) for o in olds if o != new}
    return moves, free


def code_moves() -> set:
    res = set()
    for v in VIAS:
        for o in card.STATUSES:
            for n in card.STATUSES:
                if o == n:
                    continue
                hard = card.done_problem("task", n) if v in ("set", "do") else ""
                if not hard and card.move_problem("task", o, n, v) == "":
                    res.add((o, n, v))
    return res


# G2 decision 2 rows, written as K3 is expected to: the parser is tested now, the real table below when it lands
SAMPLE_TABLE = """### wf-02
| Change | Who | Via |
|---|---|---|
| todo → doing | The session taking it | `set`, `do` |
| doing → review | Author | `set`, `do` |
| review → done | Dispatching lead or sub-lead | `accept` only |
| review → doing | Dispatching lead or sub-lead | `reject` only |
| todo, doing, review → blocked | Owner | `set`, `do` |
| blocked → doing | Owner | `set`, `do` |
| blocked → todo | Dispatching lead or sub-lead | `set`, `do` |
| Outside the table (incl. done → any) | lead, sub-lead | `--force "<reason>"`, written to Log |
| kind lead, project | Self | not checked |
"""


def test_table_parser_on_sample():
    moves, free = table_moves(*wf02_table(SAMPLE_TABLE))
    assert moves == code_moves()
    assert free == set(card.FREE_KINDS)


def test_code_matches_wf02_table():
    here = Path(__file__).resolve()
    rb = next((d / "10_rulebook" for d in here.parents if (d / "10_rulebook" / "10_collaboration").is_dir()), None)
    assert rb, "找不到 10_rulebook"
    header, rows = wf02_table((rb / "10_collaboration" / "workflow.md").read_text(encoding="utf-8"))
    if "Via" not in header:
        pytest.xfail("wf-02 表還沒有 Via 欄（K3 未套）")
    moves, free = table_moves(header, rows)
    assert moves == code_moves()
    assert free == set(card.FREE_KINDS)
