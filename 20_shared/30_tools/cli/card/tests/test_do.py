import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import card  # noqa: E402
import card_do  # noqa: E402


def git(root, *args):
    r = subprocess.run(["git", *args], cwd=root, capture_output=True)
    return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")


@pytest.fixture()
def root(tmp_path, monkeypatch):
    (tmp_path / "10_rulebook").mkdir()
    (tmp_path / "20_shared" / "20_work" / "cards" / "reviews").mkdir(parents=True)
    monkeypatch.setenv("AI_MACHINE", "testbox")
    monkeypatch.delenv("AI_ROOT", raising=False)
    monkeypatch.chdir(tmp_path)
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "user.email", "t@example.invalid")
    git(tmp_path, "config", "user.name", "t")
    git(tmp_path, "config", "core.hooksPath", ".git/hooks")
    return tmp_path


EVIDENCE_OK = "done: 交件\n證據：abc1234；1 passed"


def run(root, *args):
    return card.main(["--root", str(root), *args])


def new_task(root):
    assert run(root, "new", "--kind", "task", "--title", "測試", "--name", "t1", "--apply") == 0
    p = sorted(card.cards_dir(root).glob("*_t1.md"))[0]
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "init:x-y")
    return p


def head_count(root):
    return int(git(root, "rev-list", "--count", "HEAD")[1].strip())


def test_dry_run_writes_nothing(root, capsys):
    p = new_task(root)
    before = p.read_bytes()
    assert run(root, "do", p.stem.split("_")[0], "--now", "x", "--log", "y", "--commit", "docs:cards-z") == 0
    assert "乾跑" in capsys.readouterr().out
    assert p.read_bytes() == before
    assert head_count(root) == 1


def test_one_call_edits_and_commits(root, capsys):
    p = new_task(root)
    cid = p.stem.split("_")[0]
    card.edit_card(p, lambda ct: ct.set_head("status", "doing"), True)  # wf-02: review comes from doing
    other = root / "20_shared" / "other.txt"
    other.write_text("staged by another session\n", encoding="utf-8")
    git(root, "add", "--", "20_shared/other.txt")
    out_f = root / "20_shared" / "20_work" / "out.txt"
    out_f.write_text("產物\n", encoding="utf-8")
    rc = run(root, "do", cid, "--now", "做完 D2", "--next", "收件", "--status", "review", "--log", "交件",
             "--decision", "使用者：照做", "--result", EVIDENCE_OK,
             "--add", "20_shared/20_work/out.txt", "--commit", "docs:cards-交件",
             "--body", "trailer: x", "--apply")
    assert rc == 0, capsys.readouterr().out
    c = card.read_card(p)
    assert c["head"]["status"] == "review"
    assert c["state"]["Now"] == "做完 D2" and c["state"]["Next"] == "收件"
    assert card.log_lines(c)[-1][1] == "交件"
    assert "使用者：照做" in c["sections"]["Decisions"]
    assert head_count(root) == 2
    files = git(root, "show", "--name-only", "--format=", "HEAD")[1].split()
    assert sorted(files) == sorted([str(p.relative_to(root)).replace("\\", "/"), "20_shared/20_work/out.txt"])
    assert "20_shared/other.txt" in git(root, "diff", "--cached", "--name-only")[1]  # other session's file untouched
    assert "trailer: x" in git(root, "log", "-1", "--format=%B")[1]
    assert "已提交" in capsys.readouterr().out


def test_add_takes_several_paths_per_flag():
    """L####: lead<N> `accept --add a b c` was rejected as unrecognized arguments, then retyped."""
    ap = card.build_parser()
    for cmd in (["do", "L0001"], ["accept", "L0001", "--verdict", "ok"]):
        a = ap.parse_args([*cmd, "--add", "a", "b", "--add", "c", "--commit", "x:y-z"])
        assert a.add == ["a", "b", "c"] and a.commit == "x:y-z"


def test_one_add_with_two_paths_commits_both(root, capsys):
    p = new_task(root)
    for n in ("a.txt", "b.txt"):
        (root / "20_shared" / n).write_text(n + "\n", encoding="utf-8")
    rc = run(root, "do", p.stem.split("_")[0], "--log", "x", "--add", "20_shared/a.txt", "20_shared/b.txt",
             "--commit", "docs:cards-x", "--apply")
    assert rc == 0, capsys.readouterr().out
    files = git(root, "show", "--name-only", "--format=", "HEAD")[1].split()
    assert "20_shared/a.txt" in files and "20_shared/b.txt" in files


def test_relative_adds_noted_in_one_line(root, capsys, monkeypatch):
    """Card L####: co-06 note is 1 line for all relative --add paths, not 1 per file."""
    monkeypatch.chdir(root)
    p = new_task(root)
    for n in ("a.txt", "b.txt", "c.txt"):
        (root / "20_shared" / n).write_text(n + "\n", encoding="utf-8")
    capsys.readouterr()
    rc = run(root, "do", p.stem.split("_")[0], "--log", "x", "--add", "20_shared/a.txt", "20_shared/b.txt",
             str(root / "20_shared" / "c.txt"), "--commit", "docs:cards-x", "--apply")
    o = capsys.readouterr().out
    assert rc == 0, o
    notes = [ln for ln in o.splitlines() if "轉成絕對路徑" in ln]
    assert notes == [f"[card] OK --add 2 個相對路徑以目前目錄轉成絕對路徑：{Path.cwd()}"]


def test_bad_commit_message_rejected_before_write(root, capsys):
    p = new_task(root)
    before = p.read_bytes()
    assert run(root, "do", p.stem.split("_")[0], "--now", "x", "--commit", "沒有類型", "--apply") == 1
    o = capsys.readouterr().out
    assert "首行不合" in o and "未動檔" in o
    assert p.read_bytes() == before


def test_bad_commit_message_prints_suggestion(root, capsys):
    # L####: lead<N> `docs:roles 交 patch` failed, then resent with the dash
    p = new_task(root)
    assert run(root, "do", p.stem.split("_")[0], "--now", "x", "--commit", "docs:roles 交 patch", "--apply") == 1
    assert "建議：docs:roles-交 patch" in capsys.readouterr().out


def test_suggest_commit_cases():
    pat = card_do.COMMIT_MSG_DEFAULT
    assert card_do.suggest_commit("docs:roles 交 patch", pat) == "docs:roles-交 patch"
    assert card_do.suggest_commit("沒有類型", pat) is None
    assert card_do.suggest_commit("docs:roles", pat) is None


def test_commit_pattern_from_check_config(root):
    cfg = root / card_do.CHECK_CFG_REL
    cfg.parent.mkdir(parents=True)
    cfg.write_text(json.dumps({"commit_msg_pattern": "^OK"}), encoding="utf-8")
    assert card_do.commit_pattern(root) == "^OK"
    cfg.write_text("{bad", encoding="utf-8")
    assert card_do.commit_pattern(root) == card_do.COMMIT_MSG_DEFAULT


def test_state_over_limit_rejected_before_write(root, capsys):
    p = new_task(root)
    before = p.read_bytes()
    assert run(root, "do", p.stem.split("_")[0], "--now", "字" * 301, "--apply") == 1
    assert "超出 1 字（上限 300）" in capsys.readouterr().out
    assert p.read_bytes() == before


# ---- card L#### ----

def test_review_without_evidence_refused(root, capsys):
    """D1: L#### reached review, then failed only at accept's evidence check."""
    p = new_task(root)
    card.edit_card(p, lambda ct: ct.set_head("status", "doing"), True)
    before = p.read_bytes()
    assert run(root, "do", p.stem.split("_")[0], "--status", "review", "--result", "done: 都做完\n證據：見上",
               "--apply") == 1
    o = capsys.readouterr().out
    assert "evidence 檢查不過" in o and "不合的行：證據：見上" in o and "正確寫法例：證據：" in o and "未動檔" in o
    assert p.read_bytes() == before


def test_review_empty_result_refused(root, capsys):
    p = new_task(root)
    card.edit_card(p, lambda ct: ct.set_head("status", "doing"), True)
    assert run(root, "do", p.stem.split("_")[0], "--status", "review", "--apply") == 1
    assert "不合的行：（Result 是空的）" in capsys.readouterr().out
    assert card.read_card(p)["head"]["status"] == "doing"


def test_review_evidence_checked_on_new_result(root, capsys):
    """D1: the check reads the Result given in the same call, not the file on disk."""
    p = new_task(root)
    card.edit_card(p, lambda ct: ct.set_head("status", "doing"), True)
    assert run(root, "do", p.stem.split("_")[0], "--status", "review", "--result", EVIDENCE_OK, "--apply") == 0, \
        capsys.readouterr().out
    assert card.read_card(p)["head"]["status"] == "review"


def test_set_review_without_evidence_refused(root, capsys):
    """D1: set is the other hand-in entry."""
    p = new_task(root)
    card.edit_card(p, lambda ct: ct.set_head("status", "doing"), True)
    before = p.read_bytes()
    assert run(root, "set", p.stem.split("_")[0], "--status", "review", "--apply") == 1
    assert "evidence 檢查不過" in capsys.readouterr().out
    assert p.read_bytes() == before
    card.edit_card(p, lambda ct: ct.set_section("Result", EVIDENCE_OK.split("\n")), True)
    assert run(root, "set", p.stem.split("_")[0], "--status", "review", "--apply") == 0


def test_no_evidence_check_without_review(root, capsys):
    p = new_task(root)
    assert run(root, "do", p.stem.split("_")[0], "--status", "doing", "--result", "done: x", "--apply") == 0


def test_over_limit_reports_all_items_with_cut(root, capsys):
    """D2: every item checked before writing; over-by count and a cut at 90% of the cap."""
    p = new_task(root)
    before = p.read_bytes()
    assert run(root, "do", p.stem.split("_")[0], "--now", "a" * 310, "--next", "b" * 605, "--log", "x",
               "--apply") == 1
    o = capsys.readouterr().out
    assert "Now 310 字，超出 10 字（上限 300）；建議截到 270 字：" + "a" * 270 + "\n" in o
    assert "Next 605 字，超出 5 字（上限 600）；建議截到 540 字" in o
    assert p.read_bytes() == before


def test_state_cmd_over_limit_refused(root, capsys):
    p = new_task(root)
    before = p.read_bytes()
    assert run(root, "state", p.stem.split("_")[0], "--now", "x", "--running", "字" * 301, "--apply") == 1
    o = capsys.readouterr().out
    assert "Running 301 字，超出 1 字" in o and "建議截到 270 字" in o and "未動檔" in o
    assert p.read_bytes() == before


def test_other_long_item_does_not_block_decision_or_log(root, capsys):
    """D3 (L#### A6): an item already over the cap and not written now only warns."""
    p = new_task(root)
    card.edit_card(p, lambda ct: ct.set_state("Now", "字" * 400), True)
    assert run(root, "do", p.stem.split("_")[0], "--decision", "使用者：照做", "--log", "記", "--apply") == 0
    o = capsys.readouterr().out
    assert "WARN State 的 Now 400 字，超過上限 300（本次沒改這欄，不擋）" in o
    c = card.read_card(p)
    assert "使用者：照做" in c["sections"]["Decisions"] and card.log_lines(c)[-1][1] == "記"


def test_next_over_limit_prints_sentence_cut(root, capsys):
    """Card L#### D2: besides the 90% cut, print a cut after the last 。 or ； within the cap; written and already-long items."""
    p = new_task(root)
    nxt = "甲" * 500 + "。" + "乙" * 50 + "；" + "丙" * 100
    assert run(root, "do", p.stem.split("_")[0], "--next", nxt, "--apply") == 1
    o = capsys.readouterr().out
    assert "State 的 Next 建議截點（上限內最後一個句號或分號，552 字）：" + nxt[:552] + "\n" in o
    card.edit_card(p, lambda ct: ct.set_state("Next", nxt), True)
    assert run(root, "do", p.stem.split("_")[0], "--log", "記", "--apply") == 0
    o = capsys.readouterr().out
    assert "WARN State 的 Next 建議截點（上限內最後一個句號或分號，552 字）：" + nxt[:552] in o
    assert card.sentence_cut_hint("Next", "x" * 700, 600) == [] and card.sentence_cut_hint("Next", "x。", 600) == []
    assert card.SENTENCE_ENDS == "。；;"


def test_state_over_constants():
    assert card.STATE_TRIM_RATIO == 0.9
    assert card.state_over({"Now": "x" * 11}, {"now": 10}) == ["State 的 Now 11 字，超出 1 字（上限 10）；建議截到 9 字：" + "x" * 9]
    assert card.state_over({"Now": "x" * 10}, {"now": 10}) == []


def test_missing_add_path_rejected(root, capsys):
    p = new_task(root)
    assert run(root, "do", p.stem.split("_")[0], "--add", "nope.txt", "--commit", "docs:x-y", "--apply") == 1
    assert "找不到" in capsys.readouterr().out


def test_add_without_commit_is_error(root):
    p = new_task(root)
    assert run(root, "do", p.stem.split("_")[0], "--add", "x", "--apply") == 1  # co-04: refused, nothing changed


def test_review_file_gets_header(root):
    p = new_task(root)
    cid = p.stem.split("_")[0]
    rv = root / "20_shared" / "20_work" / "cards" / "reviews" / f"{cid}.md"
    rv.write_text("02:48 卡審查：過\n", encoding="utf-8")
    assert run(root, "do", cid, "--add", str(rv), "--by", "reviewer-x", "--commit", "docs:cards-審查", "--apply") == 0
    t = rv.read_text(encoding="utf-8")
    assert t.startswith("---\ntype: Review\n")
    assert f"card: {cid}\nreviewer: reviewer-x\n" in t
    assert t.endswith("---\n02:48 卡審查：過\n")
    # second run leaves an existing header alone (file edited: an unchanged --add is refused since L####)
    rv.write_text(t + "02:50 複審：過\n", encoding="utf-8")
    assert run(root, "do", cid, "--log", "再一次", "--add", str(rv), "--commit", "docs:cards-再", "--apply") == 0
    assert rv.read_text(encoding="utf-8").count("type: Review") == 1


def test_review_header_cmd_dry_run_then_apply(root, capsys):
    rd = root / "20_shared" / "20_work" / "cards" / "reviews"
    bare, done = rd / "L0007.md", rd / "L0008.md"
    bare.write_bytes("﻿02:18 卡 L0007 審查：過\r\n過：D1\r\n".encode("utf-8"))
    done.write_text("---\ntype: Review\ntitle: x\nstatus: active\n---\nok\n", encoding="utf-8")
    before = (bare.read_bytes(), done.read_bytes())
    assert run(root, "review-header", "--all") == 0
    assert "乾跑：會補檔頭" in capsys.readouterr().out
    assert (bare.read_bytes(), done.read_bytes()) == before
    assert run(root, "review-header", "L0007", "L0008", "--by", "reviewer-L0007", "--apply") == 0
    t = bare.read_bytes().decode("utf-8")
    assert t.startswith("---\ntype: Review\ntitle: 卡 L0007 審查結果\nstatus: active\ncard: L0007\nreviewer: reviewer-L0007\n")
    assert t.endswith("---\n02:18 卡 L0007 審查：過\n過：D1\n") and "\r" not in t and "﻿" not in t
    assert done.read_bytes() == before[1]
    capsys.readouterr()
    assert run(root, "review-header", "L0007", "--apply") == 0
    assert "都有檔頭" in capsys.readouterr().out
    assert bare.read_text(encoding="utf-8").count("type: Review") == 1


def test_review_header_cmd_rejects_missing_or_bad_id(root, capsys):
    assert run(root, "review-header", "L0404", "--apply") == 1
    assert "找不到審查結果檔" in capsys.readouterr().out
    assert run(root, "review-header", "..\\x", "--apply") == 1
    assert run(root, "review-header") == 1  # co-04: refused, nothing changed


def test_review_header_file_passes_check(root):
    # same md-frontmatter check pre-commit runs, on this tmp root
    import importlib.util
    spec = importlib.util.spec_from_file_location("check_mod_do", Path(__file__).resolve().parents[2] / "check" / "check.py")
    chk = importlib.util.module_from_spec(spec)
    sys.modules["check_mod_do"] = chk
    spec.loader.exec_module(chk)
    rel = "20_shared/20_work/cards/reviews/L0009.md"
    (root / rel).write_text("02:18 卡 L0009 審查：過\n", encoding="utf-8")
    cfg = chk.load_config()
    assert chk.CHECKS["md-frontmatter"](chk.Ctx(root, cfg, [rel])).details == [f"{rel}：沒有檔頭"]
    assert run(root, "review-header", "L0009", "--apply") == 0
    r = chk.CHECKS["md-frontmatter"](chk.Ctx(root, cfg, [rel]))
    assert r.status == "OK" and r.details == []


def test_hook_failure_prints_what_to_fix(root, capsys):
    p = new_task(root)
    hook = root / ".git" / "hooks" / "pre-commit"
    hook.write_bytes(b"#!/bin/sh\necho '[check] FAIL no-model-names: 1 x.md:3'\necho '[check] FAIL \xe5\x85\xb1 1'\nexit 1\n")
    hook.chmod(0o755)
    rc = run(root, "do", p.stem.split("_")[0], "--log", "x", "--commit", "docs:cards-x", "--apply")
    o = capsys.readouterr().out
    assert rc == 2
    assert "[card] FAIL [check] FAIL no-model-names: 1 x.md:3" in o
    assert "共 1" not in o
    assert "要改（no-model-names）" in o
    assert "卡已寫入" in o and "修好後只提交" in o
    assert head_count(root) == 1


def test_index_lock_retried(root, capsys, monkeypatch):
    p = new_task(root)
    calls = {"n": 0}
    real = card_do.git

    def flaky(r, *args):
        if args[0] == "commit" and calls["n"] == 0:
            calls["n"] += 1
            return 128, "fatal: Unable to create '.git/index.lock': File exists."
        return real(r, *args)
    monkeypatch.setattr(card_do, "git", flaky)
    monkeypatch.setattr(card_do.time, "sleep", lambda s: None)
    assert run(root, "do", p.stem.split("_")[0], "--log", "x", "--commit", "docs:cards-x", "--apply") == 0
    assert "index.lock 被佔" in capsys.readouterr().out
    assert head_count(root) == 2


def test_unchanged_add_rejected_before_write(root, capsys):
    """L#### D1: --add file equal to HEAD used to print '已提交 N 檔' while the commit held only the card."""
    p = new_task(root)
    f = root / "20_shared" / "rule.md"
    f.write_text("old\n", encoding="utf-8")
    git(root, "add", "--", "20_shared/rule.md")
    git(root, "commit", "-q", "-m", "init:x-z")
    before = p.read_bytes()
    rc = run(root, "do", p.stem.split("_")[0], "--log", "x", "--add", "20_shared/rule.md",
             "--commit", "docs:rulebook-x", "--apply")
    o = capsys.readouterr().out
    assert rc == 1, o
    assert "--add 沒有變更（和 HEAD 相同）" in o and "未動檔" in o and "已提交" not in o
    assert "可能別的 session 正在提交" in o
    assert p.read_bytes() == before
    assert head_count(root) == 2


def test_ignored_add_rejected_before_write(root, capsys):
    p = new_task(root)
    (root / ".gitignore").write_text("scratch/\n", encoding="utf-8")
    (root / "scratch").mkdir()
    (root / "scratch" / "r.md").write_text("x\n", encoding="utf-8")
    rc = run(root, "do", p.stem.split("_")[0], "--log", "x", "--add", "scratch/r.md", "--commit", "docs:cards-x", "--apply")
    o = capsys.readouterr().out
    assert rc == 1, o
    assert "--add 在 .gitignore 排除範圍，git 不收：scratch/r.md" in o and "沒有變更" not in o


def test_add_folder_expands_to_changed_files(root, capsys):
    """Card L#### D3 (replaces L#### row 12 refusal): --add <folder> takes only its git-changed files and lists them;
    a folder with no changed file is refused, rc 1, nothing written."""
    p = new_task(root)
    (root / "tool").mkdir()
    (root / "tool" / "same.py").write_text("s\n", encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "init:x-z")
    before, n = p.read_bytes(), head_count(root)
    rc = run(root, "do", p.stem.split("_")[0], "--log", "x", "--add", "tool", "--commit", "docs:cards-x", "--apply")
    o = capsys.readouterr().out
    assert rc == 1, o
    assert "FAIL --add 目錄內沒有 git 改動的檔：tool" in o and "未動檔" in o
    assert p.read_bytes() == before and head_count(root) == n
    (root / "tool" / "a.py").write_text("x\n", encoding="utf-8")
    rc = run(root, "do", p.stem.split("_")[0], "--log", "x", "--add", "tool", "--commit", "docs:cards-x", "--apply")
    o = capsys.readouterr().out
    assert rc == 0, o
    assert "--add 目錄 tool 展開為 1 個改動檔：tool/a.py" in o
    files = git(root, "show", "--name-only", "--format=", "HEAD")[1].split()
    assert "tool/a.py" in files and "tool/same.py" not in files


def test_listed_cap_is_10():
    """L#### (L#### S6): up to 10 names are listed, 11 prints only the note."""
    assert card_do.MAX_LIST_FILES == 10
    assert card_do.listed(["a", "b"]) == "：a、b"
    assert card_do.listed([str(i) for i in range(10)]).count("、") == 9
    assert card_do.listed([str(i) for i in range(11)]) == "（超過 10 檔不列名）"


def test_add_many_files_prints_count_only(root, capsys):
    """L####: do --add of a folder with 11 changed files prints the count, not 11 paths; all 11 are committed."""
    p = new_task(root)
    (root / "tool").mkdir()
    for i in range(11):
        (root / "tool" / f"f{i:02d}.py").write_text("x\n", encoding="utf-8")
    rc = run(root, "do", p.stem.split("_")[0], "--log", "x", "--add", "tool", "--commit", "docs:cards-x", "--apply")
    o = capsys.readouterr().out
    assert rc == 0, o
    assert "--add 目錄 tool 展開為 11 個改動檔（超過 10 檔不列名）" in o and "tool/f00.py" not in o
    files = git(root, "show", "--name-only", "--format=", "HEAD")[1].split()
    assert sum(f.startswith("tool/") for f in files) == 11


def test_commit_missing_add_file_fails(root, capsys, monkeypatch):
    """L#### D2: file reverted between the pre-check and git add (another session) -> FAIL, rc 2, names the file."""
    p = new_task(root)
    f = root / "20_shared" / "rule.md"
    f.write_text("old\n", encoding="utf-8")
    git(root, "add", "--", "20_shared/rule.md")
    git(root, "commit", "-q", "-m", "init:x-z")
    f.write_text("new\n", encoding="utf-8")
    real = card_do.git

    def reverting(r, *args):
        if args[0] == "add":
            real(r, "checkout", "--", "20_shared/rule.md")
        return real(r, *args)
    monkeypatch.setattr(card_do, "git", reverting)
    rc = run(root, "do", p.stem.split("_")[0], "--log", "x", "--add", "20_shared/rule.md",
             "--commit", "docs:rulebook-x", "--apply")
    o = capsys.readouterr().out
    assert rc == 2, o
    assert "[card] FAIL 提交缺 1 檔：20_shared/rule.md" in o
    assert "已提交" not in o
    assert head_count(root) == 3  # the card-only commit exists; the FAIL line gives its hash


def test_explain_git_failure_hints():
    lines = card_do.explain_git_failure("x\n[check] FAIL md-frontmatter：a.md：沒有檔頭\n[check] FAIL 共 1 項\n")
    assert lines[0] == "[check] FAIL md-frontmatter：a.md：沒有檔頭"
    assert any("補檔頭" in x for x in lines)
    assert not any("共 1" in x for x in lines)


def test_explain_git_failure_names_foreign_path():
    # card L#### #2: L#### (another session's leftover) blocked L####'s commit; the FAIL line gave no hint
    text = ("[check] FAIL report-format：1 張卡\n"
            "  20_shared/20_work/cards/L0044_x.md：Result 首行不合\n"
            "[check] FAIL md-frontmatter：20_shared/20_work/scratch/L0402/a/：沒有檔頭\n"
            "[check] FAIL 共 2 項\n")
    lines = card_do.explain_git_failure(text, ["20_shared/20_work/cards/L0402_y.md", "20_shared/20_work/scratch/L0402"])
    foreign = [x for x in lines if x.startswith("擋項在本次提交以外的檔")]
    assert len(foreign) == 1 and "20_shared/20_work/cards/L0044_x.md" in foreign[0], lines
    assert "git diff --cached -- 20_shared/20_work/cards/L0044_x.md" in foreign[0]
    assert not any(x.startswith("擋項在本次提交以外的檔") for x in card_do.explain_git_failure(text))  # no paths: as before


PC_OUT_CHECK_FAILED = (  # real pre-commit 4.6.0 output (scratch/L####/repro.sh)
    "gitleaks（暫存區機密掃描）...............................................Passed\n"
    "check（檔頭）............................................................Failed\n"
    "- hook id: check-structure\n"
    "- exit code: 1\n"
    "\n"
    "[check] FAIL md-frontmatter：reviews/L0078.md：沒有檔頭\n"
    "[check] FAIL 共 1 項\n"
)


def test_passed_gitleaks_not_reported_when_other_hook_fails():
    # L####: a passing gitleaks line used to trigger the gitleaks hint
    lines = card_do.explain_git_failure(PC_OUT_CHECK_FAILED)
    joined = "\n".join(lines)
    assert "gitleaks" not in joined
    assert "提交前檢查不過：check-structure" in lines
    assert "[check] FAIL md-frontmatter：reviews/L0078.md：沒有檔頭" in lines
    assert any("補檔頭" in x for x in lines)
    assert "共 1" not in joined


def test_failed_gitleaks_still_reported():
    text = ("gitleaks（暫存區機密掃描）...............................................Failed\n"
            "- hook id: gitleaks\n- exit code: 1\n\nFinding:     key=REDACTED\nRuleID:      generic-api-key\n"
            "check（檔頭）........................................(no files to check)Skipped\n")
    lines = card_do.explain_git_failure(text)
    assert "提交前檢查不過：gitleaks" in lines
    assert "Finding:     key=REDACTED" in lines
    assert any(x.startswith("要改（gitleaks）") for x in lines)


def test_failed_hook_message_lines_capped():
    text = "x...Failed\n- hook id: h\n" + "".join(f"line{i}\n" for i in range(20))
    lines = card_do.explain_git_failure(text)
    assert lines[0] == "提交前檢查不過：h"
    assert lines[1:] == [f"line{i}" for i in range(card_do.PC_MSG_LINES)]


def test_multiple_decisions_all_recorded(root, capsys):
    # L#### D3: argparse kept only the last --decision
    p = new_task(root)
    rc = run(root, "do", p.stem.split("_")[0], "--decision", "決定一", "--decision", "決定二",
             "--decision", "決定三", "--apply")
    assert rc == 0, capsys.readouterr().out
    dec = card.read_card(p)["sections"]["Decisions"]
    assert all(x in dec for x in ("決定一", "決定二", "決定三"))
    assert dec.index("決定一") < dec.index("決定二") < dec.index("決定三")
    assert "Decisions +3" in capsys.readouterr().out


def test_git_closes_stdin_and_has_timeout(root, monkeypatch):
    # L#### D2: a git / hook prompt must not wait forever on inherited stdin
    seen = {}

    def fake(cmd, **kw):
        seen.update(kw)
        raise subprocess.TimeoutExpired(cmd, kw.get("timeout"))
    monkeypatch.setattr(card_do.subprocess, "run", fake)
    rc, text = card_do.git(root, "commit", "-q")
    assert seen["stdin"] is subprocess.DEVNULL
    assert 0 < seen["timeout"] < 120
    assert rc != 0 and "逾" in text


def test_git_timeout_value():
    assert card_do.GIT_TIMEOUT_S == 90
    assert card_do.STASH_WAIT_HINT_S == 30


def test_parallel_new_and_do_finish(root):
    # L#### D2: card.py new and card.py do --commit started together both end < 10 s, both writes kept
    import time
    p = new_task(root)
    cid = p.stem.split("_")[0]
    script = str(Path(card.__file__).resolve())
    base = [sys.executable, script, "--root", str(root)]
    for i in range(3):
        t0 = time.monotonic()
        procs = [subprocess.Popen(base + ["do", cid, "--log", f"並行{i}", "--decision", f"決定{i}",
                                          "--commit", f"docs:cards-r{i}", "--apply"],
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL),
                 subprocess.Popen(base + ["new", "--kind", "task", "--title", f"並行{i}", "--name", f"par{i}",
                                          "--apply"],
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)]
        outs = []
        for pr in procs:
            try:
                outs.append((pr.communicate(timeout=10)[0], pr.returncode))
            except subprocess.TimeoutExpired:
                for q in procs:
                    q.kill()
                pytest.fail(f"round {i} 超過 10 秒")
        assert time.monotonic() - t0 < 10
        assert [rc for _, rc in outs] == [0, 0], [o.decode("utf-8", "replace") for o, _ in outs]
        c = card.read_card(p)
        assert f"並行{i}" in c["sections"]["Log"] and f"決定{i}" in c["sections"]["Decisions"]
        assert len(list(card.cards_dir(root).glob(f"*_par{i}.md"))) == 1
    assert head_count(root) == 4


def test_commit_only_takes_card_changed_earlier(root, capsys):
    # L####: handoff start wrote the card, then `do --commit` with no card edit committed nothing
    p = new_task(root)
    cid = p.stem.split("_")[0]
    p.write_bytes(p.read_bytes() + "\n".encode("utf-8"))
    assert run(root, "do", cid, "--commit", "chore:cards-交棒", "--apply") == 0, capsys.readouterr().out
    files = git(root, "show", "--name-only", "--format=", "HEAD")[1].split()
    assert files == [str(p.relative_to(root)).replace("\\", "/")]


def test_commit_takes_trim_history(root, capsys):
    p = new_task(root)
    cid = p.stem.split("_")[0]
    hist = card.history_path(root, p)
    hist.parent.mkdir(parents=True, exist_ok=True)
    hist.write_text("moved\n", encoding="utf-8")
    assert run(root, "do", cid, "--log", "清理後", "--commit", "chore:cards-清理", "--apply") == 0, capsys.readouterr().out
    files = sorted(git(root, "show", "--name-only", "--format=", "HEAD")[1].split())
    assert files == sorted([str(p.relative_to(root)).replace("\\", "/"), str(hist.relative_to(root)).replace("\\", "/")])


def test_commit_nothing_rejected_with_hints(root, capsys):
    p = new_task(root)
    cid = p.stem.split("_")[0]
    counter = card.cards_dir(root) / ".counter.json"
    counter.write_text('{"x": 1}\n', encoding="utf-8")
    other = card.cards_dir(root) / "L9999_other.md"
    other.write_text("x\n", encoding="utf-8")
    assert run(root, "do", cid, "--commit", "chore:cards-交棒", "--apply") == 1
    out = capsys.readouterr().out
    assert "沒有要提交的檔" in out and "未動檔" in out
    assert "--add 20_shared/20_work/cards/.counter.json" in out
    assert "--add-card 20_shared/20_work/cards/L9999_other.md" in out  # L#### D3: --add would skip it
    assert head_count(root) == 1


def test_commit_nothing_dry_run_also_rejected(root, capsys):
    p = new_task(root)
    assert run(root, "do", p.stem.split("_")[0], "--commit", "chore:cards-交棒") == 1
    assert "沒有要提交的檔" in capsys.readouterr().out


def test_max_dirty_hint_value():
    assert card_do.MAX_DIRTY_HINT == 10


def test_fix_hint_keys_fixed():
    assert [k for k, _ in card_do.FIX_HINTS] == ["card-schema", "no-model-names", "md-frontmatter", "dl-commit-msg",
                                                 "gitleaks", "text-encoding", "nothing to commit",
                                                 "did not match any file"]


def test_review_log_constant():
    assert card_do.REVIEW_LOG == "交 review"


def test_move_to_review_writes_log(root, capsys):
    """L#### D2 / a2-F18: do --status review adds a Log line with the commit first line; staying in review does not."""
    p = new_task(root)
    cid = p.stem.split("_")[0]
    card.edit_card(p, lambda ct: ct.set_head("status", "doing"), True)
    git(root, "commit", "-q", "-am", "init:x-doing")
    assert run(root, "do", cid, "--status", "review", "--result", EVIDENCE_OK, "--commit", "docs:cards-交件",
               "--apply") == 0, \
        capsys.readouterr().out
    logs = [b for _, b in card.log_lines(card.read_card(p))]
    assert logs[-1] == "交 review：docs:cards-交件"
    assert run(root, "do", cid, "--status", "review", "--log", "補", "--apply") == 0
    logs2 = [b for _, b in card.log_lines(card.read_card(p))]
    assert logs2[len(logs):] == ["補"]


def other_card_setup(root):
    p = new_task(root)
    assert run(root, "new", "--kind", "task", "--title", "別卡", "--name", "t2", "--apply") == 0
    q = sorted(card.cards_dir(root).glob("*_t2.md"))[0]
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "init:x-t2")
    card.edit_card(q, lambda ct: ct.append("Log", "2026-12-02 10:00 別人未提交"), True)
    return p, q


def test_do_fails_on_other_card_in_add(root, capsys):
    """L#### (N5, was L#### D3 skip): --add naming another card fails with the --add-card hint; nothing written."""
    p, q = other_card_setup(root)
    out_f = root / "20_shared" / "out.txt"
    out_f.write_text("x\n", encoding="utf-8")
    qrel = str(q.relative_to(root)).replace("\\", "/")
    before, card_before = head_count(root), p.read_bytes()
    rc = run(root, "do", p.stem.split("_")[0], "--log", "x", "--add", qrel, "20_shared/out.txt",
             "--commit", "docs:cards-x", "--apply")
    o = capsys.readouterr().out
    assert rc == 1, o
    assert (f"[card] FAIL --add 指到別張卡 {qrel}：do 只提交自己的卡與 --add 的檔（a2-F18）；"
            f"確定要一起提交改用 --add-card {qrel}") in o
    assert "[card] FAIL 未動檔" in o and "略過別張卡" not in o
    assert head_count(root) == before and p.read_bytes() == card_before
    assert qrel in git(root, "status", "--porcelain")[1]


def test_do_folder_add_still_skips_other_card(root, capsys):
    """L####: only a named file fails; a folder that expands onto another card keeps skipping it (L#### D3)."""
    p, q = other_card_setup(root)
    qrel = str(q.relative_to(root)).replace("\\", "/")
    drel = str(q.parent.relative_to(root)).replace("\\", "/")
    rc = run(root, "do", p.stem.split("_")[0], "--log", "x", "--add", drel, "--commit", "docs:cards-x", "--apply")
    o = capsys.readouterr().out
    assert rc == 0, o
    assert f"[card] WARN 略過別張卡 {qrel}" in o
    assert qrel not in git(root, "show", "--name-only", "--format=", "HEAD")[1].split()


def test_do_add_card_takes_other_card(root, capsys):
    p, q = other_card_setup(root)
    qrel = str(q.relative_to(root)).replace("\\", "/")
    rc = run(root, "do", p.stem.split("_")[0], "--log", "x", "--add-card", qrel, "--commit", "docs:cards-x", "--apply")
    o = capsys.readouterr().out
    assert rc == 0, o
    assert "略過別張卡" not in o
    assert qrel in git(root, "show", "--name-only", "--format=", "HEAD")[1].split()


def test_do_only_other_card_nothing_to_commit(root, capsys):
    p, q = other_card_setup(root)
    qrel = str(q.relative_to(root)).replace("\\", "/")
    before = head_count(root)
    assert run(root, "do", p.stem.split("_")[0], "--add", qrel, "--commit", "docs:cards-x", "--apply") == 1
    o = capsys.readouterr().out
    assert f"[card] FAIL --add 指到別張卡 {qrel}" in o  # L####: was skip + 沒有要提交的檔
    assert head_count(root) == before


def test_other_card_cases(root):
    p, q = other_card_setup(root)
    rv = card.cards_dir(root) / "reviews" / "L0001.md"
    rv.write_text("x\n", encoding="utf-8")
    tpl = card.cards_dir(root) / "_template.md"
    tpl.write_text("x\n", encoding="utf-8")
    assert card_do.other_card(root, q, p) is True
    assert card_do.other_card(root, p, p) is False
    assert card_do.other_card(root, rv, p) is False
    assert card_do.other_card(root, tpl, p) is False
