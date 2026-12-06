"""Card L####: optional verify command on hand-in (B1); stats does not count 「不退回」 as a return (D6 b)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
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


def new_task(root, name):
    assert run(root, "new", "--kind", "task", "--title", "測試卡", "--name", name, "--apply") == 0
    return sorted(card.cards_dir(root).glob(f"*_{name}.md"))[0]


def with_verify(root, p, code: int) -> None:
    script = root / f"v{code}.py"
    script.write_text("import sys\n" + "".join(f"print('line{i}')\n" for i in range(1, 8))
                      + f"sys.exit({code})\n", encoding="utf-8")
    cmd = f'"{sys.executable}" {script.name}'
    t = p.read_text(encoding="utf-8")
    p.write_text(t.replace("created:", f"{card.VERIFY_KEY}: {cmd}\ncreated:", 1), encoding="utf-8")


def test_verify_fail_warns_with_tail_and_does_not_block(root, capsys):
    p = new_task(root, "a")
    with_verify(root, p, 3)
    card.edit_card(p, lambda ct: ct.set_section("Result", ["done: x", "證據：abc1234"]), True)  # L#### D1
    assert run(root, "set", p.name[:5], "--status", "doing", "--apply") == 0  # wf-02: todo -> doing -> review
    capsys.readouterr()
    assert run(root, "set", p.name[:5], "--status", "review", "--apply") == 0
    o = capsys.readouterr().out
    assert "WARN 驗法結束碼 3（不擋）" in o
    tail = [ln for ln in o.splitlines() if "驗法輸出｜" in ln]
    assert [ln.split("｜")[-1] for ln in tail] == ["line3", "line4", "line5", "line6", "line7"]
    assert card.read_card(p)["head"]["status"] == "review"


def test_verify_ok_and_absent(root, capsys):
    p = new_task(root, "b")
    with_verify(root, p, 0)
    assert card.verify_run(root, p) == 0
    assert "OK 驗法結束碼 0" in capsys.readouterr().out
    q = new_task(root, "c")
    assert card.verify_run(root, q) is None
    assert "驗法" not in capsys.readouterr().out


def test_verify_no_shell(root, capsys):
    """F007 (L####): shell metacharacters are refused, nothing runs; argv is not passed to a shell."""
    p = new_task(root, "e")
    marker = root / "pwned.txt"
    for cmd in [f'"{sys.executable}" -c "print(1)" & echo x > {marker.name}',
                f'"{sys.executable}" -c "print(1)" | more', "echo $HOME"]:
        p.write_text(p.read_text(encoding="utf-8").replace("created:", f"{card.VERIFY_KEY}: {cmd}\ncreated:", 1),
                     encoding="utf-8")
        capsys.readouterr()
        assert card.verify_run(root, p) is None
        assert "含 shell 符號" in capsys.readouterr().out
        p.write_text(p.read_text(encoding="utf-8").replace(f"{card.VERIFY_KEY}: {cmd}\n", "", 1), encoding="utf-8")
    assert not marker.exists()
    # quoted argument with spaces arrives as 1 argv item (no shell word splitting)
    s = root / "argc.py"
    s.write_text("import sys\nsys.exit(len(sys.argv))\n", encoding="utf-8")
    p.write_text(p.read_text(encoding="utf-8").replace(
        "created:", f'{card.VERIFY_KEY}: "{sys.executable}" argc.py "a b" c\ncreated:', 1), encoding="utf-8")
    assert card.verify_run(root, p) == 3


def test_verify_constants():
    assert (card.VERIFY_KEY, card.VERIFY_TIMEOUT_S, card.VERIFY_TAIL_LINES) == ("verify", 60, 5)


def test_stats_not_return(root, capsys):
    a = new_task(root, "d")
    a.write_text(a.read_text(encoding="utf-8").replace("## Result", "2026-11-28 10:00 lead 審完，不退回\n"
                 "2026-11-28 11:00 nit 未退回\n## Result"), encoding="utf-8")
    capsys.readouterr()
    assert run(root, "stats") == 0
    assert "審過 1 張，退回過 0 張" in capsys.readouterr().out
    assert card.RETURN_RE.search("lead 退回：補 D3")


def test_stats_counts_only_return_action_lines(root, capsys):
    """Card L#### D1: 「收件：退回後補齊」「退回項補完」 are not returns; L#### was counted 3, really 1."""
    a = new_task(root, "d")
    a.write_text(a.read_text(encoding="utf-8").replace("## Result", "2026-12-05 02:37 退回：補來源\n"
                 "2026-12-05 02:42 退回項補完，狀態 review\n2026-12-05 02:43 收件（lead83）：退回後補齊\n## Result"),
                 encoding="utf-8")
    capsys.readouterr()
    assert run(root, "stats") == 0
    assert "審過 1 張，退回過 1 張（退回率 100%），退回 1 次" in capsys.readouterr().out
    for t in ("退回 L0642：補", "退回（換人）：x", "lead 退回：補 D3", "rejected: x"):
        assert card.RETURN_RE.search(t), t
    for t in ("收件：退回後補齊", "退回項補完", "退回未附審查（x）", "not rejected", "審完，不退回"):
        assert not card.RETURN_RE.search(t), t


def test_paths_use_forward_slash(root):
    """F070/F071 (L####): printed repo paths and the dispatch command use '/', valid on every OS."""
    import card_check
    assert card.rel_win(root, root / "20_shared" / "x" / "y.md") == "20_shared/x/y.md"
    assert "\\" not in card_check.CARD_TOOL_REL
