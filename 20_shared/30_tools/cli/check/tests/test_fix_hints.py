"""check.py FAIL lines carry a 1-line fix (改法：…); fake root in tmp_path, never the real tree."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("check_hints_mod", HERE.parent / "check.py")
check = importlib.util.module_from_spec(SPEC)
sys.modules["check_hints_mod"] = check
SPEC.loader.exec_module(check)
FM = "---\ntype: Note\ntitle: t\nstatus: draft\n---\n"


def w(root: Path, rel: str, text: str = "x") -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8", newline="\n")
    return p


@pytest.fixture
def root(tmp_path: Path) -> Path:
    r = tmp_path / "root"
    for d in ("10_rulebook", "20_shared", "30_workspace", "90_archive"):
        (r / d).mkdir(parents=True)
    w(r, "README.md", FM)
    w(r, "10_rulebook/enforcement.json", json.dumps({"entries": []}))
    return r


def test_every_check_has_one_line_hint():
    assert set(check.FIX_HINTS) == set(check.CHECKS)
    for name, hint in check.FIX_HINTS.items():
        assert hint.strip() and "\n" not in hint and check.HINT_MARK not in hint, name


def test_fail_line_carries_hint(root, capsys):
    w(root, "AGENTS.md")
    assert check.main(["--only", "root-allowlist"], root=root) == 1
    first = capsys.readouterr().out.splitlines()[0]
    assert first.startswith("[check] FAIL root-allowlist：")
    assert first.endswith("；改法：" + check.FIX_HINTS["root-allowlist"])


def test_strict_fail_carries_hint_warn_does_not(root, capsys):
    w(root, "10_rulebook/30_data/x.md", FM + "被")
    check.main(["--only", "banned-words"], root=root)
    warn = capsys.readouterr().out.splitlines()[0]
    assert warn.startswith("[check] WARN banned-words：") and "改法：" not in warn
    assert check.main(["--only", "banned-words", "--strict"], root=root) == 1
    fail = capsys.readouterr().out.splitlines()[0]
    assert fail.startswith("[check] FAIL banned-words：（strict）") and fail.count("改法：") == 1


def test_json_summary_carries_hint(root, capsys):
    w(root, "AGENTS.md")
    check.main(["--only", "root-allowlist", "--json"], root=root)
    res = json.loads(capsys.readouterr().out)["results"][0]
    assert res["status"] == "FAIL" and "改法：" in res["summary"]


def test_existing_hint_not_doubled():
    r = check.Result("root-allowlist", check.FAIL, "x；改法：已有")
    assert check.with_hint(r).summary == "x；改法：已有"
    ok = check.Result("root-allowlist", check.OK, "fine")
    assert check.with_hint(ok).summary == "fine"


def test_crash_and_refusal_lines_carry_hint(root, capsys, monkeypatch):
    def boom(ctx):
        raise RuntimeError("壞了")
    monkeypatch.setitem(check.CHECKS, "root-allowlist", boom)
    assert check.main(["--only", "root-allowlist"], root=root) == 1
    out = capsys.readouterr().out
    assert "檢查本身出錯" in out and out.count("改法：") == 1
    assert check.main(["--only", "nope"], root=root) == 1
    assert "改法：用 --list" in capsys.readouterr().out
    w(root, "10_rulebook/enforcement.json", "{bad")
    assert check.main(["--sync-registry"], root=root) == 1
    assert "改法：" + check.REGISTRY_HINT in capsys.readouterr().out
