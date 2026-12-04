"""test_full_transcript
用途：full_transcript（完整對話抽取、遮罩、分段、指標，卡 L####）的回歸測試；只用自建的假紀錄檔與假機密，不碰真紀錄、真金鑰、真網路。
用法：python -m pytest -p no:cacheprovider 20_shared/30_tools/cli/handoff/tests/test_full_transcript.py
結束碼：0 全過｜1 有失敗
"""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import clean_review as CR  # noqa: E402  (sets the component paths)
import full_transcript as FT  # noqa: E402

FAKE_SK = "sk-ant-" + "w" * 32
FAKE_MAIL = "nobody.fake@example.org"
FAKE_LOGIN = "fakelogin"
THINK_A = "INNER-REASONING-ALPHA should never leave"
THINK_B = "INNER-REASONING-BRAVO in a text field"
THINK_DATA = "UkVEQUNURUQtVEhJTktJTkctREFUQQ"
MYSTERY = "UNKNOWN-BLOCK-TYPE-TEXT"
SIDE = "SIDECHAIN-ONLY-TEXT"
META = "META-ROW-ONLY-TEXT"
BLOB = "REQUEST-BLOB-COPY-TEXT"
COMPANY = "COMPANY-FOLDER-CONTENT"
IDENTITY = "IDENTITY-FOLDER-CONTENT"
IP4, IP6 = "192.168.7.23", "fe80:0:0:0:1:2:3:4"


def asst(i, blocks, ctx=1000, **flags):
    return dict({"type": "assistant", "timestamp": f"2026-11-24T01:{i:02d}:00Z",
                 "message": {"id": f"m{i}", "usage": {"input_tokens": ctx, "output_tokens": 50}, "content": blocks}}, **flags)


def result(i, tid, content, err=False, **flags):
    b = {"type": "tool_result", "tool_use_id": tid, "content": content}
    if err:
        b["is_error"] = True
    return dict({"type": "user", "timestamp": f"2026-11-24T01:{i:02d}:30Z", "message": {"content": [b]}}, **flags)


def rows():
    return [
        {"type": "user", "timestamp": "2026-11-24T01:00:00Z", "message": {"content": f"first request from {FAKE_MAIL}"}},
        asst(1, [{"type": "thinking", "thinking": THINK_A, "signature": "sig"},
                 {"type": "thinking", "text": THINK_B},
                 {"type": "redacted_thinking", "data": THINK_DATA},
                 {"type": "mystery", "text": MYSTERY},
                 {"type": "text", "text": "visible reply one"},
                 {"type": "tool_use", "id": "t1", "name": "Bash",
                  "input": {"command": f"ssh deploy@buildbox ping {IP4} --token {FAKE_SK}"}}], ctx=2000),
        result(1, "t1", f"64 bytes from {IP4} via {IP6} for {FAKE_LOGIN} key {FAKE_SK} mail {FAKE_MAIL}"),
        asst(2, [{"type": "tool_use", "id": "t2", "name": "Read",
                  "input": {"file_path": "C:\\root\\30_workspace\\10_company\\plan.md"}}], ctx=3000),
        result(2, "t2", COMPANY),
        asst(3, [{"type": "tool_use", "id": "t3", "name": "Grep", "input": {"pattern": "note"}}], ctx=4000),
        result(3, "t3", f"20_shared\\40_identity\\note.md:1: {IDENTITY}"),
        asst(4, [{"type": "tool_use", "id": "t4", "name": "Bash", "input": {"command": "false"}}], ctx=5000),
        result(4, "t4", [{"type": "text", "text": "exit 1"}, {"type": "image", "source": {"data": "AAAA"}}], err=True),
        asst(5, [{"type": "tool_use", "id": "t5", "name": "Bash", "input": {"command": "false"}}], ctx=6000),
        result(5, "t5", "exit 1", err=True),
        asst(6, [{"type": "text", "text": SIDE}], isSidechain=True),
        {"type": "user", "isMeta": True, "message": {"content": META}},
        {"type": "api-request-blob", "message": {"content": [{"type": "thinking", "thinking": BLOB},
                                                             {"type": "text", "text": BLOB}]}},
        asst(7, [{"type": "text", "text": "upstream refused"}], ctx=0, isApiErrorMessage=True),
        {"type": "user", "timestamp": "2026-11-24T01:08:00Z",
         "message": {"content": [{"type": "text", "text": "second request"}, {"type": "image", "source": {"data": "BBBB"}}]}},
        asst(9, [{"type": "text", "text": "visible reply two"}], ctx=7000),
    ]


def write_rows(path: Path, rs=None) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(r) for r in (rows() if rs is None else rs)) + "\nnot json\n", encoding="utf-8")
    return path


@pytest.fixture(autouse=True)
def fake_login(monkeypatch):
    monkeypatch.setattr(FT.getpass, "getuser", lambda: FAKE_LOGIN)


@pytest.fixture()
def tp(tmp_path):
    return write_rows(tmp_path / "t.jsonl")


HIDDEN = (THINK_A, THINK_B, THINK_DATA, MYSTERY, SIDE, META, BLOB)


# ---------------------------------------------------------------- fixed values (te-06)

def test_fixed_values():
    assert FT.KEEP_BLOCKS == ("text", "tool_use", "tool_result") and FT.KEEP_ROWS == ("user", "assistant")
    assert FT.DEFAULTS == {"seg_chars": 80000, "user_chars": 6000, "reply_chars": 6000, "arg_chars": 500,
                           "result_head": 400, "result_tail": 200}
    assert FT.DENY_SOURCES == ("30_workspace/10_company", "20_shared/40_identity")
    assert FT.ACCOUNT_MIN == 4


# ---------------------------------------------------------------- D3: thinking blocks

def test_thinking_blocks_never_extracted(tp):
    """Card L#### D3: blocks outside the whitelist are dropped by type, whatever field holds their text."""
    events, dropped = FT.extract(tp)
    segs, info = FT.build(tp)
    everything = json.dumps(events, ensure_ascii=False) + "\n".join(segs) + json.dumps(info, ensure_ascii=False)
    everything += json.dumps(FT.metrics(tp, CR.US.summarize(tp)))
    for s in HIDDEN:
        assert s not in everything
    assert "thinking" not in everything
    assert dropped == 5 and info["dropped_blocks"] == 5  # 2 thinking, redacted_thinking, mystery, 1 image
    assert "visible reply one" in segs[0] and "visible reply two" in segs[0] and "second request" in segs[0]


def test_only_listed_rows_are_read(tp):
    kinds = [e["kind"] for e in FT.extract(tp)[0]]
    assert kinds == ["user", "reply", "call", "result", "call", "result", "call", "result", "call", "result",
                     "call", "result", "api_error", "user", "reply"]


# ---------------------------------------------------------------- D4, D10: masking

def test_fake_key_and_email_not_in_output(tp):
    """Card L#### D4: the fake key sits in a tool argument and in a tool result; neither copy survives."""
    segs, info = FT.build(tp, None, (FAKE_MAIL,))
    out = "\n".join(segs)
    assert FAKE_SK not in out and FAKE_MAIL not in out and "nobody.fake" not in out
    assert "<機密>" in out and info["redacted"]["anthropic_key"] == 2


def test_key_cut_in_half_is_not_sent(tp):
    """Mask first, cut second: a small cut size must not leave the front part of a key."""
    out = "\n".join(FT.build(tp, {"arg_chars": 40, "result_head": 30, "result_tail": 30})[0])
    assert "sk-ant-" not in out and "wwww" not in out


def test_ip_account_email_masked_in_tool_output(tp):
    """Card L#### D10."""
    segs, info = FT.build(tp)
    out = "\n".join(segs)
    for s in (IP4, IP6, "deploy@buildbox", "deploy", FAKE_LOGIN, FAKE_MAIL):
        assert s not in out
    assert "<IP>" in out and "<帳號>" in out and "<email>" in out
    assert info["redacted"]["ip"] == 3 and info["redacted"]["account"] == 1


def test_mask_leaves_ordinary_numbers():
    text, counts = FT.mask("version 10.0.26300 at 02:13:55, 3 files", ())
    assert text == "version 10.0.26300 at 02:13:55, 3 files" and counts == {}


def test_restricted_sources_are_withheld(tp):
    """Card L#### D10: a call naming a restricted folder, or a result mentioning one, is not sent at all."""
    segs, info = FT.build(tp)
    out = "\n".join(segs)
    assert COMPANY not in out and IDENTITY not in out
    assert "10_company" not in out and "40_identity" not in out and "plan.md" not in out and "note.md" not in out
    assert out.count(FT.WITHHELD) == 3 and info["withheld"] == 3  # Read call, its result, the Grep result


@pytest.mark.parametrize("s,expected", [
    ("C:\\\\r\\\\30_workspace\\\\10_company\\\\a.md", True), ("x/20_shared/40_identity/k", True),
    ("X\\30_WORKSPACE\\10_Company\\a", True), ("30_workspace/20_personal/a.md", False),
    # review of card L####: no trailing slash, relative after a change of directory, bare name
    ("Get-ChildItem 30_workspace\\10_company", True), ("ls 20_shared/40_identity", True),
    ("10_company", True), ("cd 30_workspace; ls 10_company", True), ("Get-Content .\\40_identity\\k.txt", True),
    ({"command": "ls\n10_company"}, True), ({"a": ["x", {"b": "40_identity"}]}, True),
    ("110_company_x", False), ("my10_company", False), ("140_identity", False), (None, False), ({"n": 3}, False)])
def test_restricted(s, expected):
    assert FT.restricted(s) is expected


def test_restricted_listing_and_relative_calls_are_withheld(tmp_path):
    """Review of card L#### D10: a folder listing, a relative path, and a row whose cwd is the folder."""
    cwd = {"cwd": "C:\\root\\30_workspace\\10_company\\sub"}
    rs = [asst(1, [{"type": "tool_use", "id": "a", "name": "PowerShell",
                    "input": {"command": "Get-ChildItem 30_workspace\\10_company"}}]),
          result(1, "a", "LISTING-ONE"),
          asst(2, [{"type": "tool_use", "id": "b", "name": "Bash", "input": {"command": "cd 20_shared\nls 40_identity"}}]),
          result(2, "b", "LISTING-TWO"),
          asst(3, [{"type": "tool_use", "id": "c", "name": "Bash", "input": {"command": "cat plan.md"}}], **cwd),
          result(3, "c", "RELATIVE-THREE", **cwd),
          asst(4, [{"type": "tool_use", "id": "d", "name": "Bash", "input": {"command": "echo fine"}}]),
          result(4, "d", "PLAIN-FOUR")]
    segs, info = FT.build(write_rows(tmp_path / "r.jsonl", rs))
    out = "\n".join(segs)
    for s in ("LISTING-ONE", "LISTING-TWO", "RELATIVE-THREE", "10_company", "40_identity", "plan.md"):
        assert s not in out
    assert "PLAIN-FOUR" in out and "echo fine" in out and info["withheld"] == 6


# ---------------------------------------------------------------- cut and split

def test_clip_keeps_head_and_tail():
    assert FT.clip("abcdef", 6) == "abcdef"
    assert FT.clip("a" * 10 + "b" * 10, 3, 2) == "aaa…（省略 15 字）…bb"


def test_long_result_is_cut(tmp_path):
    p = write_rows(tmp_path / "long.jsonl", [asst(1, [{"type": "tool_use", "id": "t", "name": "Bash", "input": {}}]),
                                              result(1, "t", "H" * 500 + "M" * 3000 + "T" * 300)])
    out = FT.build(p)[0][0]
    assert "結果（3,800 字）" in out and "省略 3,200 字" in out and "H" * 400 in out and "T" * 200 in out and "M" not in out


def test_split_packs_whole_events():
    segs = FT.split(["a" * 400, "b" * 400, "c" * 400, "d" * 2500], 1000)
    assert [len(s) for s in segs] == [801, 400, 1000, 1000, 500]
    assert all(len(s) <= 1000 for s in segs) and "".join(segs).replace("\n", "") == "a" * 400 + "b" * 400 + "c" * 400 + "d" * 2500


def test_build_segments_and_chars(tmp_path):
    rs = [asst(i % 60, [{"type": "text", "text": f"reply {i} " + "x" * 300}]) for i in range(20)]
    segs, info = FT.build(write_rows(tmp_path / "many.jsonl", rs), {"seg_chars": 1000})
    assert info["segments"] == len(segs) > 1 and info["events"] == 20
    assert info["chars"] == sum(len(s) for s in segs) and all(len(s) <= 1000 for s in segs)


def test_weight_counts_user_and_failures(tp):
    seg = FT.build(tp)[0][0]
    assert FT.weight(seg) == 3 * 2 + 2 * 2 + 2 * 1  # 2 user messages, 2 failed results, 1 API error
    assert FT.weight("nothing here") == 0


# ---------------------------------------------------------------- D12: metrics

def test_metrics_numbers(tp):
    stats = {"user_prompts": 2, "turns": 4, "api_calls": 7, "ctx_start": 2000, "ctx_sum": 27000}
    assert FT.metrics(tp, stats) == {"api_calls": 7, "ctx_start": 2000, "ctx_end": 7000, "ctx_per_prompt": 13500,
                                     "calls_per_prompt": 2.5, "ctx_per_turn": 6750, "calls_per_turn": 1.2,
                                     "tool_fail_pct": 40.0, "repeat_calls": 1, "api_errors": 1}


def test_metrics_per_turn_without_turns_divides_by_one(tp):
    m = FT.metrics(tp, {"user_prompts": 2, "ctx_sum": 27000})  # stats from before usage_stats had turns
    assert m["ctx_per_turn"] == 27000 and m["calls_per_turn"] == 5.0


def test_build_is_read_only(tp):
    before = (tp.read_bytes(), tp.stat().st_mtime_ns, sorted(x.name for x in tp.parent.iterdir()))
    FT.build(tp)
    FT.metrics(tp, {})
    assert before == (tp.read_bytes(), tp.stat().st_mtime_ns, sorted(x.name for x in tp.parent.iterdir()))
