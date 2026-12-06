"""--stale-predecessors closes a predecessor on standby past the max (55 min default), not before."""
import argparse
import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import session_stop as S  # noqa: E402

C = S.C
REF = datetime(2026, 12, 6, 10, 0)


@pytest.fixture()
def root(tmp_path, monkeypatch):
    (tmp_path / "10_rulebook").mkdir()
    (tmp_path / "20_shared" / "20_work" / "cards").mkdir(parents=True)
    monkeypatch.setenv("AI_MACHINE", "testbox")
    return tmp_path


def handed(root, name, at):
    C.main(["--root", str(root), "new", "--kind", "task", "--title", "t", "--name", name, "--apply"])
    p = next(C.cards_dir(root).glob(f"*_{name}.md"))

    def fn(ct):
        ct.set_head("owner", f"{name}-2")
        ct.set_head("previous", name)
        ct.append("Log", f"{at} 交棒：{name} → {name}-2；{name} 待命，不改檔")
    C.edit_card(p, fn, True)
    return p


def procs(*names):
    return [{"pid": 100 + i, "ppid": 1, "name": "claude.exe", "cmd": f"claude --name {n} x"} for i, n in enumerate(names)]


def test_only_past_max_is_listed(root):
    handed(root, "old", "2026-12-06 08:05")   # 115 min
    handed(root, "fresh", "2026-12-06 09:30")  # 30 min
    got = [(n, m) for n, _, _, m in S.stale_predecessors(root, REF, 55)]
    assert got == [("old", 115)]


def test_no_handoff_line_is_not_listed(root):
    p = handed(root, "x", "2026-12-06 08:00")
    C.edit_card(p, lambda ct: ct.set_head("owner", "someone-else"), True)  # handoff line names x-2, not someone-else
    assert S.stale_predecessors(root, REF, 55) == []


def test_stop_stale_apply_kills_and_clears_previous(root, capsys):
    p = handed(root, "old", "2026-12-06 08:05")
    handed(root, "fresh", "2026-12-06 09:30")
    live = procs("old", "fresh")
    killed = []
    a = argparse.Namespace(apply=True)
    rc = S.stop_stale(a, root, lister=lambda: [x for x in live if x["pid"] not in killed],
                      killer=lambda ps, pid: killed.append(pid), ref=REF)
    assert rc == 0 and killed == [100]
    h = C.read_card(p)["head"]
    assert h["previous"] == ""
    assert "前任 old 待命 115 分" in capsys.readouterr().out


def test_stop_stale_dry_run_touches_nothing(root):
    p = handed(root, "old", "2026-12-06 08:05")
    before = p.read_bytes()
    rc = S.stop_stale(argparse.Namespace(apply=False), root, lister=lambda: procs("old"),
                      killer=lambda ps, pid: pytest.fail("no kill"), ref=REF)
    assert rc == 0 and p.read_bytes() == before


def test_main_needs_card_without_flag(root, capsys):
    assert S.main(["--root", str(root), "--name", "x"]) == 1
    assert "要給 --card" in capsys.readouterr().out
