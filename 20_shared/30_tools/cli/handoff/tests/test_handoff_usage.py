"""Card L####: lead takeover reads /usage once through a fake usage_screen (no real session)."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import handoff  # noqa: E402

C = handoff.C

FAKE = '''import json, sys
from pathlib import Path
assert sys.argv[1:] == ["--apply"], sys.argv
Path("called.txt").write_text("1", encoding="utf-8")
rc = int(Path("fake_rc.txt").read_text()) if Path("fake_rc.txt").is_file() else 0
if rc == 0:
    p = Path("20_shared/20_work/usage/usage_screen.json")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"captured_at": "2026-11-28T01:30:00", "source": "pty", "elapsed_seconds": 7.2,
        "windows": {"five_hour": {"label": "Current session", "used_percentage": 36.0, "resets_text": "4:09am"},
                    "seven_day": {"label": "Current week (all models)", "used_percentage": 71.0, "resets_text": "x"},
                    "seven_day_fable": {"label": "Current week (Fable)", "used_percentage": 88.0, "resets_text": "x"}}}),
        encoding="utf-8")
else:
    print("[usage-screen] FAIL timeout")
sys.exit(rc)
'''

# card L####: fake archive.py records its argv; exit code from archive_rc.txt
FAKE_ARCHIVE = '''import json, sys
from pathlib import Path
Path("archive_argv.json").write_text(json.dumps(sys.argv[1:]), encoding="utf-8")
rc = int(Path("archive_rc.txt").read_text()) if Path("archive_rc.txt").is_file() else 0
if rc:
    print("[archive] FAIL 第 1 步（接回背景）不符預期")
else:
    print("[archive] OK 已收 1 筆；紀錄：x.log")
sys.exit(rc)
'''


@pytest.fixture()
def root(tmp_path, monkeypatch):
    (tmp_path / "10_rulebook").mkdir()
    (tmp_path / "20_shared" / "20_work" / "cards").mkdir(parents=True)
    monkeypatch.setenv("AI_MACHINE", "testbox")
    monkeypatch.setattr(handoff, "git_dirty", lambda root: [])
    monkeypatch.setattr(handoff, "PROJECTS", tmp_path / "projects")
    fake = tmp_path / "fake_usage_screen.py"
    fake.write_text(FAKE, encoding="utf-8")
    monkeypatch.setattr(handoff, "USAGE_SCREEN", fake)
    arch = tmp_path / "fake_archive.py"
    arch.write_text(FAKE_ARCHIVE, encoding="utf-8")
    monkeypatch.setattr(handoff, "ARCHIVE_PY", arch)
    monkeypatch.setattr(handoff, "load_review", lambda: (_ for _ in ()).throw(RuntimeError("no review in test")))
    return tmp_path


def make_card(root, kind, name):
    extra = []
    if kind == "project":
        (root / "30_workspace" / "x").mkdir(parents=True, exist_ok=True)
        extra = ["--project", "30_workspace/x"]
    assert C.main(["--root", str(root), "new", "--kind", kind, "--title", name, "--name", name, *extra, "--apply"]) == 0
    p = root / "30_workspace" / "x" / "card.md" if kind == "project" else next(C.cards_dir(root).glob(f"*_{name}.md"))
    C.main(["--root", str(root), "set", str(p), "--owner", "s1", "--status", "doing", "--apply"])
    C.main(["--root", str(root), "state", str(p), "--now", "x", "--next", "y", "--apply"])
    return p


def takeover(root, p, *extra):
    return handoff.main(["--root", str(root), "takeover", str(p), "--now", "a", "--next", "b", *extra])


def test_lead_takeover_prints_usage_line(root, capsys):
    p = make_card(root, "lead", "lead")
    assert takeover(root, p, "--apply") == 0
    o = capsys.readouterr().out
    assert "[usage-screen] OK 5h 36%｜7d 71%｜frontier 週 88%" in o
    assert (root / "called.txt").is_file()
    assert not (root / "20_shared" / "20_work" / "usage" / "quota.json").exists()


def test_lead_takeover_failure_only_warns(root, capsys):
    (root / "fake_rc.txt").write_text("2", encoding="utf-8")
    p = make_card(root, "lead", "lead")
    assert takeover(root, p, "--apply") == 0
    o = capsys.readouterr().out
    assert "[usage-screen] WARN 結束碼 2，不擋上任：[usage-screen] FAIL timeout" in o
    assert "接手：s1 上任" in p.read_text(encoding="utf-8")


def test_lead_takeover_missing_tool_only_warns(root, monkeypatch, capsys):
    monkeypatch.setattr(handoff, "USAGE_SCREEN", root / "nope.py")
    p = make_card(root, "lead", "lead")
    assert takeover(root, p, "--apply") == 0
    assert "[usage-screen] WARN 找不到" in capsys.readouterr().out


def test_lead_takeover_runs_archive(root, capsys):
    p = make_card(root, "lead", "lead")
    assert takeover(root, p, "--apply") == 0
    assert "[archive] OK 已收 1 筆" in capsys.readouterr().out
    argv = json.loads((root / "archive_argv.json").read_text(encoding="utf-8"))
    assert argv == ["--root", str(root), "run", "--projects-dir", str(root / "projects"),
                    "--max", "2", "--apply"]


def test_lead_takeover_archive_failure_only_warns(root, capsys):
    (root / "archive_rc.txt").write_text("2", encoding="utf-8")
    p = make_card(root, "lead", "lead")
    assert takeover(root, p, "--apply") == 0
    assert "[archive] WARN 結束碼 2，不擋上任：[archive] FAIL 第 1 步" in capsys.readouterr().out
    assert "接手：s1 上任" in p.read_text(encoding="utf-8")


def test_archive_missing_dry_and_task(root, monkeypatch, capsys):
    p = make_card(root, "lead", "lead")
    assert takeover(root, p) == 0
    assert "[archive] SKIP 乾跑" in capsys.readouterr().out
    assert not (root / "archive_argv.json").exists()
    t = make_card(root, "task", "t1")
    assert takeover(root, t, "--apply") == 0
    assert "[archive]" not in capsys.readouterr().out and not (root / "archive_argv.json").exists()
    monkeypatch.setattr(handoff, "ARCHIVE_PY", root / "nope.py")
    assert takeover(root, p, "--apply", "--as", "s1") == 0
    assert "[archive] WARN 找不到" in capsys.readouterr().out


def test_archive_fixed_values():
    assert handoff.ARCHIVE_MAX == 2 and handoff.ARCHIVE_TIMEOUT_S == 600
    assert handoff.ARCHIVE_PY == handoff.HERE.parent / "archive" / "archive.py"


def test_lead_takeover_timeout_only_warns(root, monkeypatch, capsys):
    def boom(*a, **k):
        raise handoff.subprocess.TimeoutExpired("x", 1)
    monkeypatch.setattr(handoff.subprocess, "run", boom)
    p = make_card(root, "lead", "lead")
    assert takeover(root, p, "--apply") == 0
    assert "[usage-screen] WARN 讀用量失敗，不擋上任：TimeoutExpired" in capsys.readouterr().out


def test_lead_dry_run_does_not_call(root, capsys):
    p = make_card(root, "lead", "lead")
    assert takeover(root, p) == 0
    assert "[usage-screen] SKIP 乾跑" in capsys.readouterr().out
    assert not (root / "called.txt").exists()


@pytest.mark.parametrize("kind", ["task", "project"])
def test_non_lead_card_not_triggered(root, kind, capsys):
    p = make_card(root, kind, "w" + kind)
    assert takeover(root, p, "--apply") == 0
    assert "[usage-screen]" not in capsys.readouterr().out
    assert not (root / "called.txt").exists()


def test_usage_line_missing_frontier():
    assert handoff.usage_line({"five_hour": {"used_percentage": 40.5}, "seven_day": {"used_percentage": 71.0}}) \
        == "5h 40.5%｜7d 71%｜frontier 週 ?"
