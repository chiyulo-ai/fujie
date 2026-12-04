---
type: README
title: records
status: draft
---
# records

使用者原話與 session 紀錄。設計：`final2.md` 第 10 節「紀錄」。檔放 `20_shared\20_work\records\`。

## 指令
| 指令 | 做什麼 |
|---|---|
| `records.py collect [--since YYYY-MM-DD] [--transcripts <夾> [--agent <名>]] [--apply]` | 還沒彙整的原文彙成 `user\<日期>.pending.md`，每則 1 段：`### HH:mm｜<session>`＋原文 |
| `records.py finalize <YYYY-MM-DD> [--force] [--apply]` | 整理好的 pending 轉成 `user\<日期>.md`，重產 `user\index.md`，刪 pending |
| `records.py session <session 名> [--apply]` | 建 `sessions\<名>.md`：前情 5 行（空，light 級模型補）＋最後回覆全文；已有就只換最後回覆 |

- 會寫檔的指令預設乾跑，`--apply` 才寫；寫入一律暫存檔＋`os.replace`。
- 輸出 `[records] OK｜WARN｜FAIL …`。結束碼：0 成｜1 WARN（pending 還沒整理、缺最後回覆）｜2 FAIL（參數錯、檔不存在）。

## 來源
1. hook 存的原文：`records\raw\<session>\<時間>.md`，每檔 1 則使用者訊息。時刻取檔頭 `time`／`ts`，再試檔名（`20261122-031500` 等），最後用修改時間。檔頭 `session` 有值就當 session 名，否則用夾名。
2. 對話紀錄（給沒有 hook 的 AI）：`--transcripts <夾>` 讀該層 `*.jsonl`（子夾是子代理，不讀）。只取使用者打的文字：Claude Code 格式（`type: user`、不是 meta、不是子代理、不是工具結果）與一般格式（`{"role": "user", "content": …}`）；系統注入的標籤開頭不取。session 名＝`customTitle`，沒有就用 `<agent>-<檔名>`。
- 啟動器首句不收：整則等於 `launch.py` 的 `first_prompt` 範本（範本只定在 `first_prompts.py`，中英各 1 組，另收舊版 2 句），或等於該 session 的 `20_shared\20_work\usage\launch\<session>.spec.json` 的 argv 最後 1 項（`--prompt` 送的句子，例：lead 通知續做）。前後多了字的不算。略過的照樣記進 `.collected.json`，輸出印「略過啟動器首句 N 則」。`launch.py` 由 `first_prompts.py` 取範本，改句只改該檔。
- 彙整過的記在 `raw\.collected.json`（hook 檔的相對路徑、對話紀錄每則的雜湊），不重複彙整。

## 整理
- 整理（去語助詞、改辨識錯字、轉台灣用語、不轉條列）用模型做，不在工具裡做。提示：`clean-prompt.md`（light 級）。
- 模型整理完把 pending 檔頭改 `status: cleaned`，並把段頭補成 `### HH:mm｜<session>｜<主題>｜<卡號>`。`finalize` 只收 `cleaned` 的檔（`--force` 例外）。
- 何時做（lead 派）：交棒時｜使用者回來、總結送出之後｜封存之前。

## 檔案格式
- `user\<日期>.md`：檔頭 `type: User Words`；每則 `### HH:mm｜session｜主題｜卡號`＋1 段文字。同一天第 2 次 finalize 併入，不重複。
- `user\index.md`：`| 時刻 | 主題 | 影響哪張卡 | 檔 |`，由全部 `user\<日期>.md` 重產。
- `sessions\<名>.md`：`## 前情`（5 行）、`## 最後回覆`（讀 hook 存的 `raw\<名>.last.md`）。

## 測試
`python -m pytest 20_shared\30_tools\cli\records -q -p no:cacheprovider`

## 舊工具
- `cli\input-log\`（collect.py、condense.py、log_prompt.py、common.py）已進垃圾夾 `90_trash\yyyyMMdd\20_shared\30_tools\cli\input-log\`。對話紀錄抽取的判斷併進 `records.py`；`condense.py` 把原話縮成條列，違反使用者 19:09「不要轉成條列式」，不沿用；`log_prompt.py`（hook）由 W09 的 hook 取代。
