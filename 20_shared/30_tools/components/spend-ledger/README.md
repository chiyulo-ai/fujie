---
type: README
title: spend-ledger
status: draft
---
# spend-ledger

## 用途
跨工具的 API 花費帳與送出前檢查（卡 L####）。
帳：`20_shared/20_work/usage/api-spend.jsonl`，只加不改；每行 1 筆 `reserve`（送出前的最壞值）或 `settle`（實花）。
本月已花＝每個 id 有 `settle` 取最後一筆，沒有取 `reserve`；月份看 `reserve` 的時刻（本機時間）。
本月已花＋本次最壞值超過 `common.quota.api_month_cap_usd`（`10_rulebook/50_settings/common/quota.json`）就拒送。
拒送的情形：超過上限；上限讀不到或不是正數；帳有讀不懂的行；帳鎖等 10 秒仍被占用。
送出失敗（`ApiError`）時不結算，帳上留最壞值。
呼叫端：`cli/handoff/clean_review.py`、`cli/handoff/worker_sample.py`、`cli/folder-review/folder_review.py`。

## 用法
```
import spend_ledger as SL
ok, rid, msg = SL.reserve(root, "folder-review", worst_usd, SL.month_cap(root), ref)
if not ok: print(msg); return 1      # msg 寫已花、本次最壞、上限、帳的路徑
...送出...
warn = SL.settle(root, rid, spent_usd)   # 不丟例外；寫不進時回警告文字
```

## 參數
- `worst_usd`：本次最壞值，由呼叫端算（各工具的估計上限）。
- `cap_usd`：月上限；`None` 時拒送。
- `vendor`：預設 `anthropic`；不同 vendor 分開加總。

## 結束碼
零件，無 CLI。

## 怎麼回復
帳只加不改；要更正就加 1 筆 `settle`（同 id、正確的 `usd`）。鎖檔 `api-spend.jsonl.lock` 超過 120 秒視為殘留，下次自動接手。

## 測試
```
python -m pytest -p no:cacheprovider -q 20_shared/30_tools/components/spend-ledger/tests
```
