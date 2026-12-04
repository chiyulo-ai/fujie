// 卡 487：headless Edge 須停用分頁登記（msWindowTabManagerPublic），長駐（--remote-debugging-port）者收尾函式內先 Browser.close 再殺
// 否則強殺後 Windows Alt+Tab 留空白殘影。跑法：node tests/edge-alttab.test.mjs 或 node --test
// 結束碼：0 全過｜1 有不過（含自測反例未擋、必掃檔未掃到）
// 掃根目錄下 .mjs/.js/.cjs/.py（排 node_modules、90_archive、90_trash、scratch、帳密夾、公司與個人夾、本檔同名副本）；先跑內建反例自測
// 根目錄＝本檔往上找同時有 10_rulebook 與 20_shared 的夾
import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import os from "node:os";
const SELF = import.meta.filename;
function findRoot(start) {
  for (let d = start; ; d = path.dirname(d)) {
    if (fs.existsSync(path.join(d, "10_rulebook")) && fs.existsSync(path.join(d, "20_shared"))) return d;
    if (path.dirname(d) === d) return path.resolve(start, "..", "..", "..", "..", "..");
  }
}
const SITE = findRoot(import.meta.dirname);
const ROOTS = [SITE];
const SKIP = new Set(["node_modules", ".git", "__pycache__", "90_archive", "90_trash", "_draft_v1", "40_identity",
  "10_company", "20_personal", ".venv", "venv", "vendor", "vendor_py", "scratch"]);
const EXT = new Set([".mjs", ".js", ".cjs", ".py"]);
const FLAG = "msWindowTabManagerPublic";
const OTHER = /soffice|libreoffice/i;
// 須掃到的檔（防掃描漏）
// 搬新夾後只保證本包的檔在；專案檔（e2e_qonly.mjs、v2_regression.mjs、build_packs.py 等）由各專案包搬入，不列必掃
const MUST = ["mic.test.mjs"];

// 字串、註解換空白（保長度），回 { code, str }：str[i]=1 表字串內
function strip(src, py) {
  const out = src.split(""), str = new Uint8Array(src.length);
  let i = 0;
  const blank = (a, b, isStr) => { for (let k = a; k < b; k++) { if (out[k] !== "\n") out[k] = " "; if (isStr) str[k] = 1; } };
  while (i < src.length) {
    const c = src[i], n2 = src.slice(i, i + 2), n3 = src.slice(i, i + 3);
    if (py && c === "#") { const e = src.indexOf("\n", i); blank(i, e < 0 ? src.length : e); i = e < 0 ? src.length : e; continue; }
    if (!py && n2 === "//") { const e = src.indexOf("\n", i); blank(i, e < 0 ? src.length : e); i = e < 0 ? src.length : e; continue; }
    if (!py && n2 === "/*") { const e = src.indexOf("*/", i + 2); const end = e < 0 ? src.length : e + 2; blank(i, end); i = end; continue; }
    if (py && (n3 === '"""' || n3 === "'''")) { const e = src.indexOf(n3, i + 3); const end = e < 0 ? src.length : e + 3; blank(i + 3, end - 3, true); i = end; continue; }
    if (c === '"' || c === "'" || (!py && c === "`")) {
      let k = i + 1;
      while (k < src.length && src[k] !== c && (c === "`" || src[k] !== "\n")) k += src[k] === "\\" ? 2 : 1;
      blank(i + 1, k, true); i = k + 1; continue;
    }
    i++;
  }
  return { code: out.join(""), str };
}

// 括號配對：回每個開括號 [open, close, ch, parent]
function groups(code) {
  const st = [], all = [], OPEN = "([{", CLOSE = ")]}";
  for (let i = 0; i < code.length; i++) {
    const c = code[i];
    if (OPEN.includes(c)) { const g = { open: i, close: code.length, ch: c, parent: st.at(-1) || null }; st.push(g); all.push(g); }
    else if (CLOSE.includes(c) && st.length) st.pop().close = i;
  }
  return all;
}
const enclosing = (gs, pos, ch) => gs.filter(g => g.open < pos && pos < g.close && (!ch || g.ch === ch)).sort((a, b) => b.open - a.open);
const lineOf = (src, pos) => src.slice(0, pos).split("\n").length;

function checkText(src, ext) {
  const py = ext === ".py", res = [];
  const { code, str } = strip(src, py), gs = groups(code);
  const seen = new Set();
  for (let at = src.indexOf("--headless"); at >= 0; at = src.indexOf("--headless", at + 1)) {
    if (!str[at]) continue; // 只認字串內
    const encl = enclosing(gs, at).filter(g => g.ch !== "{");
    if (!encl.length) continue; // 不在呼叫或陣列內（說明字串）
    let top = encl[0]; while (top.parent && top.parent.ch !== "{") top = top.parent;
    if (seen.has(top.open)) continue; seen.add(top.open);
    const args = src.slice(top.open, top.close + 1), ln = lineOf(src, at);
    if (OTHER.test(args) || OTHER.test(src.slice(Math.max(0, top.open - 40), top.open))) continue; // 非瀏覽器的 --headless（LibreOffice）
    res.push([`第 ${ln} 行 headless 啟動帶 ${FLAG}`, args.includes(FLAG)]);
    if (py || !args.includes("--remote-debugging-port")) continue;
    // 長駐：找行程變數、別名、殺點；殺點所在收尾區塊須含 Browser.close
    const m = code.slice(Math.max(0, top.open - 120), top.open).match(/([\w$.]+)\s*=\s*(?:await\s+)?[\w$.]+\s*$/);
    if (!m) { res.push([`第 ${ln} 行 長駐 Edge 認出行程變數`, false]); continue; }
    const v = m[1], names = [v];
    for (const a of code.matchAll(new RegExp(`(?:const|let|var)\\s+([\\w$]+)\\s*=\\s*${v.replace(/[$.]/g, "\\$&")}\\s*[;\\n]`, "g"))) names.push(a[1]);
    const kills = [];
    for (const nm of names) {
      const e = nm.replace(/[$.]/g, "\\$&");
      for (const k of code.matchAll(new RegExp(`(?<![\\w$.])${e}\\.kill\\(`, "g"))) kills.push(k.index);
      for (const k of code.matchAll(new RegExp(`(?<![\\w$.])${e}\\.pid\\b`, "g"))) {
        const ls = src.lastIndexOf("\n", k.index) + 1, le = src.indexOf("\n", k.index);
        if (src.slice(ls, le < 0 ? src.length : le).includes("taskkill")) kills.push(k.index);
      }
    }
    if (!kills.length) { res.push([`第 ${ln} 行 長駐 Edge 有收尾殺行程`, false]); continue; }
    for (const k of kills) {
      const blocks = enclosing(gs, k, "{");
      const head = b => code.slice(Math.max(0, b.open - 160), b.open).replace(/\s+$/, "");
      const blk = blocks.find(b => /(finally|=>|\bfunction\b[^{;]*\))$/.test(head(b)));
      const ok = !!blk && src.slice(blk.open, blk.close).includes("Browser.close");
      res.push([`第 ${lineOf(src, k)} 行 殺 Edge 所在收尾區塊先 Browser.close`, ok]);
    }
  }
  return res;
}

// 反例自測：漏旗標、多行參數漏旗標、Browser.close 不在收尾區塊、py 漏旗標須 FAIL；正例須 PASS
const allOk = r => r.length > 0 && r.every(x => x[1]);
const cases = [
  ["反例 js 漏旗標", ".mjs", false, `const edge = spawn(EDGE, ["--headless=new", "about:blank"]);`],
  ["反例 js 多行參數漏旗標", ".mjs", false, `const edge = spawn(EDGE, [\n  "--headless=new",\n  "--disable-features=Translate",\n  "about:blank",\n]);`],
  ["反例 js Browser.close 只在收尾外", ".mjs", false, `const edge = spawn(EDGE, ["--headless=new", "--disable-features=${FLAG}", "--remote-debugging-port=0"]);\nawait cdp("Browser.close");\ntry { x(); } finally {\n  edge.kill();\n}`],
  ["反例 js 長駐無殺點", ".mjs", false, `const edge = spawn(EDGE, ["--headless=new", "--disable-features=${FLAG}", "--remote-debugging-port=0"]);\nawait cdp("Browser.close");`],
  ["反例 js 別名殺點無 Browser.close", ".mjs", false, `_c = spawn(chrome, [\n "--headless=new", "--disable-features=${FLAG}", \`--remote-debugging-port=\${P}\`]);\nasync function closePage() {\n  if (_c) { const p = _c;\n    p.kill(); }\n}`],
  ["反例 py 漏旗標", ".py", false, `subprocess.run([EDGE, "--headless",\n    "--print-to-pdf=x", url], check=True)`],
  ["正例 js 收尾 finally 先 Browser.close", ".mjs", true, `const edge = spawn(EDGE, ["--headless=new", "--disable-features=${FLAG}", "--remote-debugging-port=0"]);\ntry { x(); } finally {\n  ws.send(JSON.stringify({ method: "Browser.close" }));\n  edge.kill();\n  spawn("taskkill", ["/PID", String(edge.pid), "/T", "/F"]);\n}`],
  ["正例 js 別名殺點在收尾函式", ".mjs", true, `_c = spawn(chrome, [\n "--headless=new", "--disable-features=Translate,${FLAG}", \`--remote-debugging-port=\${P}\`]);\nasync function closePage() {\n  if (_c) { const p = _c;\n    send("Browser.close");\n    p.kill(); }\n}`],
  // L####：lighthouse 以 --chrome-flags 傳 headless，曾漏旗標（my-site lighthouse.mjs:25）
  ["反例 js lighthouse chrome-flags 漏旗標", ".mjs", false, `execFileSync('npx', ['--yes', 'lighthouse@12', url, '--chrome-flags=--headless=new', '--quiet'], { shell: true });`],
  ["正例 js lighthouse chrome-flags 帶旗標", ".mjs", true, `execFileSync('npx', ['--yes', 'lighthouse@12', url, '--chrome-flags="--headless=new --disable-features=${FLAG}"', '--quiet'], { shell: true });`],
  ["正例 py 帶旗標", ".py", true,`# --headless 說明\nsubprocess.run([EDGE, "--headless", "--disable-features=${FLAG}",\n    "--print-to-pdf=x"], check=True)`],
];
for (const [name, ext, want, src] of cases) test(`自測 ${name}`, () => assert.equal(allOk(checkText(src, ext)), want));
// LibreOffice 的 --headless 不算瀏覽器啟動：須 0 筆檢查項
const others = [
  ["py soffice 陣列", ".py", `cmd = [\n    "soffice",\n    "--headless",\n    "--convert-to", "pdf"]`],
  ["py run_soffice 呼叫", ".py", `run_soffice(\n    ["--headless", "--terminate_after_init"])`],
];
for (const [name, ext, src] of others) test(`自測 略過 ${name}`, () => assert.equal(checkText(src, ext).length, 0));

// 實掃
function listFiles(roots) {
  const files = [];
  (function walk(ds) {
    for (const d of ds) for (const e of fs.readdirSync(d, { withFileTypes: true })) {
      if (SKIP.has(e.name)) continue;
      const p = path.join(d, e.name);
      // 本檔與副本含反例字串，以檔名排除
      if (e.isDirectory()) walk([p]); else if (EXT.has(path.extname(e.name)) && e.name !== path.basename(SELF)) files.push(p);
    }
  })(roots);
  return files;
}
// L####：scratch 內的本檔副本含反例字串，曾被實掃成 42 筆假失敗
test("自測 實掃略過 scratch 夾與本檔同名副本", () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "edge-alttab-"));
  try {
    const sc = path.join(tmp, "20_shared", "20_work", "scratch", "L9999");
    const keep = path.join(tmp, "20_shared", "30_tools", "keep.mjs");
    fs.mkdirSync(sc, { recursive: true });
    fs.mkdirSync(path.dirname(keep), { recursive: true });
    fs.writeFileSync(path.join(sc, "copy.mjs"), "", "utf8");
    fs.writeFileSync(keep, "", "utf8");
    fs.writeFileSync(path.join(path.dirname(keep), path.basename(SELF)), "", "utf8");
    assert.deepEqual(listFiles([tmp]), [keep]);
  } finally { fs.rmSync(tmp, { recursive: true, force: true }); }
});
const files = listFiles(ROOTS);
const hit = new Set();
for (const f of files) {
  const r = checkText(fs.readFileSync(f, "utf8"), path.extname(f));
  if (!r.length) continue;
  hit.add(path.basename(f));
  const rel = path.relative(SITE, f);
  for (const [k, v] of r) test(`${rel}：${k}`, () => assert.ok(v));
}
for (const m of MUST) test(`掃到 ${m}`, () => assert.ok(hit.has(m)));
