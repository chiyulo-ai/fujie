"""test_clean_review_n10
用途：卡 L#### 回歸測試：stop_reason max_tokens 判 FAIL 並以 2 倍上限重送 1 次、空內文判 FAIL 不重送、carry 來源不符清舊項；假 API（127.0.0.1 本機假伺服器）、假金鑰、自建假紀錄檔。
用法：python -m pytest -p no:cacheprovider 20_shared/30_tools/cli/handoff/tests/test_clean_review_n10.py
結束碼：0 全過｜1 有失敗
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import clean_review as CR  # noqa: E402
from test_clean_review import (MODEL, ON, cardp, give_key, guard, make_prev, root, server, settings)  # noqa: E402,F401

C = CR.C
FULL = dict(ON, mode="full")
GOOD = "問題一｜10:00｜改法一｜程式\n問題二｜20k｜改法二｜提示"


def msg(text, stop="end_turn", out=500):
    return {"content": [{"type": "text", "text": text}] if text else [],
            "usage": {"input_tokens": 3000, "output_tokens": out}, "stop_reason": stop}


def log_lines(cardp, word):
    return [x for x in C.read_card(cardp)["sections"]["Log"].splitlines() if word in x]


def carry(root):
    return (root / CR.CARRY_REL / "lead.md").read_text(encoding="utf-8")


def ledger(root):
    return [json.loads(x) for x in CR.SL.ledger_path(root).read_text(encoding="utf-8").splitlines()]


def test_fixed_values():
    assert CR.RETRY_FACTOR == 2
    assert CR.CONCLUSION_FIRST in CR.SEG_RULE and CR.CONCLUSION_FIRST in CR.FINAL_RULE
    assert CR.CONCLUSION_FIRST in CR.SYSTEM_MERGE and "先輸出結論行" in CR.SYSTEM


def test_check_reply():
    assert CR.check_reply(msg("x")) == ("x", "")
    assert CR.check_reply(msg("x", "max_tokens")) == ("x", "max_tokens")
    assert CR.check_reply(msg("")) == ("", "空內文")
    assert CR.check_reply(msg("", "max_tokens")) == ("", "max_tokens")


def test_max_tokens_resends_once_at_twice_the_ceiling(root, cardp, monkeypatch, server, capsys):
    settings(monkeypatch, review=ON)
    give_key(root, monkeypatch)
    server["queue"] = [msg("", "max_tokens", 1000), msg(GOOD)]
    assert CR.run(root, cardp, "lead9", True, make_prev(root)) == 0
    assert [r["body"]["max_tokens"] for r in server["requests"]] == [1000, 2000]
    out = (root / CR.OUT_REL / "lead9.md").read_text(encoding="utf-8")
    assert "問題一" in out and "stop_reason end_turn" in out and "token 6000 入、1500 出" in out
    assert "以 2000 重送 1 次" in capsys.readouterr().out
    rows = ledger(root)  # main reserve settles the 1st request, the resend its own
    settles = [r["usd"] for r in rows if r.get("kind") == "settle"]
    assert sorted(settles) == sorted(round(CR.cost_of(3000, t, MODEL), 6) for t in (1000, 500))


def test_max_tokens_twice_fails_and_stops(root, cardp, monkeypatch, server, capsys):
    settings(monkeypatch, review=FULL)
    give_key(root, monkeypatch)
    (root / CR.CARRY_REL).mkdir(parents=True)
    (root / CR.CARRY_REL / "lead.md").write_text("# 上一任審查帶入（lead8；全文在 x/）\n頭\n- 舊項\n", encoding="utf-8")
    server["reply"] = msg("", "max_tokens", 6000)
    assert CR.run(root, cardp, "lead9", True, make_prev(root)) == 2
    assert [r["body"]["max_tokens"] for r in server["requests"]] == [6000, 12000]
    o = capsys.readouterr().out
    assert "FAIL 乾淨審查 lead9 沒拿到完整結果：stop_reason max_tokens，max_tokens；請求 2 次；花費 $" in o
    assert not (root / CR.OUT_REL / "lead9.md").exists()  # empty text: nothing stored as a review
    fails = log_lines(cardp, "乾淨審查失敗")
    assert len(fails) == 1 and "結果不完整" in fails[0] and "花費 $" in fails[0]
    assert "舊項" not in carry(root) and "無帶入" in carry(root)


def test_cut_text_kept_marked_fail_not_carried(root, cardp, monkeypatch, server):
    settings(monkeypatch, review=FULL)
    give_key(root, monkeypatch)
    server["reply"] = msg(GOOD, "max_tokens", 6000)
    assert CR.run(root, cardp, "lead9", True, make_prev(root)) == 2
    out = (root / CR.OUT_REL / "lead9.md").read_text(encoding="utf-8")
    assert "結果：FAIL" in out and "問題一" in out
    assert "問題一" not in carry(root)


def test_cut_without_text_keeps_thinking(root, cardp, monkeypatch, server):
    """Card L#### T3: lead<N> was cut with no text block and left no file; thinking and block kinds are now kept."""
    settings(monkeypatch, review=dict(ON, term_max_usd=0.05))  # resend over budget, as for lead72
    give_key(root, monkeypatch)
    server["reply"] = {"content": [{"type": "thinking", "thinking": "想到第三點"}],
                       "usage": {"input_tokens": 3000, "output_tokens": 1000}, "stop_reason": "max_tokens"}
    assert CR.run(root, cardp, "lead9", True, make_prev(root)) == 2
    assert len(server["requests"]) == 1
    assert not (root / CR.OUT_REL / "lead9.md").exists()  # prev_digest reads lead<N>.md only
    out = (root / CR.OUT_REL / "lead9.partial.md").read_text(encoding="utf-8")
    assert "結果：FAIL" in out and "（沒有 text 區塊；content 類型：thinking）" in out
    assert "## thinking（未完成，只供人讀）\n\n想到第三點" in out


def test_empty_text_fails_without_resend(root, cardp, monkeypatch, server, capsys):
    settings(monkeypatch, review=ON)
    give_key(root, monkeypatch)
    server["reply"] = msg("")
    assert CR.run(root, cardp, "lead9", True, make_prev(root)) == 2
    assert len(server["requests"]) == 1
    assert "空內文" in capsys.readouterr().out and not (root / CR.OUT_REL / "lead9.md").exists()


def test_resend_over_budget_is_not_sent(root, cardp, monkeypatch, server, capsys):
    settings(monkeypatch, review=dict(ON, term_max_usd=0.05))
    give_key(root, monkeypatch)
    server["reply"] = msg("", "max_tokens", 1000)
    assert CR.run(root, cardp, "lead9", True, make_prev(root)) == 2
    assert len(server["requests"]) == 1 and "不重送" in capsys.readouterr().out


def test_full_segment_resend_then_merge(root, cardp, monkeypatch, server):
    settings(monkeypatch, review=dict(FULL, full={"seg_chars": 1000}))
    give_key(root, monkeypatch)
    server["queue"] = [msg("", "max_tokens", 3000)]
    assert CR.run(root, cardp, "lead9", True, make_prev(root, n_calls=12)) == 0
    mts = [r["body"]["max_tokens"] for r in server["requests"]]
    assert mts[:2] == [3000, 6000] and mts[-1] == 6000 and mts.count(6000) == 2
    assert "問題一" in carry(root) and carry(root).startswith("# 上一任審查帶入（lead9；")


def test_carry_from_older_term_warns_and_is_cleared(root, cardp, monkeypatch, server, capsys):
    settings(monkeypatch, review=FULL)
    give_key(root, monkeypatch)
    (root / CR.CARRY_REL).mkdir(parents=True)
    (root / CR.CARRY_REL / "lead.md").write_text("# 上一任審查帶入（lead5；全文在 x/）\n頭\n- 交給 lead6\n", encoding="utf-8")
    server["status"] = 500
    assert CR.run(root, cardp, "lead9", True, make_prev(root)) == 2
    o = capsys.readouterr().out
    assert "WARN carry 來源 lead5 不是上一個該審的任 lead8" in o
    assert "交給 lead6" not in carry(root) and "無帶入" in carry(root)


def test_carry_from_previous_term_no_warn(root, monkeypatch, capsys):
    (root / CR.CARRY_REL).mkdir(parents=True)
    p = root / CR.CARRY_REL / "lead.md"
    p.write_text("# 上一任審查帶入（lead8；全文在 x/）\n頭\n- 項\n", encoding="utf-8")
    CR.check_carry(root, "lead9", dict(CR.DEFAULTS))
    assert capsys.readouterr().out == "" and "- 項" in p.read_text(encoding="utf-8")
    cfg = dict(CR.DEFAULTS, every_after=2)  # lead21 is skipped: lead22's carry should come from lead20
    p.write_text("# 上一任審查帶入（lead20；全文在 x/）\n", encoding="utf-8")
    CR.check_carry(root, "lead22", cfg)
    assert capsys.readouterr().out == ""
    assert CR.expected_source("lead", cfg) is None and CR.carry_source(root, "none") is None
