"""Tests for card.py accept --add/--commit (card L####): accept commits the task card, lead card, review file and --add files in 1 call. Temp git repo; the task card has no owner, so no session is touched."""
import subprocess
import sys
import types
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import card  # noqa: E402
import card_flow  # noqa: E402


def git(root, *args):
    r = subprocess.run(["git", *args], cwd=root, capture_output=True)
    return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")


def run(root, *args):
    return card.main(["--root", str(root), *args])


@pytest.fixture()
def root(tmp_path, monkeypatch):
    (tmp_path / "10_rulebook").mkdir()
    (tmp_path / "20_shared" / "20_work" / "cards" / "reviews").mkdir(parents=True)
    monkeypatch.setenv("AI_MACHINE", "testbox")
    monkeypatch.delenv("AI_ROOT", raising=False)
    monkeypatch.chdir(tmp_path)
    # no owner on the task card -> accept never lists or stops processes
    monkeypatch.setattr(card_flow, "SS", types.SimpleNamespace())
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "user.email", "t@example.invalid")
    git(tmp_path, "config", "user.name", "t")
    git(tmp_path, "config", "core.hooksPath", ".git/hooks")
    return tmp_path


@pytest.fixture()
def cards(root):
    assert run(root, "new", "--kind", "lead", "--title", "lead", "--name", "lead", "--apply") == 0
    assert run(root, "new", "--kind", "task", "--title", "x", "--name", "job", "--apply") == 0
    lead = sorted(card.cards_dir(root).glob("*_lead.md"))[0]
    task = sorted(card.cards_dir(root).glob("*_job.md"))[0]

    def fn(ct):
        ct.set_head("status", "review")
        i, end = ct._span("Result")
        ct.lines[i + 1:end] = ["10:00 L done：x", "證據：abc1234；3 passed", ""]
    card.edit_card(task, fn, True)
    tool = root / "tool.py"
    tool.write_text("a = 1\n", encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "init:x-y")
    tool.write_text("a = 2\n", encoding="utf-8")
    cid = card.read_card(task)["head"]["id"]
    review = card.cards_dir(root) / "reviews" / f"{cid}.md"
    review.write_text("02:00 卡 審查：過\n", encoding="utf-8")
    return lead, task, cid, tool, review


def committed(root):
    return sorted(git(root, "-c", "core.quotePath=false", "show", "--name-only", "--format=", "HEAD")[1].split())


def head_count(root):
    return int(git(root, "rev-list", "--count", "HEAD")[1].strip())


def test_accept_commits_cards_review_and_add(root, cards, capsys):
    lead, task, cid, tool, review = cards
    assert run(root, "accept", cid, "--verdict", "D1 過", "--add", str(tool),
               "--commit", "feat:tool-收件一起提交", "--apply") == 0
    assert card.read_card(task)["head"]["status"] == "done"
    rel = lambda q: q.relative_to(root).as_posix()  # noqa: E731
    assert committed(root) == sorted([rel(lead), rel(task), rel(review), "tool.py"])
    assert git(root, "status", "--porcelain")[1].strip() == ""


def test_accept_commit_on_committed_done_card(root, cards, capsys):
    # card L#### #4: the hand-done card is already in HEAD -> commit the lead card and review file without it
    lead, task, cid, tool, review = cards
    card.edit_card(task, lambda ct: ct.set_head("status", "done"), True)
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "card:x-手動 done")
    review.write_text("02:00 卡 審查：過\n", encoding="utf-8")
    assert run(root, "accept", cid, "--verdict", "D1 過", "--commit", "card:x-收件", "--apply") == 0
    rel = lambda q: q.relative_to(root).as_posix()  # noqa: E731
    assert rel(lead) in committed(root) and rel(task) not in committed(root)


def test_accept_bad_commit_message_writes_nothing(root, cards, capsys):
    lead, task, cid, tool, review = cards
    before = (task.read_bytes(), lead.read_bytes(), head_count(root))
    assert run(root, "accept", cid, "--verdict", "D1 過", "--add", str(tool),
               "--commit", "feat:tool 少了橫線", "--apply") == 1
    o = capsys.readouterr().out
    assert "建議：feat:tool-少了橫線" in o and "未動檔" in o
    assert (task.read_bytes(), lead.read_bytes(), head_count(root)) == before


def test_accept_add_without_commit_refused(root, cards, capsys):
    lead, task, cid, tool, review = cards
    before = task.read_bytes()
    assert run(root, "accept", cid, "--verdict", "D1 過", "--add", str(tool), "--apply") == 1
    assert "--add 要配 --commit" in capsys.readouterr().out
    assert task.read_bytes() == before


def test_accept_unchanged_add_refused(root, cards, capsys):
    lead, task, cid, tool, review = cards
    git(root, "checkout", "--", "tool.py")
    before = task.read_bytes()
    assert run(root, "accept", cid, "--verdict", "D1 過", "--add", str(tool),
               "--commit", "feat:tool-x", "--apply") == 1
    assert "沒有變更" in capsys.readouterr().out
    assert task.read_bytes() == before


def test_accept_skips_committed_review(root, cards, capsys):
    lead, task, cid, tool, review = cards
    card._card_do().add_review_header(review, None)
    git(root, "add", "--", str(review))
    git(root, "commit", "-q", "-m", "chore:review-x")
    assert run(root, "accept", cid, "--verdict", "D1 過", "--commit", "chore:cards-收件", "--apply") == 0
    rel = lambda q: q.relative_to(root).as_posix()  # noqa: E731
    assert committed(root) == sorted([rel(lead), rel(task)])


def test_accept_without_commit_unchanged(root, cards, capsys):
    lead, task, cid, tool, review = cards
    n = head_count(root)
    assert run(root, "accept", cid, "--verdict", "D1 過", "--apply") == 0
    assert head_count(root) == n
