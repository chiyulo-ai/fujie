---
type: Guide
title: 審核的啟動檔
status: draft
---
# 審核的啟動檔

- `review.bat`：雙擊開審核 session。從本檔位置往上 3 層當根（`20_shared\60_review\launch\` 的上 3 層），確認有 `10_rulebook` 與 `20_shared` 後 `cd` 過去
- 清掉所有 `CLAUDE*` 環境變數，再跑 `claude --model <型號> --effort high --setting-sources user --settings review.settings.json -n folder-review --remote-control folder-review`（型號寫在 `review.bat`）
- `review.settings.json`：只加限制。擋讀寫 `20_shared\40_identity\`、`.credentials.json`、`.secrets*`、`git push`；關 auto-compact
- 首句叫它讀 `20_shared\60_review\README.md` 照做，用繁體中文回覆
- 只在使用者要審核時開
