"""test_transcript_digest
用途：transcript_digest 零件的回歸測試；只用測試自建的假紀錄檔。
用法：python -m pytest -p no:cacheprovider 20_shared/30_tools/components/transcript-digest/tests
結束碼：0 全過｜1 有失敗
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import transcript_digest as TD  # noqa: E402

FAKE_SK = "sk-ant-" + "x" * 30
FAKE_GH = "ghp_" + "A1" * 15


def _asst(mid, ts, ctx, out, content):
    return {"type": "assistant", "timestamp": ts,
            "message": {"id": mid, "usage": {"input_tokens": ctx, "cache_read_input_tokens": 0,
                                             "cache_creation_input_tokens": 0, "output_tokens": out},
                        "content": content}}


def _result(tid, text):
    return {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": tid, "content": text}]}}


def make_transcript(path: Path, n_calls: int = 3, secret: str = "") -> Path:
    rows = []
    for i in range(n_calls):
        tid = f"t{i}"
        rows.append(_asst(f"m{i}", f"2026-11-24T01:{i % 60:02d}:00Z", 10000 * (i + 1), 100 + i,
                          [{"type": "text", "text": f"step {i} {secret}"},
                           {"type": "tool_use", "id": tid, "name": "Read",
                            "input": {"file_path": f"C:\\fake\\dir\\file{i % 2}.md"}}]))
        rows.append(_result(tid, "y" * (100 * (i + 1))))
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("not json\n")
        for r in rows:
            f.write(json.dumps(r) + "\n")
    return path


def test_redact_secrets_email_paths():
    text = f"key {FAKE_SK} gh {FAKE_GH} mail a.b@example.com path C:\\Users\\someone\\x.txt home /home/u/a/b"
    out, counts = TD.redact(text)
    assert FAKE_SK not in out and FAKE_GH not in out
    assert "a.b@example.com" not in out and "<email>" in out
    assert "someone" not in out and "x.txt" in out
    assert "/home/u" not in out
    assert counts["anthropic_key"] == 1 and counts["github_token"] == 1 and counts["email"] == 1
    assert counts["path"] == 2


def test_redact_assignment_bearer_and_extra():
    out, counts = TD.redact("password=hunter22xx Authorization: Bearer abcdefghijklmnop1234 name Alice", extra=("Alice",))
    assert "hunter22xx" not in out
    assert "abcdefghijklmnop1234" not in out
    assert "Alice" not in out and "<遮>" in out
    assert counts["extra"] == 1


def test_redact_keeps_plain_text():
    text = "Read file0.md 10k 100 ok"
    assert TD.redact(text) == (text, {})


def test_fit_rows_under_budget_unchanged():
    rows = ["a" * 10] * 5
    assert TD.fit_rows(rows, 1000) == rows


def test_fit_rows_cuts_middle_within_budget():
    rows = [f"{i:03d}" + "x" * 20 for i in range(100)]
    kept = TD.fit_rows(rows, 300)
    assert sum(len(r) + 1 for r in kept) <= 300
    assert kept[0] == rows[0] and kept[-1] == rows[-1]
    assert any(r.startswith("…（中間省略") for r in kept)


def test_scan_counts(tmp_path):
    p = make_transcript(tmp_path / "t.jsonl", n_calls=3)
    s = TD.scan(p, top=2)
    assert len(s["timeline"]) == 3
    assert s["timeline"][0].split("\t")[1] == "10k"
    assert len(s["top_calls"]) == 2
    assert "300 字" in s["top_calls"][0]
    assert s["repeat_reads"] == ["2\tfile0.md"]


def test_build_cap_and_redaction(tmp_path):
    p = make_transcript(tmp_path / "t.jsonl", n_calls=200, secret=FAKE_SK)
    text, info = TD.build(p, 3000, {"api_calls": 200, "who": "x@example.com"})
    assert len(text) <= 3000 and info["chars"] == len(text)
    assert info["timeline_rows"] == 200 and 0 < info["timeline_kept"] < 200
    assert FAKE_SK not in text and "x@example.com" not in text
    assert info["redacted"]["anthropic_key"] > 0
    assert "## 統計（JSON）" in text and "## 時間線" in text


def test_build_small_keeps_all(tmp_path):
    p = make_transcript(tmp_path / "t.jsonl", n_calls=3)
    text, info = TD.build(p, 50000, {})
    assert info["timeline_kept"] == 3
    assert "中間省略" not in text


def test_main_missing_file(tmp_path, capsys):
    assert TD.main([str(tmp_path / "none.jsonl")]) == 1
    assert "FAIL" in capsys.readouterr().out
