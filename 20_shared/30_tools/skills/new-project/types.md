---
type: Skill Reference
title: 類型與出口
status: draft
source: 改自舊夾 fake-it SKILL.md 第 6 節與 references\after-start.md
---
# 類型與出口

| 類型 | 命中詞（例） | 定案前 | 出口 |
|---|---|---|---|
| 程式 | 工具、程式、網頁、App、自動化、腳本 | 菜單（規則＋畫面） | `definition.md` → 拆任務卡 |
| 出遊 | 去、玩、旅行、聚會、活動 | 菜單（行程規則＋行程表） | `output\action-list.md`：誰、何時、做什麼、花多少、網址 |
| 研究 | 比較、選哪個、研究、評估 | 文字或菜單（候選表） | 選型決定單 → 使用者回「定 X」→ 記進 Decisions |
| 採購 | 買、換、預算 | 候選表，價格與規格要查過 | 選型決定單 → `output\action-list.md` |
| 文件 | 寫、報告、提案、SOP、簡報 | 大綱 | 清稿 `output\<名>.md` |
| 其他 | — | 文字 | 決定單 |

- 混合題：主類決定出口；副類的表（預算表、比較表）併進成品。
- 付款、訂位、寄信、下單：紅線，AI 只查價、比較、草擬，列在行動清單，由使用者做（`general/authority`）。
- 研究、採購的價格、規格、日期不用假值；要查並附完整網址與查詢日（`domains/research`、`data/sources`）。
- 未查證的值標 ◇；◇ 連 2 輪沒降，下一輪必查或列進決定單。
