import argparse
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import session_stop as S  # noqa: E402

C = S.C


@pytest.fixture()
def root(tmp_path, monkeypatch):
    (tmp_path / "10_rulebook").mkdir()
    (tmp_path / "20_shared" / "20_work" / "cards").mkdir(parents=True)
    monkeypatch.setenv("AI_MACHINE", "testbox")
    return tmp_path


def make_card(root, owner, previous, logs=()):
    C.main(["--root", str(root), "new", "--kind", "task", "--title", "t", "--name", "s", "--apply"])
    p = next(C.cards_dir(root).glob("*_s.md"))
    C.main(["--root", str(root), "set", str(p), "--owner", owner, "--previous", previous, "--apply"])
    for ln in logs:
        C.main(["--root", str(root), "log", str(p), ln, "--apply"])
    return p


PROCS = [
    {"pid": 1, "ppid": 0, "name": "explorer.exe", "cmd": "explorer"},
    {"pid": 10, "ppid": 1, "name": "pwsh.exe", "cmd": "pwsh -File C:\\X\\launch\\launch.ps1 -Inner"},
    {"pid": 11, "ppid": 10, "name": "claude.exe", "cmd": "claude.exe -n s-old --remote-control s-old"},
    {"pid": 12, "ppid": 11, "name": "node.exe", "cmd": "node mcp"},
    {"pid": 20, "ppid": 1, "name": "claude.exe", "cmd": 'claude.exe --name "s-new"'},
    {"pid": 21, "ppid": 20, "name": "pwsh.exe", "cmd": "pwsh -c tool"},
    {"pid": 30, "ppid": 1, "name": "claude.exe", "cmd": "claude.exe -n dup"},
    {"pid": 31, "ppid": 1, "name": "claude.exe", "cmd": "claude.exe -n dup"},
]


def args(name, card, caller, apply=False):
    return argparse.Namespace(name=name, card=str(card), as_=caller, apply=apply)


def test_session_name_and_claude():
    assert S.session_name('claude -n "a b"') == "a b"
    assert S.session_name("claude --name=x") == "x"
    assert S.session_name("claude") is None
    assert S.is_claude({"name": "node", "cmd": "node /usr/lib/claude --name x"})


def test_permit_rules(root):
    p = make_card(root, "s-new", "s-old", ["交棒：s-old → s-new；s-old 待命，不改檔"])
    c = C.read_card(p)
    assert S.permit(c, "s-old", "s-new")[0]              # successor closes predecessor
    assert S.permit(c, "s-new", "s-old")[0]              # predecessor closes the successor it opened
    assert not S.permit(c, "s-old", "s-old")[0]          # self
    assert not S.permit(c, "s-zzz", "s-new")[0]          # unrelated
    assert not S.permit(c, "s-new", "s-zzz")[0]


def test_permit_after_release(root):
    p = make_card(root, "s-new", "", ["放行關前任：s-old（上任 25 分）"])
    assert S.permit(C.read_card(p), "s-old", "s-new")[0]


def test_dry_run_and_apply(root, capsys):
    p = make_card(root, "s-new", "s-old")
    killed = []
    state = {"procs": list(PROCS)}

    def lister():
        return state["procs"]

    def killer(procs, pid):
        killed.append(pid)
        drop = {pid, *S.descendants(procs, pid)}
        state["procs"] = [x for x in procs if x["pid"] not in drop]

    assert S.stop(args("s-old", p, "s-new"), root, lister, killer, self_pid=21) == 0
    assert not killed and "乾跑" in capsys.readouterr().out
    assert S.stop(args("s-old", p, "s-new", True), root, lister, killer, self_pid=21) == 0
    assert killed == [10]  # launcher shell is the tree top
    c = C.read_card(p)
    assert c["head"]["previous"] == ""
    assert C.log_lines(c)[-1][1].startswith("已關 session s-old")


def test_refusals(root):
    p = make_card(root, "s-new", "s-old")
    assert S.stop(args("s-zzz", p, "s-new"), root, lambda: PROCS, None, self_pid=21) == 1
    assert S.stop(args("s-new", p, "s-old"), root, lambda: PROCS, None, self_pid=11) == 1  # no handoff line


def test_ambiguous_and_missing(root):
    procs = PROCS
    assert S.pick(procs, "dup", 21)[0] is None
    assert S.pick(procs, "nobody", 21)[0] is None
    assert S.pick(procs, "s-new", 21)[0] is None  # pid 20 is an ancestor of 21 (caller itself)
    assert S.pick(procs, "s-old", 21)[0]["pid"] == 11


def test_still_running_returns_2(root):
    p = make_card(root, "s-new", "s-old")
    assert S.stop(args("s-old", p, "s-new", True), root, lambda: PROCS, lambda procs, pid: None, self_pid=21) == 2


def test_main_rejects_wildcard(root):
    assert S.main(["--name", "s-*", "--card", "x", "--as", "y", "--root", str(root)]) == 1


# ---------------------------------------------------------------- lead closes worker / reviewer

def lead_card(root, short, owner, previous=""):
    C.main(["--root", str(root), "new", "--kind", "lead", "--title", "t", "--name", short, "--apply"])
    p = next(C.cards_dir(root).glob(f"*_{short}.md"))
    C.main(["--root", str(root), "set", str(p), "--owner", owner, "--previous", previous, "--apply"])
    assert C.read_card(p)["head"]["kind"] == "lead"
    return p


def launch_rec(root, session, role):
    d = root / "20_shared" / "20_work" / "usage" / "launch"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{session}.json").write_text(json.dumps({"session": session, "role": role, "pid": 99}), encoding="utf-8")


LEAD_PROCS = [
    {"pid": 1, "ppid": 0, "name": "explorer.exe", "cmd": "explorer"},
    {"pid": 40, "ppid": 1, "name": "claude.exe", "cmd": "claude.exe -n lead"},
    {"pid": 41, "ppid": 40, "name": "pwsh.exe", "cmd": "pwsh -c tool"},
    {"pid": 50, "ppid": 1, "name": "claude.exe", "cmd": "claude.exe -n builder-L0099"},
    {"pid": 51, "ppid": 50, "name": "node.exe", "cmd": "node mcp"},
    {"pid": 60, "ppid": 1, "name": "claude.exe", "cmd": "claude.exe -n reviewer-L0099"},
    {"pid": 70, "ppid": 1, "name": "claude.exe", "cmd": "claude.exe -n w-dup"},
    {"pid": 71, "ppid": 1, "name": "claude.exe", "cmd": "claude.exe -n w-dup"},
    {"pid": 80, "ppid": 1, "name": "claude.exe", "cmd": "claude.exe -n w-gone"},
]


def test_lead_closes_worker(root, capsys):
    p = lead_card(root, "lead", "lead")
    launch_rec(root, "builder-L0099", "worker")
    killed = []
    state = {"procs": list(LEAD_PROCS)}

    def killer(procs, pid):
        killed.append(pid)
        drop = {pid, *S.descendants(procs, pid)}
        state["procs"] = [x for x in procs if x["pid"] not in drop]

    assert S.stop(args("builder-L0099", p, "lead"), root, lambda: state["procs"], killer, self_pid=41) == 0
    assert not killed and "乾跑" in capsys.readouterr().out
    assert S.stop(args("builder-L0099", p, "lead", True), root, lambda: state["procs"], killer, self_pid=41) == 0
    assert killed == [50]
    assert C.log_lines(C.read_card(p))[-1][1] == "已關 session builder-L0099（pid 50，由 lead）"


def test_lead_permits_reviewer(root):
    p = lead_card(root, "lead", "lead")
    launch_rec(root, "reviewer-L0099", "reviewer")
    ok, why = S.permit(C.read_card(p), "reviewer-L0099", "lead", root)
    assert ok and "reviewer" in why


def refused(capsys, a, root, procs=LEAD_PROCS, self_pid=41):
    assert S.stop(a, root, lambda: procs, None, self_pid=self_pid) == 1
    o = capsys.readouterr().out
    assert "STOP 拒：" in o
    return o


def test_lead_refuses_self(root, capsys):
    p = lead_card(root, "lead", "lead")
    launch_rec(root, "lead", "worker")
    assert "不關自己" in refused(capsys, args("lead", p, "lead"), root)


def test_lead_refuses_self_by_process(root, capsys):
    p = lead_card(root, "lead", "lead")
    launch_rec(root, "builder-L0099", "worker")
    # caller pid 51 descends from builder-L#### (pid 50): target is the caller itself
    assert "呼叫者自己" in refused(capsys, args("builder-L0099", p, "lead"), root, self_pid=51)


def test_lead_skips_no_process(root, capsys):
    # A gone process is SKIP, exit 0 (was a refusal)
    p = lead_card(root, "lead", "lead")
    launch_rec(root, "w-none", "worker")
    assert S.stop(args("w-none", p, "lead"), root, lambda: LEAD_PROCS, None, self_pid=41) == 0
    assert "SKIP w-none 的行程已不在" in capsys.readouterr().out


def test_lead_refuses_ambiguous(root, capsys):
    p = lead_card(root, "lead", "lead")
    launch_rec(root, "w-dup", "worker")
    assert "對到 2 個行程" in refused(capsys, args("w-dup", p, "lead"), root)


@pytest.mark.parametrize("name", ["w-*", "w gone", "w?", "w[1]"])
def test_lead_refuses_wildcard_and_space(root, capsys, name):
    p = lead_card(root, "lead", "lead")
    assert S.main(["--name", name, "--card", str(p), "--as", "lead", "--root", str(root)]) == 1
    assert "萬用字元與空白" in capsys.readouterr().out


def test_worker_cannot_close_others(root, capsys):
    p = lead_card(root, "lead", "lead")
    launch_rec(root, "w-gone", "worker")
    assert "不是這張 lead 卡的 owner" in refused(capsys, args("w-gone", p, "builder-L0099"), root)


def test_task_card_not_lead(root, capsys):
    p = make_card(root, "lead", "")
    launch_rec(root, "w-gone", "worker")
    assert "不是 lead 卡" in refused(capsys, args("w-gone", p, "lead"), root)


def test_lead_refuses_no_launch_record(root, capsys):
    p = lead_card(root, "lead", "lead")
    assert "沒有啟動紀錄" in refused(capsys, args("w-gone", p, "lead"), root)


@pytest.mark.parametrize("role", ["lead", "sub-lead", "assistant", ""])
def test_lead_refuses_other_roles(root, capsys, role):
    p = lead_card(root, "lead", "lead")
    launch_rec(root, "w-gone", role)
    assert "只收 worker、reviewer" in refused(capsys, args("w-gone", p, "lead"), root)


def test_lead_refuses_session_mismatch(root, capsys):
    p = lead_card(root, "lead", "lead")
    d = root / "20_shared" / "20_work" / "usage" / "launch"
    d.mkdir(parents=True, exist_ok=True)
    rec = {"session": "builder-L0099", "role": "worker", "pid": 99}
    (d / "w-gone.json").write_text(json.dumps(rec), encoding="utf-8")
    o = refused(capsys, args("w-gone", p, "lead"), root)
    assert "啟動紀錄的 session 名和對象不一致（紀錄=builder-L0099，對象=w-gone）" in o
    assert "只收 worker、reviewer" not in o


@pytest.mark.parametrize("field", ["owner", "previous"])
def test_lead_refuses_lead_holder(root, capsys, field):
    p = lead_card(root, "lead", "lead")
    other = {"owner": "w-gone", "previous": ""} if field == "owner" else {"owner": "lead2", "previous": "w-gone"}
    lead_card(root, "lead2", other["owner"], other["previous"])
    launch_rec(root, "w-gone", "worker")
    assert "lead 卡的 owner 或 previous" in refused(capsys, args("w-gone", p, "lead"), root)


def test_launch_record_rejects_path_names(root):
    launch_rec(root, "w-gone", "worker")
    assert S.launch_record(root, "w-gone")["role"] == "worker"
    for bad in ["../launch/w-gone", "..", "a\\b", "a/b", "c:x"]:
        assert S.launch_record(root, bad) is None


# ---------------------------------------------------------------- lead closes sub-lead

SUB_PROCS = LEAD_PROCS + [
    {"pid": 90, "ppid": 1, "name": "claude.exe", "cmd": "claude.exe -n sub-lead-mkt"},
    {"pid": 91, "ppid": 90, "name": "node.exe", "cmd": "node mcp"},
    {"pid": 95, "ppid": 1, "name": "claude.exe", "cmd": "claude.exe -n sub-lead-ops"},
    {"pid": 96, "ppid": 95, "name": "pwsh.exe", "cmd": "pwsh -c tool"},
]


def sub_setup(root, running=""):
    """Main lead card (short 'lead', owner lead) + sub-lead cards lead-mkt / lead-ops with launch records."""
    main = lead_card(root, "lead", "lead")
    mkt = lead_card(root, "lead-mkt", "sub-lead-mkt")
    ops = lead_card(root, "lead-ops", "sub-lead-ops")
    launch_card_rec(root, "sub-lead-mkt", "sub-lead", mkt)
    launch_card_rec(root, "sub-lead-ops", "sub-lead", ops)
    if running:
        C.edit_card(mkt, lambda ct: ct.set_state("Running", running), True)
    return main, mkt, ops


def test_lead_closes_sub_lead(root, capsys):
    main, _, _ = sub_setup(root, "L0200 w-old")        # w-old has no process: not a running child
    box = Box(SUB_PROCS)
    assert S.stop(args("sub-lead-mkt", main, "lead"), root, box.lister, box.killer, self_pid=41) == 0
    o = capsys.readouterr().out
    assert not box.killed and "乾跑：會關 sub-lead-mkt pid=90（lead 關 sub-lead）" in o
    assert S.stop(args("sub-lead-mkt", main, "lead", True), root, box.lister, box.killer, self_pid=41) == 0
    assert box.killed == [90]
    assert C.log_lines(C.read_card(main))[-1][1] == "已關 session sub-lead-mkt（pid 90，由 lead）"


def test_lead_closes_short_named_sub_lead(root, capsys):
    # launch.py names sub-leads sub-<line>-<term>; same permit as the old sub-lead-<scope> form
    main = lead_card(root, "lead", "lead")
    mkt = lead_card(root, "lead-mkt", "sub-mkt-1")
    launch_card_rec(root, "sub-mkt-1", "sub-lead", mkt)
    box = Box(LEAD_PROCS + [{"pid": 90, "ppid": 1, "name": "claude.exe", "cmd": "claude.exe -n sub-mkt-1"}])
    assert S.stop(args("sub-mkt-1", main, "lead", True), root, box.lister, box.killer, self_pid=41) == 0
    assert box.killed == [90] and "lead 關 sub-lead" in capsys.readouterr().out


@pytest.mark.parametrize("caller", ["builder-L0099", "reviewer-L0099"])
def test_worker_reviewer_cannot_close_sub_lead(root, capsys, caller):
    main, _, _ = sub_setup(root)
    assert "不是這張 lead 卡的 owner" in refused(capsys, args("sub-lead-mkt", main, caller), root, SUB_PROCS)


def test_sub_lead_cannot_close_itself(root, capsys):
    _, mkt, _ = sub_setup(root)
    assert "不關自己" in refused(capsys, args("sub-lead-mkt", mkt, "sub-lead-mkt"), root, SUB_PROCS, self_pid=91)


def test_other_sub_lead_cannot_close_sub_lead(root, capsys):
    _, _, ops = sub_setup(root)
    o = refused(capsys, args("sub-lead-mkt", ops, "sub-lead-ops"), root, SUB_PROCS, self_pid=96)
    assert "只有總 lead 卡的 owner 能關 sub-lead" in o


def test_lead_refuses_sub_lead_off_line(root, capsys):
    main, _, _ = sub_setup(root)
    # record says sub-lead but its card is the main lead card, not a sub-lead card: not on this lead's line
    launch_card_rec(root, "sub-lead-x", "sub-lead", main)
    o = refused(capsys, args("sub-lead-x", main, "lead"), root, SUB_PROCS)
    assert "啟動紀錄的卡不是 sub-lead 卡" in o


def test_lead_refuses_sub_lead_name_with_other_role(root, capsys):
    main, mkt, _ = sub_setup(root)
    launch_card_rec(root, "sub-lead-y", "assistant", mkt)
    assert "只收 worker、reviewer" in refused(capsys, args("sub-lead-y", main, "lead"), root, SUB_PROCS)


def test_lead_refuses_sub_lead_holding_main_card(root, capsys):
    main, _, _ = sub_setup(root)
    lead_card(root, "lead2", "lead2", "sub-lead-mkt")   # another main-lead card names the target
    assert "總 lead 卡的 owner 或 previous" in refused(capsys, args("sub-lead-mkt", main, "lead"), root, SUB_PROCS)


def test_sub_lead_with_running_children_fails(root, capsys):
    main, _, _ = sub_setup(root, "L0200 builder-L0099；L0201 w-old；L0202 reviewer-L0099")
    box = Box(SUB_PROCS)
    for apply in (False, True):
        assert S.stop(args("sub-lead-mkt", main, "lead", apply), root, box.lister, box.killer, self_pid=41) == 1
        o = capsys.readouterr().out
        assert "FAIL" in o and "底下還有在跑的 session：builder-L0099、reviewer-L0099" in o and "w-old" not in o
    assert not box.killed


def test_sub_lead_running_children_parse():
    procs = SUB_PROCS
    assert S.running_children("L0200 builder-L0099；L0201 w-old；；L0203", procs) == ["builder-L0099"]
    assert S.running_children("", procs) == []


# ---------------------------------------------------------------- batch

def task_card(root, short, status):
    C.main(["--root", str(root), "new", "--kind", "task", "--title", "t", "--name", short, "--apply"])
    p = next(C.cards_dir(root).glob(f"*_{short}.md"))
    if status == "done":  # done is reachable only via card.py accept; the fixture writes the head directly (L####)
        p.write_text(p.read_text(encoding="utf-8").replace("status: todo", "status: done", 1), encoding="utf-8")
    else:
        C.main(["--root", str(root), "set", str(p), "--status", status, "--force", "測試建卡", "--apply"])
    return p


def launch_card_rec(root, session, role, card):
    d = root / "20_shared" / "20_work" / "usage" / "launch"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{session}.json").write_text(json.dumps({"session": session, "role": role, "card": str(card)}), encoding="utf-8")


def batch_args(card, caller, names=None, all_closed=False, apply=False):
    return argparse.Namespace(name=names, all_closed_cards=all_closed, card=str(card), as_=caller, apply=apply)


class Box:
    """Process table that loses a tree when killed; counts scans."""
    def __init__(self, procs):
        self.procs, self.scans, self.killed = list(procs), 0, []

    def lister(self):
        self.scans += 1
        return self.procs

    def killer(self, procs, pid):
        self.killed.append(pid)
        drop = {pid, *S.descendants(procs, pid)}
        self.procs = [x for x in self.procs if x["pid"] not in drop]


def test_batch_names_each_result_and_one_log_line(root, capsys):
    p = lead_card(root, "lead", "lead")
    launch_rec(root, "builder-L0099", "worker")
    launch_rec(root, "reviewer-L0099", "reviewer")
    box = Box(LEAD_PROCS)
    a = batch_args(p, "lead", ["builder-L0099", "reviewer-L0099", "w-nobody", "builder-L0099"])
    assert S.stop_many(a, root, box.lister, box.killer, self_pid=41) == 1        # w-nobody refused
    o = capsys.readouterr().out
    assert o.count("乾跑：會關") == 2 and "w-nobody" in o and "共 3 個：乾跑可關 2、拒 1、停後仍在 0" in o
    assert not box.killed and box.scans == 1
    before = len(C.log_lines(C.read_card(p)))
    a.apply = True
    assert S.stop_many(a, root, box.lister, box.killer, self_pid=41) == 1
    assert box.killed == [50, 60]
    logs = C.log_lines(C.read_card(p))
    assert len(logs) == before + 1
    assert logs[-1][1] == "已關 session builder-L0099、reviewer-L0099（2 個，由 lead）"


def test_batch_all_closed_cards(root, capsys):
    p = lead_card(root, "lead", "lead")
    done, doing = task_card(root, "done1", "done"), task_card(root, "doing1", "doing")
    launch_card_rec(root, "builder-L0099", "worker", done)       # done card, process alive -> closed
    launch_card_rec(root, "reviewer-L0099", "reviewer", doing)   # card still doing -> left alone
    launch_card_rec(root, "w-old", "worker", done)               # done card, no process -> not listed
    launch_card_rec(root, "w-gone", "lead", done)                # role lead -> never
    box = Box(LEAD_PROCS)
    a = batch_args(p, "lead", all_closed=True, apply=True)
    assert S.stop_many(a, root, box.lister, box.killer, self_pid=41) == 0
    o = capsys.readouterr().out
    assert "結案卡的 worker、reviewer 2 個，行程還在 1 個" in o and "共 1 個：已關 1、拒 0、停後仍在 0" in o
    assert box.killed == [50]
    assert C.log_lines(C.read_card(p))[-1][1] == "已關 session builder-L0099（1 個，由 lead）"


def test_batch_still_running_is_2_and_not_logged(root, capsys):
    p = lead_card(root, "lead", "lead")
    launch_rec(root, "builder-L0099", "worker")
    launch_rec(root, "reviewer-L0099", "reviewer")
    a = batch_args(p, "lead", ["builder-L0099", "reviewer-L0099"], apply=True)
    before = len(C.log_lines(C.read_card(p)))
    assert S.stop_many(a, root, lambda: LEAD_PROCS, lambda procs, pid: None, self_pid=41) == 2
    assert "停後仍在 2" in capsys.readouterr().out
    assert len(C.log_lines(C.read_card(p))) == before


def test_main_batch_arguments(root, capsys):
    with pytest.raises(SystemExit):
        S.main(["--card", "x", "--as", "y", "--root", str(root)])                      # need --name or --all-closed-cards
    with pytest.raises(SystemExit):
        S.main(["--name", "a", "--all-closed-cards", "--card", "x", "--as", "y", "--root", str(root)])
    assert S.main(["--name", "ok", "--name", "b c", "--card", "x", "--as", "y", "--root", str(root)]) == 1
    assert "b c" in capsys.readouterr().out


def test_ps_processes_parses_macos_output():
    """F029 (L####): no /proc (macOS) -> POSIX ps; names and args with spaces survive."""
    import types
    outs = {
        "pid=,ppid=,args=": b"  101     1 /usr/local/bin/node /opt/claude/cli.js --name worker-L0003\n  202   101 /bin/zsh -l\n",
        "pid=,comm=": b"  101 /usr/local/bin/node\n  202 /bin/zsh\n",
    }
    def run(argv, **kw):
        return types.SimpleNamespace(returncode=0, stdout=outs[argv[2]])
    got = S.ps_processes(run=run)
    assert got == [{"pid": 101, "ppid": 1, "name": "node", "cmd": "/usr/local/bin/node /opt/claude/cli.js --name worker-L0003"},
                   {"pid": 202, "ppid": 101, "name": "zsh", "cmd": "/bin/zsh -l"}]
