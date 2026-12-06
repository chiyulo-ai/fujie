---
type: Readme
title: usage-screen
status: draft
---
# usage-screen

開 1 個互動 `claude`、送 `/usage`、讀畫面上的用量，寫進 `20_shared/20_work/usage/usage_screen.json`，然後關掉。用完即停，不常駐、不建排程。

`--apply` 只能在 Windows 跑：開終端用 pywinpty（只有 Windows wheel）；Linux、macOS 未支援（unverified，F164 L####）。

statusline 的 `rate_limits` 只有 5 小時與 7 天；frontier 型號的週用量只出現在 `/usage` 畫面（卡 L####、L####）。

## 用法

```
python 20_shared/30_tools/cli/usage/usage_screen.py                       # 乾跑：印會做什麼
python 20_shared/30_tools/cli/usage/usage_screen.py --apply               # 真的開 session
python 20_shared/30_tools/cli/usage/usage_screen.py --from-file <檔>       # 只解析存好的畫面，不開 session
python 20_shared/30_tools/cli/usage/usage_screen.py --from-file <檔> --apply  # 解析並寫讀數檔
```

| 參數 | 預設 | 說明 |
|---|---|---|
| `--apply` | 關 | 開 session（或 `--from-file` 時寫讀數檔） |
| `--timeout` | 60 | 開到關的上限秒數；逾時強制結束行程 |
| `--claude` | `claude` | claude 指令 |
| `--from-file` | — | 解析存好的畫面文字 |

worker、reviewer 帶 `--apply` 會開 session，屬 session-open 範圍（`10_rulebook/denylist.json`），由 lead 執行。

lead 上任時 `20_shared/30_tools/cli/handoff/handoff.py takeover <lead 卡> --apply` 自動跑 1 次 `--apply`，失敗只印 WARN（卡 L####）。

## 需要

pywinpty 3.1.2（MIT，https://github.com/andfoy/pywinpty ，有 cp314 win_amd64 wheel）。只在 `--apply` 開 session 時用；解析與測試不用。

```
python -m pip install pywinpty==3.1.2
```

## 輸出

`20_shared/20_work/usage/usage_screen.json`：

```
{"captured_at": "...", "source": "pty", "elapsed_seconds": 12.3,
 "windows": {"five_hour": {"label": "Current session", "used_percentage": 30.0, "resets_text": "4:10am (Asia/Taipei)"},
             "seven_day": {...}, "seven_day_<型號>": {...}}}
```

- 鍵：`Current session` → `five_hour`；`Current week (all models)` → `seven_day`；`Current week (<型號>)` → `seven_day_<型號 snake_case>`。
- `resets_text` 是畫面原字，不轉時刻。
- 原始畫面每次存 `20_shared/20_work/scratch/usage-terminal/last_screen.txt`。
- log：`20_shared/20_work/usage/logs/usage-screen/<yyyyMMdd>.log`。
- 不寫 `quota.json`（那份由 statusline 寫，避免互蓋）。

## 解析方式

- ConPTY 輸出只用 CR、CSI G/C/B 移游標、`?2026h/l` 同步畫面；重畫只送差異。直接去控制碼會黏字（`Currentsession`）、也會讀到舊值。
- 所以用最小畫面模擬 `Screen`（120×50 格子）重播輸出，每個 `?2026l` 畫面解析 1 次，取最後 1 個有 5 小時與 7 天的畫面。
- 5 小時與 7 天出現、`Refreshing usage` 消失（或出現後滿 10 秒）就送 Esc＋`/exit`，不等逾時。
- 讀存檔要 `newline=""`，保留單獨的 CR。

## 畫面字樣不同時

只改 `usage_screen.py` 開頭的 `LABEL_RE`、`PERCENT_RE`、`RESET_RE`、`ALL_MODELS` 那一段；用 `--from-file 20_shared/20_work/scratch/usage-terminal/last_screen.txt` 重試。新畫面去個資後放 `tests/fixtures/`，加 1 條測試。

## 結束碼

- 0 成功或乾跑
- 1 拒絕且未動檔：缺 pywinpty、`--from-file` 找不到檔、找不到根目錄
- 2 中途失敗：開不起來、逾時、解析不到 5 小時或 7 天（不寫讀數檔）

## 怎麼回復

刪 `20_shared/20_work/usage/usage_screen.json` 即可；工具不改其他檔。殘留的 claude 行程：逾時會 `terminate(force=True)`；仍在時用工作管理員結束。

## 測試

```
python -m pytest -p no:cacheprovider -q 20_shared/30_tools/cli/usage/tests
```

不開真 session：假 PTY 與合成畫面在測試內自建；`tests/fixtures/usage_screen_20261128.txt` 保留 2026-11-28 實際畫面的位元組格式，方案名、讀數、時區、日期換成合成值，根目錄路徑換成 `C:\ABC`。
