# Card L#### (a3-F07): `handoff start` prints the launch command with the predecessor's role, not a name guess.
import json
import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import handoff  # noqa: E402

C = handoff.C
T0 = datetime(2026, 12, 2, 11, 0)


@pytest.fixture()
def root(tmp_path, monkeypatch):
    (tmp_path / "10_rulebook").mkdir()
    (tmp_path / "20_shared" / "20_work" / "cards").mkdir(parents=True)
    monkeypatch.setenv("AI_MACHINE", "testbox")
    monkeypatch.setattr(C, "now", lambda: T0)
    monkeypatch.setattr(handoff, "git_dirty", lambda root: [])
    monkeypatch.setattr(handoff, "PROJECTS", tmp_path / "projects")
    monkeypatch.setattr(handoff, "USAGE_SCREEN", tmp_path / "no_usage_screen.py")
    monkeypatch.setattr(handoff, "ARCHIVE_PY", tmp_path / "no_archive.py")
    return tmp_path


def lead_card(root, short, owner):
    assert C.main(["--root", str(root), "new", "--kind", "lead", "--title", "t", "--name", short, "--apply"]) == 0
    p = next(C.cards_dir(root).glob(f"*_{short}.md"))
    C.main(["--root", str(root), "set", str(p), "--owner", owner, "--status", "doing", "--apply"])
    C.main(["--root", str(root), "state", str(p), "--now", "n", "--next", "x", "--apply"])
    return p


def launch_record(root, name, role):
    d = handoff.launch_dir(root)
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{name}.json").write_text(json.dumps({"session": name, "role": role}), encoding="utf-8")


def start(root, p, to, capsys, *extra):
    assert handoff.main(["--root", str(root), "start", str(p), "--to", to, *extra]) == 0
    return capsys.readouterr().out


def test_sub_lead_successor_stays_sub_lead(root, capsys):
    # L####: sub-lead-games (role sub-lead) handed off; sub-lead-games-2 was launched as lead.
    p = lead_card(root, "lead-games", "sub-lead-games")
    launch_record(root, "sub-lead-games", "sub-lead")
    o = start(root, p, "sub-lead-games-2", capsys)
    assert "launch.py\" sub-lead --card" in o and "--name sub-lead-games-2" in o


def test_role_ignores_card_short_name(root, capsys):
    # a lead-kind card whose short name is plain 'lead' still follows the launch record
    p = lead_card(root, "lead", "x-old")
    launch_record(root, "x-old", "sub-lead")
    assert "launch.py\" sub-lead --card" in start(root, p, "x-new", capsys)


def test_main_lead_successor_is_lead(root, capsys):
    p = lead_card(root, "lead", "lead61")
    launch_record(root, "lead61", "lead")
    o = start(root, p, "lead62", capsys)
    assert "launch.py\" lead --card" in o and "找不到" not in o


def test_missing_record_defaults_lead_with_warning(root, capsys):
    p = lead_card(root, "lead-ops", "sub-lead-ops")
    o = start(root, p, "sub-lead-ops-2", capsys)
    assert "launch.py\" lead --card" in o and "找不到 sub-lead-ops" in o and "--role sub-lead" in o


@pytest.mark.parametrize("role", ["worker", "reviewer", ""])
def test_non_lead_record_role_is_not_copied(root, capsys, role):
    p = lead_card(root, "lead", "odd")
    launch_record(root, "odd", role)
    assert "launch.py\" lead --card" in start(root, p, "odd-2", capsys)


def test_explicit_role_wins(root, capsys):
    p = lead_card(root, "lead-games", "sub-lead-games")
    launch_record(root, "sub-lead-games", "sub-lead")
    o = start(root, p, "s2", capsys, "--role", "lead")
    assert "launch.py\" lead --card" in o and "找不到" not in o


def test_task_card_is_worker(root, capsys):
    assert C.main(["--root", str(root), "new", "--kind", "task", "--title", "t", "--name", "lead-notes", "--apply"]) == 0
    p = next(C.cards_dir(root).glob("*_lead-notes.md"))
    C.main(["--root", str(root), "set", str(p), "--owner", "w-old", "--status", "doing", "--apply"])
    C.main(["--root", str(root), "state", str(p), "--now", "n", "--next", "x", "--apply"])
    assert "launch.py\" worker --card" in start(root, p, "w-new", capsys)


def test_unsafe_owner_name_is_not_read(root, capsys):
    c = {"head": {"kind": "lead"}}
    assert handoff.successor_role(root, c, "../x")[0] == "lead"
    assert handoff.successor_role(root, c, "")[0] == "lead"
