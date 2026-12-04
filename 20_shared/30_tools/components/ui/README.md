---
type: readme
title: ui
description: 全夾 HTML 介面共用 design token＋元件 CSS；2026-11-21 自舊夾複製（P4）
status: draft
updated: 2026-11-18
---

# ui

- 收：`tokens.css`（token）、`base.css`（基底）、`components.css`（元件）、`demo.html`（全部 token 與元件示範，直接開）
- 用處：儀表板；其他頁搬入新夾後同法引用；引用規則見 `20_shared\30_tools\dashboard\rules.md` 第 4 節（舊夾前端規章已不在新夾）
- 不收：單頁專屬樣式（留該頁，排在本夾 3 檔之後）
- 來由：卡 396；維護者 2026-11-14 要全站共用 1 份、專業好看，蓋過前端規範黑白灰限制；卡 410 極簡化（維護者 2026-11-14
- 維護者：使用者

## 測試
- `node --test tests\edge-alttab.test.mjs`：掃 `20_shared\30_tools`、`30_projects` 的 headless Edge 啟動是否帶停用分頁登記旗標
- `node --test tests\mic.test.mjs`：起儀表板（埠 47890）＋headless Edge 驗 `mic.js`；暫存夾用環境變數 `MIC_TMP`

## 用法

- 順序固定：tokens → base → components → 頁專屬；改色、字、間距只改 `tokens.css`
- 靜態頁（相對路徑，儀表板內嵌與直開都通）：
  - 本夾同層：`<link rel="stylesheet" href="tokens.css">`
  - 例 頁在 `20_shared\30_tools\cli\<工具>\` 下：`href="../../components/ui/tokens.css"`（base、components 同法）
- 儀表板：經 `/raw/` 取，例 `href="/raw/20_shared/30_tools/components/ui/tokens.css"`
- fake-it（舊夾；新夾未搬）：`workbench\serve.py` 送 `/ui/tokens.css`、`/ui/base.css`、`/ui/components.css`；`fake-it-build.py` 產出時依序內嵌 ui\ 3 檔
- 深色：跟系統；頁面尚未適配深色者在 `<html>` 寫 `data-theme="light"`；強制深色寫 `data-theme="dark"`
- 骨架：`.app` 包 `header.topbar`＋`nav.sidenav`＋`main`；選中導覽用 `aria-current="page"`
- 狀態徽章：`<span class="badge" data-state="done">完成</span>`；state 只用 todo、in_progress（卡的 doing 同義，也可寫 doing）、blocked、review、done、failed、cancelled
- 3 態：`.state.loading`（內放 `.spinner`）、`.state.empty`、`.state.error`（附重試鈕與 `.detail` 小字）
- 語音輸入：`mic.js`（純 JS、免 ESM、不載外部）；頁尾 `<script src="mic.js"></script>`（儀表板走 `/raw/` 路徑、fake-it 走 `/ui/mic.js`），輸入框加 `data-mic` 即在旁邊長出 `<button class="mic" aria-pressed>`（動態新增也會接），或手動 `attachMic(el)`；Web Speech API、zh-TW、辨識結果插入游標處並觸發 `input` 事件；連續聽寫：按 1 次開始，停頓或瀏覽器逾時以同一辨識物件自動續聽，再按才停，無權限或無麥克風即停；只替換本句未定稿區段、不重寫整框，念時打字、刪字、移游標即以框現值為準，下句插當下游標處；`file://` 直開的頁瀏覽器每次都問麥克風權限，要用語音改由本機 http 伺服器開（fake-it 頁用 `scripts\review-page\serve.py`）；瀏覽器不支援則不產生鈕；樣式 `.mic` 在 `components.css`；只給使用者對 AI 下指令的輸入框，搜尋、篩選框不接
- 舊 shared.css 的 class（`.dash-bar`、`.page-head`、`.crumbs`、`.box`、`.cols`、`.tag`、`.notice`、`dl.kv`、`ul.plain`、`.doc`）與 token 舊名全保留，換引用不必改 HTML

## token 表

| 類 | token | 值（淺／深） | 用途 |
|---|---|---|---|
| 底 | `--bg` `--bg-sub` `--bg-raised` | #fff #f6f7f9 #fff ／ #121418 #181b20 #1d2026 | 內容、側欄表頭、卡浮層 |
| 互動底 | `--bg-hover` `--bg-active` | #eef0f3 #e6e9ee ／ #232730 #2a2f39 | 懸停、按下 |
| 字 | `--fg` `--fg-muted` `--fg-subtle` | #16181d #5c6270 #858b98 ／ #e6e8ec #a3a9b5 #7c8390 | 主字、次字、圖示佔位 |
| 線 | `--line` `--line-strong` `--line-input` | #e3e6eb #c9ced6 #858b98 ／ #2a2e36 #3a3f4a #6f7684 | 分隔、框、輸入框 |
| 強調 | `--accent` `--accent-hover` `--accent-fg` `--accent-bg` `--accent-line` | #2456c7 … ／ #7ea6f8 … | 選中與主要動作 |
| 連結、焦點 | `--link` `--focus-ring` | 同主字色 ＋細底線；#2456c7 ／ #7ea6f8 | 連結用字色＋底線；焦點框另設 token |
| 語意 | `--success` `--warning` `--danger` `--info`（各附 `-bg` `-line`） | #1b7a3a #8f5b00 #b42318 #0e6a8f ／ #5cc97e #e0b453 #f2837a #67c1e0 | 狀態、提示框 |
| 字 | `--font` `--mono` | 系統字堆疊 | 內文、路徑程式碼 |
| 字級 | `--fs-xs` `--fs-sm` `--fs` `--fs-lg` `--fs-xl` | 12 13 14 16 20 px | 標籤、表格、內文、區標、頁標 |
| 字重行高 | `--fw` `--fw-medium` `--fw-bold` `--lh` `--lh-tight` | 400 500 600 1.55 1.3 | |
| 間距 | `--s1`–`--s6` | 4 8 12 16 24 32 px | 只用 4 的倍數 |
| 圓角 | `--r-sm` `--r` `--r-lg` `--r-pill` | 4 6 10 999 px | 標籤、鈕、卡、徽章 |
| 陰影 | `--shadow-pop` `--shadow-dialog` | 細陰影 | 只對話框、浮層 |
| z-index | `--z-sticky` `--z-skip` `--z-pop` `--z-dialog` `--z-toast` | 10 20 100 300 400 | |
| 動效 | `--dur-fast` `--dur` `--ease` | 120 180 ms；減少動態時 0 | 懸停、淡入 |
| 版面 | `--top-h` `--side-w` `--content-max` `--doc-max` `--ctl-h` `--ctl-h-sm` | 48 184 1200 860 32 26 px | |

- 對比：淺深兩組文字對底 ≥4.5:1、輸入框框線 ≥3:1（WCAG AA，卡 396 實算 42 組全過）

## 設計原則

1. 素、簡、明瞭：不需說明文字即可用（卡 410，維護者 2026-11-14）；說明列改 title 或不留
2. 去框線、色塊、陰影、圖示、裝飾分隔；以留白、字重、對齊分層；卡、表、提示框、標籤、徽章無框無底，表只留表頭下 1 線
3. 中性灰階為底，強調色只給選中與主要動作；連結用字色＋細底線；語意色只表狀態，錯誤仍用警示色
4. 能用文字按鈕就不用圖示（`button.text`）；預設狀態即最常用者
5. 色不為唯一訊號：徽章附文字與形狀不同的圓點，錯誤附文字
6. 陰影只給對話框、浮層；動效只用短淡入與懸停換色（≤180ms），系統要求減少動態時歸 0
7. 只用系統字，不載字型、不用外部 CDN、不用圖片圖示
8. 字級 5 階、間距 4 的倍數，一律取 token，不寫死值
9. 路徑、程式碼用等寬字、可斷行；文字全可選取複製
10. 焦點框 `--focus-ring` 2px 必留；首個 Tab 為「跳到內容」
11. 窄螢幕 ≤860px 轉單欄，左欄轉頂部橫捲列，表格橫捲
12. 每個資料區有載入、空、錯 3 態

## 給規章的摘要

- 最高準則：素、簡、明瞭，不需說明文字即可用；說明列、快捷鍵提示不放頁上，改 title 或不留
- 減：說明文字、圖示、框線、色塊、陰影、多餘捲軸與拖拉把手、裝飾性分隔；以留白、字重、對齊分層
- 適用：全站 HTML 介面（儀表板、daily-report、工作報告、fake-it 頁）共用 `20_shared\30_tools\components\ui\` 3 檔；token 實作只此 1 處
- 色：中性灰階＋1 強調色 `--accent`＋4 語意色；強調色只給選中與主要動作；連結用字色＋底線；語意色只表狀態，錯誤仍用警示色
- 按鈕：能用文字按鈕就不用圖示；預設狀態即最常用者
- 深色：跟系統 prefers-color-scheme；頁面得以 `data-theme` 強制
- 對比：文字 ≥4.5:1、元件框線 ≥3:1
- 焦點框：必留，用 `--focus-ring`，鍵盤可用
- 陰影：只用於對話框、浮層
- 動效：只淡入、換色，≤180ms；減少動態時歸 0
- 字：系統字、5 階字級（12／13／14／16／20）
- 間距：4 的倍數
- 狀態徽章：6 種 state，圓點（形狀各異）＋文字，無框無底；state 不只靠色
- 禁用項：漸層、圖片裝飾、寫死色值、外部字型與 CDN
- 仍守：骨架、無障礙、3 態、窄螢幕、表格規則（儀表板 `rules.md`）
