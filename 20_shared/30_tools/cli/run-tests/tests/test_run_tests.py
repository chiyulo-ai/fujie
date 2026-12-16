"""run_tests.py tests: fake root in tmp_path."""
from __future__ import annotations

import importlib.util
import json
import shutil
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("run_tests_mod", HERE.parent / "run_tests.py")
rt = importlib.util.module_from_spec(SPEC)
sys.modules["run_tests_mod"] = rt
SPEC.loader.exec_module(rt)
CFG = json.loads(rt.CONFIG_FILE.read_text(encoding="utf-8"))


def w(root: Path, rel: str, text: str = "") -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


PASS_PY = "def test_ok():\n    assert True\n"
FAIL_PY = "def test_bad():\n    assert 1 == 2\n"


@pytest.fixture
def root(tmp_path: Path) -> Path:
    r = tmp_path / "root"
    (r / "10_rulebook").mkdir(parents=True)
    (r / "20_shared").mkdir()
    return r


def test_discover_kinds_and_skips(root):
    w(root, "20_shared/30_tools/cli/a/tests/test_a.py", PASS_PY)
    w(root, "20_shared/30_tools/cli/a/tests/test_b.py", PASS_PY)
    w(root, "20_shared/30_tools/cli/b/tests/b.test.mjs", "")
    w(root, "20_shared/30_tools/cli/c/tests/c.test.ps1", "")
    w(root, "20_shared/30_tools/cli/d/test_not_in_tests_dir.py", PASS_PY)
    w(root, "20_shared/x/node_modules/pkg/tests/test_n.py", PASS_PY)
    w(root, "90_archive/old/tests/test_o.py", PASS_PY)
    w(root, "20_shared/90_trash/20261122/tests/test_t.py", PASS_PY)
    w(root, "30_workspace/30_projects/p/tests/test_p.py", PASS_PY)
    w(root, "20_shared/e/tests/test_skip.py", "# DO-NOT-RUN 需要網路\n" + PASS_PY)
    groups = {g.rel: g for g in rt.discover(root, CFG)}
    assert set(groups) == {"20_shared/30_tools/cli/a/tests", "20_shared/30_tools/cli/b/tests/b.test.mjs",
                           "20_shared/30_tools/cli/c/tests/c.test.ps1", "20_shared/e/tests"}
    assert groups["20_shared/30_tools/cli/a/tests"].kind == "pytest"
    assert len(groups["20_shared/30_tools/cli/a/tests"].files) == 2
    assert groups["20_shared/30_tools/cli/b/tests/b.test.mjs"].kind == "node"
    assert groups["20_shared/30_tools/cli/c/tests/c.test.ps1"].kind == "pwsh"
    assert groups["20_shared/e/tests"].skip


def test_projects_flag(root):
    w(root, "30_workspace/30_projects/p/tests/test_p.py", PASS_PY)
    assert rt.discover(root, CFG) == []
    assert [g.rel for g in rt.discover(root, CFG, projects=True)] == ["30_workspace/30_projects/p/tests"]


def test_exclude_from_config(root):
    w(root, "20_shared/30_tools/components/ui/tests/mic.test.mjs", "")
    (g,) = rt.discover(root, CFG)
    assert g.skip.startswith("排除")


def test_load_config_merges_local(tmp_path):
    main = w(tmp_path, "config.json", json.dumps({"extra_test_dirs": ["a"], "exclude": {"x": "1"}, "k": 1}))
    assert rt.load_config(main) == {"extra_test_dirs": ["a"], "exclude": {"x": "1"}, "k": 1}
    w(tmp_path, "config.local.json", json.dumps({"extra_test_dirs": ["b"], "exclude": {"y": "2"}}))
    assert rt.load_config(main) == {"extra_test_dirs": ["a", "b"], "exclude": {"x": "1", "y": "2"}, "k": 1}


def test_shared_config_has_no_private_paths():
    assert not any(d.startswith(("30_workspace/", "20_shared/50_machines/")) for d in CFG.get("extra_test_dirs", []))
    assert not any(k.startswith(("30_workspace/", "20_shared/50_machines/")) for k in CFG.get("exclude", {}))


def test_pwsh_tmp_param(tmp_path):
    p = w(tmp_path, "x.test.ps1", "#requires -Version 7\nparam([string]$Tmp)\n'hi'\n")
    assert rt.pwsh_tmp_param(p, CFG["pwsh_tmp_params"]) == "-Tmp"
    q = w(tmp_path, "y.test.ps1", "'no param'\n")
    assert rt.pwsh_tmp_param(q, CFG["pwsh_tmp_params"]) is None


def test_main_runs_pass_fail_skip(root, capsys):
    w(root, "20_shared/ok/tests/test_ok.py", PASS_PY)
    w(root, "20_shared/bad/tests/test_bad.py", FAIL_PY)
    w(root, "20_shared/skip/tests/test_s.py", "# DO-NOT-RUN\n" + PASS_PY)
    code = rt.main([], root=root)
    out = capsys.readouterr().out
    assert code == 1
    assert "[run-tests] OK 20_shared/ok/tests（pytest" in out
    assert "[run-tests] FAIL 20_shared/bad/tests（pytest" in out
    assert "[run-tests] SKIP 20_shared/skip/tests" in out
    assert out.strip().splitlines()[-1].startswith("[run-tests] FAIL 總計：過 1、不過 1、略過 1")
    assert not (root / "20_shared/20_work/scratch").exists()


def test_full_output_env_keeps_all_lines(root, capsys, monkeypatch):
    w(root, "20_shared/f/tests/test_f.py", "def test_bad():\n    print('MARKER-early')\n    print('x\\n' * 20)\n    assert 0\n")
    monkeypatch.delenv("RUN_TESTS_FULL_OUTPUT", raising=False)
    assert rt.main([], root=root) == 1
    assert "MARKER-early" not in capsys.readouterr().out
    monkeypatch.setenv("RUN_TESTS_FULL_OUTPUT", "1")
    assert rt.main([], root=root) == 1
    assert "MARKER-early" in capsys.readouterr().out


def test_main_filter_list_and_json(root, capsys):
    w(root, "20_shared/ok/tests/test_ok.py", PASS_PY)
    w(root, "20_shared/bad/tests/test_bad.py", FAIL_PY)
    assert rt.main(["--filter", "ok"], root=root) == 0
    capsys.readouterr()
    assert rt.main(["--list"], root=root) == 0
    assert "共 2 組" in capsys.readouterr().out
    rt.main(["--json", "--filter", "ok"], root=root)
    data = json.loads(capsys.readouterr().out)
    assert data["status"] == "OK" and data["results"][0]["group"] == "20_shared/ok/tests"


def test_bad_timeout_arg(root, capsys):
    assert rt.main(["--timeout", "0"], root=root) == 2


@pytest.mark.skipif(shutil.which("node") is None, reason="no node")
def test_node_group(root, capsys):
    w(root, "20_shared/n/tests/n.test.mjs", "import test from 'node:test';\ntest('ok', () => {});\n")
    assert rt.main([], root=root) == 0
    assert "OK 20_shared/n/tests/n.test.mjs（node" in capsys.readouterr().out


def test_timeout_kills(root, capsys):
    w(root, "20_shared/slow/tests/test_slow.py", "import time\n\ndef test_slow():\n    time.sleep(30)\n")
    assert rt.main(["--timeout", "3"], root=root) == 1
    assert "逾時 3s" in capsys.readouterr().out


def test_missing_interpreter_is_skip(root, capsys, monkeypatch):
    """F153 (L####): node/pwsh not installed -> SKIP with the reason, exit 0, not FAIL."""
    w(root, "20_shared/n/tests/n.test.mjs", "import test from 'node:test';\ntest('ok', () => {});\n")
    real = shutil.which
    monkeypatch.setattr(rt.shutil, "which", lambda name, *a, **k: None if name == "node" else real(name, *a, **k))
    monkeypatch.setattr(rt, "command", lambda root, g, cfg, tmp: (["node", "x"], {}))
    assert rt.main([], root=root) == 0
    out = capsys.readouterr().out
    assert "SKIP 20_shared/n/tests/n.test.mjs：找不到 node，未裝直譯器" in out and "略過 1" in out


# pass only when its sibling group is running at the same moment (each waits up to 20s for the other's start file)
SIBLING_PY = """import os, time
from pathlib import Path

def test_meet():
    d = Path(os.environ["MEET_DIR"])
    me, other = os.environ["RUN_TESTS_TMP"], None
    (d / Path(me).name).write_text(me, encoding="utf-8")
    end = time.monotonic() + 20
    while time.monotonic() < end and len(list(d.iterdir())) < 2:
        time.sleep(0.05)
    assert len(list(d.iterdir())) == 2
"""


def test_jobs_runs_groups_side_by_side_with_own_tmp(root, tmp_path, capsys, monkeypatch):
    meet = tmp_path / "meet"
    meet.mkdir()
    monkeypatch.setenv("MEET_DIR", str(meet))
    w(root, "20_shared/a/tests/test_a.py", SIBLING_PY)
    w(root, "20_shared/b/tests/test_b.py", SIBLING_PY)
    assert rt.main(["--jobs", "2"], root=root) == 0
    out = capsys.readouterr().out.strip().splitlines()
    assert out[0].startswith("[run-tests] OK 20_shared/a/tests") and out[1].startswith("[run-tests] OK 20_shared/b/tests")
    assert out[-1].startswith("[run-tests] OK 總計：過 2、不過 0、略過 0")
    tmps = sorted(p.read_text(encoding="utf-8") for p in meet.iterdir())
    assert len(set(tmps)) == 2 and [Path(t).name for t in tmps] == ["01", "02"]


def test_jobs_default_is_one(root, capsys):
    w(root, "20_shared/ok/tests/test_ok.py", PASS_PY)
    w(root, "20_shared/skip/tests/test_s.py", "# DO-NOT-RUN\n" + PASS_PY)
    assert rt.main([], root=root) == 0
    out = capsys.readouterr().out.strip().splitlines()
    assert out[0].startswith("[run-tests] OK 20_shared/ok/tests") and out[1].startswith("[run-tests] SKIP 20_shared/skip/tests")


def test_bad_jobs_arg(root, capsys):
    assert rt.main(["--jobs", "0"], root=root) == 2
    assert "--jobs 須 ≥1" in capsys.readouterr().out
