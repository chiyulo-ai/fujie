---
type: README
title: 卡
status: draft
---
# 卡

lead 卡與任務卡放這裡；專案卡是專案夾的 `card.md`。格式照施工約定第 7 節（`20_work\build\contract.md`）。

## 建
- 只用工具建：`python 20_shared\30_tools\cli\card\card.py new --kind lead|project|task --title <一句> [--name <短名>] [--project <專案夾>] [--rules a,b] [--tier strong/medium] [--drive auto|wait] --apply`
- 號：機器字首＋4 位數（筆電 `L`、Linux 機 `X`）。字首讀 `10_rulebook\50_settings\machines\<機器>.json` 的 `card_prefix`；讀不到時 Windows 用 `L`、其餘用 `X`
- 取號鎖 `.counter.json`，取「計數檔」與「現有卡號」較大者 +1；兩台各用自己的字首，不相撞
- lead 卡短名以 `lead` 開頭；任務卡檔名 `<id>_<短名>.md`；短名不含空白與 `\ / : * ? " < > | [ ]`

## 改
- 檔頭：`card.py set <id> --status doing --owner <session> --previous <session> --apply`
- State：`card.py state <id> --now … --next … --waiting … --open … --running … --notes … --apply`（原地改寫指定的項）
- Log：`card.py log <id> "<一行>" --apply`（自動加時刻）
- Decisions 同樣只加不改，每行以 `YYYY-MM-DD HH:mm` 開頭
- 查格式：`card.py lint`（全部卡，含專案的 `card.md`）

## 段與欄
- 段：Goal、Done when、Scope、State、Decisions、Log、Result
- State 6 項：Now、Next、Waiting（等什麼｜`until: 2026-11-22T03:00`）、Open（要使用者決定的事）、Running（在跑的 session、子代理）、Notes；15 行內
- `status`：todo｜doing｜blocked｜review｜done。`drive`：auto｜wait
- `owner`：負責的 session；`previous`：交棒待命中的前任
- State 就是交接；交棒流程見 `20_shared\30_tools\cli\handoff\README.md`

## 這裡的檔
| 檔 | 是什麼 |
|---|---|
| `_template.md` | 樣板；`card.py new` 讀它，`<id>` 等佔位字由工具填 |
| `.counter.json` | 各字首最後用掉的號；只由 `card.py` 改 |
| `<id>_<短名>.md` | lead 卡、任務卡 |

- 完成的卡不刪
