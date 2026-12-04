---
type: README
title: 各家 AI
status: draft
---
# 各家 AI

各家 AI 專屬的東西。1 家 1 夾。

| 夾 | AI | 狀態 |
|---|---|---|
| `claude-code\` | Claude Code（主要） | 啟動器、角色設定檔、hook、狀態列。見該夾 `README.md` |
| `_template\` | 接新 AI 的樣板 | 要交的 5 樣，各 1 個空樣板 |

- 只屬於某一家的東西放那一家的夾。Claude Code 另外用根的 `.claude\settings.json`（只留保護型設定）。
- 規章、卡、開場包是純文字，不依賴哪一家的功能。
- 接新的一家：複製 `_template\` 成 `<家名>\`，5 樣填完、冒煙測試過才算接上。設定子表另在 `10_rulebook\50_settings\agents\<家名>\`。
- 只有這一家才會犯的錯寫在它的 `notes.md`，只注入給這一家。
- 帳密不放這裡：`20_shared\40_identity\`。型號不寫在這裡：`10_rulebook\50_settings\`。
