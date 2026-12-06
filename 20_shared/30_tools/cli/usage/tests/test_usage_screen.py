"""usage_screen 的解析與流程測試；不開真 session；fixture 自建，另 1 份是實際畫面的格式改成合成數值（方案名、讀數、時區、日期皆假）。
用法：python -m pytest -p no:cacheprovider -q 20_shared/30_tools/cli/usage/tests
結束碼：照 pytest
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import usage_screen as us  # noqa: E402

E = "\x1b"
SCREEN = (
    f"{E}[?25l{E}]0;claude{E}\\{E}[2J{E}[1;1H{E}[1m Settings:  Status   Config   {E}[7mUsage{E}[0m"
    f"{E}[3;1H Current session{E}[4;1H {E}[38;5;75m█████{E}[39m{E}[20C30% used"
    f"{E}[5;1H Resets 4:10am (Asia/Taipei)"
    f"{E}[7;1H Current week (all models){E}[8;1H ██████████{E}[3C69.5% used"
    f"{E}[9;1H Resets Nov 30, 1am (Asia/Taipei)"
    f"{E}[11;1H Current week (Fable){E}[12;1H ███{E}[3C76% used\r\n"
    f" Resets Nov 30, 1am (Asia/Taipei)\r\n"
    f"{E}[14;1H{E}[2m Esc to cancel{E}[0m{E}[?25h"
)


def make_root(tmp_path: Path) -> Path:
    (tmp_path / "10_rulebook").mkdir()
    (tmp_path / "20_shared/20_work/usage").mkdir(parents=True)
    return tmp_path


FIXTURE = Path(__file__).resolve().parent / "fixtures/usage_screen_20261128.txt"


def test_real_capture_three_windows():
    # Byte layout of a real pywinpty capture (2026-11-28) with synthetic values: bare CR, CSI G word spacing,
    # diff redraws that change 45% -> 46% and 7:10am -> 7:09am after the first frame.
    got, loading = us.parse_stream(us.read_raw(FIXTURE))
    assert {k: (v["used_percentage"], v["resets_text"]) for k, v in got.items()} == {
        "five_hour": (24.0, "7:09am (Europe/Oslo)"),
        "seven_day": (46.0, "Jan 15, 12:41am (Europe/Oslo)"),
        "seven_day_fable": (58.0, "Jan 15, 12:41am (Europe/Oslo)"),
    }
    assert loading is False


def test_diff_redraw_updates_value():
    # Second frame rewrites only the digits in place.
    raw = SCREEN + f"{E}[?2026l{E}[?2026h{E}[4;27H42{E}[?2026l"
    got, _ = us.parse_stream(raw)
    assert got["five_hour"]["used_percentage"] == 42.0


def test_csi_g_keeps_word_gap():
    # Regression: CSI G between words must leave a gap, not glue "Currentsession".
    raw = f"{E}[1;1H{E}[2GCurrent{E}[10Gsession\r\n{E}[2G42%{E}[6Gused\r\n{E}[2GResets{E}[9G4:09am"
    scr = us.Screen()
    scr.feed(raw)
    assert " Current session\n 42% used\n Resets 4:09am\n" in scr.text()
    got = us.parse_screen(scr.text())
    assert got["five_hour"]["used_percentage"] == 42.0
    assert got["five_hour"]["resets_text"] == "4:09am"


def test_loading_flag_while_refreshing():
    got, loading = us.parse_stream(SCREEN + f"{E}[15;1H Refreshing usage…{E}[?2026l")
    assert "five_hour" in got and loading is True


def test_parse_screen_with_control_codes():
    got, _ = us.parse_stream(SCREEN)
    assert got == {
        "five_hour": {"label": "Current session", "used_percentage": 30.0, "resets_text": "4:10am (Asia/Taipei)"},
        "seven_day": {"label": "Current week (all models)", "used_percentage": 69.5,
                      "resets_text": "Nov 30, 1am (Asia/Taipei)"},
        "seven_day_fable": {"label": "Current week (Fable)", "used_percentage": 76.0,
                            "resets_text": "Nov 30, 1am (Asia/Taipei)"},
    }


def test_window_key_fixed_values():
    cases = [("Current session", None, "five_hour"), ("Current week", None, "seven_day"),
             ("Current week", "all models", "seven_day"), ("Current week", "Fable", "seven_day_fable"),
             ("Current week", "Opus only", "seven_day_opus"), ("Current week", "Sonnet 5", "seven_day_sonnet_5")]
    for label, model, key in cases:
        assert us.window_key(label, model) == key, (label, model)


def test_from_file_dry_run_writes_nothing(tmp_path):
    root = make_root(tmp_path)
    f = tmp_path / "screen.txt"
    f.write_text(SCREEN, encoding="utf-8")
    assert us.main(["--from-file", str(f)], root=root) == 0
    assert not (root / us.OUT_REL).exists()
    assert us.main(["--from-file", str(f), "--apply"], root=root) == 0
    data = json.loads((root / us.OUT_REL).read_text(encoding="utf-8"))
    assert data["windows"]["seven_day_fable"]["used_percentage"] == 76.0


def test_from_file_missing_returns_1(tmp_path):
    assert us.main(["--from-file", str(tmp_path / "none.txt")], root=make_root(tmp_path)) == 1


def test_dry_run_does_not_spawn(tmp_path):
    def boom(*a):
        raise AssertionError("spawned")
    assert us.main([], spawn=boom, root=make_root(tmp_path)) == 0


class FakePty:
    """Prints a banner, answers /usage with SCREEN, exits on /exit."""

    def __init__(self):
        self.out = ["banner> "]
        self.typed = ""
        self.alive = True
        self.writes = []

    def read(self, n):
        if self.out:
            return self.out.pop(0)
        if not self.alive:
            raise EOFError
        return ""

    def write(self, s):
        self.writes.append(s)
        self.typed += s
        if self.typed.endswith("/usage\r"):
            self.out.append(SCREEN)
        if self.typed.endswith("/exit\r"):
            self.alive = False

    def isalive(self):
        return self.alive

    def terminate(self, force=False):
        self.alive = False


def test_apply_with_fake_pty(tmp_path, monkeypatch):
    monkeypatch.setattr(us, "READY_QUIET_S", 0.2)
    monkeypatch.setattr(us, "EXIT_WAIT_S", 0.2)
    root = make_root(tmp_path)
    fake = FakePty()
    t0 = time.monotonic()
    assert us.main(["--apply", "--timeout", "30"], spawn=lambda *a: fake, root=root) == 0
    # Esc goes out as soon as the windows parse, far before the 30 s timeout.
    assert time.monotonic() - t0 < 5
    assert "\x1b" in fake.writes
    data = json.loads((root / us.OUT_REL).read_text(encoding="utf-8"))
    assert set(data["windows"]) == {"five_hour", "seven_day", "seven_day_fable"}
    assert fake.writes[-1] == "/exit\r" and not fake.alive
    assert (root / us.RAW_REL).exists()


def test_apply_timeout_returns_2(tmp_path, monkeypatch):
    monkeypatch.setattr(us, "READY_QUIET_S", 0.1)
    monkeypatch.setattr(us, "EXIT_WAIT_S", 0.2)

    class Mute(FakePty):
        def write(self, s):
            self.writes.append(s)

    root = make_root(tmp_path)
    m = Mute()
    assert us.main(["--apply", "--timeout", "1"], spawn=lambda *a: m, root=root) == 2
    assert not (root / us.OUT_REL).exists()
    assert not m.alive  # terminated
