---
type: Readme
title: library 工具
description: 參考資料庫的來源清單產生、檢查、新增
status: draft
---
# library

參考資料庫（`10_rulebook\80_library\`，或專案的 `reference\`）的工具。Python 3 標準庫，Windows 與 Linux 都能跑。格式說明：`10_rulebook\80_library\README.md`。

## 用法
```
python library.py index [--apply]           掃 external\*\source.md 產生 index.md（預設乾跑）
python library.py check [--today 日期] [--orphans]   檢查來源卡、原檔、檢查期；--orphans 另列孤兒
python library.py add <代號> [--file 路徑 ...] [--access open|personal-copy|paid|link-only]
                  [--kind spec] [--title] [--publisher] [--version] [--resource] [--license] [--apply]
共用：--root <夾>   AI 根、80_library，或專案夾（用它的 reference\）；不給就從本檔位置往上找 AI 根
```
- 結束碼：0 沒有 FAIL｜1 有 FAIL，或參數錯、找不到根、參考資料庫（未動檔）｜2 寫檔中途失敗。
- 輸出：`[library] OK｜WARN｜FAIL｜STOP …`。

## index
- 欄：代號｜名稱｜種類｜版本｜授權｜取用方式｜狀態｜下次檢查日｜哪幾條規章引用。
- `verified` 是 `null` 時狀態欄加「未查證」。
- 引用：掃 `10_rulebook\**\*.md`（不含 80_library 自己）裡的 Markdown 連結與檔頭 `resource:`，目標含 `80_library/external/<代號>` 的算 1 筆。標示為 `<卷夾>/<份名>#<條號>`；條號取同行的 `- **xx-01**`，或所在的 `### xx-01` 標題。
- 專案模式掃專案夾全部 `.md`（不含 `reference\`），目標含 `reference/external/<代號>`。

## check
| 情況 | 等級 |
|---|---|
| 檔頭無法解析、缺必填欄、`type` 不是 Source、`access` 或 `status` 值不認得 | FAIL |
| `open`／`personal-copy`／`paid` 卻沒有 `files` | FAIL |
| `files` 缺 sha256 或 bytes、大小或 sha256 不符 | FAIL |
| `git: true` 的原檔不存在 | FAIL |
| `git: false` 的原檔不在本機、沒有列入 `.gitignore`（有 git 時才查） | WARN |
| 過了 `stale_after` | WARN |
| `original\`、`private\` 裡有檔沒登記在 `files`；`kind` 不在清單 | WARN |
| 規章連結指到不存在的路徑或來源 | WARN |
| `index.md` 不是最新 | WARN |
| 加 `--orphans`：來源卡沒有任何規章（專案模式：專案檔）引用（孤兒，BE12、卡 L####）。預設不列：2026-11-28 33 張中 32 張沒有規章引用，常駐列出會蓋掉其他 WARN | WARN |

## add
- 預設乾跑，印出來源卡骨架；`--apply` 才建 `external\<代號>\source.md`。
- `--file` 可重複。`open` 的原檔複製到 `original\`，其他取用方式複製到 `private\`（不進 git）。檔已在來源夾內就不複製。
- 算 sha256 與大小；`stale_after` 依 `kind` 給預設（spec、tool、doc 6 個月，standard 12 個月，文章、論文、白皮書、書不設）。
- 來源卡已存在時不覆蓋（結束碼 1）。改版手改 `files`，再跑 check。

## 測試
```
python -m pytest 20_shared\30_tools\cli\library -q
```
