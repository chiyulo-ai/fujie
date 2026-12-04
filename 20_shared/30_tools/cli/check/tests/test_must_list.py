"""must-list tests (card L####): fake root in tmp_path; never touch the real tree."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("check_mod_must", HERE.parent / "check.py")
check = importlib.util.module_from_spec(SPEC)
sys.modules["check_mod_must"] = check
SPEC.loader.exec_module(check)
CFG = check.load_config()
C = "20_shared/20_work/cards/"

LEAD = """---
type: Card
id: L0001
title: lead
kind: lead
status: doing
drive: auto
owner: lead1
previous:
tier: strong/high
rules: []
rules_ref: []
created: 2026-11-22
---
## Goal
## Done when
## Scope
## Must
{must}
## State
- Now:
- Next:
- Waiting:
- Open:
- Running:
- Notes:
## Decisions
## Log
{log}
## Result
"""


def w(root: Path, rel: str, text: str) -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8", newline="\n")
    return p


@pytest.fixture
def root(tmp_path: Path) -> Path:
    r = tmp_path / "root"
    for d in ("10_rulebook", "20_shared", "30_workspace"):
        (r / d).mkdir(parents=True)
    return r


def run(root: Path, settings=None):
    c = check.Ctx(root, CFG, None)
    c.no_git = True
    c._settings_cache.update(settings or {"common.must.start_date": "2026-11-01"})
    return check.CHECKS["must-list"](c)


def lead(root: Path, must: str = "", log: str = "2026-11-29 01:00 開工", kind: str = "lead") -> None:
    w(root, C + "L0001_lead.md", LEAD.format(must=must, log=log).replace("kind: lead", f"kind: {kind}"))


ROW = "- M1｜01:59｜API 用完｜餘額近 0｜{target}｜done｜{ev}"


def test_ok_when_all_good(root):
    lead(root, ROW.format(target="50 USD", ev="用量頁 50/50 USD；`usage.py` 20_shared/20_work/x/"),
         "2026-11-29 02:00 使用者 01:59（語音）：金鑰用完＝M1")
    r = run(root)
    assert r.status == "OK", r.details


def test_user_log_line_without_m_fails(root):
    lead(root, "", "2026-11-29 02:00 使用者 01:59（語音）：金鑰用完\n2026-11-29 02:01 使用者 02:01：好＝〔無交辦〕")
    r = run(root)
    assert r.status == "FAIL"
    assert len(r.details) == 1 and "M 號" in r.details[0], r.details


def test_log_before_start_date_skipped(root):
    lead(root, "", "2026-11-29 02:00 使用者 01:59（語音）：金鑰用完")
    assert run(root, {"common.must.start_date": "2026-11-30"}).status == "OK"


def test_done_without_evidence_fails(root):
    lead(root, ROW.format(target="", ev="做完了"))
    r = run(root)
    assert r.status == "FAIL" and "證據" in r.details[0], r.details


def test_done_evidence_existing_path_ok(root):
    (root / "outdir").mkdir()
    lead(root, ROW.format(target="", ev="見 nodir"))
    assert run(root).status == "FAIL"
    lead(root, ROW.format(target="", ev="見 outdir"))
    assert run(root).status == "OK"


@pytest.mark.parametrize("ev,ok", [
    ("用量 1.2/50 USD `usage.py`", False),
    ("用量 50/50 USD `usage.py`", True),
    ("用量 45 USD `usage.py`", True),       # 45 >= 50 * 0.9
    ("用量 44.9 USD `usage.py`", False),
    ("用量 80 台幣 `usage.py`", False),      # wrong unit
    ("`usage.py` 已用 80usd", True),        # unit is case-insensitive, space optional
])
def test_target_ratio(root, ev, ok):
    lead(root, ROW.format(target="50 USD", ev=ev))
    r = run(root)
    assert (r.status == "OK") is ok, r.details


def test_target_ratio_setting(root):
    lead(root, ROW.format(target="50 USD", ev="用量 45 USD `usage.py`"))
    assert run(root, {"common.must.start_date": "2026-11-01", "common.must.target_ratio": 1}).status == "FAIL"
    # out of range falls back to the config default
    assert run(root, {"common.must.start_date": "2026-11-01", "common.must.target_ratio": 5}).status == "OK"


def test_target_not_checked_when_not_done(root):
    lead(root, "- M1｜01:59｜API 用完｜餘額近 0｜50 USD｜doing｜1.2/50 USD")
    assert run(root).status == "OK"


@pytest.mark.parametrize("row", [
    "- M1｜01:59｜少欄｜done",
    "- M1｜01:59｜a｜b｜｜finished｜x.md",
    "- M1｜1:59｜a｜b｜｜todo｜",
    "- M1｜01:59｜a｜b｜八十｜todo｜",
    "- M1｜01:59｜a｜b｜｜todo｜\n- M1｜02:00｜c｜d｜｜todo｜",
])
def test_bad_rows_fail(root, row):
    lead(root, row)
    assert run(root).status == "FAIL"


def test_comment_and_blank_lines_ignored(root):
    lead(root, "<!-- M<n>｜原話時刻｜要什麼｜done_when｜target｜狀態｜證據 -->\n\n- M2｜02:00｜a｜b｜｜blocked｜D: 不在")
    assert run(root).status == "OK"


def test_task_cards_skipped(root):
    lead(root, "- M1｜少欄", "2026-11-29 02:00 使用者 01:59：x", kind="task")
    assert run(root).status == "OK"


def test_config_values():
    m = CFG["must_list"]
    assert m["target_ratio"] == 0.9
    assert m["target_ratio_setting"] == "common.must.target_ratio"
    assert m["start_date_setting"] == "common.must.start_date"
    assert m["start_date"] == "2026-11-30"
    assert m["kinds"] == ["lead"]
    assert m["section"] == "Must"
    assert m["user_line"] == "^(\\d{4}-\\d\\d-\\d\\d) \\d\\d:\\d\\d (?:使用者|user) \\d\\d:\\d\\d"
    assert m["tagged"] == "M\\d+|〔無交辦〕|\\[no task\\]"
    assert m["status"] == ["todo", "doing", "blocked", "done"]
    assert m["done"] == "done"
