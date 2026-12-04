---
type: README
title: 工作夾
status: draft
---
# 工作夾

session 之間共用的工作狀態：卡、紀錄、待併清單、試用、臨時檔、執行期檔。

| 路徑 | 是什麼 | 進 git |
|---|---|---|
| `cards\` | lead 卡與任務卡（專案卡在專案夾的 `card.md`）。State 就是交接 | 是 |
| `records\user\` | 使用者原話，整理後 1 天 1 檔＋索引 | 是 |
| `records\sessions\` | 每個 session 的前情 5 行＋最後回覆 | 是 |
| `records\raw\` | hook 存的原文與最後回覆 | 否 |
| `inbox.md` | 教訓與長期決定的待併清單 | 是 |
| `trial\` | 外來角色的試用夾 | 否 |
| `scratch\` | 臨時檔 | 否 |
| `usage\` | 執行期檔（額度、session 狀態、暫停旗標、遭擋紀錄） | 否 |
| `build\` | 施工文件（約定、工作清單） | 是 |
| `publish\` | 公開發布用的乾淨匯出包，每次由正本重產 | 否 |

## 工具（`20_shared\30_tools\cli\`）
| 工具 | 用途 |
|---|---|
| `card\card.py` | 建卡、查格式、改檔頭、State、Log |
| `handoff\handoff.py` | 交棒：check、start、takeover、reclaim、release |
| `session-stop\session_stop.py` | 關同一張卡的前任，或自己開的接手者 |
| `records\records.py` | 原話彙整、整理後存檔、session 紀錄 |
| `archive\archive.py` | 列出該封存的舊 session |

## 規定
- 卡只用 `card.py` 建；State 6 項、15 行內、原地改寫；Decisions、Log 只加不改。
- State 只在 5 個事件點寫，跟著當步的工具呼叫一起送：完成一項並有證據｜派出或收回 worker｜出現要使用者決定的事｜開始超過 10 分鐘的步驟之前｜交棒前。
- 教訓與長期決定先進 `inbox.md`；累積 10 筆或規章改版時併回規章，併完刪。單一 AI 的錯移到該家的 `notes.md`。
