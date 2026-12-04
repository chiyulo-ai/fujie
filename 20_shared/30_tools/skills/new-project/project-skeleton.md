---
type: Skill Reference
title: 專案夾骨架
status: draft
source: 設計第 16 節「專案夾」與第 7 節檔案表
---
# 專案夾骨架

```
30_workspace\30_projects\<分類>\<英文小寫名>\
  README.md        入口：是什麼、怎麼跑、夾內有什麼（一定有）
  definition.md    專案定義 8 段（一定有；範本 definition-template.md）
  card.md          專案卡：現在做到哪（一定有；格式 contract.md 第 7 節，kind: project）
  spec.json        程式可查的規定與值（有可查項才建）
  docs\            規劃與定案的菜單：docs\menu\00_idea.md、menu.html、r<N>.html、answers.md
  src\  tests\  data\  output\
  reference\       專案自己的參考資料，格式同 10_rulebook\80_library（有才建）
  changes\         已定案專案的改動提案 <名>.md（有才建）
  probe\           定案前的限時試驗程式（定案後刪）
  <子專案>\        同一套結構；最少 definition.md 與 card.md
```

- 夾名、檔名用英文；內文台灣用語（`data/naming`）。
- 建夾時只建一定有的 3 檔與 `docs\menu\`；其餘用到才建，不留空夾。
- 公司區 `30_workspace\10_company\` 不套這個結構。
- `spec.json` 每筆至少 `id`、`what`、`verify`（查法），只收真的有程式去查的項目。
