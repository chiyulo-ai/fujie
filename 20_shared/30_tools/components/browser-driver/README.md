---
type: Readme
title: browser-driver
status: draft
---
# browser-driver

共用零件：Playwright 依賴與 CDP 驅動函式庫。2026-11-21 自舊夾複製（P4）。

- 收：`playwright-entry.mjs`（playwright 在哪的唯一一份；由本檔位置推 `node_modules\playwright`）、`helpers.js`（經 CDP 驅動 AI 專屬 Chrome）、`package.json`（釘 playwright 1.61.1）
- 用者：`20_shared\30_tools\cli\page-shot`；其他專案搬入後同法引用
- 安裝：本夾 `npm install`（`node_modules` 不進庫）；2026-11-21 已在新夾裝好並驗證可載入
- 環境變數：`DSH_PLAYWRIGHT_ENTRY`（覆寫 playwright 進入點）、`DSH_CHROME_CDP`（預設 `http://127.0.0.1:9222`）、`DSH_CHROME_DATA`（結果夾）
- `helpers.js` 預設結果夾：`20_shared\40_identity\20_AI帳號\ai-chrome\runtime\social`（根目錄由本檔往上找同時有 `10_rulebook` 與 `20_shared` 的夾）；帳密夾未搬入前不存在，用 `helpers.js` 前先設 `DSH_CHROME_DATA` 或等使用者搬入
- 子行程輸出寫檔，不用管線（EPERM）
- 不收：Chrome 資料夾（在帳密夾）
