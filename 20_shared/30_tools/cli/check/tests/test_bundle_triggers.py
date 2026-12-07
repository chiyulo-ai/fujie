"""Tests for check.py bundle-triggers (#10, ): every rule file is given in the lead / sub-lead bundle or has an on_demand trigger.
Usage: python -m pytest -p no:cacheprovider 20_shared/30_tools/cli/check/tests/test_bundle_triggers.py
Exit codes: pytest's (0 all passed)."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("check_bt", HERE.parent / "check.py")
check = importlib.util.module_from_spec(SPEC)
sys.modules["check_bt"] = check  # dataclasses look their module up here
SPEC.loader.exec_module(check)
CFG = check.load_config()

RULES = ("00_general/a.md", "00_general/README.md", "20_engineering/b.md", "20_engineering/c.md",
         "30_data/x.md", "30_data/y.md")


def w(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8", newline="\n")


@pytest.fixture
def root(tmp_path: Path) -> Path:
    r = tmp_path / "root"
    for rel in RULES:
        w(r, "10_rulebook/" + rel, "# r\n")
    return r


def table(root: Path, lead_on_demand: list[str], sub: bool = True) -> None:
    combos = {"lead": {"brief": ["general/*"], "partial": [{"rule": "data/x"}], "on_demand": lead_on_demand}}
    if sub:
        combos["sub-lead"] = {"brief": ["general/*", "engineering/*"], "type_core": {"x": ["data/x", "data/y"]}}
    w(root, "10_rulebook/bundles.json", json.dumps({
        "volumes": {"general": "00_general", "engineering": "20_engineering", "data": "30_data"}, "combos": combos}))


def run(root: Path):
    return check.CHECKS["bundle-triggers"](check.Ctx(root, CFG, None))


def test_lists_rules_without_trigger(root):
    table(root, ["- Code cards｜`10_rulebook\\20_engineering\\`"])
    r = run(root)
    assert r.status == "WARN" and r.details == ["lead：data/y 開場沒給，on_demand 也沒觸發點"]


def test_file_path_counts_and_readme_skipped(root):
    table(root, ["- Code cards｜`10_rulebook\\20_engineering\\`", "- Data｜`10_rulebook\\30_data\\y.md` `## Core`"])
    r = run(root)
    assert r.status == "OK" and "2 組 10 份" in r.summary


def test_file_in_folder_is_not_whole_folder(root):
    table(root, ["- B｜`10_rulebook\\20_engineering\\b.md`", "- Data｜`10_rulebook/30_data/`"])
    assert run(root).details == ["lead：engineering/c 開場沒給，on_demand 也沒觸發點"]


def test_missing_table_and_group(root):
    assert run(root).status == "SKIP"
    table(root, ["- `10_rulebook\\20_engineering\\` `10_rulebook\\30_data\\`"], sub=False)
    assert run(root).details == ["sub-lead：bundles.json 沒有這組"]


def test_config_values():
    assert CFG["bundle_triggers"] == {"table": "10_rulebook/bundles.json", "rule_root": "10_rulebook",
                                      "groups": ["lead", "sub-lead"]}


def test_bundles_runs_measure_lead_with_lead_card():
    # the lead start bundle includes the lead card, so the check measures it with the card
    assert CFG["tools"]["bundles"]["runs"] == [
        ["minimal", "--check"], ["baseline", "--check"], ["worker", "--check"], ["reviewer", "--check"],
        ["sub-lead", "--check"], ["lead", "--check", "--card", "20_shared/20_work/cards/L0001_lead.md"]]
