"""Card L#### D1-4: `--only stale-paths` prints at most 5 details plus the total; `--all` prints every one."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("check_mod", HERE.parent / "check.py")
check = importlib.util.module_from_spec(SPEC)
sys.modules["check_mod"] = check
SPEC.loader.exec_module(check)
OLD_SYS = "40_" + "system"


@pytest.fixture()
def root(tmp_path: Path) -> Path:
    r = tmp_path / "root"
    for d in ("10_rulebook", "20_shared", "30_workspace", "90_archive"):
        (r / d).mkdir(parents=True)
    (r / "README.md").write_text("---\ntype: Readme\ntitle: t\nstatus: draft\n---\n", encoding="utf-8")
    (r / "10_rulebook/enforcement.json").write_text(json.dumps({"entries": []}), encoding="utf-8")
    (r / "20_shared/a.md").write_text("\n".join(f"{OLD_SYS} {i}" for i in range(8)) + "\n", encoding="utf-8")
    return r


def details(out: str) -> list[str]:
    return [ln for ln in out.splitlines() if ln.startswith("    20_shared/a.md:")]


def test_stale_paths_capped_at_5(root, capsys):
    rc = check.main(["--only", "stale-paths"], root=root)
    out = capsys.readouterr().out
    assert rc == 1 and "FAIL stale-paths" in out
    assert len(details(out)) == 5
    assert "其餘 3 筆，共 8 筆（--only stale-paths --all 看全部）" in out


@pytest.mark.parametrize("flag", ["--all", "--all-details"])
def test_stale_paths_all(root, capsys, flag):
    check.main(["--only", "stale-paths", flag], root=root)
    out = capsys.readouterr().out
    assert len(details(out)) == 8 and "其餘" not in out


def test_short_cap_values():
    assert check.SHORT_CAP == {"stale-paths": 5}
