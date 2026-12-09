"""Card L#### N1-N4: card.py scope, dispatch Scope path check, reject notice through a fake sender, short accept gate output. Scratch cards, fake launcher and fake sender only."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_flow import (FakeProcs, card, card_flow, launcher, lead, root, run, snapshot,  # noqa: E402,F401
                       ss, task_cards, worker_card)

FAKE_SENDER = r'''import json, sys
from pathlib import Path
log = Path(__file__).with_name("sent.json")
sent = json.loads(log.read_text(encoding="utf-8")) if log.exists() else []
sent.append(sys.argv[1:])
log.write_text(json.dumps(sent, ensure_ascii=False), encoding="utf-8")
sys.exit(3 if "FAILME" in Path(__file__).read_text(encoding="utf-8").split("#MODE:")[-1] else 0)
#MODE:ok
'''


# ---------------------------------------------------------------- N1 scope

def test_scope_adds_path_and_logs(root, lead, launcher, capsys):
    t, cid, _ = worker_card(root, lead, launcher)
    before = t.read_bytes()
    assert run(root, "scope", cid, "--add-path", "20_shared/30_tools/cli/y/", "--reason", "漏列") == 0
    assert t.read_bytes() == before  # dry run
    assert run(root, "scope", cid, "--add-path", "20_shared/30_tools/cli/y/", "--reason", "漏列", "--apply") == 0
    c = card.read_card(t)
    assert c["sections"]["Scope"].split("\n")[0] == "- 可寫：`x/` `20_shared/30_tools/cli/y/`"
    assert card.log_lines(c)[-1][1] == "Scope 可寫加 `20_shared/30_tools/cli/y/`；漏列"
    assert card.lint_card(t) == []
    capsys.readouterr()
    assert run(root, "scope", cid, "--add-path", "y.py", "--apply") == 1
    assert "不是全路徑" in capsys.readouterr().out
    assert card.read_card(t)["sections"]["Scope"] == c["sections"]["Scope"]


# ---------------------------------------------------------------- N2 dispatch Scope

def test_dispatch_rejects_range_or_bare_scope(root, lead, launcher, capsys):
    from test_flow import CONTENT
    for bad, why in (("- 可寫：`a/b/1.md` 到 `a/b/9.md`", "到"), ("- 可寫：`card.py`", "不是全路徑"),
                     ("- 可寫：X 包（位置以 `a/tools/README.md` 為準）", "描述指位置")):
        src = root / "content.md"
        src.write_text(CONTENT.replace("- 可寫：`x/`", bad), encoding="utf-8")
        snap = snapshot(root)
        assert run(root, "dispatch", "--from", str(src), "--title", "t", "--short", "t",
                   "--launcher", str(launcher), "--apply") == 1
        o = capsys.readouterr().out
        assert "[card] FAIL 內容檔 Scope：" in o and why in o and "未動檔" in o
        assert task_cards(root) == [] and snapshot(root) == snap


# ---------------------------------------------------------------- N3 reject notice

def test_reject_sends_notice(root, lead, launcher, capsys):
    t, cid, sess = worker_card(root, lead, launcher)
    sender = root / "fake_send.py"
    sender.write_text(FAKE_SENDER, encoding="utf-8")
    assert run(root, "reject", cid, "--reason", "x", "--sender", str(sender), "--apply") == 0
    import json
    assert json.loads(sender.with_name("sent.json").read_text(encoding="utf-8")) == [[sess, f"{cid} rejected, see card"]]
    assert f"[card] OK 已送 {sess}：{cid} rejected, see card" in capsys.readouterr().out
    # a failing send only warns; the card is still rejected
    card.edit_card(t, lambda ct: ct.set_head("status", "review"), True)
    sender.write_text(FAKE_SENDER.replace("#MODE:ok", "#MODE:FAILME"), encoding="utf-8")
    assert run(root, "reject", cid, "--reason", "y", "--sender", str(sender), "--apply") == 0
    o = capsys.readouterr().out
    assert "[card] WARN 通知未送（送訊器結束碼 3）；照貼：" in o
    assert card.read_card(t)["head"]["status"] == "doing"


# ---------------------------------------------------------------- N4 accept gate output

def test_accept_gate_prints_total_and_fail_only(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid, sess = worker_card(root, lead, launcher)
    fp = FakeProcs([{"pid": 100, "ppid": 1, "name": "claude.exe", "cmd": f"claude --name {sess} x"}])
    monkeypatch.setattr(ss, "list_processes", fp.lister)
    monkeypatch.setattr(ss, "kill_tree", fp.killer)
    monkeypatch.setattr(card_flow, "accept_gate_problems",
                        lambda root, p, scan: (["lint：壞了", "  細節 1"], ["card-schema：小事（不擋）", "  細節 w"]))
    capsys.readouterr()
    assert run(root, "accept", cid, "--verdict", "ok", "--apply") == 1
    lines = [x for x in capsys.readouterr().out.splitlines() if x.startswith("[card]")]
    assert "[card] FAIL 收件檢查（lint、card-schema、report-format、秘密掃描）：不過 1 項；警告 1 項（細節加 --verbose）" in lines
    assert "[card] FAIL lint：壞了" in lines
    assert not any("小事" in x or "細節 w" in x for x in lines)
