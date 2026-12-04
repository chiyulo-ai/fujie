import json
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import archive as A  # noqa: E402

NOW = datetime(2026, 11, 22, 12, 0)


@pytest.fixture()
def env(tmp_path, monkeypatch):
    # Real mangle(root) repeats the whole tmp_path; under run_tests' long TEMP the
    # jsonl path then exceeds Windows MAX_PATH (260). Use a short fixed name here;
    # test_mangle covers the real function.
    monkeypatch.setattr(A, "mangle", lambda p: "C--AI")
    root = tmp_path / "AI"
    (root / "10_rulebook").mkdir(parents=True)
    (root / "20_shared" / "20_work" / "records" / "raw").mkdir(parents=True)
    pdir = tmp_path / "projects"
    proj = pdir / A.mangle(root)
    proj.mkdir(parents=True)
    other = pdir / "C--Other"
    other.mkdir()
    monkeypatch.setattr(A.C, "now", lambda: NOW)
    return root, pdir, proj, other


def jsonl(folder, sid, hours_ago):
    f = folder / f"{sid}.jsonl"
    f.write_text("{}", encoding="utf-8")
    t = (NOW - timedelta(hours=hours_ago)).timestamp()
    os.utime(f, (t, t))
    return f


def test_due_rules(env, capsys):
    root, pdir, proj, other = env
    jsonl(proj, "aaaaaaaa-old", 48)     # closed 48 h ago, user came back later -> due
    jsonl(proj, "bbbbbbbb-new", 2)      # closed 2 h ago -> not due
    jsonl(other, "cccccccc-x", 30)      # other project folder -> ignored by default
    assert A.main(["--root", str(root), "list", "--projects-dir", str(pdir)]) == 0
    o = capsys.readouterr().out
    # card L####: rows to fix are only counted by default
    assert "aaaaaaaa" not in o and "[archive] OK 先補 1 份：對不到 session 名 1；逐筆看加 --all" in o
    assert A.main(["--root", str(root), "list", "--projects-dir", str(pdir), "--all"]) == 0
    o = capsys.readouterr().out
    assert "aaaaaaaa" in o and "bbbbbbbb" not in o and "cccccccc" not in o
    assert "對不到 session 名" in o and "先補 1 份" not in o
    A.main(["--root", str(root), "list", "--projects-dir", str(pdir), "--all-projects", "--all"])
    assert "cccccccc" in capsys.readouterr().out


def test_no_return_not_due(env, capsys):
    root, pdir, proj, _ = env
    jsonl(proj, "dddddddd-only", 48)
    A.main(["--root", str(root), "list", "--projects-dir", str(pdir)])
    assert "dddddddd" not in capsys.readouterr().out


def test_hours_setting_and_ready(env, capsys, monkeypatch):
    root, pdir, proj, _ = env
    jsonl(proj, "eeeeeeee-s", 10)
    jsonl(proj, "ffffffff-t", 1)
    raw = root / "20_shared" / "20_work" / "records" / "raw" / "s-e"
    raw.mkdir()
    (raw / "20261122-010000.md").write_text("---\nsession_id: eeeeeeee-s\n---\n原話", encoding="utf-8")
    monkeypatch.setattr(A.C, "load_setting", lambda r, k, d: 8 if k == A.HOURS_KEY else d)
    A.main(["--root", str(root), "list", "--projects-dir", str(pdir), "--all"])
    o = capsys.readouterr().out
    assert "eeeeeeee｜s-e" in o and "原話未彙整" in o and "缺 sessions" in o
    rec = root / "20_shared" / "20_work" / "records"
    (rec / "raw" / ".collected.json").write_text(json.dumps({"files": ["s-e/20261122-010000.md"]}), encoding="utf-8")
    (rec / "sessions").mkdir()
    (rec / "sessions" / "s-e.md").write_text("x", encoding="utf-8")
    A.main(["--root", str(root), "list", "--projects-dir", str(pdir)])
    assert "eeeeeeee｜s-e｜關閉" in (o := capsys.readouterr().out) and "可收" in o


def test_usage_name_map(env):
    root, *_ = env
    us = root / "20_shared" / "20_work" / "usage" / "sessions"
    us.mkdir(parents=True)
    (us / "s-u.json").write_text(json.dumps({"session_id": "uuid-1"}), encoding="utf-8")
    assert A.name_map(root) == {"uuid-1": "s-u"}


def test_missing_projects_dir(env):
    root, pdir, *_ = env
    assert A.main(["--root", str(root), "list", "--projects-dir", str(pdir / "nope")]) == 1


# ---- run: fake claude executable, built by the test ----
FAKE = '''import json, os, sys
log = os.environ["FAKE_LOG"]
mode = os.environ.get("FAKE_MODE", "ok")
with open(log, "a", encoding="utf-8") as f:
    f.write(json.dumps({"argv": sys.argv[1:], "keys": sorted(k for k in os.environ if k.startswith(("ANTHROPIC", "CLAUDE")))}) + "\\n")
a = sys.argv[1:]
if a[0] == "--bg":
    if mode == "fail1":
        print("error: session not found"); sys.exit(1)
    print("backgrounded \\u00b7 ab12cd (idle 0s)")
elif a[0] == "stop":
    if mode == "fail2":
        print("no such session " + a[1]); sys.exit(0)
    print("stopped " + a[1])
'''


def ready_session(root, proj, sid, name, hours_ago):
    jsonl(proj, sid, hours_ago)
    us = root / "20_shared" / "20_work" / "usage" / "sessions"
    us.mkdir(parents=True, exist_ok=True)
    (us / f"{name}.json").write_text(json.dumps({"session_id": sid}), encoding="utf-8")
    rec = root / "20_shared" / "20_work" / "records" / "sessions"
    rec.mkdir(parents=True, exist_ok=True)
    (rec / f"{name}.md").write_text("x", encoding="utf-8")


@pytest.fixture()
def runenv(env, tmp_path, monkeypatch):
    root, pdir, proj, other = env
    launch = root / "20_shared" / "10_agents" / "claude-code" / "launch"
    launch.mkdir(parents=True)
    (launch / "launch.py").write_text("CLEAR_ENV = ('ANTHROPIC_API_KEY', 'ANTHROPIC_AUTH_TOKEN')\n", encoding="utf-8")
    fake = tmp_path / "bin" / "claude_fake.py"
    fake.parent.mkdir()
    fake.write_text(FAKE, encoding="utf-8")
    log = tmp_path / "calls.jsonl"
    monkeypatch.setenv("AI_CLAUDE_BIN", str(fake))
    monkeypatch.setenv("FAKE_LOG", str(log))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "dummy-not-a-key")
    monkeypatch.setenv("CLAUDECODE", "1")
    ready_session(root, proj, "11111111-a", "s-a", 50)
    ready_session(root, proj, "22222222-b", "s-b", 40)
    jsonl(proj, "99999999-new", 1)      # later activity -> both above count as "came back"
    return root, pdir, log


def calls(log):
    return [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines()] if log.exists() else []


def run(root, pdir, *extra):
    return A.main(["--root", str(root), "run", "--projects-dir", str(pdir), *extra])


def logfile(root):
    return root / A.LOG_DIR / f"{NOW:%Y%m%d}.log"


def test_run_dry_does_nothing(runenv, capsys):
    root, pdir, log = runenv
    assert run(root, pdir) == 0
    o = capsys.readouterr().out
    assert "乾跑：會收 11111111｜s-a" in o and "乾跑：2 筆" in o
    assert calls(log) == [] and not logfile(root).exists()


def test_run_success(runenv, capsys):
    root, pdir, log = runenv
    assert run(root, pdir, "--apply") == 0
    c = calls(log)
    assert [x["argv"] for x in c] == [
        ["--bg", "--resume", "11111111-a", "--remote-control", "s-a"], ["stop", "ab12cd"],
        ["--bg", "--resume", "22222222-b", "--remote-control", "s-b"], ["stop", "ab12cd"]]
    assert all(x["keys"] == [] for x in c)          # ANTHROPIC_* and CLAUDE* cleared
    lines = logfile(root).read_text(encoding="utf-8").splitlines()
    assert len(lines) == 3 and lines[0].split("\t")[1:4] == ["11111111-a", "s-a", "OK"]
    assert lines[2].split("\t")[1:] == ["-", "run", "OK", "關閉早於今天 00:00；已收 2 筆"]
    assert "已收 2 筆" in capsys.readouterr().out


def test_run_max(runenv):
    root, pdir, log = runenv
    assert run(root, pdir, "--apply", "--max", "1") == 0
    assert len(calls(log)) == 2


def test_run_step1_fail_stops(runenv, monkeypatch, capsys):
    root, pdir, log = runenv
    monkeypatch.setenv("FAKE_MODE", "fail1")
    assert run(root, pdir, "--apply") == 2
    assert len(calls(log)) == 1                     # no stop, no second session
    o = capsys.readouterr().out
    assert "第 1 步" in o and "後面 1 筆未做" in o
    assert logfile(root).read_text(encoding="utf-8").split("\t")[3] == "FAIL"


def test_run_step2_fail_stops(runenv, monkeypatch, capsys):
    root, pdir, log = runenv
    monkeypatch.setenv("FAKE_MODE", "fail2")
    assert run(root, pdir, "--apply") == 2
    assert [x["argv"][0] for x in calls(log)] == ["--bg", "stop"]
    assert "第 2 步（停 ab12cd）" in capsys.readouterr().out


def test_run_skips_unnamed_and_card_refs(runenv, capsys):
    root, pdir, log = runenv
    cards = root / A.CARDS_DIR
    cards.mkdir(parents=True)
    (cards / "L9999_x.md").write_text("---\nid: L9999\nowner: s-b\n---\n", encoding="utf-8")
    (root / "20_shared" / "20_work" / "usage" / "sessions" / "s-a.json").unlink()
    assert run(root, pdir, "--apply") == 0
    o = capsys.readouterr().out
    assert "SKIP 11111111｜?" in o and "對不到 session 名" in o and "owner 或 previous" in o
    assert calls(log) == []


# ---- card L####: daily cut at today 00:00, extract before archiving ----
def test_run_cut_is_today_midnight(runenv, capsys):
    root, pdir, log = runenv
    ready_session(root, proj_of(pdir), "33333333-c", "s-c", 11)    # 01:00 today -> kept
    ready_session(root, proj_of(pdir), "44444444-d", "s-d", 13)    # 23:00 yesterday -> due
    assert run(root, pdir) == 0
    o = capsys.readouterr().out
    assert "會收 44444444｜s-d" in o and "33333333" not in o and "乾跑：3 筆" in o
    assert run(root, pdir, "--hours", "8") == 0                     # --hours overrides the midnight cut
    assert "會收 33333333｜s-c" in capsys.readouterr().out


def proj_of(pdir):
    return pdir / "C--AI"


def test_run_extracts_before_archive(runenv, capsys):
    root, pdir, log = runenv
    rec = root / "20_shared" / "20_work" / "records"
    raw = rec / "raw" / "s-b"
    raw.mkdir()
    (raw / "20261120-100000.md").write_text("---\nsession_id: 22222222-b\n---\n原話一句", encoding="utf-8")
    (rec / "raw" / "s-a.last.md").write_text("---\ntype: x\n---\n最後回覆全文", encoding="utf-8")
    jsonl(proj_of(pdir), "55555555-a2", 30)                         # same name s-a, 2nd transcript (raw header)
    (rec / "raw" / "s-a").mkdir()
    (rec / "raw" / "s-a" / "20261121-100000.md").write_text("---\nsession_id: 55555555-a2\n---\n再一句", encoding="utf-8")
    (rec / "sessions" / "s-a.md").unlink()
    assert run(root, pdir) == 0
    o = capsys.readouterr().out
    assert "乾跑：收之前會先跑 records.py collect --apply" in o
    assert o.count("乾跑：收之前會先跑 records.py session s-a --apply") == 1
    assert not (rec / "sessions" / "s-a.md").exists() and calls(log) == []
    assert run(root, pdir, "--apply") == 0
    o = capsys.readouterr().out
    assert "已抽：records.py collect --apply" in o and "已抽：records.py session s-a --apply" in o
    assert "最後回覆全文" in (rec / "sessions" / "s-a.md").read_text(encoding="utf-8")
    assert "s-b/20261120-100000.md" in (rec / "raw" / ".collected.json").read_text(encoding="utf-8")
    assert len(calls(log)) == 6 and "已收 3 筆" in o
    assert logfile(root).read_text(encoding="utf-8").splitlines()[-1].split("\t")[1:4] == ["-", "run", "OK"]


def test_run_extract_fail_stops(runenv, monkeypatch, capsys):
    root, pdir, log = runenv
    (root / "20_shared" / "20_work" / "records" / "sessions" / "s-a.md").unlink()
    monkeypatch.setattr(A, "RECORDS_PY", root / "nope.py")
    assert run(root, pdir, "--apply") == 2
    assert "抽取失敗" in capsys.readouterr().out and calls(log) == []


def test_mangle():
    assert A.mangle(Path("C:/X/AI")) == "C--X-AI"
    assert A.mangle(Path("C:/a b/AI")) == "C--a-b-AI"


def test_fixed_values():
    assert A.MAX_DEFAULT == 5 and A.HOURS_DEFAULT == 24
    assert A.LAUNCH_PY == "20_shared/10_agents/claude-code/launch/launch.py"
    assert A.LOG_DIR == "20_shared/20_work/usage/logs/archive"
    assert A.RECORDS_PY == A.HERE.parent / "records" / "records.py" and A.RECORDS_PY.is_file()
    assert A.BG_RE.search("backgrounded · 7f3a (idle 2s)").group(1) == "7f3a"
    assert not A.BG_RE.search("backgrounded · 7f3a (busy)")
    assert A.BG_RE.search("backgrounded � 7f3a (idle 2s)").group(1) == "7f3a"
    assert A.ANSI_RE.sub("", "\x1b[1mstopped\x1b[0m 7f3a") == "stopped 7f3a"
