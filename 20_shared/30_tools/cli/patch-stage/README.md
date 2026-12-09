---
type: Readme
title: patch-stage
status: draft
---
# patch-stage

worker 不能直接改的檔（`10_rulebook\`、`.claude\`、`20_shared\10_agents\`）：從 HEAD 匯出副本、改副本、由副本與 HEAD 的差出 patch、對現行樹 `git apply --check`、印 `--stat`；lead 照清冊列狀態、疊套檢查、套用、還原。步驟見 `20_shared\30_tools\skills\patch-stage\SKILL.md`。

## 用法
```
python 20_shared/30_tools/cli/patch-stage/patch_stage.py export --card <卡號> 10_rulebook/a.md [--apply]
python 20_shared/30_tools/cli/patch-stage/patch_stage.py make --card <卡號> [--name p1] [--apply]
python 20_shared/30_tools/cli/patch-stage/patch_stage.py check <patch>
python 20_shared/30_tools/cli/patch-stage/patch_stage.py paste --out <貼上檔> <patch>... [--apply]
python 20_shared/30_tools/cli/patch-stage/patch_stage.py status --ledger <清冊>
python 20_shared/30_tools/cli/patch-stage/patch_stage.py check --ledger <清冊> [--work <夾>]
python 20_shared/30_tools/cli/patch-stage/patch_stage.py apply --ledger <清冊> <名> [--apply] [--message <首行>]
python 20_shared/30_tools/cli/patch-stage/patch_stage.py revert --ledger <清冊> <名> [--apply]
```

## 參數
- `export`：把指定檔的 HEAD 版本（bytes，`git show HEAD:<檔>`）寫到 `20_shared\20_work\scratch\<卡號>\stage\<平面檔名>`：原相對路徑的 `%` 寫成 `%25`、`/` 寫成 `%2F`（例 `stage\10_rulebook%2Fdenylist.json`）。平面化是因為 `permissions.deny` 的 `Edit(**/10_rulebook/*.json)` 一類 glob 會命中任何含該夾段的路徑，巢狀副本 worker 改不了。只匯出點名的檔，不複製整夾。檔不在 HEAD 就拒（新檔照同一規則直接寫進 stage）。
- `make`：stage 內全部檔（平面檔名解回原相對路徑；舊的巢狀副本照原路徑收；2 份副本對到同一檔就停，結束碼 2）與 HEAD 比，產出 `scratch\<卡號>\<名>.patch`（預設 `p1`）；接著對現行樹跑 `git apply --check` 並印 `--stat`。做法：暫存 index（`GIT_INDEX_FILE`）`read-tree HEAD`，`hash-object -w` 加 `update-index` 放進副本，`git diff --cached --binary HEAD`；暫存 index 用完即刪。stage 有新檔就出 `new file`。
- `check <patch>`：對現行樹 `git apply --check`，過了印 `--stat`。唯讀。
- `paste`：多份 patch 逐份對現行樹 `git apply --check`；過的每份寫 1 行 `git apply <patch>` 進 `--out` 的貼上檔（給使用者一次貼上），不過的印 FAIL、不寫進去；有不過的結束碼 1。HEAD 移動後部分 patch 會失效，交給使用者前先過這一步。
- `status --ledger`：逐筆印狀態、審查結論、授權行判讀、commit。待套的審查或授權不符印 WARN。唯讀。
- `check --ledger`：在乾淨副本（`git worktree add --detach`，位置 `--work`，預設 `20_shared/20_work/scratch/patch-stage/check-<時刻>`）照清冊順序逐份套待套的（submitted、reviewed、authorized）；套不上就報和前面哪份衝突。全套完跑各筆 `verify`，再跑 `20_shared/30_tools/cli/settings/settings.py check`（審過的 patch 套後 check 不過）。跑完移除副本。不改工作樹，故不需 `--apply`。
- `apply <名>`：閘門依序：狀態待套、審查結果檔首行結論 Pass、授權行有效、patch 的檔與 `also_commit` 在工作樹沒有未提交改動、`git apply --check` 過。任一不過 FAIL、exit 1、不動檔；程式不代替使用者同意。過了：乾跑印計畫與每條驗法全文（清冊 worker 可寫，lead 先看再 `--apply`）；`--apply` 才套、跑 `verify` 與 `settings.py check`，過才 `git commit -- <patch 的檔> <also_commit>`；驗法或 commit 不過就反套、還原 `also_commit`，exit 2；驗法改過 patch 涵蓋的檔、反套不了時，印仍有改動的檔，要手動 `git checkout HEAD -- <檔>`。成功後清冊該筆改 `applied`、填 `commit`、`applied_at`，卡 Log 加 1 行；這 2 檔不進該 commit（要先有 hash），印 WARN 提醒另行 commit。
- `revert <名>`：只收 `applied`；反套、驗、commit 同上；不需授權行。清冊改 `reverted`、填 `revert_commit`。
- `--now`：現在時刻 `YYYY-MM-DD HH:MM`，測試用。

## 清冊
JSON，UTF-8，`{"patches": [...]}`；陣列順序即疊套順序。每筆：
- `name`、`file`（patch，相對根）、`card`（交件卡）、`status`：必填。status 取值 `submitted`（交件）、`reviewed`（審過）、`authorized`（已授權）、`applied`（已套）、`reverted`（已還原）、`superseded`（被取代，配 `superseded_by`）。
- 審查結果檔：固定 `20_shared/20_work/cards/reviews/<card>.md`，不從清冊讀（清冊 worker 可寫）；清冊若有 `review` 欄且不同即 FAIL。只看 frontmatter 後第 1 個非空行，要是 `HH:mm card <card> Review: Pass｜N to fix`（`roles/functional/reviewer` 交付格式；多輪時最新一輪寫在首行）。`Pass` 或 `Pass｜0 to fix` 才算過；`N to fix`、別張卡的結論、首行不合格式都 FAIL；內文引用不算。
- `auth`：`{"card", "at", "line"}`。`card` 只收 lead 卡（`L` 加數字），worker 卡寫的授權行不算。到卡裡找以 `at`（`YYYY-MM-DD HH:MM`）開頭、含「使用者授權」的行；同一分鐘多行時用 `line`（1 起算行號）指定，或以「限套」列出本 patch 檔名的那行為準。有「限套」就要列本檔名。到期寫法只認「至 YYYY-MM-DD HH:MM」與「至卡 <卡號> 結案」（該卡 done、cancelled 或不存在即到期）；其他寫法 FAIL。
- `verify`：套後要跑的指令陣列；可用 `&&` 串；不經 shell，`python` 換成目前的直譯器。
- `also_commit`：驗法會改、要跟著 commit 的檔（例 `10_rulebook/50_settings/index.md`）。
- `commit`、`applied_at`、`revert_commit`、`reverted_at`：工具寫入。其他欄（例 `note`）照留。
- `--card`、`--name`：只收英數、底線、連字號。
- `--root`：git 根目錄；預設由本檔位置往上找同時有 `10_rulebook` 與 `20_shared` 的夾（測試用）。
- 相對路徑以目前目錄轉成絕對路徑並印出。

## 乾跑
- `export`、`make`、`paste`、`apply`、`revert` 預設乾跑：印計畫，不寫檔；加 `--apply` 才寫。`check`、`status` 不改工作樹。

## 結束碼
- 0 成功
- 1 拒絕且未動檔（路徑在根外、檔不在 HEAD、stage 空、與 HEAD 無差、名稱不合；清冊格式錯、審查或授權不符、檔有未提交改動）；`git apply --check` 或疊套檢查不過
- 2 中途失敗（git 錯誤、寫檔失敗、stage 有 2 份副本對到同一檔；套後驗法或 commit 不過，已撤回）

## 怎麼回復
- stage 與 patch 都在 `scratch\<卡號>\`（不進 git），用 `safe-delete` 搬進垃圾夾即回復。
- `apply --apply` 的回復：`revert --ledger <清冊> <名> --apply`，或 `git revert <commit>` 後把清冊該筆手改回 `authorized`。
- `check --ledger` 中斷留下副本：`git worktree remove --force <副本夾>`。
- `make` 會在 `.git\objects` 留副本的 blob（loose object），不影響任何分支，`git gc` 時清掉。

## 測試
```
python -m pytest -p no:cacheprovider -q 20_shared/30_tools/cli/patch-stage/tests
```
