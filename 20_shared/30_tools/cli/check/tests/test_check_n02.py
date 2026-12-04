"""Card L####: report-format Result line limit (B2), test-deletions (B3), evidence path with line suffix (D6 a)."""
from __future__ import annotations

from test_check import CARD, CFG, _commit, _git, check, root, run, w  # noqa: F401

C = "20_shared/20_work/cards/"


def _card(cid: str, status: str, result: str) -> str:
    return CARD.replace("L0001", cid).replace("status: todo", f"status: {status}").replace("## Result\n", "## Result\n" + result)


def test_report_format_result_line_limit(root):
    ok = "10:00 L0001 done：好了\n證據：`check.py` a812ff8d\n" + "".join(f"沒做或做不到：{i}\n" for i in range(4))
    w(root, C + "L0001_a.md", _card("L0001", "done", ok))
    w(root, C + "L0002_b.md", _card("L0002", "done", ok.replace("L0001", "L0002") + "多 1 行\n"))
    r = run(root, "report-format")
    assert r.status == "WARN", r.details
    assert r.details == [C + "L0002_b.md：Result 7 行，上限 6 行。長的寫檔，Result 只寫路徑"]
    r = run(root, "report-format", settings={"common.reply.report_max_lines": 7})
    assert r.status == "OK", r.details


def test_report_format_limit_config_values():
    ev = CFG["report_evidence"]
    assert (ev["max_lines_setting"], ev["max_lines"]) == ("common.reply.report_max_lines", 6)
    assert CFG["test_deletions"]["status"] == ["review"]


def test_evidence_path_with_line_suffix(root):
    w(root, "20_shared/x/a.md", "x")
    w(root, C + "L0001_a.md", _card("L0001", "review", "10:00 L0001 done：見 `20_shared/x/a.md:3-8`、`20_shared/x/a.md:12`\n"))
    w(root, C + "L0002_b.md", _card("L0002", "review", "10:00 L0002 done：見 `20_shared/x/none.md:3`\n"))
    assert [d.split("：")[0] for d in run(root, "evidence").details] == [C + "L0002_b.md"]


def test_deleted_test_lines_parse():
    diff = ("diff --git a/t/tests/test_a.py b/t/tests/test_a.py\n--- a/t/tests/test_a.py\n+++ b/t/tests/test_a.py\n"
            "@@ -3,2 +3,0 @@\n-    assert x == 1\n-    y = 2\n"
            "diff --git a/t/tests/test_b.py b/t/tests/test_b.py\n--- a/t/tests/test_b.py\n+++ /dev/null\n"
            "@@ -1 +0,0 @@\n-def test_b(): pass\n"
            "diff --git a/t/a.py b/t/a.py\n--- a/t/a.py\n+++ b/t/a.py\n@@ -1 +0,0 @@\n-assert 1\n")
    assert check.deleted_test_lines(diff, __import__("re").compile(CFG["test_deletions"]["assert_line"])) == [
        "t/tests/test_a.py 刪：assert x == 1", "t/tests/test_b.py 整檔刪除"]


def test_test_deletions(root):
    _git(root, "init", "-q")
    _commit(root, "chore:init", {"README.md": "x", "t/tests/test_a.py": "def test_a():\n    assert 1\n    assert 2\n",
                                 "t/tests/test_b.py": "def test_b():\n    assert 1\n"})
    _commit(root, "feat:t-改（卡 L0010）", {"t/tests/test_a.py": "def test_a():\n    assert 1\n", "t/a.py": "1"})
    _git(root, "rm", "-q", "t/tests/test_b.py")
    _git(root, "commit", "-q", "--no-verify", "-m", "test:t-刪（卡 L0010）")
    _commit(root, "docs:cards-L0010 交 review", {C + "L0010_a.md": _card("L0010", "review", "")})
    r = run(root, "test-deletions")
    assert r.status == "WARN", r.details
    assert [d.split(" ", 1)[1] for d in r.details] == ["t/tests/test_b.py 整檔刪除", "t/tests/test_a.py 刪：assert 2"]
    w(root, C + "L0010_a.md", _card("L0010", "done", ""))
    assert run(root, "test-deletions").status == "OK"
