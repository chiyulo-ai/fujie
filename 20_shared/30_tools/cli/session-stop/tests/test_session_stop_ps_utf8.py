"""pwsh process JSON in cp950 (CJK trail byte 0x5C) crashed card.py accept; now UTF-8 forced, bad output -> WARN + []."""
import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import session_stop as S  # noqa: E402

ROWS = [{"ProcessId": 100, "ParentProcessId": 1, "Name": "claude.exe", "CommandLine": "claude --name w 許功蓋 x"}]


def test_cp950_output_no_crash(capsys):
    raw = json.dumps(ROWS, ensure_ascii=False).encode("cp950")
    assert b"\xb3\\" in raw  # 許 = b3 5c: the byte that broke JSON
    assert S.parse_ps_json(raw) == []
    assert "WARN" in capsys.readouterr().out


def test_utf8_output_parsed():
    raw = json.dumps(ROWS, ensure_ascii=False).encode("utf-8")
    assert S.parse_ps_json(raw) == [{"pid": 100, "ppid": 1, "name": "claude.exe", "cmd": "claude --name w 許功蓋 x"}]
    assert S.parse_ps_json(json.dumps(ROWS[0]).encode("utf-8"))[0]["pid"] == 100
    assert S.parse_ps_json(b"") == []


@pytest.mark.parametrize("raw", [b"{", b"[1, 2]", b'[{"Name": "x"}]', b"\xff\xfe"])
def test_garbage_output_warns(raw, capsys):
    assert S.parse_ps_json(raw) == []
    assert "WARN" in capsys.readouterr().out


@pytest.mark.skipif(os.name != "nt", reason="pwsh path only on Windows")
def test_list_processes_forces_utf8(monkeypatch):
    seen = {}

    class R:
        stdout = json.dumps(ROWS, ensure_ascii=False).encode("utf-8")

    def fake_run(cmd, **kw):
        seen["cmd"] = cmd
        return R()

    monkeypatch.setattr(S.shutil, "which", lambda n: "pwsh")
    monkeypatch.setattr(S.subprocess, "run", fake_run)
    assert S.list_processes()[0]["cmd"].endswith("許功蓋 x")
    assert "[Console]::OutputEncoding = [Text.Encoding]::UTF8" in seen["cmd"][-1]
