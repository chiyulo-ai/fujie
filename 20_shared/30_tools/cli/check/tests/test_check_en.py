"""check.py bilingual labels (card L####): each Chinese label also accepts its English term
(terms in <內部草稿>). Fake root only."""
from __future__ import annotations

import re

import pytest

from test_check import CARD, CFG, FM, ROLE, _done, check, root, rule_text, run, w  # noqa: F401  (root is a fixture)

C = "20_shared/20_work/cards/"


@pytest.mark.parametrize("line", [
    "10:00 L0001 partial：3 項中完成 2，D3 未做",
    "10:00 L0001 partial: 2 of 3 done, D3 not done",
])
def test_report_partial_zh_en(root, line):
    w(root, C + "L0001_a.md", _done("L0001", line + "\n證據：`check.py --only x`\n"))
    assert run(root, "report-format").status != "FAIL"


def test_report_partial_en_without_count_fails(root):
    w(root, C + "L0001_a.md", _done("L0001", "10:00 L0001 partial: some done\n"))
    assert run(root, "report-format").status == "FAIL"


@pytest.mark.parametrize("ev", ["證據：測試都過了", "Evidence: all good"])
def test_report_evidence_line_zh_en(root, ev):
    head = "10:00 L0001 done：好了" if ev.startswith("證據") else "10:00 L0001 done: finished"
    w(root, C + "L0001_a.md", _done("L0001", f"{head}\n{ev}\n"))
    r = run(root, "report-format")
    assert r.status == "WARN" and "沒有指令、路徑或 commit hash" in r.details[0], r.details


@pytest.mark.parametrize("ln", ["過：D1 D2", "Pass: D1 D2"])
def test_report_review_pass_line_zh_en(root, ln):
    w(root, C + "reviews/L0001.md", f"# review\n{ln}\n")
    r = run(root, "report-format")
    assert r.status == "WARN" and r.details[0].startswith(C + "reviews/L0001.md"), r.details


@pytest.mark.parametrize("line", ["2026-12-01 10:00 使用者 09:58＝要 X", "2026-12-01 10:00 user 09:58 = wants X"])
def test_must_list_user_line_zh_en(line):
    assert re.match(CFG["must_list"]["user_line"], line)


@pytest.mark.parametrize("tag", ["〔無交辦〕", "[no task]"])
def test_must_list_tag_zh_en(tag):
    assert re.search(CFG["must_list"]["tagged"], f"x＝{tag}")


@pytest.mark.parametrize("ln", ["- 可寫：`a/`", "- Writable: `a/`", "- 可動：`a/`", "- write: `a/`"])
def test_scope_writable_line_zh_en(ln):
    assert re.match(CFG["scope_write"]["writable_line"], ln)


def test_scope_placeholder_en():
    assert "L<this card id>" in CFG["scope_write"]["id_placeholders"]


@pytest.mark.parametrize("ln", ["- 條號 fe-90 已撤，不重用。", "- fe-90 retired, not reused.",
                                "- 舊 fe-91 移來。", "- formerly fe-91, moved here."])
def test_rule_xref_retired_zh_en(root, ln):
    w(root, "10_rulebook/20_engineering/frontend.md", rule_text(reference=f"### fe-01\n{ln}\n"))
    assert run(root, "rule-xref").status == "OK"


def test_rule_xref_old_needs_word_start(root):
    # "threshold fe-91" is not "old fe-91"
    w(root, "10_rulebook/20_engineering/frontend.md", rule_text(reference="### fe-01\n- threshold fe-91\n"))
    assert run(root, "rule-xref").status == "FAIL"


@pytest.mark.parametrize("text,key", [("照設定 `common.reply.max_lines`", "common.reply.max_lines"),
                                      ("per setting `common.reply.max_lines`", "common.reply.max_lines"),
                                      ("Setting `a.b.c`", "a.b.c")])
def test_setting_ref_zh_en(text, key):
    assert check.SETTING_REF.search(text).group(1) == key


@pytest.mark.parametrize("tier", ["見設定 common.models.lead_rotation", "see setting common.models.lead_rotation"])
def test_role_tier_setting_zh_en(tier):
    assert re.match(CFG["role_tier_pattern"], tier)


def test_role_file_en_sections(root):
    en = ROLE.replace("## 用在\n## 不用在\n## 做事步驟\n", "## Use for\n## Not for\n## Steps\n")
    w(root, "10_rulebook/60_roles/functional/builder.md", en)
    w(root, "10_rulebook/60_roles/functional/zh.md", ROLE)
    w(root, "10_rulebook/60_roles/index.md", "# index")
    r = run(root, "role-file")
    assert r.status == "OK", r.details


@pytest.mark.parametrize("head", ["| 名稱 | 來源網址 | commit SHA | 授權 | 狀態 |",
                                  "| Name | Source URL | commit SHA | License | Status |"])
def test_role_registry_zh_en(root, head):
    w(root, "10_rulebook/60_roles/imported/registry.md",
      FM + head + "\n|---|---|---|---|---|\n| foo | https://x | abc | MIT | ok |\n| bar | | | MIT | no |\n")
    (root / "10_rulebook/60_roles/imported/foo").mkdir()
    (root / "10_rulebook/60_roles/imported/bar").mkdir()
    text = "\n".join(run(root, "role-registry").details)
    assert "bar：" in text and "是空的" in text and "foo：" not in text, text


@pytest.mark.parametrize("body", ["## 1 用途\n## 2 Shell\n## 3 路徑\n## 4 電源\n## 5 更新\n",
                                  "## Purpose\n## Shell\n## Paths\n## Power\n## Updates\n"])
def test_machine_rules_zh_en(root, body):
    w(root, "20_shared/50_machines/laptop/rules.md", FM + body)
    assert run(root, "machine-rules").status == "OK"


def test_machine_rules_missing_reports_zh_name(root):
    w(root, "20_shared/50_machines/laptop/rules.md", FM + "## Purpose\n## Shell\n## Paths\n## Power\n")
    assert "缺小節 更新" in run(root, "machine-rules").details[0]


@pytest.mark.parametrize("word", ["回查", "recheck"])
def test_recheck_due_zh_en(root, monkeypatch, word):
    import datetime as dt
    monkeypatch.setattr(check, "today", lambda: dt.date(2026, 11, 22))
    w(root, C + "L0001_a.md", CARD.replace("- Open:", f"- Open: 2026-11-20 {word} A"))
    r = run(root, "recheck-due")
    assert r.status == "WARN" and len(r.details) == 1, r.details
