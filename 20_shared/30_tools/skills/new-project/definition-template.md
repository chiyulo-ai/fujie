---
type: Skill Template
title: definition.md 範本
status: draft
source: 設計第 7 節
---
# definition.md 範本

複製下方區塊到 `<專案>\definition.md`。小專案可以只留 Purpose、Done、Rules。

```markdown
---
type: Project Definition
title: <專案名>
parent: none              # 子專案寫上層 definition.md 的相對路徑，例 ../definition.md
status: draft             # draft｜active｜done｜frozen｜archived
rules: [engineering/code, engineering/testing]
---
## Purpose
- 做什麼：
- 給誰：
- 在哪用：

## Scope
- 做：
- 可讀寫的範圍：
- 願意花的時間與額度：

## Non-goals
- <刻意不做的事>｜代價：<不做會少什麼>

## Done
- **D1** <可檢查的結果>｜驗法：<指令、開哪頁看什麼>
- 分版時每版 1 組：`### v1`、`### v2`

## Rules
- **R1** 條件：<…>；動作：<…>；例外：<…>
- 能用程式查的放 `spec.json`，這裡不重複。條數多時拆 `rules\<主題>.md`，這裡只留目錄。

## Subprojects
| 名稱 | 路徑 | 邊界 | 狀態 | 依賴 |
|---|---|---|---|---|

## Open
- <還沒定的事>｜目前照：<預設做法>

## Decisions
- YYYY-MM-DD <決定>｜出處：<原話檔與時刻，或 docs\menu\answers.md 第 N 輪>
```

## 規則
- R 編號沿用菜單的編號，不重編；分章菜單的 `2R3` 照抄。
- Decisions 只加不改。
- 子專案：母專案的 Purpose、Non-goals、Rules 對子專案生效；子專案只能補充或收窄。母專案另寫整合層的 Done。最多 2 層，再細用卡。
- 同一條規定出現在 2 個專案以上：提案升到專題卷，專案只留引用。
