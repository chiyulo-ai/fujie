import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import usage_stats as U  # noqa: E402


def write(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(r if isinstance(r, str) else json.dumps(r) for r in rows) + "\n", encoding="utf-8")


ROWS = [
    {"type": "user", "message": {"content": "第 1 則"}},
    {"type": "user", "isMeta": True, "message": {"content": "meta 不算"}},
    {"type": "assistant", "message": {"id": "m1", "usage": {"input_tokens": 10, "cache_creation_input_tokens": 90,
                                                          "output_tokens": 5},
                                      "content": [{"type": "tool_use", "id": "a", "name": "Read", "input": {"file_path": "x.md"}},
                                                  {"type": "tool_use", "id": "b", "name": "Read", "input": {"file_path": "x.md"}}]}},
    # same message id streamed twice: counted once
    {"type": "assistant", "message": {"id": "m1", "usage": {"input_tokens": 10, "cache_creation_input_tokens": 90,
                                                          "output_tokens": 5}, "content": []}},
    {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "a", "content": [{"type": "text", "text": "y" * 70}]},
                                             {"type": "tool_result", "tool_use_id": "b", "content": "z" * 30}]}},
    "not json",
    {"type": "user", "message": {"content": [{"type": "text", "text": "第 2 則"}]}},
    {"type": "assistant", "message": {"id": "m2", "usage": {"input_tokens": 1, "cache_read_input_tokens": 399,
                                                          "output_tokens": 7}, "stop_reason": "tool_use",
                                      "content": [{"type": "tool_use", "id": "c", "name": "PowerShell", "input": {"command": "git status"}}]}},
    # turns: end_turn counted once per message id; a turn started by a cross-session message has no typed prompt
    {"type": "assistant", "message": {"id": "m3", "stop_reason": "end_turn", "content": [{"type": "text", "text": "好"}]}},
    {"type": "assistant", "message": {"id": "m3", "stop_reason": "end_turn", "content": []}},
    {"type": "attachment", "attachment": {"type": "queued_command", "prompt": "cross-session-message from=x"}},
    {"type": "assistant", "message": {"id": "m4", "stop_reason": "end_turn", "content": [{"type": "text", "text": "收"}]}},
]


def test_summarize_fixed_values(tmp_path):
    p = tmp_path / "t.jsonl"
    write(p, ROWS)
    s = U.summarize(p)
    assert s == {"user_prompts": 2, "turns": 2, "api_calls": 2, "tool_calls": 3, "tools": [["Read", 2], ["PowerShell", 1]],
                 "ctx_start": 100, "ctx_max": 400, "ctx_sum": 500, "output_tokens": 12,
                 "top_outputs": [["Read", 70], ["Read", 30]], "repeat_reads": 1}


def test_one_line(tmp_path):
    p = tmp_path / "t.jsonl"
    write(p, ROWS)
    assert U.one_line(U.summarize(p)) == (
        "使用者輸入 2、API 2、工具 3（Read 2、PowerShell 1）；對話 100 → 400；輸出 12 token；"
        "上下文總和 500；最大輸出 Read 70 字、Read 30 字；重複讀檔 1 個")


def test_empty_transcript(tmp_path):
    p = tmp_path / "e.jsonl"
    p.write_text("", encoding="utf-8")
    s = U.summarize(p)
    assert s["api_calls"] == 0 and s["ctx_max"] == 0 and "最大輸出 無" in U.one_line(s)


def test_find_transcript(tmp_path):
    write(tmp_path / "proj" / "C--a" / "sid.jsonl", ROWS)
    assert U.find_transcript("sid", tmp_path / "proj") == tmp_path / "proj" / "C--a" / "sid.jsonl"
    assert U.find_transcript("none", tmp_path / "proj") is None
    assert U.find_transcript("", tmp_path / "proj") is None
    assert U.find_transcript("sid", tmp_path / "missing") is None


def test_main_exit_codes(tmp_path, capsys):
    p = tmp_path / "t.jsonl"
    write(p, ROWS)
    assert U.main([str(p)]) == 0
    o = capsys.readouterr().out
    assert o.startswith("[usage-stats] OK ") and '"api_calls": 2' in o
    assert U.main([str(tmp_path / "nope.jsonl")]) == 1
    assert "[usage-stats] FAIL" in capsys.readouterr().out


def test_read_only(tmp_path):
    p = tmp_path / "t.jsonl"
    write(p, ROWS)
    before = sorted((q.name, q.stat().st_mtime_ns) for q in tmp_path.iterdir())
    U.summarize(p)
    U.main([str(p)])
    assert sorted((q.name, q.stat().st_mtime_ns) for q in tmp_path.iterdir()) == before
