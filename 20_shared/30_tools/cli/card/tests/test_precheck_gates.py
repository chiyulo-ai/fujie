"""Card L####: accept runs lint, check.py card-schema / report-format and a secret scan before writing (D1);
dispatch stops on the 5h quota or CPU threshold read from the settings table, --force-quota overrides (D2).
Fake cards folder, fake quota file, fake CPU reading, fake settings lookup; no real session, no real settings."""
import random
import shutil
import string
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_flow import (FakeProcs, card, card_flow, content, launcher, lead, root, run, snapshot,  # noqa: E402,F401
                       ss, task_cards, worker_card, write_quota)

QUOTA_KEY = "common.quota.five_hour_stop_new_workers"
LOAD_KEY = "claude-code.hooks.load_limits"


def test_gate_constants():
    assert card_flow.QUOTA_STOP_KEY == QUOTA_KEY
    assert card_flow.LOAD_LIMITS_KEY == LOAD_KEY
    assert card_flow.LOAD_CPU_FIELD == "cpu_pct"
    assert card_flow.CPU_SAMPLE_S == 0.1
    assert card_flow.ACCEPT_CHECKS == ("card-schema", "report-format")


# ---------------------------------------------------------------- D1 accept gate

def ready(root, lead, launcher, ss, monkeypatch, **kw):
    t, cid, sess = worker_card(root, lead, launcher, **kw)
    fp = FakeProcs([{"pid": 100, "ppid": 1, "name": "claude.exe", "cmd": f"claude --name {sess} x"}])
    monkeypatch.setattr(ss, "list_processes", fp.lister)
    monkeypatch.setattr(ss, "kill_tree", fp.killer)
    return t, cid, fp


def test_accept_bad_result_first_line_writes_nothing(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid, fp = ready(root, lead, launcher, ss, monkeypatch, result="收好了\n證據：abc1234；3 passed")
    before = snapshot(root)
    capsys.readouterr()
    assert run(root, "accept", cid, "--verdict", "ok", "--apply") == 1
    o = capsys.readouterr().out
    assert "[card] FAIL report-format（check.py --only report-format -v）" in o
    assert "Result 首行「收好了」" in o  # the detail line, as -v prints it
    assert "[card] FAIL 未動檔" in o
    assert snapshot(root) == before
    assert fp.killed == []


def test_accept_lint_fail_writes_nothing(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid, fp = ready(root, lead, launcher, ss, monkeypatch)
    raw = t.read_text(encoding="utf-8").replace("## Scope", "## Scoop")
    t.write_text(raw, encoding="utf-8", newline="\n")
    before = snapshot(root)
    capsys.readouterr()
    assert run(root, "accept", cid, "--verdict", "ok", "--apply") == 1
    o = capsys.readouterr().out
    assert "[card] FAIL lint：" in o and "[card] FAIL 未動檔" in o
    assert snapshot(root) == before


def fake_token() -> str:
    # built at run time so this test file itself holds no secret-shaped string
    rnd = random.Random(684)
    return "ghp" + "_" + "".join(rnd.choice(string.ascii_letters + string.digits) for _ in range(36))


@pytest.mark.skipif(shutil.which("gitleaks") is None, reason="gitleaks not installed")
def test_accept_secret_in_add_file_writes_nothing(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid, fp = ready(root, lead, launcher, ss, monkeypatch)
    leak = root / "leak.py"
    leak.write_text(f'TOKEN = "{fake_token()}"\n', encoding="utf-8")
    monkeypatch.setattr(card_flow.C._card_do(), "commit_problems", lambda r, m: [])
    monkeypatch.setattr(card_flow.C._card_do(), "add_problems", lambda r, q: [])
    before = snapshot(root)
    capsys.readouterr()
    assert run(root, "accept", cid, "--verdict", "ok", "--add", str(leak), "--commit", "feat:x-收件", "--apply") == 1
    o = capsys.readouterr().out
    assert "[card] FAIL 秘密掃描（check.py --secrets）結束碼 1" in o
    assert "[card] FAIL 未動檔" in o
    assert snapshot(root) == before


def test_accept_without_gitleaks_only_warns(root, lead, launcher, ss, monkeypatch, capsys):
    t, cid, fp = ready(root, lead, launcher, ss, monkeypatch)
    monkeypatch.setattr(card_flow.shutil, "which", lambda name: None)
    capsys.readouterr()
    assert run(root, "accept", cid, "--verdict", "ok", "--apply") == 0
    o = capsys.readouterr().out
    # L#### N4: default shows the count only; the WARN text needs --verbose
    assert "秘密掃描）：過；警告 1 項（細節加 --verbose）" in o and "找不到 gitleaks" not in o
    assert card.read_card(t)["head"]["status"] == "done"


def test_accept_good_card_passes_gate(root, lead, launcher, ss, monkeypatch):
    t, cid, fp = ready(root, lead, launcher, ss, monkeypatch)
    assert run(root, "accept", cid, "--verdict", "ok", "--apply") == 0
    assert card.read_card(t)["head"]["status"] == "done"


# ---------------------------------------------------------------- D2 dispatch gate

def settings(monkeypatch, vals: dict):
    real = card.load_setting
    monkeypatch.setattr(card, "load_setting",
                        lambda root, key, default=None: vals[key] if key in vals else real(root, key, default))


def dispatch(root, launcher, *extra):
    return run(root, "dispatch", "--from", str(content(root)), "--title", "x", "--name", "job",
               "--launcher", str(launcher), *extra)


def test_dispatch_stops_on_quota(root, lead, launcher, monkeypatch, capsys):
    settings(monkeypatch, {QUOTA_KEY: 85, LOAD_KEY: {"cpu_pct": 85}})
    monkeypatch.setattr(card_flow, "CPU_READER", lambda: 10.0)
    write_quota(root, five=85.0)
    capsys.readouterr()
    inputs = root / "content.md"  # the dispatch helper rewrites the test's input file

    def tree():
        return {k: v for k, v in snapshot(root).items() if k != inputs}
    before = tree()
    assert dispatch(root, launcher, "--apply") == 1
    o = capsys.readouterr().out
    assert f"[card] STOP 5 小時額度 85% ≥ 85%（{QUOTA_KEY}）：不開新 worker" in o
    assert "[card] STOP 未建卡、未開 worker" in o
    assert task_cards(root) == [] and tree() == before


def test_dispatch_stops_on_cpu(root, lead, launcher, monkeypatch, capsys):
    settings(monkeypatch, {QUOTA_KEY: 85, LOAD_KEY: {"cpu_pct": 85}})
    monkeypatch.setattr(card_flow, "CPU_READER", lambda: 92.0)
    write_quota(root, five=10.0)
    capsys.readouterr()
    assert dispatch(root, launcher, "--apply") == 1
    assert f"[card] STOP CPU 92% ≥ 85%（{LOAD_KEY}.cpu_pct）" in capsys.readouterr().out
    assert task_cards(root) == []


def test_dispatch_below_thresholds_goes(root, lead, launcher, monkeypatch, capsys):
    settings(monkeypatch, {QUOTA_KEY: 85, LOAD_KEY: {"cpu_pct": 85}})
    monkeypatch.setattr(card_flow, "CPU_READER", lambda: 84.9)  # L####: below; equal now stops
    write_quota(root, five=84.9)
    assert dispatch(root, launcher, "--apply") == 0
    assert len(task_cards(root)) == 1


def test_dispatch_stops_on_cpu_equal_limit(root, lead, launcher, monkeypatch, capsys):
    """L####: CPU equal to cpu_pct stops, as the setting note says "≥ cpu_pct" (hooks/turn_line.py uses >= too)."""
    settings(monkeypatch, {QUOTA_KEY: 85, LOAD_KEY: {"cpu_pct": 85}})
    monkeypatch.setattr(card_flow, "CPU_READER", lambda: 85.0)
    write_quota(root, five=10.0)
    capsys.readouterr()
    assert dispatch(root, launcher, "--apply") == 1
    assert f"[card] STOP CPU 85% ≥ 85%（{LOAD_KEY}.cpu_pct）：不開新 worker" in capsys.readouterr().out
    assert task_cards(root) == []


def test_dispatch_dry_run_only_warns(root, lead, launcher, monkeypatch, capsys):
    settings(monkeypatch, {QUOTA_KEY: 85, LOAD_KEY: {"cpu_pct": 85}})
    monkeypatch.setattr(card_flow, "CPU_READER", lambda: 10.0)
    write_quota(root, five=90.0)
    capsys.readouterr()
    assert dispatch(root, launcher) == 0
    assert "[card] WARN 乾跑：--apply 會擋，5 小時額度 90%" in capsys.readouterr().out


def test_force_quota_goes_and_logs_on_lead(root, lead, launcher, monkeypatch, capsys):
    settings(monkeypatch, {QUOTA_KEY: 85, LOAD_KEY: {"cpu_pct": 85}})
    monkeypatch.setattr(card_flow, "CPU_READER", lambda: 10.0)
    write_quota(root, five=90.0)
    assert dispatch(root, launcher, "--force-quota", "收尾只差這張", "--apply") == 0
    assert len(task_cards(root)) == 1
    logs = [b for _, b in card.log_lines(card.read_card(lead))]
    assert any(b.startswith("越過額度把關（5 小時額度 90% ≥ 85%") and b.endswith("：收尾只差這張") for b in logs)


def test_missing_setting_keys_only_warn(root, lead, launcher, monkeypatch, capsys):
    settings(monkeypatch, {QUOTA_KEY: None, LOAD_KEY: None})
    monkeypatch.setattr(card_flow, "CPU_READER", lambda: 99.0)
    write_quota(root, five=99.0)
    capsys.readouterr()
    assert dispatch(root, launcher, "--apply") == 0
    o = capsys.readouterr().out
    assert f"[card] WARN 設定表找不到 {QUOTA_KEY}" in o
    assert f"[card] WARN 設定表找不到 {LOAD_KEY}.cpu_pct" in o


def test_unknown_readings_only_warn(root, lead, launcher, monkeypatch, capsys):
    settings(monkeypatch, {QUOTA_KEY: 85, LOAD_KEY: {"cpu_pct": 85}})
    monkeypatch.setattr(card_flow, "CPU_READER", lambda: None)
    capsys.readouterr()
    assert dispatch(root, launcher, "--apply") == 0  # no quota.json at all
    o = capsys.readouterr().out
    assert "不看 5 小時額度" in o and "[card] WARN CPU 讀不到，不看 CPU" in o


def test_cpu_percent_reads_a_number():
    v = card_flow.cpu_percent()
    assert v is None or 0.0 <= v <= 100.0
