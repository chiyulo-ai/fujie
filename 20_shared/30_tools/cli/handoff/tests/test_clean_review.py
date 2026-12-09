"""test_clean_review
用途：clean_review 的回歸測試；假 API（127.0.0.1 本機假伺服器）、假金鑰、自建假紀錄檔，不碰真金鑰與真網路。
用法：python -m pytest -p no:cacheprovider 20_shared/30_tools/cli/handoff/tests/test_clean_review.py
結束碼：0 全過｜1 有失敗
"""
import json
import sys
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import clean_review as CR  # noqa: E402
import handoff  # noqa: E402

C = CR.C
FAKE_KEY = "fake-test-key-not-real-0071"
FAKE_SK = "sk-ant-" + "q" * 32
FAKE_MAIL = "someone.fake@example.org"
MODEL = {"model_id": "fake-model", "price_in": 4, "price_out": 20}
ON = {"until_lead": 20, "every_before": 1, "every_after": 2, "tier": "strong", "effort": "medium",
      "input_max_chars": 4000, "max_tokens": 1000}


@pytest.fixture(autouse=True)
def guard(tmp_path, monkeypatch):
    """Default: no key, unreachable endpoint, logs in tmp, no git lookup."""
    monkeypatch.setattr(CR, "KEY_REL", "no-such-dir/key.txt")
    monkeypatch.setattr(CR, "ENDPOINT", "http://127.0.0.1:9/never")
    monkeypatch.setattr(CR, "LOG_DIR", tmp_path / "logs")
    monkeypatch.setattr(CR, "user_strings", lambda root: (FAKE_MAIL,))
    monkeypatch.setattr(C, "now", lambda: datetime(2026, 11, 24, 22, 30))
    monkeypatch.setattr(CR.SL, "month_cap", lambda root: 95.0)  # the ledger itself lands in tmp root
    # takeover --apply must never run the real usage screen (opens claude) or archive
    monkeypatch.setattr(handoff, "USAGE_SCREEN", tmp_path / "no_usage_screen.py")
    monkeypatch.setattr(handoff, "ARCHIVE_PY", tmp_path / "no_archive.py")


def settings(monkeypatch, review=None, model=MODEL):
    table = {CR.SETTING_KEY: review, CR.MODELS_KEY + "strong": model}
    monkeypatch.setattr(C, "load_setting", lambda root, key, default: table.get(key, default) if table.get(key) is not None else default)


@pytest.fixture()
def root(tmp_path):
    (tmp_path / "10_rulebook").mkdir()
    (tmp_path / "20_shared" / "20_work" / "cards").mkdir(parents=True)
    return tmp_path


@pytest.fixture()
def cardp(root):
    assert C.main(["--root", str(root), "new", "--kind", "task", "--title", "審查測試", "--name", "cr", "--apply"]) == 0
    return next(C.cards_dir(root).glob("*_cr.md"))


def make_prev(root, prev="lead9", n_calls=5, extra_text=""):
    sid = f"sid-{prev}"
    sd = root / CR.SESSIONS_REL
    sd.mkdir(parents=True, exist_ok=True)
    (sd / f"{prev}.json").write_text(json.dumps({"session_id": sid}), encoding="utf-8")
    pd = root / "projects" / "p"
    pd.mkdir(parents=True, exist_ok=True)
    rows = []
    for i in range(n_calls):
        rows.append({"type": "assistant", "timestamp": f"2026-11-24T01:{i % 60:02d}:00Z",
                     "message": {"id": f"m{i}", "usage": {"input_tokens": 1000 * (i + 1), "output_tokens": 50},
                                 "content": [{"type": "text", "text": f"step {i} {extra_text}"},
                                             {"type": "tool_use", "id": f"t{i}", "name": "Read",
                                              "input": {"file_path": f"C:\\x\\f{i % 2}.md"}}]}})
        rows.append({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": f"t{i}",
                                                              "content": "z" * 50}]}})
    (pd / f"{sid}.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return root / "projects"


def give_key(root, monkeypatch):
    (root / "k").mkdir()
    (root / "k" / "key.txt").write_text(FAKE_KEY + "\n", encoding="utf-8")
    monkeypatch.setattr(CR, "KEY_REL", "k/key.txt")


@pytest.fixture()
def server(monkeypatch):
    state = {"requests": [], "status": 200, "queue": [],
             "reply": {"content": [{"type": "text", "text": "問題一｜10:00｜改法一\n\n問題二｜20k｜改法二"}],
                       "usage": {"input_tokens": 3000, "output_tokens": 500}, "stop_reason": "end_turn"}}

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            state["requests"].append({"path": self.path, "body": body,
                                      "headers": {k.lower(): v for k, v in self.headers.items()}})
            # "queue": replies in order, then "reply" (max_tokens, then the resend)
            ok = state["queue"].pop(0) if state["queue"] else state["reply"]
            data = json.dumps(ok if state["status"] == 200 else {"error": "boom " + FAKE_KEY}).encode()
            self.send_response(state["status"])
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *a):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    # poll 0.05s: the default 0.5s makes every shutdown() in teardown wait up to 0.5s
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
    monkeypatch.setattr(CR, "ENDPOINT", f"http://127.0.0.1:{srv.server_address[1]}/v1/messages")
    yield state
    srv.shutdown()
    srv.server_close()


# ---------------------------------------------------------------- frequency

@pytest.mark.parametrize("prev,expected", [
    ("lead", True), ("lead2", True), ("lead9", True), ("lead20", True),
    ("lead21", False), ("lead22", True), ("lead23", False), ("lead24", True),
    ("builder-L0071", False), ("", False), ("leadx", False)])
def test_should_run(prev, expected):
    assert CR.should_run(prev, CR.DEFAULTS) is expected


def test_lead_number():
    assert CR.lead_number("lead") == 1 and CR.lead_number("lead10") == 10 and CR.lead_number("sub-lead2") is None


def test_defaults_fixed_values():
    assert CR.DEFAULTS == {"enabled": False, "until_lead": 20, "every_before": 1, "every_after": 2,
                           "tier": "strong", "effort": "medium", "input_max_chars": 50000, "max_tokens": 8000,
                           "known_design": [], "prev_digest_max_chars": 600, "bundle_segments_max_chars": 1500,
                           "mode": "digest", "full": {}, "term_max_usd": 1.5}
    assert CR.HARD_MAX_USD == 1.0 and CR.LOG_LINES == 1 and CR.TITLE_CHARS == 40


# ---------------------------------------------------------------- prompt

KNOWN = ["開場整包不裁", "25 萬交棒"]
PREV_REVIEW = ("# 乾淨審查：lead8\n\n- 時刻：x\n\n問題｜依據｜改法\n"
               "起點偏高｜81k｜精簡\n- 重複讀檔｜a.md 2 次｜先 Grep\n起點偏高｜再報｜重複\n\n細節：\n- 沒有直線的行\n")


def test_system_without_list_is_base():
    assert CR.build_system(dict(CR.DEFAULTS)) == CR.SYSTEM


def test_system_lists_known_design_and_exception():
    s = CR.build_system(dict(CR.DEFAULTS, known_design=KNOWN + ["  "]))
    assert s.startswith(CR.SYSTEM) and CR.KNOWN_HEAD in s and CR.KNOWN_EXCEPTION in s
    assert "- 開場整包不裁\n- 25 萬交棒\n" in s and "-   " not in s


def test_system_asks_for_mistakes():
    for w in ("設計錯誤", "疏失", "重做", "打錯後重試", "遭擋後繞路", "重複讀", "輸出過大", "可合併", "時刻與數字"):
        assert w in CR.SYSTEM
    assert "哪一段、為什麼多餘" in CR.KNOWN_EXCEPTION


def test_prompts_are_yes_no_without_scores():
    """Card L#### B4: checklist of yes/no questions, a 判定 line, no scores."""
    for s, n in ((CR.SYSTEM, 8), (CR.SYSTEM_FULL, 9)):
        assert "是非題，不給分數" in s and "判定：Q1 是 Q2 否" in s
        assert [f"- Q{i} " in s for i in range(1, n + 2)] == [True] * n + [False]
    assert "判定" in CR.SEG_RULE and "不給分數" in CR.SYSTEM_MERGE
    assert CR.conclusion_lines("重複讀檔｜10:00 讀 2 次｜改用 offset｜提示\n判定：Q1 是 Q2 否", 12) == [
        "重複讀檔｜10:00 讀 2 次｜改用 offset｜提示"]


BUNDLE = ("# 開場包\n## Charter\n短\n### general/conduct（Core）\n" + "規" * 50 + "\n"
          "## 卡：x\n## Decisions\n" + "決" * 400 + "\n## Log\n" + "log line\n" * 20)


def test_bundle_segments_table(root):
    d = root / CR.BUNDLES_REL
    d.mkdir(parents=True)
    (d / "lead9.md").write_text(BUNDLE, encoding="utf-8")
    out = CR.bundle_segments(root, "lead9", 1500).splitlines()
    assert out[0].startswith("## 開場包分段（lead9；") and out[1] == "段｜字數｜估 token"
    assert out[2].startswith("Decisions｜") and out[2].endswith("｜" + format(CR.est_tokens("## Decisions\n" + "決" * 400), ","))
    labels = [x.split("｜")[0] for x in out[2:]]
    assert labels[:2] == ["Decisions", "Log"] and "general/conduct（Core）" in labels
    assert CR.bundle_segments(root, "lead9", 0) == "" and CR.bundle_segments(root, "lead8", 1500) == ""
    capped = CR.bundle_segments(root, "lead9", 120)
    assert len(capped) <= 120 and capped.count("\n") >= 2


def test_bundle_segments_labels_redacted(root):
    d = root / CR.BUNDLES_REL
    d.mkdir(parents=True)
    body = "內" * 30 + "\n"
    (d / "lead9.md").write_text(f"## 卡：C:\\Users\\nobody\\cards\\L1.md\n{body}"
                                f"## 寄給 {FAKE_MAIL}\n{body}### 另寄 other.fake@example.net\n{body}",
                                encoding="utf-8")
    out = CR.bundle_segments(root, "lead9", 1500)
    labels = [x.split("｜")[0] for x in out.splitlines()[2:]]
    assert len(labels) == 3
    assert FAKE_MAIL not in out and "other.fake@example.net" not in out and "nobody" not in out
    assert "卡：<路徑>\\L1.md" in labels and "寄給 <遮>" in labels and "另寄 <email>" in labels


def test_est_tokens_fixed_values():
    assert (CR.CJK_TOK, CR.OTHER_TOK, CR.FIXED_TOK) == (1.24, 0.46, 21800)
    assert CR.est_tokens("決" * 100) == 124 and CR.est_tokens("a" * 100) == 46


def test_exception_requires_segment_name():
    assert "段名與估 token" in CR.KNOWN_EXCEPTION and "開場包分段" in CR.KNOWN_EXCEPTION


def test_review_titles():
    assert CR.review_titles(PREV_REVIEW) == ["起點偏高", "重複讀檔"]


def test_prev_digest_newest_earlier_lead(root):
    d = root / CR.OUT_REL
    d.mkdir(parents=True)
    (d / "lead7.md").write_text(PREV_REVIEW.replace("起點偏高", "舊題"), encoding="utf-8")
    (d / "lead8.md").write_text(PREV_REVIEW, encoding="utf-8")
    (d / "lead9.md").write_text(PREV_REVIEW.replace("起點偏高", "本任"), encoding="utf-8")
    out = CR.prev_digest(root, "lead9", 600)
    assert out.splitlines() == [CR.PREV_HEAD.format(name="lead8"), "- 起點偏高", "- 重複讀檔"]
    assert "沒有新證據不重報" in out
    assert CR.prev_digest(root, "lead", 600) == "" and CR.prev_digest(root, "worker-x", 600) == ""
    assert CR.prev_digest(root, "lead9", 0) == ""


def test_prev_digest_cap(root):
    d = root / CR.OUT_REL
    d.mkdir(parents=True)
    many = "\n".join(f"題目{i:03d}{'長' * 30}｜x｜y" for i in range(60))
    (d / "lead.md").write_text(many, encoding="utf-8")
    out = CR.prev_digest(root, "lead2", 600)
    assert len(out) + 2 <= 600 and out.count("\n- ") >= 5
    assert all(len(x) <= CR.TITLE_CHARS + 2 for x in out.splitlines()[1:])


def test_real_constants():
    """guard() patches these at runtime, so check the source text."""
    src = Path(CR.__file__).read_text(encoding="utf-8")
    assert 'KEY_REL = "20_shared/40_identity/10_使用者/40_API金鑰/anthropic-key.txt"' in src
    assert 'ENDPOINT = "https://api.anthropic.com/v1/messages"' in src
    assert 'ANTHROPIC_VERSION = "2026-10-21"' in src


def test_load_cfg_absent_is_disabled(root, monkeypatch):
    settings(monkeypatch, review=None)
    assert CR.load_cfg(root)["enabled"] is False
    settings(monkeypatch, review=ON)
    assert CR.load_cfg(root)["enabled"] is True and CR.load_cfg(root)["input_max_chars"] == 4000


def test_not_due_skips(root, cardp, monkeypatch, server, capsys):
    settings(monkeypatch, review=ON)
    give_key(root, monkeypatch)
    assert CR.run(root, cardp, "lead21", True, make_prev(root, "lead21")) == 0
    assert "SKIP" in capsys.readouterr().out and server["requests"] == []


# ---------------------------------------------------------------- dry run, cap, refusals

def test_dry_run_sends_nothing(root, cardp, monkeypatch, server, capsys):
    settings(monkeypatch, review=ON)
    give_key(root, monkeypatch)
    before = cardp.read_bytes()
    assert CR.run(root, cardp, "lead9", False, make_prev(root)) == 0
    o = capsys.readouterr().out
    assert "乾跑" in o and "輸入" in o and "估計上限" in o
    assert server["requests"] == [] and cardp.read_bytes() == before
    assert not (root / CR.OUT_REL).exists()


def test_apply_but_disabled_sends_nothing(root, cardp, monkeypatch, server, capsys):
    settings(monkeypatch, review=None)
    give_key(root, monkeypatch)
    assert CR.run(root, cardp, "lead9", True, make_prev(root)) == 0
    assert "未啟用" in capsys.readouterr().out and server["requests"] == []


def test_over_cap_refuses(root, cardp, monkeypatch, server, capsys):
    settings(monkeypatch, review=ON, model={"model_id": "fake", "price_in": 4000, "price_out": 20000})
    give_key(root, monkeypatch)
    assert CR.run(root, cardp, "lead9", True, make_prev(root)) == 1
    o = capsys.readouterr().out
    assert "STOP" in o and "lead9" in o and "超過每次上限" in o
    assert server["requests"] == []


def test_missing_model_tier_refuses(root, cardp, monkeypatch, server, capsys):
    settings(monkeypatch, review=ON, model=None)
    give_key(root, monkeypatch)
    assert CR.run(root, cardp, "lead9", True, make_prev(root)) == 1
    assert server["requests"] == []


def test_missing_key_refuses(root, cardp, monkeypatch, server, capsys):
    settings(monkeypatch, review=ON)
    assert CR.run(root, cardp, "lead9", True, make_prev(root)) == 1
    assert "金鑰檔不在" in capsys.readouterr().out and server["requests"] == []


def test_missing_transcript(root, cardp, monkeypatch, capsys):
    settings(monkeypatch, review=ON)
    assert CR.run(root, cardp, "lead9", True, root / "projects") == 1
    assert "找不到" in capsys.readouterr().out


# ---------------------------------------------------------------- send

def test_apply_sends_once_and_writes(root, cardp, monkeypatch, server, capsys):
    settings(monkeypatch, review=ON)
    give_key(root, monkeypatch)
    projects = make_prev(root, n_calls=300, extra_text=f"{FAKE_SK} {FAKE_MAIL}")
    assert CR.run(root, cardp, "lead9", True, projects) == 0
    assert len(server["requests"]) == 1
    req = server["requests"][0]
    assert req["path"] == "/v1/messages"
    assert req["headers"]["authorization"] == "Bearer " + FAKE_KEY
    assert req["headers"]["anthropic-version"] == "2026-10-21"
    b = req["body"]
    assert set(b) == {"model", "max_tokens", "system", "messages", "output_config"}
    assert b["model"] == "fake-model" and b["output_config"] == {"effort": "medium"} and "tools" not in b
    assert b["system"] == CR.SYSTEM
    sent = b["messages"][0]["content"]
    assert len(sent) <= ON["input_max_chars"]
    assert "上一份審查" not in sent
    assert FAKE_SK not in sent and FAKE_MAIL not in sent and "<機密>" in sent
    full = (root / CR.OUT_REL / "lead9.md").read_text(encoding="utf-8")
    assert "問題一" in full and "問題二" in full
    logs = [x for x in C.read_card(cardp)["sections"]["Log"].splitlines() if "審查" in x]
    assert len(logs) == 1 and "乾淨審查：lead9；花費 $" in logs[0] and logs[0].endswith(f"全文 {CR.OUT_REL}/lead9.md")
    assert "問題一" not in logs[0]
    log = next((root / "logs").glob("*.log")).read_text(encoding="utf-8")
    assert "\tok\t" in log and FAKE_KEY not in log
    o = capsys.readouterr().out
    assert FAKE_KEY not in o


def test_apply_sends_known_design_and_prev_titles(root, cardp, monkeypatch, server, capsys):
    settings(monkeypatch, review=dict(ON, known_design=KNOWN))
    give_key(root, monkeypatch)
    projects = make_prev(root)
    base, _ = CR.build_input(root, CR.find_prev_transcript(root, "lead9", projects), "lead9", CR.load_cfg(root))
    d = root / CR.OUT_REL
    d.mkdir(parents=True)
    (d / "lead8.md").write_text(PREV_REVIEW, encoding="utf-8")
    assert CR.run(root, cardp, "lead9", True, projects) == 0
    b = server["requests"][0]["body"]
    assert b["system"] == CR.build_system(CR.load_cfg(root)) and "- 25 萬交棒" in b["system"]
    sent = b["messages"][0]["content"]
    assert sent.startswith(base) and 0 < len(sent) - len(base) <= 600
    assert sent.endswith("- 起點偏高\n- 重複讀檔") and "已報過" in sent
    assert "上一份題目" in capsys.readouterr().out


def test_log_lines_one_line():
    """Card L#### D1: the lead card Log gets only target, cost and full-text path."""
    lines = CR.log_lines("2026-11-24 22:30", "lead9", "x.md", 0.0912)
    assert lines == ["2026-11-24 22:30 乾淨審查：lead9；花費 $0.0912；全文 x.md"]


def test_api_failure_warns_and_logs_one_line(root, cardp, monkeypatch, server, capsys):
    """Card L#### D9: a failed send is visible in the card Log, 1 line, without the key."""
    settings(monkeypatch, review=ON)
    give_key(root, monkeypatch)
    server["status"] = 500
    before = cardp.read_text(encoding="utf-8")
    assert CR.run(root, cardp, "lead9", True, make_prev(root)) == 2
    o = capsys.readouterr().out
    assert o.count("WARN") == 1 and "API 失敗" in o and FAKE_KEY not in o
    assert len(server["requests"]) == 1  # no retry
    after = cardp.read_text(encoding="utf-8")
    added = [x for x in after.splitlines() if x not in before.splitlines()]
    assert len(added) == 1 and "乾淨審查失敗：lead9；API 失敗（HTTP 500" in added[0]
    assert FAKE_KEY not in after and not (root / CR.OUT_REL / "lead9.md").exists()
    assert "無帶入" in (root / CR.CARRY_REL / "lead.md").read_text(encoding="utf-8")


def test_missing_key_logs_one_line(root, cardp, monkeypatch, server):
    settings(monkeypatch, review=ON)
    assert CR.run(root, cardp, "lead9", True, make_prev(root)) == 1
    logs = [x for x in C.read_card(cardp)["sections"]["Log"].splitlines() if "乾淨審查失敗" in x]
    assert len(logs) == 1 and "金鑰檔不在" in logs[0]


@pytest.mark.parametrize("text,kind", [
    ("HTTP 401 invalid x-api-key", "金鑰無效或到期"), ("HTTP 403 forbidden", "金鑰無效或到期"),
    ("HTTP 402 payment required", "額度用完"), ("HTTP 400 Your credit balance is too low", "額度用完"),
    ("HTTP 429 slow down", "遭限流"), ("HTTP 500 boom", "API 失敗"), ("timed out", "API 失敗")])
def test_fail_reason(text, kind):
    r = CR.fail_reason(Exception(text + " " + FAKE_SK + " " + "x" * 300))
    assert r.startswith(kind + "（") and FAKE_SK not in r and len(r) <= len(kind) + 2 + CR.FAIL_CHARS


# ---------------------------------------------------------------- handoff integration

def lead_card_for_takeover(root, monkeypatch):
    monkeypatch.setattr(handoff, "git_dirty", lambda root: [])
    monkeypatch.setattr(handoff, "PROJECTS", root / "projects")
    assert C.main(["--root", str(root), "new", "--kind", "lead", "--title", "lead 卡", "--name", "lead-t", "--apply"]) == 0
    p = next(C.cards_dir(root).glob("*_lead-t.md"))
    C.main(["--root", str(root), "set", str(p), "--owner", "lead10", "--apply"])
    C.main(["--root", str(root), "set", str(p), "--previous", "lead9", "--apply"])
    return p


def test_takeover_never_blocked_by_review(root, monkeypatch, capsys):
    p = lead_card_for_takeover(root, monkeypatch)

    def boom(*a, **k):
        raise RuntimeError("fake failure")
    monkeypatch.setattr(handoff, "load_review", lambda: SimpleNamespace(run=boom))
    assert handoff.main(["--root", str(root), "takeover", str(p), "--now", "n", "--next", "x", "--apply"]) == 0
    o = capsys.readouterr().out
    assert "乾淨審查失敗，不擋交棒" in o and o.count("RuntimeError") == 1


@pytest.mark.parametrize("kind,err", [("missing", "ModuleNotFoundError"), ("syntax", "SyntaxError")])
def test_takeover_survives_review_import_failure(root, monkeypatch, capsys, tmp_path, kind, err):
    p = lead_card_for_takeover(root, monkeypatch)
    if kind == "missing":
        monkeypatch.setitem(sys.modules, "clean_review", None)  # real lazy import now fails
    else:
        bad = tmp_path / "badmod"
        bad.mkdir()
        (bad / "clean_review.py").write_text("def run(:\n", encoding="utf-8")
        monkeypatch.delitem(sys.modules, "clean_review", raising=False)
        monkeypatch.setattr(sys, "path", [str(bad)] + sys.path)
    assert handoff.main(["--root", str(root), "takeover", str(p), "--now", "n", "--next", "x", "--apply"]) == 0
    o = capsys.readouterr().out
    assert f"乾淨審查失敗，不擋交棒：{err}" in o
    assert "接手：lead10" in p.read_text(encoding="utf-8")


def test_handoff_has_no_top_level_review_import():
    src = Path(handoff.__file__).read_text(encoding="utf-8")
    assert not any(ln.startswith("import clean_review") for ln in src.splitlines())
    assert CR.TIMEOUT_S == 120


# ---------------------------------------------------------------- monthly spend cap

def seed_ledger(root, usd):
    p = CR.SL.ledger_path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"ts": datetime.now().isoformat(timespec="seconds"), "kind": "reserve", "id": "x",
                             "usd": usd}) + "\n", encoding="utf-8")


def ledger(root):
    return [json.loads(x) for x in CR.SL.ledger_path(root).read_text(encoding="utf-8").splitlines()]


def test_month_cap_reached_refuses_without_request(root, cardp, monkeypatch, server, capsys):
    settings(monkeypatch, review=ON)
    give_key(root, monkeypatch)
    projects = make_prev(root, n_calls=300)
    seed_ledger(root, 94.999)
    assert CR.run_lead(root, cardp, "lead9", True, CR.load_cfg(root), projects) == 1
    assert server["requests"] == []
    assert "超過月上限 $95" in capsys.readouterr().out
    assert len(ledger(root)) == 1


def test_apply_reserves_then_settles(root, cardp, monkeypatch, server):
    settings(monkeypatch, review=ON)
    give_key(root, monkeypatch)
    projects = make_prev(root, n_calls=300)
    assert CR.run_lead(root, cardp, "lead9", True, CR.load_cfg(root), projects) == 0
    r, s = ledger(root)
    assert (r["kind"], r["tool"], r["ref"], s["kind"], s["id"]) == ("reserve", "clean-review", "lead9", "settle", r["id"])
    assert s["usd"] <= r["usd"]
