---
type: Skill
title: Archive Sessions
name: archive-sessions
description: 封存 claude.ai 左欄已關閉的舊 session：只收關閉滿 24 小時且使用者之後回來過的，收之前先抽原話與最後回覆。
when: lead 在 3 個事件點做：關掉交棒的前任之後｜使用者回來、總結送出之後｜一批卡或一個專案結案時。
status: draft
source: 設計第 10 節「封存」
---
# 封存 session

平台：Windows 已驗；Mac、Linux 照 `20_shared/30_tools/skills/README.md` 的「平台」換寫法，unverified。

## 何時用
- 上述 3 個事件點。不排程。
## 何時不用
- 還開著、或關閉不滿 24 小時的 session。
- 關閉後使用者還沒回來過：他可能還要看那個 session 的最後回覆。

## 步驟
1. 列候選：`python 20_shared\30_tools\cli\archive\archive.py list`。工具只看對話紀錄檔的檔名、修改時間、大小，列出符合 2 個條件的 session：
   - 關閉滿設定 `common.records.archive_closed_hours` 的小時數（目前 24）。
   - 關閉之後使用者有回來過。
   每筆標「可收」或「先補：…」。
2. 先抽紀錄（標「先補」的）：`python 20_shared\30_tools\cli\records\records.py collect --apply` 彙整原話，照 `records-clean` 整理後 `records.py finalize <日期> --apply`；再 `python 20_shared\30_tools\cli\records\records.py session <名> --apply` 建 `records\sessions\<名>.md`。補完重跑第 1 步。
3. 剔除：卡的 `owner` 或 `previous` 還指著它的不收（`run` 自動跳過），記進該卡的 Notes。
4. 收：`python 20_shared\30_tools\cli\archive\archive.py run` 乾跑看清單，再加 `--apply`。做法、跳過條件、失敗處理見 `20_shared\30_tools\cli\archive\README.md`「`run`」節。結束碼 2 時照訊息處理那一筆，不重跑整批。對話紀錄檔不複製、不刪。
5. 記：lead 卡 Log 1 行 `已收 <N> 個 session`；commit 紀錄檔 `docs:records-封存前紀錄`。

## 產出
- `records\sessions\<名>.md` 補齊；左欄收掉；`20_shared\20_work\usage\logs\archive\<yyyyMMdd>.log` 每筆 1 行。

## 常見錯誤
- 收之前沒抽最後回覆：收掉後使用者找不到。
- 收到交棒中、待命的前任：先等接手者關它。
- 建排程定時封存：使用者不要排程。
