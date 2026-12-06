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

## 還原
使用者開口要還原時才做；每步先說要做什麼，他說好才做。
1. 取備份：問他備份夾（`<備份>`，例 `AI-backup\<YYYYMMDD_HHmm>\`）。讀 `<備份>\manifest.md`，列每項名稱、方式、檔數、大小、當時驗證結果，問「這次要還原哪幾項？回編號即可」。沒有 `manifest.md` 就照夾內實際檔案列，並寫明「無 manifest，無法對照原始檔數」。
2. 問還原到哪：沒有預設。建議先還原到空的新夾（例 `20_shared\20_work\scratch\restore-<日期>\`），核對過再由使用者決定是否搬回原處。目的夾已存在且非空就停下來問。
3. 還原前先驗：
   - bundle：`git bundle verify` 要在 git repo 內跑（repo 外會報 `need a repository to verify a bundle`）。先 `git init "<暫夾>"`（例 `20_shared\20_work\scratch\restore-<日期>\verify-tmp\`），再 `git -C "<暫夾>" bundle verify "<備份>\<名稱>.bundle"` 要過；暫夾用完走 safe-delete。
   - 夾：先乾跑 `robocopy "<備份>\<名稱>" "<還原目的>" /E /COPY:DAT /R:1 /W:1 /NP /XC /XN /XO /L`，把會複製的檔數給他看（`/L` 只列不寫）。
4. 執行（一項一項，每項回報 1 行）：
   - git：`git clone "<備份>\<名稱>.bundle" "<還原目的>\<名稱>"`。目的夾須不存在或為空（git 遇非空夾會拒絕）。分支在 `origin/*`，要建成本地分支另問。
   - 夾：同第 3 步的 robocopy 去掉 `/L`，加 `/LOG:"<還原目的>\<名稱>.restore.log"`。`/XC /XN /XO` 讓目的已有的同名檔保持原樣，只補缺的檔；不用 `/MIR`、`/PURGE`。
   - 單檔：先 `Test-Path "<還原目的>\<檔名>"`，已存在就停（`Copy-Item` 遇已存在的檔會直接覆蓋）；不存在才 `Copy-Item "<備份>\<檔名>" "<還原目的>\<檔名>"`。
5. 核對：
   - git：`git -C "<還原目的>\<名稱>" log -1 --oneline` 看得到最新提交；`git bundle list-heads "<備份>\<名稱>.bundle"` 列的每個分支，在 `git -C "<還原目的>\<名稱>" branch -r` 都有對應的 `origin/<分支>`，每個 tag 在 `git -C "<還原目的>\<名稱>" tag` 都有。
   - 夾與檔：`Get-ChildItem -Recurse -File "<路徑>" | Measure-Object Length -Sum` 的檔數、總位元組對照 `manifest.md`；robocopy 記錄失敗數 0。要逐檔比對時用 `Get-FileHash`，兩邊雜湊相同才算過。
   - 帳密夾：同上方「步驟」第 1 步帳密夾規則。
6. 回報（10 行內）：每項還原目的的完整路徑、核對結果、因已存在而略過的檔數、沒還原的項目。
- 要使用者當次同意：還原到原處、覆蓋任何已存在的檔、搬回原處、刪掉還原測試夾（走 safe-delete）。AI 不自己做這幾步。
- 手動、未驗證（unverified）：覆蓋式還原（要覆蓋時由使用者自己複製，或他明說後拿掉 `/XC /XN /XO`）；bundle 還原成本地分支的完整做法；雲端同步夾是否已下載完整。

## 產出
- `<目的>\`：bundle、複製的夾、robocopy 記錄、`manifest.md`。

## 常見錯誤
- 沒驗證就說「完成」。
- 讀帳密夾內容或列檔名；擋權限時繞路（請使用者自己複製）。
- 刪或覆蓋舊備份：使用者說刪才刪，也走 safe-delete。
- `git push` 或傳到他指定以外的地方。
