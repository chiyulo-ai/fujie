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
#### 首次公開後新增（每項附原因）
- CI：新增 `.github/workflows/ci.yml`，在 Ubuntu 與 macOS 跑 `docs/INSTALL.md` 第 5 步的 3 個檢查；`run_tests.py` 可用 `RUN_TESTS_FULL_OUTPUT=1` 印完整失敗輸出。原因：本包只在 Windows 11 驗過，需要在其他系統找出問題；這不代表 Linux、macOS 已可用。
- Linux、macOS：PowerShell 指令裡用 `\` 寫的路徑，守門照夾分隔判；macOS 讀得到行程建立時間與負載。原因：CI 第 1 次跑出來，守門在這些系統漏擋保護路徑、誤擋正常路徑，macOS 沒有 `/proc`；實機仍未驗。
- 卡號依角色分字首（lead、sub-lead、worker 等），號碼全域連續；session 名帶角色與卡號，審查者名帶受審卡號，子線名帶任次。原因：多條線並行時，看卡號、session 名就知道是誰、在做哪張卡，不必再查紀錄；舊卡不改號，工具新舊名都認。
- `card.py`：狀態加 `cancel`（`--reason` 記 Log，worker 端與卡 owner 本人不能自己取消）；卡有 `verify` 時到 done 先跑，失敗就擋（`--skip-verify "<理由>"` 略過並記 Log）；新增 `card.py board`，把大事表和卡狀態對成進度表（唯讀）。原因：不做的卡原本只能硬標 done，進度失真；done 沒驗就算數，壞結果會流到下一棒。
- `card.py dispatch`：用電池時改看 `cpu_pct_battery`，電量到底線也擋。原因：筆電拔電時開太多 session 會拖垮整台。
- 送審後不必再開檢查卡；等審超過 `review_wait_minutes` 豁免失效。原因：已有人審的卡重複開檢查卡是浪費，但審查卡住太久仍要有人追。
- 守門：保護路徑錨定 repo 根；刪除指令只認整個字；`Remove-Item env:` 放行；sub-lead 關閉條件認新的 `sub-` 名。原因：巢狀專案裡的規章副本、含 clean 字樣的路徑、清環境變數原本會被誤擋。
- 規章強制：wf-11（指定路徑要審）、lc-16、fe-21 改由程式檢查；`enforcement.json` 與 denylist 的條號對齊，stop-gate 子規則對到條號，新增 `registry-consistency` 檢查。原因：只寫在文字裡的規則常被漏做，改成程式擋；登記兩處不一致時，查不出哪條規則真的有在擋。
- `check.py` 每次執行記 1 行到 `20_shared/20_work/usage/check_runs.jsonl`，FAIL 摘要附 1 行改法；新增 `rule-stats` 工具統計各規則擋了幾次。原因：要知道哪條規則有效、哪條從沒觸發，才能決定改或刪；看到 FAIL 不必再翻文件找改法。
- 規章：worker、reviewer 不設交棒門檻；子線派工稿只讀當次；`identity-read` 只登記 sc-03，其餘互引。原因：短命角色交棒反而多耗輪次；同一件事登記在多處容易改了一處漏另一處。
- 說明文件：README 縮短，寫明定位（人和 AI 共用的資料夾、人機協作工作流；也是 1 人帶一隊 AI agent）與長期維護範圍；新增 `docs/misconceptions.md` 誤解清單；`docs/REFERENCE.md` 公司夾用語改寫。原因：README 太長，第一次看的人抓不到重點；原說法「幾乎人人有工作」是對讀者的假設，不是放公司夾的理由。
- `patch-stage`：新增清冊流程 `status`、`check --ledger`（乾淨副本疊套並跑驗法）、`apply`（核審查結論與授權行、套、驗、commit，失敗自動撤回）、`revert`。原因：多份 patch 疊套時，單份 check 過不代表套完後檢查也過；套用要有閘門，不靠人記步驟。
- `card.py`：Scope 可寫行用描述指位置（「位置以…為準」）時擋下，要寫寫入目標的字面路徑。原因：反引號裡的路徑只是指標，放行後實際寫入範圍不明。
- `handoff.py`：交棒轉向時同步改寫 Scope 的回報對象；被擋時提示 `--user-order`。原因：worker 照舊名回報；使用者下令立即交棒時卡在待命時間。
- 規章 rs-19、設定 `common.session.subagent_quota`：worker、reviewer 可開子代理，同級同時有上限、較低級不限、高於自己擋；denylist 新增 `agent-quota` 守門，reviewer 不再整個禁開子代理。原因：大檔閱讀與搜尋交給較低級子代理省額度，同時防止開太多同級子代理。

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
- 補記：首次公開已含 worker、reviewer 工作中不在終端出文字、收尾固定 1 行（ex-18、`common.reply.worker_final_format`）；先前漏記。原因：短命角色中途的計畫、進度文字沒人讀，只耗額度；問題寫卡並報 lead 才留得下。自動提醒的 hook 屬 Claude Code 層，見 fujie-claude-code。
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

#### Claude Code 層併入本包
- 原 `fujie-claude-code` 的啟動器、hooks、看門與 Claude Code 設定表併入本包，原變更紀錄見 `docs/changelog-claude-code.md`，用法見 `docs/claude-code.md`。原因：2 個 repo 要各自 clone 再疊檔，版本容易對不上；併成 1 包後 clone 1 次就好。
- `.claude/settings.json` 改為選配：包內只附 `.claude/settings.example.json`，要啟用的人自己複製。原因：放在根目錄會套到每個用 Claude Code 開本包的人（對話紀錄保留 36500 天、關內建 skill、connectors、workflows、deny 清單）。

### 遷移步驟 Migration steps
1. `git pull`。
2. 本版改了 `10_rulebook/bundles.json`、`10_rulebook/enforcement.json`、`10_rulebook/denylist.json`、`20_shared/30_tools/cli/check/config.json`、`20_shared/30_tools/cli/check/warn-baseline.json`；自己改過這 5 檔的人，pull 有衝突時保留新增的鍵再合併自己的值；沒改過的不必做其他事。
3. 跑 `python 20_shared/30_tools/cli/check/check.py`，結果照 `docs/INSTALL.md` 第 5 步判讀。

裝過舊 `fujie-claude-code` 的人（把它的檔複製進 `fujie`）：上面第 1 步的 `git pull` 會拒絕覆蓋或衝突，照下面其中一條做。指令用 Git Bash 或 PowerShell。只在 Windows 試過；Linux、macOS 未試。
If you copied `fujie-claude-code` into `fujie`, use one of these two paths instead of a plain `git pull`.

A. 疊上去的檔沒有提交過（`git stash -u` 也會收走你自己的未追蹤檔與改動，要從 stash 拿回；stash 保留不丟）：
```
git stash push -u -m before-layer-merge
git pull
# 下一行重新啟用選配設定；.claude/settings.json 還在時會報 FileExistsError、不動原檔。要拿回自己原本沒提交的那份，跳過下一行，改跑：git restore --source="stash@{0}^3" -- .claude/settings.json
python -c "d=open('.claude/settings.example.json','rb').read(); open('.claude/settings.json','xb').write(d)"
git diff HEAD "stash@{0}^3" -- <你改過的層內檔>          # 改動手動套回
git diff --stat "stash@{0}^1" "stash@{0}"                     # 你對原本已追蹤檔的改動
git diff "stash@{0}^1" "stash@{0}" --output=../my-edits.patch -- <檔>
git apply ../my-edits.patch                                   # 套不上就手動改
git restore --source="stash@{0}^3" -- <你自己新增的檔>
```
B. 疊上去的檔已提交在本機（沒提交的改動與未追蹤檔可以留著；`git pull` 說某個改過的檔會被覆蓋時，先自己提交該檔再 pull）。pull 會停在 add/add 衝突：只對衝突檔取上游版，再從 `HEAD^1` 把自己的改動套回；`.claude/settings.json` 會留著：
```
git pull --no-rebase
git diff --name-only --diff-filter=U                          # 衝突檔
git checkout --theirs -- $(git diff --name-only --diff-filter=U)
git add -- $(git diff --name-only --diff-filter=U)
git commit --no-edit
git diff HEAD^1 HEAD -- <你改過的檔>
```
只用 `git pull -X theirs` 不夠：`launch.sh` 仍會衝突（檔案權限位元，Windows 上看到）。

### 已知問題 Known issues
- 見 `docs/REFERENCE.md`「已知限制」。

## 2026-12-04 首次公開 First public release
### 變更 Changes
- 首次公開：規章、工具、測試、說明頁。

### 遷移步驟 Migration steps
- 無（首版）。None (first release).

### 已知問題 Known issues
- 見 `docs/REFERENCE.md`「已知限制」。
