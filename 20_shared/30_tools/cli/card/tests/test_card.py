import json
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import card  # noqa: E402


@pytest.fixture()
def root(tmp_path, monkeypatch):
    (tmp_path / "10_rulebook").mkdir()
    (tmp_path / "20_shared" / "20_work" / "cards").mkdir(parents=True)
    monkeypatch.setenv("AI_MACHINE", "testbox")
    monkeypatch.delenv("AI_ROOT", raising=False)
    return tmp_path


def run(root, *args):
    return card.main(["--root", str(root), *args])


def new_task(root, title="測試卡", name="t1", extra=()):
    assert run(root, "new", "--kind", "task", "--title", title, "--name", name, *extra, "--apply") == 0
    return sorted(card.cards_dir(root).glob(f"*_{name}.md"))[0]


def test_stats_return_rate(root, capsys):
    a, b = new_task(root, name="a"), new_task(root, name="b")
    new_task(root, name="c")  # never reviewed: not counted
    a.write_text(a.read_text(encoding="utf-8").replace("## Result", "2026-11-22 10:00 lead 退回：補 D3\n"
                 "2026-11-22 11:00 lead 退回：補 D4\n## Result"), encoding="utf-8")
    b.write_text(b.read_text(encoding="utf-8").replace("## Result", "2026-11-22 10:00 lead 收件\n## Result"),
                 encoding="utf-8")
    capsys.readouterr()
    assert run(root, "stats") == 0
    out = capsys.readouterr().out
    assert "退回 2 次" in out and "審過 2 張，退回過 1 張（退回率 50%），退回 2 次" in out


def test_new_dry_run_does_not_write(root, capsys):
    assert run(root, "new", "--kind", "task", "--title", "x", "--name", "a") == 0
    assert "乾跑" in capsys.readouterr().out
    assert not list(card.cards_dir(root).glob("*.md"))
    assert not (card.cards_dir(root) / ".counter.json").exists()


def test_new_task_and_lint_clean(root):
    p = new_task(root, extra=("--rules", "engineering/code,data/naming"))
    prefix = "W"
    assert p.name == f"{prefix}0001_t1.md"
    c = card.read_card(p)
    assert c["head"]["id"] == f"{prefix}0001"
    assert c["head"]["rules"] == ["engineering/code", "data/naming"]
    assert c["head"]["owner"] == ""
    assert c["order"] == card.SECTIONS
    assert card.lint_card(p) == []
    counter = json.loads((card.cards_dir(root) / ".counter.json").read_text(encoding="utf-8"))
    assert counter["seq"] == 1
    p2 = new_task(root, name="t2")
    assert p2.name.startswith(f"{prefix}0002_")


def test_role_prefix_defaults():
    assert card.ROLE_PREFIX == {"worker": "W", "sub-lead": "S", "lead": "M"}
    assert card.card_role("lead", "lead") == "lead"
    assert card.card_role("lead", "lead-games") == "sub-lead"
    for kind in ("task", "project", "check"):
        assert card.card_role(kind, "x") == "worker"


def test_new_prefix_by_role_and_global_number(root):
    """One number sequence across roles; old machine-letter cards and counter keys are continued, not renumbered."""
    (card.cards_dir(root) / "L0041_old.md").write_text("x", encoding="utf-8")
    (card.cards_dir(root) / ".counter.json").write_text('{"L": 40, "X": 0}', encoding="utf-8")
    assert run(root, "new", "--kind", "lead", "--title", "總 lead", "--short", "lead", "--apply") == 0
    assert run(root, "new", "--kind", "lead", "--title", "s", "--short", "lead-games", "--apply") == 0
    w = new_task(root)
    names = sorted(p.name for p in card.cards_dir(root).glob("*.md"))
    assert names == ["L0041_old.md", "M0042_lead.md", "S0043_lead-games.md", "W0044_t1.md"]
    assert card.read_card(w)["head"]["id"] == "W0044"
    data = json.loads((card.cards_dir(root) / ".counter.json").read_text(encoding="utf-8"))
    assert data == {"L": 40, "X": 0, "seq": 44}


def test_role_prefix_from_settings(root, monkeypatch):
    monkeypatch.setattr(card, "load_setting",
                        lambda r, k, d: {"worker": "Q", "lead": "bad"} if k == "common.card.role_prefix" else d)
    assert card.role_prefix(root, "worker") == "Q"
    assert card.role_prefix(root, "lead") == "M"  # invalid value falls back
    assert card.role_prefix(root, "sub-lead") == "S"
    assert new_task(root).name.startswith("Q0001_")


def test_machine_prefix_from_settings_table(root, monkeypatch):
    d = root / "10_rulebook" / "50_settings" / "machines"
    d.mkdir(parents=True)
    table = {"table": "machines.linux", "entries": [{"id": "machines.linux.card_prefix", "value": "X"},
                                                    {"id": "machines.linux.hostname",
                                                     "value": card.socket.gethostname()}]}
    (d / "linux.json").write_text(json.dumps(table), encoding="utf-8")
    monkeypatch.delenv("AI_MACHINE")
    assert card.machine_prefix(root) == "X"
    monkeypatch.setenv("AI_MACHINE", "laptop")
    (d / "laptop.json").write_text(json.dumps({"entries": [{"id": "machines.laptop.card_prefix", "value": "L"}]}),
                                   encoding="utf-8")
    assert card.machine_prefix(root) == "L"


def test_counter_respects_existing_ids(root):
    (card.cards_dir(root) / "W0041_old.md").write_text("x", encoding="utf-8")
    p = new_task(root)
    assert p.name.startswith("W0042_")


def test_parallel_numbering_unique(root):
    errs = []

    def worker(i):
        try:
            card.take_id(root, "L", True)
        except Exception as e:  # noqa: BLE001
            errs.append(e)
    ts = [threading.Thread(target=worker, args=(i,)) for i in range(8)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert not errs
    data = json.loads((card.cards_dir(root) / ".counter.json").read_text(encoding="utf-8"))
    assert data["seq"] == 8


CHILD = r'''
import sys, time
sys.path.insert(0, sys.argv[1])
import card
from pathlib import Path
orig = card.existing_max
def slow(r, p=None):
    print("inside", flush=True)
    time.sleep(float(sys.argv[3]))
    return orig(r, p)
card.existing_max = slow
print(card.take_id(Path(sys.argv[2]), "L", True), flush=True)
'''


def spawn_holder(root, seconds):
    env = dict(card.os.environ, AI_MACHINE="testbox")
    p = subprocess.Popen([sys.executable, "-c", CHILD, str(Path(card.__file__).parent), str(root), str(seconds)],
                         stdout=subprocess.PIPE, env=env)
    assert p.stdout.readline().strip() == b"inside"
    return p


def test_held_lock_with_old_leftover_file_is_not_broken(root):
    """2026-11-23 two callers got the same id: a lock older than `stale` was broken while still held."""
    leftover = card.cards_dir(root) / ".counter.json.lock"
    leftover.write_text("999", encoding="utf-8")
    old = time.time() - 600
    card.os.utime(leftover, (old, old))
    p = spawn_holder(root, 2)
    try:
        with pytest.raises(card.CardError):
            card.take_id(root, "L", True, timeout=0.3)
        assert card.take_id(root, "L", True, timeout=10) == "L0002"
    finally:
        assert p.stdout.read().strip() == b"L0001"
        p.wait()


def test_killed_holder_releases_lock(root):
    p = spawn_holder(root, 30)
    p.kill()
    p.wait()
    p.stdout.close()
    t0 = time.monotonic()
    assert card.take_id(root, "L", True, timeout=5) == "L0001"
    assert time.monotonic() - t0 < 5


def test_parallel_processes_unique(root):
    code = ("import sys; sys.path.insert(0, sys.argv[1]); import card; from pathlib import Path; "
            "print(card.take_id(Path(sys.argv[2]), 'L', True))")
    env = dict(card.os.environ, AI_MACHINE="testbox")
    ps = [subprocess.Popen([sys.executable, "-c", code, str(Path(card.__file__).parent), str(root)],
                           stdout=subprocess.PIPE, env=env) for _ in range(6)]
    ids = [p.communicate()[0].strip() for p in ps]
    assert sorted(ids) == [b"L%04d" % i for i in range(1, 7)]
    assert json.loads((card.cards_dir(root) / ".counter.json").read_text(encoding="utf-8"))["seq"] == 6


def test_new_with_args_fills_sections(root):
    p = new_task(root, extra=("--goal", "做 A", "--done", "- D1 測試過\n- D2 commit", "--scope", "- 可寫：`20_shared/x/`",
                              "--now", "建卡", "--next", "派工"))
    c = card.read_card(p)
    assert c["sections"]["Goal"] == "做 A"
    assert c["sections"]["Done when"] == "- D1 測試過\n- D2 commit"
    assert c["sections"]["Scope"] == "- 可寫：`20_shared/x/`"
    assert c["state"]["Now"] == "建卡" and c["state"]["Next"] == "派工" and c["state"]["Open"] == ""
    assert card.lint_card(p) == []


def test_new_from_file_and_arg_override(root, tmp_path):
    f = tmp_path / "body.md"
    f.write_text("## Goal\n檔內目標\n\n## Done when\n- D1\n\n## Scope\n- 不做：x\n\n## State\n- Now: 檔內\n"
                 "- Next: 1 a\n  2 b\n", encoding="utf-8")
    p = new_task(root, extra=("--from", str(f), "--goal", "參數蓋過"))
    c = card.read_card(p)
    assert c["sections"]["Goal"] == "參數蓋過"
    assert c["sections"]["Done when"] == "- D1" and c["sections"]["Scope"] == "- 不做：x"
    assert c["state"]["Now"] == "檔內" and c["state"]["Next"] == "1 a\n2 b"
    assert c["order"] == card.SECTIONS and card.lint_card(p) == []


def test_new_from_file_rejects_other_sections(root, tmp_path):
    f = tmp_path / "bad.md"
    f.write_text("## Log\nx\n", encoding="utf-8")
    assert run(root, "new", "--kind", "task", "--title", "x", "--name", "a", "--from", str(f), "--apply") == 1  # co-04: refused, nothing changed
    f.write_text("## State\n- Later: x\n", encoding="utf-8")
    assert run(root, "new", "--kind", "task", "--title", "x", "--name", "a", "--from", str(f), "--apply") == 1  # co-04: refused, nothing changed
    assert not list(card.cards_dir(root).glob("*.md"))
    assert not (card.cards_dir(root) / ".counter.json").exists()


def test_new_dry_run_with_fill_does_not_write(root, capsys):
    assert run(root, "new", "--kind", "task", "--title", "x", "--name", "a", "--goal", "g") == 0
    assert "寫入 Goal" in capsys.readouterr().out
    assert not list(card.cards_dir(root).glob("*.md"))


def test_non_ascii_title_without_short_rejected(root, capsys):
    assert run(root, "new", "--kind", "task", "--title", "中文標題", "--apply") == 1
    assert "--short" in capsys.readouterr().out
    assert list(card.cards_dir(root).glob("*.md")) == []
    assert run(root, "new", "--kind", "task", "--title", "中文標題", "--short", "zh-title", "--apply") == 0
    p = next(card.cards_dir(root).glob("*.md"))
    assert p.name.isascii() and p.name.endswith("_zh-title.md")
    assert p.name.split("_")[0].endswith("0001")  # rejected run took no id


def test_bad_short_rejected(root):
    for bad in ["Zh-Title", "zh_title", "zh--title", "-zh", "中文", "a b"]:
        assert run(root, "new", "--kind", "task", "--title", "x", f"--short={bad}", "--apply") == 1, bad
    assert list(card.cards_dir(root).glob("*.md")) == []


def test_ascii_title_derives_kebab(root):
    assert run(root, "new", "--kind", "task", "--title", "Fix Card: Slug", "--apply") == 0
    assert next(card.cards_dir(root).glob("*.md")).name.endswith("_fix-card-slug.md")


def test_lint_skills_and_scope_write_line(root):
    assert run(root, "new", "--kind", "lead", "--title", "總 lead", "--short", "lead-main", "--apply") == 0
    p =next(card.cards_dir(root).glob("*_lead-*.md"))
    text = p.read_text(encoding="utf-8")
    assert "skills: []" in text and card.lint_card(p) == []
    p.write_text(text.replace("## Scope\n", "## Scope\n- 可寫：`20_shared/x/`\n"), encoding="utf-8")
    assert card.lint_card(p) == []
    p.write_text(text.replace("## Scope\n", "## Scope\n- 可寫：全部\n").replace("skills: []", "skills: x"), encoding="utf-8")
    probs = "\n".join(card.lint_card(p))
    assert "Scope 的可寫行要用反引號寫路徑" in probs and "skills 應為清單" in probs


def test_lead_and_project(root):
    assert run(root, "new", "--kind", "lead", "--title", "總 lead", "--short", "lead-main", "--apply") == 0
    leads = list(card.cards_dir(root).glob("*_lead-*.md"))
    assert len(leads) == 1 and card.lint_card(leads[0]) == []
    assert run(root, "new", "--kind", "lead", "--title", "x", "--name", "boss", "--apply") == 1  # co-04: refused, nothing changed
    proj = root / "30_workspace" / "30_projects" / "demo"
    proj.mkdir(parents=True)
    assert run(root, "new", "--kind", "project", "--title", "示範", "--project", str(proj), "--apply") == 0
    assert (proj / "card.md").is_file()
    assert card.lint_card(proj / "card.md") == []
    assert run(root, "new", "--kind", "project", "--title", "again", "--project", str(proj), "--apply") == 1  # co-04: refused, nothing changed
    assert len(card.all_cards(root)) == 2


def test_title_with_colon_round_trips(root):
    p = new_task(root, title="修正: 標題 # 有符號")
    assert card.read_card(p)["head"]["title"] == "修正: 標題 # 有符號"


def test_set_log_state(root, capsys):
    p = new_task(root)
    cid = card.read_card(p)["head"]["id"]
    assert run(root, "set", cid, "--status", "doing", "--owner", "s-a") == 0
    assert card.read_card(p)["head"]["status"] == "todo"  # dry run
    assert run(root, "set", cid, "--status", "doing", "--owner", "s-a", "--apply") == 0
    h = card.read_card(p)["head"]
    assert h["status"] == "doing" and h["owner"] == "s-a"
    assert run(root, "set", cid, "--status", "bogus", "--apply") == 1  # co-04: refused, nothing changed
    assert run(root, "log", cid, "做完第 1 步\n第二行", "--apply") == 0
    logs = card.log_lines(card.read_card(p))
    assert logs[-1][1] == "做完第 1 步 第二行"
    assert run(root, "state", cid, "--now", "寫測試", "--next", "跑測試", "--apply") == 0
    st = card.read_card(p)["state"]
    assert st["Now"] == "寫測試" and st["Next"] == "跑測試" and st["Waiting"] == ""
    assert card.lint_card(p) == []
    assert run(root, "show", cid) == 0
    assert "- Now: 寫測試" in capsys.readouterr().out


def test_state_continuation_replaced(root):
    p = new_task(root)
    t = p.read_text(encoding="utf-8").replace("- Notes:", "- Notes: a\n  more\n  more2")
    p.write_text(t, encoding="utf-8")
    assert card.read_card(p)["state"]["Notes"] == "a\nmore\nmore2"
    run(root, "state", str(p), "--notes", "b", "--apply")
    assert card.read_card(p)["state"]["Notes"] == "b"
    assert "more2" not in p.read_text(encoding="utf-8")


def test_state_field_replaces_only_that_item(root, tmp_path):
    p = new_task(root)
    run(root, "state", str(p), "--now", "舊", "--notes", "留著", "--apply")
    lf = p.read_bytes().replace(b"## Log\n", b"## Log\n2026-01-01 00:00 x  \n")
    for nl in (b"\n", b"\r\n"):
        p.write_bytes(lf.replace(b"\n", nl))
        before = p.read_bytes()
        assert run(root, "state", str(p), "--field", "next", "--text", "新的下一步", "--apply") == 0
        old_lines, new_lines = before.split(nl), p.read_bytes().split(nl)
        assert len(old_lines) == len(new_lines)
        diff = [(o, n) for o, n in zip(old_lines, new_lines) if o != n]
        assert diff == [(b"- Next:", "- Next: 新的下一步".encode("utf-8"))]


def test_state_field_unknown_exit1_no_write(root, capsys):
    p = new_task(root)
    before = p.read_bytes()
    assert run(root, "state", str(p), "--field", "Later", "--text", "x", "--apply") == 1
    assert p.read_bytes() == before
    assert "State 沒有 Later 欄" in capsys.readouterr().out


def test_state_waiting_bad_until_exit1_no_write(root, capsys):
    # L####: lead<N> `state --field Waiting ... until: 02:20` was accepted; the next `do` failed lint
    p = new_task(root)
    before = p.read_bytes()
    assert run(root, "state", str(p), "--field", "Waiting", "--text", "等回報。until: 02:20", "--apply") == 1
    assert p.read_bytes() == before
    assert "until 時刻格式錯：02:20" in capsys.readouterr().out
    assert run(root, "state", str(p), "--waiting", "等回報。until: 02:20", "--apply") == 1
    assert p.read_bytes() == before
    assert run(root, "state", str(p), "--field", "Waiting", "--text", "等回報。until: 2026-11-28T02:20", "--apply") == 0
    assert card.lint_card(p) == []


def test_state_field_special_chars_verbatim(root, tmp_path):
    p = new_task(root)
    s = r"a\b\x $HOME `cmd` \n $(rm) ${a}"
    assert run(root, "state", str(p), "--field", "Open", "--text", s, "--apply") == 0
    assert card.read_card(p)["state"]["Open"] == s
    f = tmp_path / "notes.txt"
    f.write_bytes(s.encode("utf-8"))
    assert run(root, "state", str(p), "--field", "Notes", "--from", str(f)) == 0
    assert card.read_card(p)["state"]["Notes"] == ""  # dry run
    assert run(root, "state", str(p), "--field", "Notes", "--from", str(f), "--apply") == 0
    assert card.read_card(p)["state"]["Notes"] == s
    assert run(root, "state", str(p), "--field", "Notes", "--apply") == 1  # needs --text or --from


def test_lint_state_field_over_limit_warns_only(root, capsys):
    p = new_task(root)
    # state refuses over-limit items since L####; an older card may still hold them
    card.edit_card(p, lambda ct: (ct.set_state("Now", "字" * 301), ct.set_state("Next", "字" * 600)), True)
    capsys.readouterr()
    assert run(root, "lint", str(p)) == 0
    o = capsys.readouterr().out
    assert "[card] WARN" in o and "Now 301 字，超過上限 300" in o
    assert "Next" not in o.split("超過上限 300")[-1].split("\n")[0]
    assert o.strip().splitlines()[-1].startswith("[card] OK")


def test_lint_state_field_within_limit_no_warn(root, capsys):
    p = new_task(root)
    run(root, "state", str(p), "--now", "字" * 300, "--apply")
    capsys.readouterr()
    assert run(root, "lint", str(p)) == 0
    assert "WARN" not in capsys.readouterr().out


def test_state_field_limits_from_settings(root):
    assert card.state_field_limits(root) == card.STATE_FIELD_MAX_DEFAULT
    assert card.STATE_FIELD_MAX_DEFAULT == {"now": 300, "next": 600, "waiting": 300,
                                            "open": 1000, "running": 300, "notes": 1000}
    d = root / "20_shared" / "30_tools" / "cli" / "settings"
    d.mkdir(parents=True)
    (d / "settings.py").write_text(
        "def load_value(k):\n    return {'common.card.state_field_max_chars': {'now': 10}}.get(k)\n", encoding="utf-8")
    assert card.state_field_limits(root)["now"] == 10
    assert card.state_field_limits(root)["notes"] == 1000


def test_list_filters(root, capsys):
    a = new_task(root, name="a")
    new_task(root, name="b")
    run(root, "set", str(a), "--status", "doing", "--owner", "s1", "--apply")
    capsys.readouterr()
    run(root, "list", "--status", "doing")
    o = capsys.readouterr().out
    assert "_a.md" in o and "_b.md" not in o
    run(root, "list", "--owner", "s1")
    assert "_a.md" in capsys.readouterr().out


def test_lint_catches_problems(root):
    p = new_task(root)
    t = p.read_text(encoding="utf-8")
    t = t.replace("kind: task", "kind: chore").replace("tier: strong/medium", "tier: big")
    t = t.replace("## Decisions\n", "## Decisions\n無時刻的一行\n")
    t = t.replace("- Running:\n", "")
    t += "\n".join(f"x{i}" for i in range(3))
    p.write_text(t, encoding="utf-8")
    probs = "\n".join(card.lint_card(p))
    assert "kind" in probs and "tier" in probs
    assert "Decisions 每行" in probs
    assert "State 應依序有 6 項" in probs
    assert run(root, "lint", str(p)) == 1


def test_lint_state_too_long_and_missing_section(root):
    p = new_task(root)
    t = p.read_text(encoding="utf-8").replace("- Notes:", "- Notes: x\n" + "\n".join(f"  l{i}" for i in range(12)))
    t = t.replace("## Result\n", "")
    p.write_text(t, encoding="utf-8")
    probs = "\n".join(card.lint_card(p))
    assert "超過 15 行" in probs and "缺段 ## Result" in probs


def test_lint_all_default(root):
    new_task(root)
    assert run(root, "lint") == 0


def test_project_template_is_not_a_card(root, capsys):
    new_task(root)
    tpl = root / "30_workspace" / "30_projects" / "_template"
    tpl.mkdir(parents=True)
    (tpl / "card.md").write_text("---\ntype: Card\nid: <card.py new 取號>\ncreated: <YYYY-MM-DD>\n---\n",
                                 encoding="utf-8")
    real = root / "30_workspace" / "30_projects" / "demo"
    real.mkdir(parents=True)
    assert run(root, "new", "--kind", "project", "--title", "示範", "--project", str(real), "--apply") == 0
    assert tpl / "card.md" not in card.all_cards(root)
    assert len(card.all_cards(root)) == 2
    capsys.readouterr()
    assert run(root, "lint") == 0
    assert "_template" not in capsys.readouterr().out


def test_find_card_missing(root):
    assert run(root, "show", "L9999") == 1  # co-04: refused, nothing changed


BRIEF_RESULT = (
    "## Result\n"
    "03:36 LX done：首行結果\n"
    "證據：abc123；pytest 5 passed\n"
    "沒做或做不到：某項未查證\n"
    "和卡不同之處：不該印\n"
    "待使用者定：選 A 或 B\n"
    "\n### 細節\n"
    "1. 細節第 1 項不該印\n"
)

BRIEF_REVIEW = (
    "---\ntype: Review\ncard: X\n---\n"
    "03:30 卡 X 審查：要補 2 項\n"
    "過：D1 D2\n"
    "1. 第 1 個問題\n"
    "2. 第 2 個問題\n"
    "D5 效益：不該印\n"
    "未查證：不該印\n"
)


def _brief_card(root):
    p = new_task(root, name="brief")
    cid = card.read_card(p)["head"]["id"]
    assert run(root, "state", cid, "--now", "做 brief", "--apply") == 0
    p.write_text(p.read_text(encoding="utf-8").rstrip("\n") + "\n" + BRIEF_RESULT, encoding="utf-8")
    return p, cid


def test_show_brief_without_review(root, capsys):
    p, cid = _brief_card(root)
    capsys.readouterr()
    assert run(root, "show", cid, "--brief") == 0
    out = capsys.readouterr().out.splitlines()
    assert out[0] == f"# {p}"
    assert "Now: 做 brief" in out
    for want in ("03:36 LX done：首行結果", "證據：abc123；pytest 5 passed",
                 "沒做或做不到：某項未查證", "待使用者定：選 A 或 B"):
        assert want in out
    joined = "\n".join(out)
    assert "不該印" not in joined
    assert "type: Card" not in joined and "Next:" not in joined
    assert "reviews" not in joined


def test_show_brief_with_review(root, capsys):
    p, cid = _brief_card(root)
    rd = card.cards_dir(root) / "reviews"
    rd.mkdir()
    (rd / f"{cid}.md").write_text(BRIEF_REVIEW.replace("X", cid), encoding="utf-8")
    capsys.readouterr()
    assert run(root, "show", cid, "--brief") == 0
    out = capsys.readouterr().out.splitlines()
    i = out.index(f"## reviews/{cid}.md")
    assert out[i + 1:] == [f"03:30 卡 {cid} 審查：要補 2 項", "1. 第 1 個問題", "2. 第 2 個問題"]
    assert "不該印" not in "\n".join(out)


def test_show_brief_empty_result(root, capsys):
    p = new_task(root, name="empty")
    cid = card.read_card(p)["head"]["id"]
    capsys.readouterr()
    assert run(root, "show", cid, "--brief") == 0
    out = capsys.readouterr().out.splitlines()
    assert "## Result" in out
    assert out[out.index("## Result") + 1] == "（空）"


def test_load_setting_default_and_value(root):
    assert card.load_setting(root, "common.session.standby_minutes", 20) == 20
    d = root / "20_shared" / "30_tools" / "cli" / "settings"
    d.mkdir(parents=True)
    (d / "settings.py").write_text("def load_value(k):\n    return {'a.b': 5}.get(k)\n", encoding="utf-8")
    assert card.load_setting(root, "a.b", 1) == 5
    assert card.load_setting(root, "x", 1) == 1
