---
type: Readme
title: components
status: draft
---
# components

共用零件：多個工具、頁面共用的程式與樣式。2026-11-21 自舊夾 `30_components` 複製（P4）。

| 夾 | 是什麼 |
|---|---|
| `ui\` | 全夾 HTML 共用的 design token、基底與元件 CSS、語音輸入 `mic.js` |
| `browser-driver\` | Playwright 依賴與 CDP 驅動函式庫；page-shot 用 |
| `usage-stats\` | 對話紀錄檔用量統計；handoff、watch 用 |
| `transcript-digest\` | 對話紀錄檔裁成審查輸入、遮罩；clean_review、folder-review 用 |
| `anthropic-api\` | API 呼叫、金鑰讀取、花費計算；clean_review、folder-review 用 |
| `spend-ledger\` | 跨工具 API 花費帳與月上限檢查；clean_review、folder-review 用 |

- 引用方式與測試見各夾 `README.md`
- 只放共用的東西；單一工具專屬的留該工具夾
