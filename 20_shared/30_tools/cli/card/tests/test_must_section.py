"""card.py: optional ## Must section on lead cards and per-kind template (card L####)."""
import sys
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


def new(root, kind, name):
    assert run(root, "new", "--kind", kind, "--title", "t", "--name", name, "--apply") == 0
    return sorted(card.cards_dir(root).glob(f"*_{name}.md"))[0]


def lead_template(root):
    tpl = card.BUILTIN_TEMPLATE.replace("## State", "## Must\n<!-- M<n>｜… -->\n\n## State")
    (card.cards_dir(root) / "_template-lead.md").write_text(tpl, encoding="utf-8", newline="\n")


def test_lead_uses_kind_template(root):
    lead_template(root)
    p = new(root, "lead", "lead1")
    assert "## Must" in p.read_text(encoding="utf-8")
    assert run(root, "lint", str(p)) == 0


def test_task_ignores_lead_template(root):
    lead_template(root)
    p = new(root, "task", "t1")
    assert "## Must" not in p.read_text(encoding="utf-8")


def test_must_on_task_card_rejected(root):
    p = new(root, "task", "t1")
    p.write_text(p.read_text(encoding="utf-8").replace("## State", "## Must\n\n## State"), encoding="utf-8")
    assert run(root, "lint", str(p)) == 1


def test_must_out_of_order_rejected(root):
    lead_template(root)
    p = new(root, "lead", "lead1")
    t = p.read_text(encoding="utf-8").replace("## Must\n<!-- M<n>｜… -->\n\n", "")
    p.write_text(t.replace("## Result", "## Must\n## Result"), encoding="utf-8")
    assert run(root, "lint", str(p)) == 1


def test_lead_without_must_still_ok(root):
    p = new(root, "lead", "lead1")
    assert run(root, "lint", str(p)) == 0
