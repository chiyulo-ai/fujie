---
type: README
title: quota-reader
status: draft
---
# quota-reader

## 用途
讀狀態列寫的額度讀數 `20_shared/20_work/usage/quota.json`，判定 5h／7d 視窗狀態（卡 L####）。
自 `20_shared/10_agents/claude-code/hooks/common.py` 的 `read_quota`、`quota_window`、`quota_window_state` 搬出，行為不變；hooks/common.py 保留同名函式轉呼叫。
呼叫端：`cli/card/card_flow.py`（dispatch、accept 的額度 Log）、`10_agents/claude-code/hooks/common.py`。
寫入端：`10_agents/claude-code/hooks/usage_statusline.py`；格式與門檻不在本零件定。

## 用法
```
import quota_reader as QR
q = QR.read_quota(QR.quota_path(root))            # dict；讀不到、壞檔、不是物件回 None
state, pct, reset = QR.quota_window_state(q, "five_hour", ref)
age = QR.minutes_since(q.get("captured_epoch"), ref)
```

## 參數
- `ref`：判定的基準時刻（本機 naive datetime）；省略用 `datetime.now()`。
- `quota_window_state` 回傳：`("ok", pct, reset)` 視窗有效；`("reset", 0.0, old_reset)` 已重設、下一個視窗還沒回報；`("unknown", None, None)` 缺、壞、或已過重設 1 整個視窗以上。
- `quota_window` 回傳：`(pct, reset)` 視窗有效；其他 `(None, None)`。

## 結束碼
零件，無 CLI。

## 怎麼回復
`git revert` 本零件的提交，並把 `card_flow.py` 的 `quota_log` 改回以路徑載入 hooks/common.py（卡 L#### 的做法）。

## 測試
```
python -m pytest -p no:cacheprovider -q 20_shared/30_tools/components/quota-reader/tests
```
