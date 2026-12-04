"""folder_review
用途：照 manifest.json 把夾內流程相關的檔組成 1 份遮罩過的輸入包，試算花費；--apply 才用 Message Batches（或同步）送 Anthropic API 審查，--fetch 取回結果。
用法：python folder_review.py [--out <夾>] [--groups a,b] [--tier strong] [--max-tokens 16000] [--mode batch|sync] [--apply --max-usd 5]；python folder_review.py --fetch <夾>
結束碼：0 成功、乾跑、批次未完成｜1 拒絕且未送（超過輸入上限、超過花費上限、缺 --max-usd、金鑰不在、型號設定缺）｜2 中途失敗（讀檔、API、寫檔）
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import math
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "components" / "anthropic-api"))
sys.path.insert(0, str(HERE.parents[1] / "components" / "transcript-digest"))
import anthropic_api as AA  # noqa: E402
import transcript_digest as TD  # noqa: E402

sys.path.insert(0, str(HERE.parents[1] / "components" / "spend-ledger"))
import spend_ledger as SL  # noqa: E402

TOOL = "folder-review"
HARD_MAX_USD = 5.0
CONTEXT_MAX = 1_000_000  # strong tier, https://platform.claude.com/docs/en/about-claude/models/overview (2026-11-24)
BATCH_FACTOR = 0.5  # https://platform.claude.com/docs/en/about-claude/pricing#batch-processing (2026-11-24)
# Token estimate: CJK about 1 token per char; other text 2.5M chars per 1M tokens (models overview), rounded up to 0.5.
CJK_TOK = 1.0
OTHER_TOK = 0.5
# The cap is checked against the estimate, not a real token count; pad it (review L####, lead<N>).
SAFETY_FACTOR = 1.3
DEFAULT_INPUT_TOKENS = 500_000  # maintainer 2026-11-24: feed about 500k input in one go
DEFAULT_MAX_TOKENS = 16_000
DEFAULT_MAX_ITEMS = 40
TIMEOUT_S = 300
# Constants, not CLI options: tests monkeypatch them.
KEY_REL = "20_shared/40_identity/10_使用者/40_API金鑰/anthropic-key.txt"
API_BASE = "https://api.anthropic.com/v1"
ANTHROPIC_VERSION = "2026-10-21"  # https://platform.claude.com/docs/en/build-with-claude/batch-processing (2026-11-24)
MODELS_REL = "10_rulebook/50_settings/agents/claude-code/models.json"
OUT_DEFAULT_REL = "20_shared/20_work/scratch/folder-review"
LOG_REL = "20_shared/20_work/usage/logs/folder-review"
LOG_DIR: Path | None = None
MANIFEST = HERE / "manifest.json"
PROMPT = HERE / "prompt.md"

# Always applied before manifest globs; the manifest cannot override these.
FORBIDDEN_PREFIXES = ("20_shared/40_identity/", "20_shared/20_work/usage/", "20_shared/20_work/records/",
                      "20_shared/90_trash/", "30_workspace/", "90_archive/", ".git/")
FORBIDDEN_PARTS = {"node_modules", "__pycache__", ".pytest_cache", "40_identity"}
FORBIDDEN_NAMES = (".env", ".env.*", "*.secrets", ".secrets*", ".credentials.json", ".claude.json", "*.jsonl",
                   "settings.local.json", "key.txt", "*.pem", "*.key", "*.p12", "*.pfx", "id_rsa*", "id_ed25519*")
CJK = re.compile(r"[⺀-鿿豈-﫿　-〿＀-￯]")


def emit(level: str, msg: str) -> None:
    print(f"[{TOOL}] {level} {msg}")


def find_root(start: Path = HERE) -> Path:
    for p in [start, *start.parents]:
        if (p / "10_rulebook").is_dir() and (p / "20_shared").is_dir():
            return p
    raise FileNotFoundError("找不到根目錄（同時有 10_rulebook 與 20_shared 的那層）")


def forbidden(rel: str) -> bool:
    rel = rel.replace("\\", "/")
    if any(rel.startswith(p) for p in FORBIDDEN_PREFIXES):
        return True
    parts = rel.split("/")
    if any(p in FORBIDDEN_PARTS for p in parts):
        return True
    return any(fnmatch.fnmatch(parts[-1], pat) for pat in FORBIDDEN_NAMES)


def est_tokens(text: str) -> int:
    cjk = len(CJK.findall(text))
    return math.ceil(cjk * CJK_TOK + (len(text) - cjk) * OTHER_TOK)


def card_id(name: str) -> int | None:
    m = re.match(r"L(\d{4})", name)
    return int(m.group(1)) if m else None


def select_files(root: Path, group: dict, suffixes: tuple[str, ...]) -> list[str]:
    out: set[str] = set()
    for g in group["globs"]:
        for p in root.glob(g):
            if not p.is_file():
                continue
            rel = p.relative_to(root).as_posix()
            if forbidden(rel):
                continue
            if not (p.suffix.lower() in suffixes or p.name in suffixes):
                continue
            if any(fnmatch.fnmatch(rel, x) for x in group.get("exclude", [])):
                continue
            if "id_min" in group:
                n = card_id(p.name)
                if n is None or n < int(group["id_min"]):
                    continue
            out.add(rel)
    return sorted(out)


def git_strings(root: Path) -> tuple[str, ...]:
    """git user.email and user.name of the repo, masked on top of the generic patterns."""
    vals = []
    for k in ("user.email", "user.name"):
        try:
            r = subprocess.run(["git", "-C", str(root), "config", k], capture_output=True, timeout=10)
            s = r.stdout.decode("utf-8", "replace").strip()
        except (OSError, subprocess.SubprocessError):
            s = ""
        if len(s) >= 3:
            vals.append(s)
    return tuple(vals)


def build_pack(root: Path, manifest: dict, only: list[str] | None, extra: tuple[str, ...]) -> tuple[str, list[dict]]:
    """Returns (pack text, per-group info). Files that are not UTF-8 or too large are skipped with a WARN."""
    suffixes = tuple(manifest.get("suffixes", []))
    max_file = int(manifest.get("max_file_chars", 200000))
    parts, groups = [], []
    for g in manifest["groups"]:
        if only and g["name"] not in only:
            continue
        files = select_files(root, g, suffixes)
        body, info = [], {"name": g["name"], "label": g.get("label", g["name"]), "files": [], "chars": 0,
                          "tokens": 0, "redacted": {}, "skipped": []}
        for rel in files:
            try:
                text = (root / rel).read_text(encoding="utf-8-sig")
            except (UnicodeDecodeError, OSError) as e:
                info["skipped"].append(f"{rel}（{type(e).__name__}）")
                continue
            if len(text) > max_file:
                info["skipped"].append(f"{rel}（{len(text)} 字，超過 {max_file}）")
                continue
            text, counts = TD.redact(text, extra)
            for k, v in counts.items():
                info["redacted"][k] = info["redacted"].get(k, 0) + v
            body.append(f'<file path="{rel}">\n{text.rstrip()}\n</file>')
            info["files"].append(rel)
        block = f"## 組：{info['label']}（{len(info['files'])} 檔）\n" + "\n".join(body)
        info["chars"] = len(block)
        info["tokens"] = est_tokens(block)
        parts.append(block)
        groups.append(info)
    return "# 輸入包\n\n" + "\n\n".join(parts) + "\n", groups


def load_prompt(path: Path, max_items: int) -> tuple[str, str, dict[str, str]]:
    """(system, user, {angle id: text}) from the ## sections of prompt.md."""
    sec: dict[str, list[str]] = {}
    cur = None
    for ln in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^## (system|user|angle:[\w-]+)\s*$", ln)
        if m:
            cur = m.group(1)
            sec[cur] = []
        elif cur:
            sec[cur].append(ln)
    get = lambda k: "\n".join(sec.get(k, [])).strip().replace("{max_items}", str(max_items))  # noqa: E731
    angles = {k.split(":", 1)[1]: get(k) for k in sec if k.startswith("angle:")}
    if not get("system") or not get("user") or not angles:
        raise ValueError(f"{path.name} 缺 system、user 或 angle 段")
    return get("system"), get("user"), angles


def load_model(root: Path, tier: str) -> dict | None:
    try:
        d = json.loads((root / MODELS_REL).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    for e in d.get("entries", []):
        if e.get("id") == f"claude-code.models.{tier}" and isinstance(e.get("value"), dict):
            v = e["value"]
            if all(k in v for k in ("model_id", "price_in", "price_out")):
                return v
    return None


def cut_options(groups: list[dict], limit: int) -> list[str]:
    """Two ways to fit: A split into 2 packs by group order; B drop groups from the end."""
    total = sum(g["tokens"] for g in groups)
    run, a_at = 0, len(groups)
    for i, g in enumerate(groups):
        if run + g["tokens"] > total / 2 and i > 0:
            a_at = i
            break
        run += g["tokens"]
    first = [g["name"] for g in groups[:a_at]]
    second = [g["name"] for g in groups[a_at:]]
    t1 = sum(g["tokens"] for g in groups[:a_at])
    opts = [f"切法 A：分 2 包各送一輪：--groups {','.join(first)}（約 {t1:,} token）；"
            f"--groups {','.join(second)}（約 {total - t1:,} token）；呼叫數加倍"]
    keep, used, dropped = [], 0, []
    for g in groups:
        if not dropped and used + g["tokens"] <= limit:
            keep.append(g["name"])
            used += g["tokens"]
        else:
            dropped.append(g["name"])
    opts.append(f"切法 B：拿掉 {','.join(dropped) or '無'}：--groups {','.join(keep)}（約 {used:,} token）")
    return opts


def write_log(root: Path, fields: list) -> None:
    d = LOG_DIR or (root / LOG_REL)
    try:
        d.mkdir(parents=True, exist_ok=True)
        with open(d / (datetime.now().strftime("%Y%m%d") + ".log"), "a", encoding="utf-8", newline="\n") as f:
            f.write("\t".join([datetime.now().isoformat(timespec="seconds")] + [str(x) for x in fields]) + "\n")
    except OSError:
        emit("WARN", "花費 log 寫不進")


def write_text(p: Path, text: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    tmp.replace(p)


def message_text(msg: dict) -> str:
    return "".join(b.get("text", "") for b in msg.get("content") or [] if b.get("type") == "text").strip()


def plan_run(args, root: Path, out: Path) -> int:
    try:
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        system, user, angles = load_prompt(PROMPT, args.max_items)
    except (OSError, ValueError) as e:
        emit("FAIL", f"讀不了清單或題目：{e}")
        return 2
    only = [x for x in (args.groups or "").split(",") if x] or None
    if args.angles:
        want = [x for x in args.angles.split(",") if x]
        missing = [x for x in want if x not in angles]
        if missing:
            emit("FAIL", f"題目沒有這些角度：{','.join(missing)}")
            return 1
        angles = {k: angles[k] for k in want}
    try:
        pack, groups = build_pack(root, manifest, only, git_strings(root))
    except OSError as e:
        emit("FAIL", f"組包失敗：{e}")
        return 2
    model = load_model(root, args.tier)
    if model is None:
        emit("FAIL", f"設定 {MODELS_REL} 缺 claude-code.models.{args.tier} 的 model_id 或價格")
        return 1
    for g in groups:
        emit("OK", f"{g['name']}｜{g['label']}｜{len(g['files'])} 檔｜{g['chars']:,} 字｜約 {g['tokens']:,} token"
                   + (f"｜遮罩 {g['redacted']}" if g["redacted"] else "") + (f"｜略過 {len(g['skipped'])}" if g["skipped"] else ""))
        for s in g["skipped"]:
            emit("WARN", f"略過 {s}")
    factor = BATCH_FACTOR if args.mode == "batch" else 1.0
    fixed = est_tokens(system + user)
    pack_tok = est_tokens(pack)
    reqs = {aid: est_tokens(atext) + fixed + pack_tok for aid, atext in angles.items()}
    est = sum(AA.cost(t, args.max_tokens, model["price_in"], model["price_out"], factor) for t in reqs.values())
    safe = est * SAFETY_FACTOR
    biggest = max(reqs.values())
    cap = min(args.max_usd or HARD_MAX_USD, HARD_MAX_USD)
    emit("OK", f"合計 {len(pack):,} 字｜每次輸入約 {biggest:,} token｜等級 {args.tier}（{model['model_id']}）｜"
               f"{args.mode}｜{len(reqs)} 次呼叫｜輸出上限 {args.max_tokens:,}｜估計上限 ${est:.2f}，"
               f"乘 {SAFETY_FACTOR} 為 ${safe:.2f}（上限 ${cap:.2f}，比的是估計值）")
    plan = {"created": datetime.now().isoformat(timespec="seconds"), "tier": args.tier, "model": model["model_id"],
            "mode": args.mode, "max_tokens": args.max_tokens, "angles": list(reqs), "input_tokens_each": reqs,
            "est_usd": round(est, 4), "safety_factor": SAFETY_FACTOR, "safe_usd": round(safe, 4), "cap_usd": cap,
            "groups": [{k: g[k] for k in ("name", "label", "chars", "tokens", "redacted", "skipped", "files")} for g in groups]}
    try:
        write_text(out / "pack.md", pack)
        write_text(out / "plan.json", json.dumps(plan, ensure_ascii=False, indent=1))
    except OSError as e:
        emit("FAIL", f"輸入包寫不進：{e}")
        return 2
    emit("OK", f"輸入包 {out / 'pack.md'}；清單 {out / 'plan.json'}")
    limit = min(args.max_input_tokens, CONTEXT_MAX - args.max_tokens)
    over = biggest > limit
    if over:
        emit("WARN", f"每次輸入約 {biggest:,} token 超過上限 {limit:,}")
        for o in cut_options(groups, limit - fixed - max(est_tokens(a) for a in angles.values())):
            emit("WARN", o)
    if not args.apply:
        emit("SKIP", "乾跑：不送；帶 --apply --max-usd <美元> 才送")
        return 0
    if over:
        emit("STOP", "輸入超過上限，不送")
        return 1
    if not args.max_usd:
        emit("STOP", "--apply 要同時給 --max-usd，不送")
        return 1
    if safe > cap:
        emit("STOP", f"估計 ${est:.2f} 乘 {SAFETY_FACTOR} 為 ${safe:.2f}，超過上限 ${cap:.2f}，不送")
        return 1
    key_path = root / KEY_REL
    if not key_path.is_file():
        emit("STOP", "金鑰檔不在，不送")
        return 1
    # Card L####: the cross-tool monthly cap, against the padded estimate; batch reserves settle on --fetch.
    ok, rid, msg = SL.reserve(root, TOOL, safe, SL.month_cap(root), str(out))
    if not ok:
        emit("STOP", msg)
        return 1
    emit("OK", f"花費帳：{msg}")
    plan["ledger_id"] = rid
    key = AA.read_key(key_path)
    params = {}
    for aid, atext in angles.items():
        p = {"model": model["model_id"], "max_tokens": args.max_tokens, "system": system,
             "messages": [{"role": "user", "content": f"{pack}\n\n---\n{user}\n\n{atext}"}]}
        if args.effort:
            p["output_config"] = {"effort": args.effort}
        params[aid] = p
    try:
        if args.mode == "batch":
            r = AA.request("POST", f"{API_BASE}/messages/batches", key, ANTHROPIC_VERSION,
                           {"requests": [{"custom_id": aid, "params": p} for aid, p in params.items()]}, TIMEOUT_S)
            plan["batch_id"] = r.get("id")
            write_text(out / "plan.json", json.dumps(plan, ensure_ascii=False, indent=1))
            write_log(root, ["submit", plan["batch_id"], model["model_id"], len(params), f"{est:.4f}"])
            emit("OK", f"批次已送：{plan['batch_id']}；之後跑 --fetch {out}")
            return 0
        spent = 0.0
        for aid, p in params.items():
            msg = AA.request("POST", f"{API_BASE}/messages", key, ANTHROPIC_VERSION, p, TIMEOUT_S)
            u = msg.get("usage") or {}
            c = AA.cost(int(u.get("input_tokens", 0)), int(u.get("output_tokens", 0)), model["price_in"], model["price_out"])
            spent += c
            write_text(out / f"result_{aid}.md", message_text(msg) + "\n")
            write_log(root, ["sync", aid, model["model_id"], u.get("input_tokens", 0), u.get("output_tokens", 0), f"{c:.6f}"])
        warn = SL.settle(root, rid, spent)
        if warn:
            emit("WARN", warn)
        emit("OK", f"同步送完 {len(params)} 次；花費 ${spent:.4f}；結果 {out}")
        return 0
    except AA.ApiError as e:
        write_log(root, ["fail", args.mode, model["model_id"], str(e)[:200]])
        emit("FAIL", f"API 失敗：{e}")
        return 2
    except OSError as e:
        emit("FAIL", f"結果寫不進：{e}")
        return 2
    finally:
        key = ""


def fetch(root: Path, out: Path) -> int:
    try:
        plan = json.loads((out / "plan.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        emit("FAIL", f"讀不了 {out / 'plan.json'}：{e}")
        return 1
    bid = plan.get("batch_id")
    if not bid:
        emit("FAIL", "plan.json 沒有 batch_id（還沒送或是同步模式）")
        return 1
    key_path = root / KEY_REL
    if not key_path.is_file():
        emit("STOP", "金鑰檔不在，不取")
        return 1
    key = AA.read_key(key_path)
    model = load_model(root, plan.get("tier", "strong"))
    try:
        b = AA.request("GET", f"{API_BASE}/messages/batches/{bid}", key, ANTHROPIC_VERSION, None, TIMEOUT_S)
        if b.get("processing_status") != "ended" or not b.get("results_url"):
            emit("OK", f"批次 {bid} 狀態 {b.get('processing_status')}；計數 {b.get('request_counts')}；稍後再取")
            return 0
        raw = AA.request_raw("GET", b["results_url"], key, ANTHROPIC_VERSION, None, TIMEOUT_S)
    except AA.ApiError as e:
        emit("FAIL", f"API 失敗：{e}")
        return 2
    finally:
        key = ""
    spent, n = 0.0, 0
    try:
        for ln in raw.decode("utf-8").splitlines():
            if not ln.strip():
                continue
            d = json.loads(ln)
            aid, res = d.get("custom_id", "x"), d.get("result") or {}
            if res.get("type") != "succeeded":
                emit("WARN", f"{aid}：{res.get('type')} {json.dumps(res.get('error'), ensure_ascii=False)[:200]}")
                continue
            msg = res.get("message") or {}
            u = msg.get("usage") or {}
            if model:
                spent += AA.cost(int(u.get("input_tokens", 0)), int(u.get("output_tokens", 0)),
                                 model["price_in"], model["price_out"], BATCH_FACTOR)
            write_text(out / f"result_{re.sub(r'[^A-Za-z0-9_-]', '_', aid)}.md",
                       f"<!-- stop_reason {msg.get('stop_reason')}; usage {json.dumps(u)} -->\n{message_text(msg)}\n")
            n += 1
    except (ValueError, OSError) as e:
        emit("FAIL", f"結果解析或寫入失敗：{e}")
        return 2
    write_log(root, ["fetch", bid, n, f"{spent:.6f}"])
    if model and not plan.get("ledger_settled"):
        warn = SL.settle(root, plan.get("ledger_id", ""), spent)
        if warn:
            emit("WARN", warn)
        else:
            plan["ledger_settled"] = True
            try:
                write_text(out / "plan.json", json.dumps(plan, ensure_ascii=False, indent=1))
            except OSError as e:
                emit("WARN", f"plan.json 寫不進結算記號：{e}")
    emit("OK", f"批次 {bid} 取回 {n} 份；花費約 ${spent:.4f}；結果 {out}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="folder_review.py", description="全夾流程審查：組包、試算（預設乾跑）、送批次、取結果")
    ap.add_argument("--root", help="根目錄；預設由檔案位置往上找")
    ap.add_argument("--out", help=f"輸出夾；預設 {OUT_DEFAULT_REL}/<時刻>")
    ap.add_argument("--groups", help="只組這些組（逗號分隔，名稱見 manifest.json）")
    ap.add_argument("--angles", help="只送這些角度（逗號分隔，見 prompt.md）")
    ap.add_argument("--tier", default="strong", help="型號等級；價格讀設定 claude-code.models.<等級>")
    ap.add_argument("--effort", default="medium", help="output_config.effort；空字串不帶")
    ap.add_argument("--mode", choices=["batch", "sync"], default="batch")
    ap.add_argument("--max-tokens", type=int, default=DEFAULT_MAX_TOKENS, help="每次輸出上限")
    ap.add_argument("--max-items", type=int, default=DEFAULT_MAX_ITEMS, help="每次最多幾條")
    ap.add_argument("--max-input-tokens", type=int, default=DEFAULT_INPUT_TOKENS, help="每次輸入上限（估計值）")
    ap.add_argument("--max-usd", type=float, default=0.0, help=f"這次花費上限；--apply 必填；程式硬上限 {HARD_MAX_USD}")
    ap.add_argument("--apply", action="store_true", help="真的送")
    ap.add_argument("--fetch", metavar="DIR", help="取回這個輸出夾的批次結果")
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:  # argparse exits 2 on bad args; co-04 wants 1
        return 1 if e.code == 2 else (e.code or 0)
    try:
        root = Path(a.root).resolve() if a.root else find_root()
    except FileNotFoundError as e:
        emit("FAIL", str(e))
        return 1

    def absdir(s: str) -> Path:
        p = Path(s)
        if not p.is_absolute():
            p = (Path.cwd() / p).resolve()
            emit("OK", f"轉成絕對路徑：{p}")
        return p
    if a.fetch:
        return fetch(root, absdir(a.fetch))
    out = absdir(a.out) if a.out else root / OUT_DEFAULT_REL / datetime.now().strftime("%Y%m%d-%H%M")
    return plan_run(a, root, out)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
