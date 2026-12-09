---
type: Guide
title: 參與方式 Contributing
status: draft
---
# 參與方式 Contributing
歡迎回報問題與提建議。中文、英文都可以；請寫你實際做了什麼、看到什麼。
Issues and pull requests are welcome in Chinese or English. Describe what you did and what you saw.

## 維護狀況 Maintenance
- 1 人維護，無固定時數，盡力維護；會讀每個 issue，但不保證回應時間。本段是 3 包維護說法的唯一出處。
- Maintained by one person, best effort with no fixed hours. Every issue is read; response time is not guaranteed. This section is the one place the maintenance terms of all three packages are stated.

## 專案狀態 Project status
- 本段是 3 包狀態字樣的唯一定義；各包 README 開頭只寫字樣並連到這裡。
- `preview`（預覽）：沒有正式 Release、只在 Windows 11＋PowerShell 7 驗證、有已知限制；規章與工具介面仍可能改，改動與遷移步驟寫進 CHANGELOG。
- `stable`（穩定）：有正式 Release（git tag）、至少 2 種作業系統驗證、已知限制不擋主要流程、不相容改動先在 CHANGELOG 公告。
- 現況：`fujie`、`fujie-claude-code`、`fujie-skeleton` 都是 `preview`。
- 文件檔頭的 `status:`（`draft`、`stable`）是該份文件的審定狀態，不是專案狀態。
- `preview`: no formal release, verified only on Windows 11 with PowerShell 7, known limitations; interfaces may still change. `stable`: tagged release, verified on at least 2 operating systems, no known limitation blocking the main workflow, breaking changes announced in CHANGELOG. All three packages are `preview`. A document's front-matter `status:` is its review state, not the project status.

## 同步紀錄 Sync record
- 本包從維護者自用的私有工作區匯出；上次整包匯出：2026-12-04（commit `2091ef6`）。之後文件（README、PORTING、[`docs/INSTALL.md`](docs/INSTALL.md)、[`docs/REFERENCE.md`](docs/REFERENCE.md)、說明頁、[`repo-meta.md`](repo-meta.md)）由維護者工作區的文件來源同步，其餘改動在本 repo 逐筆提交；變更見 [`CHANGELOG.md`](CHANGELOG.md)。
- This package is exported from the maintainer's private workspace; last full export 2026-12-04 (commit `2091ef6`). Since then, the docs (README, PORTING, [`docs/INSTALL.md`](docs/INSTALL.md), [`docs/REFERENCE.md`](docs/REFERENCE.md), the guide pages, [`repo-meta.md`](repo-meta.md)) are synced from doc sources in the maintainer's workspace; other changes are committed here one by one; see [`CHANGELOG.md`](CHANGELOG.md).
- 匯出時刻意剝除（依維護者的公開白名單）：個人區與公司區內容、實際工作卡與紀錄、額度讀數、金鑰與身分、本機設定與備份、碰憑證的工具、個人用途的 skill、上游授權未核的 skill、未清乾淨的試驗功能、只測已移除功能的測試。真實畫面錄製的測試樣本換成合成值。
- Deliberately stripped on export (per the maintainer's public whitelist): personal and company areas, real task cards and records, usage readings, keys and identity, machine settings and backups, credential tools, personal-use skills, skills with unverified upstream licenses, unfinished experimental features, and tests for removed features. Recorded screen samples were replaced with synthetic values.
- 規章條文與維護者自用版的字面差異也是刻意的：匿名（卡號寫成 `L####`、lead 任期號寫成 `lead<N>`、剝除時刻）與通用化（`machines.md` 不指定機器、`enforcement.json` 排程名與 pay_guard 說明改寫成公開版行為）。Wording differences in rule files are also intentional: anonymization (card numbers as `L####`, lead terms as `lead<N>`, times removed) and generalization (`machines.md` names no machines; schedule names and the pay_guard description in `enforcement.json` describe the public behavior).
- 所以本包少了這些檔是刻意的，不是漏掉；要回報缺檔請先對照上一行。Missing files in these categories are intentional.

## 回報問題 Reporting a problem
- 用 issue 範本：Bug 回報、建議。Use the issue templates (bug report, suggestion).
- 附上：作業系統、用哪家 AI、哪一包（`fujie`、`fujie-claude-code`、`fujie-skeleton`）、`check.py` 輸出。
- Include: OS, which AI agent, which package, and the output of `check.py`.
- 先看 [`docs/misconceptions.md`](docs/misconceptions.md) 與 [`docs/REFERENCE.md`](docs/REFERENCE.md)「已知限制」，可能已有說明。
- Check [`docs/misconceptions.md`](docs/misconceptions.md) and the known limitations in [`docs/REFERENCE.md`](docs/REFERENCE.md) first.
- 不要貼金鑰、帳密、個人資料。Never paste keys, credentials or personal data.

## 送 PR Pull requests
1. 大改先開 issue 說要改什麼，談好再做。Open an issue first for large changes.
2. 改規章：照 [`docs/rule-change-checklist.md`](docs/rule-change-checklist.md) 自檢，PR 說明貼變更摘要。
   Rule changes: run the checklist in [`docs/rule-change-checklist.md`](docs/rule-change-checklist.md) and paste its change summary into the PR.
3. 送出前在 repo 根跑：Before submitting, run at the repo root:
   ```
   python 20_shared/30_tools/cli/check/check.py
   python 20_shared/30_tools/cli/run-tests/run_tests.py
   ```
   結果判讀照 [`docs/INSTALL.md`](docs/INSTALL.md) 第 5 步。Read results per step 5 of [`docs/INSTALL.md`](docs/INSTALL.md).
4. commit 訊息格式由 `commit-msg` hook 檢查（`pre-commit install --hook-type pre-commit --hook-type commit-msg`）。
   The `commit-msg` hook checks the commit message format.
5. 由 AI 寫的 PR 也收；送出的人要自己看過內容並負責。
   AI-written PRs are fine; the person submitting reviews and owns the content.

## 授權 License
送進來的貢獻依 MIT 授權（[`LICENSE`](LICENSE)）。Contributions are licensed under MIT ([`LICENSE`](LICENSE)).
