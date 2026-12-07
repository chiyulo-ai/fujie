"""Purpose: card_do: `card.py do` - card edits (State items, status/owner, Decisions/Log) + git add + commit in one call; `card.py review-header` - add the missing front matter to review files.
Usage: python card.py do <id> [--now ..] [--status review] [--log ..] [--result ..|--result-from FILE] [--add PATH]... [--add-card CARD]... [--commit "<type>:<scope>-<what>"] [--apply] | python card.py review-header <id>...|--all [--by NAME] [--apply]
Exit codes: 0 OK | 1 pre-check failed, nothing written | 2 card / git failure (card may already be written; the FAIL line says so)
"""
from __future__ import annotations

import contextlib
import json
import re
import subprocess
import tempfile
import time
from pathlib import Path

import card as C

CHECK_CFG_REL = Path("20_shared") / "30_tools" / "cli" / "check" / "config.json"
COMMIT_MSG_DEFAULT = r"^[a-z]+:[^\s-][^\s]*?-\S"  # fallback; check/config.json commit_msg_pattern wins
REVIEW_DIR_REL = C.CARD_ROOT_REL / "reviews"
PAUSE_FLAG_REL = Path("20_shared") / "20_work" / "usage" / "pause.flag"  # hooks common.py paths().pause
FRONT_RE = re.compile(r"^﻿?---\r?\n")
GIT_LOCK_RETRY = 3
GIT_TIMEOUT_S = 90
STASH_WAIT_HINT_S = 30  # printed only; pre-commit runs of check.py take seconds to tens of seconds
# pre-commit status line: "<name>......(no files to check)Skipped" / "...Passed" / "...Failed"
PC_STATUS_RE = re.compile(r"^(?P<name>.+?)\.{3,}(?:\([^)]*\))?(?P<st>Passed|Failed|Skipped)$")
PC_MSG_LINES = 5  # message lines kept per failed hook
# repo path in check output: "20_shared/x/y.md：..."; top folders are the numbered root dirs
HOOK_PATH_RE = re.compile(r"(?<![\w/.-])(\d\d_[\w.-]+/[^\s：:，,（）()]+)")
REVIEW_LOG = "交 review"  # Log line do writes on a move to review (a2-F18)
MAX_DIRTY_HINT = 10  # changed files under cards/ listed as --add hints when do --commit has nothing to commit
# do --add-card of 64 files printed every path; above this only the count is printed
MAX_LIST_FILES = 10


def listed(xs) -> str:
    """'：a、b' for up to MAX_LIST_FILES names, else a note that the names are left out."""
    xs = list(xs)
    return f"（超過 {MAX_LIST_FILES} 檔不列名）" if len(xs) > MAX_LIST_FILES else "：" + "、".join(xs)
# check id or git message -> what to fix; printed after the FAIL lines of a rejected commit
FIX_HINTS = [
    ("card-schema", "卡格式或 State 字數：跑 card.py lint <卡路徑> 看哪一項"),
    ("no-model-names", "改寫成等級 frontier｜strong｜standard｜light，不寫型號"),
    ("md-frontmatter", "補檔頭 type、title、status（審查結果檔：card.py review-header <卡號> --apply，或經 do --add 自動補）"),
    ("dl-commit-msg", "首行改成 <類型>:<範圍>-<改了什麼>，例 docs:cards-L0001 收件"),
    ("gitleaks", "暫存區疑似機密：拿掉該值，報使用者換金鑰"),
    ("text-encoding", "改成 UTF-8 無 BOM"),
    ("nothing to commit", "沒有變更：檔沒改，或路徑寫錯"),
    ("did not match any file", "路徑不在 git 裡：檢查 --add 的路徑"),
]


def add_parser(sub) -> None:
    s = sub.add_parser("do", help="1 次做完：改 State 多欄、status/owner、加 Decisions/Log、git add 指定檔、commit")
    s.add_argument("id")
    for i in C.STATE_ITEMS:
        s.add_argument(f"--{i.lower()}")
    s.add_argument("--status")
    s.add_argument("--force", help="--status 不合 wf-02 轉換表時的例外理由；寫進卡 Log")
    s.add_argument("--reason", help=C.CANCEL_HELP)
    s.add_argument("--skip-verify", help=C.SKIP_VERIFY_HELP)
    s.add_argument("--owner")
    s.add_argument("--log", help="Log 加 1 行（自動加時刻）")
    s.add_argument("--decision", action="append", help="Decisions 加 1 行（自動加時刻；可重複，每個 1 行）")
    s.add_argument("--result", help="Result 段整段換成這段；首行開頭的 HH:mm 由工具填當下時刻")
    s.add_argument("--result-from", help="同 --result，從 UTF-8 檔讀（多行、含 \\ $ 的內容用這個）")
    s.add_argument("--add", action="extend", nargs="+", help="一起提交的檔（1 個 --add 可接多個，也可重複）；卡有改就自動帶卡；指到別張卡 FAIL，目錄展開到的別張卡略過")
    s.add_argument("--add-card", action="extend", nargs="+",
                   help="一起提交的別張卡（--add 指到別張卡會 FAIL，a2-F18：會連帶提交別人未提交的改動）")
    s.add_argument("--commit", help="提交訊息首行；先檢查格式")
    s.add_argument("--body", action="append", help="提交訊息的後續段落（可重複）")
    s.add_argument("--by", help="審查結果檔自動補檔頭時寫進 reviewer 欄")
    s.add_argument("--apply", action="store_true")

    s = sub.add_parser("review-header", help="審查結果檔沒有檔頭就補上（已有的不動）")
    s.add_argument("id", nargs="*", help="卡號，例 L####；對應 cards/reviews/<卡號>.md")
    s.add_argument("--all", action="store_true", help="cards/reviews/ 下全部 .md")
    s.add_argument("--by", help="寫進 reviewer 欄")
    s.add_argument("--apply", action="store_true")


def commit_pattern(root: Path) -> str:
    with contextlib.suppress(OSError, ValueError, AttributeError):
        v = json.loads((root / CHECK_CFG_REL).read_text(encoding="utf-8")).get("commit_msg_pattern")
        if isinstance(v, str) and v:
            return v
    return COMMIT_MSG_DEFAULT


def suggest_commit(first: str, pattern: str) -> str | None:
    """Most misses put a space where the dash goes (L####: `docs:roles 交 patch`); offer that fix if it then matches."""
    m = re.match(r"^([a-z]+):(\S+?)\s+(\S.*)$", first)
    if m:
        s = f"{m.group(1)}:{m.group(2)}-{m.group(3)}"
        if re.match(pattern, s):
            return s
    return None


def commit_problems(root: Path, msg: str) -> list[str]:
    first = msg.strip().splitlines()[0] if msg.strip() else ""
    pat = commit_pattern(root)
    if re.match(pat, first):
        return []
    s = suggest_commit(first, pat)
    return [f"提交訊息首行不合 <類型>:<範圍>-<改了什麼>：{msg[:60]}"
            + (f"；建議：{s[:60]}" if s else "")]


def review_header(name: str, by: str | None) -> str:
    cid = Path(name).stem
    lines = ["---", "type: Review", f"title: 卡 {cid} 審查結果", "status: active", f"card: {cid}"]
    if by:
        lines.append(f"reviewer: {by}")
    lines += [f"created: {C.now():%Y-%m-%d}", "---", ""]
    return "\n".join(lines)


def has_header(q: Path) -> bool:
    return bool(FRONT_RE.match(q.read_text(encoding="utf-8")))


def add_review_header(q: Path, by: str | None) -> None:
    body = q.read_bytes().decode("utf-8").lstrip("﻿").replace("\r\n", "\n")
    C.atomic_write(q, review_header(q.name, by) + body)


def cmd_review_header(a, root: Path) -> int:
    rdir = root / REVIEW_DIR_REL
    if not a.id and not a.all:
        raise C.CardError("給卡號或 --all")
    if a.all:
        files = sorted(rdir.glob("*.md")) if rdir.is_dir() else []
    else:
        files = []
        for cid in a.id:
            if not re.fullmatch(r"[A-Za-z]+\d+", cid):
                C.out("FAIL", f"卡號格式不對：{cid}；未動檔")
                return 1
            files.append(rdir / f"{cid}.md")
        miss = [q for q in files if not q.is_file()]
        if miss:
            for q in miss:
                C.out("FAIL", f"找不到審查結果檔 {C.rel_win(root, q)}")
            C.out("FAIL", "未動檔")
            return 1
    todo = [q for q in files if not has_header(q)]
    if not todo:
        C.out("OK", f"{len(files)} 份都有檔頭，沒有要補的")
        return 0
    for q in todo:
        if a.apply:
            add_review_header(q, a.by)
            C.out("OK", f"已補檔頭 {C.rel_win(root, q)}")
        else:
            C.out("OK", f"乾跑：會補檔頭 {C.rel_win(root, q)}；加 --apply 才做")
    return 0


STATE_LONG_RE = re.compile(r"State 的 (\w+) \d+ 字，超過上限")  # C.state_field_warnings line
EVIDENCE_EXAMPLE = "證據：<commit hash>；python -m pytest -q -p no:cacheprovider <tests 夾> → N passed；`<產物完整路徑>`"


def review_evidence_problems(root: Path, p: Path, text: str) -> list[str]:
    """ the accept evidence check on the card as it will be after this do; L#### went to review,
    then failed at accept. Adds the Result line to fix (Evidence line, else the first line) and an example."""
    flow = C._card_do("card_flow")
    probs = flow.evidence_problems(root, p, text)
    if not probs:
        return []
    try:
        ev_re = re.compile(flow.load_check(root).load_config()["report_evidence"]["evidence_line"])
    except Exception:  # noqa: BLE001  only the hint line degrades; the refusal above stands
        ev_re = re.compile(r"^(?:證據|Evidence)[：:]")
    _, body = C.split_front(text)
    lines = body.split("\n")
    res = []
    for name, i, end in C.section_spans(lines):
        if name == "Result":
            res = [ln.strip() for ln in lines[i + 1:end] if ln.strip()]
    ev = next((ln for ln in res if ev_re.match(ln)), res[0] if res else "（Result 是空的）")
    return probs + [f"不合的行：{ev}", f"正確寫法例：{EVIDENCE_EXAMPLE}"]


def lint_text(path: Path, text: str, limits: dict) -> list[str]:
    """lint_card + State field limits on unsaved text (temp copy with the same file name)."""
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d) / path.name
        tmp.write_text(text, encoding="utf-8", newline="\n")
        return C.lint_card(tmp) + C.state_field_warnings(tmp, limits)


def git(root: Path, *args: str) -> tuple[int, str]:
    """stdin closed: a git / hook prompt gets EOF instead of waiting. Timeout stays under the 120 s tool limit (L####)."""
    try:
        r = subprocess.run(["git", *args], cwd=root, capture_output=True, stdin=subprocess.DEVNULL,
                           timeout=GIT_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        return 124, f"error: git {args[0] if args else ''} 逾 {GIT_TIMEOUT_S} 秒未結束，已中止"
    return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")


def is_fail_summary(s: str) -> bool:
    return bool(re.match(r"^\[[\w-]+\] FAIL", s)) and "共 " in s


def failed_hooks(text: str) -> list[tuple[str, list[str]]]:
    """pre-commit 'Failed' blocks -> [(hook id, first message lines)]."""
    res: list[list] = []
    cur: list | None = None
    for ln in text.splitlines():
        s = ln.strip()
        m = PC_STATUS_RE.match(s)
        if m:
            cur = [m["name"].strip(), []] if m["st"] == "Failed" else None
            if cur:
                res.append(cur)
            continue
        if cur is None or not s or is_fail_summary(s):
            continue
        if s.startswith("- hook id:"):
            cur[0] = s.split(":", 1)[1].strip()
        elif not s.startswith(("- exit code:", "- files were modified")):
            cur[1].append(s[:300])
    return [(h, msgs[:PC_MSG_LINES]) for h, msgs in res]


def foreign_paths(text: str, paths: list[str]) -> list[str]:
    """Repo paths named in the hook output that this commit does not carry (another session's staged file, L####)."""
    found = dict.fromkeys(m.rstrip("/.") for m in HOOK_PATH_RE.findall(text))
    return [f for f in found if f and not any(covered(p, [f]) for p in paths)]


def explain_git_failure(text: str, paths: list[str] | None = None) -> list[str]:
    """Failed pre-commit hooks with their first lines, other FAIL / git lines, then fix hints.
    Hints match only non-status lines: pre-commit prints every hook name, passing ones included (L####).
    With paths: a blocked file outside this commit gets a hint not to fix it here (L####)."""
    res = []
    for hid, msgs in failed_hooks(text):
        res += [f"提交前檢查不過：{hid}", *msgs]
    for ln in text.splitlines():
        s = ln.strip()
        if (re.match(r"^\[[\w-]+\] FAIL", s) and not is_fail_summary(s)) or s.startswith(("fatal:", "error:")) \
                or "nothing to commit" in s:
            res.append(s[:300])
    res = list(dict.fromkeys(res))
    relevant = "\n".join(ln for ln in text.splitlines() if not PC_STATUS_RE.match(ln.strip()))
    res += [f"要改（{k}）：{h}" for k, h in FIX_HINTS if k in relevant]
    res += [f"擋項在本次提交以外的檔 {f}（別的 session 的暫存）：git diff --cached -- {f} 查，報 lead，不要改"
            for f in foreign_paths(relevant, paths or [])] if paths else []
    return res or [" ".join(text.split())[:300]]


def rel_posix(root: Path, p: Path) -> str:
    return str(p.resolve().relative_to(root.resolve())).replace("\\", "/")


def add_problems(root: Path, qs: list[Path]) -> list[str]:
    """--add paths git would drop silently (equal to HEAD) or refuse (.gitignore). git failure -> [] (the post-commit check still runs)."""
    if not qs:
        return []
    # a folder pulls in every changed file under it (one run took another card's test file)
    dirs = [f"--add 是目錄，只收檔（逐檔列出本卡改的檔）：{rel_posix(root, q)}" for q in qs if q.is_dir()]
    qs = [q for q in qs if not q.is_dir()]
    if not qs:
        return dirs
    rels = [rel_posix(root, q) for q in qs]
    rc, text = git(root, "-c", "core.quotePath=false", "status", "--porcelain", "-z", "--untracked-files=all",
                   "--ignored=matching", "--", *rels)
    if rc != 0:
        return dirs
    entries = [(e[:2], e[3:].split("\n")[0]) for e in text.split("\0") if len(e) > 3]  # -z: "XY path" entries
    ignored = [n for xy, n in entries if xy == "!!"]
    dirty = [n for xy, n in entries if xy != "!!"]
    res = dirs
    for r in rels:
        # an ignored folder is listed as "<folder>/" rather than per file
        if any(r == n.rstrip("/") or r.startswith(n.rstrip("/") + "/") for n in ignored) and not covered(r, dirty):
            res.append(f"--add 在 .gitignore 排除範圍，git 不收：{r}")
        elif not covered(r, dirty):
            res.append(f"--add 沒有變更（和 HEAD 相同）：{r}")
    return res


def other_card(root: Path, q: Path, own: Path) -> bool:
    """q is a card file other than own: directly under cards/, id-named .md (reviews/, history/, _template.md are not cards)."""
    q = q.resolve()
    return (q.is_file() and q.suffix == ".md" and q.parent == C.cards_dir(root).resolve()
            and bool(C.ID_RE.match(q.stem.split("_")[0])) and q != own.resolve())


def dirty(root: Path, rels: list[str]) -> list[str]:
    """Paths under rels that differ from HEAD or are untracked (not ignored). git failure -> []."""
    if not rels:
        return []
    rc, text = git(root, "-c", "core.quotePath=false", "status", "--porcelain", "-z", "--untracked-files=all", "--", *rels)
    if rc != 0:
        return []
    return [e[3:].split("\n")[0] for e in text.split("\0") if len(e) > 3]


def covered(path: str, names: list[str]) -> bool:
    """path is one of names, or a folder holding one of them."""
    return any(n == path or n.startswith(path.rstrip("/") + "/") for n in names)


LEAD_TIME_RE = re.compile(r"^\s*(?:\d{4}-\d{2}-\d{2}\s+)?\d{1,2}:\d{2}\s*")


def result_lines(text: str, at) -> list[str]:
    """Result body with the first line's time set by the tool (hand-written times drift, 33 times)."""
    lines = text.replace("\r\n", "\n").lstrip("﻿").strip("\n").split("\n")
    lines[0] = f"{at.strftime('%H:%M')} {LEAD_TIME_RE.sub('', lines[0], count=1)}"
    return lines


def rel_note(paths) -> None:
    """co-06 in 1 line for all relative --add paths (1 line per file was 2,213 chars for 12 files)."""
    n = sum(1 for s in paths or [] if not Path(s).is_absolute())
    if n:
        C.out("OK", f"--add {n} 個相對路徑以目前目錄轉成絕對路徑：{Path.cwd()}")


def read_result(a) -> str | None:
    # accept/reject build their own Namespace without these 2 options
    result, result_from = getattr(a, "result", None), getattr(a, "result_from", None)
    if result is not None and result_from is not None:
        raise C.CardError("--result、--result-from 只能給 1 個")
    if result_from is None:
        return result
    src = Path(result_from)
    if not src.is_absolute():
        src = src.resolve()
        C.out("OK", f"--result-from 轉成絕對路徑：{src}")
    try:
        return src.read_text(encoding="utf-8")
    except OSError as e:
        raise C.CardError(f"讀不到 --result-from {src}：{e}") from e


def cmd_do(a, root: Path) -> int:
    p = C.find_card(root, a.id)
    result = read_result(a)
    if result is not None and not result.strip():
        raise C.CardError("--result 是空的")
    state_vals = {i: getattr(a, i.lower()) for i in C.STATE_ITEMS if getattr(a, i.lower()) is not None}
    head_vals = {k: getattr(a, k) for k in ("status", "owner") if getattr(a, k) is not None}
    if "status" in head_vals and head_vals["status"] not in C.STATUSES:
        raise C.CardError(f"--status 只能是 {'|'.join(C.STATUSES)}")
    if "owner" in head_vals and re.search(r"\s", head_vals["owner"]):
        raise C.CardError("--owner 不可含空白")
    if "owner" in head_vals and (why := C.owner_change_problem(head_vals["owner"])):
        raise C.CardError(why)
    add_cards = getattr(a, "add_card", None) or []  # accept builds its own Namespace
    if (a.add or add_cards) and not a.commit:
        raise C.CardError("--add、--add-card 要配 --commit")
    touch_card = bool(state_vals or head_vals or a.log or a.decision or result is not None)
    if not touch_card and not a.commit:
        raise C.CardError("沒有要做的事：給 State 欄、--status、--owner、--log、--decision、--result 或 --commit")

    # 1 checks without writing; any problem -> exit 1, nothing touched
    probs: list[str] = []
    if a.commit:
        probs += commit_problems(root, a.commit)
    adds: list[Path] = []
    skipped: list[Path] = []
    rel_note([*(a.add or []), *add_cards])
    for s, explicit in [*((x, False) for x in a.add or []), *((x, True) for x in add_cards)]:
        q = Path(s)
        if not q.is_absolute():
            q = (Path.cwd() / q).resolve()
        try:
            q.resolve().relative_to(root.resolve())
        except ValueError:
            probs.append(f"--add 不在根目錄內：{q}")
            continue
        if not q.exists():
            probs.append(f"--add 找不到：{q}")
            continue
        if q.is_dir():
            # a folder expands to its git-changed files, listed so another card's file is visible (L#### row 12)
            rel = rel_posix(root, q)
            files = dirty(root, [rel])
            if not files:
                probs.append(f"--add 目錄內沒有 git 改動的檔：{rel}")
                continue
            C.out("OK", f"--add 目錄 {rel} 展開為 {len(files)} 個改動檔{listed(files)}")
            for f in files:
                fq = (root / f).resolve()
                if not fq.is_file() or fq == p.resolve() or fq in adds:
                    continue
                (skipped if not explicit and other_card(root, fq, p) else adds).append(fq)
            continue
        if not explicit and other_card(root, q, p):
            # a named file used to be skipped silently enough to lose the intended commit
            rel = rel_posix(root, q)
            probs.append(f"--add 指到別張卡 {rel}：do 只提交自己的卡與 --add 的檔（a2-F18）；"
                         f"確定要一起提交改用 --add-card {rel}")
            continue
        adds.append(q)
    at = C.now()
    ts = C.stamp(at)
    forced = hard = old = ""
    to_review = False
    if "status" in head_vals:
        h = C.read_card(p)["head"]
        old = h.get("status", "")
        to_review = head_vals["status"] == "review" and old != "review"
        why = C.move_problem(h.get("kind", ""), old, head_vals["status"], "do")
        hard = C.done_problem(h.get("kind", ""), head_vals["status"])
        if hard:
            probs.append(hard)
        elif why and not C.force_reason(a):
            probs.append(f"{why}；{C.FORCE_HINT}")
        elif why:
            forced = C.force_line(old, head_vals["status"], "do", C.force_reason(a))
    cancel = C.cancel_line(a, old, head_vals.get("status"), h if "status" in head_vals else None)
    vlog = ""
    vprobs: list[str] = []
    if head_vals.get("status") == "done" and old != "done" and not hard:
        vprobs, vlog = C.verify_gate(root, p, getattr(a, "skip_verify", None), a.apply)
        probs += vprobs

    def fn(ct: C.CardText):
        if result is not None:
            ct.set_section("Result", result_lines(result, at))
        for k, v in head_vals.items():
            ct.set_head(k, v)
        if forced:
            ct.append("Log", f"{ts} {forced}")
        if cancel:
            ct.append("Log", f"{ts} {cancel}")
        if vlog:
            ct.append("Log", f"{ts} {vlog}")
        for k, v in state_vals.items():
            ct.set_state(k, C.one_line(v))
        for d in a.decision or []:
            ct.append("Decisions", f"{ts} {C.one_line(d)}")
        if to_review:
            # a2-F18: hand-offs to review left no Log line (only the commit message)
            ct.append("Log", f"{ts} {REVIEW_LOG}" + (f"：{a.commit.strip().splitlines()[0]}" if a.commit else ""))
        if a.log:
            ct.append("Log", f"{ts} {C.one_line(a.log)}")

    keep_long: list[str] = []
    if touch_card:
        ct = C.CardText(p.read_bytes().decode("utf-8"))
        fn(ct)
        limits = C.state_field_limits(root)
        # only items written now are refused; items already over the cap only warn (L#### A6)
        probs += C.state_over(state_vals, limits)
        for x in lint_text(p, ct.text(), limits):
            m = STATE_LONG_RE.match(x)
            if not m:
                probs.append(f"卡改後：{x}")
            elif m.group(1) not in state_vals:
                keep_long.append(x)
        if to_review:
            probs += review_evidence_problems(root, p, ct.text())
        new_texts = [*state_vals.values(), *(a.decision or []), *([a.log] if a.log else []),
                     *([result] if result is not None else [])]
        hits = C._card_do("card_flow").model_name_hits(root, new_texts)
        if hits:
            probs.append(f"寫了型號 {'、'.join(hits)}：{dict(FIX_HINTS)['no-model-names']}（提交前檢查 no-model-names 會擋）")
    rdir = (root / REVIEW_DIR_REL).resolve()
    reviews = [q for q in adds if q.is_file() and q.suffix == ".md" and q.resolve().parent == rdir
               and not has_header(q)]
    probs += add_problems(root, [q for q in adds if q not in reviews])
    if any("沒有變更" in x for x in probs):
        # another session's plain `git commit` runs pre-commit without index.lock; it stashes unstaged edits meanwhile (L####)
        probs.append(f"剛改過的檔讀到和 HEAD 相同：可能別的 session 正在提交（提交前檢查暫時收起未暫存的改動），"
                     f"等 {STASH_WAIT_HINT_S} 秒用 git diff HEAD -- <檔> 確認後重跑；仍和 HEAD 相同代表改動已遺失，要重做")
    if probs:
        for x in probs:
            C.out("FAIL", x)
        C.out("FAIL", C.verify_refused_note(vprobs, a.apply))
        return 1
    old_state = C.read_card(p)["state"] if keep_long else {}
    for x in keep_long:
        C.out("WARN", f"{x}（本次沒改這欄，不擋）")
        item = STATE_LONG_RE.match(x).group(1)
        for h in C.sentence_cut_hint(item, C.one_line(old_state.get(item, "")), limits.get(item.lower(), 0)):
            C.out("WARN", h)
    if len(skipped) > MAX_LIST_FILES:
        C.out("WARN", f"略過別張卡 {len(skipped)} 檔：do 只提交自己的卡與 --add 的檔（a2-F18）；確定要一起提交改用 --add-card")
        skipped = []
    for q in skipped:
        C.out("WARN", f"略過別張卡 {rel_posix(root, q)}：do 只提交自己的卡與 --add 的檔（a2-F18）；"
                      f"確定要一起提交改用 --add-card {rel_posix(root, q)}")

    paths =([rel_posix(root, p)] if touch_card else []) + [rel_posix(root, q) for q in adds]
    if a.commit:
        # card written earlier (handoff start, state) and its trim history ride along (L####: lead<N> commits failed twice)
        own = [rel_posix(root, p), rel_posix(root, C.history_path(root, p))]
        paths += [x for x in dirty(root, own) if x in own]
    paths = list(dict.fromkeys(paths))
    if a.commit and not paths:
        C.out("FAIL", "沒有要提交的檔：卡沒改，也沒給 --add")
        cards_rel = rel_posix(root, C.cards_dir(root))
        hint = dirty(root, [cards_rel])
        if hint:
            C.out("FAIL", "卡夾內有改動：" + " ".join(
                f"--add-card {x}" if other_card(root, root / x, p) else f"--add {x}" for x in hint[:MAX_DIRTY_HINT]))
        C.out("FAIL", "未動檔")
        return 1
    parts = [*(f"{k}={v or '（空）'}" for k, v in head_vals.items()), *state_vals,
             *([f"Decisions +{len(a.decision)}"] if a.decision else []),
             *([f"Log 記{REVIEW_LOG}"] if to_review else []), *(["Log +1"] if a.log else []),
             *([f"Log 記{forced}"] if forced else []), *([f"Log 記{cancel}"] if cancel else []),
             *([f"Log 記{vlog}"] if vlog else []),
             *([f"Result（首行時刻 {at.strftime('%H:%M')}）"] if result is not None else [])]
    plan = ([f"改卡 {p.name}：{'、'.join(parts)}"] if touch_card else []) \
        + [f"補檔頭 {C.rel_win(root, q)}" for q in reviews] \
        + ([f"提交 {len(paths)} 檔：{a.commit.strip().splitlines()[0][:60]}"] if a.commit else [])
    if not a.apply:
        C.out("OK", "乾跑：會" + "；".join(plan) + "；加 --apply 才做")
        return 0

    # 2 writes
    if touch_card:
        C.edit_card(p, fn, True)
        C.out("OK", f"已{plan[0]}")
    for q in reviews:
        add_review_header(q, a.by)
        C.out("OK", f"已補檔頭 {C.rel_win(root, q)}")
    if head_vals.get("status") == "review":
        C.review_check(root, p)
    if head_vals.get("status") == "doing":
        h = C.read_card(p)["head"]
        if h.get("owner") and (h.get("drive") or "auto") == "auto" and not (root / PAUSE_FLAG_REL).exists():
            # same filter as watch.py run() and launch.py watch_will_restart(); a manual launch makes a 2nd session
            C.out("OK", f"看門會重開 {h['owner']}，不要手動 launch")
    if touch_card and (head_vals.get("status") == "blocked" or result is not None):
        C._card_do("card_check").trigger(root, p, True)  # before git add, so the mark rides along
    if not a.commit:
        return 0

    # 3 git add + commit only these paths; other sessions' staged files stay out (git commit -- <paths>)
    msg = ["-m", a.commit] + [x for b in (a.body or []) for x in ("-m", b)]
    rc, text, rehooked = 1, "", False
    for attempt in range(GIT_LOCK_RETRY + 1):
        rc, text = git(root, "add", "--", *paths)
        if rc == 0:
            rc, text = git(root, "commit", "-q", *msg, "--", *paths)
        if rc == 0:
            break
        if "index.lock" in text and attempt < GIT_LOCK_RETRY:
            C.out("WARN", f"index.lock 被佔，1 秒後重試（第 {attempt + 1} 次）")
            time.sleep(1)
            continue
        if "files were modified by this hook" in text and "] FAIL" not in text and not rehooked:
            rehooked = True
            C.out("WARN", "提交期間檔案被改動，重新 add 後重試 1 次")
            continue
        break
    if rc != 0:
        for x in explain_git_failure(text, paths):
            C.out("FAIL", x)
        again = (f"card.py do {a.id} " + " ".join(
            f"--add-card {x}" if other_card(root, root / x, p) else f"--add {x}" for x in paths) + ' --commit "<訊息>" --apply'
            if len(paths) <= MAX_LIST_FILES else f"同一指令的 {len(paths)} 檔（不含 State 等改卡參數）")
        C.out("FAIL", ("卡已寫入；" if touch_card else "未提交；") + f"修好後只提交：{again}")
        return 2
    _, h = git(root, "log", "-1", "--format=%h")
    h = h.strip()
    # git commit -- <paths> silently drops a path whose content equals HEAD (L####): check what really went in
    rc, names = git(root, "-c", "core.quotePath=false", "show", "--name-only", "--format=", h)
    miss = [x for x in paths if not covered(x, names.splitlines())] if rc == 0 else paths
    if miss:
        C.out("FAIL", f"提交缺 {len(miss)} 檔{listed(miss)}")
        C.out("FAIL", f"提交 {h} 只含 {len(names.split())} 檔{listed(names.split()) if names.split() else '（讀不到）'}；缺的檔和 HEAD 相同，或提交期間有人改回"
                      f"（例：別的 session 的提交前檢查暫存了未暫存的改動）")
        C.out("FAIL", f"核對工作樹：git diff HEAD -- {' '.join(miss)}；內容對了再補提交，不要 revert 已含卡的 {h}")
        return 2
    C.out("OK", f"已提交 {h}，{len(paths)} 檔（git show 核對過）：{a.commit.strip().splitlines()[0][:60]}")
    return 0
