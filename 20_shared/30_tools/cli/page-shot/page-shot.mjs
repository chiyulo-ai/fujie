// 用途：Save-PageShot.ps1 的截圖核心，經 browser-driver 的 Playwright 驅動 headless Edge；參數驗、搬檔、log 由 ps1 做
// 用法：node page-shot.mjs --url=<網址> --edge=<msedge.exe> --profile=<設定夾> --prefix=<半成品路徑前綴> --width=N --height=N --timeout-ms=N [--wait-selector=<css>] [--wait-gone=<css>] [--wait-ms=N] [--full-page --segment-height=N --overlap=N --max-segments=N]
// 結束碼：0 成，stdout 末行 JSON {total,n,warn,parts}｜2 中途失敗，stdout 末行 JSON {error}
import { loadPlaywright } from "../../components/browser-driver/playwright-entry.mjs";

const SETTLE_MS = 400;
const LAUNCH_ARGS = [
  "--disable-gpu", "--no-first-run", "--no-default-browser-check", "--disable-extensions",
  "--disable-background-networking", "--disable-sync", "--disable-component-update",
  "--hide-scrollbars", "--mute-audio",
];

// 展開內部捲動區（例 review-page 的 main#content），回整頁高度
const EXPAND_JS = `(() => {
  const s = document.createElement('style');
  s.textContent = 'html,body{height:auto!important;min-height:0!important;max-height:none!important;overflow:visible!important}';
  document.head.appendChild(s);
  for (const el of document.querySelectorAll('body *')) {
    const cs = getComputedStyle(el);
    if (/(auto|scroll)/.test(cs.overflowY) && el.scrollHeight > el.clientHeight + 1) {
      el.style.setProperty('overflow', 'visible', 'important');
      el.style.setProperty('height', 'auto', 'important');
      el.style.setProperty('max-height', 'none', 'important');
    }
  }
  return Math.ceil(Math.max(document.documentElement.scrollHeight, document.body ? document.body.scrollHeight : 0));
})()`;
const MEASURE_JS = "Math.ceil(Math.max(document.documentElement.scrollHeight, document.body ? document.body.scrollHeight : 0))";

const opt = Object.fromEntries(process.argv.slice(2).map((a) => {
  const m = /^--([^=]+)(?:=(.*))?$/.exec(a);
  return m ? [m[1], m[2] ?? true] : [a, true];
}));
const num = (k) => Number.parseInt(opt[k], 10);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const done = (code, obj) => { process.stdout.write(JSON.stringify(obj) + "\n"); process.exitCode = code; };

async function shoot(page) {
  const width = num("width");
  const parts = [];
  if (!opt["full-page"]) {
    const p = `${opt.prefix}.part.png`;
    await page.screenshot({ path: p });
    return { total: num("height"), n: 1, warn: "", parts: [p] };
  }
  await page.evaluate("document.fonts ? document.fonts.ready.then(() => 1) : 1");
  await sleep(SETTLE_MS);
  const segH = num("segment-height");
  const step = segH - num("overlap");
  const cap = segH + step * (num("max-segments") - 1);
  let total = await page.evaluate(EXPAND_JS);
  let warn = "";
  if (total > cap) {
    warn = `整頁高 ${total} 逾 -SegmentHeight、-Overlap、-MaxSegments 可截高 ${cap}，只截前 ${cap}`;
    total = cap;
  }
  total = Math.max(total, 1);
  await page.setViewportSize({ width, height: total });
  await sleep(SETTLE_MS);
  const re = await page.evaluate(MEASURE_JS);
  if (re > total && re <= cap) {
    total = re;
    await page.setViewportSize({ width, height: total });
    await sleep(SETTLE_MS);
  }
  // 段間重疊 -Overlap：跨段邊界的字行在次段完整出現
  const n = 1 + Math.ceil(Math.max(0, total - segH) / step);
  for (let i = 0; i < n; i++) {
    const y = i * step;
    const p = `${opt.prefix}-${String(i + 1).padStart(2, "0")}.part.png`;
    await page.screenshot({ path: p, fullPage: true, clip: { x: 0, y, width, height: Math.min(segH, total - y) } });
    parts.push(p);
  }
  return { total, n, warn, parts };
}

// 等資料載入：先等 --wait-selector 出現，再等 --wait-gone 消失，最後固定等 --wait-ms；都沒帶就不等（原行為）
// 等待上限留 WAIT_MARGIN_MS 給總逾時，才回得出是哪個條件沒等到
const WAIT_MARGIN_MS = 3000;
async function waitReady(page, leftMs) {
  const deadline = Date.now() + leftMs - WAIT_MARGIN_MS;
  const limit = () => Math.max(500, deadline - Date.now());
  const sel = typeof opt["wait-selector"] === "string" ? opt["wait-selector"] : "";
  const gone = typeof opt["wait-gone"] === "string" ? opt["wait-gone"] : "";
  if (sel) {
    try { await page.waitForSelector(sel, { state: "attached", timeout: limit() }); }
    catch { throw new Error(`等待逾時：-WaitSelector ${sel} 沒出現`); }
  }
  if (gone) {
    try { await page.waitForFunction((s) => !document.querySelector(s), gone, { timeout: limit() }); }
    catch { throw new Error(`等待逾時：-WaitGone ${gone} 沒消失`); }
  }
  const ms = num("wait-ms");
  if (ms > 0) await sleep(ms);
}

async function main() {
  const pw = await loadPlaywright();
  if (!pw) return done(2, { error: "找不到 playwright（browser-driver\\node_modules）" });
  const timeoutMs = num("timeout-ms");
  let ctx = null;
  let timedOut = false;
  // Wait budget counts from the same start as the total timer, launch time included (card L####)
  const t0 = Date.now();
  const timer = setTimeout(() => {
    timedOut = true;
    done(2, { error: "timeout" });
    (ctx ? ctx.close() : Promise.resolve()).finally(() => process.exit(2));
  }, timeoutMs);
  try {
    // Test-only: simulate a slow Edge launch (card L####)
    const delay = Number.parseInt(process.env.PAGE_SHOT_TEST_LAUNCH_DELAY_MS ?? "0", 10);
    if (delay > 0) await sleep(delay);
    ctx = await pw.chromium.launchPersistentContext(opt.profile, {
      executablePath: opt.edge, headless: true, args: LAUNCH_ARGS,
      viewport: { width: num("width"), height: num("height") }, deviceScaleFactor: 1, timeout: timeoutMs,
    });
    const page = ctx.pages()[0] ?? await ctx.newPage();
    await page.goto(opt.url, { waitUntil: "load", timeout: timeoutMs });
    await waitReady(page, timeoutMs - (Date.now() - t0));
    const result = await shoot(page);
    if (!timedOut) done(0, result);
  } catch (e) {
    if (!timedOut) done(2, { error: String(e?.message ?? e).split("\n")[0] });
  } finally {
    clearTimeout(timer);
    if (ctx) await ctx.close().catch(() => {});
  }
}

await main();
