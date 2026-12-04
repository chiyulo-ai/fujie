---
type: Skill
title: Page Check
name: page-check
description: HTML 交付前整頁截圖自看：先寫要點，截圖，由沒看過過程的子代理只憑畫面回答，對照要點，改完才交。
when: 任何給人看的 HTML（菜單、報告頁、選擇頁、儀表板頁、成品頁）交付前。
status: draft
source: 改自舊夾 fake-it references\page-test.md 與 mockup-review.md「版頁、完成品交前各整頁看圖測驗」
---
# 整頁截圖自看

平台：Windows 已驗；Mac、Linux 照 `20_shared/30_tools/skills/README.md` 的「平台」換寫法，unverified。

## 何時用
- 任何要交給使用者看的 HTML，每次交付前 1 次。改了結構（增刪段、改選項或流程）要重做。

## 何時不用
- 只改錯字、不動結構的小修。
- AI 自己用、不給人看的頁。

## 步驟
1. 先查頁文：跑禁用詞檢查 `python 20_shared\30_tools\cli\check\check.py --only banned-words <頁路徑>`，命中一次改完（`general/expression`）。
2. 寫要點：本頁要讓讀者懂的 3–6 點，每點 1 行白話：在講什麼、要他做或定什麼、各選項差在哪、下一步會怎樣。寫進紀錄檔，寫完不改。
   - 紀錄檔：`20_shared\20_work\scratch\<卡號>\page-check\<頁名>.md`（卡另有指定照卡）。
3. 截圖（工具說明以 `20_shared\30_tools\cli\page-shot\README.md` 為準）：
   ```
   pwsh -NoProfile -File 20_shared\30_tools\cli\page-shot\Save-PageShot.ps1 -Page "<頁絕對路徑>" -Out "<紀錄夾>\<頁名>-r<輪>.png" -FullPage
   ```
   - 產 `<頁名>-r<輪>-01.png`、`-02.png`…；手機用的頁另截 1 次 `-Width 390`。
   - 深色也要讀得清楚：頁支援 `data-theme` 時另存 1 份加 `data-theme="dark"` 的副本截圖。
4. 開測驗者：1 個新的唯讀子代理（standard 級；工具只給讀檔），每次新開，不續用。提示照抄，只換路徑：
   ```
   你是看圖測驗者。只讀下列 PNG（同一頁由上到下），不讀其他檔、不搜尋。你沒有背景資料，只憑畫面回答。
   <PNG 絕對路徑，1 行 1 個>
   用台灣用語條列回答：
   1. 這頁在講什麼（3 句內）
   2. 要我做什麼或決定什麼
   3. 各選項差在哪、建議哪個（沒有寫「無」）
   4. 我做完或決定後，下一步會怎樣
   5. 看不懂的字詞、段落、符號（逐項列原字；沒有寫「無」）
   ```
5. 判定：每個要點判「懂｜漏｜誤解」。任 1 點漏或誤解＝不過。第 5 題列的字詞全部處理（改白話、刪、補一句）。
6. 不過：改寫再測，最多 2 輪（含首測 3 次）。改寫方向：結論與待決定置頂；內部代號改白話；每個選項寫後果；刪讀者不需要的過程。3 次仍不過：停手，紀錄附 3 次答案報 lead。
7. 過：紀錄檔末行寫 `結果：過｜<輪數>`；卡的 Log 記 1 行（頁路徑＋紀錄檔路徑）。

## 產出
- 紀錄檔：要點、每輪截圖路徑、測驗者答案原文、逐點判定、改了什麼。
- 截圖 PNG 留在紀錄夾，隨卡的 scratch 清。

## 常見錯誤
- 先截圖後寫要點：要點會跟著畫面寫。
- 給測驗者背景或頁原始碼：測不出讀者只看畫面懂不懂。
- 頁上留卡號、session 名、段號（`domains/report-page`）。
- 只截第一屏：一定加 `-FullPage`。
