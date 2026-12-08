---
type: Readme
title: rule-stats
status: draft
---
# rule-stats

規則成效統計：每個條號被 guard 擋、stop gate 擋、check 失敗、卡 Log 與審查提到幾次，找出 0 計數的條文與疑似誤擋。只讀紀錄檔；`--apply` 才寫輸出夾。不建排程；要定期比較就手動跑，帶 `--prev` 指上次輸出夾。

## 用法

```
python 20_shared/30_tools/cli/rule-stats/rule_stats.py                                  # 乾跑：只印摘要
python 20_shared/30_tools/cli/rule-stats/rule_stats.py --apply                          # 寫到預設輸出夾
python 20_shared/30_tools/cli/rule-stats/rule_stats.py --out <新夾> --prev <上次夾> --apply   # 加寫 rule_delta.csv
```

| 參數 | 預設 | 說明 |
|---|---|---|
| `--root` | 從本檔往上找（有 `10_rulebook` 與 `20_shared` 的夾） | 根目錄；相對路徑先轉絕對並印出 |
| `--out` | `20_shared/20_work/scratch/rule-stats/out` | 輸出夾；同名檔覆寫 |
| `--prev` | — | 上次的輸出夾；有 `rule_stats.csv` 就比 total，寫 `rule_delta.csv` |
| `--window-min` | 10 | 同 session、同來源、同指令前 2 字在幾分鐘內再擋算重複擋 |
| `--now` | 現在 | `summary.json` 的 generated（`YYYY-MM-DD HH:MM`）；固定它輸出就逐位元相同 |
| `--apply` | 關 | 寫檔 |

## 讀哪些檔

| 檔 | 用途 |
|---|---|
| `10_rulebook/**/*.md` | 條號與〔guard: 〕〔check: 〕標記（略過 `80_library`、`origins`、程式碼框） |
| `10_rulebook/enforcement.json` | guard、check 名 → 條號；`stop-gate` 的 `subrules` 給舊 stop_gate.log 行補條號（必要；沒有就結束碼 1） |
| `10_rulebook/denylist.json` | `pay_guard:<id>` → 條號 |
| `20_shared/20_work/usage/blocked.log` | PreToolUse 擋下 |
| `20_shared/20_work/usage/stop_gate.log` | stop gate 擋下、放行；第 5 欄條號（W1044 R2）優先，舊 5 欄行用 `subrules` 查 |
| check 設定 `run_log`（預設 `20_shared/20_work/usage/check_runs.jsonl`） | 每次 check.py 執行的各項結果（W1044 R1）；壞行跳過並計數 |
| `20_shared/20_work/cards/*.md`、`history/*.md` | `## Log` 中含 FAIL、STOP、WARN、擋的行 |
| `20_shared/20_work/cards/reviews/*.md`、`20_shared/20_work/build/reviews/*.md` | 帶條號且帶問題字的行 |

紀錄檔不在只印 WARN，照樣算。不讀 transcript 與機密夾。

## 輸出

| 檔 | 內容 |
|---|---|
| `rule_stats.csv` | 每條 1 列：guard_block、guard_repeat、stop_block、check_run、check_fail、card_log、review、total（= guard_block＋stop_block＋check_fail＋card_log＋review）、last |
| `sources.csv` | blocked.log 各來源次數、重複擋、session 數、對到的條號 |
| `stop_rules.csv` | stop gate 各子規則：條號、擋、放行、條號來自 log 欄或 subrules 的行數 |
| `checks.csv` | 各 check 的執行次數與 OK、WARN、FAIL、SKIP |
| `samples.md` | blocked.log 各來源最新 5 筆 |
| `suspects.md` | 疑似誤擋（啟發式，需人工複核）與重複擋 |
| `summary.json` | 各來源行數與期間、0 計數、兩份登記表不一致、未登記來源、比較結果 |
| `rule_delta.csv` | 只在 `--prev` 有上次結果時：total 變動的條 |

全部 UTF-8 無 BOM、LF；列序固定。

## 結束碼

| 碼 | 意思 |
|---|---|
| 0 | 完成（乾跑只印摘要） |
| 1 | 拒絕且未動檔：找不到根或 `10_rulebook/enforcement.json`、`--now` 格式錯、參數錯 |
| 2 | 寫檔中途失敗 |

## 測試

```
python -B -m pytest -p no:cacheprovider -q 20_shared/30_tools/cli/rule-stats/tests
```

## 回復

只寫 `--out` 夾；刪掉該夾即回復。工具本身移除：刪 `20_shared/30_tools/cli/rule-stats/`。

## 來源

卡 W1032 草稿 F（R3）的 scratch 版轉正，卡 W1056。
