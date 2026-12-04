---
type: README
title: usage-stats
status: draft
---
# usage-stats

把 1 份 Claude Code 對話紀錄檔（`.jsonl`）算成用量數字。不用模型、唯讀、只用標準庫。算法同 `<內部草稿>`，數字可和歷任檢討比。

## 誰用
- `20_shared\30_tools\cli\handoff\handoff.py`：takeover 時寫前任的用量行。

## 介面
```python
import sys; sys.path.insert(0, r"<root>\20_shared\30_tools\components\usage-stats")
import usage_stats as US
US.find_transcript(session_id, projects=None)   # ~/.claude/projects/*/<id>.jsonl，找不到回 None
US.summarize(path, top=3)                       # dict
US.one_line(s)                                  # 卡 Log 用的 1 行
```
- `summarize` 的鍵：`user_prompts`、`turns`（`stop_reason` 為 `end_turn` 的 API 呼叫數，含跨 session 訊息起的回合）、`api_calls`、`tool_calls`、`tools`、`ctx_start`、`ctx_max`、`ctx_sum`、`output_tokens`、`top_outputs`、`repeat_reads`。
- 同一個 message id 串流多次只算 1 次。

## 單獨用
`python 20_shared\30_tools\components\usage-stats\usage_stats.py <紀錄檔 .jsonl 或 session id>`
- 印 `[usage-stats] OK <檔>` 加 1 行 JSON。
- 結束碼：0 成｜1 找不到或讀不了｜2 中途失敗。
- 唯讀，沒有要回復的。

## 測試
`python -m pytest 20_shared\30_tools\components\usage-stats -q -p no:cacheprovider`（假紀錄檔自建在 `tmp_path`）
