---
type: Index
title: 工具
status: draft
---
# 工具

全夾共用的工具。只屬於某個專案的工具放在該專案裡。

| 夾 | 內容 |
|---|---|
| `cli\` | 命令列工具，1 個工具 1 夾：建 card、safe-delete、跑測試、檢查、輸入收集表等 |
| `skills\` | skill，1 個 1 夾 |
| `dashboard\` | 儀表板 |
| `components\` | 共用 UI 元件 |
| `backup\` | 備份：不進 git 的重要資料清單 |

- 各工具的用法看該夾 `README.md`
- 程式裡的路徑：從檔案自身位置往上找，同時有 `10_rulebook` 與 `20_shared` 的那層當根，不寫死
- 程式做得到的事不用模型做（`20_shared\60_review\history\draft-v1-rules\60_models.md` 第 4 節）
