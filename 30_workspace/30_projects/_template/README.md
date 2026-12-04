---
type: Readme
title: _template（專案樣板）
status: draft
---
# _template（專案樣板）

新專案的空樣板。開新專案照 skill `new-project`（`20_shared\30_tools\skills\new-project\SKILL.md`）。

## 正本在哪
| 項目 | 正本 | 本夾 |
|---|---|---|
| 夾骨架說明 | `20_shared\30_tools\skills\new-project\project-skeleton.md` | 只寫指向 |
| `definition.md` 8 段範本 | `20_shared\30_tools\skills\new-project\definition-template.md` | `definition.md` 只寫指向 |
| `card.md` 格式 | `20_shared\20_work\build\contract.md` 第 7 節 | `card.md` 空樣板（本夾是正本） |
| `spec.json` 欄位 | 設計第 7 節；`engineering/delivery` dl-01 | `spec.json` 空樣板（本夾是正本） |
| `README.md` 骨架 | 本檔下方「新專案 README 骨架」 | 本夾是正本 |

## 用法
1. 建 `30_workspace\30_projects\<分類>\<英文小寫名>\`，照 `project-skeleton.md` 只建一定有的 3 檔與 `docs\menu\`。
2. `README.md`：複製下方骨架。
3. `definition.md`：複製 `definition-template.md` 的區塊。
4. `card.md`、`spec.json`：複製本夾的檔，填角括號處；`spec.json` 有程式要查的項目才建。
5. 在 `30_workspace\30_projects\README.md` 總表加 1 行。

## 新專案 README 骨架
```markdown
---
type: Readme
title: <英文夾名>（<中文叫法>）
status: active
---
# <英文夾名>（<中文叫法>）

<1 行：是什麼、給誰、解決什麼>

## 怎麼跑
- 開始：<指令或要開的檔；和 spec.json commands 一致>
- 測試：<指令>

## 夾內
| 路徑 | 內容 |
|---|---|
| `definition.md` | 專案定義 |
| `card.md` | 現況與下一步 |

## 狀態
- <1 行；詳見 card.md>
```
