// 用途：browser-driver 函式庫與 CLI：經 CDP 驅動 AI 專屬 Chrome。
// 結束碼：CLI 0 成功｜非 0 失敗（庫：無）
// helpers.js — browser-driver 的 Node ESM 函式庫：經 CDP 驅動 AI 專屬 Chrome（`20_shared\40_identity\20_AI帳號\ai-chrome`；帳密夾未搬入前不存在）。
// 播放器路徑：見 playwright-entry.mjs（2026-10-23 起為本零件自帶 node_modules\playwright；可用 DSH_PLAYWRIGHT_ENTRY 覆寫）。
// 逾時 30s、重試上限 3 次為預設。結果一律寫檔到 runtime\social\，禁止管線捕捉子程序輸出。
//
// 用法（庫）：import { connect, openPage, goto, click, fill, ... } from '<相對路徑>/20_shared/30_tools/components/browser-driver/helpers.js'
// 用法（CLI）：node helpers.js <probe|pages|title|content|text|shot|table> [args]
import { mkdirSync, writeFileSync, readdirSync, statSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { loadPlaywright, PLAYWRIGHT_ENTRY } from './playwright-entry.mjs'
// 這裡原本 import `./vision.js`（識圖）。2026-09-15 移除：零件是地基，不得知道樓上住誰
// （舊夾規章「分類與放處」）——而「截圖再送 AI 看」必須知道 `dsc-agent` 在哪。
// 該組合在舊站 `50_共用\20_skills\social-poster\scripts\see.mjs`（上線後 `90_封存\v1\` 同路徑），呼叫端改從那裡取 `see()`。

export const CDP_URL = process.env.DSH_CHROME_CDP || 'http://127.0.0.1:9222'
// 根目錄：由本檔位置往上找同時有 10_rulebook 與 20_shared 的夾；找不到用往上 4 層
const ROOT = (() => {
  const here = path.dirname(fileURLToPath(import.meta.url))
  for (let d = here; ; d = path.dirname(d)) {
    try { statSync(path.join(d, '10_rulebook')); statSync(path.join(d, '20_shared')); return d } catch { }
    if (path.dirname(d) === d) return path.resolve(here, '..', '..', '..', '..')
  }
})()
export const DATA_DIR = process.env.DSH_CHROME_DATA || path.join(ROOT, '20_shared', '40_identity', '20_AI帳號', 'ai-chrome', 'runtime', 'social')
export const RESULTS_DIR = path.join(DATA_DIR, 'results')
export const SHOTS_DIR = path.join(DATA_DIR, 'shots')
export const DOWNLOADS_DIR = path.join(DATA_DIR, 'downloads')
export const TMP_DIR = path.join(DATA_DIR, 'tmp')

// playwright 進入點：2026-09-15 起由 `playwright-entry.mjs` 單一提供（原本同一份清單抄在本檔、
// `ds-driver\driver.mjs`、`30_AI\40_beggarai\agent.mjs` 三處，且三處都還列著一條已不存在的候選）。
// 本檔是模組頂層載入——載不到就整支不能用，所以這裡**硬失敗**（`loadPlaywright()` 本身是軟失敗）。
const _pw = await loadPlaywright()
if (!_pw) throw new Error(`[browser-driver] 找不到 playwright：${PLAYWRIGHT_ENTRY}（可用 DSH_PLAYWRIGHT_ENTRY 覆寫）`)
const { chromium } = _pw

export const DEFAULTS = { timeout: 30000, retries: 3, retryDelayMs: 1000 }

/** 建立資料目錄（results/shots/downloads/tmp）。 */
export function ensureDirs() {
  for (const dir of [RESULTS_DIR, SHOTS_DIR, DOWNLOADS_DIR, TMP_DIR]) mkdirSync(dir, { recursive: true })
}

/** yyyy-MM-ddTHH-mm-ss 時間戳（檔名用）。 */
export function timestamp() {
  return new Date().toISOString().replace(/[:.]/g, '-').slice(0, 19)
}

export function sleep(ms) {
  return new Promise(resolve => setTimeout(resolve, ms))
}

/**
 * 重試包裝：失敗最多重試 retries 次，失敗訊息原始回報。
 * @param {() => Promise<unknown>} fn
 * @param {{ retries?: number, delayMs?: number, label?: string }} [options]
 */
export async function withRetry(fn, { retries = DEFAULTS.retries, delayMs = DEFAULTS.retryDelayMs, label = '操作' } = {}) {
  let lastError
  for (let attempt = 1; attempt <= retries; attempt++) {
    try {
      return await fn()
    } catch (error) {
      lastError = error
      if (attempt < retries) {
        process.stderr.write(`[helpers] ${label} 第 ${attempt}/${retries} 次失敗：${error.message}\n`)
        await sleep(delayMs)
      }
    }
  }
  throw lastError
}

/** 連上 CDP（chromium.connectOverCDP），預設重試 3 次、間隔 2s。 */
export function connect(cdpUrl = CDP_URL, { retries = DEFAULTS.retries, delayMs = 2000 } = {}) {
  return withRetry(() => chromium.connectOverCDP(cdpUrl), { retries, delayMs, label: `連線 ${cdpUrl}` })
}

/** 連線探測：回 { cdpUrl, browser 版本, pages }。 */
export async function probe(cdpUrl = CDP_URL) {
  const browser = await connect(cdpUrl)
  return { cdpUrl, browser: browser.version(), pages: await listPages(browser) }
}

async function safeTitle(page) {
  try { return await page.title() } catch { return '' }
}

/** 開新分頁（使用既有預設 context）；給 url 則一併 goto。 */
export async function openPage(browser, { url, waitUntil = 'domcontentloaded', timeout = DEFAULTS.timeout } = {}) {
  const context = browser.contexts()[0] || await browser.newContext()
  const page = await context.newPage()
  if (url) await page.goto(url, { waitUntil, timeout })
  return page
}

/** 列出所有分頁 { url, title, closed }。 */
export async function listPages(browser) {
  const out = []
  for (const context of browser.contexts()) {
    for (const page of context.pages()) {
      out.push({ url: page.url(), title: await safeTitle(page), closed: page.isClosed() })
    }
  }
  return out
}

/** 依 url/title 子字串找分頁；index 為符合清單中的序位（預設 0）。 */
export async function findPage(browser, { url, title, index = 0 } = {}) {
  const found = []
  for (const context of browser.contexts()) {
    for (const page of context.pages()) {
      if (page.isClosed()) continue
      const u = page.url()
      const t = await safeTitle(page)
      if (url && !u.includes(url)) continue
      if (title && !t.includes(title)) continue
      found.push(page)
    }
  }
  if (!found[index]) throw new Error(`找不到符合條件分頁（url=${url} title=${title}），共 ${found.length} 個，要求 index=${index}`)
  return found[index]
}

/** 關閉分頁：依 url/title 子字串；可關全部（keep 為子字串保留清單），回報關閉數。 */
export async function closePages(browser, { url, title, all = false, keep = null } = {}) {
  let closed = 0
  const keepList = (keep || []).filter(Boolean)
  const isKept = (u, t) => keepList.some(k => u.includes(k) || t.includes(k))
  for (const context of browser.contexts()) {
    for (const page of context.pages()) {
      if (page.isClosed()) continue
      const u = page.url()
      const t = await safeTitle(page)
      let match = all
      if (url && u.includes(url)) match = true
      if (title && t.includes(title)) match = true
      if (!match) continue
      if (isKept(u, t)) continue
      try { await page.close() } catch { /* 忽略單頁關閉失敗 */ }
      closed++
    }
  }
  return { closed }
}

/** 開頁，逾時 30s、重試 3 次。 */
export function goto(page, url, { timeout = DEFAULTS.timeout, retries = DEFAULTS.retries, waitUntil = 'domcontentloaded' } = {}) {
  return withRetry(() => page.goto(url, { timeout, waitUntil }), { retries, label: `開啟 ${url}` })
}

/** waitForSelector 包裝（預設 30s、visible）。 */
export function waitFor(page, selector, { timeout = DEFAULTS.timeout, state = 'visible' } = {}) {
  return page.waitForSelector(selector, { timeout, state })
}

/** 點擊選擇器：等待＋重試 3 次。 */
export function click(page, selector, { timeout = DEFAULTS.timeout, retries = DEFAULTS.retries } = {}) {
  return withRetry(async () => {
    await page.waitForSelector(selector, { timeout, state: 'visible' })
    await page.click(selector, { timeout })
  }, { retries, label: `點擊 ${selector}` })
}

/** 文字定位點擊（getByText，選擇器失效時用）。 */
export function clickText(page, text, { timeout = DEFAULTS.timeout, retries = DEFAULTS.retries, exact = false } = {}) {
  return withRetry(async () => {
    const locator = page.getByText(text, { exact }).first()
    await locator.waitFor({ timeout, state: 'visible' })
    await locator.click({ timeout })
  }, { retries, label: `點擊文字「${text}」` })
}

/** 填寫輸入框。 */
export function fill(page, selector, value, { timeout = DEFAULTS.timeout, retries = DEFAULTS.retries } = {}) {
  return withRetry(async () => {
    await page.waitForSelector(selector, { timeout })
    await page.fill(selector, value, { timeout })
  }, { retries, label: `填寫 ${selector}` })
}

/** 下拉選單（values 為字串或陣列）。 */
export function selectOption(page, selector, values, { timeout = DEFAULTS.timeout, retries = DEFAULTS.retries } = {}) {
  return withRetry(async () => {
    await page.waitForSelector(selector, { timeout })
    await page.selectOption(selector, values, { timeout })
  }, { retries, label: `選取 ${selector}` })
}

/** 勾選核取方塊。 */
export function check(page, selector, { timeout = DEFAULTS.timeout, retries = DEFAULTS.retries } = {}) {
  return withRetry(async () => {
    await page.waitForSelector(selector, { timeout })
    await page.check(selector, { timeout })
  }, { retries, label: `勾選 ${selector}` })
}

/** 取消勾選核取方塊。 */
export function uncheck(page, selector, { timeout = DEFAULTS.timeout, retries = DEFAULTS.retries } = {}) {
  return withRetry(async () => {
    await page.waitForSelector(selector, { timeout })
    await page.uncheck(selector, { timeout })
  }, { retries, label: `取消勾選 ${selector}` })
}

/** 上傳檔案（files：路徑字串或陣列）。 */
export function setInputFiles(page, selector, files, { timeout = DEFAULTS.timeout, retries = DEFAULTS.retries } = {}) {
  return withRetry(async () => {
    await page.waitForSelector(selector, { timeout })
    await page.setInputFiles(selector, files, { timeout })
  }, { retries, label: `上傳至 ${selector}` })
}

/** 鍵盤快捷（如 'Control+S'、'Enter'、'Escape'）。 */
export function pressKeys(page, keys) {
  return page.keyboard.press(keys)
}

/** 隨機人為延遲（模擬真人節奏，防機械式操作特徵）。 */
export function randomDelay(minMs = 800, maxMs = 2500) {
  return sleep(minMs + Math.random() * (maxMs - minMs))
}

/** 逐字輸入（真人打字節奏；支援 input/textarea/contenteditable）。用 focus+pressSequentially，避開 overlay 攔截。 */
export async function humanType(page, selector, text, { cpm = 300, timeout = DEFAULTS.timeout } = {}) {
  const target = typeof selector === 'string' ? page.locator(selector).first() : selector.first()
  await target.waitFor({ timeout, state: 'visible' })
  for (const ch of String(text)) {
    await target.pressSequentially(ch, { delay: Math.round(60000 / cpm * (0.5 + Math.random())) })
  }
}

/** 等待頁面出現指定文字（驗證成功提示／貼文出現）。 */
export function waitForText(page, text, { timeout = DEFAULTS.timeout } = {}) {
  return page.getByText(text, { exact: false }).first().waitFor({ timeout })
}

/** iframe 定位：回 frameLocator，續用 .locator(...) 操作。 */
export function frame(page, frameSelector) {
  return page.frameLocator(frameSelector)
}

/** 頁面原始碼（HTML 字串）。 */
export function content(page) {
  return page.content()
}

/** 元素內文（等待後抓取）。 */
export async function innerText(page, selector, { timeout = DEFAULTS.timeout } = {}) {
  await page.waitForSelector(selector, { timeout })
  return page.innerText(selector, { timeout })
}

/** 頁面內執行任意函式（回傳可序列化值）。 */
export function evaluate(page, pageFunction, arg) {
  return page.evaluate(pageFunction, arg)
}

/** 截圖存 shots\，檔名加時間戳；回傳路徑。 */
export async function screenshot(page, name, { fullPage = false, dir = SHOTS_DIR } = {}) {
  ensureDirs()
  const safe = String(name).replace(/[^\w.-]+/g, '_')
  const file = path.join(dir, `${timestamp()}-${safe}.png`)
  await page.screenshot({ path: file, fullPage })
  process.stderr.write(`[helpers] 截圖已存：${file}\n`)
  return file
}

/** 設定下載目錄（CDP Browser.setDownloadBehavior）。 */
export async function setDownloadDir(page, dir = DOWNLOADS_DIR) {
  ensureDirs()
  const client = await page.context().newCDPSession(page)
  await client.send('Browser.setDownloadBehavior', { behavior: 'allow', downloadPath: dir, eventsEnabled: true })
  return dir
}

/** 列目錄現有檔（供 waitForDownload 的 known 快照）。 */
export function listFiles(dir = DOWNLOADS_DIR) {
  ensureDirs()
  return new Set(readdirSync(dir))
}

/** 等新下載檔出現（跳過 .crdownload 暫存），回傳路徑；逾時拋原始錯誤。 */
export async function waitForDownload(dir = DOWNLOADS_DIR, { timeoutMs = 60000, known = null } = {}) {
  ensureDirs()
  const before = known || new Set(readdirSync(dir))
  const deadline = Date.now() + timeoutMs
  while (Date.now() < deadline) {
    for (const name of readdirSync(dir)) {
      if (before.has(name)) continue
      if (name.endsWith('.crdownload') || name.endsWith('.tmp')) continue
      const full = path.join(dir, name)
      try {
        if (statSync(full).isFile()) return full
      } catch { /* 檔案可能正在建立，續等 */ }
    }
    await sleep(500)
  }
  throw new Error(`下載等待逾時 ${timeoutMs}ms（目錄 ${dir}）`)
}

/** 表格 → { headers: string[], rows: object[] }。 */
export async function tableToJSON(page, selector, { timeout = DEFAULTS.timeout } = {}) {
  await page.waitForSelector(selector, { timeout })
  return page.$eval(selector, table => {
    const text = cell => (cell.textContent || '').trim()
    const headers = []
    const thead = table.querySelector('thead')
    const firstRow = table.querySelector('tr')
    const headerRow = (thead && thead.querySelector('tr')) || firstRow
    if (headerRow) for (const cell of headerRow.querySelectorAll('th, td')) headers.push(text(cell))
    const rows = []
    const body = table.querySelector('tbody') || table
    for (const tr of body.querySelectorAll('tr')) {
      if (headerRow && tr === headerRow) continue
      const cells = [...tr.querySelectorAll('th, td')].map(text)
      if (cells.length === 0) continue
      if (headers.length > 0) {
        const obj = {}
        headers.forEach((h, i) => { obj[h || `col${i + 1}`] = cells[i] === undefined ? '' : cells[i] })
        rows.push(obj)
      } else {
        rows.push(cells)
      }
    }
    return { headers, rows }
  })
}

/** { headers, rows } → CSV 字串。 */
export function jsonToCSV({ headers, rows }) {
  const esc = value => {
    const s = String(value === undefined || value === null ? '' : value)
    return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s
  }
  const lines = [headers.map(esc).join(',')]
  for (const row of rows) {
    const cells = Array.isArray(row) ? row : headers.map(h => row[h])
    lines.push(cells.map(esc).join(','))
  }
  return lines.join('\n')
}

/** 表格 → CSV 字串（先 tableToJSON 再轉）。 */
export async function tableToCSV(page, selector, { timeout = DEFAULTS.timeout } = {}) {
  return jsonToCSV(await tableToJSON(page, selector, { timeout }))
}

/** 存 JSON 到 results\，檔名加時間戳；回傳路徑。 */
export function saveJSON(data, name, { dir = RESULTS_DIR } = {}) {
  ensureDirs()
  const file = path.join(dir, `${timestamp()}-${String(name).replace(/[^\w.-]+/g, '_')}.json`)
  writeFileSync(file, JSON.stringify(data, null, 2), 'utf8')
  process.stderr.write(`[helpers] 已存：${file}\n`)
  return file
}

/** 存文字檔到 results\，檔名加時間戳；回傳路徑。 */
export function saveText(text, name, { dir = RESULTS_DIR, ext = 'txt' } = {}) {
  ensureDirs()
  const file = path.join(dir, `${timestamp()}-${String(name).replace(/[^\w.-]+/g, '_')}.${ext}`)
  writeFileSync(file, text, 'utf8')
  process.stderr.write(`[helpers] 已存：${file}\n`)
  return file
}

/** 存 CSV 到 results\；回傳路徑。 */
export function saveCSV(csv, name, { dir = RESULTS_DIR } = {}) {
  return saveText(csv, name, { dir, ext: 'csv' })
}

const isMain = process.argv[1]
  && path.resolve(process.argv[1]).toLowerCase() === path.resolve(fileURLToPath(import.meta.url)).toLowerCase()

async function cli() {
  ensureDirs()
  const [cmd, ...args] = process.argv.slice(2)
  const browser = await connect()
  try {
    switch (cmd) {
      case 'probe': {
        const info = await probe()
        console.log(JSON.stringify(info, null, 2))
        saveJSON(info, 'probe')
        break
      }
      case 'pages': {
        const pages = await listPages(browser)
        console.log(JSON.stringify(pages, null, 2))
        saveJSON(pages, 'pages')
        break
      }
      case 'close': {
        // close [--url 子字串|--title 子字串|--all] [--keep 子字串]（--keep 可多次）
        const u = args.findIndex(a => a === '--url')
        const uVal = u !== -1 ? args[u + 1] : undefined
        const t = args.findIndex(a => a === '--title')
        const tVal = t !== -1 ? args[t + 1] : undefined
        const all = args.includes('--all')
        const keeps = []
        args.forEach((a, i) => { if (a === '--keep') keeps.push(args[i + 1]) })
        const res = await closePages(browser, { url: uVal, title: tVal, all, keep: keeps })
        console.log(JSON.stringify(res, null, 2))
        saveJSON(res, 'close')
        break
      }
      case 'title': {
        const [url] = args
        const page = await openPage(browser, { url })
        await sleep(1500)
        const title = await page.title()
        console.log(`TITLE: ${title}`)
        saveJSON({ url, title }, 'title')
        break
      }
      case 'content': {
        const [url, name = 'content'] = args
        const page = await openPage(browser, { url })
        const html = await content(page)
        console.log(`LENGTH: ${html.length}`)
        saveText(html, name, { ext: 'html' })
        break
      }
      case 'text': {
        const [url, selector] = args
        const page = await openPage(browser, { url })
        const text = await innerText(page, selector)
        console.log(text)
        saveText(text, 'innerText')
        break
      }
      case 'shot': {
        const [url, name = 'page'] = args
        const page = await openPage(browser, { url })
        await sleep(1500)
        console.log(await screenshot(page, name))
        break
      }
      case 'table': {
        const [url, selector, name = 'table'] = args
        const page = await openPage(browser, { url })
        const data = await tableToJSON(page, selector)
        console.log(JSON.stringify(data, null, 2))
        saveJSON(data, name)
        saveCSV(jsonToCSV(data), name)
        break
      }
      default:
        console.error('用法：node helpers.js <probe|pages|title <url>|content <url> [name]|text <url> <selector>|shot <url> [name]|table <url> <selector> [name]>')
        process.exitCode = 2
    }
  } finally {
    await browser.close()
  }
}

if (isMain) {
  cli().catch(error => {
    console.error(`[helpers] 失敗：${error && error.stack ? error.stack : String(error)}`)
    process.exit(1)
  })
}
