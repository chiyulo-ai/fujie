"""Purpose: card: create, lint, read and update cards (lead / project / task) per contract section 7.
Usage: python card.py [--root DIR] new|lint|show|list|search|stats|set|log|state|trim|do|review-header|dispatch|accept|reject|scope|must|checks ...  (writers are dry-run unless --apply; do, review-header in card_do.py; dispatch, accept, reject, scope in card_flow.py; must in card_must.py; checks in card_check.py)
Exit codes: 0 OK | 1 WARN, lint problems, or rejected without writing (bad arguments, card not found, lock timeout, do pre-checks; a blocked verify still records Open/Log under --apply) | 2 FAIL midway (do commit rejected after the card was written, dispatch/accept stopped partway)
"""
from __future__ import annotations

import argparse
import contextlib
import importlib
import json
import os
import re
import shlex
import socket
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

TOOL = "card"
SECTIONS = ["Goal", "Done when", "Scope", "State", "Decisions", "Log", "Result"]
# optional sections: allowed only on these kinds, placed where ORDER puts them (lead Must list)
OPTIONAL_SECTIONS = {"Must": ("lead",)}
ORDER = ["Goal", "Done when", "Scope", "Must", "State", "Decisions", "Log", "Result"]
STATE_ITEMS = ["Now", "Next", "Waiting", "Open", "Running", "Notes"]
HEAD_KEYS = ["type", "id", "title", "kind", "status", "drive", "owner", "previous",
             "tier", "rules", "rules_ref", "created"]
KINDS = ("lead", "project", "task")
STATUSES = ("todo", "doing", "blocked", "review", "done", "cancel")
# closed statuses: no further moves without --force (cancel = dropped, S-1)
CLOSED = ("done", "cancel")
# wf-02 status table (10_rulebook/10_collaboration/workflow.md ### wf-02).
# set / do may make these moves; review -> done only via accept, review -> doing only via reject;
# any open status -> blocked, and -> cancel with --reason.
# tests/test_state.py binds these to the wf-02 table once it has a Via column.
SET_MOVES = {("todo", "doing"), ("doing", "review"), ("blocked", "doing"), ("blocked", "todo")}
FLOW_MOVES = {"accept": {("review", "done")}, "reject": {("review", "doing")}}
# lead and project cards keep moving freely (Scope)
FREE_KINDS = ("lead", "project")
DRIVES = ("auto", "wait")
TIERS = ("frontier", "strong", "standard", "light")
EFFORTS = ("low", "medium", "high", "xhigh", "max")
STATE_MAX_LINES = 15
# per-item char limit; lint reports WARN only. Table value wins (settings id below); this is the fallback.
STATE_FIELD_MAX_KEY = "common.card.state_field_max_chars"
STATE_FIELD_MAX_DEFAULT = {"now": 300, "next": 600, "waiting": 300, "open": 1000, "running": 300, "notes": 1000}
ID_RE = re.compile(r"^[A-Z]\d{4,}$")
WRITE_RE = re.compile(r"^\s*(?:[-*]\s*)?(?:可寫|可動|writable|write)\s*[:：]", re.I)  # same as hooks/pay_guard.py
TS_RE = re.compile(r"^(?:- )?(\d{4}-\d{2}-\d{2} \d{2}:\d{2})(?:\s|$)")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
BAD_NAME_RE = re.compile(r"[\s\\/:*?\"<>|\[\]]+")
CARD_ROOT_REL = Path("20_shared") / "20_work" / "cards"


class CardError(Exception):
    """Raised for user-facing failures (printed as FAIL, exit 2)."""


# one correct call per subcommand, printed after a bad-argument FAIL (guessed flags, 45 times)
USAGE_EXAMPLES = {
    "": 'python card.py do L0001 --now "…" --log "…" --apply',
    "new": 'python card.py new --kind task --title "…" --short kebab-name --from 20_shared/20_work/scratch/x/content.md --apply',
    "lint": "python card.py lint 20_shared/20_work/cards/L0001_lead.md",
    "show": "python card.py show L0001 --brief",
    "list": "python card.py list --ready",
    "search": 'python card.py search "關鍵字"',
    "set": "python card.py set L0001 --status review --apply",
    "log": 'python card.py log L0001 "測試 12 passed（證據：pytest 輸出）" --apply',
    "state": 'python card.py state L0001 --now "…" --next "…" --apply',
    "trim": 'python card.py trim L0001 --log-before "2026-11-28 12:00" --apply',
    "do": 'python card.py do L0001 --status review --result-from 20_shared/20_work/scratch/x/result.md --add <檔> --commit "feat:x-…" --apply',
    "review-header": "python card.py review-header L0001 --apply",
    "dispatch": 'python card.py dispatch --from 20_shared/20_work/scratch/x/content.md --title "…" --short kebab-name --type builder --apply',
    "accept": 'python card.py accept L#### --verdict "D1–D5 過" --apply',
    "reject": 'python card.py reject L#### --reason "…" --apply',
    "send-review": "python card.py send-review L#### --reviewer rev-L#### --apply",
    "scope": "python card.py scope L#### --add-path 20_shared/30_tools/cli/x/ --apply",
    "must": "python card.py must L0001 --summary",
}


class UsageParser(argparse.ArgumentParser):
    """argparse with the tool's FAIL line and 1 correct example instead of the usage dump (co-03)."""
    tool = TOOL
    examples = USAGE_EXAMPLES

    def parse_known_args(self, args=None, namespace=None):
        # unrecognized arguments are reported by the top parser, whose prog has no subcommand
        self._argv = list(sys.argv[1:] if args is None else args)
        return super().parse_known_args(args, namespace)

    def error(self, message):
        sub = self.prog.split()[1] if len(self.prog.split()) > 1 else ""
        if not sub:
            sub = next((x for x in getattr(self, "_argv", []) if x in self.examples), "")
        print(f"[{self.tool}] FAIL 參數錯：{message}")
        print(f"[{self.tool}] FAIL 正確用法：{self.examples.get(sub, self.examples[''])}")
        sys.exit(1)  # co-04: bad arguments are a refusal with nothing changed


def usage_hint(examples: dict, cmd: str | None, tool: str = TOOL) -> None:
    ex = examples.get(cmd or "")
    if ex:
        out("FAIL", f"正確用法：{ex}", tool)


# checks run on one card when its status turns review (checks run after hand-in, 49 times)
REVIEW_CHECKS = "card-schema,report-format,evidence,handoff"
CHECK_TOOL_REL = Path("20_shared") / "30_tools" / "cli" / "check" / "check.py"
REVIEW_CHECK_TIMEOUT_S = 120
# optional front-matter key: 1 command (split to argv, no shell), run once on hand-in; read only from the card file
VERIFY_KEY = "verify"
VERIFY_TIMEOUT_S = 60
VERIFY_TAIL_LINES = 5
# S-1: moving to done (accept, set/do --status done) refuses unless verify exits 0; more lines than the review WARN
VERIFY_BLOCK_TAIL_LINES = 20
VERIFY_SHELL_RE = re.compile(r"[|&;<>`$\r\n]")
VERIFY_SKIP_HINT = '修好再收，或帶 --skip-verify "<理由>"（理由寫進卡 Log）'
SKIP_VERIFY_HELP = "到 done 時不跑卡的 verify 的理由；寫進卡 Log（沒有 verify 時不記）"


def verify_cmd(card_path: Path) -> str:
    """The card's verify command, '' when absent or unreadable."""
    try:
        cmd = read_card(card_path)["head"].get(VERIFY_KEY)
    except (OSError, UnicodeDecodeError):
        return ""
    return cmd.strip() if isinstance(cmd, str) else ""


def verify_exec(root: Path, cmd: str) -> tuple[int | None, list[str], str]:
    """Run cmd once without a shell. (exit code, output lines, '') or (None, [], why it did not run)."""
    # F007 (L####): no shell. Anyone who can write a card must not get pipes, chaining or redirects at the root.
    if VERIFY_SHELL_RE.search(cmd):
        return None, [], "驗法含 shell 符號（| & ; < > ` $ 換行），不跑"
    try:
        argv = shlex.split(cmd)
    except ValueError as e:
        return None, [], f"驗法拆不開：{e}"
    try:
        r = subprocess.run(argv, cwd=root, capture_output=True, stdin=subprocess.DEVNULL,
                           timeout=VERIFY_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        return None, [], f"驗法逾 {VERIFY_TIMEOUT_S} 秒未結束，已中止"
    except OSError as e:
        return None, [], f"驗法沒跑成：{type(e).__name__}"
    text = (r.stdout + b"\n" + r.stderr).decode("utf-8", "replace")
    return r.returncode, [x.rstrip() for x in text.splitlines() if x.strip()], ""


def verify_run(root: Path, card_path: Path) -> int | None:
    """Run the card's verify command once; WARN with the last lines on non-zero. Never blocks. Returns the exit code."""
    cmd = verify_cmd(card_path)
    if not cmd:
        return None
    rc, lines, why = verify_exec(root, cmd)
    if rc is None:
        out("WARN", f"{why}（不擋）：{cmd}")
        return None
    if rc == 0:
        out("OK", f"驗法結束碼 0：{cmd}")
        return 0
    out("WARN", f"驗法結束碼 {rc}（不擋）：{cmd}")
    for x in lines[-VERIFY_TAIL_LINES:]:
        out("WARN", f"驗法輸出｜{x}")
    return rc


def verify_gate(root: Path, card_path: Path, skip: str | None, apply: bool = False) -> tuple[list[str], str]:
    """Done gate (S-1): (FAIL lines, Log line). Exit 0 passes; non-zero or not run refuses unless --skip-verify
    gives a reason, which becomes the Log line. The status is never changed here; a refusal is recorded in the
    card's Open and Log for the retry loop (verify_fail_record), only with apply."""
    cmd = verify_cmd(card_path)
    if skip is not None and not skip.strip():
        return ["--skip-verify 要寫理由"], ""
    if not cmd:
        if skip:
            out("WARN", "卡沒有 verify：--skip-verify 不記")
        return [], ""
    if skip:
        return [], f"略過驗法（{cmd}）：{one_line(skip)}"
    rc, lines, why = verify_exec(root, cmd)
    if rc == 0:
        out("OK", f"驗法結束碼 0：{cmd}")
        return [], ""
    tail = [why] if rc is None else lines[-VERIFY_BLOCK_TAIL_LINES:]
    head = f"{why}，不可到 done：{cmd}" if rc is None else f"驗法結束碼 {rc}，不可到 done：{cmd}"
    verify_fail_record(root, card_path, f"結束碼 {rc}" if rc is not None else why, cmd, tail, apply)
    body = [] if rc is None else [f"驗法輸出｜{x}" for x in tail]
    return [head, *body, VERIFY_SKIP_HINT], ""


# S-1 retry loop: a blocked verify leaves its last lines in Open; the count lives in Log
VERIFY_FAIL_TAG = "verify 失敗 #"
VERIFY_FAIL_LOG_RE = re.compile(r"verify 失敗 #(\d+)")
VERIFY_FAIL_OPEN_RE = re.compile(r"(?:；\s*)?〔verify 失敗 #\d+[^〕]*〕")
VERIFY_FAIL_BLOCK_AT = 3
CARD_TOOL_REL = "20_shared/30_tools/cli/card/card.py"


def verify_refused_note(vprobs: list[str], apply: bool) -> str:
    """Closing FAIL line after a verify refusal: the status is untouched, but the failure may have been recorded."""
    if apply and VERIFY_SKIP_HINT in vprobs:
        return "status 未改（verify 失敗已記卡 Open 與 Log）"
    return "未動檔"


def verify_fail_open(open_now: str, n: int, at: str, what: str, tail: list[str], cap: int) -> str:
    """Open with the previous verify block replaced by `〔verify 失敗 #n …〕` at the end, within cap chars;
    when long, the oldest of the tail lines are cut first."""
    rest = VERIFY_FAIL_OPEN_RE.sub("", one_line(open_now)).strip()
    rest = re.sub(r"^；\s*", "", rest)
    lead = f"〔{VERIFY_FAIL_TAG}{n}（{at}，{what}）："
    body = "｜".join(one_line(x).replace("〔", "[").replace("〕", "]") for x in tail)
    sep = "；" if rest else ""
    room = cap - len(rest) - len(sep) - len(lead) - 1 if cap else len(body)
    if len(body) > room:
        body = "…" + body[len(body) - max(room - 1, 0):] if room > 1 else "…"
    return f"{rest}{sep}{lead}{body}〕"


def verify_fail_record(root: Path, card_path: Path, what: str, cmd: str, tail: list[str], apply: bool) -> int:
    """Write `verify 失敗 #n` into Open (last lines) and Log; from the VERIFY_FAIL_BLOCK_AT-th time on, WARN with the
    turn-blocked command. Never changes status. Returns n."""
    c = read_card(card_path)
    n = 1 + max((int(m) for m in VERIFY_FAIL_LOG_RE.findall(c["sections"].get("Log", ""))), default=0)
    at = stamp()
    cap = state_field_limits(root).get("open", 0)
    log = f"{at} {VERIFY_FAIL_TAG}{n}：{what}（{cmd}）；末 {len(tail)} 行寫進 Open"

    def fn(ct: CardText):
        ct.set_state("Open", verify_fail_open(c["state"].get("Open", ""), n, at[11:], what, tail, cap))
        ct.append("Log", log)
    try:
        edit_card(card_path, fn, apply)
    except CardError as e:
        out("WARN", f"verify 失敗沒記進卡：{e}")
        return n
    out("WARN", f"{'已' if apply else '乾跑：會'}在卡 Open 記 {VERIFY_FAIL_TAG}{n}（末 {len(tail)} 行）、Log 記 1 行")
    if n >= VERIFY_FAIL_BLOCK_AT:
        cid = c["head"].get("id") or card_path.stem
        out("WARN", f"同卡第 {n} 次 verify 失敗：轉 blocked（不自動改）："
                    f"python {CARD_TOOL_REL} set {cid} --status blocked --apply，原因寫進 Open")
    return n


def review_check(root: Path, card_path: Path) -> None:
    """Run the card's verify command and checks, print the summary line; never blocks, never changes the exit code."""
    verify_run(root, card_path)
    tool = root / CHECK_TOOL_REL
    if not tool.is_file():
        out("SKIP", f"交件前 check：找不到 {CHECK_TOOL_REL.as_posix()}")
        return
    try:
        rel = card_path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        rel = str(card_path)
    try:
        r = subprocess.run([sys.executable, str(tool), "--only", REVIEW_CHECKS, rel], cwd=root,
                           capture_output=True, timeout=REVIEW_CHECK_TIMEOUT_S)
    except (OSError, subprocess.SubprocessError) as e:
        out("WARN", f"交件前 check 沒跑成：{type(e).__name__}（不擋）")
        return
    lines = [x for x in r.stdout.decode("utf-8", "replace").splitlines() if x.strip()]
    last = lines[-1].strip() if lines else f"沒有輸出（結束碼 {r.returncode}）"
    out("OK" if r.returncode == 0 else "WARN", f"交件前 check（{REVIEW_CHECKS}；不擋）：{last}")


# ---------------------------------------------------------------- status moves (wf-02)

FORCE_HINT = '例外帶 --force "<理由>"（理由寫進卡 Log）'
# the verdict is the text after the first heading colon; a review is a stub only when that whole verdict
# is empty or a template mark, so a real verdict that mentions TODO or <x> still counts
REVIEW_HEAD_SPLIT_RE = re.compile(r"：|:(?=\s|$)")
REVIEW_STUB_RE = re.compile(r"<[^<>]*>|待填|TBD|TODO|審查中|\.{3}|…", re.IGNORECASE)


def review_stub(first: str) -> bool:
    verdict = REVIEW_HEAD_SPLIT_RE.split(first, maxsplit=1)[-1].strip()
    return not verdict or bool(REVIEW_STUB_RE.fullmatch(verdict))


def move_problem(kind: str, old: str, new: str, via: str) -> str:
    """'' when wf-02 lets `via` (set|do|accept|reject) move a card from old to new; else why not and the right command."""
    if kind in FREE_KINDS:
        return ""
    if via in FLOW_MOVES:
        return "" if (old, new) in FLOW_MOVES[via] else f"{via} 只收 status=review 的卡（目前 {old or '（空）'}）"
    if old == new or old not in STATUSES:
        return ""
    if (old, new) in SET_MOVES or (new in ("blocked", "cancel") and old not in CLOSED):
        return ""
    fix = ("done 只經 card.py accept" if new == "done"
           else "退回用 card.py reject" if (old, new) == ("review", "doing") else "照 wf-02 表")
    return f"{old} → {new} 不在 wf-02 轉換表：{fix}"


def done_problem(kind: str, new: str) -> str:
    """set / do never make a task card done, --force or not, whatever the old status (C6 G4 #3)."""
    if kind in FREE_KINDS or new != "done":
        return ""
    return "done 只經 card.py accept（set、do 帶 --force 也不可到 done）"


# AI_ROLE values that never accept or reject (launch.py sets AI_ROLE; G4 #2)
NO_CLOSE_ROLES = ("worker", "reviewer", "baseline")


def self_close_problem(kind: str, owner: str, via: str, cid: str) -> str:
    """'' unless the caller is the card's own owner (AI_SESSION) or a worker-side AI_ROLE.
    Guards against mistakes only: env values are self-reported, a lead's subagents inherit the lead's env,
    and an empty env (user's own terminal, tests, check) passes."""
    if kind in FREE_KINDS:
        return ""
    sess = os.environ.get("AI_SESSION", "").strip()
    role = os.environ.get("AI_ROLE", "").strip()
    if sess and owner and sess == owner:
        who = f"AI_SESSION={sess} 是這張卡的 owner"
    elif role in NO_CLOSE_ROLES:
        who = f"AI_ROLE={role}"
    else:
        return ""
    cmd = (f'card.py accept {cid} --verdict "<驗收 1 行>" --apply' if via == "accept"
           else f'card.py reject {cid} --reason "<原因>" --apply')
    return f"{via} 不可自收（{who}）：請派工者執行 {cmd}"


def owner_change_problem(new: str) -> str:
    """'' unless a worker-side session sets owner to anything but its own session name:
    builder wrote --owner researcher, accept then found no process and the session stayed open."""
    sess = os.environ.get("AI_SESSION", "").strip()
    role = os.environ.get("AI_ROLE", "").strip()
    if role not in NO_CLOSE_ROLES or not sess or new == sess:
        return ""
    return f"--owner {new} 不收（AI_ROLE={role}）：owner 是啟動器寫的 session 名 {sess}，worker 不改；拿掉 --owner"


def force_reason(a) -> str:
    """--force value; given but blank is refused so every forced move carries a reason."""
    v = getattr(a, "force", None)
    if v is not None and not v.strip():
        raise CardError('--force 要寫理由：--force "<理由>"')
    return (v or "").strip()


def no_review_reason(a) -> str:
    """accept --no-review value (wf-11 'not reviewed' with a reason); blank is refused like --force."""
    v = getattr(a, "no_review", None)
    if v is not None and not v.strip():
        raise CardError('--no-review 要寫理由：--no-review "<理由>"')
    return (v or "").strip()


def force_line(old: str, new: str, via: str, reason: str) -> str:
    return f"強制轉換 {old or '（空）'}→{new}（{via}）：{one_line(reason)}"


CANCEL_HELP = "--status cancel 的理由（必給）；寫進卡 Log"


def cancel_role_problem(kind: str, cid: str, owner: str = "") -> str:
    """'' unless the card's own owner (AI_SESSION) or a worker-side AI_ROLE cancels a task card:
    cancelling is the dispatcher's call (W0961 review, W1016).
    Mistake guard only, like self_close_problem: env is self-reported and an empty env passes."""
    if kind in FREE_KINDS:
        return ""
    sess = os.environ.get("AI_SESSION", "").strip()
    role = os.environ.get("AI_ROLE", "").strip()
    if sess and owner and sess == owner:
        who = f"AI_SESSION={sess} 是這張卡的 owner"
    elif role in NO_CLOSE_ROLES:
        who = f"AI_ROLE={role}"
    else:
        return ""
    return f'--status cancel 只給派工者（{who}）：請派工者執行 card.py set {cid} --status cancel --reason "<理由>" --apply'


def cancel_line(a, old: str, new: str | None, head: dict | None = None) -> str:
    """Log line for a move to cancel; --reason is required there and refused elsewhere (S-1)."""
    v = getattr(a, "reason", None)
    if new != "cancel" or old == "cancel":
        if v is not None:
            raise CardError("--reason 只配 --status cancel")
        return ""
    h = head or {}
    if why := cancel_role_problem(h.get("kind", ""), h.get("id", ""), h.get("owner", "")):
        raise CardError(why)
    if v is None or not v.strip():
        raise CardError('--status cancel 要寫理由：--reason "<理由>"')
    return f"取消 {old or '（空）'}→cancel：{one_line(v)}"


def review_problem(root: Path, cid: str) -> str:
    """'' when cards/reviews/<cid>.md exists and its first body line is a real verdict (a2-F03)."""
    rel = (CARD_ROOT_REL / "reviews" / f"{cid}.md").as_posix()
    try:
        _, body = split_front((root / rel).read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return f"審查結果檔不在：{rel}"
    except (OSError, UnicodeDecodeError) as e:
        return f"讀不到審查結果檔 {rel}：{e}"
    first = next((ln.strip() for ln in body.splitlines() if ln.strip()), "")
    if review_stub(first):
        return f"審查結果檔是佔位（首行：{first or '空'}）：{rel}"
    return ""


def review_fix(cid: str) -> str:
    return (f"補救：派 reviewer 寫 {(CARD_ROOT_REL / 'reviews' / f'{cid}.md').as_posix()}（首行 HH:mm 卡 {cid} 審查：<結論>）"
            f'後重跑；不審（wf-11）就帶 --no-review "<理由>"（Log 記不審收件）')


# ---------------------------------------------------------------- basics

def out(level: str, msg: str, tool: str = TOOL) -> None:
    print(f"[{tool}] {level} {msg}")


def now() -> datetime:
    return datetime.now()


def stamp(dt: datetime | None = None) -> str:
    return (dt or now()).strftime("%Y-%m-%d %H:%M")


def find_root(start: Path | None = None) -> Path:
    """Walk up from start (default: this file) to the folder holding both 10_rulebook and 20_shared."""
    env = os.environ.get("AI_ROOT")
    p = (start or Path(__file__)).resolve()
    walked = next((d for d in [p] + list(p.parents) if (d / "10_rulebook").is_dir() and (d / "20_shared").is_dir()), None)
    if env:
        # I10: a stale AI_ROOT from another copy would put cards in that copy
        if walked is not None and not same_path(Path(env), walked):
            out("WARN", f"環境變數 AI_ROOT（{env}）和本工具所在的根（{walked}）不同；用 AI_ROOT。要用本夾請清掉 AI_ROOT")
        return Path(env)
    if walked is not None:
        return walked
    raise CardError(f"找不到根目錄（同時有 10_rulebook 與 20_shared 的夾），起點 {p}")


def same_path(a: Path, b: Path) -> bool:
    try:
        return os.path.normcase(str(a.resolve())) == os.path.normcase(str(b.resolve()))
    except OSError:
        return False


def cards_dir(root: Path) -> Path:
    return root / CARD_ROOT_REL


def atomic_write(path: Path, text: str) -> None:
    """Write UTF-8 (no BOM, LF) to a temp file in the same folder, then os.replace."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    for i in range(20):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:  # Windows: target briefly open by a reader
            if i == 19:
                raise
            time.sleep(0.05)


@contextlib.contextmanager
def file_lock(target: Path, timeout: float = 30.0, stale: float = 120.0):
    """Exclusive lock via an O_EXCL side file <target>.lock; stale locks older than `stale` s are broken."""
    lock = target.with_name(target.name + ".lock")
    lock.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + timeout
    while True:
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(os.getpid()).encode())
            os.close(fd)
            break
        except FileExistsError:
            try:
                if time.time() - lock.stat().st_mtime > stale:
                    lock.unlink()
                    continue
            except FileNotFoundError:
                continue
            if time.monotonic() > deadline:
                raise CardError(f"鎖不到 {lock}（逾 {timeout:.0f} 秒）")
            time.sleep(0.05)
    try:
        yield
    finally:
        with contextlib.suppress(FileNotFoundError):
            lock.unlink()


def load_setting(root: Path, key: str, default):
    """Read a value through cli/settings/settings.py load_value(); fall back to default on any problem."""
    import importlib.util
    p = root / "20_shared" / "30_tools" / "cli" / "settings" / "settings.py"
    if not p.is_file():
        return default
    try:
        spec = importlib.util.spec_from_file_location("ai_settings_loader", p)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)  # type: ignore[union-attr]
        fn = getattr(mod, "load_value")
        try:
            v = fn(key, root=root, default=None)
        except TypeError:
            v = fn(key)
        return default if v is None else v
    except Exception:  # noqa: BLE001  settings tool absent or broken: use default
        return default


# ---------------------------------------------------------------- parsing

def split_front(text: str) -> tuple[str | None, str]:
    text = text.replace("\r\n", "\n").lstrip("﻿")
    if not text.startswith("---\n"):
        return None, text
    end = text.find("\n---\n", 3)
    if end < 0:
        if text.endswith("\n---"):
            return text[4:-4], ""
        return None, text
    return text[4:end], text[end + 5:]


def _strip_comment(v: str) -> str:
    if v.startswith(("'", '"')):
        return v
    m = re.search(r"\s#", v)
    return v[:m.start()] if m else v


def parse_value(v: str):
    v = _strip_comment(v.strip()).strip()
    if v.startswith("[") and v.endswith("]"):
        return [x.strip().strip("'\"") for x in v[1:-1].split(",") if x.strip()]
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
        v = v[1:-1].replace('\\"', '"')
    return v


def parse_head(fm: str) -> dict:
    head: dict = {}
    for line in fm.split("\n"):
        if not line or line[0] in " \t#":
            continue
        k, sep, v = line.partition(":")
        if not sep:
            continue
        head[k.strip()] = parse_value(v)
    return head


def section_spans(lines: list[str]) -> list[tuple[str, int, int]]:
    """Return (name, heading_index, end_exclusive) for each '## ' heading."""
    idx = [(i, ln[3:].strip()) for i, ln in enumerate(lines) if ln.startswith("## ")]
    spans = []
    for n, (i, name) in enumerate(idx):
        end = idx[n + 1][0] if n + 1 < len(idx) else len(lines)
        spans.append((name, i, end))
    return spans


def parse_state(text: str) -> dict:
    state: dict = {}
    cur = None
    for ln in text.split("\n"):
        m = re.match(r"^- (\w+):\s?(.*)$", ln)
        if m and m.group(1) in STATE_ITEMS:
            cur = m.group(1)
            state[cur] = m.group(2).strip()
        elif cur and ln.startswith((" ", "\t")) and ln.strip():
            state[cur] = (state[cur] + "\n" + ln.strip()).strip()
    return state


def read_card(path) -> dict:
    """Public API. Returns {"path", "head": dict, "sections": {name: text}, "order": [names], "state": {item: text}}."""
    path = Path(path)
    text = path.read_text(encoding="utf-8")
    fm, body = split_front(text)
    head = parse_head(fm) if fm is not None else {}
    lines = body.split("\n")
    sections, order = {}, []
    for name, i, end in section_spans(lines):
        order.append(name)
        sections[name] = "\n".join(lines[i + 1:end]).strip("\n")
    return {"path": path, "head": head, "sections": sections, "order": order,
            "state": parse_state(sections.get("State", "")), "has_front": fm is not None}


def log_lines(card: dict) -> list[tuple[str, str]]:
    """Log entries as (timestamp, text) for lines that start with a timestamp."""
    res = []
    for ln in card["sections"].get("Log", "").split("\n"):
        m = TS_RE.match(ln)
        if m:
            res.append((m.group(1), ln[m.end():].strip() if m.end() < len(ln) else ""))
    return res


# ---------------------------------------------------------------- discovery

def all_cards(root: Path) -> list[Path]:
    res = []
    cd = cards_dir(root)
    if cd.is_dir():
        res += [p for p in sorted(cd.glob("*.md")) if not p.name.startswith("_") and p.name != "README.md"]
    ws = root / "30_workspace"
    if ws.is_dir():
        # folders starting with "_" (e.g. 30_projects/_template) hold templates, not cards; same rule as the cards folder
        res += sorted(p for p in ws.rglob("card.md")
                      if not any(part.startswith("_") for part in p.relative_to(ws).parts[:-1]))
    return res


def find_card(root: Path, ref: str) -> Path:
    p = Path(ref)
    if p.suffix == ".md" and p.is_file():
        return p.resolve()
    cd = cards_dir(root)
    hits = sorted(cd.glob(f"{ref}_*.md")) if cd.is_dir() else []
    if len(hits) == 1:
        return hits[0]
    for c in all_cards(root):
        try:
            if read_card(c)["head"].get("id") == ref:
                return c
        except (OSError, UnicodeDecodeError):
            continue
    raise CardError(f"找不到卡 {ref}")


# ---------------------------------------------------------------- lint

def waiting_problems(waiting: str) -> list[str]:
    """Waiting `until:` check shared by lint and `state` (L####: state accepted `until: 02:20`, the next `do` failed)."""
    m = re.search(r"until:\s*(\S+)", waiting or "")
    if m:
        try:
            datetime.fromisoformat(m.group(1))
        except ValueError:
            return [f"Waiting 的 until 時刻格式錯：{m.group(1)}"]
    return []


def lint_card(path: Path) -> list[str]:
    probs: list[str] = []
    try:
        c = read_card(path)
    except (OSError, UnicodeDecodeError) as e:
        return [f"讀不到：{e}"]
    if not c["has_front"]:
        return ["缺檔頭（--- 包住的 YAML）"]
    h = c["head"]
    for k in HEAD_KEYS:
        if k not in h:
            probs.append(f"檔頭缺 {k}")
    if h.get("type", "Card") != "Card":
        probs.append(f"type 應為 Card：{h.get('type')}")
    if "id" in h and not ID_RE.match(str(h["id"])):
        probs.append(f"id 格式錯（字首 1 個大寫字母＋至少 4 位數）：{h['id']}")
    if "title" in h and not str(h["title"]).strip():
        probs.append("title 是空的")
    for k, allowed in (("kind", KINDS), ("status", STATUSES), ("drive", DRIVES)):
        if k in h and h[k] not in allowed:
            probs.append(f"{k} 值不在 {'|'.join(allowed)}：{h[k]}")
    if "tier" in h:
        t = str(h["tier"]).split("/")
        if len(t) != 2 or t[0] not in TIERS or t[1] not in EFFORTS:
            probs.append(f"tier 應為 <等級>/<effort>：{h['tier']}")
    for k in ("rules", "rules_ref"):
        if k in h and not isinstance(h[k], list):
            probs.append(f"{k} 應為清單 [..]：{h[k]}")
    # optional: depends (list of card ids, may be empty or absent; list --ready reads it)
    if "depends" in h and h["depends"] not in ("", None):
        if not isinstance(h["depends"], list):
            probs.append(f"depends 應為清單 [L####, …]（可空）：{h['depends']}")
        else:
            probs += [f"depends 的卡號格式錯：{d}" for d in h["depends"] if not ID_RE.match(str(d))]
    # optional: skills (list, may be empty or absent)
    if "skills" in h and h["skills"] not in ("", None) and not isinstance(h["skills"], list):
        probs.append(f"skills 應為清單 [..]（可空）：{h['skills']}")
    # optional: Scope write line(s) must name at least one backticked path
    for ln in c["sections"].get("Scope", "").split("\n"):
        if WRITE_RE.match(ln) and not re.search(r"`[^`\s][^`]*`", ln):
            probs.append(f"Scope 的可寫行要用反引號寫路徑：{ln.strip()[:40]}")
    if "created" in h and not DATE_RE.match(str(h["created"])):
        probs.append(f"created 應為 YYYY-MM-DD：{h['created']}")
    for k in ("owner", "previous"):
        if k in h and isinstance(h[k], str) and re.search(r"\s", h[k]):
            probs.append(f"{k} 不可含空白：{h[k]}")
    # placement
    kind = h.get("kind")
    if kind == "project" and path.name != "card.md":
        probs.append("專案卡檔名應為 card.md")
    if kind in ("lead", "task"):
        if not path.name.startswith(f"{h.get('id')}_"):
            probs.append(f"檔名應為 <id>_<短名>.md：{path.name}")
        if kind == "lead" and not path.name.split("_", 1)[-1].startswith("lead"):
            probs.append("lead 卡的短名應以 lead 開頭")
    # sections
    order = c["order"]
    for s in SECTIONS:
        if s not in order:
            probs.append(f"缺段 ## {s}")
    extra = [s for s in order if s not in SECTIONS and kind not in OPTIONAL_SECTIONS.get(s, ())]
    if extra:
        probs.append(f"多出不認得的段：{', '.join(extra)}")
    known = [s for s in order if s in ORDER and s not in extra]
    if known != [s for s in ORDER if s in known]:
        probs.append(f"段的順序應為 {' / '.join(s for s in ORDER if s in SECTIONS or s in known)}")
    if len(set(order)) != len(order):
        probs.append("段名重複")
    # state
    st_text = c["sections"].get("State", "")
    st_lines = [ln for ln in st_text.split("\n") if ln.strip()]
    items = [m.group(1) for m in (re.match(r"^- (\w+):", ln) for ln in st_lines) if m]
    if [i for i in items if i in STATE_ITEMS] != STATE_ITEMS:
        probs.append(f"State 應依序有 6 項 {'/'.join(STATE_ITEMS)}，現有 {'/'.join(items) or '無'}")
    if len(st_lines) > STATE_MAX_LINES:
        probs.append(f"State 超過 {STATE_MAX_LINES} 行：{len(st_lines)}")
    probs += waiting_problems(c["state"].get("Waiting", ""))
    for s in ("Decisions", "Log"):
        for ln in c["sections"].get(s, "").split("\n"):
            if ln.strip() and not TS_RE.match(ln):
                probs.append(f"{s} 每行要以 YYYY-MM-DD HH:mm 開頭：{ln.strip()[:40]}")
    return probs


def state_field_limits(root: Path) -> dict:
    v = load_setting(root, STATE_FIELD_MAX_KEY, None)
    lim = dict(STATE_FIELD_MAX_DEFAULT)
    if isinstance(v, dict):
        lim.update({str(k).lower(): int(n) for k, n in v.items() if isinstance(n, int)})
    return lim


def state_field_warnings(path: Path, limits: dict) -> list[str]:
    """State items longer than limits[item.lower()] chars (continuation lines joined with newline)."""
    try:
        st = read_card(path)["state"]
    except (OSError, UnicodeDecodeError):
        return []
    res = []
    for item in STATE_ITEMS:
        n, cap = len(st.get(item, "")), limits.get(item.lower())
        if cap is not None and n > cap:
            res.append(f"State 的 {item} {n} 字，超過上限 {cap}")
    return res


STATE_TRIM_RATIO = 0.9  # suggested cut leaves room for one more edit


def state_over(vals: dict, limits: dict) -> list[str]:
    """Items about to be written ({item: text}) that exceed their limit: 'over by N' plus a cut at 90% of the cap.
    All items are checked before any write (L#### A1: lead<N> resent State 8 times, trimming by hand)."""
    res = []
    for item, v in vals.items():
        s, cap = one_line(v), limits.get(item.lower())
        if cap is not None and len(s) > cap:
            res.append(f"State 的 {item} {len(s)} 字，超出 {len(s) - cap} 字（上限 {cap}）；"
                       f"建議截到 {int(cap * STATE_TRIM_RATIO)} 字：{s[:int(cap * STATE_TRIM_RATIO)]}")
            res += sentence_cut_hint(item, s, cap)
    return res


SENTENCE_ENDS = "。；;"  # cut at a sentence end instead of mid-word


def sentence_cut_hint(item: str, s: str, cap: int) -> list[str]:
    """1 line with s cut after the last 。 or ； within cap chars; [] when s fits or has none."""
    if len(s) <= cap:
        return []
    i = max(s.rfind(c, 0, cap) for c in SENTENCE_ENDS)
    return [f"State 的 {item} 建議截點（上限內最後一個句號或分號，{i + 1} 字）：{s[:i + 1]}"] if i >= 0 else []


# ---------------------------------------------------------------- trim (move old Decisions / Log lines to a history file)

CLEANUP_EVERY_KEY = "common.card.cleanup_every_terms"
CLEANUP_EVERY_DEFAULT = 5
# Chinese and English labels both match (terms.md in en-rulebook scratch)
TERM_RE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2} (?:接手[:：]\s*\S+\s*上任|Took over:\s*\S+)")
TRIM_MARK = "清理（card.py trim）"
GRANT_RE = re.compile(r"(?:使用者授權|User grant)[:：]")
GRANT_UNTIL_RE = re.compile(r"（至\s*([^）]+)）|\(until\s*([^)]+)\)")
CONSENT_RE = re.compile(r"使用者同意[:：]\s*註冊排程|User approved:\s*register schedule")  # hooks/pay_guard.py matches these; never move
GRANT_DEFAULT_HOURS = 24  # same as hooks/pay_guard.py: a grant without an end time lasts 24 hours
DENYLIST_REL = "10_rulebook/denylist.json"


def consent_keep_res(root: Path, card_path: Path) -> list[re.Pattern]:
    """Quotes that denylist project_exceptions consent reads from this card file. denylist.exception_status looks
    only in the named file, so a moved quote turns the exception off. No denylist file: none.
    Unreadable denylist: refuse, so a consent line is never moved on a guess."""
    path = root / DENYLIST_REL
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        raise CardError(f"{DENYLIST_REL} 讀不到，不清理：{e}") from e
    rel = rel_win(root, card_path)
    quotes = {c["quote"] for e in data.get("project_exceptions") or [] for c in e.get("consent") or []
              if isinstance(c, dict) and c.get("file") == rel and c.get("quote")}
    return [re.compile(re.escape(q)) for q in sorted(quotes)]


def history_path(root: Path, card_path: Path) -> Path:
    # leading "_" = not a card for card.py and check.py card-schema (same as _template.md)
    return cards_dir(root) / "history" / ("_" + card_path.name)


GRANT_UNTIL_CARD_RE = re.compile(r"^(?:卡\s*([A-Z]\d{4,})\s*結案|card\s+([A-Z]\d{4,})\s+(?:is\s+)?done)$", re.I)


def grant_live(root: Path, line: str, at: datetime, strict: bool = False) -> bool:
    """True when line is a 使用者授權 grant that has not ended at `at` (end time, or 至卡 X 結案 with X not done).
    strict=False (trim): anything unclear is kept. strict=True (hook grant gate): only
    'YYYY-MM-DD HH:mm', '至卡 X 結案' / 'until card X done', or no end with a line stamp count; anything else or an
    unreadable card is ended (fail closed)."""
    hit = GRANT_RE.search(line)
    if not hit:
        return False
    m = GRANT_UNTIL_RE.search(line)
    if not m:
        ts = TS_RE.match(line)
        if not ts:
            return not strict
        if strict and re.search(r"至|until", line[hit.end():], re.I):
            return False  # an end written outside the （至 …） form: not understood
        return (at - datetime.strptime(ts.group(1), "%Y-%m-%d %H:%M")).total_seconds() < GRANT_DEFAULT_HOURS * 3600
    until = (m.group(1) or m.group(2)).strip()
    with contextlib.suppress(ValueError):
        return datetime.strptime(until, "%Y-%m-%d %H:%M") >= at
    if strict:
        c = GRANT_UNTIL_CARD_RE.match(until)
        if not c:
            return False
        try:
            return read_card(find_card(root, c.group(1) or c.group(2)))["head"].get("status") != "done"
        except (CardError, OSError, UnicodeDecodeError):
            return False
    ids = re.findall(r"[A-Z]\d{4,}", until)
    if not ids:
        return True  # unknown form: keep
    for cid in ids:
        try:
            if read_card(find_card(root, cid))["head"].get("status") != "done":
                return True
        except (CardError, OSError, UnicodeDecodeError):
            return True
    return False


def _entries_of(body: list[str]) -> list[tuple[str | None, list[str]]]:
    """Group section lines into (timestamp, lines); indented / untimed lines follow the entry above."""
    res: list[tuple[str | None, list[str]]] = []
    for ln in body:
        m = TS_RE.match(ln)
        if m or not res or not ln.strip():
            res.append((m.group(1) if m else None, [ln]))
        else:
            res[-1][1].append(ln)
    return res


def split_section(root: Path, body: list[str], before: str, decisions: bool, keep_res: list[re.Pattern],
                  at: datetime) -> tuple[list[str], list[str], list[str]]:
    """-> (kept_lines, moved_lines, kept_by_rule_lines). Entries stamped before `before` move unless a keep rule hits."""
    kept, moved, ruled = [], [], []
    for ts, lines in _entries_of(body):
        text = "\n".join(lines)
        if ts is None or ts >= before:
            kept += lines
            continue
        hit = any(r.search(text) for r in keep_res)
        if decisions and (CONSENT_RE.search(text) or grant_live(root, lines[0], at)):
            hit = True
        if hit:
            kept += lines
            ruled.append(lines[0])
        else:
            moved += lines
    return kept, moved, ruled


HISTORY_HEAD = """---
type: CardHistory
title: {cid} 的歷史
status: active
card: {cid}
source: {src}
---
# {cid} 的歷史：Decisions 與 Log
由 `card.py trim` 從卡原樣搬來；只加不改。各段內依搬入先後接續。
## Decisions
## Log
"""


def append_history(hist: Path, cid: str, src_rel: str, moved: dict[str, list[str]], apply: bool) -> str:
    if hist.is_file():
        text = hist.read_bytes().decode("utf-8").lstrip("﻿").replace("\r\n", "\n")
    else:
        text = HISTORY_HEAD.format(cid=cid, src=src_rel)
    ct = CardText(text)
    for sec in ("Decisions", "Log"):
        for ln in moved.get(sec, []):
            if not ln.strip():
                continue
            ct.append(sec, ln)
    new = ct.text()
    if apply:
        atomic_write(hist, new)
    return new


def rel_win(root: Path, p: Path) -> str:
    """Repo-relative path with '/' (F070 L####: works on Windows, Linux, macOS; name kept for callers)."""
    try:
        return p.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return str(p)


def trim_warnings(path: Path, every: int) -> list[str]:
    """Lead cards: WARN when `every` or more lead terms started since the last trim."""
    try:
        c = read_card(path)
    except (OSError, UnicodeDecodeError):
        return []
    if c["head"].get("kind") != "lead" or every <= 0:
        return []
    terms = 0
    for ln in c["sections"].get("Log", "").split("\n"):
        if TRIM_MARK in ln:
            terms = 0
        elif TERM_RE.match(ln):
            terms += 1
    if terms >= every:
        return [f"上次清理後已 {terms} 任 lead 上任（設定 {CLEANUP_EVERY_KEY}＝{every}）；該清理：card.py trim"]
    return []


# ---------------------------------------------------------------- editing

class CardText:
    """Text-preserving editor for one card file."""

    def __init__(self, text: str):
        fm, body = split_front(text)
        if fm is None:
            raise CardError("卡缺檔頭")
        self.fm_lines = fm.split("\n")
        self.lines = body.split("\n")

    def text(self) -> str:
        return "---\n" + "\n".join(self.fm_lines) + "\n---\n" + "\n".join(self.lines)

    def set_head(self, key: str, value: str) -> None:
        line = f"{key}: {value}".rstrip()
        for i, ln in enumerate(self.fm_lines):
            if re.match(rf"^{re.escape(key)}\s*:", ln):
                self.fm_lines[i] = line
                return
        self.fm_lines.append(line)

    def _span(self, name: str) -> tuple[int, int]:
        for n, i, end in section_spans(self.lines):
            if n == name:
                return i, end
        raise CardError(f"卡缺段 ## {name}")

    def append(self, section: str, line: str) -> None:
        i, end = self._span(section)
        j = end
        while j > i + 1 and not self.lines[j - 1].strip():
            j -= 1
        self.lines.insert(j, line)

    def set_section(self, name: str, body: list[str]) -> None:
        """Replace a section's lines (heading kept); ends with one empty line (blank before the next heading, or the final newline)."""
        i, end = self._span(name)
        self.lines[i + 1:end] = [x for x in body] + [""]

    def set_state(self, item: str, value: str) -> None:
        i, end = self._span("State")
        new = f"- {item}: {value}".rstrip()
        for k in range(i + 1, end):
            if re.match(rf"^- {item}:", self.lines[k]):
                stop = k + 1
                while stop < end and self.lines[stop].startswith((" ", "\t")) and self.lines[stop].strip():
                    stop += 1
                self.lines[k:stop] = [new]
                return
        # missing item: insert keeping canonical order
        pos = i + 1
        for k in range(i + 1, end):
            m = re.match(r"^- (\w+):", self.lines[k])
            if m and m.group(1) in STATE_ITEMS and STATE_ITEMS.index(m.group(1)) < STATE_ITEMS.index(item):
                pos = k + 1
        self.lines.insert(pos, new)


def one_line(s: str) -> str:
    return " ".join(str(s).split())


def edit_card(path: Path, fn, apply: bool) -> str:
    """Load, transform with fn(CardText), and atomically write when apply. Returns new text."""
    with file_lock(path):
        raw = path.read_bytes().decode("utf-8")
        ct = CardText(raw)
        fn(ct)
        new = ct.text()
        if apply:
            # keep the file's original line ending and BOM (co-08)
            disk = new.replace("\n", "\r\n") if "\r\n" in raw else new
            atomic_write(path, ("﻿" if raw.startswith("﻿") else "") + disk)
    return new


# ---------------------------------------------------------------- numbering

def _entries(data: dict) -> dict:
    """Settings table {'entries': [{id, value}]} -> {id: value}."""
    return {e.get("id"): e.get("value") for e in data.get("entries") or [] if isinstance(e, dict)}


def machine_prefix(root: Path) -> str:
    """Card id prefix from machines/<machine>.json (entry <machine>.card_prefix).

    Machine: env AI_MACHINE, else the table whose <machine>.hostname (or file stem) equals the host name,
    else 'laptop' on Windows and 'linux' elsewhere. Fallback prefix: L on Windows, X elsewhere.
    """
    fallback = "L" if os.name == "nt" else "X"
    host = socket.gethostname().lower()
    want = (os.environ.get("AI_MACHINE") or "").lower()
    d = root / "10_rulebook" / "50_settings" / "machines"
    tables: dict[str, dict] = {}
    if d.is_dir():
        for f in sorted(d.glob("*.json")):
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if isinstance(data, dict):
                tables[f.stem.lower()] = data
    machine = want
    if not machine:
        for stem, data in tables.items():
            ent = _entries(data)
            hn = ent.get(f"machines.{stem}.hostname") or ent.get(f"{stem}.hostname") or data.get("hostname")
            names = {stem, str(hn or "").lower()}
            if host in names:
                machine = stem
                break
    if not machine:
        machine = "laptop" if os.name == "nt" else "linux"
    data = tables.get(machine, {})
    ent = _entries(data)
    p = ent.get(f"machines.{machine}.card_prefix") or ent.get(f"{machine}.card_prefix") or data.get("card_prefix")
    if not p:
        m = load_setting(root, "common.card.id_prefix", {})
        p = m.get(machine) if isinstance(m, dict) else None
    return p if isinstance(p, str) and re.fullmatch(r"[A-Z]", p) else fallback


ROLE_PREFIX = {"worker": "W", "sub-lead": "S", "lead": "M"}   # override: setting common.card.role_prefix


def card_role(kind: str, name: str) -> str:
    """lead card named exactly 'lead' is the main lead; other lead cards are sub-leads; everything else is worker."""
    if kind == "lead":
        return "lead" if name == "lead" else "sub-lead"
    return "worker"


def role_prefix(root: Path, role: str) -> str:
    m = load_setting(root, "common.card.role_prefix", {})
    p = m.get(role) if isinstance(m, dict) else None
    return p if isinstance(p, str) and re.fullmatch(r"[A-Z]", p) else ROLE_PREFIX[role]


def existing_max(root: Path, prefix: str | None = None) -> int:
    """Highest card number; prefix None counts every letter (numbers are global across prefixes)."""
    m = 0
    for c in all_cards(root):
        cid = ""
        if c.parent == cards_dir(root):
            cid = c.name.split("_", 1)[0]
        else:
            with contextlib.suppress(OSError, UnicodeDecodeError):
                cid = str(read_card(c)["head"].get("id", ""))
        if ID_RE.match(cid) and (prefix is None or cid.startswith(prefix)):
            m = max(m, int(cid[1:]))
    return m


def _counter_max(data: dict) -> int:
    """Old counters keep one key per machine letter; the global number continues from the largest."""
    vals = [int(v) for v in data.values() if isinstance(v, int) or (isinstance(v, str) and v.isdigit())]
    return max(vals, default=0)


LOCK_OFFSET = 1 << 30   # Windows: lock a byte far past the data so readers of .counter.json are not blocked


@contextlib.contextmanager
def os_lock(fd: int, timeout: float, label: str):
    """Kernel lock on an open fd (msvcrt / fcntl). Released by the OS when the holder dies, so it never goes stale."""
    deadline = time.monotonic() + timeout
    while True:
        try:
            if os.name == "nt":
                import msvcrt
                os.lseek(fd, LOCK_OFFSET, 0)
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            break
        except OSError:
            if time.monotonic() > deadline:
                raise CardError(f"鎖不到 {label}（逾 {timeout:.0f} 秒）") from None
            time.sleep(0.05)
    try:
        yield
    finally:
        if os.name == "nt":
            import msvcrt
            os.lseek(fd, LOCK_OFFSET, 0)
            msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(fd, fcntl.LOCK_UN)


def _parse_counter(raw: bytes) -> dict:
    try:
        data = json.loads(raw.decode("utf-8-sig") or "{}")
    except ValueError as e:
        raise CardError(f".counter.json 格式錯：{e}") from e
    return data if isinstance(data, dict) else {}


def take_id(root: Path, prefix: str, apply: bool, timeout: float = 30.0) -> str:
    """Next id. With apply, read-increment-write runs under a kernel lock on .counter.json itself, written in place."""
    counter = cards_dir(root) / ".counter.json"
    if not apply:
        data = _parse_counter(counter.read_bytes()) if counter.is_file() else {}
        return f"{prefix}{max(_counter_max(data), existing_max(root)) + 1:04d}"
    counter.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(counter, os.O_RDWR | os.O_CREAT | getattr(os, "O_BINARY", 0), 0o644)
    try:
        with os_lock(fd, timeout, str(counter)):
            os.lseek(fd, 0, 0)
            chunks = []
            while True:
                b = os.read(fd, 65536)
                if not b:
                    break
                chunks.append(b)
            data = _parse_counter(b"".join(chunks))
            n = max(_counter_max(data), existing_max(root)) + 1
            data["seq"] = n
            out_b = (json.dumps(data, ensure_ascii=False) + "\n").encode("utf-8")
            os.lseek(fd, 0, 0)
            os.ftruncate(fd, 0)
            view = memoryview(out_b)
            while view:
                view = view[os.write(fd, view):]
            os.fsync(fd)
    finally:
        os.close(fd)
    return f"{prefix}{n:04d}"


# ---------------------------------------------------------------- render

def yaml_str(s: str) -> str:
    s = one_line(s)
    if re.search(r":\s|\s#|^[\[\]{}&*!|>'\"%@`,?-]", s) or s != s.strip():
        return '"' + s.replace('"', '\\"') + '"'
    return s


BUILTIN_TEMPLATE = """---
type: Card
id: <id>
title: <title>
kind: <kind>
status: todo
drive: <drive>
owner:
previous:
tier: <tier>
rules: [<rules>]
rules_ref: []
skills: []
created: <created>
---
## Goal

## Done when

## Scope
<!-- 可寫：worker 的可寫範圍寫成 1 行「- 可寫：`路徑` `路徑`」；沒有限定就不寫這行 -->

## State
- Now:
- Next:
- Waiting:
- Open:
- Running:
- Notes:
## Decisions

## Log
<now> 建卡
## Result
"""


def render_card(root: Path, *, cid: str, title: str, kind: str, drive: str, tier: str,
                rules: list[str]) -> str:
    tpl_path = cards_dir(root) / f"_template-{kind}.md"  # per-kind template first (lead Must)
    if not tpl_path.is_file():
        tpl_path = cards_dir(root) / "_template.md"
    tpl = tpl_path.read_text(encoding="utf-8") if tpl_path.is_file() else BUILTIN_TEMPLATE
    tpl = tpl.replace("\r\n", "\n")
    fm, body = split_front(tpl)
    if fm is None:
        fm, body = split_front(BUILTIN_TEMPLATE)
    vals = {"<id>": cid, "<title>": yaml_str(title), "<kind>": kind, "<drive>": drive,
            "<tier>": tier, "<rules>": ", ".join(rules), "<created>": now().strftime("%Y-%m-%d"),
            "<now>": stamp()}
    for k, v in vals.items():
        fm = fm.replace(k, v)
        body = body.replace(k, v)
    return "---\n" + fm + "\n---\n" + body


FILL_SECTIONS = {"goal": "Goal", "done": "Done when", "scope": "Scope"}


def read_fill_file(path: Path) -> dict:
    """Sections Goal / Done when / Scope / State from a Markdown file -> {"Goal": text, ..., "state": {item: text}}."""
    lines = path.read_text(encoding="utf-8-sig").replace("\r\n", "\n").split("\n")
    allowed = set(FILL_SECTIONS.values()) | {"State"}
    fill: dict = {}
    for name, i, end in section_spans(lines):
        if name not in allowed:
            raise CardError(f"{path}：只收 ## Goal、## Done when、## Scope、## State，不收 ## {name}")
        body = "\n".join(lines[i + 1:end]).strip("\n")
        if name == "State":
            for ln in body.split("\n"):
                m = re.match(r"^- (\w+):", ln)
                if m and m.group(1) not in STATE_ITEMS:
                    raise CardError(f"{path}：State 只有 {'、'.join(STATE_ITEMS)}，不收 {m.group(1)}")
            fill["state"] = parse_state(body)
        else:
            fill[name] = body
    return fill


def fill_card(text: str, fill: dict, dod: bool = True) -> str:
    """dod: keep the template's Done when lines (common Done when defaults) after the given Done when."""
    ct = CardText(text)
    i, end = ct._span("Done when")
    defaults = [ln for ln in ct.lines[i + 1:end] if ln.strip() and not ln.lstrip().startswith("<!--")]
    if not dod:
        ct.lines[i + 1:end] = [x for x in ct.lines[i + 1:end] if x not in defaults]
        defaults = []
    for name in FILL_SECTIONS.values():
        if fill.get(name):
            i, end = ct._span(name)
            extra = defaults if name == "Done when" else []
            ct.lines[i + 1:end] = fill[name].strip("\n").split("\n") + extra + [""]
    for item, value in (fill.get("state") or {}).items():
        if value:
            ct.set_state(item, "\n  ".join(x.strip() for x in str(value).strip().split("\n")))
    return ct.text()


def collect_fill(a) -> dict:
    fill = read_fill_file(Path(a.from_file).resolve()) if a.from_file else {}
    for opt, name in FILL_SECTIONS.items():
        if getattr(a, opt):
            fill[name] = getattr(a, opt)
    for item in STATE_ITEMS:
        v = getattr(a, item.lower())
        if v:
            fill.setdefault("state", {})[item] = v
    return fill


def short_name(s: str) -> str:
    return BAD_NAME_RE.sub("-", s.strip()).strip("-.")[:40]


SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


def card_slug(short: str | None, title: str) -> str:
    """Card file short name: ASCII kebab-case only (nm-02, nm-10). Raises CardError."""
    if short:
        if not SLUG_RE.match(short):
            raise CardError(f"--short 要是英文 kebab-case（a-z、0-9、-）：{short}")
        return short
    if not title.isascii():
        raise CardError("title 含非 ASCII 字；要補 --short <英文 kebab-case>")
    name = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:40].strip("-")
    if not SLUG_RE.match(name):
        raise CardError(f"由 title 算不出 kebab-case 短名；要補 --short：{title}")
    return name


# ---------------------------------------------------------------- commands

def cmd_new(a, root: Path) -> int:
    if a.tier:
        t = a.tier.split("/")
        if len(t) != 2 or t[0] not in TIERS or t[1] not in EFFORTS:
            raise CardError(f"--tier 應為 <等級>/<effort>：{a.tier}")
    rules = [r.strip() for r in (a.rules or "").split(",") if r.strip()]
    if a.kind == "project":
        if not a.project:
            raise CardError("project 卡要給 --project <專案夾>")
        proj = Path(a.project)
        if not proj.is_absolute():
            proj = root / proj
        if not proj.is_dir():
            raise CardError(f"專案夾不存在：{proj}")
        dest = proj / "card.md"
        if dest.exists():
            raise CardError(f"已有專案卡：{dest}")
    else:
        try:
            name = card_slug(a.name, a.title)
        except CardError as e:
            out("FAIL", f"{e}；未建卡、未取號")
            return 1
        if a.kind == "lead" and not name.startswith("lead"):
            if a.name:
                raise CardError(f"lead 卡的短名要以 lead 開頭：{name}")
            name = "lead-" + name
        dest = None
    if a.from_file:
        out("OK", f"讀檔 {Path(a.from_file).resolve()}")
    fill = collect_fill(a)
    prefix = role_prefix(root, card_role(a.kind, "" if a.kind == "project" else name))
    cid = take_id(root, prefix, a.apply)
    if dest is None:
        dest = cards_dir(root) / f"{cid}_{name}.md"
    text = render_card(root, cid=cid, title=a.title, kind=a.kind, drive=a.drive, tier=a.tier, rules=rules)
    if fill or a.no_dod:
        text = fill_card(text, fill, dod=not a.no_dod)
    if not a.apply:
        filled = "、".join(k for k in [*FILL_SECTIONS.values(), "State"] if fill.get(k if k != "State" else "state"))
        out("OK", f"乾跑：會建 {dest}（{cid}，{a.kind}{'；寫入 ' + filled if filled else ''}）；加 --apply 才建")
        return 0
    try:
        fd = os.open(dest, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.close(fd)
    except FileExistsError as e:
        raise CardError(f"檔已存在：{dest}") from e
    atomic_write(dest, text)
    out("OK", f"已建 {cid} {dest}")
    print(dest)
    probs = lint_card(dest)
    for pr in probs:
        out("WARN", f"{dest}：{pr}")
    return 1 if probs else 0


def cmd_lint(a, root: Path) -> int:
    # card IDs too, like show and accept (a bare id used to be unreadable)
    paths = [find_card(root, p) for p in a.paths] if a.paths else all_cards(root)
    bad = warned = 0
    limits = state_field_limits(root)
    every = load_setting(root, CLEANUP_EVERY_KEY, CLEANUP_EVERY_DEFAULT)
    every = every if isinstance(every, int) else CLEANUP_EVERY_DEFAULT
    for p in paths:
        probs = lint_card(p)
        if probs:
            bad += 1
            for pr in probs:
                out("FAIL", f"{p}：{pr}")
        warns = state_field_warnings(p, limits) + trim_warnings(p, every)
        warned += bool(warns)
        for w in warns:
            out("WARN", f"{p}：{w}")
    level = "OK" if not bad else "WARN"
    out(level, f"查 {len(paths)} 張，{bad} 張不合格" + (f"，{warned} 張有 WARN" if warned else ""))
    return 1 if bad else 0


BRIEF_RESULT_PREFIXES = ("證據：", "沒做或做不到：", "待使用者定：", "Evidence:", "Not done:", "User to decide:")
REVIEW_MARKS = ("審查：", "Review:")
BRIEF_ISSUE_RE = re.compile(r"^\d+\.\s")
# after a Pass review a lead re-read the diff and the review file several times
BRIEF_PASS_RE = re.compile(r"(?:Review:|審查：)\s*(?:Pass|通過)\b")
BRIEF_PASS_HINT = "→ 審查 Pass、無待修：照 Evidence 的驗證指令 && accept 1 次；不讀 diff、不讀審查全文"


def brief_lines(c: dict, review: Path | None) -> list[str]:
    """Now, Result first line + evidence lines (ex-18), and the review verdict + numbered issues."""
    res = [f"Now: {c['state'].get('Now', '')}", "## Result"]
    rl = [ln for ln in c["sections"].get("Result", "").split("\n") if ln.strip()]
    res += [rl[0]] + [ln for ln in rl[1:] if ln.startswith(BRIEF_RESULT_PREFIXES)] if rl else ["（空）"]
    if review and review.is_file():
        _, body = split_front(review.read_text(encoding="utf-8"))
        res.append(f"## reviews/{review.name}")
        got = [ln for ln in body.split("\n") if any(k in ln for k in REVIEW_MARKS) or BRIEF_ISSUE_RE.match(ln)]
        res += got
        if any(BRIEF_PASS_RE.search(ln) for ln in got) and not any(BRIEF_ISSUE_RE.match(ln) for ln in got):
            res.append(BRIEF_PASS_HINT)
    return res


def cmd_show(a, root: Path) -> int:
    p = find_card(root, a.id)
    fm, body = split_front(p.read_text(encoding="utf-8"))
    c = read_card(p)
    if a.json:
        print(json.dumps(card_json(c), ensure_ascii=False))
        return 0
    print(f"# {p}")
    if a.brief:
        cid = c["head"].get("id") or a.id
        for ln in brief_lines(c, cards_dir(root) / "reviews" / f"{cid}.md"):
            print(ln)
        return 0
    print("---\n" + (fm or "") + "\n---")
    print("## State")
    print(c["sections"].get("State", ""))
    return 0


def card_depends(head: dict) -> list[str]:
    """Front-matter `depends: [L####, …]` (optional); "" or absent -> []."""
    v = head.get("depends", [])
    return [str(x) for x in v] if isinstance(v, list) else []


def card_json(c: dict) -> dict:
    """read_card() result as JSON-ready data (path as str)."""
    return {"path": str(c["path"]), "head": c["head"], "state": c["state"], "sections": c["sections"]}


def cmd_list(a, root: Path) -> int:
    heads = []
    for p in all_cards(root):
        try:
            heads.append((p, read_card(p)["head"]))
        except (OSError, UnicodeDecodeError):
            continue
    status_of = {str(h.get("id")): h.get("status") for _, h in heads}
    rows = []
    for p, h in heads:
        if a.status and h.get("status") != a.status:
            continue
        if a.owner is not None and h.get("owner", "") != a.owner:
            continue
        if a.kind and h.get("kind") != a.kind:
            continue
        deps = card_depends(h)
        # ready: todo, and every depends card exists and is done (unknown id = not ready)
        if a.ready and (h.get("status") != "todo" or any(status_of.get(d) != "done" for d in deps)):
            continue
        rows.append({"id": h.get("id", ""), "kind": h.get("kind", ""), "status": h.get("status", ""),
                     "owner": h.get("owner", ""), "title": h.get("title", ""), "depends": deps, "path": str(p)})
    if a.json:
        print(json.dumps(rows, ensure_ascii=False))
        return 0
    for r in rows:
        print(f"{r['id'] or '?'}｜{r['kind'] or '?'}｜{r['status'] or '?'}｜{r['owner'] or '-'}｜{r['title']}｜{r['path']}")
    out("OK", f"{len(rows)} 張")
    return 0


def cmd_search(a, root: Path) -> int:
    """Case-insensitive substring over whole card text (head, State, Decisions, Log, Result)."""
    word = a.text.casefold()
    hits = []
    for p in all_cards(root):
        try:
            text = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        lines = [(n, ln.strip()) for n, ln in enumerate(text.replace("\r\n", "\n").split("\n"), 1)
                 if word in ln.casefold()]
        if lines:
            h = parse_head(split_front(text)[0] or "")
            hits.append({"id": h.get("id", ""), "status": h.get("status", ""), "title": h.get("title", ""),
                         "path": str(p), "lines": [{"line": n, "text": t} for n, t in lines]})
    if a.json:
        print(json.dumps(hits, ensure_ascii=False))
        return 0
    for hit in hits:
        print(f"{hit['id'] or '?'}｜{hit['status'] or '?'}｜{hit['title']}｜{hit['path']}")
        for ln in hit["lines"][:a.max_lines]:
            print(f"  {ln['line']}: {ln['text'][:SEARCH_LINE_CHARS]}")
        if len(hit["lines"]) > a.max_lines:
            print(f"  （另 {len(hit['lines']) - a.max_lines} 行）")
    out("OK", f"{len(hits)} 張含「{a.text}」")
    return 0


SEARCH_LINE_CHARS = 120


# only the return action line counts: 退回：…／退回（換人）：…／退回 L####：…, optionally after 1 actor word ("lead 退回：");
# 「收件：退回後補齊」「退回項補完」「不退回」「退回未附審查（」 are not returns (L#### D6 b)
RETURN_RE = re.compile(r"^(?:\S+ )?退回(?:[：:（(]|\s+[A-Z]\d{4})|^(?:(?!not\b)\S+ )?rejected\b", re.I)
REVIEWED_RE = re.compile(r"審完|收件|退回|\b(?:reviewed|accepted|rejected)\b", re.I)


# exception Log lines written by set / do / accept / reject (wording; counted per card)
EXCEPTION_RE = re.compile(r"^(強制轉換) (\S+→\S+（[a-z]+）)：|^(不審收件)（|^(退回未附審查)（")


def exception_counts(texts: list[str], counts: dict) -> None:
    for t in texts:
        body = TS_RE.sub("", t, count=1).strip()
        m = EXCEPTION_RE.match(body)
        if m:
            key = f"強制轉換 {m.group(2)}" if m.group(1) else (m.group(3) or m.group(4))
            counts[key] = counts.get(key, 0) + 1


def cmd_stats(a, root: Path) -> int:
    """AA10 return rate: task cards whose Log (and history file) has a return line, over cards that were reviewed;
    plus counts of forced moves, unreviewed accepts and returns without a review file."""
    reviewed, returned, events = 0, [], 0
    exc: dict = {}
    for p in all_cards(root):
        try:
            c = read_card(p)
        except (OSError, UnicodeDecodeError):
            continue
        h = c["head"]
        if h.get("kind") == "lead" or (a.since and str(h.get("created", "")) < a.since):
            continue
        texts = [t for _, t in log_lines(c)]
        hist = cards_dir(root) / "history" / ("_" + p.name)
        if hist.is_file():
            texts += [TS_RE.sub("", ln, count=1).strip() for ln in hist.read_text(encoding="utf-8", errors="replace").split("\n")
                      if TS_RE.match(ln)]
        exception_counts([t for _, t in log_lines(c)], exc)
        n_ret = sum(1 for t in texts if RETURN_RE.search(t))
        rv = (cards_dir(root) / "reviews" / f"{h.get('id', '')}.md").is_file() or any(REVIEWED_RE.search(t) for t in texts)
        if not rv:
            continue
        reviewed += 1
        if n_ret:
            returned.append((h.get("id", "?"), n_ret))
            events += n_ret
    for cid, n in returned:
        print(f"{cid}｜退回 {n} 次")
    rate = f"{len(returned) * 100 / reviewed:.0f}%" if reviewed else "—"
    out("OK", f"審過 {reviewed} 張，退回過 {len(returned)} 張（退回率 {rate}），退回 {events} 次；不含 lead 卡")
    for k in sorted(exc):
        print(f"{k}｜{exc[k]} 次")
    n = lambda pre: sum(v for k, v in exc.items() if k.startswith(pre))  # noqa: E731
    out("OK", f"例外：強制轉換 {n('強制轉換')} 次，不審收件 {n('不審收件')} 次，退回未附審查 {n('退回未附審查')} 次；不含 lead 卡")
    return 0


def cmd_set(a, root: Path) -> int:
    p = find_card(root, a.id)
    changes = {}
    for k, allowed in (("status", STATUSES), ("drive", DRIVES)):
        v = getattr(a, k)
        if v is not None:
            if v not in allowed:
                raise CardError(f"--{k} 只能是 {'|'.join(allowed)}")
            changes[k] = v
    for k in ("owner", "previous"):
        v = getattr(a, k)
        if v is not None:
            if re.search(r"\s", v):
                raise CardError(f"--{k} 不可含空白")
            if k == "owner" and (why := owner_change_problem(v)):
                raise CardError(why)
            changes[k] = v
    if not changes:
        raise CardError("沒有要改的欄位")
    forced = old = ""
    if "status" in changes:
        h = read_card(p)["head"]
        old = h.get("status", "")
    cancel = cancel_line(a, old, changes.get("status"), h if "status" in changes else None)
    if "status" in changes:
        hard = done_problem(h.get("kind", ""), changes["status"])
        if hard:
            out("FAIL", hard)
            out("FAIL", "未動檔")
            return 1
        why = move_problem(h.get("kind", ""), old, changes["status"], "set")
        if why and not force_reason(a):
            out("FAIL", f"{why}；{FORCE_HINT}")
            out("FAIL", "未動檔")
            return 1
        if why:
            forced = force_line(old, changes["status"], "set", force_reason(a))
    vlog = ""
    if changes.get("status") == "done" and old != "done":
        vprobs, vlog = verify_gate(root, p, getattr(a, "skip_verify", None), a.apply)
        if vprobs:
            for x in vprobs:
                out("FAIL", x)
            out("FAIL", verify_refused_note(vprobs, a.apply))
            return 1

    def fn(ct: CardText):
        for k, v in changes.items():
            ct.set_head(k, v)
        for x in (forced, cancel, vlog):
            if x:
                ct.append("Log", f"{stamp()} {x}")
    if changes.get("status") == "review" and old != "review":
        # same evidence check as do and accept, before the move
        ct = CardText(p.read_bytes().decode("utf-8"))
        fn(ct)
        probs = _card_do().review_evidence_problems(root, p, ct.text())
        if probs:
            for x in probs:
                out("FAIL", x)
            out("FAIL", "未動檔")
            return 1
    edit_card(p, fn, a.apply)
    for x in (forced, cancel, vlog):
        if x:
            out("WARN", f"{'已' if a.apply else '乾跑：會'}在 Log 記 {x}")
    desc = "，".join(f"{k}={v or '（空）'}" for k, v in changes.items())
    out("OK", f"{'已改' if a.apply else '乾跑：會改'} {p.name}：{desc}")
    if a.apply and changes.get("status") == "review":
        review_check(root, p)
    if changes.get("status") == "blocked":
        _card_do("card_check").trigger(root, p, a.apply)
    return 0


def cmd_log(a, root: Path) -> int:
    p = find_card(root, a.id)
    line = f"{stamp()} {one_line(a.text)}"
    edit_card(p, lambda ct: ct.append("Log", line), a.apply)
    out("OK", f"{'已加' if a.apply else '乾跑：會加'} {p.name} Log：{line}")
    return 0


def cmd_state(a, root: Path) -> int:
    p = find_card(root, a.id)
    vals = {i: getattr(a, i.lower()) for i in STATE_ITEMS if getattr(a, i.lower()) is not None}
    if a.field is not None:
        item = {i.lower(): i for i in STATE_ITEMS}.get(a.field.lower())
        if item is None:
            out("FAIL", f"State 沒有 {a.field} 欄；只有 {'、'.join(STATE_ITEMS)}（未動檔）")
            return 1
        if (a.text is None) == (a.from_file is None):
            raise CardError("--field 要配 --text 或 --from 其中 1 個")
        if a.from_file is not None:
            src = Path(a.from_file)
            if not src.is_absolute():
                src = src.resolve()
                out("OK", f"--from 轉成絕對路徑：{src}")
            try:
                text = src.read_text(encoding="utf-8").lstrip("﻿")
            except OSError as e:
                raise CardError(f"讀不到 --from {src}：{e}") from e
        else:
            text = a.text
        vals[item] = text
    elif a.text is not None or a.from_file is not None:
        raise CardError("--text、--from 要配 --field")
    if not vals:
        raise CardError("沒有要改的 State 項")
    probs = waiting_problems(one_line(vals["Waiting"])) if "Waiting" in vals else []
    if probs:
        for x in probs:
            out("FAIL", f"{x}；until 寫 YYYY-MM-DDTHH:MM 或 YYYY-MM-DD HH:MM（未動檔）")
        return 1
    over = state_over(vals, state_field_limits(root))
    if over:
        for x in over:
            out("FAIL", x)
        out("FAIL", "未動檔")
        return 1

    def fn(ct: CardText):
        for k, v in vals.items():
            ct.set_state(k, one_line(v))
    new = edit_card(p, fn, a.apply)
    _, body = split_front(new)
    lines = body.split("\n")
    n_lines = 0
    for name, i, end in section_spans(lines):
        if name == "State":
            n_lines = len([ln for ln in lines[i + 1:end] if ln.strip()])
    level = "WARN" if n_lines > STATE_MAX_LINES else "OK"
    out(level, f"{'已改' if a.apply else '乾跑：會改'} {p.name} State：{'、'.join(vals)}（State {n_lines} 行）")
    return 1 if level == "WARN" else 0


def _check_stamp(v: str | None, opt: str) -> None:
    if v is not None:
        try:
            datetime.strptime(v, "%Y-%m-%d %H:%M")
        except ValueError as e:
            raise CardError(f"{opt} 應為 YYYY-MM-DD HH:mm：{v}") from e


def cmd_trim(a, root: Path) -> int:
    _check_stamp(a.log_before, "--log-before")
    _check_stamp(a.decisions_before, "--decisions-before")
    if not (a.log_before or a.decisions_before):
        raise CardError("要給 --log-before 或 --decisions-before")
    p = find_card(root, a.id)
    hist = Path(a.history) if a.history else history_path(root, p)
    if not hist.is_absolute():
        hist = hist.resolve()
        out("OK", f"--history 轉成絕對路徑：{hist}")
    keep_res = [re.compile(x) for x in (a.keep or [])]
    if a.keep_from:
        src = Path(a.keep_from).resolve()
        out("OK", f"讀保留規則 {src}")
        try:
            keep_res += [re.compile(x) for x in src.read_text(encoding="utf-8-sig").splitlines() if x.strip()]
        except (OSError, re.error) as e:
            raise CardError(f"--keep-from 讀不到或規則錯：{e}") from e
    consent = consent_keep_res(root, p)
    if consent:
        out("OK", f"{DENYLIST_REL} 的 consent 引用本卡 {len(consent)} 句：含這些句的行不搬")
    keep_res += consent
    at = now()
    cutoffs = {"Decisions": a.decisions_before, "Log": a.log_before}
    report: dict = {}

    with file_lock(p):
        raw = p.read_bytes().decode("utf-8")
        ct = CardText(raw)
        cid = str(read_card(p)["head"].get("id", p.stem.split("_")[0]))
        moved: dict[str, list[str]] = {}
        before_n = {}
        for sec, cut in cutoffs.items():
            i, end = ct._span(sec)
            body = ct.lines[i + 1:end]
            before_n[sec] = len([x for x in body if x.strip()])
            if not cut:
                continue
            kept, mv, ruled = split_section(root, body, cut, sec == "Decisions", keep_res, at)
            ct.lines[i + 1:end] = kept
            moved[sec] = mv
            report[sec] = (cut, len([x for x in kept if x.strip()]), len([x for x in mv if x.strip()]), ruled)
        n_moved = sum(r[2] for r in report.values())
        if n_moved:
            parts = "、".join(f"{s} {r[2]} 行（{r[0]} 之前）" for s, r in report.items())
            ct.append("Log", f"{stamp(at)} {TRIM_MARK}：{parts}原樣搬到 `{rel_win(root, hist)}`")
        for sec, (cut, k, m, ruled) in report.items():
            assert k + m == before_n[sec], (sec, k, m, before_n[sec])
            out("OK", f"{sec}：原 {before_n[sec]} 行，留 {k}，搬 {m}（{cut} 之前；規則保留 {len(ruled)}）")
            for ln in ruled:
                out("OK", f"  保留：{ln[:60]}")
        if not n_moved:
            out("SKIP", "沒有要搬的行（未動檔）")
            return 0
        if a.apply:
            append_history(hist, cid, rel_win(root, p), moved, True)
            new = ct.text()
            disk = new.replace("\n", "\r\n") if "\r\n" in raw else new
            atomic_write(p, ("﻿" if raw.startswith("﻿") else "") + disk)
            out("OK", f"已搬 {n_moved} 行到 {hist}；卡 Log 加 1 行指過去")
        else:
            out("OK", f"乾跑：會搬 {n_moved} 行到 {hist}；加 --apply 才動檔")
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = UsageParser(prog="card.py", description="卡的工具")
    ap.add_argument("--root", type=Path, default=None, help="根目錄（預設從本檔往上找）")
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("new", help="取號建卡")
    s.add_argument("--kind", required=True, choices=KINDS)
    s.add_argument("--title", required=True)
    s.add_argument("--project")
    s.add_argument("--short", "--name", dest="name", help="卡檔短名，英文 kebab-case；title 含非 ASCII 字時必給")
    s.add_argument("--rules", default="")
    s.add_argument("--tier", default="strong/medium")
    s.add_argument("--drive", default="auto", choices=DRIVES)
    s.add_argument("--from", dest="from_file", help="Markdown 檔：## Goal、## Done when、## Scope、## State 段寫進新卡")
    s.add_argument("--goal")
    s.add_argument("--done", help="Done when 段；樣板 Done when 的共通預設行接在後面")
    s.add_argument("--no-dod", action="store_true", help="不附樣板 Done when 的共通預設行")
    s.add_argument("--scope")
    for i in STATE_ITEMS:
        s.add_argument(f"--{i.lower()}", help=f"State 的 {i}")
    s.add_argument("--apply", action="store_true")

    s = sub.add_parser("lint", help="查格式")
    s.add_argument("paths", nargs="*")

    s = sub.add_parser("show", help="印檔頭與 State")
    s.add_argument("id")
    s.add_argument("--brief", action="store_true",
                   help="只印 Now、Result 首行與證據等行、審查檔的結論行與編號問題行")
    s.add_argument("--json", action="store_true", help="印 JSON：path、head、state、sections")

    s = sub.add_parser("list", help="列卡")
    s.add_argument("--status", choices=STATUSES)
    s.add_argument("--owner")
    s.add_argument("--kind", choices=KINDS)
    s.add_argument("--ready", action="store_true", help="只列 todo 且 depends 的卡都 done 的卡")
    s.add_argument("--json", action="store_true", help="印 JSON 陣列")

    s = sub.add_parser("search", help="全文找卡（檔頭、State、Decisions、Log、Result；不分大小寫）")
    s.add_argument("text")
    s.add_argument("--max-lines", type=int, default=3, help="每張卡印幾行命中（預設 3）")
    s.add_argument("--json", action="store_true", help="印 JSON 陣列（含全部命中行）")

    s = sub.add_parser("stats", help="退回率：審過的任務卡中 Log 有退回的比例；強制轉換、不審收件、退回未附審查次數（唯讀）")
    s.add_argument("--since", help="只算 created 在此日（YYYY-MM-DD）以後的卡")

    s = sub.add_parser("set", help="改檔頭")
    s.add_argument("id")
    s.add_argument("--status")
    s.add_argument("--owner")
    s.add_argument("--previous")
    s.add_argument("--drive")
    s.add_argument("--force", help="不合 wf-02 轉換表時的例外理由；寫進卡 Log")
    s.add_argument("--reason", help=CANCEL_HELP)
    s.add_argument("--skip-verify", help=SKIP_VERIFY_HELP)
    s.add_argument("--apply", action="store_true")

    s = sub.add_parser("log", help="Log 加 1 行")
    s.add_argument("id")
    s.add_argument("text")
    s.add_argument("--apply", action="store_true")

    s = sub.add_parser("state", help="改 State 的項（其餘欄與段不動）")
    s.add_argument("id")
    for i in STATE_ITEMS:
        s.add_argument(f"--{i.lower()}")
    s.add_argument("--field", help=f"要換的 1 欄：{'|'.join(STATE_ITEMS)}（不分大小寫）；配 --text 或 --from")
    # --value is the same as --text (leads resent after 'unrecognized arguments: --value')
    s.add_argument("--text", "--value", dest="text", help="配 --field：新內容（--value 同義）")
    s.add_argument("--from", dest="from_file", help="配 --field：從 UTF-8 檔讀新內容（不經 shell，\\ $ ` 照原樣）")
    s.add_argument("--apply", action="store_true")

    s = sub.add_parser("trim", help="Decisions、Log 的舊行原樣搬到歷史檔，卡內留 1 行指過去")
    s.add_argument("id")
    s.add_argument("--log-before", help="Log 中早於此時刻（YYYY-MM-DD HH:mm）的行搬走")
    s.add_argument("--decisions-before", help="Decisions 中早於此時刻的行搬走；未到期的使用者授權、排程同意一律留")
    s.add_argument("--keep", action="append", help="符合此 regex 的行留在卡（可重複）")
    s.add_argument("--keep-from", help="UTF-8 檔，每行 1 個 regex，符合的行留在卡")
    s.add_argument("--history", help="歷史檔（預設 20_shared/20_work/cards/history/_<卡檔名>）")
    s.add_argument("--apply", action="store_true")

    _card_do().add_parser(sub)
    _card_do("card_flow").add_parser(sub)
    _card_do("card_must").add_parser(sub)
    _card_do("card_check").add_parser(sub)
    _card_do("card_board").add_parser(sub)
    return ap


def _card_do(mod: str = "card_do"):
    """Load card_do.py / card_flow.py (same folder) sharing this module, so CardError and helpers are one class / one copy."""
    sys.modules.setdefault("card", sys.modules[__name__])
    here = str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    return importlib.import_module(mod)


def main(argv: list[str] | None = None) -> int:
    a = build_parser().parse_args(argv)
    try:
        root = a.root.resolve() if a.root else find_root()
        return {"new": cmd_new, "lint": cmd_lint, "show": cmd_show, "list": cmd_list, "search": cmd_search,
                "stats": cmd_stats, "set": cmd_set, "log": cmd_log, "state": cmd_state, "trim": cmd_trim,
                "do": _card_do().cmd_do, "review-header": _card_do().cmd_review_header,
                "dispatch": _card_do("card_flow").cmd_dispatch, "accept": _card_do("card_flow").cmd_accept,
                "reject": _card_do("card_flow").cmd_reject,
                "send-review": _card_do("card_flow").cmd_send_review, "scope": _card_do("card_flow").cmd_scope, "must": _card_do("card_must").cmd_must,
                "checks": _card_do("card_check").cmd_checks, "board": _card_do("card_board").cmd_board}[a.cmd](a, root)
    except CardError as e:
        out("FAIL", str(e))
        usage_hint(USAGE_EXAMPLES, a.cmd)
        return 1  # CardError is raised only by pre-checks; midway failures return 2 directly


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
