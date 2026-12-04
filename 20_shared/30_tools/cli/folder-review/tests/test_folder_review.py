"""test_folder_review
用途：folder_review 的回歸測試；自建假夾、假金鑰、127.0.0.1 假 API，不碰真金鑰、真夾、真網路。
用法：python -m pytest -p no:cacheprovider 20_shared/30_tools/cli/folder-review/tests
結束碼：0 全過｜1 有失敗
"""
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import folder_review as FR  # noqa: E402

FAKE_KEY = "fake-test-key-not-real-0074"
FAKE_SK = "sk-ant-" + "w" * 32
FAKE_MAIL = "nobody.fake@example.org"
MANIFEST = {"suffixes": [".md", ".json", ".py"], "max_file_chars": 5000, "groups": [
    {"name": "rules", "label": "規章", "globs": ["10_rulebook/**/*"]},
    {"name": "cards", "label": "卡", "globs": ["20_shared/20_work/cards/L*.md"], "id_min": 41},
    {"name": "everything", "label": "全部", "globs": ["**/*"]}]}
PROMPT = """# t
## system
系統 {max_items} 條
## user
請審
## angle:a
角度甲
## angle:b
角度乙
"""
MODELS = {"entries": [{"id": "claude-code.models.strong",
                       "value": {"model_id": "fake-model", "price_in": 4, "price_out": 20}}]}


@pytest.fixture()
def root(tmp_path, monkeypatch):
    r = tmp_path / "root"
    monkeypatch.setattr(FR.SL, "month_cap", lambda root: 95.0)  # card L####; the ledger itself lands in tmp root
    w = lambda rel, s: ((r / rel).parent.mkdir(parents=True, exist_ok=True), (r / rel).write_text(s, encoding="utf-8"))  # noqa: E731
    w("10_rulebook/a.md", f"規章一 {FAKE_SK} 聯絡 {FAKE_MAIL} 路徑 C:\\Users\\someone\\x.md\n")
    w("10_rulebook/50_settings/agents/claude-code/models.json", json.dumps(MODELS))
    w("20_shared/20_work/cards/L0040_old.md", "舊卡\n")
    w("20_shared/20_work/cards/L0041_new.md", "新卡\n")
    w("20_shared/40_identity/cred.md", "SECRET-IDENTITY-CONTENT\n")
    w("20_shared/40_identity/10_使用者/40_API金鑰/anthropic-key.txt", FAKE_KEY + "\n")
    w("20_shared/20_work/usage/quota.json", '{"x": "USAGE-CONTENT"}')
    w("20_shared/20_work/records/s.md", "RECORD-CONTENT\n")
    w("30_workspace/10_company/c.md", "COMPANY-CONTENT\n")
    w("90_archive/old.md", "ARCHIVE-CONTENT\n")
    w("20_shared/90_trash/t.md", "TRASH-CONTENT\n")
    w("x/.env", "ENV-CONTENT=1\n")
    w("x/.env.local.md", "ENVLOCAL-CONTENT\n")
    w("x/prod.secrets", "SECRETS-CONTENT\n")
    w("x/t.jsonl", "JSONL-CONTENT\n")
    w("x/big.md", "y" * 6000)
    (r / "x" / "bin.md").write_bytes(b"\xff\xfe\x00bad")
    (tmp_path / "m.json").write_text(json.dumps(MANIFEST), encoding="utf-8")
    (tmp_path / "p.md").write_text(PROMPT, encoding="utf-8")
    monkeypatch.setattr(FR, "MANIFEST", tmp_path / "m.json")
    monkeypatch.setattr(FR, "PROMPT", tmp_path / "p.md")
    monkeypatch.setattr(FR, "API_BASE", "http://127.0.0.1:9/never")
    monkeypatch.setattr(FR, "LOG_DIR", tmp_path / "logs")
    monkeypatch.setattr(FR, "git_strings", lambda root: ())
    return r


def run(root, *extra):
    return FR.main(["--root", str(root), "--out", str(root.parent / "out"), *extra])


@pytest.fixture()
def server(monkeypatch):
    st = {"req": [], "status": 200, "batch_status": "ended"}

    class H(BaseHTTPRequestHandler):
        def _send(self, code, data: bytes):
            self.send_response(code)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            st["req"].append(("POST", self.path, body, {k.lower(): v for k, v in self.headers.items()}))
            if st["status"] != 200:
                return self._send(st["status"], json.dumps({"error": "boom " + FAKE_KEY}).encode())
            if self.path.endswith("/messages/batches"):
                return self._send(200, json.dumps({"id": "batch_fake1", "processing_status": "in_progress"}).encode())
            return self._send(200, json.dumps({"content": [{"type": "text", "text": "位置｜問題｜原文｜改法"}],
                                               "usage": {"input_tokens": 1000, "output_tokens": 100}}).encode())

        def do_GET(self):
            st["req"].append(("GET", self.path, None, {k.lower(): v for k, v in self.headers.items()}))
            port = self.server.server_address[1]
            if self.path.endswith("/results"):
                lines = [{"custom_id": "a", "result": {"type": "succeeded", "message": {
                    "content": [{"type": "text", "text": "甲的結果"}], "stop_reason": "end_turn",
                    "usage": {"input_tokens": 1000000, "output_tokens": 0}}}},
                    {"custom_id": "b", "result": {"type": "errored", "error": {"type": "x"}}}]
                return self._send(200, "\n".join(json.dumps(x) for x in lines).encode())
            return self._send(200, json.dumps({"id": "batch_fake1", "processing_status": st["batch_status"],
                                               "request_counts": {"processing": 1},
                                               "results_url": f"http://127.0.0.1:{port}/v1/messages/batches/batch_fake1/results"
                                               if st["batch_status"] == "ended" else None}).encode())

        def log_message(self, *a):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setattr(FR, "API_BASE", f"http://127.0.0.1:{srv.server_address[1]}/v1")
    yield st
    srv.shutdown()
    srv.server_close()


# ---------------------------------------------------------------- fixed values

def test_fixed_values():
    assert FR.HARD_MAX_USD == 5.0 and FR.BATCH_FACTOR == 0.5 and FR.CONTEXT_MAX == 1_000_000
    assert FR.CJK_TOK == 1.0 and FR.OTHER_TOK == 0.5 and FR.SAFETY_FACTOR == 1.3
    assert FR.DEFAULT_INPUT_TOKENS == 500_000 and FR.DEFAULT_MAX_TOKENS == 16_000 and FR.DEFAULT_MAX_ITEMS == 40


def test_real_constants():
    src = Path(FR.__file__).read_text(encoding="utf-8")
    assert 'KEY_REL = "20_shared/40_identity/10_使用者/40_API金鑰/anthropic-key.txt"' in src
    assert 'API_BASE = "https://api.anthropic.com/v1"' in src
    assert 'ANTHROPIC_VERSION = "2026-10-21"' in src


def test_real_manifest_and_prompt_parse():
    m = json.loads((Path(FR.__file__).parent / "manifest.json").read_text(encoding="utf-8"))
    assert [g["name"] for g in m["groups"]][:2] == ["rulebook", "root"]
    s, u, angles = FR.load_prompt(Path(FR.__file__).parent / "prompt.md", 40)
    assert "40 條" in s and "位置｜問題｜依據的原文｜改法" in s
    assert set(angles) == {"conflict", "gap", "waste"} and u


@pytest.mark.parametrize("rel,bad", [
    ("20_shared/40_identity/a.md", True), ("a/40_identity/b.md", True), ("20_shared/20_work/usage/x.json", True),
    ("20_shared/20_work/records/x.md", True), ("30_workspace/20_personal/a.md", True), ("90_archive/a.md", True),
    ("20_shared/90_trash/a.md", True), ("x/.env", True), ("x/.env.prod", True), ("x/a.secrets", True),
    ("x/.secrets.json", True), ("x/.credentials.json", True), ("x/.claude.json", True), ("x/s.jsonl", True),
    ("x/key.txt", True), ("x/node_modules/a.js", True), (".git/config", True),
    ("10_rulebook/a.md", False), ("20_shared/20_work/cards/L0041_x.md", False), (".claude/settings.json", False)])
def test_forbidden(rel, bad):
    assert FR.forbidden(rel) is bad


def test_est_tokens():
    assert FR.est_tokens("規章") == 2 and FR.est_tokens("abcd") == 2 and FR.est_tokens("") == 0


# ---------------------------------------------------------------- dry run

def test_dry_run_excludes_masks_and_sends_nothing(root, server, capsys):
    assert run(root) == 0
    o = capsys.readouterr().out
    assert "乾跑" in o and "估計上限" in o and server["req"] == []
    pack = (root.parent / "out" / "pack.md").read_text(encoding="utf-8")
    for s in ("SECRET-IDENTITY", FAKE_KEY, "USAGE-CONTENT", "RECORD-CONTENT", "COMPANY-CONTENT", "ARCHIVE-CONTENT",
              "TRASH-CONTENT", "ENV-CONTENT", "ENVLOCAL-CONTENT", "SECRETS-CONTENT", "JSONL-CONTENT"):
        assert s not in pack, s
    assert FAKE_SK not in pack and FAKE_MAIL not in pack and "someone" not in pack
    assert "<機密>" in pack and "<email>" in pack and "<路徑>" in pack
    assert "新卡" in pack
    plan = json.loads((root.parent / "out" / "plan.json").read_text(encoding="utf-8"))
    cards = next(g for g in plan["groups"] if g["name"] == "cards")
    assert cards["files"] == ["20_shared/20_work/cards/L0041_new.md"]
    every = next(g for g in plan["groups"] if g["name"] == "everything")
    assert any("big.md" in s for s in every["skipped"]) and any("bin.md" in s for s in every["skipped"])
    assert plan["mode"] == "batch" and plan["angles"] == ["a", "b"] and "batch_id" not in plan
    assert not (root.parent / "logs").exists()


def test_groups_filter(root, capsys):
    assert run(root, "--groups", "cards") == 0
    plan = json.loads((root.parent / "out" / "plan.json").read_text(encoding="utf-8"))
    assert [g["name"] for g in plan["groups"]] == ["cards"]


def test_git_strings_masked(root, monkeypatch):
    monkeypatch.setattr(FR, "git_strings", lambda r: ("Some Person",))
    (root / "10_rulebook" / "n.md").write_text("作者 Some Person\n", encoding="utf-8")
    assert run(root) == 0
    assert "Some Person" not in (root.parent / "out" / "pack.md").read_text(encoding="utf-8")


def test_estimate_batch_half_of_sync(root, capsys):
    run(root)
    b = json.loads((root.parent / "out" / "plan.json").read_text(encoding="utf-8"))["est_usd"]
    run(root, "--mode", "sync")
    s = json.loads((root.parent / "out" / "plan.json").read_text(encoding="utf-8"))["est_usd"]
    assert b == pytest.approx(s / 2, rel=1e-3)


# ---------------------------------------------------------------- refusals

def test_apply_needs_max_usd(root, server, capsys):
    assert run(root, "--apply") == 1
    assert "--max-usd" in capsys.readouterr().out and server["req"] == []


def test_over_cap_refuses(root, server, capsys):
    assert run(root, "--apply", "--max-usd", "0.0001") == 1
    assert "超過上限" in capsys.readouterr().out and server["req"] == []


def test_safety_factor_applied_before_cap(root, server, capsys):
    run(root)
    plan = json.loads((root.parent / "out" / "plan.json").read_text(encoding="utf-8"))
    assert plan["safe_usd"] == pytest.approx(plan["est_usd"] * 1.3, rel=1e-3)
    between = (plan["est_usd"] + plan["safe_usd"]) / 2  # raw estimate fits, padded one does not
    capsys.readouterr()
    assert run(root, "--apply", "--max-usd", f"{between:.6f}") == 1
    assert "超過上限" in capsys.readouterr().out and server["req"] == []


def test_hard_cap_wins_over_arg(root, server, monkeypatch, capsys):
    monkeypatch.setattr(FR, "HARD_MAX_USD", 0.0001)
    assert run(root, "--apply", "--max-usd", "100") == 1
    assert "STOP" in capsys.readouterr().out and server["req"] == []


def test_over_input_limit_refuses_and_gives_two_cuts(root, server, capsys):
    assert run(root, "--apply", "--max-usd", "5", "--max-input-tokens", "50") == 1
    o = capsys.readouterr().out
    assert "切法 A" in o and "切法 B" in o and "輸入超過上限" in o and server["req"] == []


def test_missing_key_refuses(root, server, monkeypatch, capsys):
    monkeypatch.setattr(FR, "KEY_REL", "no/such/key.txt")
    assert run(root, "--apply", "--max-usd", "5") == 1
    assert "金鑰檔不在" in capsys.readouterr().out and server["req"] == []


def test_missing_model_refuses(root, server, capsys):
    assert run(root, "--tier", "nope", "--apply", "--max-usd", "5") == 1
    assert server["req"] == []


def test_unknown_angle_refuses(root, capsys):
    assert run(root, "--angles", "zzz") == 1


# ---------------------------------------------------------------- send and fetch

def test_apply_batch_submits_once(root, server, capsys):
    assert run(root, "--apply", "--max-usd", "5") == 0
    assert len(server["req"]) == 1
    method, path, body, h = server["req"][0]
    assert method == "POST" and path == "/v1/messages/batches"
    assert h["x-api-key"] == FAKE_KEY and h["anthropic-version"] == "2026-10-21" and "authorization" not in h
    assert [r["custom_id"] for r in body["requests"]] == ["a", "b"]
    p = body["requests"][0]["params"]
    assert set(p) == {"model", "max_tokens", "system", "messages", "output_config"}
    assert p["model"] == "fake-model" and p["system"].startswith("系統 40 條")
    content = p["messages"][0]["content"]
    assert "角度甲" in content and "請審" in content and FAKE_SK not in content and FAKE_KEY not in content
    plan = json.loads((root.parent / "out" / "plan.json").read_text(encoding="utf-8"))
    assert plan["batch_id"] == "batch_fake1"
    o = capsys.readouterr().out
    assert FAKE_KEY not in o
    log = next((root.parent / "logs").glob("*.log")).read_text(encoding="utf-8")
    assert "submit" in log and FAKE_KEY not in log


def test_apply_sync_writes_results(root, server, capsys):
    assert run(root, "--mode", "sync", "--apply", "--max-usd", "5") == 0
    assert [r[1] for r in server["req"]] == ["/v1/messages", "/v1/messages"]
    assert "位置｜問題" in (root.parent / "out" / "result_a.md").read_text(encoding="utf-8")


def test_api_failure_no_key_leak(root, server, capsys):
    server["status"] = 500
    assert run(root, "--apply", "--max-usd", "5") == 2
    o = capsys.readouterr().out
    assert "API 失敗" in o and FAKE_KEY not in o and len(server["req"]) == 1


def test_fetch_in_progress_then_ended(root, server, capsys):
    assert run(root, "--apply", "--max-usd", "5") == 0
    out = root.parent / "out"
    server["batch_status"] = "in_progress"
    assert FR.main(["--root", str(root), "--fetch", str(out)]) == 0
    assert "稍後再取" in capsys.readouterr().out and not (out / "result_a.md").exists()
    server["batch_status"] = "ended"
    assert FR.main(["--root", str(root), "--fetch", str(out)]) == 0
    o = capsys.readouterr().out
    assert "取回 1 份" in o and "$2.0000" in o and "errored" in o
    assert "甲的結果" in (out / "result_a.md").read_text(encoding="utf-8")
    assert all(m != "POST" or p.endswith("/batches") for m, p, *_ in server["req"])


def test_fetch_without_batch_id(root, capsys):
    assert run(root) == 0
    assert FR.main(["--root", str(root), "--fetch", str(root.parent / "out")]) == 1


# ---------------------------------------------------------------- card L####: monthly spend cap

def test_month_cap_reached_refuses_without_request(root, server, capsys):
    from datetime import datetime
    p = FR.SL.ledger_path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"ts": datetime.now().isoformat(timespec="seconds"), "kind": "reserve", "id": "x",
                             "usd": 95}) + "\n", encoding="utf-8")
    assert run(root, "--mode", "sync", "--apply", "--max-usd", "5") == 1
    assert server["req"] == []
    assert "超過月上限 $95" in capsys.readouterr().out


def test_sync_reserves_then_settles(root, server):
    assert run(root, "--mode", "sync", "--apply", "--max-usd", "5") == 0
    r, s = FR.SL.load(FR.SL.ledger_path(root))
    assert (r["kind"], r["tool"], s["kind"], s["id"]) == ("reserve", "folder-review", "settle", r["id"])


def test_batch_settles_once_on_fetch(root, server, capsys):
    assert run(root, "--apply", "--max-usd", "5") == 0
    out = root.parent / "out"
    rid = json.loads((out / "plan.json").read_text(encoding="utf-8"))["ledger_id"]
    server["batch_status"] = "ended"
    assert FR.main(["--root", str(root), "--fetch", str(out)]) == 0
    assert FR.main(["--root", str(root), "--fetch", str(out)]) == 0
    rows = FR.SL.load(FR.SL.ledger_path(root))
    assert [(r["kind"], r["id"]) for r in rows] == [("reserve", rid), ("settle", rid)]
    assert rows[1]["usd"] == 2.0
