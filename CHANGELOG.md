---
type: Changelog
title: fujie 變更紀錄
status: draft
---
# fujie 變更紀錄 Changelog
每版 1 段，新的在上。每段固定 3 小段：變更、遷移步驟、已知問題。
One section per release, newest first. Each has: changes, migration steps, known issues.

已在用舊版的人：先看「遷移步驟」，照做完再跑 `python 20_shared/30_tools/cli/check/check.py`。
Already on an older version: follow "Migration steps" first, then run `check.py`.

## v1.0.0（未發布 Unreleased）
本版不附逐條 commit；打 tag 後附版本對比連結。發布後各版變更也見 GitHub Releases。
This release lists no per-item commits; a version compare link is added once tagged. After release, see also GitHub Releases.

### 變更 Changes
#### 安裝與檢查
- 只裝 fujie 時，`check.py`、`denylist.py check`、`bundle.py`、`settings.py check` 對沒裝的 Claude Code 層一律 SKIP、0 FAIL；判法統一用 `check.py` 的 `agent_layer_installed`（設定 `agent_layer_dir`）；疊上該層照常檢查。`check.py` 預期結果只寫在 `docs/INSTALL.md` 第 5 步，其他文件連過去。
- 清掉誤報與預期 WARN 後，WARN 基準歸 0；`check.py` readme-drift 可登記不必改 README 的提交（`ignore_commits`，每筆附理由）。
- `check.py` 新增 `bundle-triggers`（lead、sub-lead 用到的規章要有 bundle 條目或觸發點）、`md-body`（fm-16）、`path-sep`（pl-16）；後 2 項只 WARN、只看相對 HEAD 改動的 `.md`。
- git hook 只用 `pre-commit install` 1 條路徑裝；`page-shot` 測試沒 `npm install` 時 SKIP；`docs/INSTALL.md` 每步改勾選清單，補 git 身分設定與測試時長。

#### 卡工具
- 交件把關：`accept`、`dispatch` 寫入前檢查並在鎖內改 lead 卡 Running；worker 不可改 owner；owner 對不到行程時照啟動紀錄關 worker。
- 新子指令與欄位：`scope`、`search`、`list --ready`（卡檔頭 `depends`）、`list`／`show --json`、`state --value`；卡樣板加共通 Done when。
- `dispatch` 從設定讀啟動器；沒有啟動器時只建卡並印手動開 session 的步驟（見 `docs/manual-flow.md`）；`AI_ROOT` 跟所在 repo 不同時 WARN。
- 修正：`stats` 只算退回動作行、State 超長給截點、`do --add` 展開目錄並擋別張卡。

#### 交棒與開場包
- `handoff.py start` 預設先放行並關前任，前任行程已不在算 SKIP；`--next-from` 讀檔當 Next，超長截斷附全文；`--reply` 讓不能寫 `records/raw` 的角色用草稿交棒；證據字中英不分大小寫，缺回覆檔時提示 `--reply`。
- `handoff.py check` 擋 Running 還列著已 done 的卡。
- `bundle.py`：lead 卡 Must 段全 done 時只留 1 行指回卡檔（`card_drop_done`）；開場包上限內。
- `session_stop.py`：目標行程不在一律 SKIP；`--stale-predecessors` 關待命過久的前任；Windows 行程清單強制 UTF-8。

#### 規章
- 新增 `10_rulebook/40_domains/public-product.md`（卷代號 pb：公開前檢查、隱私、授權）。
- 通用條文更新：外部內容、同層衝突取新、te-16（測試失敗改程式不改測試）、路徑一律用 `/`（pl-08、pl-13、pl-16）、au-06 授權傳遞、ex-18 首行時刻、wf-05 大型案評估欄 `assessment`。
- `lead.md` 縮到開場包上限內；規章、工具與測試去掉內部卡號與研究出處，寫成規則本身；不綁特定廠商的條文改中立說法。

#### 說明文件
- `README.md`、`docs/index*.html`、`llms.txt`、`repo-meta.md`：3 包對照表與適用對象（「不必寫程式，但要看懂 AI 回報」）；3 包表只定義在 fujie 1 處，其他包連過來。
- 中文說明頁的規章表改每檔 1 句中文；份數與條數由規章算出。
- 新增 `docs/manual-flow.md`（沒有啟動器時的手動流程）、`docs/misconceptions.md`（常見誤解）、`docs/rule-change-checklist.md`（改規章自檢）。
- `docs/REFERENCE.md`：已知限制（跨家派工未支援、20 個以上 session 並行未實測）；用別家 AI 的最小用法（不接廠商層也能產開場包）。
- 新增 `CONTRIBUTING.md`（含同步紀錄：匯出時刻意剝除的類別、刻意差異；維護方式：無固定時數、盡力維護）、`.github/` issue 與 PR 範本。

#### 其他工具
- `safe_delete.py --apply` 搬完印垃圾夾總大小；`patch-stage paste` 只寫入對現行樹檢查過的 patch；`backup` skill 補還原步驟。
- 測試 fixture 換成合成值；工具檔頭補用途、用法、結束碼標籤。

### 遷移步驟 Migration steps
1. `git pull`。
2. 本版改了 `10_rulebook/bundles.json`、`10_rulebook/enforcement.json`、`20_shared/30_tools/cli/check/config.json`、`20_shared/30_tools/cli/check/warn-baseline.json`；自己改過這 4 檔的人，pull 有衝突時保留新增的鍵再合併自己的值；沒改過的不必做其他事。
3. 跑 `python 20_shared/30_tools/cli/check/check.py`，結果照 `docs/INSTALL.md` 第 5 步判讀。

### 已知問題 Known issues
- 見 `docs/REFERENCE.md`「已知限制」。

## 2026-12-04 首次公開 First public release
### 變更 Changes
- 首次公開：規章、工具、測試、說明頁。

### 遷移步驟 Migration steps
- 無（首版）。None (first release).

### 已知問題 Known issues
- 見 `docs/REFERENCE.md`「已知限制」。
