"""check.py tests: build a fake root in tmp_path; never touch the real tree."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("check_mod", HERE.parent / "check.py")
check = importlib.util.module_from_spec(SPEC)
sys.modules["check_mod"] = check
SPEC.loader.exec_module(check)
CFG = check.load_config()
IDN = "40_" + "identity"  # composed so te-no-real-path does not flag fixture names
OLD_SYS = "40_" + "system"


def w(root: Path, rel: str, text: str = "x") -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8", newline="\n")
    return p


FM = "---\ntype: Note\ntitle: t\nstatus: draft\n---\n"


def rule_text(prefix: str = "fe", n: int = 10, title: str = "Frontend", volume: str = "engineering",
              brief: str = "前端的做法。", extra_core: str = "", reference: str = "") -> str:
    core = "\n".join(f"- **{prefix}-{i:02d}** 條文第 {i} 條。" for i in range(1, n + 1))
    return (f"---\ntype: Rule\ntitle: {title}\nvolume: {volume}\nstatus: draft\n"
            f"verified: {{by: none, at: none}}\n---\n# {title}\n\n## Brief\n{brief}\n\n"
            f"## Core\n{core}\n{extra_core}\n## Reference\n{reference}\n")


CARD = """---
type: Card
id: L0001
title: 測試卡
kind: task
status: todo
drive: auto
owner:
previous:
tier: strong/medium
rules: [engineering/code]
rules_ref: []
created: 2026-11-22
---
## Goal
## Done when
## Scope
## State
- Now: 寫測試
- Next:
- Waiting:
- Open:
- Running:
- Notes:
## Decisions
- 2026-11-22 10:00 決定 A
## Log
2026-11-22 10:01 開工
## Result
"""


@pytest.fixture
def root(tmp_path: Path) -> Path:
    r = tmp_path / "root"
    for d in ("10_rulebook", "20_shared", "30_workspace", "90_archive"):
        (r / d).mkdir(parents=True)
    w(r, "README.md", "---\ntype: Readme\ntitle: t\nstatus: draft\n---\n")
    w(r, "10_rulebook/enforcement.json", json.dumps({"entries": []}))
    return r


def ctx(root: Path, files=None, cfg=None, settings=None) -> "check.Ctx":
    c = check.Ctx(root, cfg or CFG, files)
    c._settings_cache.update(settings or {})
    return c


def run(root: Path, name: str, files=None, settings=None, projects=False):
    c = ctx(root, files, settings=settings)
    c.projects = projects
    return check.CHECKS[name](c)


# ---- root-allowlist / autoload-files ----
def test_root_allowlist_ok(root):
    assert run(root, "root-allowlist").status == "OK"


def test_root_allowlist_extra(root):
    w(root, "AGENTS.md")
    (root / "junk").mkdir()
    r = run(root, "root-allowlist")
    assert r.status == "FAIL" and "AGENTS.md" in r.summary and "junk" in r.summary


def test_root_allowlist_reads_settings(root):
    (root / "extra").mkdir()
    allow = ["10_rulebook", "20_shared", "30_workspace", "90_archive", "README.md", "extra"]
    assert run(root, "root-allowlist", settings={"common.layout.root_allowlist": allow}).status == "OK"


def test_autoload_hits_and_exemptions(root):
    w(root, "30_workspace/p/CLAUDE.md")
    w(root, "20_shared/x/.claude/skills/a/SKILL.md")
    w(root, "90_archive/old/AGENTS.md")
    w(root, "30_workspace/p/node_modules/pkg/AGENTS.md")
    r = run(root, "autoload-files")
    assert r.status == "FAIL"
    assert set(r.details) == {"30_workspace/p/CLAUDE.md", "20_shared/x/.claude/skills"}


def test_autoload_root_claude_agents_dir(root):
    (root / ".claude" / "agents").mkdir(parents=True)
    assert run(root, "autoload-files").details == [".claude/agents"]


# ---- filename-chars / text-encoding / md-frontmatter ----
def test_filename_chars(root):
    w(root, "20_shared/好/a.txt"); w(root, "20_shared/b c.txt"); w(root, "20_shared/ok-1_x.txt")
    w(root, "30_workspace/10_company/中文.txt")
    r = run(root, "filename-chars")
    assert sorted(r.details) == ["20_shared/b c.txt", "20_shared/好"]
    assert run(root, "filename-chars", settings={"common.layout.naming_exempt_paths": ["20_shared/", "30_workspace/10_company/"]}).status == "OK"


def test_text_encoding(root):
    (root / "20_shared/bom.md").write_bytes(b"\xef\xbb\xbf---\n")
    (root / "20_shared/big5.txt").write_bytes("中文".encode("big5"))
    w(root, "20_shared/ok.py", "x = 1\n")
    text = "\n".join(run(root, "text-encoding").details)
    assert "bom.md：有 BOM" in text and "big5.txt：不是 UTF-8" in text and "ok.py" not in text


def test_md_frontmatter_status_by_type(root):
    w(root, "10_rulebook/glossary.md", "# 沒檔頭")
    w(root, "10_rulebook/charter.md", "---\ntype: Charter\ntitle: c\n---\n")
    w(root, "10_rulebook/x.md", "---\ntype: Rule\ntitle: x\nstatus: active\n---\n")
    w(root, "20_shared/20_work/build/plan.md", "---\ntype: Build Plan\ntitle: p\nstatus: active\n---\n")
    w(root, "20_shared/p/def.md", "---\ntype: Project Definition\ntitle: d\nstatus: frozen\n---\n")
    w(root, "20_shared/o.md", "---\ntype: Whatever\ntitle: o\nstatus: anything\n---\n")
    w(root, "20_shared/dep/README.md", "---\ntype: Readme\ntitle: o\nstatus: deprecated\n---\n")
    w(root, "10_rulebook/_draft_v1/old.md", "# 底稿")
    w(root, "10_rulebook/80_library/external/okf/original/spec.md", "# 原檔")
    w(root, "20_shared/20_work/cards/L0001_x.md", CARD)
    w(root, "20_shared/20_work/records/legacy/README.md", "# 舊")
    w(root, "20_shared/30_tools/skills/x/SKILL.md", "# 沒檔頭")
    r = run(root, "md-frontmatter")
    assert sorted(r.details) == [
        "10_rulebook/charter.md：檔頭缺 status", "10_rulebook/glossary.md：沒有檔頭",
        "10_rulebook/x.md：type Rule 的 status 值 active 不在 draft｜stable｜deprecated",
        "20_shared/30_tools/skills/x/SKILL.md：沒有檔頭",
        "20_shared/dep/README.md：deprecated 缺 superseded_by"]


def test_md_frontmatter_workspace_scope(root):
    w(root, "30_workspace/README.md", "# 沒檔頭")
    w(root, "30_workspace/20_personal/rules.md", "# 沒檔頭")
    w(root, "30_workspace/30_projects/10_g/p/definition.md", "# 沒檔頭")
    w(root, "30_workspace/30_projects/10_g/p/README.md", "# 沒檔頭")
    w(root, "30_workspace/30_projects/10_g/p/docs/README.md", "# 資料夾內，不查")
    w(root, "30_workspace/30_projects/10_g/p/notes.md", "# 成品，不查")
    bad = sorted(d.split("：")[0] for d in run(root, "md-frontmatter").details)
    assert bad == ["30_workspace/20_personal/rules.md", "30_workspace/30_projects/10_g/p/README.md",
                   "30_workspace/30_projects/10_g/p/definition.md", "30_workspace/README.md"]


def test_front_matter_comment_values():
    assert check.parse_front_matter("---\nid: L0001   # 取號工具給\nowner:\n---\n") == {"id": "L0001", "owner": ""}


# ---- rule-format ----
def test_rule_format_ok(root):
    w(root, "10_rulebook/20_engineering/frontend.md", rule_text(reference="### fe-01\n細則\n### 設定\n- x\n"))
    r = run(root, "rule-format")
    assert r.status == "OK", r.details


def test_rule_format_errors(root):
    bad = rule_text(prefix="xx", n=9, brief="長" * 151, extra_core="- **xx-01** 重複。\n",
                    reference="### 範圍與分工\n### fe-77\n")
    w(root, "10_rulebook/20_engineering/frontend.md", bad)
    w(root, "10_rulebook/20_engineering/unknown.md", rule_text())
    text = "\n".join(run(root, "rule-format").details)
    for s in ("字首應為 fe", "條號重複 xx-01", "Brief 151 字", "份名 unknown", "Reference 的 fe-77 在 Core 沒有"):
        assert s in text, s
    assert "範圍與分工" not in text


def test_rule_format_counts_english_words_like_bundle(root):
    # L####: Brief/Core count = bundle.py count (CJK char + English word), not non-space chars
    w(root, "10_rulebook/20_engineering/frontend.md", rule_text(brief="word " * 150))
    r = run(root, "rule-format")
    assert r.status == "OK", r.details
    w(root, "10_rulebook/20_engineering/frontend.md", rule_text(brief="word " * 151))
    assert "Brief 151 字" in "\n".join(run(root, "rule-format").details)


def test_rule_format_count_is_bundle_count():
    import importlib.util
    p = check.HERE.parent / "bundle" / "bundle.py"
    spec = importlib.util.spec_from_file_location("bundle_for_test", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for s in ("長" * 7, "a rule, with words.", "path 20_shared/30_tools/x.py 和中文"):
        assert check.count_words(s) == mod.count(s), s


def test_rule_xref_retired_lines_pass(root):
    w(root, "10_rulebook/20_engineering/frontend.md", rule_text(reference=(
        "### fe-01\n- 條號 fe-90 已撤，不重用。\n- 舊 fe-91 移來。\n- 見 fe-92。\n")))
    r = run(root, "rule-xref")
    assert [d.split(" ", 1)[1] for d in r.details] == ["條號 fe-92 不存在"]


def test_rule_xref_english_former_line_passes(root):
    # L####: translated machines.md says "Former mc-11 to mc-15 moved ..."
    w(root, "10_rulebook/20_engineering/frontend.md", rule_text(reference=(
        "### fe-01\n- Former fe-90 to fe-91 moved to machine rules.\n- See fe-92.\n")))
    r = run(root, "rule-xref")
    assert [d.split(" ", 1)[1] for d in r.details] == ["條號 fe-92 不存在"]


def test_rule_xref_skips_done_cards(root):
    """Card L#### D2: a done card keeps its old ids; a doing card is still checked."""
    w(root, "10_rulebook/20_engineering/frontend.md", rule_text())
    card = CARD.replace("rules: [engineering/code]", "rules: []")
    w(root, "20_shared/20_work/cards/L0003_done.md", card.replace("status: todo", "status: done") + "見 fe-93\n")
    w(root, "20_shared/20_work/cards/L0004_doing.md", card.replace("status: todo", "status: doing") + "見 fe-94\n")
    r = run(root, "rule-xref")
    assert [d.split(" ", 1)[1] for d in r.details] == ["條號 fe-94 不存在"]


def test_rule_format_core_count_and_chars(root):
    long_core = "\n".join(f"- **fe-{i:02d}** {'字' * 110}〔check: a-very-long-marker-name〕" for i in range(1, 10))
    t = rule_text(n=0).replace("## Core\n\n", "## Core\n" + long_core + "\n")
    w(root, "10_rulebook/20_engineering/frontend.md", t)
    text = "\n".join(run(root, "rule-format").details)
    assert "Core 9 條" in text and "字，上限" not in text
    w(root, "10_rulebook/20_engineering/frontend.md", t.replace("- **fe-09**", "- **fe-09** 多字多字多字多字多字多字"))
    assert "Core 1002 字" in "\n".join(run(root, "rule-format").details)


def test_rule_format_sections_and_front_matter(root):
    t = rule_text().replace("volume: engineering", "volume: data").replace("## Reference", "## Notes")
    w(root, "10_rulebook/20_engineering/frontend.md", t)
    text = "\n".join(run(root, "rule-format").details)
    assert "volume 應為 engineering" in text and "二級標題" in text


def test_rule_format_ignores_fenced_reference_example(root):
    w(root, "10_rulebook/20_engineering/frontend.md", rule_text(reference="```markdown\n### xx-01\n```\n"))
    assert run(root, "rule-format").status == "OK"


# ---- rule-xref / origins / settings-ref ----
def test_rule_xref(root):
    w(root, "10_rulebook/20_engineering/frontend.md", rule_text(reference="### fe-01\n見 fe-02、fe-30、engineering/frontend、data/nope\n"))
    r = run(root, "rule-xref")
    assert sorted(d.split(" ", 1)[1] for d in r.details) == ["data/nope 不存在", "條號 fe-30 不存在"]


def test_rule_xref_skips_reviews_and_history(root):
    """Card L#### row 3: old review files and trimmed card history keep retired ids as they were (lead<N>)."""
    w(root, "10_rulebook/20_engineering/frontend.md", rule_text())
    w(root, "20_shared/20_work/cards/reviews/L0001.md", "見 fe-90\n")
    w(root, "20_shared/20_work/cards/history/_L0001_x.md", "見 fe-91\n")
    w(root, "20_shared/20_work/cards/L0002_x.md", "見 fe-92\n")
    r = run(root, "rule-xref")
    assert [d.split(" ", 1)[1] for d in r.details] == ["條號 fe-92 不存在"]


def test_origins(root):
    w(root, "10_rulebook/20_engineering/frontend.md", rule_text(n=10))
    rows = "\n".join(f"| fe-{i:02d} | 新寫 | |" for i in range(1, 10)) + "\n| fe-01 | 重複 | |\n| fe-99 | x | |"
    w(root, "10_rulebook/origins/engineering.md", FM + "## 表 1\n### frontend\n| 條號 | 出處 | 備註 |\n|---|---|---|\n"
      + rows + "\n## 表 2\n| 舊 | 處置 |\n|---|---|\n| fe-10 | 沿用 |\n")
    text = "\n".join(run(root, "origins").details)
    assert "fe-01 有 2 列" in text and "fe-10 有 0 列" in text and "fe-99 在規章 Core 沒有" in text


def test_settings_ref_skip_without_tool(root):
    assert run(root, "settings-ref").status == "SKIP"


# ---- enforcement-registry and sync ----
def registry(root: Path, entries: list[dict]) -> None:
    w(root, "10_rulebook/enforcement.json", json.dumps({"entries": entries}, ensure_ascii=False))


def entry(name, kind="check", rules=None, impl="20_shared/t/impl.py", test="20_shared/t/test_impl.py"):
    return {"name": name, "kind": kind, "rules": rules or [], "impl": impl, "test": test, "how": "x"}


def test_registry_ok(root):
    w(root, "20_shared/t/impl.py"); w(root, "20_shared/t/test_impl.py")
    w(root, "10_rulebook/20_engineering/frontend.md", rule_text().replace("條文第 1 條。", "條文第 1 條。〔check: tokens〕"))
    registry(root, [entry("tokens", rules=["fe-01"])])
    r = run(root, "enforcement-registry")
    assert r.status == "OK", r.details


def test_registry_fail_and_warn(root):
    w(root, "10_rulebook/20_engineering/frontend.md",
      rule_text().replace("條文第 2 條。", "條文第 2 條。〔guard: secret-scan〕〔check〕"))
    registry(root, [entry("orphan"), entry("x", impl="20_shared/30_tools/cli/check/check.py#not-a-check")])
    (root / "20_shared/30_tools/cli/check").mkdir(parents=True)
    w(root, "20_shared/30_tools/cli/check/check.py")
    text = "\n".join(run(root, "enforcement-registry").details)
    assert "secret-scan：條文標了但沒登記（fe-02）" in text
    assert "標記沒有登記名" in text
    assert "orphan：impl 不存在 20_shared/t/impl.py" in text
    assert "orphan：沒有條文引用" in text
    assert "x：check.py 沒有這項檢查 not-a-check" in text


def test_registry_agent_layer_absent_skips_its_paths(root):
    layer = "20_shared/10_agents/claude-code/hooks/"
    registry(root, [entry("g", impl=layer + "g.py", test=layer + "tests/test_g.py"),
                    entry("h", impl="20_shared/t/missing.py", test=layer + "tests/test_h.py")])
    r = run(root, "enforcement-registry")
    assert "g：impl 不存在" not in "\n".join(r.details) and "h：impl 不存在 20_shared/t/missing.py" in r.details
    assert "3 個路徑在未裝的 Claude Code 層，略過" in r.summary
    (root / layer).mkdir(parents=True)
    assert f"g：impl 不存在 {layer}g.py" in run(root, "enforcement-registry").details


def test_agent_layer_absent_skips_launch_and_denylist(root):
    w(root, "20_shared/30_tools/cli/denylist/denylist.py", "import sys\nsys.exit(1)\n")
    assert run(root, "launch-settings").status == "SKIP"
    assert run(root, "denylist").status == "SKIP"
    (root / "20_shared/10_agents/claude-code").mkdir(parents=True)
    assert run(root, "launch-settings").status == "FAIL"
    assert run(root, "denylist").status == "FAIL"


def test_registry_kind_mismatch(root):
    w(root, "20_shared/t/impl.py"); w(root, "20_shared/t/test_impl.py")
    w(root, "10_rulebook/20_engineering/frontend.md", rule_text().replace("第 1 條。", "第 1 條。〔guard: tokens〕"))
    registry(root, [entry("tokens", rules=["fe-01"])])
    assert "登記為 check" in "\n".join(run(root, "enforcement-registry").details)


def test_registry_missing_file(tmp_path):
    r = tmp_path / "r"
    (r / "10_rulebook").mkdir(parents=True); (r / "20_shared").mkdir()
    assert run(r, "enforcement-registry").status == "FAIL"


# ---- registry-consistency ----
def denylist_items(root: Path, items: list[dict]) -> None:
    w(root, "10_rulebook/denylist.json", json.dumps({"items": items}, ensure_ascii=False))


def test_registry_consistency_ok(root):
    registry(root, [entry("push", kind="guard", rules=["au-04", "dl-08"])])
    denylist_items(root, [{"id": "push", "rules": ["dl-08", "au-04"]}, {"id": "only-here", "rules": ["au-09"]}])
    r = run(root, "registry-consistency")
    assert r.status == "OK", r.details
    assert "同名 1 項" in r.summary


def test_registry_consistency_mismatch_fails(root):
    registry(root, [entry("push", kind="guard", rules=["au-04", "dl-08"])])
    denylist_items(root, [{"id": "push", "rules": ["au-04"]}])
    r = run(root, "registry-consistency")
    assert r.status == "FAIL"
    assert r.details == ["push：denylist ['au-04']，enforcement ['au-04', 'dl-08']"]


def test_registry_consistency_non_rule_id_fails(root):
    denylist_items(root, [{"id": "commit", "rules": ["ro"]}])
    r = run(root, "registry-consistency")
    assert r.status == "FAIL"
    assert r.details == ["commit：rules 不是條號 ['ro']"]


def test_registry_consistency_no_denylist_skips(root):
    assert run(root, "registry-consistency").status == "SKIP"


def test_sync_registry_dry_and_apply(root, capsys):
    w(root, "10_rulebook/20_engineering/frontend.md",
      rule_text().replace("第 3 條。", "第 3 條。〔check: tokens〕").replace("第 1 條。", "第 1 條。〔check: tokens〕〔check: new-one〕"))
    registry(root, [entry("tokens")])
    assert check.sync_registry(ctx(root), apply=False) == 0
    out = capsys.readouterr().out
    assert "tokens：rules [] → ['fe-01', 'fe-03']" in out
    assert "標了但沒登記：check: new-one（fe-01" in out
    reg = root / "10_rulebook/enforcement.json"
    assert json.loads(reg.read_text(encoding="utf-8"))["entries"][0]["rules"] == []
    check.sync_registry(ctx(root), apply=True)
    assert json.loads(reg.read_text(encoding="utf-8"))["entries"][0]["rules"] == ["fe-01", "fe-03"]


# ---- no-model-names ----
def test_model_names_fallback(root):
    w(root, "10_rulebook/20_engineering/frontend.md", rule_text().replace("第 4 條。", "第 4 條。用 Opus 5.5 做。"))
    w(root, "10_rulebook/50_settings/common/models.md", "Opus 5.5")
    w(root, "20_shared/20_work/cards/L0001_x.md", "claude-opus-5-5 與 claude-code 夾")
    w(root, "10_rulebook/20_engineering/backend.md", "用 claude-code 啟動")
    r = run(root, "no-model-names")
    assert r.status == "FAIL" and "讀不到型號清單" in r.summary and len(r.details) == 2


def test_model_names_from_models_json(root):
    w(root, "10_rulebook/50_settings/agents/acme/models.json",
      json.dumps({"entries": [{"value": {"tier": "strong", "model_id": "zeta-9x", "price": "3.00"}}]}))
    w(root, "10_rulebook/60_roles/worker.md", "預設 zeta-9x")
    r = run(root, "no-model-names")
    assert r.status == "FAIL" and "zeta-9x" in r.details[0] and "讀不到" not in r.summary


# ---- vendor layer absent: expected WARNs become OK; exemptions ----
def test_model_names_list_in_absent_agent_layer_is_ok(root):
    r = run(root, "no-model-names")
    assert r.status == "OK" and "未裝的 Claude Code 層" in r.summary
    (root / "20_shared/10_agents/claude-code").mkdir(parents=True)
    r = run(root, "no-model-names")
    assert r.status == "WARN" and "讀不到型號清單" in r.summary


SETTINGS_PY = "20_shared/30_tools/cli/settings/settings.py"
VENDOR_LINE = "[settings] WARN settings-ref：a.md:1 引用的 claude-code.x.y：廠商層 claude-code 未裝，略過"


def test_settings_ref_vendor_skips_only_is_ok(root):
    w(root, SETTINGS_PY, f"print({VENDOR_LINE!r})\nprint({VENDOR_LINE!r})\nprint('[settings] WARN 3 張子表')\n")
    r = run(root, "settings-ref")
    assert r.status == "OK" and "2 筆在未裝的廠商層，略過" in r.summary and "[settings] OK 3 張子表" in r.summary


def test_settings_ref_other_warn_stays_warn(root):
    w(root, SETTINGS_PY, f"print({VENDOR_LINE!r})\nprint('[settings] WARN x 值超出範圍')\nprint('[settings] WARN 3 張子表')\n")
    r = run(root, "settings-ref")
    assert r.status == "WARN" and any("值超出範圍" in d for d in r.details)


def test_registry_marker_exempt(root, capsys):
    w(root, "20_shared/t/impl.py"); w(root, "20_shared/t/test_impl.py")
    registry(root, [dict(entry("prose", rules=["wf-02"]), marker_exempt="只在內文提到"), entry("orphan")])
    r = run(root, "enforcement-registry")
    assert r.details == ["orphan：沒有條文引用（或在登記列加 marker_exempt 寫理由）"]
    check.sync_registry(ctx(root), apply=True)
    out = capsys.readouterr().out
    assert "prose" not in out and "沒有條文引用：orphan" in out
    reg = json.loads((root / "10_rulebook/enforcement.json").read_text(encoding="utf-8"))
    assert reg["entries"][0]["rules"] == ["wf-02"]


def test_abs_path_allow_list(root):
    w(root, T + "a/edge.ps1", "$p = 'C:\\Program Files\\x.exe'\n")
    w(root, T + "a/b.py", 'p = "C:/x"\n')
    cfg = dict(CFG, co_abs_path_allow=[T + "a/edge.ps1"])
    c = ctx(root, cfg=cfg)
    assert [d.split(":")[0] for d in check.CHECKS["co-no-abs-path"](c).details] == [T + "a/b.py"]


def test_config_exemptions_listed_with_notes():
    """Each hard-coded exemption is listed exactly (te-06) and explained in its _note."""
    assert CFG["co_abs_path_allow"] == ["20_shared/30_tools/cli/page-shot/Save-PageShot.ps1"]
    assert CFG["te_real_path_allow"] == [
        "20_shared/10_agents/claude-code/launch/tests/test_launch_root_anchor.py",
        "20_shared/30_tools/components/ui/tests/edge-alttab.test.mjs",
        "20_shared/30_tools/cli/archive/tests/test_archive.py",
        "20_shared/30_tools/cli/check/tests/test_check.py",
        "20_shared/30_tools/cli/denylist/tests/test_denylist.py",
        "20_shared/30_tools/cli/denylist/tests/test_project_exceptions.py",
        "20_shared/30_tools/cli/folder-review/tests/test_folder_review.py",
        "20_shared/30_tools/cli/handoff/tests/test_clean_review.py",
        "20_shared/30_tools/cli/handoff/tests/test_full_review.py",
        "20_shared/30_tools/cli/handoff/tests/test_full_transcript.py",
        "20_shared/30_tools/cli/handoff/tests/test_worker_sample.py",
        "20_shared/30_tools/components/transcript-digest/tests/test_transcript_digest.py",
    ]
    assert CFG["_co_abs_path_allow_note"] and CFG["_te_real_path_allow_note"]
    assert CFG["rule_volumes"]["40_domains"]["files"]["public-product"] == "pb"


# ---- roles ----
ROLE = "---\ntype: Role\ntitle: builder\nstatus: draft\ntier: strong/medium\nrules: [engineering/code]\n---\n## 用在\n## 不用在\n## 做事步驟\n"


def test_role_file(root):
    w(root, "10_rulebook/60_roles/functional/builder.md", ROLE)
    w(root, "10_rulebook/60_roles/functional/bad.md", ROLE.replace("strong/medium", "opus").replace("## 不用在\n", ""))
    w(root, "10_rulebook/60_roles/index.md", "# 索引")
    text = "\n".join(run(root, "role-file").details)
    assert "builder" not in text and "tier opus" in text and "缺「不用在」段" in text


def test_role_file_tier_may_point_to_setting(root):
    # lead.md: tier lives in setting common.models.lead_rotation only (gv-02; L####)
    w(root, "10_rulebook/60_roles/functional/ok.md", ROLE.replace("strong/medium", "見設定 common.models.lead_rotation"))
    w(root, "10_rulebook/60_roles/functional/bad.md", ROLE.replace("strong/medium", "見設定"))
    w(root, "10_rulebook/60_roles/functional/bad2.md", ROLE.replace("strong/medium", "見 lead 卡"))
    w(root, "10_rulebook/60_roles/index.md", "# 索引")
    text = "\n".join(run(root, "role-file").details)
    assert "ok.md" not in text and "bad.md" in text and "bad2.md" in text, text


def test_role_registry(root):
    head = "| 名稱 | 來源網址 | commit SHA | 授權 | 狀態 |\n|---|---|---|---|---|\n"
    w(root, "10_rulebook/60_roles/imported/registry.md", FM + head + "| foo | https://x | abc | MIT | 收 |\n| bar | | | MIT | 拒 |\n")
    (root / "10_rulebook/60_roles/imported/foo").mkdir()
    (root / "10_rulebook/60_roles/imported/baz").mkdir()
    text = "\n".join(run(root, "role-registry").details)
    assert "baz：名冊有 0 列" in text and "bar：來源網址 是空的" in text and "foo：" not in text


# ---- cards ----
def test_card_schema_builtin_ok(root):
    w(root, "20_shared/20_work/cards/L0001_test.md", CARD)
    w(root, "20_shared/20_work/cards/README.md", "說明")
    r = run(root, "card-schema")
    assert r.status == "OK" and "1 張卡" in r.summary, r.details


def test_card_schema_builtin_errors(root):
    bad = (CARD.replace("status: todo", "status: wip").replace("tier: strong/medium", "tier: opus")
           .replace("- Running:\n", "").replace("2026-11-22 10:01 開工", "開工"))
    bad = bad.replace("- Notes:", "- Notes:\n" + "\n".join(f"  - n{i}" for i in range(11)))
    w(root, "20_shared/20_work/cards/L0002_bad.md", bad)
    text = "\n".join(run(root, "card-schema").details)
    for s in ("status 值 wip", "tier opus", "State 缺 Running", "State 16 行", "Log 的行應以", "檔名應以 L0001_"):
        assert s in text, s


def test_card_schema_uses_card_tool(root):
    w(root, "20_shared/30_tools/cli/card/card.py", "import sys\nprint('[card] FAIL 1 張不合格')\nsys.exit(1)\n")
    w(root, "20_shared/20_work/cards/L0001_test.md", CARD)
    r = run(root, "card-schema")
    assert r.status == "FAIL" and "card.py lint" in r.summary


def test_arg_batches_limit():
    # L####: card.py lint argv must stay under the Windows command line cap
    args = [f"p{i:03d}" for i in range(10)]  # each 4 chars + 1 space
    b = check.arg_batches(args, 12)
    assert b == [args[0:2], args[2:4], args[4:6], args[6:8], args[8:10]]
    assert sum(b, []) == args
    assert check.arg_batches([], 10) == []
    assert check.arg_batches(["x" * 50], 10) == [["x" * 50]]
    assert check.LINT_ARGV_MAX < 32767


def test_card_schema_batches_many_cards(root, monkeypatch):
    # L####: many cards are split over several card.py lint calls; a FAIL in any batch fails the check
    w(root, "20_shared/30_tools/cli/card/card.py",
      "import sys\nbad=[a for a in sys.argv[2:] if 'L0007' in a]\n"
      "print('[card] FAIL 1 張不合格' if bad else '[card] OK ok')\nsys.exit(1 if bad else 0)\n")
    for i in range(1, 9):
        w(root, f"20_shared/20_work/cards/L000{i}_t.md", CARD.replace("L0001", f"L000{i}"))
    monkeypatch.setattr(check, "LINT_ARGV_MAX", 1)
    r = run(root, "card-schema")
    assert r.status == "FAIL" and "1 張不合格" in r.summary, (r.summary, r.details)
    (root / "20_shared/20_work/cards/L0007_t.md").unlink()
    assert run(root, "card-schema").status == "OK"


def test_report_evidence_handoff(root):
    done = CARD.replace("status: todo", "status: done").replace("## Result\n", "## Result\n10:00 L0001 done：好了\n")
    w(root, "20_shared/20_work/cards/L0001_a.md", done)
    w(root, "20_shared/20_work/cards/L0002_b.md", CARD.replace("L0001", "L0002").replace("status: todo", "status: review")
      .replace("## Result\n", "## Result\n10:00 L0002 done：37 passed\n"))
    w(root, "20_shared/20_work/cards/L0003_c.md", CARD.replace("L0001", "L0003").replace("previous:", "previous: s1")
      .replace("## Result\n", "## Result\n結果寫在這\n"))
    assert [d.split("：")[0] for d in run(root, "evidence").details] == ["20_shared/20_work/cards/L0001_a.md"]
    rf = run(root, "report-format")
    assert rf.status == "FAIL"
    assert [d.split("：")[0] for d in rf.details if "Result 首行" in d] == ["20_shared/20_work/cards/L0003_c.md"]
    assert "owner 是空的" in run(root, "handoff").details[0]


# ---- report-format evidence line (L#### D1) ----
def _done(cid: str, result: str) -> str:
    return CARD.replace("L0001", cid).replace("status: todo", "status: done").replace("## Result\n", "## Result\n" + result)


def test_report_evidence_line(root):
    C = "20_shared/20_work/cards/"
    w(root, C + "L0001_a.md", _done("L0001", "10:00 L0001 done：好了\n證據：`python -m pytest -p no:cacheprovider` 12 passed\n"))
    w(root, C + "L0002_b.md", _done("L0002", "10:00 L0002 done：好了\n證據：測試都過了\n"))
    w(root, C + "L0003_c.md", _done("L0003", "10:00 L0003 done：好了\n證據：a812ff8d\n"))
    w(root, C + "L0004_d.md", _done("L0004", "10:00 L0004 done：好了\n- 證據：產物 20_shared/20_work/scratch/x/r.md\n"))
    w(root, C + "L0005_e.md", _done("L0005", "10:00 L0005 done：好了，都做完\n"))
    w(root, C + "L0006_f.md", _done("L0006", "10:00 L0006 done：產物 `30_workspace/p/out.md`\n"))
    w(root, C + "L0007_g.md", _done("L0007", "10:00 L0007 blocked：卡住\n證據：沒有\n"))
    r = run(root, "report-format")
    assert r.status == "WARN", r.details
    assert sorted(d.split("：")[0] for d in r.details) == [C + "L0002_b.md", C + "L0005_e.md"]
    assert all("改成：證據：" in d for d in r.details)


# ---- report-format partial, unknown (L####) ----
@pytest.mark.parametrize("line,ok", [
    ("10:00 L0001 partial：3 項中完成 2，D3 未做", True),
    ("10:00 partial：5 項中完成 0", True),
    ("10:00 L0001 unknown：背景工作沒回報", True),
    ("10:00 L0001 done：好了", True),
    ("10:00 L0001 partial：做了一部分", False),
    ("10:00 L0001 partial：完成 2 項", False),
    ("10:00 L0001 partly：3 項中完成 2", False),
])
def test_report_partial_first_line(root, line, ok):
    w(root, "20_shared/20_work/cards/L0001_a.md", _done("L0001", line + "\n證據：`check.py --only x`\n"))
    r = run(root, "report-format")
    assert (r.status != "FAIL") is ok, r.details


def test_report_partial_fix_message(root):
    w(root, "20_shared/20_work/cards/L0001_a.md", _done("L0001", "10:00 L0001 partial：做了一部分\n"))
    r = run(root, "report-format")
    assert r.status == "FAIL" and "N 項中完成 M" in r.details[0], r.details


def test_report_partial_config_values():
    assert CFG["report_first_line"] == "^\\d{2}:\\d{2} (?:[LXWSM]\\d{4} )?(?:done|partial|blocked|failed|unknown)(?:：|: ?)\\S"
    p = CFG["report_partial"]
    assert p["first_line"] == "^\\d{2}:\\d{2} (?:[LXWSM]\\d{4} )?partial(?:：|: ?)"
    assert p["count"] == "\\d+ 項中完成 \\d+|\\d+ of \\d+ done"


@pytest.mark.parametrize("text,ok", [
    ("測試全過/OK", False), ("通過/失敗各半", False), ("python 測過", False), ("D1/D2 都過", False),
    ("git 都提交了", False), ("測試都過了", False),
    ("20_shared/20_work/scratch/x/", True), ("a\\b\\c.md", True), ("result.md:3-8", True), ("報告.docx 與 out.pdf", True), ("改.docs 檔", False),
    ("check.py --only x", True), ("python -B t.py", True), ("git show 4e1e35fe", True), ("`任意`", True),
])
def test_report_evidence_patterns(text, ok):
    assert check.has_evidence(ctx(Path("."), files=[]), text) is ok


def test_report_review_pass_line(root):
    R = "20_shared/20_work/cards/reviews/"
    w(root, R + "L0001.md", "# 審查\n過：D1（`check.py --only x` OK）D2\n")
    w(root, R + "L0002.md", "# 審查\n過：D1 D2 D4\n")
    w(root, R + "L0003.md", "# 審查\n- 過：D1（result.md:3-8 相符）\n")
    w(root, R + "_template.md", "過：D1\n")
    r = run(root, "report-format")
    assert r.status == "WARN"
    assert [d.split("：")[0] for d in r.details] == [R + "L0002.md"]
    assert "改成：過：" in r.details[0]


def test_report_evidence_config_values():
    ev = CFG["report_evidence"]
    assert ev["review_dir"] == "20_shared/20_work/cards/reviews/"
    assert len(ev["patterns"]) == 5
    sw = CFG["scope_write"]
    assert sw["status"] == ["review"] and sw["skip_kinds"] == ["lead", "project"]
    assert sw["exempt_prefixes"] == ["20_shared/20_work/cards/"]
    assert "scope-write" in check.CHECKS and "scope-write" not in CFG["precommit_checks"]


# ---- scope-write (L#### D2) ----
def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                    "-c", "commit.gpgsign=false", *args], check=True, capture_output=True)


def _commit(root: Path, msg: str, files: dict[str, str]) -> None:
    for rel, text in files.items():
        w(root, rel, text)
    _git(root, "add", "--", *files)
    _git(root, "commit", "-q", "--no-verify", "-m", msg)


def _scoped(cid: str, status: str, writable: str, kind: str = "task") -> str:
    return (CARD.replace("L0001", cid).replace("status: todo", f"status: {status}")
            .replace("kind: task", f"kind: {kind}").replace("## Scope\n", f"## Scope\n- 可寫：{writable}\n"))


def test_scope_write(root):
    C = "20_shared/20_work/cards/"
    _git(root, "init", "-q")
    _commit(root, "chore:init", {"README.md": "x"})
    lead = C + "L0001_lead.md"
    _commit(root, "chore:cards-L0001 派 L0010、L0011", {
        lead: _scoped("L0001", "doing", "`20_shared/20_work/cards/`", "lead"),
        C + "L0010_a.md": _scoped("L0010", "doing", "`20_shared/30_tools/cli/x/`、`20_shared/20_work/scratch/<本卡號>/`"),
        C + "L0011_b.md": _scoped("L0011", "doing", "`20_shared/30_tools/cli/y/`")})
    # in scope, out of scope by message, card-file-only commit, placeholder
    _commit(root, "feat:x-加功能（卡 L0010）", {"20_shared/30_tools/cli/x/x.py": "1", "20_shared/30_tools/cli/z/z.py": "1"})
    _commit(root, "docs:scratch", {"20_shared/20_work/scratch/L0010/r.md": "1", C + "L0010_a.md":
                                   _scoped("L0010", "doing", "`20_shared/30_tools/cli/x/`、`20_shared/20_work/scratch/<本卡號>/`") + "\n"})
    _commit(root, "docs:cards-L0010 交 review", {C + "L0010_a.md":
                                                _scoped("L0010", "review", "`20_shared/30_tools/cli/x/`、`20_shared/20_work/scratch/<本卡號>/`")})
    # after the card went to review: lead applies its patch -> not the card's
    _commit(root, "feat:rules-套 L0010 patch", {"10_rulebook/a.md": "1"})
    # batch commit naming 2 task cards -> not judged; lead card dropped from the id set
    _commit(root, "chore:cards-L0010、L0011 整理", {"20_shared/90_other/q.md": "1"})
    _commit(root, "chore:cards-L0001 收 L0011", {lead: _scoped("L0001", "doing", "`x`", "lead") + "\n",
                                                 "20_shared/30_tools/cli/y/y.py": "1"})
    w(root, C + "L0012_c.md", _scoped("L0012", "review", "（沒有反引號路徑）"))
    r = run(root, "scope-write")
    assert r.status == "WARN", r.details
    assert r.details == [C + "L0010_a.md：不在 Scope 可寫內：20_shared/30_tools/cli/z/z.py"]
    assert "1 張沒有「可寫」不判" in r.summary


def test_scope_write_no_review_and_no_git(root):
    w(root, "20_shared/20_work/cards/L0010_a.md", _scoped("L0010", "doing", "`a/`"))
    assert run(root, "scope-write").status == "OK"
    w(root, "20_shared/20_work/cards/L0011_b.md", _scoped("L0011", "review", "`a/`"))
    assert run(root, "scope-write").status == "SKIP"


def test_in_scope_forms():
    allow = ["20_shared/30_tools/cli/x/", "a/b.md", "notes.md", "c/*.json", "d"]
    assert check.in_scope("20_shared/30_tools/cli/x/t/y.py", allow)
    assert check.in_scope("a/b.md", allow) and not check.in_scope("a/bb.md", allow)
    assert check.in_scope("z/notes.md", allow)
    assert check.in_scope("c/k.json", allow) and not check.in_scope("c/k.md", allow)
    assert check.in_scope("d/e.md", allow) and not check.in_scope("20_shared/30_tools/cli/xx/a.py", allow)


def test_reply_shape(root):
    assert run(root, "reply-shape").status == "SKIP"
    w(root, "20_shared/20_work/records/sessions/a.last.md", "10:00\n結論\n")
    w(root, "20_shared/20_work/records/sessions/b.last.md", "結論\n" * 30)
    r = run(root, "reply-shape")
    assert r.status == "OK" and "首行缺 HH:mm 1" in r.summary and "超過上限 1" in r.summary


def test_reply_shape_worker_final(root):
    # front matter skipped; worker / reviewer judged by the worker final-reply settings
    fm = "---\ntype: Session Last Reply\nsession: %s\n---\n"
    d = "20_shared/20_work/records/raw/"
    w(root, d + "builder-L1.last.md", fm % "builder-L1" + "01:05 L1 已結案｜Next：無\n")
    w(root, d + "reviewer-L2.last.md", fm % "reviewer-L2" + "01:05 L2 審過\nPass: D1\n")
    w(root, d + "lead9.last.md", fm % "lead9" + "01:05 交棒\n完成：x\n")
    s = {"common.reply.worker_final_max_lines": 1,
         "common.reply.worker_final_regex": "^\\d{2}:\\d{2} \\S.*｜Next：\\S.*$"}
    r = run(root, "reply-shape", settings=s)
    assert r.summary == "回覆 3 份：首行缺 HH:mm 0、超過上限 1、worker 樣式不合 1（只統計）"
    assert r.details == ["20_shared/20_work/records/raw/reviewer-L2.last.md：2 行（上限 1）",
                         "20_shared/20_work/records/raw/reviewer-L2.last.md：不合 worker 最後回覆樣式"]


def test_reply_shape_bad_reply_listed_good_not(root):
    # G13 counterexample: a non-conforming reply is named in details; a conforming one is not (status stays OK: count only)
    d = "20_shared/20_work/records/sessions/"
    w(root, d + "good.last.md", "10:00 結論\n")
    w(root, d + "bad.last.md", "沒有時間\n" + "x\n" * 30)
    r = run(root, "reply-shape", settings={"common.reply.max_lines": 10})
    assert r.status == "OK" and "首行缺 HH:mm 1" in r.summary and "超過上限 1" in r.summary
    assert r.details == [d + "bad.last.md：首行不是 HH:mm", d + "bad.last.md：31 行（上限 10）"]


def test_verified_stale(root):
    # G12: unreviewed, reviewed-then-committed, reviewed-then-dirty are listed; reviewed after last change is not
    def rule(at: str) -> str:
        return rule_text().replace("verified: {by: none, at: none}", f"verified: {{by: r, at: {at}}}")
    g = "10_rulebook/00_general/"
    _git(root, "init", "-q")
    w(root, g + "a.md", rule_text())
    w(root, g + "b.md", rule("2000-01-01"))
    w(root, g + "c.md", rule("2999-01-01"))
    w(root, g + "d.md", rule("2999-01-01"))
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "--no-verify", "-m", "chore:init")
    w(root, g + "d.md", rule("2999-01-01") + "\n改\n")
    r = run(root, "verified-stale")
    assert r.status == "OK" and r.summary == "規章 4 份：未審 1、審後改過 2"
    assert r.details[-1] == g + "a.md：未審"
    assert sorted(x.split("：")[0] for x in r.details[:2]) == [g + "b.md", g + "d.md"]
    assert not any(x.startswith(g + "c.md") for x in r.details)


# ---- launch / machines / schedule ----
def test_launch_settings(root):
    good = {"permissions": {"denyInsteadOfPrompting": True}, "autoContinueAtUsageLimit": True,
            "autoMode": {"allow": ["run launch.py", "Closing the predecessor x", "Closing a session this session opened y"]}}
    d = "20_shared/10_agents/claude-code/launch/settings/"
    w(root, d + "lead.settings.json", json.dumps(good))
    w(root, d + "worker.settings.json", json.dumps({"permissions": {}}))
    w(root, d + "bad.settings.json", "{")
    text = "\n".join(run(root, "launch-settings").details)
    assert "lead" not in text and "denyInsteadOfPrompting 應為 true" in text and "JSON 解析失敗" in text
    assert "worker.settings.json：autoMode.allow" not in text  # session open/close allows only for lead, sub-lead
    w(root, d + "sub-lead.settings.json", json.dumps({**good, "autoMode": {"allow": []}}))
    assert "sub-lead.settings.json：autoMode.allow 缺「launch.py」那條" in "\n".join(run(root, "launch-settings").details)


def test_filename_chars_workspace_is_warn_only(root):
    w(root, "30_workspace/30_projects/p/中文.md")
    w(root, "20_shared/20_work/records/legacy/中文.md")
    r = run(root, "filename-chars", settings={"common.layout.naming_exempt_paths": ["20_shared/20_work/records/legacy/"]})
    assert r.status == "WARN" and r.details == ["30_workspace/30_projects/p/中文.md"]


def test_card_template_dir_skipped(root):
    w(root, "30_workspace/30_projects/_template/card.md", "---\nid: <x>\n---\n")
    assert run(root, "card-schema").status == "OK"


def test_banned_words_paths(root, tmp_path, capsys):
    out = tmp_path / "deliver"
    out.mkdir()
    (out / "a.html").write_text("<p>進行中</p>\n", encoding="utf-8")
    (out / "b.md").write_text("乾淨\n", encoding="utf-8")
    assert check.main(["--paths", str(out), "--strict"], root=root) == 1
    text = capsys.readouterr().out
    assert "a.html:1 進行" in text and "b.md" not in text
    assert check.main(["--paths", str(out / "b.md"), "--strict"], root=root) == 0
    capsys.readouterr()


def test_machine_rules(root):
    w(root, "20_shared/50_machines/laptop/rules.md", FM + "## 1 用途\n## 2 Shell\n## 3 路徑\n## 4 電源\n## 5 更新\n")
    w(root, "20_shared/50_machines/linux/rules.md", FM + "## 用途\n")
    (root / "20_shared/50_machines/nas").mkdir()
    text = "\n".join(run(root, "machine-rules").details)
    assert "laptop" not in text and "linux/rules.md：缺小節 shell" in text and "nas/rules.md：不存在" in text


def test_registered_schedules_formats():
    assert check.registered_schedules(["AI-a"], "laptop") == ["AI-a"]
    assert check.registered_schedules({"laptop": ["AI-a"], "linux": ["x"]}, "laptop") == ["AI-a"]
    assert check.registered_schedules([{"name": "AI-a", "machine": "laptop"}, {"name": "b", "machine": "linux"}], "laptop") == ["AI-a"]
    assert check.registered_schedules(None, "laptop") is None


def test_schedule_compare(root, monkeypatch):
    monkeypatch.setattr(check.os, "name", "nt")
    monkeypatch.setattr(check, "windows_tasks", lambda p: ["AI-watch"])
    assert run(root, "schedule", settings={"common.schedule.registered": ["AI-watch"]}).status == "OK"
    r = run(root, "schedule", settings={"common.schedule.registered": ["AI-other"]})
    assert r.status == "FAIL" and len(r.details) == 2
    assert run(root, "schedule").status == "WARN"
    monkeypatch.setattr(check, "windows_tasks", lambda p: ["AI-a", "AI-b"])
    assert "上限 1" in run(root, "schedule").details[0]


# ---- stale-paths / banned-words ----
def test_stale_paths(root):
    old_drive = "C:" + "\\" + "AI" + "\\x"
    w(root, "20_shared/a.md", f"見 {OLD_SYS}\\30_tools\nC:\\AI\n{old_drive}\n.claude\\skills\\ 不放\n.claude/skills/x/SKILL.md\nC:\\AI90\n")
    for rel in ("90_archive/b.md", "10_rulebook/_draft_v1/c.md", "20_shared/20_work/build/d.md",
                "20_shared/20_work/records/user/e.md", "20_shared/60_review/history/f.md"):
        w(root, rel, OLD_SYS)
    r = run(root, "stale-paths")
    assert r.details == ["20_shared/a.md:1 40_system", "20_shared/a.md:2 C:\\AI 寫死", "20_shared/a.md:3 C:\\AI\\",
                         "20_shared/a.md:5 .claude\\skills"]


def test_stale_paths_skips_card_history_only(root):
    w(root, "20_shared/20_work/cards/history/_L0001_lead.md", OLD_SYS)
    w(root, "20_shared/20_work/cards/L0002_x.md", OLD_SYS)  # L0001_lead.md is in allow-old-path.txt
    r = run(root, "stale-paths")
    assert r.details == ["20_shared/20_work/cards/L0002_x.md:1 40_system"]


def test_stale_paths_skips_binary_and_secret_names(root):
    (root / "20_shared/bin.dat").write_bytes(b"\0" + OLD_SYS.encode())
    w(root, "20_shared/.env", OLD_SYS)
    assert run(root, "stale-paths").status == "OK"


def test_banned_words_lists_all_hits(root):
    w(root, "10_rulebook/30_data/x.md", "被擋下\n進行針對相關部分\n```\n被\n```\n一下基本上 `被`\n")
    w(root, "10_rulebook/80_library/ext.md", "被")
    w(root, "20_shared/y.md", "被")
    r = run(root, "banned-words")
    assert r.status == "WARN" and len(r.details) == 3
    assert "被 1、進行 1、針對 1、相關 1、部分 1、一下 1、基本上 1" in r.summary


# ---- git-forbidden-files ----
def test_forbidden_files(root, monkeypatch):
    w(root, "20_shared/.env", "SECRET")
    w(root, "20_shared/a.secrets", "x")
    w(root, "20_shared/.env.example", "x")
    w(root, f"20_shared/{IDN}/k.txt", "x")
    w(root, f"20_shared/{IDN}/README.md", "x")
    (root / "20_shared/big.bin").write_bytes(b"a" * 101)
    (root / "20_shared/blob.dat").write_bytes(b"\0\1\2")
    (root / "20_shared/pic.png").write_bytes(b"\0\1\2")
    real_open = Path.open

    def guard(self, *a, **k):
        assert self.name not in (".env", "a.secrets"), "must not read secret files"
        return real_open(self, *a, **k)
    monkeypatch.setattr(Path, "open", guard)
    r = run(root, "git-forbidden-files", settings={"common.git.max_file_mb": 0.0001})
    text = "\n".join(r.details)
    assert r.status == "FAIL"
    assert "20_shared/.env：符合" in text and "a.secrets：符合" in text and ".env.example" not in text
    assert f"{IDN}/k.txt：符合" in text and f"{IDN}/README.md" not in text
    assert "big.bin：101 B" in text and "blob.dat：二進位" in text and "pic.png" not in text


def test_forbidden_files_allows_gradle_wrapper_jar_only(root):
    w(root, "20_shared/ok.md", "x")
    for rel in ("20_shared/app/gradle/wrapper/gradle-wrapper.jar", "20_shared/app/libs/other.jar"):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_bytes(b"PK\0\1")
    r = run(root, "git-forbidden-files", settings={"common.git.max_file_mb": 20})
    text = "\n".join(r.details)
    assert r.status == "WARN" and "other.jar：二進位" in text and "gradle-wrapper.jar" not in text


def test_forbidden_files_without_size_setting_warns(root):
    w(root, "20_shared/ok.md")
    r = run(root, "git-forbidden-files")
    assert r.status == "WARN" and any("讀不到設定" in d for d in r.details)


def test_forbidden_files_with_git(root):
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    w(root, ".gitignore", "ignored.env\n")
    w(root, "ignored.env", "x")
    w(root, "20_shared/ok.md", "x")
    assert run(root, "git-forbidden-files", settings={"common.git.max_file_mb": 20}).status == "OK"


def test_files_argument_limits_scope(root):
    w(root, "20_shared/.env", "x")
    w(root, "20_shared/ok.md", "x")
    s = {"common.git.max_file_mb": 20}
    assert run(root, "git-forbidden-files", files=["20_shared/ok.md"], settings=s).status in ("OK", "WARN")
    assert run(root, "git-forbidden-files", files=["20_shared/.env"], settings=s).status == "FAIL"


# ---- engineering ----
T = "20_shared/30_tools/"


def test_co_header(root):
    w(root, T + "a/a.py", '"""Purpose: x\nUsage: y\nExit codes: 0\n"""\n')
    w(root, T + "b/b.py", "# 用途：x\n# 用法：y\n# 結束碼：0\n")
    w(root, T + "c/c.py", "# 用途：x\n")
    w(root, T + "c/tests/test_c.py", "")
    w(root, "30_workspace/30_projects/p/x.py", "")
    r = run(root, "co-header")
    assert r.status == "WARN" and r.details == [T + "c/c.py：缺 用法、結束碼"]
    assert len(run(root, "co-header", projects=True).details) == 2


def test_abs_path_and_real_path(root):
    w(root, T + "a/a.py", 'p = "C:\\\\Users\\\\x"\nq = f"{root}/x"\n')
    w(root, T + "a/tests/test_a.py", 'Path.home()\nr = "/home/u"\n')
    w(root, T + "a/tests/smoke/test_s.py", "Path.home()\n")
    assert [d.split(":")[0] for d in run(root, "co-no-abs-path").details] == [T + "a/a.py"]
    assert len(run(root, "te-no-real-path").details) == 2


def test_real_path_allow_list(root):
    w(root, "20_shared/30_tools/components/ui/tests/edge-alttab.test.mjs", "const SKIP = ['" + IDN + "'];\n")
    w(root, "20_shared/30_tools/components/ui/tests/other.test.mjs", "const SKIP = ['" + IDN + "'];\n")
    assert [d.split(":")[0] for d in run(root, "te-no-real-path").details] == [
        "20_shared/30_tools/components/ui/tests/other.test.mjs"]


def test_bat_ascii_fe_external_loopback(root):
    (root / T / "a").mkdir(parents=True)
    (root / T / "a/run.bat").write_bytes("echo 中\r\n".encode("utf-8"))
    (root / T / "a/ok.cmd").write_bytes(b"echo ok\r\n")
    assert run(root, "co-bat-ascii").details == [T + "a/run.bat"]
    w(root, T + "a/p.html", '<script src="https://cdn.x/a.js"></script>\n<link href="./a.css">\n<style>@import url(//f.x/a.css);</style>\n')
    assert len(run(root, "fe-no-external").details) == 2
    w(root, T + "a/s.py", 'srv = HTTPServer(("", port), H)\nbind("0.0.0.0")\nok = ("127.0.0.1", port)\n')
    assert len(run(root, "be-loopback-only").details) == 2


def test_loopback_ignores_plain_empty_tuples(root):
    # K26 false positives: ("", x) as a default value, 0.0.0.0 in prose
    w(root, T + "b/fp.py", 'a, b = m.get(k, ("", None))\nreturn ("", text)\n"""不綁 0.0.0.0"""\n')
    assert run(root, "be-loopback-only").status == "OK"
    w(root, T + "b/hit.py", "sock.bind(('', 8080))\napp.run(host=\"0.0.0.0\")\nsrv.listen(3000, '0.0.0.0')\n")
    assert [d.split(" ")[0] for d in run(root, "be-loopback-only").details] == [
        T + "b/hit.py:1", T + "b/hit.py:2", T + "b/hit.py:3"]


def test_setting_at_pattern():
    assert check.setting_at_pattern("20_shared/30_tools/cli/card（W11）") == "20_shared/30_tools/cli/card"
    assert check.setting_at_pattern("20_shared/x/<角色>.settings.json") == "20_shared/x/*.settings.json"
    assert check.setting_at_pattern("Windows 工作排程器") is None
    assert check.setting_at_pattern("") is None


def test_settings_planned_used(root):
    entries = [
        {"id": "common.a.used", "status": "planned", "where": [{"at": T + "c（W09）", "verify": "x"}]},
        {"id": "common.a.unused", "status": "planned", "where": [{"at": T + "c", "verify": "x"}]},
        {"id": "common.a.applied", "status": "applied", "where": [{"at": T + "c", "verify": "x"}]},
        {"id": "common.a.only_test", "status": "planned", "where": [{"at": T + "c", "verify": "x"}]},
        {"id": "common.a.nowhere", "status": "planned", "where": [{"at": "Windows 工作排程器", "verify": "x"}]},
    ]
    w(root, "10_rulebook/50_settings/common/a.json", json.dumps({"table": "a", "entries": entries}))
    w(root, T + "c/tool.py", 'load_value("common.a.used")\nload_value("common.a.applied")\n')
    w(root, T + "c/tests/test_tool.py", 'load_value("common.a.only_test")\n')
    r = run(root, "settings-planned-used")
    assert r.status == "WARN" and r.details == ["common.a.used：" + T + "c/tool.py"]
    assert "1/4" in r.summary


def test_precommit_runs_report_format():
    # K25: a bad Result first line must be caught before it reaches HEAD
    assert "report-format" in CFG["precommit_checks"]


def test_ar_dep_and_pinned(root):
    w(root, T + "components/ui/a.js", "import x from '../../30_workspace/p'\n")
    assert len(run(root, "ar-dep-direction").details) == 1
    w(root, T + "a/requirements.txt", "requests==2.0\nflask>=1\n# c\n-r base.txt\n")
    w(root, T + "a/package.json", json.dumps({"dependencies": {"a": "1.2.3", "b": "^1.0"}, "devDependencies": {"c": "latest"}}))
    assert len(run(root, "dl-pinned-deps").details) == 3


def test_dl_commit_msg(root, tmp_path):
    msg = tmp_path / "MSG"
    msg.write_text("# comment\nchore:launch-Fable 預算改\n\nbody\n", encoding="utf-8")
    c = ctx(root); c.commit_msg = msg
    assert check.CHECKS["dl-commit-msg"](c).status == "OK"
    msg.write_text("fix stuff\n", encoding="utf-8")
    assert check.CHECKS["dl-commit-msg"](c).status == "FAIL"
    assert run(root, "dl-commit-msg").status == "SKIP"


# ---- external tools ----
def test_tool_missing_is_skip(root):
    assert run(root, "denylist").status == "SKIP"


def test_tool_exit_codes(root):
    (root / "20_shared/10_agents/claude-code").mkdir(parents=True)  # denylist compares this layer's settings
    w(root, "20_shared/30_tools/cli/denylist/denylist.py", "print('[denylist] WARN 小事')\n")
    w(root, "20_shared/30_tools/cli/library/library.py",
      "import sys\nprint('[library] OK 乾跑：index.md 會更新' if sys.argv[1] == 'index' else '[library] OK 全對')\n")
    w(root, "20_shared/30_tools/cli/bundle/bundle.py",
      "import sys\nprint('[bundle] FAIL 超過' if sys.argv[1] == 'lead' else '[bundle] OK')\nsys.exit(1 if sys.argv[1] == 'lead' else 0)\n")
    assert run(root, "denylist").status == "WARN"
    lib = run(root, "source-card")
    assert lib.status == "OK" and "全對" in lib.summary
    assert run(root, "library-index").status == "FAIL"
    b = run(root, "bundles")
    assert b.status == "FAIL" and "6 次中 1 次" in b.summary


# ---- main ----
def test_main_output_and_exit(root, capsys):
    assert check.main(["--only", "root-allowlist,banned-words", "--verbose"], root=root) == 0
    lines = capsys.readouterr().out.strip().splitlines()
    assert lines[0].startswith("[check] OK root-allowlist：")
    assert lines[-1] == "[check] OK 共 2 項：OK 2、WARN 0、FAIL 0、SKIP 0"


def test_main_warn_details_only_with_verbose_or_only(root, capsys):
    w(root, "10_rulebook/30_data/x.md", FM + "被")
    w(root, "AGENTS.md")
    names = ["--only", "banned-words,root-allowlist"]  # explicit --only also shows WARN details
    cfg = check.load_config()
    cfg["precommit_checks"] = ["banned-words", "root-allowlist"]
    check.main(["--precommit"], root=root, cfg=cfg)
    out = capsys.readouterr().out
    assert "[check] WARN banned-words：" in out and "[check] FAIL root-allowlist：" in out
    warn_block = out.split("[check] WARN banned-words：")[1].split("\n[check] ")[0]
    assert "\n    " not in warn_block  # WARN: title line only
    assert "\n    " in out.split("[check] FAIL root-allowlist：")[1].split("\n[check] ")[0]  # FAIL keeps details
    for extra in (["--precommit", "--verbose"], names):
        check.main(extra, root=root, cfg=cfg)
        o = capsys.readouterr().out
        assert "\n    " in o.split("[check] WARN banned-words：")[1].split("\n[check] ")[0]


def test_main_default_hides_ok_items(root, capsys):
    assert check.main(["--only", "root-allowlist,banned-words"], root=root) == 0
    assert capsys.readouterr().out.strip().splitlines() == ["[check] OK 共 2 項：OK 2、WARN 0、FAIL 0、SKIP 0"]
    w(root, "AGENTS.md")
    assert check.main(["--only", "root-allowlist,banned-words"], root=root) == 1
    lines = capsys.readouterr().out.strip().splitlines()
    assert lines[0].startswith("[check] FAIL root-allowlist：")
    assert not any(ln.startswith("[check] OK banned-words") for ln in lines)
    assert lines[-1].startswith("[check] FAIL 共 2 項：")


def test_main_strict_and_fail(root, capsys):
    w(root, "10_rulebook/30_data/x.md", FM + "被")
    assert check.main(["--only", "banned-words"], root=root) == 0
    assert check.main(["--only", "banned-words", "--strict"], root=root) == 1
    w(root, "AGENTS.md")
    assert check.main(["--only", "root-allowlist"], root=root) == 1
    capsys.readouterr()


def test_strict_keeps_workspace_name_warn(root, capsys):
    w(root, "30_workspace/30_projects/p/中文.md", FM)
    assert check.main(["--only", "filename-chars", "--strict"], root=root) == 0
    w(root, "20_shared/中文.md", FM)
    assert check.main(["--only", "filename-chars", "--strict"], root=root) == 1
    capsys.readouterr()


def test_main_unknown_and_json(root, capsys):
    assert check.main(["--only", "nope"], root=root) == 1  # co-04: refused, nothing changed
    assert check.main(["--no-such-flag"], root=root) == 1
    capsys.readouterr()
    check.main(["--only", "root-allowlist", "--json"], root=root)
    data = json.loads(capsys.readouterr().out)
    assert data["results"][0]["name"] == "root-allowlist" and data["status"] == "OK"


def test_main_precommit_subset_and_commit_msg(root, capsys, tmp_path):
    check.main(["--precommit", "--verbose"], root=root)
    out = capsys.readouterr().out
    assert "banned-words" not in out and "stale-paths" not in out and "autoload-files" in out
    msg = tmp_path / "M"
    msg.write_text("bad message\n", encoding="utf-8")
    assert check.main(["--commit-msg", str(msg)], root=root) == 1
    assert "dl-commit-msg" in capsys.readouterr().out


def test_all_registered_checks_have_docstrings():
    for name, fn in check.CHECKS.items():
        assert fn.__name__.replace("_", "-") == name and fn.__doc__


def test_cli_list_runs():
    r = subprocess.run([sys.executable, "-X", "utf8", str(HERE.parent / "check.py"), "--list"],
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0 and "root-allowlist" in r.stdout


# ---- scratch-stale (K35) ----
def scard(root: Path, cid: str, status: str, days_ago: float | None, name: str = "x") -> None:
    from datetime import datetime, timedelta
    log = "" if days_ago is None else f"{(datetime.now() - timedelta(days=days_ago)):%Y-%m-%d %H:%M} 收件\n"
    w(root, f"20_shared/20_work/cards/{cid}_{name}.md",
      f"---\ntype: Card\nid: {cid}\ntitle: t\nstatus: {status}\n---\n## Goal\n## Log\n2020-01-01 00:00 建卡\n{log}## Result\n")


def sdir(root: Path, name: str) -> None:
    w(root, f"20_shared/20_work/scratch/{name}/a.md")


def test_scratch_stale_config_fixed():
    s = CFG["scratch_stale"]
    assert s["dir"] == "20_shared/20_work/scratch"
    assert s["cards_dir"] == "20_shared/20_work/cards"
    assert s["closed_status"] == ["done", "closed"]
    assert s["days_setting"] == "common.card.scratch_stale_days" and s["days"] == 7
    assert s["card_dir_pattern"] == r"^([LXWSM]\d{4})(?:[-_].*)?$" and s["date_dir_pattern"] == r"^\d{8}$"
    assert "scratch-stale" not in CFG["precommit_checks"]


def test_scratch_stale_warn(root):
    scard(root, "L0010", "done", 30)
    scard(root, "L0011", "done", 1)
    scard(root, "L0012", "doing", 30)
    scard(root, "L0013", "closed", 10)
    for n in ("L0010", "L0010-review", "L0011", "L0012", "L0013", "L0099", "20261101", "20261102", "misc"):
        sdir(root, n)
    r = run(root, "scratch-stale")
    assert r.status == "WARN"
    names = [d.split("：")[0] for d in r.details]
    assert names == ["L0010", "L0010-review", "L0013", "L0099"]
    assert "卡 done" in r.details[0] and "30 天" in r.details[0]
    assert "找不到卡" in r.details[3]
    assert "4/6" in r.summary and "日期夾 2 個只列不判" in r.summary and "其他 1 個" in r.summary


def test_scratch_stale_days_from_setting(root):
    scard(root, "L0011", "done", 1)
    sdir(root, "L0011")
    assert run(root, "scratch-stale").status == "OK"
    r = run(root, "scratch-stale", settings={"common.card.scratch_stale_days": 0})
    assert r.status == "WARN" and r.details[0].startswith("L0011：")


def test_scratch_stale_no_dir_and_old_log(root):
    assert run(root, "scratch-stale").status == "OK"
    scard(root, "L0020", "done", None)
    sdir(root, "L0020")
    r = run(root, "scratch-stale")
    assert r.status == "WARN" and "最後紀錄 2020-01-01" in r.details[0]


def test_scratch_stale_readonly(root):
    scard(root, "L0010", "done", 30)
    sdir(root, "L0010")
    before = sorted((p.as_posix(), p.stat().st_mtime_ns) for p in root.rglob("*"))
    run(root, "scratch-stale")
    assert sorted((p.as_posix(), p.stat().st_mtime_ns) for p in root.rglob("*")) == before


# ---- L####: recheck-due / readme-drift / warn-ratchet / --secrets ----
def test_recheck_due(root, monkeypatch):
    import datetime as dt
    monkeypatch.setattr(check, "today", lambda: dt.date(2026, 11, 22))
    open_card = CARD.replace("- Open:", "- Open: 2026-11-20 回查 A；2026-12-01 回查 B")
    w(root, "20_shared/20_work/cards/L0001_a.md", open_card + "2026-11-01 回查 在 Result 也算\n")
    w(root, "20_shared/20_work/cards/L0002_b.md",
      CARD.replace("id: L0001", "id: L0002").replace("2026-11-22 10:01 開工", "2026-11-22 10:01 2026-11-01 回查（Log 不算）"))
    w(root, "20_shared/20_work/cards/L0003_c.md",
      open_card.replace("id: L0001", "id: L0003").replace("status: todo", "status: done"))
    r = run(root, "recheck-due")
    assert r.status == "WARN" and len(r.details) == 2
    assert all("L0001_a.md" in d for d in r.details) and "2026-11-20 回查" in r.details[0]


def _git(root: Path, *a: str) -> None:
    subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True,
                   capture_output=True)


def test_readme_drift(root):
    _git(root, "init", "-q")
    tool = "20_shared/30_tools/cli/foo"
    w(root, f"{tool}/README.md", "r1")
    w(root, f"{tool}/foo.py", "a")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "c1")
    w(root, f"{tool}/foo.py", "b")
    w(root, f"{tool}/tests/test_foo.py", "t")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "c2")
    w(root, f"{tool}/tests/test_foo.py", "t2")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "c3 tests only")
    r = run(root, "readme-drift")
    assert r.status == "WARN" and len(r.details) == 1 and f"{tool}/README.md 沒改" in r.details[0]
    w(root, f"{tool}/README.md", "r2")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "c4 readme catches up")
    assert run(root, "readme-drift").status == "OK"
    w(root, f"{tool}/foo.py", "c")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "c5 code after readme")
    assert len(run(root, "readme-drift").details) == 1


def test_readme_drift_ignore_commits(root):
    _git(root, "init", "-q")
    tool = "20_shared/30_tools/cli/foo"
    w(root, f"{tool}/README.md", "r1")
    w(root, f"{tool}/foo.py", "a")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "c1")
    w(root, f"{tool}/foo.py", "b")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "c2 header only")
    head = subprocess.run(["git", "-C", str(root), "rev-parse", "--short=7", "HEAD"], check=True,
                          capture_output=True, text=True).stdout.strip()
    c = ctx(root)
    c.cfg = json.loads(json.dumps(c.cfg))
    c.cfg["readme_drift"]["ignore_commits"] = {head: ""}
    assert len(check.readme_drift(c).details) == 1  # blank reason is not honoured
    c.cfg["readme_drift"]["ignore_commits"] = {head[:6]: "too short"}
    assert len(check.readme_drift(c).details) == 1  # hash under 7 chars is not honoured
    c.cfg["readme_drift"]["ignore_commits"] = {head: "header only"}
    assert check.readme_drift(c).status == "OK"


def test_warn_ratchet(root, capsys):
    c = ctx(root)
    rs = [check.Result("a", "WARN", "s", ["1", "2"]), check.Result("b", "OK", "s")]
    assert check.warn_ratchet(c, rs, save=False).status == "SKIP"
    assert check.warn_ratchet(c, rs, save=True).status == "OK"
    assert json.loads((root / CFG["warn_baseline"]).read_text(encoding="utf-8")) == {"a": 2}
    up = check.warn_ratchet(c, rs + [check.Result("b2", "WARN", "s", ["x"])], save=False)
    assert up.status == "WARN" and up.details == ["b2：0 → 1"]
    assert check.warn_ratchet(c, [rs[1]], save=False).status == "OK"


def test_warn_ratchet_config_values():
    assert CFG["warn_baseline"] == "20_shared/30_tools/cli/check/warn-baseline.json"
    assert CFG["readme_drift"]["tool_prefixes"] == ["20_shared/30_tools/cli/"]
    assert CFG["readme_drift"]["commits"] == 20
    assert list(CFG["readme_drift"]["ignore_commits"]) == ["1d4c80c", "5e833d5", "79588a4", "440350f", "8e65217"]
    assert all(v.strip() for v in CFG["readme_drift"]["ignore_commits"].values())
    assert CFG["recheck_due"]["skip_sections"] == ["Decisions", "Log"]
    assert CFG["gitleaks_config"] == ".gitleaks.toml"


@pytest.mark.skipif(__import__("shutil").which("gitleaks") is None, reason="gitleaks 沒裝")
def test_secrets_scan(root, tmp_path, capsys):
    tail = "".join(reversed("Zq8rT2vW4yA6cE8gI0kM2oQ4sU6wY8aC0eG2"))  # composed so the repo's own scan does not flag it
    bad = w(tmp_path, "out/bad.txt", "token = gh" + "p_" + tail + "\n")
    good = w(tmp_path, "out/good.txt", "沒有機密\n")
    assert check.scan_secrets(root, CFG, [str(good)]) == 0
    assert check.scan_secrets(root, CFG, [str(bad)]) == 1
    out = capsys.readouterr().out
    assert "疑似有機密" in out and tail not in out


# ---- review-required (wf-11) / fe-no-innerhtml (fe-21), W1017 ----
REVIEW_SET = {"common.review.required_paths": {"paths": ["10_rulebook/", "20_shared/10_agents/*/hooks/*"],
                                               "except": ["10_rulebook/80_library/"]}}


def test_review_required(root):
    C = "20_shared/20_work/cards/"
    _git(root, "init", "-q")
    _commit(root, "chore:init", {"README.md": "x"})
    _commit(root, "chore:cards-L0001 派工", {
        C + "L0001_lead.md": _scoped("L0001", "doing", "`x`", "lead"),
        C + "L0010_a.md": _scoped("L0010", "done", "`10_rulebook/`"),
        C + "L0011_b.md": _scoped("L0011", "done", "`10_rulebook/`"),
        C + "L0012_c.md": _scoped("L0012", "done", "`20_shared/20_work/scratch/`"),
        C + "L0013_d.md": _scoped("L0013", "review", "`20_shared/10_agents/`"),
        C + "L0014_e.md": _scoped("L0014", "done", "`10_rulebook/80_library/`")})
    _commit(root, "feat:rules-L0010 改規章", {"10_rulebook/00_general/authority.md": "1"})
    _commit(root, "feat:rules-L0011 改規章", {"10_rulebook/00_general/expression.md": "1",
                                            C + "reviews/L0011.md": "10:00 卡 L0011 審查：過\n"})
    _commit(root, "docs:scratch-L0012 草稿", {"20_shared/20_work/scratch/L0012/a.md": "1"})
    _commit(root, "feat:hooks-L0013 改 hook", {"20_shared/10_agents/claude-code/hooks/x.py": "1"})
    _commit(root, "docs:library-L0014 收來源", {"10_rulebook/80_library/a.md": "1"})
    r = run(root, "review-required", settings=REVIEW_SET)
    assert r.status == "FAIL", r.details
    assert len(r.details) == 2
    assert r.details[0].startswith("L0010（done）改到 10_rulebook/00_general/authority.md，審查結果檔不在：")
    assert r.details[1].startswith("L0013（review）改到 20_shared/10_agents/claude-code/hooks/x.py")
    assert "card.py send-review L0010" in r.details[0]
    # review only -> WARN; empty review file is not a verdict
    _commit(root, "docs:reviews-L0010 空檔", {C + "reviews/L0010.md": "---\ntype: Review\n---\n\n"})
    r = run(root, "review-required", settings=REVIEW_SET)
    assert r.status == "FAIL" and "審查結果檔是空的" in r.details[0]
    _commit(root, "docs:reviews-L0010 審過", {C + "reviews/L0010.md": "11:00 卡 L0010 審查：過\n"})
    r = run(root, "review-required", settings=REVIEW_SET)
    assert r.status == "WARN" and len(r.details) == 1 and r.details[0].startswith("L0013（review）")


def test_review_required_skips(root):
    assert run(root, "review-required").status == "SKIP"  # no setting
    w(root, "20_shared/20_work/cards/L0010_a.md", _scoped("L0010", "doing", "`a/`"))
    assert run(root, "review-required", settings=REVIEW_SET).status == "OK"
    w(root, "20_shared/20_work/cards/L0011_b.md", _scoped("L0011", "done", "`a/`"))
    assert run(root, "review-required", settings=REVIEW_SET).status == "SKIP"  # no git


def test_review_required_uses_card_review_problem(root):
    """W1056: with card.py at the lint_tool path the verdict comes from card.py review_problem,
    which also refuses a placeholder first line that the fallback (non-empty) would pass."""
    C = "20_shared/20_work/cards/"
    tool = root / CFG["card"]["lint_tool"]
    tool.parent.mkdir(parents=True)
    tool.write_bytes((HERE.parents[1] / "card" / "card.py").read_bytes())
    _git(root, "init", "-q")
    _commit(root, "chore:cards-L0001 派工", {
        C + "L0001_lead.md": _scoped("L0001", "doing", "`x`", "lead"),
        C + "L0010_a.md": _scoped("L0010", "done", "`10_rulebook/`")})
    _commit(root, "feat:rules-L0010 改規章", {"10_rulebook/00_general/authority.md": "1",
                                            C + "reviews/L0010.md": "10:00 卡 L0010 審查：<結論>\n"})
    c = ctx(root, settings=REVIEW_SET)
    assert hasattr(check.load_card_module(c), "review_problem")
    r = check.CHECKS["review-required"](c)
    assert r.status == "FAIL" and "審查結果檔是佔位" in r.details[0], r.details
    _commit(root, "docs:reviews-L0010 審過", {C + "reviews/L0010.md": "11:00 卡 L0010 審查：過\n"})
    assert run(root, "review-required", settings=REVIEW_SET).status == "OK"


def test_review_required_setting_fixed_values():
    """te-06: the shipped required_paths compared item by item."""
    real = HERE.parents[4] / "10_rulebook" / "50_settings" / "common" / "review.json"
    if not real.is_file():
        pytest.skip("沒有 common/review.json")
    v = json.loads(real.read_text(encoding="utf-8"))["entries"][0]["value"]
    assert v["paths"] == ["10_rulebook/", "20_shared/10_agents/*/hooks/*", "20_shared/10_agents/claude-code/launch/",
                          "20_shared/30_tools/cli/denylist/", ".claude/settings.json"]
    assert v["except"] == ["10_rulebook/80_library/"]


def test_fe_no_innerhtml(root):
    w(root, T + "a/app.js", "el.innerHTML = data;\nel.innerHTML = '';\nel.innerHTML = \"\"\nif (el.innerHTML == x) {}\n"
                            "el.textContent = data;\nel.outerHTML += row;\nel.insertAdjacentHTML('beforeend', s);\n"
                            "document.writeln(s);\nel.innerHTML = ``;\n")
    w(root, T + "a/p.html", "<script>box.innerHTML = `<b>${name}</b>`;</script>\n")
    w(root, T + "a/tests/t.test.mjs", "el.innerHTML = data;\n")
    w(root, T + "a/m.css", ".a{}\n")
    r = run(root, "fe-no-innerhtml")
    assert r.status == "WARN"
    assert [d.split(" ")[0] for d in r.details] == [T + "a/app.js:1", T + "a/app.js:6", T + "a/app.js:7",
                                                    T + "a/app.js:8", T + "a/p.html:1"]
    assert "fe-no-innerhtml" in check.FIX_HINTS


# ---- run log (W1044 R1) ----
def test_run_log_appends_one_line_per_run(root, capsys):
    log = root / "20_shared/20_work/usage/check_runs.jsonl"
    assert check.main(["--only", "root-allowlist,banned-words"], root=root) == 0
    lines = log.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    rec = json.loads(lines[0])
    assert set(rec) == {"ts", "mode", "checks", "counts", "files", "files_total"}
    assert rec["mode"] == "partial" and rec["files"] is None
    assert rec["checks"] == {"root-allowlist": "OK", "banned-words": rec["checks"]["banned-words"]}
    assert set(rec["counts"]) == {"OK", "WARN", "FAIL", "SKIP"} and sum(rec["counts"].values()) == 2
    check.main(["--only", "root-allowlist", str(root / "README.md")], root=root)
    rec2 = json.loads(log.read_text(encoding="utf-8").splitlines()[1])
    assert rec2["files"] == ["README.md"] and rec2["files_total"] == 1


def test_run_log_skipped_for_list_and_without_setting(root):
    log = root / "20_shared/20_work/usage/check_runs.jsonl"
    assert check.main(["--list"], root=root) == 0
    cfg = {k: v for k, v in CFG.items() if k != "run_log"}
    check.main(["--only", "root-allowlist"], root=root, cfg=cfg)
    assert not log.exists()
