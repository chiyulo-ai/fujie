---
type: Readme
title: cli
status: draft
---
# cli（共用指令列工具）

1 個工具 1 個夾：`<工具>.py`、`README.md`、`tests/`。用法與細節看各夾 `README.md`。

| 夾 | 用途 |
|---|---|
| `check/` | 1 支檢查指令：目錄、命名、檔頭、規章、卡、角色、登記表、型號、舊路徑、工程規則；提交前檢查也用它 |
| `run-tests/` | 全夾測試的單一入口 |
| `safe-delete/` | 刪＝搬進垃圾夾，可回復；`clear` 清垃圾（只給使用者用） |
| `denylist/` | 由 `10_rulebook/denylist.json` 產生並核對各家的權限設定 |
| `settings/` | 查詢與檢查設定子表；別的程式用 `load_value` 讀設定 |
| `bundle/` | 依角色與卡組開場包，量各段字數 |
| `card/` | 建卡、查卡、改卡、lint |
| `handoff/` | 交棒 6 步裡能用程式做的部分 |
| `records/` | 使用者原話與 session 紀錄的彙整 |
| `archive/` | 收掉已關閉的舊 session |
| `library/` | 參考資料庫的來源卡檢查、索引產生、新增 |
| `session-stop/` | 依名字關 1 個 session |
| `patch-stage/` | 不能直接改的檔：HEAD 匯出副本、出 patch、`git apply --check` 與 `--stat` |
| `page-shot/` | 網頁截圖 |
| `folder-review/` | 用 API 額度審全夾：組輸入包、遮罩、試算花費；`--apply` 才送 |
| `lessons/` | 教訓統計：依 key 計次數、再犯、角色，產出報告 |
| `office-com/` | 用本機 Microsoft 365（Excel、Word）以 COM 無視窗重算、檢查、追蹤修訂；只限 Windows |
| `pdf-kit/` | PDF 判型、取字、合併、分割、表單、頁轉圖（pypdf、pypdfium2、Pillow） |
| `usage/` | 開 1 個互動 `claude` 讀 `/usage` 畫面的用量，寫成 json 後關掉 |
| `env-to-identity/` | 把環境變數裡的 AI 金鑰搬進帳密夾再刪環境變數（使用者自己跑） |
| `rule-stats/` | 規則成效統計：各條號被 guard、stop gate、check 擋或失敗的次數，0 計數與疑似誤擋 |
| `folder-review/` | 用 API 額度審全夾：組輸入包、遮罩、試算花費，`--apply` 才送 |
| `lessons/` | 教訓統計：依 key 計次數、再犯、角色，產出報告 |
| `office-com/` | 以本機 Excel、Word 的 COM 無視窗重算試算表、檢查 Word、追蹤修訂 |
| `pdf-kit/` | PDF 判型、取字、合併、分割、表單、頁轉圖 |
| `usage/` | 開 1 個互動 `claude` 讀 `/usage` 畫面的用量，寫成 JSON |

- 根目錄從檔案自己的位置往上找同時有 `10_rulebook` 與 `20_shared` 的夾，不寫死。
- 測試放各工具的 `tests/`，由 `run-tests` 自動收。
- 輸出 `[工具名] OK｜WARN｜FAIL｜STOP …`；會改狀態的預設乾跑，`--apply` 才做。
