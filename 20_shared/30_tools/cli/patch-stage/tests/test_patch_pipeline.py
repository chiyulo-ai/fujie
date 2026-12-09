"""patch_stage.py pipeline tests (status, check --ledger, apply, revert): throwaway git repo in tmp_path."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("patch_stage_pipe", HERE.parent / "patch_stage.py")
ps = importlib.util.module_from_spec(SPEC)
sys.modules["patch_stage_pipe"] = ps
SPEC.loader.exec_module(ps)

RULE = "10_rulebook/a.md"
NOW = "2026-12-09 21:00"
SETTINGS = "20_shared/30_tools/cli/settings/settings.py"
# fake settings check: fails when the rule file says "bad" (stands in for status/implements errors)
SETTINGS_SRC = ("import sys, pathlib\n"
                "root = pathlib.Path(__file__).resolve().parents[4]\n"
                "sys.exit(1 if 'bad' in (root / '10_rulebook/a.md').read_text() else 0)\n")
AUTH_CARD = """---
id: L9001
status: doing
---
## Decisions
2026-12-09 20:32 使用者 20:31：全套。使用者授權：改規章，限套 p1.patch、p2.patch（至 2026-12-10 12:00）
2026-12-09 20:27 使用者授權：改規章，限套 p1.patch（至卡 W9002 結案）
2026-12-09 18:00 使用者授權：改規章（至抽查修好為止）
2026-12-08 10:00 使用者授權：改規章（至 2026-12-09 12:00）
2026-12-09 19:00 使用者授權：改設定（至 2026-12-10 12:00）
2026-12-09 19:00 使用者授權：改規章（至 2026-12-10 12:00）
## Log
2026-12-09 20:00 建卡
"""


def git(root: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                          check=True, capture_output=True).stdout.decode()


def card(root: Path, cid: str, status: str = "doing") -> Path:
    p = root / ps.CARDS_REL / f"{cid}_x.md"
    p.write_text(f"---\nid: {cid}\nstatus: {status}\n---\n## Log\n2026-12-09 20:00 建卡\n\n## Result\n",
                 encoding="utf-8", newline="\n")
    return p


def make_patch(root: Path, name: str, old: str, new: str) -> str:
    f = root / RULE
    keep = f.read_bytes()
    f.write_bytes(keep.replace(old.encode(), new.encode()))
    diff = subprocess.run(["git", "-C", str(root), "diff", "--binary", "--", RULE], capture_output=True).stdout
    f.write_bytes(keep)
    rel = f"patches/{name}.patch"
    (root / rel).write_bytes(diff)
    return rel


@pytest.fixture
def root(tmp_path: Path) -> Path:
    r = tmp_path / "root"
    for d in ("10_rulebook", ps.CARDS_REL + "/reviews", "20_shared/20_work/scratch", "patches",
              str(Path(SETTINGS).parent)):
        (r / d).mkdir(parents=True, exist_ok=True)
    (r / RULE).write_bytes(b"one\ntwo\nthree\nfour\nfive\nsix\nseven\n")
    (r / SETTINGS).write_text(SETTINGS_SRC, encoding="utf-8", newline="\n")
    (r / ".gitignore").write_bytes(b"20_shared/20_work/scratch/*\n")
    (r / ".gitattributes").write_bytes(b"* -text\n")
    (r / ps.CARDS_REL / "L9001_lead.md").write_text(AUTH_CARD, encoding="utf-8", newline="\n")
    card(r, "W9001")
    card(r, "W9002", "review")
    for c in ("W9001",):
        # newest round on top; older rounds and quotes further down must not count
        (r / ps.CARDS_REL / "reviews" / f"{c}.md").write_text(
            "---\ntype: Review\n---\n20:20 card W9001 Review: Pass（第 2 輪）\n第 1 輪：20:00 card W9001 Review: 1 to fix\n",
            encoding="utf-8")
    git(r, "init", "-q")
    git(r, "config", "user.name", "t")
    git(r, "config", "user.email", "t@t")
    git(r, "add", "-A")
    git(r, "commit", "-q", "-m", "init")
    return r


def entry(name: str, file: str, **kw) -> dict:
    e = {"name": name, "file": file, "card": "W9001",
         "auth": {"card": "L9001", "at": "2026-12-09 20:32"}, "status": "authorized", "commit": "", "verify": []}
    e.update(kw)
    return e


def ledger(root: Path, *entries: dict) -> Path:
    p = root / "patches" / "ledger.json"
    p.write_text(json.dumps({"patches": list(entries)}, ensure_ascii=False), encoding="utf-8")
    return p


def run(root: Path, *args: str) -> int:
    return ps.main(["--root", str(root), *args, "--now", NOW])


def head(root: Path) -> str:
    return git(root, "rev-parse", "HEAD").strip()


def worktrees(root: Path) -> int:
    return git(root, "worktree", "list").count("\n")


# ---- status ----

def test_status_lists_review_and_auth(root, capsys):
    p1 = make_patch(root, "p1", "two", "TWO")
    led = ledger(root, entry("p1", p1), entry("p3", p1, auth={}), entry("old", p1, status="superseded", superseded_by="p1"))
    assert run(root, "status", "--ledger", str(led)) == 0
    out = capsys.readouterr().out
    assert "OK 1. p1｜authorized｜卡 W9001｜審查" in out and "首行結論 Pass" in out and "至 2026-12-10 12:00" in out
    assert "WARN 2. p3" in out and "沒有授權行" in out
    assert "OK 3. old｜superseded" in out and "被 p1 取代" in out


def test_ledger_bad_status_refused(root):
    led = ledger(root, entry("p1", "patches/x.patch", status="done"))
    assert run(root, "status", "--ledger", str(led)) == 1


# ---- check --ledger ----

def test_check_stacks_in_order_and_runs_settings_on_clean_copy(root, capsys):
    p1 = make_patch(root, "p1", "two", "TWO")
    p2 = make_patch(root, "p2", "six", "SIX")
    led = ledger(root, entry("p1", p1, verify=["python -c \"print('v1')\""]), entry("p2", p2))
    (root / "dirty.txt").write_text("untracked in real tree\n")
    before, n = head(root), worktrees(root)
    assert run(root, "check", "--ledger", str(led)) == 0
    out = capsys.readouterr().out
    assert "p1 疊套過（第 1 份）" in out and "p2 疊套過（第 2 份）" in out
    assert "驗法過" in out and "settings.py check" in out and "順序 p1、p2" in out
    assert head(root) == before and worktrees(root) == n
    assert (root / RULE).read_bytes() == b"one\ntwo\nthree\nfour\nfive\nsix\nseven\n"


def test_check_reports_stack_conflict(root, capsys):
    p1 = make_patch(root, "p1", "two", "TWO")
    p2 = make_patch(root, "p2", "two", "Two")
    led = ledger(root, entry("p1", p1), entry("p2", p2))
    assert run(root, "check", "--ledger", str(led)) == 1
    out = capsys.readouterr().out
    assert "p2 疊在 p1 上套不進" in out and "與 p1 衝突" in out


def test_check_catches_settings_failure_after_apply(root, capsys):
    # each patch alone passes --check, settings check only fails on the applied tree
    p1 = make_patch(root, "p1", "two", "bad")
    led = ledger(root, entry("p1", p1))
    assert ps.main(["--root", str(root), "check", str(root / p1)]) == 0
    assert run(root, "check", "--ledger", str(led)) == 1
    assert "驗法不過" in capsys.readouterr().out


def test_check_skips_closed_entries(root, capsys):
    p1 = make_patch(root, "p1", "two", "TWO")
    led = ledger(root, entry("p1", p1, status="applied"), entry("p0", p1, status="superseded"))
    assert run(root, "check", "--ledger", str(led)) == 0
    assert "沒有待套" in capsys.readouterr().out


# ---- apply ----

def test_apply_dry_run_changes_nothing(root, capsys):
    p1 = make_patch(root, "p1", "two", "TWO")
    led = ledger(root, entry("p1", p1))
    raw, before = led.read_bytes(), head(root)
    assert run(root, "apply", "--ledger", str(led), "p1") == 0
    assert "乾跑" in capsys.readouterr().out
    assert head(root) == before and led.read_bytes() == raw and b"TWO" not in (root / RULE).read_bytes()


def test_apply_commits_writes_ledger_and_card_log(root, capsys):
    p1 = make_patch(root, "p1", "two", "TWO")
    led = ledger(root, entry("p1", p1, verify=["python -c \"print('ok')\""]))
    before = head(root)
    assert run(root, "apply", "--ledger", str(led), "p1", "--apply") == 0
    assert head(root) != before
    assert git(root, "show", "--name-only", "--format=%s", "HEAD").split() == ["chore:patch-p1", "套用（W9001）", RULE]
    e = json.loads(led.read_text(encoding="utf-8"))["patches"][0]
    assert e["status"] == "applied" and e["commit"] and e["applied_at"] == NOW
    log = (root / ps.CARDS_REL / "W9001_x.md").read_text(encoding="utf-8")
    assert f"{NOW} patch-stage 套 p1.patch，commit {e['commit']}\n\n## Result" in log


def test_apply_verify_failure_restores_tree(root, capsys):
    p1 = make_patch(root, "p1", "two", "bad")
    led = ledger(root, entry("p1", p1))
    raw, before = led.read_bytes(), head(root)
    assert run(root, "apply", "--ledger", str(led), "p1", "--apply") == 2
    assert "已撤回" in capsys.readouterr().out
    assert head(root) == before and led.read_bytes() == raw
    assert git(root, "status", "--porcelain", "--", RULE) == ""


@pytest.mark.parametrize("auth,why", [
    ({}, "沒有授權行"),
    ({"card": "L9001", "at": "2026-12-08 10:00"}, "已於 2026-12-09 12:00 到期"),
    ({"card": "L9001", "at": "2026-12-09 18:00"}, "到期寫法認不得"),
    ({"card": "L9001", "at": "2026-12-09 20:27"}, "限套清單沒有 p2.patch"),
    ({"card": "L9001", "at": "2026-12-09 09:99"}, "沒有 2026-12-09 09:99 的使用者授權行"),
    ({"card": "L9999", "at": "2026-12-09 20:32"}, "找不到授權卡"),
    ({"card": "W9002", "at": "2026-12-09 20:32"}, "不是 lead 卡（L 開頭）"),
    ({"card": "L9001", "at": "2026-12-09 19:00"}, "有 2 行使用者授權，清冊 auth 要加 line"),
    ({"card": "L9001", "at": "2026-12-09 19:00", "line": 6}, "（第 6 行）"),
])
def test_apply_refuses_without_valid_auth(root, capsys, auth, why):
    p2 = make_patch(root, "p2", "two", "TWO")
    led = ledger(root, entry("p2", p2, auth=auth))
    raw, before = led.read_bytes(), head(root)
    assert run(root, "apply", "--ledger", str(led), "p2", "--apply") == 1
    out = capsys.readouterr().out
    assert "FAIL" in out and why in out and "程式不代替使用者同意" in out
    assert head(root) == before and led.read_bytes() == raw and b"TWO" not in (root / RULE).read_bytes()


def test_auth_until_card_closed(root):
    p1 = make_patch(root, "p1", "two", "TWO")
    e = entry("p1", p1, auth={"card": "L9001", "at": "2026-12-09 20:27"})
    from datetime import datetime
    assert ps.auth_result(root, e, datetime(2026, 12, 9, 21))[0] is True  # W9002 in review
    card(root, "W9002", "done")
    ok, why = ps.auth_result(root, e, datetime(2026, 12, 9, 21))
    assert not ok and "已 done" in why


def test_apply_commit_failure_restores_tree(root, capsys):
    p1 = make_patch(root, "p1", "two", "TWO")
    led = ledger(root, entry("p1", p1))
    hook = root / ".git" / "hooks" / "pre-commit"
    hook.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8", newline="\n")
    hook.chmod(0o755)
    raw, before = led.read_bytes(), head(root)
    assert run(root, "apply", "--ledger", str(led), "p1", "--apply") == 2
    assert "已撤回" in capsys.readouterr().out
    assert head(root) == before and led.read_bytes() == raw
    assert git(root, "status", "--porcelain", "--", RULE) == ""


def test_apply_same_minute_auth_by_line(root, capsys):
    p2 = make_patch(root, "p2", "two", "TWO")
    led = ledger(root, entry("p2", p2, auth={"card": "L9001", "at": "2026-12-09 19:00", "line": 11}))
    assert run(root, "apply", "--ledger", str(led), "p2") == 0
    assert "至 2026-12-10 12:00" in capsys.readouterr().out


@pytest.mark.parametrize("text,why", [
    ("---\ntype: Review\n---\n20:55 card W9001 Review: 3 to fix\nPass: D3 引用 20:20 card W9001 Review: Pass\n", "首行結論 3 to fix"),
    ("20:55 card W9001 Review: Pass｜2 to fix\n", "首行結論 2 to fix"),
    ("20:55 card W9099 Review: Pass\n", "首行是卡 W9099 的結論"),
    ("審查中\n20:55 card W9001 Review: Pass\n", "首行不是"),
])
def test_apply_refuses_unreviewed(root, capsys, text, why):
    p1 = make_patch(root, "p1", "two", "TWO")
    (root / ps.CARDS_REL / "reviews" / "W9001.md").write_text(text, encoding="utf-8")
    led = ledger(root, entry("p1", p1))
    assert run(root, "apply", "--ledger", str(led), "p1", "--apply") == 1
    out = capsys.readouterr().out
    assert "未審過" in out and why in out and b"TWO" not in (root / RULE).read_bytes()


def test_review_pass_zero_to_fix_accepted(root):
    (root / ps.CARDS_REL / "reviews" / "W9001.md").write_text("20:55 card W9001 Review: Pass｜0 to fix\n", encoding="utf-8")
    assert ps.review_result(root, entry("p1", "patches/p1.patch"))[0] is True


def test_review_path_not_taken_from_ledger(root, capsys):
    # ledger is worker-writable: pointing review at any file holding "Pass" must not open the gate
    p1 = make_patch(root, "p1", "two", "TWO")
    (root / "patches" / "fake.md").write_text("20:55 card W9001 Review: Pass\n", encoding="utf-8")
    (root / ps.CARDS_REL / "reviews" / "W9001.md").unlink()
    led = ledger(root, entry("p1", p1, review="patches/fake.md"))
    assert run(root, "apply", "--ledger", str(led), "p1", "--apply") == 1
    assert "只認 20_shared/20_work/cards/reviews/W9001.md" in capsys.readouterr().out
    led = ledger(root, entry("p1", p1))
    assert run(root, "apply", "--ledger", str(led), "p1", "--apply") == 1
    assert "沒有審查結果檔" in capsys.readouterr().out


def test_apply_dry_run_prints_verify_in_full(root, capsys):
    p1 = make_patch(root, "p1", "two", "TWO")
    cmd = "python -c \"print('verify-full-text')\""
    led = ledger(root, entry("p1", p1, verify=[cmd]))
    assert run(root, "apply", "--ledger", str(led), "p1") == 0
    out = capsys.readouterr().out
    assert f"驗法 1（清冊由 worker 可寫，先看再 --apply）：{cmd}" in out
    assert f"驗法 2（清冊由 worker 可寫，先看再 --apply）：python {SETTINGS} check" in out


def test_apply_undo_incomplete_names_leftover(root, capsys):
    # verify rewrites a file the patch covers, so git apply -R cannot undo; exit 2 must say what is left
    p1 = make_patch(root, "p1", "two", "TWO")
    cmd = "python -c \"open('10_rulebook/a.md','w').write('zzz'); raise SystemExit(1)\""
    led = ledger(root, entry("p1", p1, verify=[cmd]))
    before = head(root)
    assert run(root, "apply", "--ledger", str(led), "p1", "--apply") == 2
    out = capsys.readouterr().out
    assert "撤回套不完全" in out and RULE in out and "已撤回" not in out
    assert head(root) == before


def test_apply_refuses_dirty_target_and_applied(root, capsys):
    p1 = make_patch(root, "p1", "two", "TWO")
    led = ledger(root, entry("p1", p1))
    (root / RULE).write_bytes(b"one\ntwo\nthree\nfour\nfive\nsix\nseven\nlocal\n")
    assert run(root, "apply", "--ledger", str(led), "p1", "--apply") == 1
    assert "未提交改動" in capsys.readouterr().out
    led = ledger(root, entry("p1", p1, status="applied"))
    assert run(root, "apply", "--ledger", str(led), "p1", "--apply") == 1


# ---- revert ----

def test_revert_after_apply(root, capsys):
    p1 = make_patch(root, "p1", "two", "TWO")
    led = ledger(root, entry("p1", p1))
    assert run(root, "apply", "--ledger", str(led), "p1", "--apply") == 0
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "ledger")
    assert run(root, "revert", "--ledger", str(led), "p1") == 0  # dry run
    assert b"TWO" in (root / RULE).read_bytes()
    assert run(root, "revert", "--ledger", str(led), "p1", "--apply") == 0
    assert (root / RULE).read_bytes() == b"one\ntwo\nthree\nfour\nfive\nsix\nseven\n"
    e = json.loads(led.read_text(encoding="utf-8"))["patches"][0]
    assert e["status"] == "reverted" and e["revert_commit"]
    assert git(root, "log", "-1", "--format=%s").strip() == "chore:patch-p1 還原（W9001）"


def test_revert_refuses_unapplied(root):
    p1 = make_patch(root, "p1", "two", "TWO")
    led = ledger(root, entry("p1", p1))
    assert run(root, "revert", "--ledger", str(led), "p1", "--apply") == 1


def test_pipeline_constants():
    assert ps.STATUSES == ("submitted", "reviewed", "authorized", "applied", "reverted", "superseded")
    assert ps.PENDING == ("submitted", "reviewed", "authorized")
    assert ps.CLOSED_CARD == ("done", "cancelled")
    assert ps.CARDS_REL == "20_shared/20_work/cards"
    assert ps.SETTINGS_CHECK == "20_shared/30_tools/cli/settings/settings.py"
    assert ps.CHECK_WORK_REL == "20_shared/20_work/scratch/patch-stage"
