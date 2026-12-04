---
type: README
title: folder-review
status: draft
---
# folder-review

## 用途
用 API 額度審全夾的流程與狀態：照 `manifest.json` 組輸入包、過遮罩、試算花費；帶 `--apply` 才送。
大量輸入、少輪次：1 份輸入包 × `prompt.md` 的 3 個角度（conflict、gap、waste）。
建立：卡 L####。

## 檔
| 檔 | 是什麼 |
|---|---|
| `folder_review.py` | CLI |
| `manifest.json` | 輸入包的組與 glob，照重要度排 |
| `prompt.md` | 審查題目：`## system`、`## user`、`## angle:<名>` |
| `tests\` | 假 API、自建假夾 |

## 用法
```
python 20_shared\30_tools\cli\folder-review\folder_review.py --out <內部草稿> --groups rulebook,root,agents,lead-card,cards
python 20_shared\30_tools\cli\folder-review\folder_review.py --out <夾> --groups <組> --apply --max-usd 5
python 20_shared\30_tools\cli\folder-review\folder_review.py --fetch <夾>
```
- 第 1 行：乾跑，只組包與試算（已實跑 2026-11-24）。
- 第 2 行：送出。批次模式送 1 次，`batch_id` 存進 `<夾>\plan.json`。
- 第 3 行：取回批次結果；還沒好印 OK 並結束碼 0，之後再跑。結果寫 `<夾>\result_<角度>.md`。

## 參數
| 參數 | 預設 | 意思 |
|---|---|---|
| `--root` | 由檔案位置往上找 | 根目錄 |
| `--out` | `20_shared/20_work/scratch/folder-review/<時刻>` | 輸出夾：`pack.md`、`plan.json`、結果 |
| `--groups` | 全部 | 只組這些組，逗號分隔 |
| `--angles` | 全部 | 只送這些角度 |
| `--tier` | `strong` | 價格與型號讀設定 `claude-code.models.<等級>` |
| `--effort` | `medium` | `output_config.effort`；空字串不帶 |
| `--mode` | `batch` | `batch` 或 `sync` |
| `--max-tokens` | 16000 | 每次輸出上限 |
| `--max-items` | 40 | 每次最多幾條 |
| `--max-input-tokens` | 500000 | 每次輸入上限（估計值）；超過就 WARN 並印 2 種切法，`--apply` 時不送 |
| `--max-usd` | 無 | 這次花費上限；`--apply` 必填；程式硬上限 5 美元；比的是估計值乘 1.3 |
| `--apply` | 關 | 真的送 |
| `--fetch DIR` | | 取回批次結果 |

## 花費上限比的是估計值
- token 由字數估：CJK 1 字 1 token，其他 2 字 1 token；送出前不向 API 取實數。
- 估計值乘安全係數 1.3（`SAFETY_FACTOR`）再比 `min(--max-usd, 5)`；超過就不送。
- 實際 token 高於估計 1.3 倍以上時，實花可超過上限；送出後沒有第 2 道擋。
- 例（2026-11-24 乾跑）：切法 B 估計 $3.31，乘 1.3 為 $4.30，可送；全組估計 $4.41，乘 1.3 為 $5.73，不送。

## 送法用批次的理由
- 價格：批次 5 折（https://platform.claude.com/docs/en/about-claude/pricing，查 2026-11-24）。
- 上限：1 批 100,000 筆或 256 MB；多數 1 小時內完成，24 小時過期（https://platform.claude.com/docs/en/build-with-claude/batch-processing，查 2026-11-24）。
- 50 萬 token 輸入 × 3 角度在 5 美元內只有批次放得下；同步保留給 `--mode sync`。

## 不送的
- 程式硬排除（manifest 改不掉）：`20_shared/40_identity/`、`20_shared/20_work/usage/`、`20_shared/20_work/records/`、`20_shared/90_trash/`、`30_workspace/`、`90_archive/`、`.git/`；`.env`、`.env.*`、`*.secrets`、`.secrets*`、`.credentials.json`、`.claude.json`、`*.jsonl`、`settings.local.json`、`key.txt`、私鑰類副檔名。
- manifest 排除：`10_rulebook/80_library/`、`10_rulebook/origins/`、`10_rulebook/50_settings/legacy/`、各夾 `tests/`。
- 遮罩：金鑰、token、email、磁碟路徑（零件 `transcript-digest`），加上 git 的 user.name、user.email。

## 結束碼
- 0：成功、乾跑、批次還沒好。
- 1：拒絕且未送（超過輸入或花費上限、缺 `--max-usd`、缺金鑰檔、型號設定缺、沒有 batch_id）。
- 2：中途失敗（讀檔、API 錯誤、寫檔）。

## 怎麼回復
- 乾跑只寫輸出夾；刪掉輸出夾即可。
- 已送的批次：花費不可回復。未完成的批次可由官方 cancel 端點取消（本工具未做）。
- log：`20_shared/20_work/usage/logs/folder-review/<yyyyMMdd>.log`。

## 測試
```
python -m pytest -p no:cacheprovider 20_shared/30_tools/cli/folder-review/tests
```
