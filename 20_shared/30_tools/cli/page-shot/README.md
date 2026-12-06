---
type: Tool
title: page-shot
status: draft
description: headless Edge 截頁面 PNG（視窗 1 張或整頁切段），供 AI 截圖自看與看圖測驗（fake-it 版頁、report-page、儀表板共用）
---
# page-shot

2026-11-21 自舊夾複製（P4）。根目錄＝由腳本位置往上找，同時有 `10_rulebook` 與 `20_shared` 的那層（以下寫 `<根>`）。

## 用途
- 截本機 HTML 或 http(s) 頁為 PNG；`Save-PageShot.ps1` 驗參數、搬檔、記 log，截圖核心 `page-shot.mjs` 經 `20_shared\30_tools\components\browser-driver` 的 Playwright 驅動 headless Edge；user-data-dir 在 scratch，結束 close 瀏覽器不留視窗
- 依賴：node、browser-driver 已裝 Playwright（`node_modules` 遺失時在該夾 `npm install`）
- `-FullPage`：展開內部捲動區（例 review-page 中間區）後截整頁，依 `-SegmentHeight` 切段，存 `<名>-01.png`、`<名>-02.png`…

## 用法
- `pwsh -NoProfile -File 20_shared\30_tools\cli\page-shot\Save-PageShot.ps1 -Page <絕對路徑|網址> -Out <png 絕對路徑> [-Width 1280] [-Height 900] [-WaitSelector <css>] [-WaitGone <css>] [-WaitMs 0] [-FullPage [-SegmentHeight 1600] [-Overlap 80] [-MaxSegments 20]] [-Force]`
- 等資料載入（儀表板）：`pwsh -NoProfile -File 20_shared\30_tools\cli\page-shot\Save-PageShot.ps1 -Page "http://127.0.0.1:47888/#/cards" -Out <png 絕對路徑> -WaitGone ".state.loading" -WaitMs 300`
- 測：`pwsh -NoProfile -File 20_shared\30_tools\cli\page-shot\tests\Save-PageShot.test.ps1 -Tmp <scratch 新夾絕對路徑>`（每次給不存在的新夾；會開真瀏覽器）；browser-driver 未 `npm install` 時參數拒收項照跑、實截各項印 SKIP 附原因，結束碼不變

## 參數
- `-Page`：存在的絕對路徑或 http(s) 網址
- `-Out`：`.png` 絕對路徑，夾須存在；已存在拒，`-Force` 覆寫；`-FullPage` 時取其名加段號 `-NN`，任一段檔已存在即拒
- `-Width`、`-Height`：200–8000，預設 1280×900；未帶 `-FullPage` 只截視窗
- `-FullPage`：截整頁切段
- `-SegmentHeight`：400–4000，預設 1600，每段高度
- `-Overlap`：0 至 `-SegmentHeight` 之半，預設 80；次段自前段末往上 `-Overlap` 起截，跨邊界字行在次段完整
- `-MaxSegments`：1–50，預設 20；整頁高逾可截高（`-SegmentHeight`＋（`-SegmentHeight`−`-Overlap`）×（`-MaxSegments`−1））只截前段並 WARN
- `-WaitSelector`：CSS 選擇器；頁面 load 後等它出現才截。不得含雙引號
- `-WaitGone`：CSS 選擇器；等它消失才截（例 `.state.loading`）。不得含雙引號
- `-WaitMs`：0–60000，預設 0，且須小於 `-TimeoutSec`×1000；前 2 項等完後再固定等的毫秒數
- 等待順序：`-WaitSelector` → `-WaitGone` → `-WaitMs`；3 項都不帶＝load 後立刻截（原行為）。等不到回 `FAIL 等待逾時：<參數> <選擇器> …`、結束碼 2、不產檔；等待上限＝`-TimeoutSec` 扣 3 秒，從啟動 Edge 前起算（卡 L####）；測試用環境變數 `PAGE_SHOT_TEST_LAUNCH_DELAY_MS` 模擬啟動慢
- `-TimeoutSec`：5–600，預設 60；逾時只收本次設定夾的 Edge 行程
- `-Force`：`-Out` 已存在時覆寫
- `-EdgePath`：預設依平台：Windows `C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe`、macOS `/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge`、Linux `/usr/bin/microsoft-edge`（macOS、Linux unverified：未實機跑過；結束時以 `pkill -f <設定夾>` 收 Edge；像素測試在非 Windows 印 SKIP）

## 輸出與 log
- `[page-shot] OK <png>`（整頁每段 1 行）｜`WARN`（逾段數上限、舊段檔未覆寫）｜`STOP`（拒）｜`FAIL`（中途）
- log：`20_shared/20_work/usage/logs/page-shot/<yyyyMMdd>.log`；scratch `20_shared/20_work/scratch/page-shot/` 放半成品 `<runId>.part.png`、`<runId>-NN.part.png` 與 Edge 設定夾 `edge-profile\<runId>\` 同處，每次結束自清

## 結束碼
- 0 成｜1 拒，未動檔（含找不到根目錄、Edge、node）｜2 中途失敗（逾時、未產圖、找不到 Playwright）

## 回復
- 只寫 `-Out` 與 scratch；錯圖用 safe-delete 刪；Edge 殘留比對命令列含 `page-shot\edge-profile` 者再 Stop-Process
