# Card L#### (a3-F04): sub-lead card checks require kind lead, not only a lead- short name.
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


def card(root, kind, short, owner, previous=""):
    assert C.main(["--root", str(root), "new", "--kind", kind, "--title", "t", "--name", short, "--apply"]) == 0
    p = next(C.cards_dir(root).glob(f"*_{short}.md"))
    args = ["--root", str(root), "set", str(p), "--owner", owner]
    if previous:
        args += ["--previous", previous]
    C.main(args + ["--apply"])
    return p


def test_is_sub_lead_needs_kind_lead(root):
    task = card(root, "task", "lead-notes", "builder-L0022")
    sub = card(root, "lead", "lead-games", "sub-lead-games")
    main = card(root, "lead", "lead", "lead62", "lead61")
    assert S.is_sub_lead(task, C.read_card(task)["head"]) is False
    assert S.is_sub_lead(sub, C.read_card(sub)["head"]) is True
    assert S.is_sub_lead(main, C.read_card(main)["head"]) is False


def test_main_lead_holders_ignores_task_and_sub_lead_cards(root):
    card(root, "task", "lead-notes", "builder-L0022", "builder-L0021")
    card(root, "lead", "lead-games", "sub-lead-games-2", "sub-lead-games")
    card(root, "lead", "lead", "lead62", "lead61")
    assert S.main_lead_holders(root) == {"lead62", "lead61"}


def test_sub_lead_card_from_launch_record(root):
    task = card(root, "task", "lead-notes", "builder-L0022")
    sub = card(root, "lead", "lead-games", "sub-lead-games")
    assert S.sub_lead_card(root, {"card": str(task)}) is None
    assert S.sub_lead_card(root, {"card": str(sub)}) == sub


@pytest.mark.parametrize("fn", ["permit_sub_lead", "permit_old_lead"])
def test_permit_refuses_on_sub_lead_card(root, fn):
    sub = card(root, "lead", "lead-games", "sub-lead-games")
    c = C.read_card(sub)
    c["path"] = str(sub)
    args = (root, c, "x") + (("sub-lead-games", {}) if fn == "permit_old_lead" else ({},))
    ok, why = getattr(S, fn)(*args)
    assert ok is False and "sub-lead 卡" in why
