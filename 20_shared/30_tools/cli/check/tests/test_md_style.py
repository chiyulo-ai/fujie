"""check.py md-body / path-sep tests: fake root in tmp_path, never the real tree."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("check_md_style", HERE.parent / "check.py")
check = importlib.util.module_from_spec(SPEC)
sys.modules["check_md_style"] = check
SPEC.loader.exec_module(check)
CFG = check.load_config()
FM = "---\ntype: Note\ntitle: t\nstatus: draft\n---\n"
BS = "\\"


def w(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8", newline="\n")


@pytest.fixture
def root(tmp_path: Path) -> Path:
    r = tmp_path / "root"
    for d in ("10_rulebook", "20_shared", "30_workspace", "90_archive"):
        (r / d).mkdir(parents=True)
    return r


def run(root: Path, name: str, files=None):
    return check.CHECKS[name](check.Ctx(root, CFG, files))


def test_md_body_flags(root):
    w(root, "10_rulebook/a.md", FM + "# A\n\n#### 跳\n\n# 再一個\n\n* 星\n+ 加\n- 好\n\n* * *\n```\n# 碼內不算\n* x\n```\n")
    r = run(root, "md-body")
    assert r.status == "WARN"
    assert r.details == ["10_rulebook/a.md:8 標題跳級（# → ####）", "10_rulebook/a.md:10 第 2 個 # 標題",
                         "10_rulebook/a.md:12 清單用 *，應用 -", "10_rulebook/a.md:13 清單用 +，應用 -"]


def test_md_body_template_starts_at_h2_and_scope(root):
    w(root, "20_shared/20_work/cards/L0001_x.md", FM + "## Goal\n### 細\n- a\n")
    w(root, "10_rulebook/b.md", FM + "### 從三級起\n")
    w(root, "30_workspace/30_projects/10_g/p/notes.md", "* 專案資料不看\n")
    w(root, "20_shared/60_review/history/old.md", "# a\n# b\n")
    r = run(root, "md-body")
    assert r.details == ["10_rulebook/b.md:6 標題跳級（開頭 → ###）"]


def test_path_sep(root):
    w(root, "10_rulebook/c.md", FM + f"見 `20_shared{BS}30_tools{BS}x.py`\n好 `20_shared/30_tools/x.py`\n"
       f"`20_shared/20_work{BS}scratch`\n`80_library{BS}external` 非倉頂\n```\n20_shared{BS}a\n```\n")
    w(root, "20_shared/20_work/cards/L0002_y.md", f"20_shared{BS}x 歷史檔\n")
    w(root, "20_shared/a/README.md", FM + f"C:{BS}repo{BS}20_shared{BS}b\n")
    r = run(root, "path-sep")
    assert r.status == "WARN"
    assert r.details == [f"10_rulebook/c.md:6 20_shared{BS}30_tools{BS}", f"10_rulebook/c.md:8 20_shared/20_work{BS}",
                         f"20_shared/a/README.md:6 20_shared{BS}"]


def test_given_files_only(root):
    w(root, "10_rulebook/d.md", FM + "* x\n")
    w(root, "10_rulebook/e.md", FM + "# ok\n")
    assert run(root, "md-body", ["10_rulebook/e.md"]).status == "OK"


def git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                   check=True, capture_output=True)


def test_changed_files_only_with_git(root):
    w(root, "10_rulebook/old.md", FM + "* 舊檔\n")
    w(root, "10_rulebook/mod.md", FM + "# ok\n")
    git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "init")
    w(root, "10_rulebook/mod.md", FM + "+ 改過\n")
    w(root, "10_rulebook/new.md", FM + f"20_shared{BS}n\n")
    assert run(root, "md-body").details == ["10_rulebook/mod.md:6 清單用 +，應用 -"]
    assert run(root, "path-sep").details == [f"10_rulebook/new.md:6 20_shared{BS}"]


def test_warn_only_and_ratchet_skip(root):
    w(root, "10_rulebook/f.md", FM + "* x\n")
    res = [run(root, "md-body"), check.Result("x", "WARN", "s", ["a"])]
    assert check.warn_counts(res, CFG["warn_ratchet_skip"]) == {"x": 1}


def test_fixed_config_values():
    assert CFG["path_sep"]["path_heads"] == ["10_rulebook", "20_shared", "30_workspace", "90_archive"]
    assert CFG["path_sep"]["skip_prefixes"] == ["20_shared/20_work/cards/"]
    assert CFG["warn_ratchet_skip"] == ["md-body", "path-sep"]
    assert CFG["strict_keep_warn"] == ["filename-chars", "no-model-names", "md-body", "path-sep"]
    assert "md-body" not in CFG["precommit_checks"] and "path-sep" not in CFG["precommit_checks"]


def test_strict_keeps_warn(root, capsys):
    w(root, "10_rulebook/g.md", FM + "* x\n")
    assert check.main(["--strict", "--only", "md-body,path-sep"], root=root, cfg=json.loads(json.dumps(CFG))) == 0
    assert "WARN md-body" in capsys.readouterr().out
