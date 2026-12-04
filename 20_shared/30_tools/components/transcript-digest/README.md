---
type: README
title: transcript-digest
status: draft
---
# transcript-digest

## 用途
把 1 份 Claude Code 對話紀錄檔（`.jsonl`）裁成給外部審查者的文字；唯讀。
內容：統計 JSON、前 N 大工具呼叫、重複讀檔、時間線（格式沿用 `<內部草稿>`）。
送出前遮罩：金鑰與 token 樣式 → `<機密>`；email → `<email>`；磁碟與家目錄的夾段 → `<路徑>`；呼叫端給的字串 → `<遮>`。
時間線超過字數上限時保留頭尾，中間 1 行標省略列數。

## 用法
```
import transcript_digest as TD
text, info = TD.build(path, max_chars, stats, extra=("要遮的字串",), top=10)
masked, counts = TD.redact(text)
```
CLI：
```
python 20_shared/30_tools/components/transcript-digest/transcript_digest.py <紀錄檔.jsonl> [--max-chars 50000]
```

## 參數
- `path`：紀錄檔路徑；相對路徑以目前目錄轉絕對並印出。
- `--max-chars`：輸出字數上限，預設 50000。
- `stats`：統計 dict（例：`usage_stats.summarize()` 的結果），原樣轉 JSON 後遮罩。
- `info`：`chars`、`timeline_rows`、`timeline_kept`、`redacted`（各類遮罩次數）。

## 結束碼
- 0 成功
- 1 找不到紀錄檔
- 2 讀檔中途失敗

## 怎麼回復
唯讀，不改任何檔；不需回復。

## 測試
```
python -m pytest -p no:cacheprovider 20_shared/30_tools/components/transcript-digest/tests
```
