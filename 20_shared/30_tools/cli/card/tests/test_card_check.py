"""Tests for card.py checks and the check-card triggers in accept / do / set / dispatch --checks (card_check.py, card L####). Fake cards folder and launcher from test_flow."""
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import card  # noqa: E402
import card_check  # noqa: E402
from test_flow import content, launcher, lead, procs_for, root, run, snapshot, ss, task_cards  # noqa: E402,F401
from test_flow import worker_card as _worker_card  # noqa: E402



def worker_card(root, lead, launcher, review=False, **kw):
    """No review file by default: one would mark the card reviewed and waive the check card (card L####)."""
    return _worker_card(root, lead, launcher, review=review, **kw)


PARTIAL = "10:00 partial：5 項中完成 3\n證據：abc1234；3 passed"


def accept(root, launcher, ss, monkeypatch, lead, result=PARTIAL):
    t, cid, sess = worker_card(root, lead, launcher, result=result, review=True)
    fp = procs_for(sess)
    monkeypatch.setattr(ss, "list_processes", fp.lister)
    monkeypatch.setattr(ss, "kill_tree", fp.killer)
    assert run(root, "accept", cid, "--verdict", "收 partial", "--apply") == 0
    return t, cid


def report(root, launcher, lead, result=PARTIAL):
    """Worker reports through `card.py do --result` (status review): the trigger path that still opens a check card
    after card L#### D1 waived accepted cards."""
    t, cid, _ = worker_card(root, lead, launcher, result="")
    assert run(root, "do", cid, "--result", result, "--apply") == 0
    return t, cid


def drafts(root):
    d = root / card_check.DRAFT_DIR_REL
    return sorted(d.glob("*.md")) if d.is_dir() else []


def mark(p):
    return card.read_card(p)["head"].get("checked_by", "")


def test_problem_lines():
    def c(res, status="review", open_=""):
        return {"sections": {"Result": res}, "head": {"status": status}, "state": {"Open": open_}}
    assert card_check.problem(c("10:00 L0001 partial：5 項中完成 3")) == "L0001 partial：5 項中完成 3"
    assert card_check.problem(c("10:00 L0001 failed：x")).endswith("failed：x")
    assert card_check.problem(c("10:00 blocked：缺授權")) == "blocked：缺授權"
    assert card_check.problem(c("10:00 L0001 done：x")) == ""
    assert card_check.problem(c("10:00 L0001 done：partial 不算")) == ""
    assert card_check.problem(c("", "blocked", "等 API")) == "blocked：等 API"
    assert card_check.problem(c("", "doing")) == ""


def test_dispose_matches_handover_line():
    # card L####: a lead card Log line handed L#### to its sub-lead; the check card L#### was still dispatched
    rx = card_check.DISPOSE_RE
    assert rx.search("已轉 L0680 處理 L0725") and rx.search("轉給 L0680") and rx.search("免開檢查卡")
    assert rx.search("處置") and rx.search("不開檢查卡") and rx.search("resolved") and rx.search("handed to L0680")
    assert not rx.search("派 L0730（builder-L0730）：檢查 L0725") and not rx.search("轉檔完成")


def test_accept_partial_opens_no_check_card(root, lead, launcher, ss, monkeypatch, capsys):
    # card L#### D1 (review blocking): accepting is the lead's disposition -> no WARN, no draft, no pending mark
    t, cid = accept(root, launcher, ss, monkeypatch, lead)
    o = capsys.readouterr().out
    assert drafts(root) == [] and mark(t) == ""
    assert "要開檢查卡" not in o and f"[card] SKIP {cid} 不開檢查卡：已 accept" in o


def test_report_partial_writes_draft_and_pending(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid = report(root, launcher, lead)
    o = capsys.readouterr().out
    [d] = drafts(root)
    key = d.stem.split("-")[1]
    assert mark(t) == f"pending#{key}"
    assert f"--checks {cid}" in o and "不等使用者" in o
    text = d.read_text(encoding="utf-8")
    assert "partial：5 項中完成 3" in text and "## Done when" in text and "唯讀" in text
    assert card.lint_card(t) == []


def test_accept_done_opens_nothing(root, lead, launcher, ss, monkeypatch, capsys):
    t, _ = accept(root, launcher, ss, monkeypatch, lead, result="10:00 done：x\n證據：abc1234；3 passed")
    assert drafts(root) == [] and mark(t) == ""


def test_accept_dry_run_still_writes_nothing(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid, sess = worker_card(root, lead, launcher, result=PARTIAL, review=True)
    fp = procs_for(sess)
    monkeypatch.setattr(ss, "list_processes", fp.lister)
    monkeypatch.setattr(ss, "kill_tree", fp.killer)
    before = snapshot(root)
    assert run(root, "accept", cid, "--verdict", "x") == 0
    assert "檢查卡" not in capsys.readouterr().out  # card L#### D1: accepting waives it, dry run included
    assert snapshot(root) == before


def test_dispatch_checks_marks_and_second_time_refused(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid = report(root, launcher, lead)
    [d] = drafts(root)
    key = d.stem.split("-")[1]
    capsys.readouterr()
    assert run(root, "dispatch", "--from", str(d), "--title", f"檢查 {cid}", "--short", f"check-{cid.lower()}-{key}",
               "--checks", cid, "--launcher", str(launcher), "--apply") == 0
    new = [p for p in task_cards(root) if p != t]
    assert len(new) == 1
    nid = card.read_card(new[0])["head"]["id"]
    assert mark(t) == f"{nid}#{key}"
    assert f"開檢查卡 {nid}" in card.log_lines(card.read_card(t))[-1][1]
    # D5: same problem a second time opens nothing
    assert card_check.need(root, t) is None
    before = snapshot(root)
    assert run(root, "dispatch", "--from", str(d), "--title", "again", "--short", "again",
               "--checks", cid, "--launcher", str(launcher), "--apply") == 1
    o = capsys.readouterr().out
    assert f"已有檢查卡 {nid}" in o and "未動檔" in o
    assert snapshot(root) == before and len(task_cards(root)) == 2
    assert card_check.trigger(root, t, True) is None and len(drafts(root)) == 1


def test_trigger_twice_before_dispatch_keeps_one_draft(root, lead, launcher, ss, monkeypatch, capsys):
    t, _ = report(root, launcher, lead)
    m = mark(t)
    assert card_check.trigger(root, t, True)["pending"] is True
    assert len(drafts(root)) == 1 and mark(t) == m


def test_new_problem_after_check_opens_again(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid = report(root, launcher, lead)
    card_check.mark_dispatched(t, "L9999", card_check.need(root, t)["key"])
    assert card_check.need(root, t) is None

    def fn(ct):
        i, end = ct._span("Result")
        ct.lines[i + 1:end] = ["11:00 L failed：另一件", ""]
    card.edit_card(t, fn, True)
    info = card_check.need(root, t)
    assert info and not info["pending"]


def test_set_blocked_triggers(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid, _ = worker_card(root, lead, launcher, status="doing", result="")
    card.edit_card(t, lambda ct: ct.set_state("Open", "API 遭擋"), True)
    assert run(root, "set", cid, "--status", "blocked", "--apply") == 0
    [d] = drafts(root)
    assert mark(t).startswith("pending#") and "blocked：API 遭擋" in d.read_text(encoding="utf-8")


def test_do_blocked_triggers(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid, _ = worker_card(root, lead, launcher, status="doing", result="")
    assert run(root, "do", cid, "--status", "blocked", "--open", "缺授權", "--apply") == 0
    assert mark(t).startswith("pending#") and len(drafts(root)) == 1
    assert card.lint_card(t) == []


def test_checks_lists_running_and_pending(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid, _ = worker_card(root, lead, launcher, result=PARTIAL)  # still on lead Running, status review
    capsys.readouterr()
    assert run(root, "checks", "--json") == 0
    res = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert [x["id"] for x in res["need"]] == [cid] and res["need"][0]["pending"] is False
    before = snapshot(root)
    assert run(root, "checks") == 0 and snapshot(root) == before  # read-only without --apply
    assert run(root, "checks", "--apply") == 0
    assert "--checks " + cid in capsys.readouterr().out and mark(t).startswith("pending#")


def test_checks_none(root, lead, capsys):
    assert run(root, "checks", "--json") == 0
    assert json.loads(capsys.readouterr().out.strip().splitlines()[-1])["need"] == []


def checks_json(root, capsys):
    capsys.readouterr()
    assert run(root, "checks", "--json") == 0
    return json.loads(capsys.readouterr().out.strip().splitlines()[-1])


def waived_by_id(res):
    return {x["id"]: x["why"] for x in res["waived"]}


def test_checks_waived_when_waiting_on_user_or_card(root, lead, launcher, ss, monkeypatch, capsys):
    # card L#### D1: Open / Waiting says 待使用者 or 等 Lxxxx -> rule 4b does not ask for a check card
    t, cid, _ = worker_card(root, lead, launcher, result=PARTIAL)
    for item, text in (("Open", "待使用者選付費做法"), ("Waiting", "等 L0325 收件")):
        assert [x["id"] for x in checks_json(root, capsys)["need"]] == [cid]
        card.edit_card(t, lambda ct: ct.set_state(item, text), True)
        res = checks_json(root, capsys)
        assert res["need"] == [] and item in waived_by_id(res)[cid]
        card.edit_card(t, lambda ct: ct.set_state(item, ""), True)


def test_checks_waived_when_lead_log_disposes(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid, _ = worker_card(root, lead, launcher, result=PARTIAL)
    card.edit_card(lead, lambda ct: ct.append("Log", "2026-11-30 21:53 L9999 不另開檢查卡，等使用者"), True)
    assert [x["id"] for x in checks_json(root, capsys)["need"]] == [cid]  # other card's line does not count
    card.edit_card(lead, lambda ct: ct.append("Log", f"2026-11-30 21:54 {cid} 不另開檢查卡，等 L0325"), True)
    res = checks_json(root, capsys)
    assert res["need"] == [] and waived_by_id(res) == {cid: "lead 卡 Log 已寫處置"}


def test_checks_waived_after_accept(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid = report(root, launcher, lead)  # do --result marks pending; after accept it is done + pending
    assert mark(t).startswith("pending#")
    fp = procs_for(f"builder-{cid}")
    monkeypatch.setattr(ss, "list_processes", fp.lister)
    monkeypatch.setattr(ss, "kill_tree", fp.killer)
    assert run(root, "accept", cid, "--verdict", "收 partial", "--no-review", "不審：測試", "--apply") == 0
    res = checks_json(root, capsys)
    assert res["need"] == [] and waived_by_id(res) == {cid: "已 accept"}


def test_checks_waived_after_reject_and_reviewer(root, lead, launcher, ss, monkeypatch, capsys):
    t2, cid2, _ = worker_card(root, lead, launcher, result=PARTIAL)
    card.edit_card(t2, lambda ct: (ct.set_head("status", "doing"), ct.append("Log", "2026-11-30 22:00 退回：補測試")), True)
    assert waived_by_id(checks_json(root, capsys))[cid2] == "已 reject"
    card.edit_card(t2, lambda ct: ct.set_head("status", "review"), True)
    assert [x["id"] for x in checks_json(root, capsys)["need"]] == [cid2]  # reported again after the reject
    rv = root / card_check.REVIEW_DIR_REL / f"{cid2}.md"
    rv.parent.mkdir(parents=True, exist_ok=True)
    rv.write_text("審查中\n", encoding="utf-8")
    res = checks_json(root, capsys)
    assert res["need"] == [] and waived_by_id(res)[cid2] == "已開 reviewer"
    capsys.readouterr()
    assert run(root, "checks") == 0
    assert f"[card] SKIP {cid2} 不開檢查卡：已開 reviewer" in capsys.readouterr().out
    # review nit: a reject after the review starts a new round; the old review file no longer waives the next report
    later = (datetime.fromtimestamp(rv.stat().st_mtime) + timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M")
    card.edit_card(t2, lambda ct: ct.append("Log", f"{later} 退回：再補"), True)
    res = checks_json(root, capsys)  # status stays review (the worker reported again): neither waiver applies
    assert [x["id"] for x in res["need"]] == [cid2] and cid2 not in waived_by_id(res)


def test_do_status_doing_prints_watch_hint(root, lead, launcher, ss, monkeypatch, capsys):
    # card L#### D2: back to doing with an owner and drive auto -> the watch reopens the owner
    t, cid, _ = worker_card(root, lead, launcher, result=PARTIAL)
    owner = card.read_card(t)["head"]["owner"]
    capsys.readouterr()
    # review -> doing is reject's move (card L####); --force keeps this hint test on `do`
    assert owner and run(root, "do", cid, "--status", "doing", "--force", "測試", "--apply") == 0
    assert f"看門會重開 {owner}，不要手動 launch" in capsys.readouterr().out
    assert run(root, "do", cid, "--status", "doing") == 0  # dry run: no hint
    assert "看門會重開" not in capsys.readouterr().out
    flag = root / "20_shared/20_work/usage/pause.flag"  # review nit: same filter as launch.py, pause flag included
    flag.parent.mkdir(parents=True, exist_ok=True)
    flag.write_text("x", encoding="utf-8")
    assert run(root, "do", cid, "--status", "doing", "--apply") == 0
    assert "看門會重開" not in capsys.readouterr().out
    flag.unlink()
    card.edit_card(t, lambda ct: ct.set_head("drive", "wait"), True)
    assert run(root, "do", cid, "--status", "doing", "--apply") == 0
    assert "看門會重開" not in capsys.readouterr().out


def test_checks_waived_progress_partial_while_doing(root, lead, launcher, ss, monkeypatch, capsys):
    # card L#### #3: a sub-lead card still at doing / todo updates its partial Result as work moves on; each new
    # wording made a new key and rule 4b asked for a second check card on the same card
    t, cid, _ = worker_card(root, lead, launcher, status="doing", result="18:43 partial：7 項中完成 5，第 1 款完成")
    res = checks_json(root, capsys)
    assert res["need"] == [] and waived_by_id(res)[cid] == "進度 partial（status doing）"
    card.edit_card(t, lambda ct: ct.set_head("status", "todo"), True)
    assert checks_json(root, capsys)["need"] == []
    # submitted for review -> it is a report again
    card.edit_card(t, lambda ct: ct.set_head("status", "review"), True)
    assert [x["id"] for x in checks_json(root, capsys)["need"]] == [cid]
    # failed / blocked at doing still count
    card.edit_card(t, lambda ct: ct.set_head("status", "doing"), True)

    def fn(ct):
        i, end = ct._span("Result")
        ct.lines[i + 1:end] = ["19:01 L failed：建置壞", ""]
    card.edit_card(t, fn, True)
    assert [x["id"] for x in checks_json(root, capsys)["need"]] == [cid]


def test_template_placeholders_all_filled(root):
    info = {"id": "L0001", "key": "abcd1234", "problem": "p", "card": "20_shared\\20_work\\cards\\L0001_x.md"}
    text = card_check.render_draft(info)
    assert "<" not in text.replace("<!--", "") or all(x not in text for x in ("<card>", "<key>", "<problem>", "<card_path>"))
    fill_path = root / "d.md"
    fill_path.write_text(text, encoding="utf-8")
    fill = card.read_fill_file(fill_path)
    assert all(fill.get(n) for n in ("Goal", "Done when", "Scope"))


def test_checks_pending_goes_to_dispatching_lead_only(root, lead, launcher, ss, monkeypatch, capsys):
    # card L####: L####, dispatched by sub-lead L#### and marked pending, was asked of sub-lead L####
    # and of the main lead; a pending card belongs to the lead card on its 派工 Log line
    t, cid = report(root, launcher, lead)
    assert mark(t).startswith("pending#")
    assert run(root, "new", "--kind", "lead", "--title", "s1", "--name", "lead-s1", "--apply") == 0
    assert run(root, "new", "--kind", "lead", "--title", "s2", "--name", "lead-s2", "--apply") == 0
    s1, s2 = (card.read_card(sorted(card.cards_dir(root).glob(f"*_lead-{n}.md"))[0])["head"]["id"] for n in ("s1", "s2"))
    lid = card.read_card(lead)["head"]["id"]
    card.edit_card(lead, lambda ct: ct.set_state("Running", ""), True)

    def need_of(ref):
        capsys.readouterr()
        assert run(root, "checks", ref, "--json") == 0
        return [x["id"] for x in json.loads(capsys.readouterr().out.strip().splitlines()[-1])["need"]]

    assert need_of(lid) == [cid] and need_of(s1) == [] and need_of(s2) == []
    text = t.read_text(encoding="utf-8").replace(f"派工（{lid} ", f"派工（{s1} ")
    t.write_text(text, encoding="utf-8")
    assert need_of(s1) == [cid] and need_of(s2) == [] and need_of(lid) == []
    t.write_text(text.replace(f"派工（{s1} ", "派工 "), encoding="utf-8")   # no dispatch line: main lead only
    assert need_of(lid) == [cid] and need_of(s1) == []
