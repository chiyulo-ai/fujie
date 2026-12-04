"""decisions-append: card Decisions are append-only between HEAD and the index (card L####); fake git roots in tmp_path only."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("check_decisions_mod", HERE.parent / "check.py")
check = importlib.util.module_from_spec(SPEC)
sys.modules["check_decisions_mod"] = check
SPEC.loader.exec_module(check)
CFG = check.load_config()
CARDS = CFG["card"]["dirs"][0]
CARD = f"{CARDS}L0001_t.md"
HIST = f"{CARDS}history/_L0001_t.md"

D1 = "2026-11-01 10:00 使用者：先做 A"
D2 = "2026-11-02 10:00 使用者：再做 B"
D3 = "2026-11-03 10:00 使用者：改做 C"


def card(*decisions: str, log: str = "2026-11-01 09:00 建卡") -> str:
    return ("---\ntype: Card\nid: L0001\n---\n## Goal\n- g\n## State\n- Now:\n## Decisions\n"
            + "".join(d + "\n" for d in decisions) + f"## Log\n{log}\n## Result\n")


def history(*decisions: str) -> str:
    return ("---\ntype: CardHistory\ncard: L0001\n---\n# L0001 的歷史：Decisions 與 Log\n## Decisions\n"
            + "".join(d + "\n" for d in decisions) + "## Log\n")


def w(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(text.encode("utf-8"))


def git(root: Path, *a: str) -> str:
    r = subprocess.run(["git", "-C", str(root), "-c", "user.email=t@example.invalid", "-c", "user.name=t", *a],
                       capture_output=True, check=True)
    return r.stdout.decode("utf-8", "replace")


@pytest.fixture
def root(tmp_path: Path) -> Path:
    r = tmp_path / "root"
    for d in ("10_rulebook", "20_shared", "30_workspace", "90_archive"):
        (r / d).mkdir(parents=True)
    w(r, "10_rulebook/enforcement.json", json.dumps({"entries": []}))
    w(r, CARD, card(D1, D2))
    git(r, "init", "-q")
    git(r, "add", "-A")
    git(r, "commit", "-q", "-m", "init:x-y", "--no-verify")
    return r


def run(root: Path) -> "check.Result":
    return check.CHECKS["decisions-append"](check.Ctx(root, CFG))


def stage(root: Path, rel: str, text: str) -> None:
    w(root, rel, text)
    git(root, "add", rel)


def test_append_ok(root):
    stage(root, CARD, card(D1, D2, D3))
    r = run(root)
    assert r.status == "OK" and "1 張" in r.summary


def test_edit_warns(root):
    stage(root, CARD, card(D1, D2.replace("B", "B2")))
    r = run(root)
    assert r.status == "WARN" and r.details == [f"{CARD}：Decisions 少了「{D2}」"]


def test_delete_warns(root):
    stage(root, CARD, card(D2, D3))
    r = run(root)
    assert r.status == "WARN" and D1 in r.details[0]


def test_trim_moved_to_history_ok(root):
    stage(root, CARD, card(D2, log="2026-11-01 09:00 建卡\n2026-11-28 03:00 清理（card.py trim）"))
    stage(root, HIST, history(D1))
    r = run(root)
    assert r.status == "OK", r.details


def test_trim_history_already_had_line_still_warns(root):
    # D1 was in the history file at HEAD already: deleting it from the card again is not a move
    stage(root, HIST, history(D1))
    git(root, "commit", "-q", "-m", "h:x-y", "--no-verify")
    stage(root, CARD, card(D2))
    r = run(root)
    assert r.status == "WARN" and D1 in r.details[0]


def test_unstaged_edit_ignored(root):
    w(root, CARD, card(D2))  # work tree only; the index still matches HEAD
    r = run(root)
    assert r.status == "OK" and "沒有改動的卡" in r.summary


def test_new_card_ok(root):
    stage(root, f"{CARDS}L0002_n.md", card(D1))
    assert run(root).status == "OK"


def test_no_commit_skips(tmp_path):
    r = tmp_path / "root"
    (r / "20_shared").mkdir(parents=True)
    git(r, "init", "-q")
    assert run(r).status == "SKIP"


def test_not_in_precommit():
    assert "decisions-append" not in CFG["precommit_checks"]
