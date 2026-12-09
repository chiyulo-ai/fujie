"""test_worker_sample
用途：worker_sample（乾淨審查抽查 worker）的回歸測試；假 Batches API（127.0.0.1 本機假伺服器）、假金鑰、自建假紀錄檔，不碰真金鑰與真網路。
用法：python -m pytest -p no:cacheprovider 20_shared/30_tools/cli/handoff/tests/test_worker_sample.py
結束碼：0 全過｜1 有失敗
"""
import json
import sys
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import clean_review as CR  # noqa: E402
import worker_sample as WS  # noqa: E402

C = CR.C
FAKE_KEY = "fake-test-key-not-real-0078"
MODEL = {"model_id": "fake-model", "price_in": 4, "price_out": 20}
CFG = {"enabled": True, "until_lead": 20, "every_before": 1, "every_after": 2, "tier": "strong", "effort": "medium",
       "input_max_chars": 4000, "max_tokens": 1000, "workers": {"enabled": True, "roles": ["worker"], "input_max_chars": 4000, "max_tokens": 1000}}
NOW = datetime(2026, 11, 24, 23, 46)


@pytest.fixture(autouse=True)
def guard(tmp_path, monkeypatch):
    monkeypatch.setattr(CR, "KEY_REL", "no-such-dir/key.txt")
    monkeypatch.setattr(CR, "ENDPOINT", "http://127.0.0.1:9/never")
    monkeypatch.setattr(WS, "API_BASE", "http://127.0.0.1:9/v1")
    monkeypatch.setattr(CR, "LOG_DIR", tmp_path / "logs")
    monkeypatch.setattr(CR, "user_strings", lambda root: ())
    monkeypatch.setattr(C, "now", lambda: NOW)
    monkeypatch.setattr(WS.SL, "month_cap", lambda root: 95.0)  # the ledger itself lands in tmp root


@pytest.fixture()
def root(tmp_path):
    (tmp_path / "10_rulebook").mkdir()
    (tmp_path / "20_shared" / "20_work" / "cards").mkdir(parents=True)
    return tmp_path


def new_card(root, name, status=None, log=()):
    assert C.main(["--root", str(root), "new", "--kind", "task", "--title", name, "--name", name, "--apply"]) == 0
    p = next(C.cards_dir(root).glob(f"*_{name}.md"))
    t = p.read_text(encoding="utf-8")
    if status:
        t = t.replace("status: todo", f"status: {status}", 1)
    p.write_text(t, encoding="utf-8", newline="\n")
    for ln in log:
        C.edit_card(p, lambda ct, ln=ln: ct.append("Log", ln), True)
    return p


def lead_card(root):
    return new_card(root, "lead", log=["2026-11-24 23:12 接手：lead11 上任（前任 lead10）",
                                       "2026-11-24 23:46 接手：lead12 上任（前任 lead11）"])


def make_worker(root, name, n_calls, status="done", role="worker", at="2026-11-24T23:30:00"):
    card = new_card(root, name.replace("-", "x"), status)
    sid = f"sid-{name}"
    sd = root / CR.SESSIONS_REL
    sd.mkdir(parents=True, exist_ok=True)
    (sd / f"{name}.json").write_text(json.dumps({"session": name, "session_id": sid, "role": role,
                                                 "last_prompt_at": at, "card": str(card)}), encoding="utf-8")
    pd = root / "projects" / "p"
    pd.mkdir(parents=True, exist_ok=True)
    rows = []
    for i in range(n_calls):
        rows.append({"type": "assistant", "timestamp": f"2026-11-24T15:{i % 60:02d}:00Z",
                     "message": {"id": f"{name}m{i}", "usage": {"input_tokens": 1000 * (i + 1), "output_tokens": 50},
                                 "content": [{"type": "tool_use", "id": f"{name}t{i}", "name": "Read",
                                              "input": {"file_path": "C:\\x\\f.md"}}]}})
        rows.append({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": f"{name}t{i}",
                                                              "content": "z" * 30}]}})
    (pd / f"{sid}.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return root / "projects"


def give_key(root, monkeypatch):
    (root / "k").mkdir()
    (root / "k" / "key.txt").write_text(FAKE_KEY + "\n", encoding="utf-8")
    monkeypatch.setattr(CR, "KEY_REL", "k/key.txt")


@pytest.fixture()
def server(monkeypatch):
    state = {"requests": [], "status": "ended", "results_url": None, "results": []}

    class H(BaseHTTPRequestHandler):
        def _send(self, obj, raw=None):
            data = raw if raw is not None else json.dumps(obj).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            state["requests"].append(("POST", self.path, body, self.headers.get("Authorization")))
            if self.path.endswith("/messages/batches"):
                self._send({"id": "msgbatch_fake1", "processing_status": "in_progress"})
            else:
                self._send({"content": [{"type": "text", "text": "前任問題｜1｜改法"}],
                            "usage": {"input_tokens": 100, "output_tokens": 10}, "stop_reason": "end_turn"})

        def do_GET(self):
            state["requests"].append(("GET", self.path, None, self.headers.get("Authorization")))
            if self.path.endswith("/results"):
                self._send(None, ("\n".join(json.dumps(r) for r in state["results"]) + "\n").encode())
            else:
                self._send({"id": "msgbatch_fake1", "processing_status": state["status"],
                            "results_url": state["results_url"] or base + "/messages/batches/msgbatch_fake1/results"})

        def log_message(self, *a):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    # poll 0.05s: the default 0.5s makes every shutdown() in teardown wait up to 0.5s
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}/v1"
    monkeypatch.setattr(WS, "API_BASE", base)
    monkeypatch.setattr(CR, "ENDPOINT", base + "/messages")
    yield state
    srv.shutdown()
    srv.server_close()


def do_submit(root, card, projects, apply=True, cfg=CFG):
    return WS.submit(root, card, "lead11", cfg, MODEL, CR.SYSTEM, (), apply, CR.KEY_REL, CR.ANTHROPIC_VERSION,
                     CR.SESSIONS_REL, projects, CR.write_log)


# ---------------------------------------------------------------- fixed values

def test_fixed_values():
    assert WS.WORKER_MAX_USD == 5.0 and WS.BATCH_FACTOR == 0.5 and WS.EXPIRE_HOURS == 30
    assert WS.WORKER_DEFAULTS == {"enabled": False, "roles": ["worker", "reviewer"], "input_max_chars": 15000,
                                  "max_tokens": 4000}
    assert WS.DONE_STATUSES == ("review", "done", "cancel") and WS.LINES_PER_WORKER == 0
    src = Path(WS.__file__).read_text(encoding="utf-8")
    assert 'API_BASE = "https://api.anthropic.com/v1"' in src
    assert 'BATCH_REL = "20_shared/20_work/usage/clean-review/batches"' in src
    assert 'WORKER_OUT_REL = "20_shared/20_work/usage/clean-review/workers"' in src


def test_worker_cfg_defaults_off():
    assert WS.worker_cfg({})["enabled"] is False
    assert WS.worker_cfg({"workers": {"max_tokens": 1}}) == {"enabled": False, "roles": ["worker", "reviewer"],
                                                             "input_max_chars": 15000, "max_tokens": 1}


# ---------------------------------------------------------------- selection

def test_term_start_takes_last_match(root):
    card = new_card(root, "lead", log=["2026-11-24 10:00 接手：lead11 上任（前任 lead10）",
                                       "2026-11-24 23:12 接手：lead11 上任（前任 lead10）"])
    assert WS.term_start(card, "lead11") == datetime(2026, 11, 24, 23, 12)
    assert WS.term_start(card, "lead9") is None


def test_pick_filters_and_sorts(root):
    make_worker(root, "builder-a", 3)
    make_worker(root, "builder-b", 8)
    make_worker(root, "builder-c", 5)
    make_worker(root, "builder-open", 20, status="doing")
    make_worker(root, "reviewer-x", 20, role="reviewer")
    make_worker(root, "builder-old", 20, at="2026-11-24T20:00:00")
    proj = make_worker(root, "builder-late", 20, at="2026-11-24T23:50:00")
    got = WS.pick(root, root / CR.SESSIONS_REL, datetime(2026, 11, 24, 23, 12), NOW, ["worker"], proj)
    assert [g["session"] for g in got] == ["builder-b", "builder-c", "builder-a"]
    got = WS.pick(root, root / CR.SESSIONS_REL, datetime(2026, 11, 24, 23, 12), NOW, ["worker", "reviewer"], proj)
    assert [g["session"] for g in got] == ["reviewer-x", "builder-b", "builder-c", "builder-a"]


def one(name, est):
    return {"session": name, "parts": [{"k": 1, "w": 0, "est": est}]}


def test_allot_drops_whole_sessions_that_overflow():
    """Trim rule kept for 1-part sessions: biggest first, keep while the total stays <= cap."""
    kept, dropped = WS.allot([one("a", 0.3), one("b", 0.3), one("c", 0.15), one("d", 0.1)], 0.5, 1)
    assert [p["session"] for p in kept] == ["a", "c"] and [p["session"] for p in dropped] == ["b", "d"]
    kept, dropped = WS.allot([one("x", 0.6)], 0.5, 1)
    assert kept == [] and [p["session"] for p in dropped] == ["x"]


def test_allot_keeps_highest_weight_parts():
    """Card L#### D8: over the cap, only the parts worth most are sent, in file order."""
    p = {"session": "a", "parts": [{"k": 1, "w": 0, "est": 0.2}, {"k": 2, "w": 5, "est": 0.2},
                                   {"k": 3, "w": 9, "est": 0.2}, {"k": 4, "w": 5, "est": 0.2}]}
    kept, dropped = WS.allot([p, one("b", 0.2)], 0.5, 8)
    assert [x["k"] for x in kept[0]["send"]] == [2, 3] and [q["session"] for q in dropped] == ["b"]
    kept, _ = WS.allot([p], 5.0, 3)
    assert [x["k"] for x in kept[0]["send"]] == [2, 3, 4]  # max_parts


def test_warn_dropped_one_line(capsys):
    """Card L#### D1: all dropped sessions in 1 WARN line, no per-session estimate."""
    WS.warn_dropped(0.5, [one("builder-a", 0.6), one("builder-b", 0.7), one("reviewer-c", 0.8)])
    lines = capsys.readouterr().out.splitlines()
    assert lines == ["[clean-review] WARN 超過上限 $0.5000，不送 3 個：builder-a、builder-b、reviewer-c"]
    WS.warn_dropped(0.5, [])
    assert capsys.readouterr().out == ""


# ---------------------------------------------------------------- submit

def test_submit_dry_run_sends_nothing(root, server, monkeypatch):
    give_key(root, monkeypatch)
    card = lead_card(root)
    proj = make_worker(root, "builder-a", 3)
    assert do_submit(root, card, proj, apply=False) == 0
    assert server["requests"] == [] and not (root / WS.BATCH_REL).exists()


def test_submit_window_override(root, server, monkeypatch, capsys):
    """Card L####: backfill a term whose Log has a wrong '接手' line."""
    give_key(root, monkeypatch)
    card = lead_card(root)
    make_worker(root, "builder-a", 3)
    proj = make_worker(root, "builder-old", 3, at="2026-11-24T20:00:00")
    capsys.readouterr()
    assert WS.submit(root, card, "lead11", CFG, MODEL, CR.SYSTEM, (), False, CR.KEY_REL, CR.ANTHROPIC_VERSION,
                     CR.SESSIONS_REL, proj, CR.write_log, since=datetime(2026, 11, 24, 19, 0),
                     until=datetime(2026, 11, 24, 23, 0)) == 0
    o = capsys.readouterr().out
    assert "抽查 builder-old" in o and "抽查 builder-a" not in o
    assert "任期窗 2026-11-24 19:00 – 2026-11-24 23:00" in o
    assert server["requests"] == []
    # no takeover line needed when the window is given
    card2 = new_card(root, "lead2")
    assert WS.submit(root, card2, "lead11", CFG, MODEL, CR.SYSTEM, (), False, CR.KEY_REL, CR.ANTHROPIC_VERSION,
                     CR.SESSIONS_REL, proj, CR.write_log, since=datetime(2026, 11, 24, 19, 0)) == 0
    assert "抽查 builder-old" in capsys.readouterr().out


def test_cli_since_until_parse(root, monkeypatch):
    seen = {}
    monkeypatch.setattr(CR, "run", lambda r, p, prev, apply, projects=None, since=None, until=None:
                        seen.update(prev=prev, since=since, until=until) or 0)
    card = lead_card(root)
    assert CR.main(["--root", str(root), "--card", str(card), "--prev", "lead11",
                    "--since", "2026-11-24 19:00", "--until", "2026-11-24 23:00"]) == 0
    assert seen == {"prev": "lead11", "since": datetime(2026, 11, 24, 19, 0), "until": datetime(2026, 11, 24, 23, 0)}
    assert CR.main(["--root", str(root), "--card", str(card), "--prev", "lead11", "--since", "bad"]) == 1


def test_submit_disabled_sends_nothing(root, server, monkeypatch):
    give_key(root, monkeypatch)
    card = lead_card(root)
    proj = make_worker(root, "builder-a", 3)
    cfg = dict(CFG, workers={"enabled": False})
    assert do_submit(root, card, proj, cfg=cfg) == 0
    assert server["requests"] == []


def test_submit_over_cap_stops(root, server, monkeypatch, capsys):
    give_key(root, monkeypatch)
    monkeypatch.setattr(WS, "WORKER_MAX_USD", 0.000001)
    card = lead_card(root)
    proj = make_worker(root, "builder-a", 3)
    assert do_submit(root, card, proj) == 1
    assert server["requests"] == [] and "STOP" in capsys.readouterr().out


def test_submit_sends_one_batch(root, server, monkeypatch, capsys):
    give_key(root, monkeypatch)
    card = lead_card(root)
    make_worker(root, "builder-a", 3)
    proj = make_worker(root, "builder-b", 6)
    assert do_submit(root, card, proj) == 0
    assert len(server["requests"]) == 1
    method, path, body, auth = server["requests"][0]
    assert (method, path) == ("POST", "/v1/messages/batches")
    assert [r["custom_id"] for r in body["requests"]] == ["builder-b", "builder-a"]
    assert body["requests"][0]["params"]["system"] == CR.SYSTEM and auth == "Bearer " + FAKE_KEY
    pend = json.loads((root / WS.BATCH_REL / "lead11.json").read_text(encoding="utf-8"))
    assert pend["batch_id"] == "msgbatch_fake1" and pend["sessions"] == ["builder-b", "builder-a"]
    assert "抽查送出：lead11 任內 builder-b、builder-a" in card.read_text(encoding="utf-8")
    assert FAKE_KEY not in capsys.readouterr().out


# ---------------------------------------------------------------- fetch

def submitted(root, monkeypatch, server):
    give_key(root, monkeypatch)
    card = lead_card(root)
    proj = make_worker(root, "builder-a", 3)
    assert do_submit(root, card, proj) == 0
    server["requests"].clear()
    return card


def do_fetch(root, card, apply=True):
    return WS.fetch(root, card, apply, CR.KEY_REL, CR.ANTHROPIC_VERSION, CR.write_log)


def test_fetch_not_ended_keeps_pending(root, server, monkeypatch):
    card = submitted(root, monkeypatch, server)
    server["status"] = "in_progress"
    assert do_fetch(root, card) == 0
    assert "fetched_at" not in json.loads((root / WS.BATCH_REL / "lead11.json").read_text(encoding="utf-8"))
    assert [r[0] for r in server["requests"]] == ["GET"]


def test_fetch_writes_results(root, server, monkeypatch):
    card = submitted(root, monkeypatch, server)
    server["results"] = [{"custom_id": "builder-a", "result": {"type": "succeeded", "message": {
        "content": [{"type": "text", "text": "問題一｜10:00｜改法一\n問題二｜20k｜改法二"}],
        "usage": {"input_tokens": 1000000, "output_tokens": 0}, "stop_reason": "end_turn"}}}]
    assert do_fetch(root, card) == 0
    out = (root / WS.WORKER_OUT_REL / "builder-a.md").read_text(encoding="utf-8")
    assert "問題一" in out and "$2.000000" in out  # 1M input tokens * 4 USD * 0.5
    text = card.read_text(encoding="utf-8")
    rows = [x for x in C.read_card(card)["sections"]["Log"].splitlines() if "抽查：" in x]
    assert len(rows) == 1
    assert rows[0].endswith("抽查：builder-a；花費 $2.0000；全文 20_shared/20_work/usage/clean-review/workers/builder-a.md")
    assert "抽查審查" not in text and "問題二" not in text
    pend = json.loads((root / WS.BATCH_REL / "lead11.json").read_text(encoding="utf-8"))
    assert pend["fetched_at"] and pend["spent_usd"] == 2.0
    server["requests"].clear()
    assert do_fetch(root, card) == 0 and server["requests"] == []


def test_fetch_refuses_foreign_results_url(root, server, monkeypatch):
    card = submitted(root, monkeypatch, server)
    server["results_url"] = "https://elsewhere.example/results"
    assert do_fetch(root, card) == 1
    assert [r[0] for r in server["requests"]] == ["GET"]


def test_fetch_dry_run(root, server, monkeypatch):
    card = submitted(root, monkeypatch, server)
    assert do_fetch(root, card, apply=False) == 0 and server["requests"] == []


# ---------------------------------------------------------------- through clean_review.run

def test_run_does_lead_then_batch(root, server, monkeypatch):
    give_key(root, monkeypatch)
    table = {CR.SETTING_KEY: CFG, CR.MODELS_KEY + "strong": MODEL}
    monkeypatch.setattr(C, "load_setting", lambda r, k, d: table.get(k, d))
    card = lead_card(root)
    proj = make_worker(root, "builder-a", 3)
    sd = root / CR.SESSIONS_REL
    (sd / "lead11.json").write_text(json.dumps({"session": "lead11", "session_id": "sid-builder-a", "role": "lead"}),
                                    encoding="utf-8")
    assert CR.run(root, card, "lead11", True, proj) == 0
    assert [(r[0], r[1]) for r in server["requests"]] == [("POST", "/v1/messages"), ("POST", "/v1/messages/batches")]


# ---------------------------------------------------------------- full conversation mode

def full_opts(seg_chars=1000, max_segments=8):
    ft = CR.load_ft()
    return {"build": lambda p: ft.build(p, {"seg_chars": seg_chars}, ()), "weight": ft.weight,
            "base": CR.SYSTEM_FULL, "seg_rule": CR.SEG_RULE, "final_rule": CR.FINAL_RULE,
            "head": CR.SEG_HEAD_FULL, "max_segments": max_segments}


def submit_full(root, card, projects, cap=None, on_fail=None, full=None):
    return WS.submit(root, card, "lead11", CFG, MODEL, CR.SYSTEM, (), True, CR.KEY_REL, CR.ANTHROPIC_VERSION,
                     CR.SESSIONS_REL, projects, CR.write_log, cap=cap, full=full or full_opts(), on_fail=on_fail)


def n_segments(root, name):
    return len(full_opts()["build"](root / "projects" / "p" / f"sid-{name}.jsonl")[0])


def test_submit_full_one_request_per_segment(root, server, monkeypatch):
    give_key(root, monkeypatch)
    card = lead_card(root)
    proj = make_worker(root, "builder-a", 40)
    n = n_segments(root, "builder-a")
    assert n > 1
    assert submit_full(root, card, proj) == 0
    reqs = server["requests"][0][2]["requests"]
    assert [r["custom_id"] for r in reqs] == [f"builder-a__s{k}" for k in range(1, n + 1)]
    for k, r in enumerate(reqs, 1):
        assert r["params"]["system"] == CR.SYSTEM_FULL + "\n" + CR.SEG_RULE.format(k=k, n=n)
        text = r["params"]["messages"][0]["content"]
        assert text.startswith(f"## builder-a 的對話紀錄 第 {k}/{n} 段\n") and "<路徑>" in text and "C:\\x" not in text
    pend = json.loads((root / WS.BATCH_REL / "lead11.json").read_text(encoding="utf-8"))
    assert pend["by_id"] == {f"builder-a__s{k}": ["builder-a", k, n] for k in range(1, n + 1)} and pend["partial"] == {}


def test_submit_full_single_segment_uses_final_rule(root, server, monkeypatch):
    give_key(root, monkeypatch)
    card = lead_card(root)
    proj = make_worker(root, "builder-a", 3)
    assert submit_full(root, card, proj) == 0
    reqs = server["requests"][0][2]["requests"]
    assert [r["custom_id"] for r in reqs] == ["builder-a__s1"]
    assert reqs[0]["params"]["system"] == CR.SYSTEM_FULL + "\n" + CR.FINAL_RULE


def test_submit_full_carries_worker_pack(root, server, monkeypatch):
    """Card L#### D3: Q7 checks the worker's own opening bundle: full text in part 1, size table in every part."""
    give_key(root, monkeypatch)
    card = lead_card(root)
    proj = make_worker(root, "builder-a", 40)
    d = root / CR.BUNDLES_REL
    d.mkdir(parents=True, exist_ok=True)
    (d / "builder-a.md").write_text("# 開場包\n## 角色：builder\n" + "做" * 200 + "\n", encoding="utf-8")
    full = dict(full_opts(), bundle=lambda name, first: CR.bundle_block(root, name, (), first))
    assert submit_full(root, card, proj, full=full) == 0
    texts = [r["params"]["messages"][0]["content"] for r in server["requests"][0][2]["requests"]]
    assert len(texts) > 1 and "## 開場包全文（builder-a" in texts[0]
    assert all("## 開場包全文" not in t for t in texts[1:]) and all("角色：builder｜" in t for t in texts)


def test_submit_full_over_cap_sends_key_segments_and_says_so(root, server, monkeypatch, capsys):
    """Card L#### D8."""
    give_key(root, monkeypatch)
    card = lead_card(root)
    proj = make_worker(root, "builder-a", 40)
    n = n_segments(root, "builder-a")
    assert submit_full(root, card, proj, cap=0.03) == 0
    reqs = server["requests"][0][2]["requests"]
    assert 0 < len(reqs) < n
    pend = json.loads((root / WS.BATCH_REL / "lead11.json").read_text(encoding="utf-8"))
    assert pend["partial"] == {"builder-a": f"{len(reqs)}/{n}"} and pend["est_usd"] <= 0.03
    assert f"只送重點段：builder-a {len(reqs)}/{n}" in card.read_text(encoding="utf-8")
    assert f"只送重點段 {len(reqs)}/{n}" in capsys.readouterr().out


def test_cap_only_lowers_the_code_ceiling(root, server, monkeypatch, capsys):
    give_key(root, monkeypatch)
    card = lead_card(root)
    proj = make_worker(root, "builder-a", 3)
    assert submit_full(root, card, proj, cap=0.0) == 1
    assert server["requests"] == [] and "上限 $0.0000" in capsys.readouterr().out
    monkeypatch.setattr(WS, "WORKER_MAX_USD", 0.000001)
    assert submit_full(root, card, proj, cap=99.0) == 1 and server["requests"] == []


def test_submit_failures_reach_the_hook(root, server, monkeypatch):
    """Card L#### D9."""
    card = lead_card(root)
    proj = make_worker(root, "builder-a", 3)
    seen = []
    assert submit_full(root, card, proj, on_fail=lambda c, who, why: seen.append((who, why))) == 1  # no key file
    give_key(root, monkeypatch)
    monkeypatch.setattr(WS, "API_BASE", "http://127.0.0.1:9/v1")
    assert submit_full(root, card, proj, on_fail=lambda c, who, why: seen.append((who, why))) == 2
    assert [w for w, _ in seen] == ["抽查 lead11 任內"] * 2
    assert "金鑰檔不在" in seen[0][1] and "批次送出失敗" in seen[1][1] and FAKE_KEY not in str(seen)


def ok(cid, text):
    return {"custom_id": cid, "result": {"type": "succeeded", "message": {
        "content": [{"type": "text", "text": text}], "usage": {"input_tokens": 1000, "output_tokens": 100},
        "stop_reason": "end_turn"}}}


def test_fetch_full_joins_segments_and_calls_carry(root, server, monkeypatch):
    give_key(root, monkeypatch)
    card = lead_card(root)
    proj = make_worker(root, "builder-a", 40)
    n = n_segments(root, "builder-a")
    assert submit_full(root, card, proj) == 0
    server["results"] = [ok("builder-a__s2", "二段問題｜10:02｜改法｜程式"), ok("builder-a__s1", "一段問題｜10:01｜改法｜規章"),
                         {"custom_id": "builder-a__s3", "result": {"type": "errored"}}]
    got = []
    assert WS.fetch(root, card, True, CR.KEY_REL, CR.ANTHROPIC_VERSION, CR.write_log, carry=got.append) == 0
    out = (root / WS.WORKER_OUT_REL / "builder-a.md").read_text(encoding="utf-8")
    assert out.index(f"## 第 1/{n} 段\n一段問題") < out.index(f"## 第 2/{n} 段\n二段問題")
    assert "未完成的段：3（errored）" in out and "token 2000 入、200 出" in out
    assert list(got[0]) == ["builder-a"] and "一段問題" in got[0]["builder-a"]
    rows = [x for x in C.read_card(card)["sections"]["Log"].splitlines() if "抽查：" in x]
    assert len(rows) == 1 and rows[0].endswith("；未完成的段 3（errored）")


def test_fetch_max_tokens_and_empty_are_not_reviews(root, server, monkeypatch, capsys):
    """Card L#### D1, D3: cut or empty replies are FAIL, never stored as a review; carry is still overwritten."""
    card = submitted(root, monkeypatch, server)
    server["results"] = [{"custom_id": "builder-a", "result": {"type": "succeeded", "message": {
        "content": [], "usage": {"input_tokens": 1000000, "output_tokens": 0}, "stop_reason": "max_tokens"}}}]
    got = []
    assert WS.fetch(root, card, True, CR.KEY_REL, CR.ANTHROPIC_VERSION, CR.write_log, carry=got.append) == 0
    assert got == [{}] and not (root / WS.WORKER_OUT_REL / "builder-a.md").exists()
    assert "FAIL 抽查 builder-a 沒拿到完整結果：1（max_tokens）；花費 $2.0000" in capsys.readouterr().out
    rows = [x for x in C.read_card(card)["sections"]["Log"].splitlines() if "抽查：" in x]
    assert len(rows) == 1 and rows[0].endswith("抽查：builder-a 未完成（1（max_tokens））；花費 $2.0000")
    assert json.loads((root / WS.BATCH_REL / "lead11.json").read_text(encoding="utf-8"))["spent_usd"] == 2.0
    rel = CR.worker_carry(root, CR.DEFAULTS, {})
    body = (root / rel).read_text(encoding="utf-8")
    assert "無帶入" in body and body.count("\n- ") == 1


def test_fetch_reads_pending_file_without_by_id(root, server, monkeypatch):
    card = submitted(root, monkeypatch, server)
    bp = root / WS.BATCH_REL / "lead11.json"
    pend = json.loads(bp.read_text(encoding="utf-8"))
    del pend["by_id"], pend["partial"]
    bp.write_text(json.dumps(pend), encoding="utf-8")
    server["results"] = [ok("builder-a", "舊格式問題｜1｜改法")]
    assert do_fetch(root, card) == 0
    assert "舊格式問題" in (root / WS.WORKER_OUT_REL / "builder-a.md").read_text(encoding="utf-8")


def test_fetch_failure_reaches_the_hook(root, server, monkeypatch):
    card = submitted(root, monkeypatch, server)
    monkeypatch.setattr(WS, "API_BASE", "http://127.0.0.1:9/v1")
    seen = []
    assert WS.fetch(root, card, True, CR.KEY_REL, CR.ANTHROPIC_VERSION, CR.write_log,
                    on_fail=lambda c, who, why: seen.append((who, why))) == 2
    assert len(seen) == 1 and seen[0][0] == "抽查批次 msgbatch_fake1" and "結果取不回" in seen[0][1]


def test_foreign_results_url_reaches_the_hook(root, server, monkeypatch):
    """This refusal used to print WARN only."""
    card = submitted(root, monkeypatch, server)
    server["results_url"] = "https://elsewhere.example/results"
    seen = []
    assert WS.fetch(root, card, True, CR.KEY_REL, CR.ANTHROPIC_VERSION, CR.write_log,
                    on_fail=lambda c, who, why: seen.append((who, why))) == 1
    assert seen == [("抽查批次 msgbatch_fake1", "results_url 不在 API 網域，不取")]


def test_worker_carry_file_is_capped_and_overwritten(root):
    """Card L#### D11."""
    text = "\n".join(f"問題{i}｜10:{i:02d}｜改法{i}｜程式" for i in range(30))
    rel = CR.worker_carry(root, dict(CR.DEFAULTS), {"builder-a": text, "builder-b": text})
    body = (root / rel).read_text(encoding="utf-8").splitlines()
    assert rel == "20_shared/20_work/usage/clean-review/carry/worker.md" and body[1] == CR.CARRY_HEAD
    items = [x for x in body if x.startswith("- ")]
    assert len(items) == 12 and items[0] == "- builder-a：問題0｜10:00｜改法0｜程式" and items[6].startswith("- builder-b：問題0")
    CR.worker_carry(root, dict(CR.DEFAULTS), {"builder-c": "新問題｜11:00｜改法｜無"})
    assert [x for x in (root / rel).read_text(encoding="utf-8").splitlines() if x.startswith("- ")] == [
        "- builder-c：新問題｜11:00｜改法｜無"]


def test_run_full_mode_sends_lead_then_segmented_batch(root, server, monkeypatch):
    give_key(root, monkeypatch)
    table = {CR.SETTING_KEY: dict(CFG, mode="full"), CR.MODELS_KEY + "strong": MODEL}
    monkeypatch.setattr(C, "load_setting", lambda r, k, d: table.get(k, d))
    card = lead_card(root)
    proj = make_worker(root, "builder-a", 3)
    (root / CR.SESSIONS_REL / "lead11.json").write_text(
        json.dumps({"session": "lead11", "session_id": "sid-builder-a", "role": "lead"}), encoding="utf-8")
    assert CR.run(root, card, "lead11", True, proj) == 0
    assert [(r[0], r[1]) for r in server["requests"]] == [("POST", "/v1/messages"), ("POST", "/v1/messages/batches")]
    assert server["requests"][0][2]["system"] == CR.SYSTEM_FULL + "\n" + CR.FINAL_RULE
    assert [r["custom_id"] for r in server["requests"][1][2]["requests"]] == ["builder-a__s1"]
    assert (root / CR.CARRY_REL / "lead.md").is_file()


# ---------------------------------------------------------------- monthly spend cap

def test_submit_month_cap_reached_refuses(root, server, monkeypatch, capsys):
    give_key(root, monkeypatch)
    card = lead_card(root)
    proj = make_worker(root, "builder-a", 3)
    p = WS.SL.ledger_path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"ts": datetime.now().isoformat(timespec="seconds"), "kind": "reserve", "id": "x",
                             "usd": 95}) + "\n", encoding="utf-8")
    assert do_submit(root, card, proj) == 1
    assert server["requests"] == []
    assert "超過月上限 $95" in capsys.readouterr().out
    assert not (root / WS.BATCH_REL / "lead11.json").exists()


def test_batch_reserve_settles_on_fetch(root, server, monkeypatch):
    card = submitted(root, monkeypatch, server)
    pend = json.loads((root / WS.BATCH_REL / "lead11.json").read_text(encoding="utf-8"))
    rows = WS.SL.load(WS.SL.ledger_path(root))
    assert [r["kind"] for r in rows] == ["reserve"] and rows[0]["id"] == pend["ledger_id"]
    server["results"] = [{"custom_id": "builder-a", "result": {"type": "succeeded", "message": {
        "content": [{"type": "text", "text": "x"}], "usage": {"input_tokens": 1000000, "output_tokens": 0},
        "stop_reason": "end_turn"}}}]
    assert do_fetch(root, card) == 0
    rows = WS.SL.load(WS.SL.ledger_path(root))
    assert [r["kind"] for r in rows] == ["reserve", "settle"]
    assert rows[1]["id"] == pend["ledger_id"] and rows[1]["usd"] == 2.0


def test_estimate_uses_cjk_fit():
    """F020 (L####): CJK input is costed at 1.24 tokens/char, not 1.0 (no 24% underestimate)."""
    model = {"price_in": 1.0, "price_out": 0.0}
    got = WS.estimate("", "決" * 1_000_000, 0, model)
    assert got == pytest.approx(WS.AA.cost(1_240_000, 0, 1.0, 0.0, WS.BATCH_FACTOR))
    assert got > WS.AA.cost(1_000_000, 0, 1.0, 0.0, WS.BATCH_FACTOR)
