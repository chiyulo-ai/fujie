"""Tests for card.py trim and the cleanup reminder in lint (card L####)."""
import json
import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import card  # noqa: E402

DECISIONS = [
    "2026-11-22 12:46 使用者：舊決定甲。",
    "2026-11-22 13:00 使用者：常設決定乙。",
    "2026-11-22 16:03 使用者授權：改規章、改設定（至 2026-11-23 08:00）。已過期。",
    "2026-11-22 16:04 使用者授權：改規章、改設定（至 2099-01-01 00:00）。未到期。",
    "2026-11-22 16:05 使用者同意：註冊排程 AI-watch",
    "2026-11-22 16:06 使用者授權：改啟動器（至卡 L0090 結案）。卡已 done。",
    "2026-11-22 16:07 使用者授權：改啟動器（至卡 L0091 結案）。卡未 done。",
    "2026-11-23 23:43 使用者：新決定丙。",
]
LOG = [
    "2026-11-22 12:00 建卡",
    "  續行屬於上一行",
    "2026-11-23 01:59 接手：lead2 上任（前任 lead）",
    "2026-11-23 13:17 接手：lead3 上任（前任 lead2）",
    "2026-11-24 00:10 接手：lead4 上任（前任 lead3）",
    "2026-11-24 00:13 新的 Log",
]


def card_text(cid, kind, status, decisions, log, name):
    return ("---\ntype: Card\nid: {cid}\ntitle: t\nkind: {kind}\nstatus: {status}\ndrive: auto\nowner:\nprevious:\n"
            "tier: strong/medium\nrules: []\nrules_ref: []\ncreated: 2026-11-22\n---\n## Goal\n\n## Done when\n\n"
            "## Scope\n\n## State\n- Now:\n- Next:\n- Waiting:\n- Open:\n- Running:\n- Notes:\n## Decisions\n{d}\n"
            "## Log\n{l}\n## Result\n").format(cid=cid, kind=kind, status=status, d="\n".join(decisions),
                                                 l="\n".join(log))


@pytest.fixture()
def root(tmp_path, monkeypatch):
    (tmp_path / "10_rulebook").mkdir()
    cd = tmp_path / "20_shared" / "20_work" / "cards"
    cd.mkdir(parents=True)
    monkeypatch.delenv("AI_ROOT", raising=False)
    monkeypatch.setattr(card, "now", lambda: datetime(2026, 11, 24, 2, 30))
    (cd / "L0001_lead.md").write_text(card_text("L0001", "lead", "doing", DECISIONS, LOG, "lead"),
                                      encoding="utf-8", newline="\n")
    (cd / "L0090_a.md").write_text(card_text("L0090", "task", "done", [], ["2026-11-22 12:00 建卡"], "a"),
                                   encoding="utf-8", newline="\n")
    (cd / "L0091_b.md").write_text(card_text("L0091", "task", "doing", [], ["2026-11-22 12:00 建卡"], "b"),
                                   encoding="utf-8", newline="\n")
    return tmp_path


def run(root, *args):
    return card.main(["--root", str(root), *args])


def lead(root):
    return root / "20_shared" / "20_work" / "cards" / "L0001_lead.md"


def hist(root):
    return root / "20_shared" / "20_work" / "cards" / "history" / "_L0001_lead.md"


def test_dry_run_writes_nothing(root, capsys):
    before = lead(root).read_bytes()
    assert run(root, "trim", "L0001", "--log-before", "2026-11-24 00:10") == 0
    assert lead(root).read_bytes() == before
    assert not hist(root).exists()
    assert "乾跑" in capsys.readouterr().out


def test_apply_moves_and_counts_match(root):
    assert run(root, "trim", "L0001", "--log-before", "2026-11-24 00:10",
               "--decisions-before", "2026-11-23 23:43", "--keep", "常設決定乙", "--apply") == 0
    c = card.read_card(lead(root))
    dec = [x for x in c["sections"]["Decisions"].split("\n") if x.strip()]
    log = [x for x in c["sections"]["Log"].split("\n") if x.strip()]
    h = card.read_card(hist(root))
    hdec = [x for x in h["sections"]["Decisions"].split("\n") if x.strip()]
    hlog = [x for x in h["sections"]["Log"].split("\n") if x.strip()]
    assert len(dec) + len(hdec) == len(DECISIONS)
    assert len(log) + len(hlog) == len(LOG) + 1  # + pointer line
    assert hdec == [DECISIONS[0], DECISIONS[2], DECISIONS[5]]
    assert [x for x in dec] == [DECISIONS[1], DECISIONS[3], DECISIONS[4], DECISIONS[6], DECISIONS[7]]
    assert hlog == LOG[:4]  # continuation line moves with its entry, text unchanged
    assert log[:2] == LOG[4:]
    assert card.TRIM_MARK in log[-1] and "cards/history/_L0001_lead.md" in log[-1]  # F070 (L####): '/' paths
    assert card.lint_card(lead(root)) == []
    assert h["head"]["type"] == "CardHistory" and h["head"]["title"] and h["head"]["status"]
    assert hist(root) not in card.all_cards(root)


def test_second_trim_appends_to_history(root):
    assert run(root, "trim", "L0001", "--log-before", "2026-11-23 02:00", "--apply") == 0
    assert run(root, "trim", "L0001", "--log-before", "2026-11-23 14:00", "--apply") == 0
    hlog = [x for x in card.read_card(hist(root))["sections"]["Log"].split("\n") if x.strip()]
    assert hlog == LOG[:4]  # second run appends after the first; pointers are stamped now, so they stay
    log = card.read_card(lead(root))["sections"]["Log"]
    assert log.count(card.TRIM_MARK) == 2


def test_nothing_to_move_skips(root, capsys):
    before = lead(root).read_bytes()
    assert run(root, "trim", "L0001", "--log-before", "2026-01-01 00:00", "--apply") == 0
    assert lead(root).read_bytes() == before
    assert "SKIP" in capsys.readouterr().out


def test_bad_args(root):
    assert run(root, "trim", "L0001") == 1  # co-04: refused, nothing changed
    assert run(root, "trim", "L0001", "--log-before", "2026/11/24") == 1  # co-04: refused, nothing changed


def test_crlf_preserved(root):
    p = lead(root)
    p.write_bytes(p.read_bytes().replace(b"\n", b"\r\n"))
    assert run(root, "trim", "L0001", "--log-before", "2026-11-24 00:10", "--apply") == 0
    raw = p.read_bytes()
    assert b"\r\n" in raw and b"\n" not in raw.replace(b"\r\n", b"")


def test_grant_live_rules(root):
    at = datetime(2026, 11, 24, 2, 30)
    assert card.grant_live(root, DECISIONS[3], at)
    assert not card.grant_live(root, DECISIONS[2], at)
    assert not card.grant_live(root, DECISIONS[5], at)
    assert card.grant_live(root, DECISIONS[6], at)
    assert card.grant_live(root, "2026-11-24 01:00 使用者授權：改設定", at)       # no end: 24 hours
    assert not card.grant_live(root, "2026-11-22 01:00 使用者授權：改設定", at)
    assert not card.grant_live(root, DECISIONS[0], at)


# The hook grant gate use strict=True; trim keeps the lenient default
@pytest.mark.parametrize("end", ["（至 2026-12-02T10:00）", "（至 2026-12-02 10:00 前）", "（至明早）",
                                 "（至卡 L0091、L0090 結案）", "（至卡 L9999 結案）", "，至明早"])
def test_grant_live_strict_unknown_end_is_ended(root, end):
    line = "2026-11-24 02:00 使用者授權：改規章" + end
    at = datetime(2026, 11, 24, 2, 30)
    assert not card.grant_live(root, line, at, strict=True)
    if end.startswith("（至") and "L" not in end:
        assert card.grant_live(root, line, at)                                    # trim: unclear is kept


def test_grant_live_strict_known_forms(root):
    at = datetime(2026, 11, 24, 2, 30)
    assert card.grant_live(root, DECISIONS[3], at, strict=True)
    assert not card.grant_live(root, DECISIONS[2], at, strict=True)
    assert not card.grant_live(root, DECISIONS[5], at, strict=True)                # card done
    assert card.grant_live(root, DECISIONS[6], at, strict=True)                    # card not done
    assert card.grant_live(root, "2026-11-24 01:00 使用者授權：改設定", at, strict=True)
    assert not card.grant_live(root, "2026-11-22 01:00 使用者授權：改設定", at, strict=True)
    assert not card.grant_live(root, "使用者授權：改設定", at, strict=True)          # no stamp
    assert card.grant_live(root, "2026-11-24 01:00 User grant: settings (until card L0091 done)", at, strict=True)


def test_lint_warns_after_terms(root, capsys):
    assert card.trim_warnings(lead(root), 3)  # 3 terms, never trimmed
    assert not card.trim_warnings(lead(root), 4)
    assert run(root, "trim", "L0001", "--log-before", "2026-11-22 13:00", "--apply") == 0
    assert not card.trim_warnings(lead(root), 1)  # pointer resets the count
    assert not card.trim_warnings(root / "20_shared" / "20_work" / "cards" / "L0091_b.md", 1)


def test_default_setting_value():
    assert card.CLEANUP_EVERY_KEY == "common.card.cleanup_every_terms"
    assert card.CLEANUP_EVERY_DEFAULT == 5
    assert card.DENYLIST_REL == "10_rulebook/denylist.json"


def write_denylist(root, consent):
    (root / "10_rulebook" / "denylist.json").write_text(
        json.dumps({"project_exceptions": [{"id": "x", "consent": consent}]}, ensure_ascii=False),
        encoding="utf-8", newline="\n")


def test_consent_quote_lines_stay(root, capsys):
    # denylist reads consent quotes only from the named card; trim must not move those lines
    write_denylist(root, [{"file": "20_shared/20_work/cards/L0001_lead.md", "quote": "舊決定甲"},
                          {"file": "20_shared/20_work/cards/L0001_lead.md", "quote": "續行屬於上一行"},
                          {"file": "20_shared/20_work/cards/L0090_a.md", "quote": "常設決定乙"}])
    assert run(root, "trim", "L0001", "--log-before", "2026-11-24 00:10",
               "--decisions-before", "2026-11-23 23:43", "--apply") == 0
    text = lead(root).read_text(encoding="utf-8")
    htext = hist(root).read_text(encoding="utf-8")
    assert DECISIONS[0] in text and DECISIONS[0] not in htext
    assert LOG[0] in text and LOG[1] in text and LOG[0] not in htext  # quote in a continuation keeps the entry
    assert DECISIONS[1] in htext  # quote names another card: not kept here
    assert "consent 引用本卡 2 句" in capsys.readouterr().out


def test_broken_denylist_refuses_trim(root):
    (root / "10_rulebook" / "denylist.json").write_text("{", encoding="utf-8")
    before = lead(root).read_bytes()
    assert run(root, "trim", "L0001", "--log-before", "2026-11-24 00:10", "--apply") != 0
    assert lead(root).read_bytes() == before
    assert not hist(root).exists()
