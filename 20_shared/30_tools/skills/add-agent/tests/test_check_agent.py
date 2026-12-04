# 用途：check_agent.py 的回歸測試（自建暫存根，不碰真檔）
# 用法：python -m pytest -p no:cacheprovider 20_shared/30_tools/skills/add-agent/tests
# 結束碼：0 全過｜1 有失敗
import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
TOOL = HERE.parent / "check_agent.py"
sys.path.insert(0, str(HERE.parent))
import check_agent  # noqa: E402

V = "example-vendor"
SMOKE = "| # | 測什麼 | 結果 |\n|---|---|---|\n| 1 | 開得起來 | PASS 2026-12-03 |\n"


def build(root: Path, smoke: str = SMOKE) -> Path:
    (root / "20_shared/10_agents" / V).mkdir(parents=True)
    (root / "10_rulebook/50_settings/agents" / V).mkdir(parents=True)
    (root / "10_rulebook/denylist.json").write_text(json.dumps({
        "items": [{"id": "push", "name": "git push"}, {"id": "identity-read", "name": "讀機密"}],
        "allow": [{"id": "git-read"}],
        "project_exceptions": [],
        "project_exceptions_example": [{"id": "my-site"}],
    }), encoding="utf-8")
    a = root / "20_shared/10_agents" / V
    for f in ("README.md", "launch.md", "notes.md"):
        (a / f).write_text("# x\n", encoding="utf-8")
    (a / "denylist-map.md").write_text(
        "| 項目 id | 內容 | 這一家的機制 | 實測 |\n|---|---|---|---|\n"
        "| push | p | deny rule | 擋住 |\n| identity-read | i | deny rule | 擋住 |\n| git-read | g | allow | 放行 |\n",
        encoding="utf-8")
    (a / "gaps.md").write_text("| 做法 | 做什麼 | 代替 |\n|---|---|---|\n| stop | 停 | 人工 |\n", encoding="utf-8")
    (a / "smoke-test.md").write_text(smoke, encoding="utf-8")
    s = root / "10_rulebook/50_settings/agents" / V
    for t in check_agent.SETTING_TABLES:
        (s / f"{t}.json").write_text(json.dumps({"table": f"{V}.{t}", "entries": [{"id": f"{V}.{t}.a"}]}), encoding="utf-8")
    (root / "20_shared/10_agents/README.md").write_text(f"| `{V}/` | x | 試用 |\n", encoding="utf-8")
    return root


def test_complete_vendor_passes(tmp_path, capsys):
    fails, warns = check_agent.check(build(tmp_path), V)
    assert (fails, warns) == (0, 0), capsys.readouterr().out


def test_placeholder_and_missing_deny_id_fail(tmp_path, capsys):
    root = build(tmp_path)
    m = root / "20_shared/10_agents" / V / "denylist-map.md"
    m.write_text(m.read_text(encoding="utf-8").replace("| push | p | deny rule | 擋住 |\n", "") + "# <家名>\n", encoding="utf-8")
    fails, _ = check_agent.check(root, V)
    out = capsys.readouterr().out
    assert fails == 2
    assert "denylist-map 缺 push" in out and "佔位字未換" in out


def test_stale_map_row_warns(tmp_path, capsys):
    root = build(tmp_path)
    m = root / "20_shared/10_agents" / V / "denylist-map.md"
    m.write_text(m.read_text(encoding="utf-8") + "| g-drive | x | y | z |\n", encoding="utf-8")
    assert check_agent.check(root, V) == (0, 0)
    assert "WARN 步驟 3" in capsys.readouterr().out


def test_wrong_table_and_failed_smoke_fail(tmp_path, capsys):
    root = build(tmp_path, smoke=SMOKE.replace("PASS 2026-12-03", "FAIL 2026-12-03 開不起來"))
    p = root / "10_rulebook/50_settings/agents" / V / "hooks.json"
    p.write_text(json.dumps({"table": "<家>.hooks", "entries": [{}]}, ensure_ascii=False), encoding="utf-8")
    fails, pending = check_agent.check(root, V)
    out = capsys.readouterr().out
    assert (fails, pending) == (3, 0)  # placeholder, table name, smoke
    assert "FAIL 步驟 7 冒煙測試 #1" in out


@pytest.mark.parametrize("result", ["", "未跑（假廠商）"])
def test_unrun_smoke_warns_not_fail(tmp_path, capsys, result):
    root = build(tmp_path, smoke=SMOKE.replace("PASS 2026-12-03", result))
    assert check_agent.check(root, V) == (0, 1)
    out = capsys.readouterr().out
    assert "WARN 步驟 7 冒煙測試 1 項未跑" in out
    assert f"[check_agent] WARN {V}：FAIL 0、WARN 1；冒煙未跑 1 項，未完成" in out
    assert "] FAIL " not in out


def test_unrun_smoke_cli_exit_1(tmp_path):
    root = build(tmp_path, smoke=SMOKE.replace("PASS 2026-12-03", ""))
    r = subprocess.run([sys.executable, str(TOOL), V, "--root", str(root)], capture_output=True)
    assert r.returncode == 1


def test_unregistered_fails(tmp_path, capsys):
    root = build(tmp_path)
    (root / "20_shared/10_agents/README.md").write_text("| `other/` |\n", encoding="utf-8")
    assert check_agent.check(root, V)[0] == 1


@pytest.mark.parametrize("args,code", [(["--list-deny"], 0), ([V], 0), (["Bad_Id"], 2), ([], 2)])
def test_cli_exit_codes(tmp_path, args, code):
    root = build(tmp_path)
    r = subprocess.run([sys.executable, str(TOOL), *args, "--root", str(root)], capture_output=True)
    assert r.returncode == code, r.stdout.decode("utf-8", "replace")
    if args == ["--list-deny"]:
        assert r.stdout.decode("utf-8").count("\n") == 4  # root line + 3 ids; example not listed


def test_fixed_values():
    assert check_agent.AGENT_FILES == ("README.md", "launch.md", "denylist-map.md", "gaps.md", "smoke-test.md", "notes.md")
    assert check_agent.SETTING_TABLES == ("limits", "launch", "permissions", "hooks", "handoff", "models")
    assert check_agent.DENYLIST_REL == "10_rulebook/denylist.json"
