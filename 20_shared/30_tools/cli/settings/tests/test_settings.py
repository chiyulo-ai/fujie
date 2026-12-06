"""Tests for settings.py. All fixtures live under tmp_path; the real registry is never read."""
import json
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import settings as S  # noqa: E402


def entry(id, value=1, **kw):
    e = {"id": id, "name": id.rsplit(".", 1)[-1], "kind": "value", "value": value, "status": "planned",
         "implements": "", "where": [{"at": "x", "verify": "y"}], "source": "test", "note": ""}
    e.update(kw)
    return e


def write(root: Path, rel: str, table: str, entries, title="t"):
    p = root / "10_rulebook" / "50_settings" / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"table": table, "title": title, "entries": entries}, ensure_ascii=False), encoding="utf-8")
    return p


@pytest.fixture
def root(tmp_path):
    (tmp_path / "20_shared").mkdir()
    write(tmp_path, "common/quota.json", "common.quota", [
        entry("common.quota.wrap", 90, roles=["lead", "worker"], note="寫 State"),
        entry("common.quota.handoff", {"lead": 400000, "other": 200000}, kind="map", roles=["lead", "worker"]),
    ])
    write(tmp_path, "agents/claude-code/limits.json", "claude-code.limits", [
        entry("claude-code.limits.wrap", 90, implements="common.quota.wrap"),
    ])
    write(tmp_path, "agents/_template/limits.json", "<家>.limits", [entry("<家>.limits.x")])
    S.main(["--root", str(tmp_path), "index", "--apply"])
    return tmp_path


def run(root, *args, capsys=None):
    code = S.main(["--root", str(root), *args])
    return code


def test_find_root_walks_up(root):
    deep = root / "20_shared" / "30_tools" / "cli" / "settings"
    deep.mkdir(parents=True)
    assert S.find_root(deep / "settings.py") == root


def test_find_root_missing(tmp_path):
    with pytest.raises(S.SettingsError):
        S.find_root(tmp_path / "a" / "b.py")


def test_load_value_and_default(root):
    assert S.load_value("common.quota.wrap", root) == 90
    assert S.load_value("common.quota.handoff", root)["lead"] == 400000
    assert S.load_value("no.such.id", root, default=None) is None
    with pytest.raises(S.SettingsError):
        S.load_value("no.such.id", root)


def test_template_folder_skipped(root):
    ids = [e["id"] for _, e in S.all_entries(S.load_tables(root))]
    assert not any(i.startswith("<家>") for i in ids)


def test_check_ok(root, capsys):
    assert run(root, "check") == 0
    assert "[settings] OK 2 張子表、3 筆" in capsys.readouterr().out


def test_check_duplicate_and_dangling(root, capsys):
    write(root, "common/git.json", "common.git", [
        entry("common.git.a"), entry("common.git.a"), entry("common.git.b", implements="common.nothing"),
    ])
    S.main(["--root", str(root), "index", "--apply"])
    assert run(root, "check") == 1
    out = capsys.readouterr().out
    assert "id 重複：common.git.a" in out
    assert "implements 指不到：common.nothing" in out


def test_check_missing_field_bad_status_kind_prefix(root, capsys):
    bad = entry("common.git.a", status="done", kind="rule")
    del bad["source"]
    write(root, "common/git.json", "common.git", [bad, entry("common.other.b")])
    S.main(["--root", str(root), "index", "--apply"])
    assert run(root, "check") == 1
    out = capsys.readouterr().out
    assert "缺欄位 source" in out
    assert "status 不在清單：done" in out
    assert "kind 不在清單：rule" in out
    assert "id 不以子表字首 common.git. 開頭" in out


def test_check_too_many_entries(root, capsys):
    write(root, "common/git.json", "common.git", [entry(f"common.git.e{i}") for i in range(41)])
    S.main(["--root", str(root), "index", "--apply"])
    assert run(root, "check") == 1
    assert "41 筆，超過 40" in capsys.readouterr().out


def test_check_role_cap(root, capsys):
    write(root, "common/git.json", "common.git", [entry(f"common.git.e{i}", roles=["reviewer"]) for i in range(11)])
    S.main(["--root", str(root), "index", "--apply"])
    assert run(root, "check") == 1
    assert "角色 reviewer 的摘要 11 筆" in capsys.readouterr().out


def test_check_legacy_rules(root, capsys):
    write(root, "legacy/x.json", "legacy.x", [
        entry("legacy.x.a", status="legacy", disposition="採用", adopted_as="common.quota.wrap"),
        entry("legacy.x.b", status="planned", disposition="也許", adopted_as=["common.none"]),
    ])
    S.main(["--root", str(root), "index", "--apply"])
    assert run(root, "check") == 1
    out = capsys.readouterr().out
    assert "legacy.x.b：legacy 子表的 status 要是 legacy" in out
    assert "legacy.x.b：disposition" in out
    assert "adopted_as 指不到：common.none" in out
    assert "legacy.x.a" not in out


def test_check_stale_index(root, capsys):
    write(root, "common/git.json", "common.git", [entry("common.git.a")])
    assert run(root, "check") == 1
    assert "index.md 的子表或筆數過期" in capsys.readouterr().out


def test_check_broken_json(root, capsys):
    (root / "10_rulebook" / "50_settings" / "common" / "bad.json").write_text("{", encoding="utf-8")
    assert run(root, "check") == 1
    assert "JSON 讀不了" in capsys.readouterr().out


def test_index_dry_run_then_apply_keeps_head(root, capsys):
    idx = root / "10_rulebook" / "50_settings" / "index.md"
    text = idx.read_text(encoding="utf-8").replace("# 設定總表", "# 設定總表（自訂）")
    idx.write_text(text, encoding="utf-8")
    write(root, "common/git.json", "common.git", [entry("common.git.a")], title="git 的界線")
    assert run(root, "index") == 0
    assert "乾跑" in capsys.readouterr().out
    assert "common.git" not in idx.read_text(encoding="utf-8")
    assert run(root, "index", "--apply") == 0
    new = idx.read_text(encoding="utf-8")
    assert "# 設定總表（自訂）" in new
    assert "| `common.git` | git 的界線 | 1 | 未審 |" in new
    assert "| `common.quota` | t | 2 | 未審 |" in new


def test_get_value_table_find(root, capsys):
    assert run(root, "get", "common.quota.wrap") == 0
    assert json.loads(capsys.readouterr().out)["value"] == 90
    assert run(root, "value", "common.quota.handoff") == 0
    assert json.loads(capsys.readouterr().out) == {"lead": 400000, "other": 200000}
    assert run(root, "table", "common/quota") == 0
    out = capsys.readouterr().out
    assert out.startswith("common.quota｜t｜2 筆")
    assert run(root, "find", "state") == 0
    assert "common.quota.wrap" in capsys.readouterr().out
    assert run(root, "get", "nope") == 1
    assert run(root, "table", "nope") == 1


def test_summary_role_aware(root, capsys):
    assert run(root, "summary", "worker") == 0
    lines = capsys.readouterr().out.splitlines()
    assert "wrap：90" in lines
    assert "handoff：200000" in lines
    assert run(root, "summary", "lead") == 0
    assert "handoff：400000" in capsys.readouterr().out
    assert run(root, "summary", "boss") == 1


def test_summary_capped(root):
    write(root, "common/git.json", "common.git", [entry(f"common.git.e{i}", roles=["reviewer"]) for i in range(12)])
    assert len(S.summary("reviewer", root)) == 10


def test_bad_args_and_missing_root(tmp_path):
    assert S.main(["--root", str(tmp_path), "check"]) == 2
    assert S.main(["nonsense"]) == 2


def test_settings_ref(root, capsys):
    vol = root / "10_rulebook" / "30_data"
    vol.mkdir(parents=True)
    (vol / "x.md").write_text(
        "照設定 `common.quota.wrap`；`machines.<台>.power`；`common.quota.nope`；檔名 `machines.md`；`tools.<x>.y`\n",
        encoding="utf-8")
    write(root, "machines/laptop.json", "machines.laptop", [entry("machines.laptop.power")])
    S.main(["--root", str(root), "index", "--apply"])
    assert run(root, "check") == 1
    out = capsys.readouterr().out
    assert "settings-ref：10_rulebook/30_data/x.md:1 引用的 common.quota.nope" in out
    assert "tools.<x>.y" in out
    assert "machines.md" not in out
    assert "machines.<台>.power" not in out
    assert "common.quota.wrap 設定表查不到" not in out


def test_settings_ref_vendor_not_installed(root, capsys):
    vol = root / "10_rulebook" / "30_data"
    vol.mkdir(parents=True)
    (vol / "x.md").write_text("照 `claude-code.limits.nope`\n", encoding="utf-8")
    assert run(root, "check") == 1
    assert "claude-code.limits.nope 設定表查不到" in capsys.readouterr().out
    shutil.rmtree(root / "10_rulebook" / "50_settings" / "agents" / "claude-code")
    S.main(["--root", str(root), "index", "--apply"])
    capsys.readouterr()
    assert run(root, "check") == 0
    out = capsys.readouterr().out
    assert "[settings] SKIP settings-ref：廠商層 claude-code 未裝，略過 1 處引用" in out
    assert "設定表查不到" not in out
    assert "WARN" not in out
    assert out.strip().splitlines()[-1].startswith("[settings] OK ")


def test_settings_ref_vendor_not_installed_one_line_per_vendor(root, capsys):
    vol = root / "10_rulebook" / "30_data"
    vol.mkdir(parents=True)
    (vol / "x.md").write_text("照 `claude-code.limits.a`\n照 `claude-code.limits.b`\n", encoding="utf-8")
    shutil.rmtree(root / "10_rulebook" / "50_settings" / "agents" / "claude-code")
    S.main(["--root", str(root), "index", "--apply"])
    capsys.readouterr()
    assert run(root, "check") == 0
    lines = capsys.readouterr().out.strip().splitlines()
    skips = [x for x in lines if " SKIP " in x]
    assert skips == ["[settings] SKIP settings-ref：廠商層 claude-code 未裝，略過 2 處引用"]
    assert lines[-1].startswith("[settings] OK ")


@pytest.mark.parametrize("prefix", ["common", "machines", "tools"])
def test_settings_ref_core_prefix_fails_without_vendor(root, capsys, prefix):
    shutil.rmtree(root / "10_rulebook" / "50_settings" / "agents" / "claude-code")
    vol = root / "10_rulebook" / "30_data"
    vol.mkdir(parents=True)
    (vol / "x.md").write_text(f"照 `{prefix}.x.nope`\n", encoding="utf-8")
    S.main(["--root", str(root), "index", "--apply"])
    capsys.readouterr()
    assert run(root, "check") == 1
    out = capsys.readouterr().out
    assert f"{prefix}.x.nope 設定表查不到" in out
    assert f"{prefix}.x.nope：廠商層" not in out


def test_summary_snake_case_role_key(root):
    write(root, "common/git.json", "common.git",
          [entry("common.git.t", {"sub_lead": "frontier/medium", "other": "x"}, kind="map", roles=["sub-lead"])])
    assert "t：frontier/medium" in S.summary("sub-lead", root)


def test_fmt_value():
    assert S.fmt_value(None) == "（不設）"
    assert S.fmt_value(True) == "true"
    assert S.fmt_value(["a", "b"]) == "a、b"
    assert S.fmt_value({"min": 20, "max": 55}) == "min=20，max=55"
    assert S.fmt_value({"lead": 1, "other": 2}, "worker") == "2"
