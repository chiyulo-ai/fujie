import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import records as R  # noqa: E402


@pytest.fixture()
def root(tmp_path):
    (tmp_path / "10_rulebook").mkdir()
    (tmp_path / "20_shared" / "20_work" / "records" / "user").mkdir(parents=True)
    return tmp_path


def run(root, *args):
    return R.main(["--root", str(root), *args])


def raw(root, session, stem, text, head=""):
    d = R.rec_dir(root) / "raw" / session
    d.mkdir(parents=True, exist_ok=True)
    body = (f"---\n{head}\n---\n" if head else "") + text
    (d / f"{stem}.md").write_text(body, encoding="utf-8")


def test_collect_from_hook_raw(root):
    raw(root, "s-a", "20261122-031500", "嗯，那個，先把卡做好")
    raw(root, "s-a", "20261122-031700", "<system-reminder>x</system-reminder>")
    raw(root, "s-b", "x", "第二則\n\n換行", head="time: 2026-11-21T23:10:00")
    assert run(root, "collect") == 0
    assert not list((R.rec_dir(root) / "user").glob("*.pending.md"))
    assert run(root, "collect", "--apply") == 0
    p22 = R.rec_dir(root) / "user" / "2026-11-22.pending.md"
    p21 = R.rec_dir(root) / "user" / "2026-11-21.pending.md"
    t = p22.read_text(encoding="utf-8")
    assert "### 03:15｜s-a\n嗯，那個，先把卡做好" in t
    assert "system-reminder" not in t
    assert "### 23:10｜s-b\n第二則\n換行" in p21.read_text(encoding="utf-8")
    # second run: nothing new, nothing duplicated
    assert run(root, "collect", "--apply") == 0
    assert p22.read_text(encoding="utf-8") == t
    raw(root, "s-a", "20261122-040000", "再一則")
    run(root, "collect", "--apply")
    t2 = p22.read_text(encoding="utf-8")
    assert t2.count("### ") == 2 and "再一則" in t2


CARD = r"20_shared\20_work\cards\L0002_demo.md"
LAUNCH_LINES = [
    f"先讀卡 {CARD}，照 State 的 Next 做。",
    f"行程中斷過，由看門或啟動器重開。先讀卡 {CARD}，照 State 的 Next 接著做。",
    f"審這張卡：{CARD}。只看 Done when、Scope 與實物；不讀 Log 與 worker 的過程；"
    r"把結果寫到審查結果檔 20_shared\20_work\cards\reviews\L0002.md。",
    "沒有指定卡。等指示。",
]


def spec(root, session, prompt):
    d = root / "20_shared" / "20_work" / "usage" / "launch"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{session}.spec.json").write_text(json.dumps({"argv": ["--name", session, prompt]}, ensure_ascii=False),
                                            encoding="utf-8")


def test_launch_templates_fixed():
    # one case per launch.py first_prompt template
    assert all(R.is_launch_text(t, None) for t in LAUNCH_LINES)
    assert R.is_launch_text("找不到 lead 卡。先建卡：python 20_shared\\30_tools\\cli\\card\\card.py new --kind lead "
                            "--title <一句> --name lead --apply，再照卡的 State 做。", None)
    assert not R.is_launch_text("沒有指定卡。等指示。好嗎", None)


def test_collect_skips_launch_lines(root, capsys):
    custom = f"lead 通知續做（2026-11-23 01:40）：先讀卡 {CARD}，照 State 的 Next 接著做。"
    spec(root, "w-1", custom)
    for i, t in enumerate(LAUNCH_LINES):
        raw(root, "w-1", f"20261123-01{i:02d}00", t)
    raw(root, "w-1", "20261123-015000", custom)
    # user-typed lookalikes: extra words before or after
    raw(root, "w-1", "20261123-020000", f"先讀卡 {CARD}，照 State 的 Next 做。另外 Log 也補")
    raw(root, "w-1", "20261123-020100", f"你再 先讀卡 {CARD}，照 State 的 Next 做。")
    raw(root, "w-2", "20261123-020200", custom)  # same text, other session without that spec
    assert run(root, "collect") == 0
    o = capsys.readouterr().out
    assert "共 3 則" in o and "略過啟動器首句 5 則" in o
    assert run(root, "collect", "--apply") == 0
    t = (R.rec_dir(root) / "user" / "2026-11-23.pending.md").read_text(encoding="utf-8")
    assert t.count("### ") == 3 and "另外 Log 也補" in t and "你再 先讀卡" in t and "｜w-2\nlead 通知續做" in t
    st = json.loads((R.rec_dir(root) / "raw" / R.STATE_NAME).read_text(encoding="utf-8"))
    assert len(st["files"]) == 8  # skipped ones are recorded too
    capsys.readouterr()
    assert run(root, "collect") == 0
    assert "略過" not in capsys.readouterr().out


def test_collect_since(root):
    raw(root, "s", "20261120-100000", "舊的")
    raw(root, "s", "20261122-100000", "新的")
    run(root, "collect", "--since", "2026-11-21", "--apply")
    assert not (R.rec_dir(root) / "user" / "2026-11-20.pending.md").exists()
    assert (R.rec_dir(root) / "user" / "2026-11-22.pending.md").exists()


def test_collect_from_transcripts(root, tmp_path):
    td = tmp_path / "tx"
    td.mkdir()
    recs = [
        {"type": "custom-title", "customTitle": "deepseek-run"},
        {"type": "user", "timestamp": "2026-11-22T02:00:00", "message": {"role": "user", "content": "請整理檔案"}},
        {"type": "user", "timestamp": "2026-11-22T02:01:00", "message": {"role": "user",
         "content": [{"type": "tool_result", "content": "x"}]}},
        {"type": "assistant", "timestamp": "2026-11-22T02:02:00", "message": {"role": "assistant", "content": "好"}},
        {"role": "user", "content": "generic 格式也收", "timestamp": "2026-11-22T02:03:00"},
        {"type": "user", "isSidechain": True, "message": {"role": "user", "content": "子代理"}},
    ]
    (td / "abc.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in recs), encoding="utf-8")
    (td / "sub").mkdir()
    (td / "sub" / "child.jsonl").write_text(json.dumps(recs[1]), encoding="utf-8")
    assert run(root, "collect", "--transcripts", str(td), "--apply") == 0
    t = (R.rec_dir(root) / "user" / "2026-11-22.pending.md").read_text(encoding="utf-8")
    assert "｜deepseek-run\n請整理檔案" in t and "generic 格式也收" in t
    assert "子代理" not in t and "好" not in t.split("---")[-1].replace("好的", "")
    run(root, "collect", "--transcripts", str(td), "--apply")
    assert (R.rec_dir(root) / "user" / "2026-11-22.pending.md").read_text(encoding="utf-8").count("請整理檔案") == 1


def write_pending(root, day, status, blocks):
    p = R.rec_dir(root) / "user" / f"{day}.pending.md"
    p.write_text(f"---\ntype: User Words Pending\ntitle: t\nstatus: {status}\n---\n# {day}\n\n" + blocks,
                 encoding="utf-8")
    return p


def test_finalize(root):
    day = "2026-11-22"
    p = write_pending(root, day, "pending", "### 03:15｜s-a\n原話\n")
    assert run(root, "finalize", day, "--apply") == 1  # not cleaned
    write_pending(root, day, "cleaned",
                  "### 03:15｜s-a｜卡的格式｜L0003\n先把卡做好。\n\n### 03:20｜s-a｜交棒\n交棒前寫最後回覆。\n")
    assert run(root, "finalize", day) == 0 and p.exists()  # dry run
    assert run(root, "finalize", day, "--apply") == 0
    assert not p.exists()
    final = (R.rec_dir(root) / "user" / f"{day}.md").read_text(encoding="utf-8")
    assert "status: active" in final and "### 03:15｜s-a｜卡的格式｜L0003\n先把卡做好。" in final
    idx = (R.rec_dir(root) / "user" / "index.md").read_text(encoding="utf-8")
    assert "| 2026-11-22 03:15 | 卡的格式 | L0003 |" in idx
    assert "| 2026-11-22 03:20 | 交棒 | - |" in idx
    # a second batch the same day appends, no duplicates
    write_pending(root, day, "cleaned", "### 03:15｜s-a｜卡的格式｜L0003\n先把卡做好。\n\n### 05:00｜s-b｜封存\n封存左欄。\n")
    assert run(root, "finalize", day, "--apply") == 0
    final = (R.rec_dir(root) / "user" / f"{day}.md").read_text(encoding="utf-8")
    assert final.count("### ") == 3


def test_finalize_missing(root):
    assert run(root, "finalize", "2026-01-01", "--apply") == 2
    assert run(root, "finalize", "bad", "--apply") == 2


def test_session_skeleton(root):
    assert run(root, "session", "s-a", "--apply") == 1  # no last reply yet
    lr = R.rec_dir(root) / "raw" / "s-a.last.md"
    lr.parent.mkdir(parents=True, exist_ok=True)
    lr.write_text("10:00 交棒｜測試：完成\n接手：s-b", encoding="utf-8")
    dest = R.rec_dir(root) / "sessions" / "s-a.md"
    dest.unlink()
    assert run(root, "session", "s-a", "--apply") == 0
    t = dest.read_text(encoding="utf-8")
    assert "## 前情\n" + "- \n" * 5 in t and "接手：s-b" in t
    dest.write_text(t.replace("## 前情\n- ", "## 前情\n- 已寫的前情"), encoding="utf-8")
    lr.write_text("新的最後回覆", encoding="utf-8")
    assert run(root, "session", "s-a", "--apply") == 0
    t = dest.read_text(encoding="utf-8")
    assert "已寫的前情" in t and "新的最後回覆" in t and "接手：s-b" not in t
    assert run(root, "session", "bad name", "--apply") == 2


def test_lead_new_uses_forward_slash():
    """F149 (L####): the printed card.py command runs on every OS; '/' and old '\' prompts both match."""
    import first_prompts as FP
    assert "\\" not in FP.LEAD_NEW
    assert R.is_launch_text("找不到 lead 卡。先建卡：python 20_shared/30_tools/cli/card/card.py new --kind lead "
                            "--title <一句> --name lead --apply，再照卡的 State 做。", None)
