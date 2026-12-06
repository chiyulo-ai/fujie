---
type: Readme
title: patch-stage
status: draft
---
# patch-stage

worker 不能直接改的檔（`10_rulebook\`、`.claude\`、`20_shared\10_agents\`）：從 HEAD 匯出副本、改副本、由副本與 HEAD 的差出 patch、對現行樹 `git apply --check`、印 `--stat`。步驟見 `20_shared\30_tools\skills\patch-stage\SKILL.md`。

## 用法
```
python 20_shared/30_tools/cli/patch-stage/patch_stage.py export --card L#### 10_rulebook/a.md [--apply]
python 20_shared/30_tools/cli/patch-stage/patch_stage.py make --card L#### [--name p1] [--apply]
python 20_shared/30_tools/cli/patch-stage/patch_stage.py check <內部草稿>
python 20_shared/30_tools/cli/patch-stage/patch_stage.py paste --out <貼上檔> <patch>... [--apply]
```

## 參數
- `export`：把指定檔的 HEAD 版本（bytes，`git show HEAD:<檔>`）寫到 `20_shared\20_work\scratch\<卡號>\stage\<平面檔名>`：原相對路徑的 `%` 寫成 `%25`、`/` 寫成 `%2F`（例 `stage\10_rulebook%2Fdenylist.json`）。平面化是因為 `permissions.deny` 的 `Edit(**/10_rulebook/*.json)` 一類 glob 會命中任何含該夾段的路徑，巢狀副本 worker 改不了（卡 L####）。只匯出點名的檔，不複製整夾。檔不在 HEAD 就拒（新檔照同一規則直接寫進 stage）。
- `make`：stage 內全部檔（平面檔名解回原相對路徑；舊的巢狀副本照原路徑收；2 份副本對到同一檔就停，結束碼 2）與 HEAD 比，產出 `scratch\<卡號>\<名>.patch`（預設 `p1`）；接著對現行樹跑 `git apply --check` 並印 `--stat`。做法：暫存 index（`GIT_INDEX_FILE`）`read-tree HEAD`，`hash-object -w` 加 `update-index` 放進副本，`git diff --cached --binary HEAD`；暫存 index 用完即刪。stage 有新檔就出 `new file`。
- `check`：對現行樹 `git apply --check`，過了印 `--stat`。唯讀。
- `paste`：多份 patch 逐份對現行樹 `git apply --check`；過的每份寫 1 行 `git apply <patch>` 進 `--out` 的貼上檔（給使用者一次貼上），不過的印 FAIL、不寫進去；有不過的結束碼 1。HEAD 移動後部分 patch 會失效，交給使用者前先過這一步。
- `--card`、`--name`：只收英數、底線、連字號。
- `--root`：git 根目錄；預設由本檔位置往上找同時有 `10_rulebook` 與 `20_shared` 的夾（測試用）。
- 相對路徑以目前目錄轉成絕對路徑並印出。

## 乾跑
- `export`、`make`、`paste` 預設乾跑：印要寫的路徑與 check、stat，不寫檔；加 `--apply` 才寫。`check` 本身唯讀。

## 結束碼
- 0 成功
- 1 拒絕且未動檔（路徑在根外、檔不在 HEAD、stage 空、與 HEAD 無差、名稱不合）；`git apply --check` 不過
- 2 中途失敗（git 錯誤、寫檔失敗、stage 有 2 份副本對到同一檔）

## 怎麼回復
- stage 與 patch 都在 `scratch\<卡號>\`（不進 git），用 `safe-delete` 搬進垃圾夾即回復。
- `make` 會在 `.git\objects` 留副本的 blob（loose object），不影響任何分支，`git gc` 時清掉。

## 測試
```
python -m pytest -p no:cacheprovider -q 20_shared/30_tools/cli/patch-stage/tests
```
