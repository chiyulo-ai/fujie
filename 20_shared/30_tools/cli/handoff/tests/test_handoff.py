import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import handoff  # noqa: E402

C = handoff.C
T0 = datetime(2026, 11, 22, 10, 0)


@pytest.fixture()
def root(tmp_path, monkeypatch):
    (tmp_path / "10_rulebook").mkdir()
    (tmp_path / "20_shared" / "20_work" / "cards").mkdir(parents=True)
    monkeypatch.setenv("AI_MACHINE", "testbox")
    monkeypatch.setattr(C, "now", lambda: T0)
    monkeypatch.setattr(handoff, "git_dirty", lambda root: [])
    monkeypatch.setattr(handoff, "PROJECTS", tmp_path / "projects")
    monkeypatch.setattr(handoff, "USAGE_SCREEN", tmp_path / "no_usage_screen.py")  # never the real one
    monkeypatch.setattr(handoff, "ARCHIVE_PY", tmp_path / "no_archive.py")          # same
    return tmp_path


@pytest.fixture()
def cardp(root):
    assert C.main(["--root", str(root), "new", "--kind", "task", "--title", "交棒測試", "--name", "h", "--apply"]) == 0
    p = next(C.cards_dir(root).glob("*_h.md"))
    C.main(["--root", str(root), "set", str(p), "--owner", "s-old", "--status", "doing", "--apply"])
    C.main(["--root", str(root), "state", str(p), "--now", "做到第 2 步", "--next", "跑測試", "--apply"])
    return p


def run(root, *args):
    return handoff.main(["--root", str(root), *args])


def reply(root, session, text):
    p = handoff.last_reply_path(root, session)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def set_time(monkeypatch, minutes):
    monkeypatch.setattr(C, "now", lambda: T0 + timedelta(minutes=minutes))


def test_check(root, cardp, monkeypatch, capsys):
    assert run(root, "check", str(cardp)) == 1
    assert "最後回覆檔不存在" in capsys.readouterr().out
    reply(root, "s-old", "10:00 交棒｜測試：做到第 2 步\n未提交：無\n")
    assert run(root, "check", str(cardp)) == 0
    monkeypatch.setattr(handoff, "git_dirty", lambda root: ["30_workspace/x/a.txt"])
    assert run(root, "check", str(cardp)) == 1
    assert "30_workspace/x/a.txt" in capsys.readouterr().out
    reply(root, "s-old", "未提交：30_workspace\\x\\\n")
    assert run(root, "check", str(cardp)) == 0


def test_check_empty_next(root, cardp, capsys):
    reply(root, "s-old", "x")
    C.main(["--root", str(root), "state", str(cardp), "--next", "", "--apply"])
    assert run(root, "check", str(cardp)) == 1
    assert "Next 是空的" in capsys.readouterr().out


def test_full_handoff_and_release(root, cardp, monkeypatch, capsys):
    assert run(root, "start", str(cardp), "--to", "s-new") == 0
    assert C.read_card(cardp)["head"]["owner"] == "s-old"  # dry run
    assert run(root, "start", str(cardp), "--to", "s-new", "--apply") == 0
    o = capsys.readouterr().out
    assert "launch.py" in o and "worker --card" in o and "--name s-new" in o
    h = C.read_card(cardp)["head"]
    assert h["owner"] == "s-new" and h["previous"] == "s-old"
    capsys.readouterr()
    assert run(root, "start", str(cardp), "--to", "s-x", "--apply") == 1
    o = capsys.readouterr().out
    assert "還不能關前任 s-old" in o and "未動檔" in o  # release-prev runs by default
    assert C.read_card(cardp)["head"]["owner"] == "s-new"

    assert run(root, "release", str(cardp)) == 1
    assert run(root, "takeover", str(cardp), "--now", "讀完卡", "--next", "跑測試", "--apply") == 0
    logs = C.log_lines(C.read_card(cardp))
    assert [t.split("：")[0] for _, t in logs[-4:]] == ["接手", "現況", "下一步", "用量"]  # no transcript: 用量：未寫

    set_time(monkeypatch, 10)
    capsys.readouterr()
    assert run(root, "release", str(cardp)) == 1
    o = capsys.readouterr().out
    assert "未滿 20 分" in o and "證據" in o

    set_time(monkeypatch, 25)
    C.main(["--root", str(root), "log", str(cardp), "測試 12 passed（證據：pytest 輸出）", "--apply"])
    capsys.readouterr()
    assert run(root, "release", str(cardp), "--apply") == 0
    o = capsys.readouterr().out
    assert "session_stop.py" in o and "--name s-old" in o and "--as s-new" in o
    c = C.read_card(cardp)
    assert c["head"]["previous"] == ""
    assert C.log_lines(c)[-1][1].startswith("放行關前任：s-old")
    assert C.lint_card(cardp) == []


def test_release_blocked_by_intervention(root, cardp, monkeypatch):
    run(root, "start", str(cardp), "--to", "s-new", "--apply")
    run(root, "takeover", str(cardp), "--now", "a", "--next", "b", "--apply")
    set_time(monkeypatch, 30)
    C.main(["--root", str(root), "log", str(cardp), "完成（證據：abc123）", "--apply"])
    C.main(["--root", str(root), "log", str(cardp), "使用者要求介入：口頭", "--apply"])
    unmet, _, _ = handoff.release_status(root, C.read_card(cardp), C.now())
    assert any("介入" in u for u in unmet)


def test_standby_minutes_from_settings(root, cardp, monkeypatch):
    monkeypatch.setattr(C, "load_setting", lambda r, k, d: 5 if k == handoff.STANDBY_KEY else d)
    run(root, "start", str(cardp), "--to", "s-new", "--apply")
    run(root, "takeover", str(cardp), "--now", "a", "--next", "b", "--apply")
    set_time(monkeypatch, 6)
    C.main(["--root", str(root), "log", str(cardp), "x（證據：y）", "--apply"])
    assert run(root, "release", str(cardp)) == 0


def test_standby_map_value(root, monkeypatch):
    monkeypatch.setattr(C, "load_setting", lambda r, k, d: {"min": 15, "max": 50})
    assert handoff.standby(root) == (15, 50)
    monkeypatch.setattr(C, "load_setting", lambda r, k, d: d)
    assert handoff.standby(root) == (20, 55)


def test_reclaim(root, cardp, capsys):
    run(root, "start", str(cardp), "--to", "s-new", "--apply")
    assert run(root, "reclaim", str(cardp), "--as", "s-other", "--reason", "x", "--apply") == 1
    capsys.readouterr()
    assert run(root, "reclaim", str(cardp), "--as", "s-old", "--reason", "lead 要我收回：方向改了", "--apply") == 0
    assert "--name s-new" in capsys.readouterr().out
    c = C.read_card(cardp)
    assert c["head"]["owner"] == "s-old" and c["head"]["previous"] == "s-new"
    last = C.log_lines(c)[-1][1]
    assert last == "收回負責：s-old 收回；s-new 待關；理由：lead 要我收回：方向改了"
    assert "使用者要求介入" not in last


def test_reclaim_requires_reason(root, cardp, capsys):
    """Card L#### D3: --reason is required; the fixed 使用者要求介入 line is gone."""
    run(root, "start", str(cardp), "--to", "s-new", "--apply")
    capsys.readouterr()
    with pytest.raises(SystemExit) as e:
        run(root, "reclaim", str(cardp), "--as", "s-old", "--apply")
    assert e.value.code == 1
    o = capsys.readouterr().out
    assert "--reason" in o and "[handoff] FAIL 正確用法：python handoff.py reclaim" in o


def test_reclaim_line_blocks_release(root, cardp, monkeypatch):
    """Card L#### D3: the new reclaim line still stops release, like the old 使用者要求介入 line."""
    run(root, "start", str(cardp), "--to", "s-new", "--apply")
    run(root, "takeover", str(cardp), "--now", "a", "--next", "b", "--apply")
    set_time(monkeypatch, 30)
    C.main(["--root", str(root), "log", str(cardp), "完成（證據：abc123）", "--apply"])
    C.main(["--root", str(root), "log", str(cardp), "收回負責：s-old 收回；s-new 待關；理由：x", "--apply"])
    unmet, _, _ = handoff.release_status(root, C.read_card(cardp), C.now())
    assert any("收回負責" in u for u in unmet)


def test_release_dry_run_lists_all_and_time(root, cardp, monkeypatch, capsys):
    """Card L#### D3: one dry run prints the release time and every missing item."""
    run(root, "start", str(cardp), "--to", "s-new", "--apply")
    run(root, "takeover", str(cardp), "--now", "a", "--next", "b", "--apply")
    set_time(monkeypatch, 5)
    capsys.readouterr()
    assert run(root, "release", str(cardp)) == 1
    o = capsys.readouterr().out
    assert "[handoff] WARN 可關時刻：10:20；缺 2 項" in o
    assert "未滿 20 分" in o and "證據" in o
    set_time(monkeypatch, 25)
    C.main(["--root", str(root), "log", str(cardp), "x（證據：y）", "--apply"])
    capsys.readouterr()
    assert run(root, "release", str(cardp)) == 0
    assert "[handoff] OK 可關時刻：10:20；缺 0 項" in capsys.readouterr().out


def test_release_apply_before_time_writes_nothing(root, cardp, monkeypatch, capsys):
    """Card L#### row 10: release --apply before the standby minimum prints the time, exits 1, card unchanged,
    so `release --apply && session_stop …` stops at release (lead<N>, lead<N> chained them)."""
    run(root, "start", str(cardp), "--to", "s-new", "--apply")
    run(root, "takeover", str(cardp), "--now", "a", "--next", "b", "--apply")
    set_time(monkeypatch, 5)
    C.main(["--root", str(root), "log", str(cardp), "x（證據：y）", "--apply"])
    before = cardp.read_bytes()
    capsys.readouterr()
    assert run(root, "release", str(cardp), "--apply") == 1
    o = capsys.readouterr().out
    assert "可關時刻：10:20；缺 1 項" in o and "10:20 起可關" in o and "--name s-old" not in o
    assert cardp.read_bytes() == before


def test_start_warns_running_sessions(root, monkeypatch, capsys):
    """Card L#### D3: a lead card with Running entries warns before handing off."""
    assert C.main(["--root", str(root), "new", "--kind", "lead", "--title", "lead", "--name", "lead", "--apply"]) == 0
    p = next(C.cards_dir(root).glob("*_lead.md"))
    C.main(["--root", str(root), "set", str(p), "--owner", "lead1", "--apply"])
    C.main(["--root", str(root), "state", str(p), "--now", "a", "--next", "b", "--running", "L0009 builder-L0009", "--apply"])
    capsys.readouterr()
    assert run(root, "start", str(p), "--to", "lead2") == 0
    assert "[handoff] WARN Running 還有 session：L0009 builder-L0009" in capsys.readouterr().out
    C.main(["--root", str(root), "state", str(p), "--running", "", "--apply"])
    capsys.readouterr()
    assert run(root, "start", str(p), "--to", "lead2") == 0
    assert "Running 還有" not in capsys.readouterr().out


def test_bad_args_print_example(root, cardp, capsys):
    """Card L#### D2: a CardError also prints 1 correct example."""
    assert run(root, "takeover", str(cardp), "--now", "a", "--next", "b", "--as", "s-zzz") == 1
    assert "[handoff] FAIL 正確用法：python handoff.py takeover" in capsys.readouterr().out


def test_takeover_wrong_owner(root, cardp):
    assert run(root, "takeover", str(cardp), "--now", "a", "--next", "b", "--as", "s-zzz") == 1


def fake_transcript(root, session, sid):
    """sessions/<session>.json plus a 2-call transcript: ctx 100 -> 300, output 30, 1 Read."""
    sd = handoff.sessions_dir(root)
    sd.mkdir(parents=True, exist_ok=True)
    (sd / f"{session}.json").write_text(json.dumps({"session": session, "session_id": sid}), encoding="utf-8")
    pd = root / "projects" / "C--x"
    pd.mkdir(parents=True, exist_ok=True)
    rows = [
        {"type": "user", "message": {"content": "照卡做"}},
        {"type": "assistant", "message": {"id": "m1", "usage": {"input_tokens": 100, "output_tokens": 10},
                                          "content": [{"type": "tool_use", "id": "t1", "name": "Read",
                                                       "input": {"file_path": "a.md"}}]}},
        {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "t1", "content": "x" * 50}]}},
        {"type": "assistant", "message": {"id": "m2", "usage": {"input_tokens": 50, "cache_read_input_tokens": 250,
                                                                "output_tokens": 20}, "content": []}},
    ]
    (pd / f"{sid}.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")


def test_takeover_usage_line(root, cardp, monkeypatch, capsys):
    fake_transcript(root, "s-old", "sid-1")
    run(root, "start", str(cardp), "--to", "s-new", "--apply")
    capsys.readouterr()
    assert run(root, "takeover", str(cardp), "--now", "a", "--next", "b", "--apply") == 0
    o = capsys.readouterr().out
    last = C.log_lines(C.read_card(cardp))[-1][1]
    assert last.startswith("用量：s-old 使用者輸入 1、API 2、工具 1（Read 1）；對話 100 → 300；輸出 30 token")
    assert "最大輸出 Read 50 字" in last and "WARN" not in o
    # release still counts evidence after the takeover block, not the usage line
    set_time(monkeypatch, 25)
    assert any("證據" in u for u in handoff.release_status(root, C.read_card(cardp), C.now())[0])


def test_takeover_usage_over_threshold(root, cardp, monkeypatch, capsys):
    fake_transcript(root, "s-old", "sid-2")
    monkeypatch.setattr(C, "load_setting", lambda r, k, d: 200 if k == handoff.HANDOFF_KEY else d)
    run(root, "start", str(cardp), "--to", "s-new", "--apply")
    capsys.readouterr()
    assert run(root, "takeover", str(cardp), "--now", "a", "--next", "b", "--apply") == 0
    o = capsys.readouterr().out
    assert "[handoff] WARN s-old 超過交棒門檻 200 的 100" in o
    assert C.log_lines(C.read_card(cardp))[-1][1].endswith("超過交棒門檻 200 的 100")


def test_takeover_usage_map_by_role(root, cardp, monkeypatch, capsys):
    """Map without 'other'; a sub-lead predecessor uses sub_lead, a worker card has no threshold."""
    m = {"lead": 1000, "sub_lead": 150}
    monkeypatch.setattr(C, "load_setting", lambda r, k, d: m if k == handoff.HANDOFF_KEY else d)
    fake_transcript(root, "s-old", "sid-3")
    run(root, "start", str(cardp), "--to", "s-new", "--apply")
    capsys.readouterr()
    assert run(root, "takeover", str(cardp), "--now", "a", "--next", "b", "--apply") == 0
    assert "超過交棒門檻" not in capsys.readouterr().out
    assert C.main(["--root", str(root), "new", "--kind", "lead", "--title", "子領班", "--name", "lead-sub", "--apply"]) == 0
    lp = next(C.cards_dir(root).glob("*_lead-sub.md"))
    C.main(["--root", str(root), "set", str(lp), "--owner", "s-sub", "--status", "doing", "--apply"])
    C.main(["--root", str(root), "state", str(lp), "--now", "x", "--next", "y", "--apply"])
    fake_transcript(root, "s-sub", "sid-4")
    handoff.launch_dir(root).mkdir(parents=True, exist_ok=True)
    (handoff.launch_dir(root) / "s-sub.json").write_text(json.dumps({"role": "sub-lead"}), encoding="utf-8")
    run(root, "start", str(lp), "--to", "s-sub2", "--apply")
    capsys.readouterr()
    assert run(root, "takeover", str(lp), "--now", "a", "--next", "b", "--apply") == 0
    assert "[handoff] WARN s-sub 超過交棒門檻 150 的 150" in capsys.readouterr().out


def test_handoff_limit_values(root, monkeypatch):
    m = {"lead": 250000, "sub_lead": 240000}
    monkeypatch.setattr(C, "load_setting", lambda r, k, d: m)
    assert handoff.handoff_limit(root, "lead") == 250000
    assert handoff.handoff_limit(root, "sub-lead") == 240000
    assert handoff.handoff_limit(root, "worker") == 0      # no "other" fallback
    assert handoff.handoff_limit(root, "reviewer") == 0
    monkeypatch.setattr(C, "load_setting", lambda r, k, d: "x")
    assert handoff.handoff_limit(root, "lead") == 0
    monkeypatch.setattr(C, "load_setting", lambda r, k, d: d)
    assert handoff.handoff_limit(root, "lead") == 0


def test_takeover_usage_missing(root, cardp, capsys):
    run(root, "start", str(cardp), "--to", "s-new", "--apply")
    capsys.readouterr()
    assert run(root, "takeover", str(cardp), "--now", "a", "--next", "b", "--apply") == 0
    o = capsys.readouterr().out
    assert "Log 4 行" in o and "[handoff] WARN" in o and "未算 s-old 的用量" in o
    last = C.log_lines(C.read_card(cardp))[-1][1]
    assert last.startswith("用量：未寫，沒有 ") and last.endswith("未算 s-old 的用量")
    (handoff.sessions_dir(root)).mkdir(parents=True, exist_ok=True)
    (handoff.sessions_dir(root) / "s-x.json").write_text('{"session_id": "nope"}', encoding="utf-8")
    assert handoff.prev_usage(root, "s-x", root / "projects")[0] is None


def test_takeover_usage_null_value(root, cardp, capsys):
    """usage value null must not break takeover (review L####)."""
    fake_transcript(root, "s-old", "sid-n")
    tp = root / "projects" / "C--x" / "sid-n.jsonl"
    row = {"type": "assistant", "message": {"id": "m3", "usage": {"input_tokens": None, "output_tokens": None},
                                            "content": []}}
    tp.write_text(tp.read_text(encoding="utf-8") + json.dumps(row) + "\n", encoding="utf-8")
    body, warn = handoff.prev_usage(root, "s-old", root / "projects")
    assert body is None and "算不出 s-old 的用量" in warn
    run(root, "start", str(cardp), "--to", "s-new", "--apply")
    capsys.readouterr()
    assert run(root, "takeover", str(cardp), "--now", "a", "--next", "b", "--apply") == 0
    o = capsys.readouterr().out
    assert "Log 4 行" in o and "WARN" in o
    assert C.log_lines(C.read_card(cardp))[-1][1].startswith("用量：未寫，算不出 s-old 的用量")


def test_takeover_review_reminder_lead_only(root, cardp, capsys):
    run(root, "start", str(cardp), "--to", "s-new", "--apply")
    capsys.readouterr()
    run(root, "takeover", str(cardp), "--now", "a", "--next", "b", "--apply")
    assert "檢討 s-old" not in capsys.readouterr().out  # task card: no reminder
    assert C.main(["--root", str(root), "new", "--kind", "lead", "--title", "lead 卡", "--name", "lead", "--apply"]) == 0
    lp = next(C.cards_dir(root).glob("*_lead.md"))
    C.main(["--root", str(root), "set", str(lp), "--owner", "lead1", "--status", "doing", "--apply"])
    C.main(["--root", str(root), "state", str(lp), "--now", "x", "--next", "y", "--apply"])
    run(root, "start", str(lp), "--to", "lead2", "--apply")
    capsys.readouterr()
    run(root, "takeover", str(lp), "--now", "a", "--next", "b", "--apply")
    assert "[handoff] OK Next 加 1 項：建卡派 strong/medium worker 檢討 lead1 的對話用量" in capsys.readouterr().out


def test_takeover_dry_run_no_write(root, cardp):
    fake_transcript(root, "s-old", "sid-3")
    run(root, "start", str(cardp), "--to", "s-new", "--apply")
    before = cardp.read_bytes()
    assert run(root, "takeover", str(cardp), "--now", "a", "--next", "b") == 0
    assert cardp.read_bytes() == before


def test_is_listed():
    assert handoff.is_listed("a/b/c.txt", "未提交：a\\b\\")
    assert not handoff.is_listed("a/b/c.txt", "未提交：無")


def set_scope(cardp, line):
    t = cardp.read_text(encoding="utf-8")
    cardp.write_text(t.replace("## State", f"{line}\n\n## State", 1), encoding="utf-8")


def test_check_ignores_other_cards_dirty(root, cardp, monkeypatch, capsys):
    """Card L####: shared worktree; another worker's uncommitted files only WARN."""
    set_scope(cardp, "- 可寫：`20_shared/30_tools/cli/mine/`")
    cid = C.read_card(cardp)["head"]["id"]
    own_card = cardp.relative_to(root).as_posix()
    mine = ["20_shared/30_tools/cli/mine/a.py", own_card, f"20_shared/20_work/scratch/{cid}/n.txt"]
    other = ["20_shared/30_tools/cli/other/b.py", "20_shared/20_work/cards/L9999_other.md"]
    monkeypatch.setattr(handoff, "git_dirty", lambda root: mine + other)
    reply(root, "s-old", "未提交：無\n")
    assert run(root, "check", str(cardp)) == 1
    o = capsys.readouterr().out
    for p in mine:
        assert p in o
    for p in other:
        assert p not in o
    assert "[handoff] WARN" in o and "範圍外" in o and "2 個" in o
    reply(root, "s-old", "未提交：20_shared/30_tools/cli/mine/ 20_shared/20_work/\n")
    assert run(root, "check", str(cardp)) == 0
    monkeypatch.setattr(handoff, "git_dirty", lambda root: other)
    reply(root, "s-old", "未提交：無\n")
    assert run(root, "check", str(cardp)) == 0
    assert "2 個" in capsys.readouterr().out


def test_check_no_write_line_counts_all(root, cardp, monkeypatch, capsys):
    monkeypatch.setattr(handoff, "git_dirty", lambda root: ["20_shared/30_tools/cli/other/b.py"])
    reply(root, "s-old", "未提交：無\n")
    assert run(root, "check", str(cardp)) == 1
    assert "20_shared/30_tools/cli/other/b.py" in capsys.readouterr().out


def test_in_scope_untracked_parent_dir():
    scope = ["20_shared/30_tools/cli/mine/"]
    assert handoff.in_scope("20_shared/30_tools/cli/mine/x.py", scope)
    assert handoff.in_scope("20_shared/30_tools/", scope)  # untracked dir containing scope
    assert not handoff.in_scope("20_shared/30_tools/cli/mine2/x.py", scope)
    assert not handoff.in_scope("20_shared/30_tools/cli/other/", scope)


# ---------------------------------------------------------------- release time

def test_release_refusal_names_earliest_time(root, cardp, monkeypatch, capsys):
    run(root, "start", str(cardp), "--to", "s-new", "--apply")
    run(root, "takeover", str(cardp), "--now", "a", "--next", "b", "--apply")
    set_time(monkeypatch, 10)
    capsys.readouterr()
    assert run(root, "release", str(cardp)) == 1
    o = capsys.readouterr().out
    assert "未滿 20 分" in o and "10:20 起可關" in o


def test_takeover_next_line_names_release_time(root, cardp, capsys):
    run(root, "start", str(cardp), "--to", "s-new", "--apply")
    assert run(root, "takeover", str(cardp), "--now", "a", "--next", "跑測試", "--apply") == 0
    nxt = [t for _, t in C.log_lines(C.read_card(cardp)) if t.startswith("下一步：")][-1]
    assert nxt == "下一步：跑測試；10:20 起可關前任 s-old"


def test_takeover_apply_prints_no_log_lines_and_running_rows(root, cardp, capsys):
    """Card L####: applied Log lines are not echoed; each Running session gets 1 status row."""
    sd = handoff.sessions_dir(root)
    sd.mkdir(parents=True, exist_ok=True)
    (sd / "builder-L0009.status.json").write_text(json.dumps({"updated_at": "2026-11-22T09:48:30"}), encoding="utf-8")
    C.main(["--root", str(root), "state", str(cardp), "--running", "無；L0009 builder-L0009；L0010 writer-L0010", "--apply"])
    capsys.readouterr()
    assert run(root, "takeover", str(cardp), "--now", "讀完卡", "--next", "跑測試") == 0
    assert "現況：讀完卡" in capsys.readouterr().out  # dry run still shows what it would add
    assert run(root, "takeover", str(cardp), "--now", "讀完卡", "--next", "跑測試", "--apply") == 0
    o = capsys.readouterr().out
    assert "現況：讀完卡" not in o and "Log 3 行" in o
    assert "[handoff] OK Running L0009 builder-L0009：最後動作 11-22 09:48（11 分前）" in o
    assert "[handoff] OK Running L0010 writer-L0010：沒有狀態檔或讀不到" in o
    assert "Running 無" not in o


def test_takeover_redirects_reports_of_running_cards(root, cardp, capsys):
    """Card L#### T2: Running cards not done get a dispatch-shaped Log line naming the successor + 1 paste line."""
    def task(name, status):
        assert C.main(["--root", str(root), "new", "--kind", "task", "--title", name, "--name", name, "--apply"]) == 0
        q = next(C.cards_dir(root).glob(f"*_{name}.md"))
        C.main(["--root", str(root), "set", str(q), "--status", status, "--apply"])
        return q, C.read_card(q)["head"]["id"]
    w, wid = task("w", "doing")
    d, did = task("d", "review")
    d_done = C.cards_dir(root) / d.name

    def fin(ct):
        ct.set_head("status", "done")
    C.main(["--root", str(root), "state", str(cardp), "--running", f"{wid} builder-{wid}；{did} builder-{did}；L0999 x-L0999", "--apply"])
    run(root, "start", str(cardp), "--to", "s-new", "--apply")
    C.edit_card(d_done, fin, True)  # done after start: check refuses a done card in Running
    capsys.readouterr()
    assert run(root, "takeover", str(cardp), "--now", "a", "--next", "b") == 0
    assert C.log_lines(C.read_card(w))[-1][1].startswith("派工（") is False  # dry run writes nothing
    assert run(root, "takeover", str(cardp), "--now", "a", "--next", "b", "--apply") == 0
    o = capsys.readouterr().out
    lid = cardp.stem.split("_")[0]
    assert C.log_lines(C.read_card(w))[-1][1] == f"派工（{lid} s-new）：交棒接手（前任 s-old），回報改送 s-new"
    assert not any("交棒接手" in t for _, t in C.log_lines(C.read_card(d)))
    assert (f'[handoff] OK {wid} Log 加回報對象 s-new；照貼：SendMessage({{"to": "builder-{wid}", '
            f'"message": "{wid} 派工者改為 s-new，回報送 s-new"}})') in o
    assert "[handoff] WARN L0999 找不到卡" in o


def test_takeover_rewrites_scope_report_to(root, cardp, capsys):
    """Scope "回報送 <old>" is rewritten with the Log redirect, so the card does not name 2 receivers."""
    assert C.main(["--root", str(root), "new", "--kind", "task", "--title", "w", "--name", "w", "--apply"]) == 0
    w = next(C.cards_dir(root).glob("*_w.md"))
    C.main(["--root", str(root), "set", str(w), "--status", "doing", "--apply"])
    wid = C.read_card(w)["head"]["id"]
    C.edit_card(w, lambda ct: (ct.append("Scope", "- 上層卡：S1，回報送 s-old"), ct.append("Scope", "- 回報對象見 Log")), True)
    C.main(["--root", str(root), "state", str(cardp), "--running", f"{wid} builder-{wid}", "--apply"])
    run(root, "start", str(cardp), "--to", "s-new", "--apply")
    before = w.read_bytes()
    capsys.readouterr()
    assert run(root, "takeover", str(cardp), "--now", "a", "--next", "b") == 0
    assert "Scope 回報對象 1 行改為 s-new" in capsys.readouterr().out and w.read_bytes() == before
    assert run(root, "takeover", str(cardp), "--now", "a", "--next", "b", "--apply") == 0
    scope = C.read_card(w)["sections"]["Scope"]
    assert "- 上層卡：S1，回報送 s-new" in scope and "s-old" not in scope and "- 回報對象見 Log" in scope


def test_takeover_without_previous_has_no_release_time(root, cardp):
    assert run(root, "takeover", str(cardp), "--now", "a", "--next", "跑測試", "--apply") == 0
    nxt = [t for _, t in C.log_lines(C.read_card(cardp)) if t.startswith("下一步：")][-1]
    assert nxt == "下一步：跑測試"


def test_takeover_refuses_stale_owner_after_reclaim(root, cardp, capsys):
    """Card L####: reclaim + stop cleared previous; a relaunched successor without `start` logged
    '接手：<old> 上任（前任 無）' and the clean review was skipped. Refuse instead."""
    run(root, "start", str(cardp), "--to", "s-a", "--apply")
    run(root, "takeover", str(cardp), "--now", "a", "--next", "b", "--apply")  # '接手：s-a 上任'
    C.main(["--root", str(root), "set", str(cardp), "--previous", "", "--apply"])  # release
    run(root, "start", str(cardp), "--to", "s-b", "--apply")
    assert run(root, "reclaim", str(cardp), "--as", "s-a", "--reason", "使用者要求", "--apply") == 0
    C.main(["--root", str(root), "set", str(cardp), "--previous", "", "--apply"])  # session_stop of s-b
    capsys.readouterr()
    before = cardp.read_text(encoding="utf-8")
    assert run(root, "takeover", str(cardp), "--now", "a", "--next", "b", "--apply") == 1
    o = capsys.readouterr().out
    assert "s-a 已在" in o and "start --to" in o
    assert cardp.read_text(encoding="utf-8") == before
    # the same session re-running on purpose names itself
    assert run(root, "takeover", str(cardp), "--now", "a", "--next", "b", "--as", "s-a", "--apply") == 0


def test_takeover_lead_without_previous_warns_backfill(root, capsys):
    assert C.main(["--root", str(root), "new", "--kind", "lead", "--title", "lead 卡", "--name", "lead", "--apply"]) == 0
    lp = next(C.cards_dir(root).glob("*_lead.md"))
    C.main(["--root", str(root), "set", str(lp), "--owner", "lead2", "--status", "doing", "--apply"])
    capsys.readouterr()
    assert run(root, "takeover", str(lp), "--now", "a", "--next", "b", "--apply") == 0
    o = capsys.readouterr().out
    assert "[handoff] WARN 前任空：乾淨審查不跑" in o and 'clean_review.py" --card' in o and "--since" in o
