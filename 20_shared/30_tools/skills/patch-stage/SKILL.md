---
type: Skill
title: Patch Stage
name: patch-stage
description: worker 不能直接改的檔：從 HEAD 匯出副本、改副本、出 patch、check；lead 照清冊 status、疊套 check、apply（核審查與授權、套、驗、commit）、revert。
when: 卡要改 `10_rulebook\`、`.claude\`、`20_shared\10_agents\`（worker 一律 deny）時；worker 出 patch，lead 套。
status: draft
source: 內部卡；收斂 scratch 內部卡、內部卡、內部卡 的 make_patches.py 與 內部卡 的 extract_head.py（盤點見 scratch 內部卡 report.md 第 12 行）
---
# 副本改、出 patch、lead 套

平台：Windows 已驗；Mac、Linux 照 `20_shared/30_tools/skills/README.md` 的「平台」換寫法，unverified。

## 何時用
- worker 的卡要動規章、設定、hook、禁止清單、角色檔。
## 何時不用
- Scope 內可直接寫的檔：直接改。
- 方案還沒定：先給 designer。

## worker 的步驟
工具：`python 20_shared\30_tools\cli\patch-stage\patch_stage.py`（下稱 PS）。
1. 匯出要改的檔（只點名的檔，不複製整夾）：`PS export --card <卡號> <檔>... --apply`。副本是 `scratch\<卡號>\stage\` 下的平面檔名：原相對路徑的 `/` 寫成 `%2F`、`%` 寫成 `%25`（例 `10_rulebook/denylist.json` → `stage\10_rulebook%2Fdenylist.json`）。新檔照同一規則直接寫進 stage。
   驗：每檔 1 行 `OK 匯出 HEAD:<檔> -> …\stage\<平面檔名>`。
2. 改副本：用 Edit 工具改 stage 內的平面檔，不碰原檔。副本只是提案，生效要 lead 核授權、看 stat、套（下段）；worker 改不到正本是本流程的設計。
   正本不動；改副本遭擋時照擋，不換工具、不改名重試、不另找寫法，記進卡的 Open 報 lead。
   舊的巢狀副本（`stage\<原相對路徑>`）`make` 仍收；同一檔有 2 份副本時 `make` 拒絕。
3. 產 patch：`PS make --card <卡號> --name p1 --apply`；多份就換 `--name` 並清掉 stage 重來。
   驗：`OK git apply --check 過`、`stat` 行列的檔與卡相符、`OK 寫 …\p1.patch`。
4. 副本跑測試：測試能指定根或路徑的，指到 stage 跑；不能的，寫出 lead 套後要跑的指令。
   驗：指令與通過數記進卡。
5. Result：patch 完整路徑、`stat` 末行、lead 套後的驗法指令。不自己套。
   驗：Result 首行照 ex-18，證據行有 patch 路徑。

## lead 的步驟
清冊：每夾 1 份 JSON（例 `<專案夾>/patches/ledger.json`），欄位見 `20_shared/30_tools/cli/patch-stage/README.md` 清冊段。worker 交件時登記 1 筆 `submitted`；審過改 `reviewed`；授權行寫進 `auth` 後改 `authorized`。
1. 列清冊：`PS status --ledger <清冊>`。每筆印審查結論與授權行判讀；授權行由使用者給、lead 記進卡，程式只核對不代替同意。
   驗：待套的每筆 OK；WARN 的先補審查或授權，不套。
2. 看範圍：`git apply --stat <patch>`，檔都在卡的目標內；細節要看派 reviewer，不把整份 diff 讀進對話（`roles/lead` 省額度段）。
   驗：stat 的檔清單對過卡。
3. 疊套檢查：`PS check --ledger <清冊>`。待套的（submitted、reviewed、authorized）照清冊順序在乾淨副本（暫時 worktree）逐份套，報和前面哪份衝突；全套完跑各自 `verify` 加 `settings.py check`，跑完移除副本。
   驗：末行 `OK … 份疊套與驗法都過`；不過：退回 worker 重出或調順序。
4. 套：`PS apply --ledger <清冊> <名>` 先乾跑看計畫，再加 `--apply`。只套審查結果檔（`20_shared/20_work/cards/reviews/<卡號>.md`）首行結論 Pass、lead 卡（L 開頭）上授權行存在且未到期的；乾跑會印每條 `verify` 全文，清冊 worker 可寫，看過再 `--apply`；套後在工作樹跑 `verify` 與 `settings.py check`，過才只 commit patch 的檔與 `also_commit`；不過自動撤回（exit 2）。
   驗：`OK commit <hash>`；清冊該筆 `applied`、卡 Log 多 1 行。
5. 清冊與卡 Log 是 commit 後才寫的（要填 hash），照印出的 WARN 另行 commit。
   驗：`git status` 只剩這 2 檔，commit 後乾淨。
6. 送審：碰規章、設定、禁止清單的卡必審（wf-11），照 `close-card` 第 4 步。
   驗：審查結果檔路徑記進卡。
7. 還原：`PS revert --ledger <清冊> <名> --apply`（只收 `applied`；不需授權行）。
   驗：`OK commit <hash>`；清冊該筆 `reverted`。

## 常見錯誤
- 用 shell 複製整夾當副本：遭擋或混進工作樹的髒改動 → 只用 `export`（取 HEAD bytes）。
- 在工作樹有別人未提交改動時出 patch：patch 以 HEAD 為底，check 對的是現行樹，不過就照實報。
- 手寫 diff 或 difflib 拼 header：新檔、模式、行尾易錯 → 一律用 `make`（git 產的 diff）。
