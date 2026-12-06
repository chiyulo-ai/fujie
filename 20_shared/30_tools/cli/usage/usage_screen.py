"""usage-screen 用途：開 1 個互動 claude、送 /usage、讀畫面上的用量百分比與重設時刻，寫進 20_shared/20_work/usage/usage_screen.json，然後關掉。
用法：python usage_screen.py [--apply] [--timeout 秒] [--claude 指令]｜python usage_screen.py --from-file <畫面文字檔> [--apply]
結束碼：0 成功（或乾跑）｜1 拒絕且未動檔（缺 pywinpty、參數錯）｜2 中途失敗（開不起來、逾時、解析不到 5 小時或 7 天）
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

TOOL = "usage-screen"
OUT_REL = "20_shared/20_work/usage/usage_screen.json"
QUOTA_REL = "20_shared/20_work/usage/quota.json"
RAW_REL = "20_shared/20_work/scratch/usage-terminal/last_screen.txt"
LOG_REL = "20_shared/20_work/usage/logs/usage-screen"

# Screen labels. If /usage wording changes, edit only this block.
LABEL_RE = re.compile(r"^\s*(Current session|Current week)\s*(?:\(([^)]*)\))?", re.I)
PERCENT_RE = re.compile(r"(\d{1,3}(?:\.\d+)?)\s*%\s*used", re.I)
RESET_RE = re.compile(r"\bResets?\s+(.+?)\s*$", re.I)
ALL_MODELS = {"", "all models"}
REQUIRED = ("five_hour", "seven_day")

PTY_COLS, PTY_ROWS = 120, 50
READY_QUIET_S = 3.0     # startup counts as done after this much silence
LOADING_GRACE_S = 10.0  # after 5h and 7d appear, wait at most this long for "Refreshing usage" to clear
EXIT_WAIT_S = 5.0

REFRESHING = "Refreshing usage"  # shown while /usage is still loading
FRAME_END = "\x1b[?2026l"       # end of a synchronized-update frame

TOKEN_RE = re.compile(
    r"\x1b\[([0-9;?<>=]*)[ -/]*([@-~])"      # CSI
    r"|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)"    # OSC
    r"|\x1b[()*+][0-9A-Za-z]|\x1b[=>78DMEc]"  # 2-char ESC
    r"|([\x00-\x1f\x7f])"                    # C0 control
    r"|([^\x00-\x1f\x7f\x1b]+)",             # printable run
    re.S)


def find_root(start: Path) -> Path | None:
    for p in [start, *start.parents]:
        if (p / "10_rulebook").is_dir() and (p / "20_shared").is_dir():
            return p
    return None


def emit(status: str, msg: str) -> None:
    print(f"[{TOOL}] {status} {msg}")


class Screen:
    """Minimal VT grid: cursor moves, erase, text. Enough for Claude Code's diff redraws; no colors, no wide chars."""

    def __init__(self, rows: int = PTY_ROWS, cols: int = PTY_COLS):
        self.rows, self.cols = rows, cols
        self.grid = [[" "] * cols for _ in range(rows)]
        self.r = self.c = 0

    def _clip(self, scroll: bool = False) -> None:
        """Cursor moves stop at the edges; only LF and line wrap scroll."""
        self.c = max(0, min(self.c, self.cols - 1))
        if self.r < 0:
            self.r = 0
        if not scroll:
            self.r = min(self.r, self.rows - 1)
        while self.r >= self.rows:
            self.grid.pop(0)
            self.grid.append([" "] * self.cols)
            self.r -= 1

    def _csi(self, params: str, final: str) -> None:
        if params.startswith("?"):
            return
        nums = [int(x) if x.isdigit() else 0 for x in params.split(";")] if params else []
        n = nums[0] if nums and nums[0] else 1
        p0 = nums[0] if nums else 0
        if final in "Hf":
            self.r = (nums[0] if nums and nums[0] else 1) - 1
            self.c = (nums[1] if len(nums) > 1 and nums[1] else 1) - 1
        elif final == "A":
            self.r -= n
        elif final == "B":
            self.r += n
        elif final == "C":
            self.c += n
        elif final == "D":
            self.c -= n
        elif final == "G":
            self.c = n - 1
        elif final == "d":
            self.r = n - 1
        elif final == "E":
            self.r, self.c = self.r + n, 0
        elif final == "F":
            self.r, self.c = self.r - n, 0
        elif final == "K":
            self._clip()
            row = self.grid[self.r]
            lo, hi = {0: (self.c, self.cols), 1: (0, self.c + 1)}.get(p0, (0, self.cols))
            row[lo:hi] = [" "] * (hi - lo)
        elif final == "J":
            self._clip()
            if p0 in (2, 3):
                self.grid = [[" "] * self.cols for _ in range(self.rows)]
            elif p0 == 0:
                self.grid[self.r][self.c:] = [" "] * (self.cols - self.c)
                for i in range(self.r + 1, self.rows):
                    self.grid[i] = [" "] * self.cols
            elif p0 == 1:
                for i in range(self.r):
                    self.grid[i] = [" "] * self.cols
                self.grid[self.r][: self.c + 1] = [" "] * (self.c + 1)
        self._clip()

    def feed(self, data: str, on_frame=None) -> None:
        for m in TOKEN_RE.finditer(data):
            final, ctl, text = m.group(2), m.group(3), m.group(4)
            if final:
                self._csi(m.group(1), final)
                if on_frame and m.group(0) == FRAME_END:
                    on_frame(self)
            elif ctl:
                if ctl == "\r":
                    self.c = 0
                elif ctl == "\n":  # ConPTY pairs CR LF; saved files may hold LF only
                    self.r, self.c = self.r + 1, 0
                    self._clip(scroll=True)
                elif ctl == "\b":
                    self.c = max(0, self.c - 1)
            elif text:
                for ch in text:
                    if self.c >= self.cols:
                        self.r, self.c = self.r + 1, 0
                        self._clip(scroll=True)
                    self.grid[self.r][self.c] = ch
                    self.c += 1

    def text(self) -> str:
        return "\n".join("".join(row).rstrip() for row in self.grid)


def read_raw(path: Path) -> str:
    # newline="" keeps bare CR: ConPTY uses it as carriage return, not as a new line.
    with open(path, encoding="utf-8", errors="replace", newline="") as f:
        return f.read()


def parse_stream(raw: str) -> tuple[dict, bool]:
    """Replay raw PTY output; return (windows, loading) from the last frame that has all REQUIRED windows."""
    best: list = [{}, True]

    def take(scr: Screen) -> None:
        t = scr.text()
        got = parse_screen(t)
        if all(k in got for k in REQUIRED):
            best[0], best[1] = got, REFRESHING in t

    scr = Screen()
    scr.feed(raw, take)
    take(scr)  # streams without frame markers
    return best[0], best[1]


def window_key(label: str, model: str | None) -> str:
    if label.lower() == "current session":
        return "five_hour"
    m = (model or "").strip().lower()
    m = re.sub(r"\s+only$", "", m)
    if m in ALL_MODELS:
        return "seven_day"
    return "seven_day_" + re.sub(r"[^a-z0-9]+", "_", m).strip("_")


def parse_screen(text: str) -> dict:
    """Parse one screen's text into {key: {used_percentage, resets_text, label}}."""
    out: dict = {}
    cur = None
    for line in text.split("\n"):
        m = LABEL_RE.match(line)
        if m:
            label = m.group(1) + (f" ({m.group(2)})" if m.group(2) is not None else "")
            cur = window_key(m.group(1), m.group(2))
            out[cur] = {"label": label.strip(), "used_percentage": None, "resets_text": None}
            line = line[m.end():]
        if cur is None:
            continue
        p = PERCENT_RE.search(line)
        if p and out[cur]["used_percentage"] is None:
            out[cur]["used_percentage"] = float(p.group(1))
        r = RESET_RE.search(line)
        if r and out[cur]["resets_text"] is None:
            out[cur]["resets_text"] = r.group(1)
    return {k: v for k, v in out.items() if v["used_percentage"] is not None}


class Reader:
    """Collect PTY output on a thread so the main loop can time out."""

    def __init__(self, proc):
        self.proc, self.buf, self.last = proc, [], time.monotonic()
        self.lock = threading.Lock()
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self) -> None:
        while True:
            try:
                data = self.proc.read(4096)
            except Exception:
                return
            if not data:
                if not self.proc.isalive():
                    return
                time.sleep(0.05)
                continue
            with self.lock:
                self.buf.append(data if isinstance(data, str) else data.decode("utf-8", "replace"))
                self.last = time.monotonic()

    def text(self) -> str:
        with self.lock:
            return "".join(self.buf)

    def quiet_for(self) -> float:
        with self.lock:
            return time.monotonic() - self.last


def wait_until(reader: Reader, deadline: float, quiet: float, done=None) -> bool:
    while time.monotonic() < deadline:
        if reader.quiet_for() >= quiet and (done is None or done(reader.text())):
            return True
        time.sleep(0.1)
    return False


def child_env() -> dict:
    # Same idea as the launcher: drop parent-session markers and API keys.
    return {k: v for k, v in os.environ.items()
            if not k.upper().startswith("CLAUDE") and k.upper() not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")}


def default_spawn(argv: list[str], cwd: str, env: dict):
    from winpty import PtyProcess  # pywinpty
    return PtyProcess.spawn(argv, cwd=cwd, env=env, dimensions=(PTY_ROWS, PTY_COLS))


def capture(argv: list[str], cwd: Path, timeout: float, spawn=default_spawn) -> tuple[str, str]:
    """Return (raw, status); status is ok | timeout."""
    deadline = time.monotonic() + timeout
    proc = spawn(argv, str(cwd), child_env())
    reader = Reader(proc)
    status = "timeout"
    try:
        if wait_until(reader, deadline, READY_QUIET_S, lambda t: len(t) > 0):
            proc.write("/usage")
            time.sleep(0.3)
            proc.write("\r")
            first_seen: list = []

            def drawn(t: str) -> bool:
                got, loading = parse_stream(t)
                if not all(k in got for k in REQUIRED):
                    return False
                if not first_seen:
                    first_seen.append(time.monotonic())
                return not loading or time.monotonic() - first_seen[0] >= LOADING_GRACE_S

            # The screen keeps animating a spinner, so do not wait for silence here.
            if wait_until(reader, deadline, 0.0, drawn):
                status = "ok"
    finally:
        try:
            proc.write("\x1b")
            time.sleep(0.3)
            proc.write("/exit\r")
            end = time.monotonic() + EXIT_WAIT_S
            while proc.isalive() and time.monotonic() < end:
                time.sleep(0.1)
        except Exception:
            pass
        if proc.isalive():
            try:
                proc.terminate(force=True)
            except Exception:
                pass
    return reader.text(), status


def read_five_hour(root: Path) -> str:
    try:
        q = json.loads((root / QUOTA_REL).read_text(encoding="utf-8"))
        return f"{q['five_hour']['used_percentage']}%（quota.json captured_at {q.get('captured_at')}）"
    except Exception:
        return "讀不到"


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def log(root: Path, *cols: str) -> None:
    d = root / LOG_REL
    d.mkdir(parents=True, exist_ok=True)
    now = datetime.now()
    with open(d / f"{now:%Y%m%d}.log", "a", encoding="utf-8", newline="\n") as f:
        f.write("\t".join([now.isoformat(timespec="seconds"), *cols]) + "\n")


def build_record(windows: dict, elapsed: float | None, source: str) -> dict:
    return {"captured_at": datetime.now().isoformat(timespec="seconds"), "source": source,
            "elapsed_seconds": elapsed, "windows": windows}


def main(argv: list[str] | None = None, spawn=default_spawn, root: Path | None = None) -> int:
    ap = argparse.ArgumentParser(prog="usage_screen.py")
    ap.add_argument("--apply", action="store_true", help="真的開 session（或真的寫檔）")
    ap.add_argument("--timeout", type=float, default=60.0)
    ap.add_argument("--claude", default="claude", help="claude 指令")
    ap.add_argument("--from-file", help="解析存好的畫面文字，不開 session")
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:  # argparse exits 2 on bad args; header and co-04 say 1
        return 1 if e.code == 2 else (e.code or 0)

    root = root or find_root(Path(__file__).resolve().parent)
    if root is None:
        emit("FAIL", "找不到根目錄")
        return 1
    out = root / OUT_REL

    if a.from_file:
        src = Path(a.from_file)
        if not src.is_absolute():
            src = (Path.cwd() / src).resolve()
            emit("OK", f"路徑轉成 {src}")
        if not src.is_file():
            emit("FAIL", f"找不到 {src}")
            return 1
        windows, _ = parse_stream(read_raw(src))
        for k, v in windows.items():
            emit("OK", f"{k} {v['used_percentage']}% 重設 {v['resets_text']}（{v['label']}）")
        missing = [k for k in REQUIRED if k not in windows]
        if missing:
            emit("FAIL", f"解析不到 {', '.join(missing)}")
            return 2
        if a.apply:
            write_json(out, build_record(windows, None, f"file:{src.name}"))
            emit("OK", f"已寫 {OUT_REL}")
        else:
            emit("SKIP", f"乾跑，不寫 {OUT_REL}；帶 --apply 才寫")
        return 0

    cmd = [a.claude]
    if not a.apply:
        emit("SKIP", f"乾跑：會在 {root} 開互動 `{a.claude}`（{PTY_COLS}x{PTY_ROWS}），送 /usage，"
                     f"最多等 {a.timeout:.0f} 秒，送 Esc 與 /exit 關掉，寫 {OUT_REL}、原始畫面存 {RAW_REL}；帶 --apply 才開")
        return 0
    if spawn is default_spawn:
        try:
            import winpty  # noqa: F401
        except ImportError:
            emit("STOP", "缺 pywinpty；裝法見 README")
            return 1

    emit("OK", f"開始前 5 小時：{read_five_hour(root)}")
    t0 = time.monotonic()
    try:
        raw, status = capture(cmd, root, a.timeout, spawn)
    except Exception as e:  # spawn failures surface here
        emit("FAIL", f"開不起來：{type(e).__name__}: {e}")
        log(root, "FAIL", "spawn", type(e).__name__)
        return 2
    elapsed = round(time.monotonic() - t0, 1)
    raw_path = root / RAW_REL
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    raw_path.write_text(raw, encoding="utf-8", newline="\n")
    emit("OK", f"耗時 {elapsed} 秒；原始畫面 {RAW_REL}")

    windows, _ = parse_stream(raw)
    for k, v in windows.items():
        emit("OK", f"{k} {v['used_percentage']}% 重設 {v['resets_text']}（{v['label']}）")
    missing = [k for k in REQUIRED if k not in windows]
    if status != "ok" or missing:
        emit("FAIL", f"{status}；解析不到 {', '.join(missing) or '無'}；用 --from-file {RAW_REL} 重試解析")
        log(root, "FAIL", status, str(elapsed))
        return 2
    write_json(out, build_record(windows, elapsed, "pty"))
    emit("OK", f"已寫 {OUT_REL}")
    emit("OK", f"結束後 5 小時：{read_five_hour(root)}（quota.json 要等下一次 statusline 才更新）")
    log(root, "OK", str(elapsed), ",".join(f"{k}={v['used_percentage']}" for k, v in windows.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
