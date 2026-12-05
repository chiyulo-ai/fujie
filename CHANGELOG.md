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
- 新增 `CHANGELOG.md`（本檔）、`CONTRIBUTING.md`、`.github/` issue 與 PR 範本。
- 新增 `docs/misconceptions.md`（常見誤解）、`docs/rule-change-checklist.md`（改規章前自檢與變更摘要範本）。
- `docs/INSTALL.md` 每步改成 `- [ ]` 勾選清單。
- `10_rulebook/README.md` 加指向：最小入口 Charter 100、本檔、改規章自檢清單。
- `30_workspace/30_projects/_template/` 加 `index.md` 索引範本。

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
