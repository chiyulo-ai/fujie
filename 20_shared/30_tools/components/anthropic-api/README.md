---
type: README
title: anthropic-api
status: draft
---
# anthropic-api

## 用途
Anthropic API 呼叫的共用零件：讀金鑰檔、送 1 次 HTTP 請求、算花費。
不含業務數字：網址、版本、逾時、價格、上限都由呼叫端傳入（ar-07）。
錯誤一律丟 `ApiError`，訊息裡的金鑰換成 `***`；不重試。
呼叫端：`cli/handoff/clean_review.py`、`cli/folder-review/folder_review.py`。

## 用法
```
import anthropic_api as AA
key = AA.read_key(path)                     # 呼叫端先確認檔在；值不印
msg = AA.request("POST", url, key, version, body, timeout, auth="x-api-key")
raw = AA.request_raw("GET", url, key, version, None, timeout)   # 非 JSON 回應（批次結果 .jsonl）
usd = AA.cost(in_tok, out_tok, price_in, price_out, factor=0.5)  # 價格單位：美元／百萬 token
```

## 參數
- `auth`：`x-api-key`（官方 curl 範例的 API key 寫法）或 `bearer`。
- `factor`：批次 5 折傳 0.5。

## 結束碼
零件，無 CLI。

## 怎麼回復
不寫任何檔；不需回復。

## 測試
```
python -m pytest -p no:cacheprovider 20_shared/30_tools/components/anthropic-api/tests
```
