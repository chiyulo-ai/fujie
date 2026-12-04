// 用途：提供 playwright 進入點（路徑清單只在這 1 處）。
// 用法：import { loadPlaywright, PLAYWRIGHT_ENTRY } from './playwright-entry.mjs'；可用 DSH_PLAYWRIGHT_ENTRY 覆寫。
// 結束碼：無（函式庫）。
// browser-driver/playwright-entry.mjs — **「playwright 在哪」這件事的唯一一份**
//
// 為什麼要獨立成一支（2026-09-15 階段 F）：
//   同一份路徑清單原本**抄了三份**——`browser-driver\helpers.js`、`ds-driver\driver.mjs`、
//   `30_AI\40_beggarai\agent.mjs`，而且三份都還列著一條**已不存在的候選**
//   （`browser-ai-bridge`，實查確認該檔已不在）。這正是舊夾規章「依賴與介面」
//   「不得複製各改」要防的失效模式：路徑一改，改一處漏兩處，漏掉的那兩支要等到真的跑起來才炸。
//
// 為什麼住 `browser-driver\`：playwright 是「驅動瀏覽器」這件事的地基，與站台無關
//   （`browser-driver\00_README.md`：本零件不綁特定網站）。`ds-driver\` 是它上面一層，
//   所以 `ds-driver → browser-driver` 是單向、無環的。
//
// 2026-10-23 已搬出舊學習夾：本零件自帶 playwright（`package.json` 釘版本，
//   `node_modules` 不進 git，遺失時在本夾 `npm install` 即還原）。已不再指向 AI LEARN。
//   搬遷仍只需改 `CANDIDATES`。

import { fileURLToPath, pathToFileURL } from "node:url";

/** 候選清單（依序嘗試）。**搬 playwright 時只改這裡。** */
export const CANDIDATES = [
  // 本零件自帶（package.json 釘 1.61.1，本夾 npm install 即還原）；由本檔位置推得，不寫死磁碟路徑
  fileURLToPath(new URL("./node_modules/playwright/index.mjs", import.meta.url)),
];

/** 實際採用的進入點（原生路徑）。`DSH_PLAYWRIGHT_ENTRY` 可覆寫——三個消費端共用同一個開關。 */
export const PLAYWRIGHT_ENTRY = process.env.DSH_PLAYWRIGHT_ENTRY || CANDIDATES[0];

/** 同上，但轉成 `import()` 吃的 `file://` URL。 */
export const PLAYWRIGHT_URL = pathToFileURL(PLAYWRIGHT_ENTRY).href;

/**
 * 載入 playwright 模組。
 * 預設**軟失敗**（找不到回 `null`）——三個消費端現行的處理都是「回 null 再往上報『找不到 playwright』」，
 * 硬 throw 會讓錯誤訊息從「找不到 playwright」變成模組載入堆疊，反而難懂。
 * 需要硬失敗的場合（例：`helpers.js` 在模組頂層載入、載不到就整支不能用）自己判 null。
 */
export async function loadPlaywright() {
  for (const p of [PLAYWRIGHT_ENTRY, ...CANDIDATES.filter((x) => x !== PLAYWRIGHT_ENTRY)]) {
    try { return await import(pathToFileURL(p).href); } catch { }
  }
  return null;
}
