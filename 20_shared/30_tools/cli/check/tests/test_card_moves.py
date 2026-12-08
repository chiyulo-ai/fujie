"""check.py card-moves tests: fake root with its own git repo and cards; card.py is copied in for its wf-02 tables."""
from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("check_mod_cm", HERE.parent / "check.py")
check = importlib.util.module_from_spec(SPEC)
sys.modules["check_mod_cm"] = check
SPEC.loader.exec_module(check)
CFG = check.load_config()
CARD_PY = HERE.parent.parent / "card" / "card.py"
C = "20_shared/20_work/cards/"


def w(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8", newline="\n")


def git(root: Path, *a: str) -> None:
    subprocess.run(["git", "-C", str(root), "-c", "user.email=t@example.invalid", "-c", "user.name=t", *a],
                   capture_output=True, check=True)


def commit(root: Path, msg: str, files: dict[str, str]) -> None:
    for rel, text in files.items():
        w(root, rel, text)
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", msg)


def card(cid: str, status: str, owner: str = "", log: tuple[str, ...] = (), kind: str = "task") -> str:
    logs = "\n".join(log)
    return (f"---\ntype: Card\nid: {cid}\ntitle: t\nkind: {kind}\nstatus: {status}\ndrive: auto\nowner: {owner}\n"
            f"previous:\ntier: strong/medium\nrules: []\nrules_ref: []\ncreated: 2026-12-04\n---\n"
            f"## Goal\n## Done when\n## Scope\n## State\n- Now:\n- Next:\n- Waiting:\n- Open:\n- Running:\n- Notes:\n"
            f"## Decisions\n## Log\n{logs}\n## Result\n")


T = "2026-12-04 09:00"
DISPATCH = f"{T} 派工（L0001 lead1）：開 builder"


@pytest.fixture
def root(tmp_path: Path) -> Path:
    r = tmp_path / "root"
    for d in ("10_rulebook", "20_shared", "30_workspace", "90_archive"):
        (r / d).mkdir(parents=True)
    w(r, "10_rulebook/enforcement.json", json.dumps({"entries": []}))
    dst = r / CFG["card"]["lint_tool"]
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(CARD_PY, dst)
    git(r, "init", "-q")
    return r


def run(root: Path) -> "check.Result":
    return check.CHECKS["card-moves"](check.Ctx(root, CFG))


def hits_for(res: "check.Result", cid: str) -> list[str]:
    return [d for d in res.details if f"/{cid}_" in d]


def test_config_values():
    cm = CFG["card_moves"]
    assert cm["since"] == "2026-12-02 14:27"
    assert cm["lead_kind"] == "lead"
    assert cm["accept_log"] == "^收件（([^）]*)）"
    assert cm["dispatch_log"] == "^派工（([LXWSM]\\d{4})\\s"
    assert cm["force_log"] == "^強制轉換 (\\S+?)→(\\S+?)（"
    assert cm["lead_accept_log"] == "^收 ([LXWSM]\\d{4})："
    assert cm["lead_reject_log"] == "^退回 ([LXWSM]\\d{4})："


def test_a_b_c_and_clean(root):
    lead1, lead2 = C + "L0001_lead.md", C + "L0002_lead-sub.md"
    a, b, c, ok, fo = (C + f"L00{n}_x.md" for n in (10, 11, 12, 13, 14))
    commit(root, "chore:init", {
        lead1: card("L0001", "doing", "lead1", (f"{T} 收 L0010：過", f"{T} 收 L0013：過", f"{T} 退回 L0015：補"), "lead"),
        lead2: card("L0002", "doing", "lead2", (f"{T} 收 L0011：過",), "lead"),
        a: card("L0010", "review", "w-L0010", (DISPATCH,)),
        b: card("L0011", "review", "w-L0011", (DISPATCH,)),
        c: card("L0012", "review", "w-L0012", (DISPATCH,)),
        ok: card("L0013", "todo", "w-L0013", (DISPATCH,)),
        fo: card("L0014", "done", "w-L0014", (DISPATCH,)),
        C + "L0015_x.md": card("L0015", "review", "lead1", (DISPATCH,)),
    })
    # a: owner accepted its own card; b: accepted by sub-lead L0002, dispatched by L0001
    # c: review -> done with no 收件, then done -> doing without --force
    # ok: todo -> review in 1 commit (2 set moves), then accept; fo: done -> doing with a 強制轉換 line
    commit(root, "chore:moves", {
        a: card("L0010", "done", "w-L0010", (DISPATCH, f"{T} 收件（w-L0010）：過")),
        b: card("L0011", "done", "w-L0011", (DISPATCH, f"{T} 收件（lead2）：過")),
        c: card("L0012", "done", "w-L0012", (DISPATCH,)),
        ok: card("L0013", "review", "w-L0013", (DISPATCH,)),
        fo: card("L0014", "doing", "w-L0014", (DISPATCH, f"{T} 強制轉換 done→doing（set）：重開")),
    })
    commit(root, "chore:moves2", {
        c: card("L0012", "doing", "w-L0012", (DISPATCH,)),
        ok: card("L0013", "done", "w-L0013", (DISPATCH, f"{T} 收件（lead1）：過")),
    })
    res = run(root)
    assert res.status == "WARN"
    assert hits_for(res, "L0010") == [f"{a}：(a) 收件者 w-L0010 是卡 owner"]
    assert [h.split("：", 1)[1] for h in hits_for(res, "L0015")] == ["(a) 退回的 lead 卡 owner lead1 是卡 owner"]
    assert hits_for(res, "L0011") == [f"{b}：(b) 收件 lead 卡 L0002 不是派工的 L0001"]
    got_c = [h.split("：", 1)[1] for h in hits_for(res, "L0012")]
    assert len(got_c) == 2
    assert sum(h.endswith("review→done 沒有對應的收件 Log") for h in got_c) == 1
    assert sum(h.endswith("done→doing 不在轉換表、Log 沒有強制轉換") for h in got_c) == 1
    assert hits_for(res, "L0013") == [] and hits_for(res, "L0014") == []
    assert "(a) 2" in res.summary and "(b) 1" in res.summary and "(c) 2" in res.summary


def test_clean_ok_and_old_log_ignored(root):
    old = "2026-12-01 09:00"
    commit(root, "chore:init", {C + "L0020_x.md": card("L0020", "review", "w-L0020", (DISPATCH,))})
    # a self-accept stamped before since is not judged; the accept still pairs with the review -> done commit
    commit(root, "chore:done", {C + "L0020_x.md": card("L0020", "done", "w-L0020", (DISPATCH, f"{old} 收件（w-L0020）：過"))})
    res = run(root)
    assert res.status == "OK", res.details


def test_cancel_moves(root):
    # wf-02 S-1: an open status -> cancel is in the table; cancel is closed like done, leaving it needs --force
    mod = check.load_card_module(check.Ctx(root, CFG))
    assert "cancel" in check.table_reach(mod, "todo") and "cancel" in check.table_reach(mod, "blocked")
    assert check.table_reach(mod, "cancel") == {"cancel"} and check.table_reach(mod, "done") == {"done"}
    cancel_log = f"{T} 取消 todo→cancel：不做了"
    commit(root, "chore:init", {C + "L0030_x.md": card("L0030", "todo", "w-L0030", (DISPATCH,)),
                                C + "L0031_x.md": card("L0031", "cancel", "w-L0031", (DISPATCH,))})
    commit(root, "chore:move", {C + "L0030_x.md": card("L0030", "cancel", "w-L0030", (DISPATCH, cancel_log)),
                                C + "L0031_x.md": card("L0031", "blocked", "w-L0031", (DISPATCH,))})
    res = run(root)
    assert hits_for(res, "L0030") == []
    got = hits_for(res, "L0031")
    assert len(got) == 1 and got[0].endswith("cancel→blocked 不在轉換表、Log 沒有強制轉換"), got


def test_skip_without_card_py(root):
    (root / CFG["card"]["lint_tool"]).unlink()
    assert run(root).status == "SKIP"
