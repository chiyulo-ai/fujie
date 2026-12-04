---
type: README
title: cc-update
status: draft
---
# cc-update

追蹤 Claude 官方更新（Claude Code、API、模型）。抓 `sources.json` 列的來源，和上次快照比對，只輸出差異。Python 3 標準函式庫；Windows、Linux 都能跑。skill `whats-new` 呼叫它。

## 來源清單 `sources.json`
- `sources`：每筆 `name`（快照檔名）、`url`、`kind`。加減來源只改這檔，不改程式。
  - `changelog`：以版本行（`**2.1.335**` 或 `## 2.1.335`）切區塊，列新版與改過的版。
  - `index`：llms.txt 頁面行 `- [標題](網址): 描述`，列新增、改描述、移除。
  - `page`：單頁逐行比對，列 `+`／`-` 行（每頁最多 200 行）。
- `workflow_keywords`：「影響使用者工作流」段的關鍵字（不分大小寫）。
- 現有 8 筆：Claude Code changelog、Claude Code llms.txt、Platform llms.txt（API 全部頁面）、Platform release notes、Models overview、Model deprecations、Pricing、claude.dev llms.txt（官方部落格與工程文章清單，卡 L####）。
- 單線、每個網址 1 次、間隔 2 秒。不抓 `llms-full.txt`（11 MB）。

## 用法
```
python 20_shared/30_tools/cli/cc-update/cc_update.py                    # 乾跑：抓、印差異，不寫檔
python 20_shared/30_tools/cli/cc-update/cc_update.py --apply            # 寫快照、當日差異檔、latest.md
python 20_shared/30_tools/cli/cc-update/cc_update.py --apply --force    # 今天已抓過也重抓
python 20_shared/30_tools/cli/cc-update/cc_update.py --due              # 只查今天跑過沒，不連網
```

## 參數
| 參數 | 說明 |
|---|---|
| `--apply` | 寫檔；沒給只印 |
| `--force` | 今天已抓過也重抓；差異接在當日檔末尾 |
| `--due` | 今天跑過印 OK 回 0；沒跑印 WARN 與補跑指令、回 1 |
| `--sources` | 來源清單，預設本夾 `sources.json` |
| `--data-dir` | 資料夾，預設 `20_shared/20_work/usage/cc-update` |
| `--kb-index` | 知識庫索引，預設 `10_rulebook/80_library/notes/claude-kb/index.md`；用來把變動頁對到知識庫檔名 |
| `--log-dir` | 預設 `20_shared/20_work/usage/logs/cc-update` |
| `--input-dir` | 不連網，讀此夾內與快照同名的檔（測試、手動下載用） |

## 輸出（`--data-dir` 底下）
| 路徑 | 內容 |
|---|---|
| `snapshots/` | 各來源原文，每次覆寫 |
| `diffs/<yyyyMMdd>.md` | 當日差異。開頭「影響使用者工作流」段：新增內容裡含關鍵字的行（初篩，最多 60 筆）；其下各來源差異，頁面變動附「影響：<知識庫檔名>」 |
| `latest.md` | 最新 1 次差異 |
| `state.json` | 上次抓取日期、時間、差異數、各來源 sha256 |

新來源第 1 次只建基準，不列全部內容。「影響」欄：`摘→` 指向的檔名；`index.md 未列`＝知識庫沒收這頁。

## 結束碼
- 0：完成（有無差異都是）、今天已抓過而略過、`--due` 今天已跑
- 1：拒絕執行、沒寫檔（找不到 repo 根、state.json 壞、來源清單不對）；`--due` 今天未跑
- 2：中途失敗（沒網路、官方格式認不得、寫檔失敗）；網路與格式失敗時沒寫任何檔

## 測試
```
python -m pytest -p no:cacheprovider -q 20_shared/30_tools/cli/cc-update/tests
```

## 回復
- 刪 `20_shared/20_work/usage/cc-update/` 整夾（用 `safe-delete`），下次跑重建基準。
- 只重抓今天：刪 `state.json` 或加 `--force`。
