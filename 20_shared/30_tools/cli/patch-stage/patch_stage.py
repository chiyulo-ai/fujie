"""patch-stage
用途：worker 出 patch（export、make、check、paste）；lead 照清冊管 patch 到套用（status、check --ledger、apply、revert）。
用法：python patch_stage.py export|make|check|paste ...｜status|check|apply|revert --ledger <清冊.json> [<名>] [--apply]
結束碼：0 成功｜1 拒絕且未動檔、check 不過、授權或審查不符｜2 中途失敗（git 錯誤、寫檔失敗、套後驗法不過已還原）
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

TOOL = "[patch-stage]"
SCRATCH_REL = "20_shared/20_work/scratch"
CARD_RE = re.compile(r"^[A-Za-z0-9_-]+$")
CARDS_REL = "20_shared/20_work/cards"
SETTINGS_CHECK = "20_shared/30_tools/cli/settings/settings.py"
CHECK_WORK_REL = "20_shared/20_work/scratch/patch-stage"
STATUSES = ("submitted", "reviewed", "authorized", "applied", "reverted", "superseded")
PENDING = ("submitted", "reviewed", "authorized")
CLOSED_CARD = ("done", "cancelled")
# reviewer.md: the first body line is "HH:mm card <id> Review: Pass｜N to fix"; only that line counts (quotes further down do not)
REVIEW_RE = re.compile(r"^\d{1,2}:\d{2} card (\S+) Review:\s*(Pass|(\d+) to fix)(?:｜(\d+) to fix)?")
REVIEWS_REL = "20_shared/20_work/cards/reviews"
# the ledger is worker-writable, so the user's consent is only read from a lead card
AUTH_CARD_RE = re.compile(r"^L\d+$")
UNTIL_TIME_RE = re.compile(r"至\s*(\d{4}-\d{2}-\d{2} \d{2}:\d{2})")
UNTIL_CARD_RE = re.compile(r"至卡\s*([A-Za-z]+\d+)\s*結案")


class GitError(Exception):
    pass


def say(level: str, msg: str) -> None:
    print(f"{TOOL} {level} {msg}")


def find_root(start: Path) -> Path | None:
    for p in [start, *start.parents]:
        if (p / "10_rulebook").is_dir() and (p / "20_shared").is_dir():
            return p
    return None


def git(root: Path, *args: str, env: dict | None = None, data: bytes | None = None) -> bytes:
    r = subprocess.run(["git", "-C", str(root), *args], input=data, capture_output=True, env=env)
    if r.returncode != 0:
        raise GitError(f"git {' '.join(args[:2])}：{r.stderr.decode('utf-8', 'replace').strip()}")
    return r.stdout


def stage_dir(root: Path, card: str) -> Path:
    return root / SCRATCH_REL / card / "stage"


# Stage copies use one flat file name per target ("/" -> "%2F", "%" -> "%25"): permissions.deny
# globs such as Edit(**/10_rulebook/*.json) match any path containing the folder name, so a
# copy at stage/10_rulebook/x.json would be denied too.
FLAT_RE = re.compile(r"%(25|2F)")


def flat_name(rel: str) -> str:
    return rel.replace("%", "%25").replace("/", "%2F")


def from_flat(name: str) -> str:
    return FLAT_RE.sub(lambda m: "%" if m.group(1) == "25" else "/", name)


def to_rel(root: Path, arg: str) -> str | None:
    p = Path(arg)
    if not p.is_absolute():
        p = (Path.cwd() / p).resolve()
        say("OK", f"相對路徑轉成 {p}")
    try:
        return p.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return None


def head_blob(root: Path, rel: str) -> tuple[str, str] | None:
    out = git(root, "ls-tree", "-z", "HEAD", "--", rel).split(b"\0")[0].decode("utf-8")
    if not out:
        return None
    meta, _ = out.split("\t", 1)
    mode, kind, sha = meta.split()
    return (mode, sha) if kind == "blob" else None


def cmd_export(root: Path, card: str, files: list[str], apply: bool) -> int:
    dest = stage_dir(root, card)
    plan = []
    for f in files:
        rel = to_rel(root, f)
        if rel is None:
            say("FAIL", f"{f} 不在根目錄 {root} 內")
            return 1
        if head_blob(root, rel) is None:
            say("FAIL", f"{rel} 不在 HEAD；新檔直接寫在 {dest.as_posix()}/{flat_name(rel)}")
            return 1
        plan.append(rel)
    for rel in plan:
        out = dest / flat_name(rel)
        if apply:
            dest.mkdir(parents=True, exist_ok=True)
            out.write_bytes(git(root, "show", f"HEAD:{rel}"))
        say("OK", f"{'匯出' if apply else '乾跑，會匯出'} HEAD:{rel} -> {out.as_posix()}")
    if not apply:
        say("SKIP", "乾跑；加 --apply 才寫檔")
    return 0


def build_patch(root: Path, card: str) -> tuple[bytes, list[str]]:
    dest = stage_dir(root, card)
    files: dict[str, Path] = {}
    for p in sorted(dest.rglob("*")):
        if not p.is_file():
            continue
        rel = from_flat(p.relative_to(dest).as_posix())
        if rel in files:
            raise GitError(f"stage 有 2 個副本對到同一檔 {rel}：{files[rel].name}、{p.name}")
        files[rel] = p
    rels = sorted(files)
    if not rels:
        return b"", []
    idx = root / SCRATCH_REL / card / ".patch-stage.index"
    env = {**os.environ, "GIT_INDEX_FILE": str(idx)}
    try:
        git(root, "read-tree", "HEAD", env=env)
        for rel in rels:
            mode = (head_blob(root, rel) or ("100644", ""))[0]
            sha = git(root, "hash-object", "-w", "--path", rel, str(files[rel])).decode().strip()
            git(root, "update-index", "--add", "--cacheinfo", f"{mode},{sha},{rel}", env=env)
        diff = git(root, "diff", "--cached", "--binary", "--no-color", "HEAD", "--", *rels, env=env)
    finally:
        idx.unlink(missing_ok=True)
    return diff, rels


def check_bytes(root: Path, patch: bytes) -> int:
    r = subprocess.run(["git", "-C", str(root), "apply", "--check", "-"], input=patch, capture_output=True)
    if r.returncode != 0:
        say("FAIL", "git apply --check 不過：" + r.stderr.decode("utf-8", "replace").strip().replace("\n", "｜"))
        return 1
    say("OK", "git apply --check 過")
    for line in git(root, "apply", "--stat", "-", data=patch).decode("utf-8", "replace").splitlines():
        say("OK", "stat " + line.strip())
    return 0


def cmd_make(root: Path, card: str, name: str, apply: bool) -> int:
    diff, rels = build_patch(root, card)
    if not rels:
        say("FAIL", f"{stage_dir(root, card).as_posix()} 沒有檔；先 export")
        return 1
    if not diff:
        say("FAIL", f"副本 {len(rels)} 檔與 HEAD 相同，沒有差")
        return 1
    rc = check_bytes(root, diff)
    out = root / SCRATCH_REL / card / f"{name}.patch"
    if apply:
        out.write_bytes(diff)
        say("OK", f"寫 {out.as_posix()}（{len(diff)} bytes）")
    else:
        say("SKIP", f"乾跑；加 --apply 才寫 {out.as_posix()}")
    return rc


def cmd_check(root: Path, patch_arg: str) -> int:
    p = Path(patch_arg)
    if not p.is_absolute():
        p = (Path.cwd() / p).resolve()
        say("OK", f"相對路徑轉成 {p}")
    if not p.is_file():
        say("FAIL", f"找不到 {p}")
        return 1
    return check_bytes(root, p.read_bytes())


def cmd_paste(root: Path, out_arg: str, patches: list[str], apply: bool) -> int:
    """Card L####: pasted patches failed on a moved HEAD, so: the user's paste file gets one
    `git apply` line per patch that passes --check against the tree right now; failures are listed, not written."""
    ok, bad = [], []
    for arg in patches:
        p = Path(arg) if Path(arg).is_absolute() else (Path.cwd() / arg).resolve()
        r = subprocess.run(["git", "-C", str(root), "apply", "--check", str(p)], capture_output=True) \
            if p.is_file() else None
        if r is None or r.returncode != 0:
            why = "找不到檔" if r is None else r.stderr.decode("utf-8", "replace").strip().replace("\n", "｜")
            say("FAIL", f"不進貼上檔：{p.as_posix()}：{why}")
            bad.append(p)
            continue
        try:
            shown = p.relative_to(root.resolve()).as_posix()
        except ValueError:
            shown = p.as_posix()
        ok.append(f"git apply {shown}")
    out = Path(out_arg) if Path(out_arg).is_absolute() else (Path.cwd() / out_arg).resolve()
    say("OK", f"貼上檔 {out.as_posix()}：{len(ok)} 行過 check，{len(bad)} 份不過")
    if apply and ok:
        out.write_text("\n".join(ok) + "\n", encoding="utf-8", newline="\n")
        say("OK", f"已寫 {out.as_posix()}")
    elif not apply:
        say("SKIP", "乾跑；加 --apply 才寫")
    return 1 if bad else 0


# ---- pipeline: ledger -> check -> apply -> revert (verify on the applied clean tree) ----

class Refuse(Exception):
    """Gate failed before any file was touched (exit 1)."""


def abs_arg(arg: str) -> Path:
    p = Path(arg)
    if not p.is_absolute():
        p = (Path.cwd() / p).resolve()
        say("OK", f"相對路徑轉成 {p}")
    return p


def load_ledger(path: Path) -> dict:
    if not path.is_file():
        raise Refuse(f"找不到清冊 {path.as_posix()}")
    data = json.loads(path.read_text(encoding="utf-8"))
    seen = set()
    for i, e in enumerate(data.get("patches", []), 1):
        for k in ("name", "file", "card", "status"):
            if not e.get(k):
                raise Refuse(f"清冊第 {i} 筆缺 {k}")
        if e["status"] not in STATUSES:
            raise Refuse(f"{e['name']} 狀態 {e['status']} 不在 {'、'.join(STATUSES)}")
        if e["name"] in seen:
            raise Refuse(f"清冊有 2 筆同名 {e['name']}")
        seen.add(e["name"])
    return data


def save_ledger(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def find_entry(data: dict, name: str) -> dict:
    for e in data.get("patches", []):
        if e["name"] == name:
            return e
    raise Refuse(f"清冊沒有 {name}")


def card_file(root: Path, card: str) -> Path | None:
    if not CARD_RE.match(card):
        return None
    hits = sorted((root / CARDS_REL).glob(f"{card}_*.md"))
    return hits[0] if hits else None


def card_status(path: Path) -> str:
    m = re.search(r"^status:\s*(\S+)", path.read_text(encoding="utf-8"), re.M)
    return m.group(1) if m else ""


def first_body_line(text: str) -> str:
    lines = text.splitlines()
    i = 0
    if lines and lines[0].strip() == "---":
        i = next((k + 1 for k in range(1, len(lines)) if lines[k].strip() == "---"), len(lines))
    return next((ln.strip() for ln in lines[i:] if ln.strip()), "")


def review_result(root: Path, e: dict) -> tuple[bool, str]:
    """Path is derived from the card, never taken from the (worker-writable) ledger."""
    if not CARD_RE.match(e["card"]):
        return False, f"卡號 {e['card']} 不合格式"
    rel = f"{REVIEWS_REL}/{e['card']}.md"
    if e.get("review") and e["review"] != rel:
        return False, f"清冊 review 指 {e['review']}，只認 {rel}"
    p = root / rel
    if not p.is_file():
        return False, f"沒有審查結果檔 {rel}"
    head = first_body_line(p.read_text(encoding="utf-8"))
    m = REVIEW_RE.match(head)
    if not m:
        return False, f"{rel} 首行不是「HH:mm card {e['card']} Review: Pass｜N to fix」"
    if m.group(1) != e["card"]:
        return False, f"{rel} 首行是卡 {m.group(1)} 的結論"
    fix = int(m.group(3) or m.group(4) or 0)
    verdict = "Pass" if m.group(2) == "Pass" and not fix else f"{fix} to fix"
    return verdict == "Pass", f"{rel} 首行結論 {verdict}"


def auth_result(root: Path, e: dict, now: datetime) -> tuple[bool, str]:
    """The program never stands in for consent: it only finds the user's line and reads its expiry."""
    a = e.get("auth") or {}
    if not a.get("card") or not a.get("at"):
        return False, "沒有授權行"
    if not AUTH_CARD_RE.match(a["card"]):
        return False, f"授權卡 {a['card']} 不是 lead 卡（L 開頭）"
    cf = card_file(root, a["card"])
    if cf is None:
        return False, f"找不到授權卡 {a['card']}"
    fname = Path(e["file"]).name
    cands = [(n, ln) for n, ln in enumerate(cf.read_text(encoding="utf-8").splitlines(), 1)
             if ln.lstrip("- ").startswith(a["at"]) and "使用者授權" in ln]
    if a.get("line"):
        cands = [(n, ln) for n, ln in cands if n == a["line"]]
    elif len(cands) > 1:
        named = [(n, ln) for n, ln in cands if "限套" in ln and fname in ln]
        if len(named) != 1:
            return False, f"{a['card']} {a['at']} 有 {len(cands)} 行使用者授權，清冊 auth 要加 line（行號）"
        cands = named
    if not cands:
        return False, f"{a['card']} 沒有 {a['at']} 的使用者授權行" + (f"（第 {a['line']} 行）" if a.get("line") else "")
    line = cands[0][1]
    tail = line[line.index("使用者授權"):]
    if "限套" in tail and fname not in tail:
        return False, f"{a['card']} {a['at']} 限套清單沒有 {fname}"
    m = UNTIL_TIME_RE.search(tail)
    if m:
        until = datetime.strptime(m.group(1), "%Y-%m-%d %H:%M")
        if now > until:
            return False, f"{a['card']} {a['at']} 授權已於 {m.group(1)} 到期"
        return True, f"{a['card']} {a['at']} 至 {m.group(1)}"
    m = UNTIL_CARD_RE.search(tail)
    if m:
        cf2 = card_file(root, m.group(1))
        st = card_status(cf2) if cf2 else ""
        if not cf2 or st in CLOSED_CARD:
            return False, f"{a['card']} {a['at']} 授權至卡 {m.group(1)} 結案，該卡{'不存在' if not cf2 else '已 ' + st}"
        return True, f"{a['card']} {a['at']} 至卡 {m.group(1)} 結案（現 {st}）"
    return False, f"{a['card']} {a['at']} 到期寫法認不得（要「至 YYYY-MM-DD HH:MM」或「至卡 X 結案」）"


def patch_files(root: Path, patch: Path) -> list[str]:
    out = git(root, "apply", "--numstat", "-z", str(patch)).decode("utf-8")
    files = []
    for rec in out.split("\0"):
        if rec.count("\t") >= 2:
            files.append(rec.split("\t", 2)[2])
    return files


def split_cmds(cmd: str) -> list[list[str]]:
    parts, cur = [], []
    for tok in shlex.split(cmd):
        if tok == "&&":
            parts.append(cur)
            cur = []
        else:
            cur.append(tok)
    parts.append(cur)
    return [p for p in parts if p]


def run_cmds(cwd: Path, cmds: list[str]) -> bool:
    for cmd in cmds:
        for argv in split_cmds(cmd):
            if argv[0] in ("python", "python3", "py"):
                argv = [sys.executable, *argv[1:]]
            r = subprocess.run(argv, cwd=str(cwd), capture_output=True)
            tail = r.stdout.decode("utf-8", "replace").strip().splitlines()[-1:] or [""]
            if r.returncode != 0:
                say("FAIL", f"驗法不過（exit {r.returncode}）：{' '.join(argv[1:] if argv[0] == sys.executable else argv)}｜{tail[0]}")
                return False
            say("OK", f"驗法過：{cmd if len(split_cmds(cmd)) == 1 else ' '.join(argv)}｜{tail[0]}")
    return True


def verify_cmds(root: Path, entries: list[dict]) -> list[str]:
    cmds = [c for e in entries for c in e.get("verify", [])]
    if (root / SETTINGS_CHECK).is_file():
        cmds.append(f"python {SETTINGS_CHECK} check")
    return cmds


def entry_line(root: Path, e: dict, now: datetime) -> tuple[str, str]:
    rv_ok, rv = review_result(root, e)
    au_ok, au = auth_result(root, e, now)
    level = "OK" if e["status"] not in PENDING or (rv_ok and au_ok) else "WARN"
    extra = f"｜commit {e['commit']}" if e.get("commit") else ""
    extra += f"｜被 {e['superseded_by']} 取代" if e.get("superseded_by") else ""
    return level, f"{e['name']}｜{e['status']}｜卡 {e['card']}｜審查 {rv}｜授權 {au}{extra}"


def cmd_status(root: Path, ledger: Path, now: datetime) -> int:
    data = load_ledger(ledger)
    for i, e in enumerate(data.get("patches", []), 1):
        level, msg = entry_line(root, e, now)
        say(level, f"{i}. {msg}")
    say("OK", f"清冊 {ledger.as_posix()}：{len(data.get('patches', []))} 筆")
    return 0


def cmd_check_ledger(root: Path, ledger: Path, work: Path | None) -> int:
    """Stack every pending patch in ledger order on a clean HEAD worktree, then run their verify commands
    and settings.py check there; the real tree is never touched."""
    data = load_ledger(ledger)
    todo = [e for e in data.get("patches", []) if e["status"] in PENDING]
    if not todo:
        say("SKIP", "沒有待套的 patch")
        return 0
    wt = work or root / CHECK_WORK_REL / f"check-{time.strftime('%Y%m%d-%H%M%S')}-{os.getpid()}"
    git(root, "worktree", "add", "--detach", str(wt), "HEAD")
    say("OK", f"乾淨副本 {wt.as_posix()}（HEAD）")
    bad = 0
    try:
        touched: dict[str, str] = {}
        applied = []
        for e in todo:
            p = root / e["file"]
            if not p.is_file():
                say("FAIL", f"{e['name']}：找不到 {e['file']}")
                bad += 1
                continue
            r = subprocess.run(["git", "-C", str(wt), "apply", "--check", str(p)], capture_output=True)
            if r.returncode != 0:
                why = r.stderr.decode("utf-8", "replace").strip().replace("\n", "｜")
                prior = sorted({touched[f] for f in re.findall(r"patch failed: ([^:]+):", why) if f in touched})
                say("FAIL", f"{e['name']} 疊在 {'、'.join(x['name'] for x in applied) or 'HEAD'} 上套不進"
                    + (f"（與 {'、'.join(prior)} 衝突）" if prior else "") + f"：{why}")
                bad += 1
                continue
            for f in patch_files(wt, p):
                touched.setdefault(f, e["name"])
            git(wt, "apply", str(p))
            applied.append(e)
            say("OK", f"{e['name']} 疊套過（第 {len(applied)} 份）")
        if applied and not run_cmds(wt, verify_cmds(wt, applied)):
            bad += 1
        order = "、".join(x["name"] for x in applied)
        say("OK" if not bad else "FAIL", f"順序 {order or '無'}；{len(applied)} 份疊套過，{bad} 處不過")
    finally:
        subprocess.run(["git", "-C", str(root), "worktree", "remove", "--force", str(wt)], capture_output=True)
        say("OK", f"已移除副本 {wt.as_posix()}")
    return 1 if bad else 0


def append_card_log(root: Path, card: str, line: str) -> bool:
    cf = card_file(root, card)
    if cf is None:
        say("WARN", f"找不到卡 {card}，Log 沒寫")
        return False
    raw = cf.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in raw else "\n"
    lines = raw.split(nl)
    try:
        start = lines.index("## Log")
    except ValueError:
        say("WARN", f"{cf.name} 沒有 ## Log 段，Log 沒寫")
        return False
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    while end > start + 1 and not lines[end - 1].strip():
        end -= 1
    lines.insert(end, line)
    cf.write_bytes(nl.join(lines).encode("utf-8"))
    say("OK", f"{cf.name} Log 加 1 行")
    return True


def dirty(root: Path, files: list[str]) -> list[str]:
    if not files:
        return []
    out = git(root, "status", "--porcelain", "-z", "--", *files).decode("utf-8")
    return [rec[3:] for rec in out.split("\0") if rec]


def cmd_move(root: Path, ledger: Path, name: str, now: datetime, apply: bool, reverse: bool, message: str | None) -> int:
    data = load_ledger(ledger)
    e = find_entry(data, name)
    act = "還原" if reverse else "套"
    if reverse and e["status"] != "applied":
        raise Refuse(f"{name} 狀態 {e['status']}，只有 applied 能還原")
    if not reverse:
        if e["status"] in ("applied", "superseded"):
            raise Refuse(f"{name} 狀態 {e['status']}，不套")
        rv_ok, rv = review_result(root, e)
        if not rv_ok:
            raise Refuse(f"{name} 未審過：{rv}")
        au_ok, au = auth_result(root, e, now)
        if not au_ok:
            raise Refuse(f"{name} 不套：{au}；程式不代替使用者同意")
        say("OK", f"審查 {rv}｜授權 {au}")
    p = root / e["file"]
    if not p.is_file():
        raise Refuse(f"找不到 {e['file']}")
    files = patch_files(root, p)
    extra = [f for f in e.get("also_commit", []) if f not in files]
    busy = dirty(root, files + extra)
    if busy:
        raise Refuse(f"這些檔有未提交改動，先處理：{'、'.join(busy)}")
    rflag = ["-R"] if reverse else []
    r = subprocess.run(["git", "-C", str(root), "apply", *rflag, "--check", str(p)], capture_output=True)
    if r.returncode != 0:
        raise Refuse(f"git apply {' '.join(rflag)} --check 不過：" + r.stderr.decode("utf-8", "replace").strip().replace("\n", "｜"))
    cmds = verify_cmds(root, [e])
    if not apply:
        say("OK", f"乾跑，會{act} {e['file']}（{len(files)} 檔）、跑驗法 {len(cmds)} 條、commit {len(files + extra)} 檔")
        for i, c in enumerate(cmds, 1):
            say("OK", f"驗法 {i}（清冊由 worker 可寫，先看再 --apply）：{c}")
        say("SKIP", "乾跑；加 --apply 才動檔")
        return 0
    git(root, "apply", *rflag, str(p))
    say("OK", f"已{act} {e['file']}")

    def undo() -> None:
        subprocess.run(["git", "-C", str(root), "reset", "-q", "--", *files, *extra], capture_output=True)
        r = subprocess.run(["git", "-C", str(root), "apply", *([] if reverse else ["-R"]), str(p)], capture_output=True)
        tracked = [f for f in extra if head_blob(root, f)]
        if tracked:
            git(root, "checkout", "HEAD", "--", *tracked)
        left = dirty(root, files + extra)
        if r.returncode == 0 and not left:
            say("FAIL", f"已撤回{act}；工作樹回到動手前")
            return
        # verify may have edited files the patch covers, so the reverse apply can fail
        say("FAIL", f"撤回{act}不完全，這些檔仍有改動：{'、'.join(left) or '（git apply 失敗，見下行）'}；"
            f"手動 git checkout HEAD -- <檔>，新增檔用 safe_delete")
        if r.returncode != 0:
            say("FAIL", r.stderr.decode("utf-8", "replace").strip().replace("\n", "｜"))

    if not run_cmds(root, cmds):
        undo()
        return 2
    msg = message or f"chore:patch-{name} {'還原' if reverse else '套用'}（{e['card']}）"
    try:
        git(root, "add", "-A", "--", *files, *extra)
        git(root, "commit", "-q", "-m", msg, "--", *files, *extra)
    except GitError as ex:
        say("FAIL", str(ex).replace("\n", "｜"))
        undo()
        return 2
    sha = git(root, "rev-parse", "--short", "HEAD").decode().strip()
    say("OK", f"commit {sha} {msg}")
    stamp = now.strftime("%Y-%m-%d %H:%M")
    if reverse:
        e.update(status="reverted", revert_commit=sha, reverted_at=stamp)
    else:
        e.update(status="applied", commit=sha, applied_at=stamp)
    save_ledger(ledger, data)
    say("OK", f"清冊 {ledger.as_posix()} {name} → {e['status']}")
    append_card_log(root, e["card"], f"{stamp} patch-stage {act} {Path(e['file']).name}，commit {sha}")
    say("WARN", "清冊與卡 Log 未提交，照卡流程提交")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="patch_stage.py", description="副本改、出 patch、git apply --check")
    ap.add_argument("--root", help="git 根目錄；預設由本檔位置往上找")
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("export", help="從 HEAD 匯出指定檔到 scratch/<卡號>/stage/<平面檔名>")
    e.add_argument("--card", required=True)
    e.add_argument("files", nargs="+")
    e.add_argument("--apply", action="store_true")
    m = sub.add_parser("make", help="由副本與 HEAD 的差產出 patch，並 check、stat")
    m.add_argument("--card", required=True)
    m.add_argument("--name", default="p1")
    m.add_argument("--apply", action="store_true")
    c = sub.add_parser("check", help="對現行樹 git apply --check 並印 --stat；給 --ledger 改為待套的照順序在乾淨副本疊套並跑驗法")
    c.add_argument("patch", nargs="?")
    c.add_argument("--ledger")
    c.add_argument("--work", help="乾淨副本位置（預設 scratch/patch-stage/check-<時刻>）；跑完移除")
    for nm, hp in (("status", "列清冊：狀態、審查、授權是否有效"), ("apply", "套 1 份：審過且授權未到期才套；套後跑驗法，過才 commit"),
                   ("revert", "還原 1 份已套的：git apply -R、跑驗法、commit")):
        q = sub.add_parser(nm, help=hp)
        q.add_argument("--ledger", required=True)
        if nm != "status":
            q.add_argument("name")
            q.add_argument("--apply", action="store_true")
            q.add_argument("--message", help="commit 訊息首行（預設 chore:patch-<名> 套用（<卡號>））")
    for q in sub.choices.values():
        q.add_argument("--now", help="現在時刻 YYYY-MM-DD HH:MM（測試用；預設系統時鐘）")
    s = sub.add_parser("paste", help="多份 patch 逐份對現行樹 check，過的才寫進使用者貼上檔")
    s.add_argument("--out", required=True)
    s.add_argument("patches", nargs="+")
    s.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)
    root = Path(a.root).resolve() if a.root else find_root(Path(__file__).resolve().parent)
    if root is None:
        say("FAIL", "找不到根目錄（同時有 10_rulebook 與 20_shared 的夾）")
        return 1
    for v in (getattr(a, "card", None), getattr(a, "name", None)):
        if v is not None and not CARD_RE.match(v):
            say("FAIL", f"{v} 只能用英數、底線、連字號")
            return 1
    try:
        if a.cmd == "export":
            return cmd_export(root, a.card, a.files, a.apply)
        if a.cmd == "make":
            return cmd_make(root, a.card, a.name, a.apply)
        if a.cmd == "paste":
            return cmd_paste(root, a.out, a.patches, a.apply)
        now = datetime.strptime(a.now, "%Y-%m-%d %H:%M") if a.now else datetime.now()
        if a.cmd == "status":
            return cmd_status(root, abs_arg(a.ledger), now)
        if a.cmd in ("apply", "revert"):
            return cmd_move(root, abs_arg(a.ledger), a.name, now, a.apply, a.cmd == "revert", a.message)
        if a.ledger:
            return cmd_check_ledger(root, abs_arg(a.ledger), abs_arg(a.work) if a.work else None)
        if not a.patch:
            say("FAIL", "check 要給 <patch> 或 --ledger")
            return 1
        return cmd_check(root, a.patch)
    except Refuse as ex:
        say("FAIL", str(ex))
        return 1
    except (GitError, OSError, ValueError) as ex:
        say("FAIL", str(ex))
        return 2


if __name__ == "__main__":
    sys.exit(main())
