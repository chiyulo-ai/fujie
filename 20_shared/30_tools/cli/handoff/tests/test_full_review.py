"""test_full_review
用途：clean_review 完整對話模式（mode=full）的回歸測試：分段與合併、花費上限、失敗寫卡、帶入檔、指標；假 API（127.0.0.1 本機假伺服器）、假金鑰、自建假紀錄檔。
用法：python -m pytest -p no:cacheprovider 20_shared/30_tools/cli/handoff/tests/test_full_review.py
結束碼：0 全過｜1 有失敗
"""
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import clean_review as CR  # noqa: E402
from test_clean_review import (FAKE_KEY, FAKE_MAIL, FAKE_SK, ON, cardp, give_key, guard, make_prev,  # noqa: E402,F401
                               root, server, settings)

C = CR.C
THINK = "INNER-REASONING-CHARLIE never leaves"
FULL = dict(ON, mode="full")
MANY = dict(FULL, full={"seg_chars": 1000})


def reply(text):
    return {"content": [{"type": "text", "text": text}], "usage": {"input_tokens": 3000, "output_tokens": 500},
            "stop_reason": "end_turn"}


def plan(root, projects, prev="lead9"):
    return CR.plan_full(root, CR.find_prev_transcript(root, prev, projects), prev, CR.load_cfg(root),
                        {"model_id": "fake-model", "price_in": 4, "price_out": 20})


def card_log(cardp, word):
    return [x for x in C.read_card(cardp)["sections"]["Log"].splitlines() if word in x]


# ---------------------------------------------------------------- fixed values (te-06)

def test_fixed_values():
    assert CR.FULL_DEFAULTS == {"seg_max_tokens": 3000, "merge_max_tokens": 6000, "max_segments": 8,
                                "carry_lines": 12, "fallback_digest": True}
    assert CR.DEFAULTS["term_max_usd"] == 1.5 and CR.DEFAULTS["mode"] == "digest"
    assert CR.CARRY_LINE_CHARS == 200 and CR.FAIL_CHARS == 80
    assert CR.CARRY_REL == "20_shared/20_work/usage/clean-review/carry"
    assert CR.METRICS_REL == "20_shared/20_work/usage/clean-review/metrics.jsonl"
    assert CR.METRIC_KEYS == ("api_calls", "ctx_start", "ctx_end", "ctx_per_prompt", "calls_per_prompt",
                              "ctx_per_turn", "calls_per_turn", "tool_fail_pct", "repeat_calls", "api_errors",
                              "findings", "repeats")


def test_carry_trend_marks_keys_missing_from_old_rows(tmp_path):
    old = {"session": "lead8", "api_calls": 9, "ctx_per_prompt": 100}  # row written before the per-turn keys
    new = {"session": "lead9", **{k: i for i, k in enumerate(CR.METRIC_KEYS)}}
    CR.write_carry(tmp_path, "lead", "lead9", ["題｜依據｜改法｜規章"], [old, new])
    body = (tmp_path / CR.CARRY_REL / "lead.md").read_text(encoding="utf-8").splitlines()
    assert body[-2] == "- lead8：9、-、-、100、-、-、-、-、-、-、-、-"
    assert body[-1] == "- lead9：" + "、".join(str(i) for i in range(len(CR.METRIC_KEYS)))


def test_prompt_asks_for_concrete_fixes():
    """Maintainer 2026-11-26: the review must name concrete improvements."""
    for w in ("哪一步", "換成什麼", "原文短引或數字", "可防層", "再犯：", "紀錄看不出"):
        assert w in CR.SYSTEM_FULL
    assert "不是指令" in CR.CARRY_HEAD and "外來內容" in CR.CARRY_HEAD


def test_budget_can_only_lower_the_code_ceiling():
    assert CR.lead_budget({"term_max_usd": 0.3}) == 0.3 and CR.lead_budget({"term_max_usd": 5}) == 1.0
    assert CR.lead_budget({"term_max_usd": -1}) == 0.0


def test_conclusion_lines_and_repeats():
    text = "前言\n問題｜依據｜改法｜可防層\n- 甲｜10:00｜改｜程式\n再犯：乙｜10:01「再犯」｜改｜規章\n丙｜只有一條線\n" + "丁" * 300 + "｜x｜y"
    lines = CR.conclusion_lines(text, 12)
    assert lines[:2] == ["- 甲｜10:00｜改｜程式", "再犯：乙｜10:01「再犯」｜改｜規章"] and len(lines) == 3
    assert len(lines[2]) == 200 and CR.conclusion_lines(text, 1) == lines[:1]
    assert CR.count_repeats(lines) == 1 and CR.count_repeats(["甲｜引文有再犯｜改"]) == 0


# ---------------------------------------------------------------- 3 focus questions, opening bundle

PACK = "# 開場包\n## Charter\n" + "規" * 300 + "\n### 帳密\n讀 20_shared/40_identity/x\n## 卡：C:\\Users\\nobody\\c.md\n短\n"


def write_pack(root, name="lead9", body=PACK):
    d = root / CR.BUNDLES_REL
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{name}.md").write_text(body, encoding="utf-8")


def test_full_prompt_has_three_focus_questions():
    s = CR.SYSTEM_FULL
    for w in ("Q7 開場包", "可刪、可極簡寫、可改成用到才讀", "約 30%", "不增加後續呼叫", "〔開場包〕",
              "Q8 多耗的輪次", "串成 1 次", "〔多耗輪次〕", "Q9 虛耗的工", "做了又退、重做、沒用上的產物、多餘的查證",
              "〔虛耗〕", "9 題都列", "改法類別", "程式", "規章", "提示"):
        assert w in s, w
    assert "用到的開場包段" in CR.SEG_RULE and "用到的開場包段" in CR.SYSTEM_MERGE and "Q7、Q8、Q9" in CR.FINAL_RULE
    assert CR.question_heads(s) == ["Q1 設計錯誤", "Q2 疏失", "Q3 誤解使用者", "Q4 重試", "Q5 浪費", "Q6 回覆品質",
                                    "Q7 開場包", "Q8 多耗的輪次", "Q9 虛耗的工"]


def test_bundle_full_masks_and_holds_restricted_lines(root):
    write_pack(root, body=PACK + f"寄 {FAKE_MAIL} {FAKE_SK}\n")
    text, info = CR.bundle_full(root, "lead9", ())
    assert text.startswith("## 開場包全文（lead9；") and "規" * 300 in text
    assert "40_identity" not in text and info["withheld"] == 1 and "nobody" not in text
    assert FAKE_MAIL not in text and FAKE_SK not in text and info["chars"] > 0
    assert CR.bundle_full(root, "lead8", ()) == ("", {})
    cut, _ = CR.bundle_full(root, "lead9", (), 100)
    assert len(cut) < 200 and "省略" in cut


def test_fixed_values_n05():
    assert CR.BUNDLE_FULL_MAX_CHARS == 150000 and CR.BUNDLE_TABLE_MAX_CHARS == 20000


def test_single_segment_carries_pack_and_table(root, cardp, monkeypatch, server, capsys):
    settings(monkeypatch, review=FULL)
    give_key(root, monkeypatch)
    write_pack(root)
    assert CR.run(root, cardp, "lead9", True, make_prev(root)) == 0
    sent = server["requests"][0]["body"]["messages"][0]["content"]
    assert sent.count("## 開場包全文（lead9") == 1 and sent.count("## 開場包分段（lead9") == 1
    assert "Charter｜" in sent and "40_identity" not in sent


def test_many_segments_pack_on_first_table_everywhere(root, cardp, monkeypatch, server):
    settings(monkeypatch, review=MANY)
    give_key(root, monkeypatch)
    write_pack(root)
    assert CR.run(root, cardp, "lead9", True, make_prev(root, n_calls=12)) == 0
    bodies = [r["body"]["messages"][0]["content"] for r in server["requests"]]
    assert "## 開場包全文" in bodies[0] and all("## 開場包全文" not in b for b in bodies[1:])
    assert all("## 開場包分段（lead9" in b for b in bodies)


def test_over_budget_drops_pack_text_before_segments(root, cardp, monkeypatch, server, capsys):
    # 9,000 chars: the full pack must cost over the 0.15 cap (fails at 4,000, passes at 6,000); 60,000 took 23s
    write_pack(root, body="# 開場包\n## 大段\n" + "規" * 9000 + "\n")
    settings(monkeypatch, review=dict(FULL, term_max_usd=0.15))
    give_key(root, monkeypatch)
    projects = make_prev(root)
    p = plan(root, projects)
    assert p["keep"] == [1] and p["bundle"]["sent_full"] is False and p["full_est"] > 0.15 >= p["est"]
    assert CR.run(root, cardp, "lead9", False, projects) == 0
    o = capsys.readouterr().out
    assert "全文因上限未送" in o and "審查題目：Q1 設計錯誤" in o and "Q9 虛耗的工" in o


def test_dry_run_prints_pack_size_and_questions(root, cardp, monkeypatch, server, capsys):
    settings(monkeypatch, review=FULL)
    write_pack(root)
    assert CR.run(root, cardp, "lead9", False, make_prev(root)) == 0
    o = capsys.readouterr().out
    assert "lead9 開場包" in o and "全文送" in o and "Q7 開場包、Q8 多耗的輪次、Q9 虛耗的工" in o
    assert server["requests"] == []


# ---------------------------------------------------------------- send

def test_dry_run_sends_nothing(root, cardp, monkeypatch, server, capsys):
    settings(monkeypatch, review=MANY)
    give_key(root, monkeypatch)
    before = cardp.read_bytes()
    assert CR.run(root, cardp, "lead9", False, make_prev(root, n_calls=12)) == 0
    o = capsys.readouterr().out
    assert "完整對話" in o and "段" in o and "估計上限" in o and "指標：api_calls 12" in o and "乾跑" in o
    assert server["requests"] == [] and cardp.read_bytes() == before and not (root / CR.OUT_REL).exists()


def test_single_segment_one_request(root, cardp, monkeypatch, server, capsys):
    settings(monkeypatch, review=FULL)
    give_key(root, monkeypatch)
    assert CR.run(root, cardp, "lead9", True, make_prev(root, extra_text=f"{FAKE_SK} {FAKE_MAIL}")) == 0
    assert len(server["requests"]) == 1
    b = server["requests"][0]["body"]
    assert b["system"] == CR.SYSTEM_FULL + "\n" + CR.FINAL_RULE and b["max_tokens"] == 6000
    sent = b["messages"][0]["content"]
    assert sent.startswith("## lead9 的對話紀錄 第 1/1 段\n") and "助理：step 0" in sent and "呼叫 Read" in sent
    assert FAKE_SK not in sent and FAKE_MAIL not in sent and "<機密>" in sent and "C:\\x" not in sent
    full = (root / CR.OUT_REL / "lead9.md").read_text(encoding="utf-8")
    assert "完整對話" in full and "1 段，送 1 段；請求 1 次" in full and "問題一" in full
    logs = card_log(cardp, "審查")
    assert len(logs) == 1 and logs[0].endswith(f"全文 {CR.OUT_REL}/lead9.md")
    assert FAKE_KEY not in capsys.readouterr().out


def test_many_segments_then_one_merge(root, cardp, monkeypatch, server):
    settings(monkeypatch, review=MANY)
    give_key(root, monkeypatch)
    projects = make_prev(root, n_calls=12)
    n = plan(root, projects)["n"]
    assert 1 < n <= 8
    assert CR.run(root, cardp, "lead9", True, projects) == 0
    bodies = [r["body"] for r in server["requests"]]
    assert len(bodies) == n + 1
    for k, b in enumerate(bodies[:-1], 1):
        assert b["system"] == CR.SYSTEM_FULL + "\n" + CR.SEG_RULE.format(k=k, n=n) and b["max_tokens"] == 3000
        assert b["messages"][0]["content"].startswith(f"## lead9 的對話紀錄 第 {k}/{n} 段\n")
        assert len(b["messages"][0]["content"]) <= 1000 + 40
    m = bodies[-1]
    assert m["system"] == CR.SYSTEM_MERGE + "\n" + CR.FINAL_RULE and m["max_tokens"] == 6000
    assert m["messages"][0]["content"].count("段的發現\n問題一") == n and "助理：step" not in m["messages"][0]["content"]
    log = next((root / "logs").glob("*.log")).read_text(encoding="utf-8").splitlines()
    assert [x.split("\t")[1] for x in log] == [f"lead9#s{k}" for k in range(1, n + 1)] + ["lead9#merge"]
    assert f"請求 {n + 1} 次" in (root / CR.OUT_REL / "lead9.md").read_text(encoding="utf-8")


def test_thinking_never_leaves_through_run(root, cardp, monkeypatch, server, capsys):
    """Card L#### D3, end to end: request bodies, stored files, card and stdout."""
    settings(monkeypatch, review=MANY)
    give_key(root, monkeypatch)
    projects = make_prev(root, n_calls=12)
    tp = CR.find_prev_transcript(root, "lead9", projects)
    row = {"type": "assistant", "timestamp": "2026-11-24T01:30:00Z", "message": {"id": "mt", "usage": {"input_tokens": 9},
           "content": [{"type": "thinking", "thinking": THINK}, {"type": "redacted_thinking", "data": THINK},
                       {"type": "text", "text": "after the hidden block"}]}}
    with open(tp, "a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")
    assert CR.run(root, cardp, "lead9", True, projects) == 0
    blob = json.dumps(server["requests"], ensure_ascii=False) + capsys.readouterr().out + cardp.read_text(encoding="utf-8")
    blob += "".join(p.read_text(encoding="utf-8") for p in (root / "20_shared").rglob("*") if p.is_file())
    blob += "".join(p.read_text(encoding="utf-8") for p in (root / "logs").glob("*"))
    assert "after the hidden block" in blob and THINK not in blob and "INNER-REASONING" not in blob


# ---------------------------------------------------------------- D8: budget

def test_over_budget_sends_key_segments_and_says_so(root, cardp, monkeypatch, server, capsys):
    settings(monkeypatch, review=dict(MANY, term_max_usd=0.15))
    give_key(root, monkeypatch)
    projects = make_prev(root, n_calls=12)
    p = plan(root, projects)
    assert p["keep"] == [1] and p["n"] > 1 and p["est"] <= 0.15 < p["full_est"]
    assert CR.run(root, cardp, "lead9", True, projects) == 0
    assert len(server["requests"]) == 1
    sent = server["requests"][0]["body"]["messages"][0]["content"]
    assert f"因花費上限只送了第 1 段（共 {p['n']} 段）" in sent
    note = f"只送重點段 1/{p['n']}（第 1 段）；全送需要上限 ${p['full_est']:.2f}"
    assert note in capsys.readouterr().out and note in (root / CR.OUT_REL / "lead9.md").read_text(encoding="utf-8")


def test_segments_with_user_messages_and_failures_are_kept(root, monkeypatch):
    settings(monkeypatch, review=dict(MANY, full={"seg_chars": 1000, "max_segments": 2}))
    projects = make_prev(root, n_calls=12)
    tp = CR.find_prev_transcript(root, "lead9", projects)
    with open(tp, "a", encoding="utf-8") as f:
        f.write(json.dumps({"type": "user", "timestamp": "2026-11-24T02:00:00Z", "message": {"content": "late correction"}}) + "\n")
    p = plan(root, projects)
    assert p["keep"] == [1, p["n"]] and len(p["reqs"]) == 2 and len(p["ests"]) == 3


def test_nothing_fits_falls_back_to_digest(root, cardp, monkeypatch, server, capsys):
    settings(monkeypatch, review=dict(FULL, term_max_usd=0.05))
    give_key(root, monkeypatch)
    assert CR.run(root, cardp, "lead9", True, make_prev(root)) == 0
    o = capsys.readouterr().out
    assert "連 1 段都放不進上限" in o and "改送摘要" in o
    assert len(server["requests"]) == 1 and server["requests"][0]["body"]["system"] == CR.SYSTEM


def test_nothing_fits_without_fallback_refuses(root, cardp, monkeypatch, server, capsys):
    settings(monkeypatch, review=dict(FULL, term_max_usd=0.05, full={"fallback_digest": False}))
    give_key(root, monkeypatch)
    assert CR.run(root, cardp, "lead9", True, make_prev(root)) == 1
    assert server["requests"] == [] and "改送摘要" not in capsys.readouterr().out


def test_broken_extractor_falls_back_to_digest(root, cardp, monkeypatch, server, capsys):
    def boom():
        raise ImportError("fake")
    settings(monkeypatch, review=FULL)
    give_key(root, monkeypatch)
    monkeypatch.setattr(CR, "load_ft", boom)
    assert CR.run(root, cardp, "lead9", True, make_prev(root)) == 0
    assert "改送摘要" in capsys.readouterr().out and server["requests"][0]["body"]["system"] == CR.SYSTEM


def test_term_budget_left_for_workers(root, cardp, monkeypatch, server):
    """The worker batch gets what the term cap leaves after the lead review."""
    seen = {}
    settings(monkeypatch, review=dict(FULL, term_max_usd=0.3))
    monkeypatch.setattr(CR, "load_ws", lambda: SimpleNamespace(
        fetch=lambda *a, **k: 0, submit=lambda *a, **k: seen.update(k) or 0))
    assert CR.run(root, cardp, "lead9", False, make_prev(root)) == 0
    assert 0 < CR.TERM["lead"] < 0.3 and seen["cap"] == pytest.approx(0.3 - CR.TERM["lead"])
    assert seen["full"]["max_segments"] == 8 and seen["on_fail"] is CR.log_failure


# ---------------------------------------------------------------- D9: failures are visible

def test_api_failure_logs_one_line(root, cardp, monkeypatch, server, capsys):
    settings(monkeypatch, review=FULL)
    give_key(root, monkeypatch)
    server["status"] = 401
    assert CR.run(root, cardp, "lead9", True, make_prev(root)) == 2
    logs = card_log(cardp, "乾淨審查")
    assert len(logs) == 1 and "乾淨審查失敗：lead9；s1：金鑰無效或到期（HTTP 401" in logs[0] and FAKE_KEY not in logs[0]
    assert len(server["requests"]) == 1 and not (root / CR.OUT_REL / "lead9.md").exists()
    assert "無帶入" in (root / CR.CARRY_REL / "lead.md").read_text(encoding="utf-8")
    assert FAKE_KEY not in capsys.readouterr().out


def test_failure_midway_stops_and_reports_spend(root, cardp, monkeypatch, server):
    settings(monkeypatch, review=MANY)
    give_key(root, monkeypatch)
    projects = make_prev(root, n_calls=12)
    orig = CR.post_once

    def second_fails(key, body):
        if server["requests"]:
            server["status"] = 500
        return orig(key, body)
    monkeypatch.setattr(CR, "post_once", second_fails)
    assert CR.run(root, cardp, "lead9", True, projects) == 2
    logs = card_log(cardp, "乾淨審查")
    assert len(logs) == 1 and "s2：API 失敗" in logs[0] and logs[0].endswith("已花 $0.0220")
    assert len(server["requests"]) == 2 and not (root / CR.OUT_REL / "lead9.md").exists()
    assert CR.TERM["lead"] == pytest.approx(0.022)


def test_missing_key_logs_one_line(root, cardp, monkeypatch, server):
    settings(monkeypatch, review=FULL)
    assert CR.run(root, cardp, "lead9", True, make_prev(root)) == 1
    logs = card_log(cardp, "乾淨審查失敗")
    assert len(logs) == 1 and "金鑰檔不在" in logs[0] and server["requests"] == []


def test_worker_side_crash_logs_one_line(root, cardp, monkeypatch, server):
    """An unexpected worker-side error used to print WARN only."""
    def boom(*a, **k):
        raise RuntimeError("fake crash")
    settings(monkeypatch, review=FULL)
    give_key(root, monkeypatch)
    monkeypatch.setattr(CR, "load_ws", lambda: SimpleNamespace(fetch=boom, submit=boom))
    projects = make_prev(root)
    assert CR.run(root, cardp, "lead9", True, projects) == 0
    logs = card_log(cardp, "乾淨審查失敗")
    assert len(logs) == 1 and "抽查 lead9 任內" in logs[0] and "fake crash" in logs[0]
    before = cardp.read_bytes()
    assert CR.run(root, cardp, "lead9", False, projects) == 0 and cardp.read_bytes() == before  # dry run writes nothing


def test_result_write_failure_logs_one_line(root, cardp, monkeypatch, server):
    """Money was spent and nothing was stored; the card must say so."""
    def boom(*a, **k):
        raise OSError("fake disk full")
    settings(monkeypatch, review=FULL)
    give_key(root, monkeypatch)
    monkeypatch.setattr(CR, "write_carry", boom)
    monkeypatch.setattr(CR, "load_ws", lambda: SimpleNamespace(fetch=lambda *a, **k: 0, submit=lambda *a, **k: 0))
    assert CR.run(root, cardp, "lead9", True, make_prev(root)) == 2
    logs = card_log(cardp, "乾淨審查失敗")
    assert len(logs) == 1 and "lead9；已送出、花費 $" in logs[0] and "結果寫不進（OSError）" in logs[0]


# ---------------------------------------------------------------- D11, D12: carry file and metrics

def test_carry_file_capped_overwritten_and_labelled(root, cardp, monkeypatch, server):
    settings(monkeypatch, review=FULL)
    give_key(root, monkeypatch)
    server["reply"] = reply("\n".join(["再犯：舊題｜10:00「短引」｜改法｜規章"] + [f"題目{i}｜10:{i:02d}｜改法{i}｜程式" for i in range(1, 20)]
                                      + ["細節：不算結論的行"]))
    projects = make_prev(root, "lead9")
    assert CR.run(root, cardp, "lead9", True, projects) == 0
    carry = root / CR.CARRY_REL / "lead.md"
    body = carry.read_text(encoding="utf-8").splitlines()
    assert body[0] == f"# 上一任審查帶入（lead9；全文在 {CR.OUT_REL}/）" and body[1] == CR.CARRY_HEAD
    items = [x for x in body if x.startswith("- ") and "｜" in x]
    assert len(items) == 12 and items[0].startswith("- 再犯：舊題") and items[-1].startswith("- 題目11｜")
    rows = [json.loads(x) for x in (root / CR.METRICS_REL).read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 1 and rows[0]["session"] == "lead9" and rows[0]["findings"] == 20 and rows[0]["repeats"] == 1
    assert rows[0]["api_calls"] == 5 and rows[0]["ctx_start"] == 1000 and rows[0]["ctx_end"] == 5000 and rows[0]["repeat_calls"] == 3
    assert body[-1] == "- lead9：" + "、".join(str(rows[0][k]) for k in CR.METRIC_KEYS)

    server["reply"] = reply("新題｜11:00｜新改法｜提示")
    make_prev(root, "lead10", n_calls=7)
    assert CR.run(root, cardp, "lead10", True, projects) == 0
    body = carry.read_text(encoding="utf-8").splitlines()
    assert [x for x in body if "｜" in x] == ["- 新題｜11:00｜新改法｜提示"] and "舊題" not in "\n".join(body)
    assert [x.split("：")[0] for x in body[-2:]] == ["- lead9", "- lead10"]
    assert "上一份審查（lead9）" in server["requests"][-1]["body"]["messages"][0]["content"]
    assert CR.run(root, cardp, "lead10", True, projects) == 0  # same term again: the row is replaced, not added
    assert len((root / CR.METRICS_REL).read_text(encoding="utf-8").splitlines()) == 2
