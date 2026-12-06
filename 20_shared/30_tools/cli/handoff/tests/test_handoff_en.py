"""handoff.py / worker_sample.py bilingual Log labels (card L####): Chinese and English lines both count."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import handoff  # noqa: E402
import worker_sample  # noqa: E402
from test_handoff import C, cardp, root, run, set_time  # noqa: E402,F401  (root, cardp are fixtures)


@pytest.mark.parametrize("t,ok", [("接手：s-new 上任（前任 s-old）", True), ("Took over: s-new (predecessor s-old)", True),
                                  ("Took over: s-new", True), ("Took over: s-newer", False), ("接手：s-newer 上任", False)])
def test_took_over_zh_en(t, ok):
    assert handoff.took_over(t, "s-new") is ok


@pytest.mark.parametrize("ln", ["2026-11-22 10:00 接手：s-new 上任", "2026-11-22 10:00 Took over: s-new"])
def test_term_start_zh_en(ln):
    assert handoff.term_start({"sections": {"Log": ln}}, "s-new") == "2026-11-22 10:00"


@pytest.mark.parametrize("ln", ["2026-11-22 10:00 接手：s-old 上任", "2026-11-22 10:00 Took over: s-old"])
def test_worker_sample_takeover_zh_en(tmp_path, ln):
    p = tmp_path / "L0001_lead.md"
    p.write_text("---\ntype: Card\nid: L0001\n---\n## Log\n" + ln + "\n", encoding="utf-8", newline="\n")
    assert worker_sample.term_start(p, "s-old") is not None


def _en_takeover(root, cardp, monkeypatch, *logs):
    run(root, "start", str(cardp), "--to", "s-new", "--apply")
    run(root, "takeover", str(cardp), "--now", "a", "--next", "b", "--apply")
    set_time(monkeypatch, 30)
    for ln in logs:
        C.main(["--root", str(root), "log", str(cardp), ln, "--apply"])
    return handoff.release_status(root, C.read_card(cardp), C.now())[0]


@pytest.mark.parametrize("ev", ["完成（證據：abc123）", "done (Evidence: abc123)", "done (evidence: abc123)",
                                "done (EVIDENCE: abc123)"])
def test_release_evidence_zh_en(root, cardp, monkeypatch, ev):
    assert not any("證據" in u for u in _en_takeover(root, cardp, monkeypatch, ev))


def test_release_without_evidence_word_is_unmet(root, cardp, monkeypatch):
    assert any("證據" in u for u in _en_takeover(root, cardp, monkeypatch, "done (proof: abc123)"))


def test_evidence_words_fixed_fallback():
    # te-06: fallback values compared item by item
    assert handoff.EVIDENCE == ("證據", "Evidence", "evidence")


def test_evidence_words_read_from_settings(tmp_path, monkeypatch):
    monkeypatch.setattr(handoff.C, "load_setting", lambda root, key, default: ["proof"])
    assert handoff.evidence_words(tmp_path) == ("proof",)
    monkeypatch.setattr(handoff.C, "load_setting", lambda root, key, default: None)
    assert handoff.evidence_words(tmp_path) == handoff.EVIDENCE


@pytest.mark.parametrize("ln", ["使用者要求介入：口頭", "user intervened: verbal", "Reclaimed: s-old reclaims"])
def test_release_blocked_by_intervention_zh_en(root, cardp, monkeypatch, ln):
    unmet = _en_takeover(root, cardp, monkeypatch, "x (Evidence: y)", ln)
    assert any("介入" in u for u in unmet)
