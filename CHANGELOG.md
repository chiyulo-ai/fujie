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

### 遷移步驟 Migration steps
1. `git pull`。
2. 本段只有新增與文件改動，沒有改設定值、檔名、資料格式；不必做其他事。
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
