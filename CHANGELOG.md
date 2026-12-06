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

## 未發布 Unreleased
### 變更 Changes
- `docs/index.zh-TW.html` 規章各檔重點表：反引號改成程式碼樣式顯示，`public-product.md` 補中文標籤「公開產品」。原因：原本反引號照字面印在頁上，且該檔是 29 列中唯一沒有中文檔名的。
- `check.py`：沒裝 Claude Code 層（`20_shared/10_agents/claude-code`，在 fujie-claude-code）時，`launch-settings`、`denylist` 改 SKIP，`enforcement-registry` 略過登記在該層的實作與測試路徑；新設定 `agent_layer_dir`。原因：本包單獨用時這 3 項必 FAIL，檢查本包自己應 0 FAIL；疊上該層後照常檢查。
- `denylist.py check`：沒裝 Claude Code 層時只驗清單格式、印 SKIP、結束碼 0，判法同 `check.py` 的 `agent_layer_dir`；裝了層照舊比對設定檔。原因：本包單獨跑時找不到 `.claude/settings.json` 與角色設定檔，必回 1，跟 `check.py` 的 SKIP 不一致。
- 新增 `CHANGELOG.md`（本檔）、`CONTRIBUTING.md`、`.github/` issue 與 PR 範本。
- 新增 `docs/misconceptions.md`（常見誤解）、`docs/rule-change-checklist.md`（改規章前自檢與變更摘要範本）。
- `docs/INSTALL.md` 每步改成 `- [ ]` 勾選清單。
- `10_rulebook/README.md` 加指向：最小入口 Charter 100、本檔、改規章自檢清單。
- `30_workspace/30_projects/_template/` 加 `index.md` 索引範本。
- 首頁文案（批 A）：`README.md`、`docs/index.html`、`docs/index.zh-TW.html` 加 3 包表與適用對象；「不必會寫程式」改成「不必寫程式，但要看懂 AI 回報」；新增 `llms.txt`；`docs/REFERENCE.md` 加已知限制（跨家派工未支援、20 個以上 session 並行未實測）並去重（commit ddfd076、062dcef）。原因：原措辭讓人以為完全不需技術背景，實際要能讀 AI 回報。
- 卡工具與檢查（批 C）：`card.py` 的 dispatch、accept 改在 `edit_card` 鎖內讀寫 lead 卡 Running，加並行測試；`check.py` 新增 `bundle-triggers`：lead、sub-lead 會用到的規章檔要有 bundle 條目或 on_demand 觸發點；`10_rulebook/bundles.json` 照此補觸發點（commit 2dd8a19、4664530）。原因：多個 session 同時派工、收件時 Running 會互相覆蓋；bundle 漏列規章時 lead 讀不到。
- 方案一覽：`README.md`、`docs/index.html`、`docs/index.zh-TW.html`、`llms.txt`、`repo-meta.md` 的「方案一覽：（待定）」改列 3 包與連結。原因：3 包定案全列，原本寫待定。
- `CHANGELOG.md` 原因欄去掉日期時刻與引述，改寫成通用原因。原因：公開包不留維護者私人對話紀錄。
- `20_shared/30_tools/cli/usage/tests/fixtures/usage_screen_20261128.txt` 換成合成值（同檔名、同位元組格式；方案名、額度讀數、時區、日期皆假），`test_usage_screen.py` 預期值同步。原因：原檔是真實 `/usage` 畫面，含額度讀數與方案名，公開包白名單判為不該公開。
- `CONTRIBUTING.md` 加「同步紀錄」段：上次整包匯出日期（2026-12-04，commit 2091ef6）與匯出時刻意剝除的類別。原因：本包從維護者私有工作區匯出，原本沒寫何時匯出、哪些檔是刻意不帶（backlog #13）。
- `CONTRIBUTING.md` 同步紀錄補 1 行：規章條文的匿名（卡號、lead 任期號、時刻）與通用化（`machines.md`、`enforcement.json` 排程名與 pay_guard 說明）是刻意差異。原因：對照維護者自用版後判為刻意，不是漏同步；寫明免得讀者誤報（backlog #14、#15）。
- `20_shared/30_tools/skills/new-project/chapter-index.html` 加範本說明：`c1-definition.html`、`c2-architecture.html` 是檔名示例、本夾沒有，並指向 `example-menu.html`。原因：範本頁的這 2 個連結點了會找不到（backlog #12）。
- `check.py` 新增 `md-body`（fm-16：內文 `#` 標題至多 1 個、不跳級、清單用 `-`）、`path-sep`（pl-16：倉內路徑用 `/`）2 項，只 WARN、`--strict` 不升 FAIL、不進 warn 基準、不在提交前子集，只看相對 HEAD 改動的 `.md`；加 `tests/test_md_style.py`。規章同步：`formats.md` 加 fm-16 與「寫 `.md` 檢查清單」表、fm-02 範圍改「系統寫的 `.md`」（專案資料可自訂欄，仍要能解析）；`placement.md` pl-16 改成一律用 `/`；`enforcement.json` 登記 2 項。原因：維護者自用版已定全倉 `.md` 一種寫法並落地這 2 項檢查，公開包同步；只看改動檔，舊檔不洗版。
- `10_rulebook/` 同步維護者版通用條文：外部內容 2 條、同層衝突取新、te-16（測試失敗改程式不改測試）、nm-03 編號檔、sr-18、pl-08/13/16 路徑一律用 `/`、wf-11/20、au-06 授權傳遞、ex-18 首行時刻、lead 4 段（commit 96ae20e）。原因：維護者自用版已改這些通用條，公開包落後；個人流程（貼上檔例外）不收。
- `bundle.py` 新增 `card_drop_done`：lead 卡 Must 段每列都已 done 時，開場包只留 1 行指回卡檔（commit 47d8795）。原因：段落已全部完成仍整段附上，浪費開場 token。
- `session_stop.py`：目標行程已不在一律 SKIP；新增 `--stale-predecessors` 關待命超過上限的前任；Windows 行程清單強制 UTF-8，讀不懂時 WARN、當作沒有行程（commit 8979506）。原因：行程不在時被拒會中斷交接鏈；前任閒置長開；中文字元讓 JSON 解析失敗。
- `card.py`：worker 不可改 owner；owner 對不到行程時照啟動紀錄關唯一的 worker；accept 遇壞的啟動紀錄或讀不懂的行程清單 WARN 照收；trim 保留看不懂到期寫法的授權行與 denylist consent 引用的句；README 補 dispatch 乾跑、並行派工、owner 規則（commit 42bdd49）。原因：worker 改 owner 會讓 accept 找不到行程而漏關。
- `handoff.py start`：預設先放行並關前任，行程已不在視為 SKIP；`--next-from` 讀檔當 Next 並查長度；未到交棒門檻要 `--reason` 寫進 Log；`--reply` 讓寫不進 `records/raw` 的角色用 scratch 草稿交棒；takeover 算不出前任用量時 Log 記 1 行原因（commit 7c83cdb）。原因：前任待命時要另跑 release 與 session_stop，常漏或重送。
- `10_rulebook/bundles.json` 加 `card_drop_done` 與授權行設定（commit cfee9ac）。原因：bundle 工具已支援這 2 項，設定檔要有對應條目才生效。
- `check.py`：只裝本包時 settings-ref、no-model-names 的預期 WARN 改 OK（同 agent layer 判法，疊上該層照常檢查）；co-no-abs-path、te-no-real-path 登記 Edge 預設路徑與路徑偵測 fixture 為例外並附理由；登記表新欄 `marker_exempt`；`rule_volumes` 加卷代號 pb；readme-drift 在之後提交改過 README 就不再列舊提交；README 路徑改 `/`（commit b4caae2）。原因：照 README 只裝本包時 WARN 全是預期狀況，新 WARN 被蓋住。
- `20_shared/30_tools/cli/check/warn-baseline.json` 重設為清完誤報後的現值，超基準剩 co-header、bundles、enforcement-registry 3 項（commit 6e51b6b）。原因：基準仍是舊數，超基準 6 項蓋住新 WARN。
- 新增 `10_rulebook/40_domains/public-product.md`（卷代號 pb：公開前檢查、隱私、授權），在 `10_rulebook/README.md`、`glossary.md`、`origins/domains.md` 登記；`enforcement.json` 補只在內文提到的檢查例外；WARN 基準重設（commit e954509）。原因：本包給外人用，對外產品條文原只在維護者版。
- `denylist.py`：沒裝 Claude Code 層的判法改用 `check.py` 的 `agent_layer_installed`（1 處定義），刪 `AGENT_LAYER` 後備常數，沒有 check 設定檔算已裝；README 路徑改用 `/`（commit 87b7b34）。原因：同一判法 2 處定義會分歧。
- `safe_delete.py --apply` 搬完印垃圾夾總大小，量不到只 WARN；`page-shot` 測試在 browser-driver 未 `npm install` 時實截各項 SKIP，參數拒收項照跑（commit 6d371a1）。原因：方便使用者決定何時清垃圾夾；沒裝選用套件不該整組失敗。
- cli 6 檔（`library.py`、`office_com.py`、`records.py`、`run_tests.py`、`safe_delete.py`、`usage_screen.py`）檔頭補「用途」／`Purpose:`、`Exit codes:` 標籤，內容不變。原因：`check.py` co-header 認標籤，缺標籤報 WARN。
- skill 範例 2 檔（`deliverable-methods/examples/budget_flow.py`、`xlsx/examples/budget_example.py`）檔頭補 `Purpose:`、`Exit codes:` 標籤。原因：同上，co-header 報 WARN。
- `bundle.py`：notes 檔不存在且沒裝 Claude Code 層時印 `SKIP`、不算警告，判法用 `check.py` 的 `agent_layer_installed`（1 處定義）；裝了層卻缺 notes 仍 WARN；補 2 個測試。原因：只裝本包時 notes 在 fujie-claude-code，必然不存在，`check.py` bundles 每次報 WARN 屬預期狀況。
- `20_shared/30_tools/cli/check/warn-baseline.json` 重設：co-header 8、bundles 4 清為 0，只剩 readme-drift 6（只加檔頭標籤的那次提交沒改各工具 README，最近 20 個提交滾出後消失）。原因：清完 WARN 後基準仍是舊數，新 WARN 會被蓋住。
- `docs/index.zh-TW.html`：規章各檔重點改每檔 1 句中文，註記改為「條文原文仍是英文」；補漏列的 `public-product.md`（commit 9b06103）。原因：中文頁原本放英文 Brief，中文讀者看不懂。
- `card.py` 同步維護者版：accept、dispatch 寫入前把關；新增 `scope` 子指令；reject 送通知；stats 計退回次數；`do --add` 目錄展開、指到別張卡改 FAIL；lint 查卡號；`state --value`；檢查卡歸屬改看派工行；README 補 checks 段 pending 卡歸屬（commit 137809c、da32ec8、c7505a5、2d38b03、eaaac1d、ee10dfd、5cad385）。原因：交件把關落後維護者版。
- `handoff.py`：check 擋 Running 列到已 done 的卡；`--next-from` 超長時截斷並附全文；takeover 的 `--next` 省略時用卡上 Next；README 第 1 步去重（commit e4f53f6、f445284）。原因：交棒時 Running 殘留已結案的卡、Next 過長或要重打。
- `patch-stage` 新增 `paste`：只把對現行樹 check 過的 patch 寫進貼上檔（commit 3ab6dcb）。原因：一次交多份 patch 時 HEAD 已前進，部分 patch 貼上才失敗。
- `backup` skill 補還原步驟（commit 67ad612）。原因：原本只寫怎麼備份，沒寫怎麼還原。
- `check.py` readme-drift 新增 `ignore_commits` 忽略清單，每筆要附理由、hash 至少 7 字；登記只改 bundle 快取的提交；`warn-baseline.json` 重設為 0 項（commit 7d71e6c、7fac3b7、e17c4b3）。原因：只改檔頭註解等不需改 README 的提交一直列 WARN，要等 20 個提交滾出才消。
- `bundle.py`：判斷是否裝 Claude Code 層時，同一路徑的 `check.py` 只載入 1 次（commit 5e833d5）。原因：原本每次判斷都重新執行整份 `check.py`。
- `card.py`：卡檔頭新欄 `depends: [<id>, …]`，`list --ready` 只列 depends 都已 done 的 todo 卡；`list`、`show` 加 `--json`；新增 `search` 全文找卡；卡樣板 `20_shared/20_work/cards/_template.md` 加共通 Done when 行，`new`、`dispatch` 預設接在 `--done` 後，`--no-dod` 不附；README「lead 常用組合」段縮短，細節移到「do、state 細節」段（commit 27e8d64）。原因：派工要能用程式算出可開的卡；共通 Done when 省手寫、少漏；hook 與腳本讀卡不必解析表格；找舊決定、舊證據不必逐檔 grep。
- `card.py`：stats 只認退回動作行；State 欄超上限時多給上限內最後句號或分號的截點（commit 137809c）。原因：「退回後補齊」等字樣原被誤算成退回；超長時要自己找截斷處。
- `settings.py check`：沒裝選配廠商層時每個廠商印 1 行 SKIP 附引用數，摘要標 OK、結束碼不變；`docs/REFERENCE.md` 同步改寫；README 倉內路徑改 `/`（commit 92a1196、a713f25）。原因：原本逐筆印 12 行 WARN、摘要也標 WARN，新使用者以為有問題，且跟 `check.py` 同類項的 SKIP 不一致。
- `docs/REFERENCE.md`「用別家 AI」前加最小用法：不接廠商層也能產開場包，當第一句貼給任何 AI；寫明守門與看門不生效、他家未實測（commit 5df8f9f）。原因：原本要先填 6 張廠商子表才起得了 lead。
- `docs/INSTALL.md`：骨架描述改成附無依賴自檢 `check.py`，註明驗證時入口檔會讓 git status 不乾淨；`check.py` 預期結果改成 0 FAIL、SKIP 3；補測試時長與第 1 張卡的第一句範例（commit bf3fd6c）。原因：舊寫 3 項 FAIL 已過時；第 1 張卡全空時使用者不知怎麼開口。
- `README.md` 快速開始：補裝 pytest、測試時長（AI 代跑常被 2 分鐘逾時中斷）與跑完後的下一步；骨架描述改成附無依賴自檢（commit de4594c）。原因：`run_tests.py` 用 pytest 跑，沒裝第一步就失敗；跑完測試不知道接著做什麼。
- `10_rulebook/60_roles/lead.md`：縮字讓 lead 開場包回到 30000 上限內（單裝約 28400）；內部卡號引用改寫成規則本身；補回縮字誤刪的背景輪詢規則 reviewers 等 4 處（commit f4758c3、9df5dd3、3114fc1）。原因：開場包超過上限；公開包讀者查不到內部卡號；誤刪讓規則範圍變窄。
- `10_rulebook/10_collaboration/workflow.md` wf-05：大型案產出加評估結論，`definition.md` 欄 `assessment` 填 `go｜needs-clarification｜kill` 加 1 行理由，只有 `go` 算談定，`kill` 照理由結卡（commit c6589e1）。原因：「談定」要有可查欄位。

### 遷移步驟 Migration steps
1. `git pull`。
2. 本段改了 `10_rulebook/bundles.json`、`10_rulebook/enforcement.json`、`20_shared/30_tools/cli/check/config.json`、`20_shared/30_tools/cli/check/warn-baseline.json`；自己改過這 4 檔的人，pull 有衝突時保留新增的鍵再合併自己的值；沒改過的不必做其他事。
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
