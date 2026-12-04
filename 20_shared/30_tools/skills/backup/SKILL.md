---
type: Skill
title: Backup
name: backup
description: 使用者開口時，逐步問他備什麼、放哪裡，每步確認後做一份完整的新備份，驗證後照實回報。
when: 只在使用者說「備份」「備 X」「把資料備到雲端」時。不排程、不提醒、不主動建議。
status: draft
source: 改寫上一輪 backup skill；維護者 2026-11-21 裁決（逐步問答，不是一鍵、不是預設清單）
---
# 備份

## 何時用
- 使用者開口要備份。每一步先說要做什麼，他說好才做。
## 何時不用
- 沒人開口時；不排程、不建預設清單、不帶入「上次備的項目」。

## 步驟
1. 盤點（AI 自己做，不問）。根＝同時有 `10_rulebook` 與 `20_shared` 的那層，下稱 `<根>`：
   - 本夾 git：`git -C <根> count-objects -vH`、`git -C <根> status --short`。bundle 只含已提交的內容，有未提交的要寫出來。
   - 巢狀的獨立 repo：`<根>` 下的 `.git` 夾（排除 `<根>\.git`、`node_modules`、`90_trash`），各 1 項。
   - 不進 git 的重要資料：`20_shared\30_tools\backup\inventory.md` 列的每一項；檔不存在就寫「清單檔不存在」，不自己猜。
   - 帳密夾 `20_shared\40_identity`：只算檔數與總大小，不開檔、不列檔名。
   - 使用者這次點名的其他東西。
2. 問備什麼：列成編號清單（名稱、大小、方式 bundle 或複製、注意事項），問「這次要備哪幾項？回編號即可」。不預先勾選。有未提交的改動另問 1 題：a 先提交再備〔建議〕 b 照現況備 c 另外複製未提交的檔。
3. 問放哪裡：沒有預設，問他目的夾（例：雲端硬碟同步夾下的 `AI-backup\<YYYYMMDD_HHmm>\`）。查目的磁碟存在、剩餘空間 > 總大小 × 1.5。目的磁碟不在就停下來說，不自改到別處。目的夾已存在加 `_2`。
4. 確認計畫：列每一項的來源、目的、方式、預估大小。他說好才開始。加密、壓縮他沒提就不做。
5. 執行（一項一項，每項回報 1 行）：
   - git：`git -C "<repo>" bundle create "<目的>\<名稱>.bundle" --all`
   - 夾：`robocopy "<來源>" "<目的>\<名稱>" /E /COPY:DAT /R:1 /W:1 /NP /LOG:"<目的>\<名稱>.robocopy.log"`（不用 `/MIR`、`/PURGE`）
   - 單檔：`Copy-Item`，目的不得已存在。失敗就停在那一項問要不要跳過。
6. 驗證：
   - bundle：`git bundle verify "<檔>"` 過；`git bundle list-heads` 的 ref 數＝來源 `git for-each-ref` 的數目。
   - 夾與檔：檔數、總位元組相同；robocopy 記錄失敗數 0。
   - 問要不要測還原（選做）：clone 1 個 bundle 到 `20_shared\20_work\scratch\backup-<日期>\restore-test\`，看得到最新提交就算過，測完用 safe-delete 清。
   - 目的夾寫 `manifest.md`：日期時刻、每項來源、方式、檔數、大小、驗證結果、沒包到的東西。
7. 回報（10 行內）：完整路徑、總大小、每項驗證結果；沒包到的（沒選的、未提交的、`.gitignore` 排除又不在清單的、複製失敗或鎖住的）；雲端同步有沒有傳完 AI 沒查證；`inventory.md` 漏列的重要資料列出來，提議補。

## 產出
- `<目的>\`：bundle、複製的夾、robocopy 記錄、`manifest.md`。

## 常見錯誤
- 沒驗證就說「完成」。
- 讀帳密夾內容或列檔名；擋權限時繞路（請使用者自己複製）。
- 刪或覆蓋舊備份：使用者說刪才刪，也走 safe-delete。
- `git push` 或傳到他指定以外的地方。
