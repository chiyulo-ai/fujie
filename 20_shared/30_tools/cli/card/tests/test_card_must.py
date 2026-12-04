"""card.py must --summary: Must list counted with check.py must-list rules (card L####, report A3)."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import card  # noqa: E402

HEAD = """---
type: Card
id: L0001
title: lead
kind: lead
status: doing
drive: auto
owner: lead1
previous:
tier: frontier/medium
rules: []
rules_ref: []
created: 2026-11-30
---
## Goal
- g
## Done when
- d
## Scope
- 可寫：`x/`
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
## Result
"""


@pytest.fixture()
def root(tmp_path, monkeypatch):
    (tmp_path / "10_rulebook").mkdir()
    (tmp_path / "20_shared" / "20_work" / "cards").mkdir(parents=True)
    (tmp_path / "out").mkdir()
    (tmp_path / "out" / "disk.md").write_text("x", encoding="utf-8")
    monkeypatch.setenv("AI_MACHINE", "testbox")
    monkeypatch.delenv("AI_ROOT", raising=False)
    return tmp_path


def lead(root, *rows):
    p = card.cards_dir(root) / "L0001_lead.md"
    p.write_text(HEAD.replace("{must}", "\n".join(rows)), encoding="utf-8", newline="\n")
    return p


def run_json(root, capsys, *args):
    capsys.readouterr()
    assert card.main(["--root", str(root), "must", *args, "--json"]) == 0
    return json.loads(capsys.readouterr().out.strip().splitlines()[-1])


DONE = "- M1｜01:44｜硬碟整理｜8 項｜｜done｜out/disk.md"
API_LOW = "- M2｜01:59｜API 用量｜用到 50 USD｜50 USD｜done｜用 1.2/50 USD，out/disk.md"
API_OK = "- M2｜01:59｜API 用量｜用到 50 USD｜50 USD｜done｜用 50/50 USD，out/disk.md"
BLOCKED = "- M3｜02:00｜D: 搬檔｜搬完｜｜blocked｜D: 不在；probe: path out/disk.md；等接回"
TODO = "- M4｜02:10｜金融 App｜開卡｜｜todo｜"


def test_counts_and_summary_text(root, capsys):
    lead(root, DONE, API_LOW, BLOCKED, TODO)
    r = run_json(root, capsys, "L0001")
    assert (r["n"], r["done"], r["blocked"], r["left"]) == (4, 1, 1, 2)
    assert r["summary"] == "必交 4 項中完成 1、blocked 1、未做 2"
    why = {x["id"]: x["why"] for x in r["items"]}
    assert "未達 target 50 USD" in why["M2"]
    assert r["items"][2]["probe"] == "out/disk.md"


def test_target_reached_counts_done(root, capsys):
    lead(root, DONE, API_OK)
    r = run_json(root, capsys, "L0001")
    assert (r["n"], r["done"]) == (2, 2)


def test_done_without_evidence_not_counted(root, capsys):
    lead(root, "- M1｜01:44｜硬碟整理｜8 項｜｜done｜做好了")
    r = run_json(root, capsys, "L0001")
    assert r["done"] == 0 and "證據" in r["items"][0]["why"]


def test_bad_row_counts_unfinished(root, capsys):
    lead(root, DONE, "- M9 格式錯")
    r = run_json(root, capsys, "L0001")
    assert (r["n"], r["done"], r["left"]) == (2, 1, 1)


def test_text_output_and_default_card(root, capsys):
    lead(root, DONE, TODO)
    capsys.readouterr()
    assert card.main(["--root", str(root), "must", "--summary"]) == 0
    out = capsys.readouterr().out
    assert "[card] OK" in out and "必交 2 項中完成 1、blocked 0、未做 1" in out
    assert "[card] WARN 未完成：M4 金融 App（todo）" in out


def test_empty_must(root, capsys):
    lead(root, "<!-- M<n>｜… -->")
    r = run_json(root, capsys, "L0001")
    assert r["n"] == 0 and r["summary"] == "必交 0 項中完成 0、blocked 0、未做 0"


def test_read_only(root, capsys):
    p = lead(root, DONE, TODO)
    before = sorted((x, x.stat().st_mtime_ns) for x in root.rglob("*") if x.is_file())
    run_json(root, capsys, "L0001")
    after = sorted((x, x.stat().st_mtime_ns) for x in root.rglob("*") if x.is_file())
    assert before == after and p.is_file()


def test_probes_from_waiting_and_blocked(root, capsys):
    p = lead(root, BLOCKED, TODO)
    t = p.read_text(encoding="utf-8").replace("- Waiting:", "- Waiting: 等 D: 接回；probe: path `out/x.md`；until: 2026-12-01")
    p.write_text(t, encoding="utf-8", newline="\n")
    r = run_json(root, capsys, "L0001")
    assert r["probes"] == ["out/x.md", "out/disk.md"]
