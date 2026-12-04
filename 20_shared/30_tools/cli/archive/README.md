---
type: README
title: archive
status: draft
---
# archive

封存＝把 claude.ai 左欄已關閉的舊 session 收掉。對話紀錄檔不複製、不刪。設計：`final2.md` 第 10 節「封存」。

## 指令
`python archive.py list [--hours N] [--projects-dir <夾>] [--all-projects] [--all]`
- 列出「關閉滿 N 小時，而且之後使用者有回來過」的 session。N 讀設定 `common.records.archive_closed_hours`，讀不到用 24。
- 只看對話紀錄檔的檔名（session id）、修改時間（＝關閉時刻）、大小。不開檔。
- 對話紀錄夾：`--projects-dir`；預設 `%CLAUDE_CONFIG_DIR%\projects`，沒設就是 `~\.claude\projects`。預設只看本夾對應的專案夾（`C--AI` 與其子夾），`--all-projects` 看全部。
- 「之後有回來」：有別的對話紀錄晚於它 1 分鐘以上，或 `records\raw\` 有晚於它的原話檔。
- 每筆：`<id 前 8 碼>｜<session 名>｜關閉時刻｜大小｜可收 或 先補：…`。session 名由 hook 原文的檔頭 `session_id` 或 `usage\sessions\<名>.json` 的 `session_id` 對回；對不到的不可收。
- 預設只逐筆列「可收」的；「先補」的合成 1 行 `先補 N 份：<原因> <份數>、…`。`--all` 逐筆列全部（卡 L####：全清單 1 任 24.5KB）。
- 「可收」＝原話已彙整（`records.py collect`）且有 `records\sessions\<名>.md`（`records.py session`）。
- 結束碼：0 成｜1 找不到對話紀錄夾｜2 參數錯。

## `run`：收掉左欄
`python archive.py run [--max N] [--apply] [--hours N] [--projects-dir <夾>]`
- 依據：2026-11-24 lead6 實測 2 次（卡 L####）。`claude --bg --resume <id> --remote-control <名>` 回 `backgrounded · <短 id> (idle …)`，再 `claude stop <短 id>` 回 `stopped <短 id>`，左欄那筆消失。不送提示，不花額度，停後不留 claude 行程。官方 CLI 沒有封存指令，這是目前唯一的自動收法。
- 對象：沒帶 `--hours` 時＝關閉早於今天 00:00（本機時間）且之後有回來的；帶 `--hours N` 改用「關閉滿 N 小時」（卡 L####）。下列跳過並印 `SKIP`：
  - 對不到 session 名。
  - 卡的 `owner` 或 `previous` 還指著它。
  - 專案夾不是根目錄本身（子夾的原 cwd 從夾名還原不了）。
- 收之前先抽（ct-16，卡 L####）：這次要收的裡有原話未彙整就跑 1 次 `records.py collect --apply`；缺 `records\sessions\<名>.md` 的逐名跑 `records.py session <名> --apply`（同名只跑 1 次）。`session` 沒有最後回覆檔時結束碼 1、仍建骨架，印 WARN 照收（對話紀錄檔不動，之後仍可補）。其他抽取失敗：結束碼 2，1 筆都不收。抽完仍缺的印 `SKIP`。`finalize` 要人工整理，不在 `run` 內。
- 預設乾跑，只印會做的抽取與收法；`--apply` 才執行。一次最多 `--max` 筆，預設 5（先套 `--max` 再抽）。
- 每筆依序「接回背景 → 停」。輸出不符預期（結束碼非 0、沒有 `backgrounded … (idle`、沒有 `stopped <短 id>`）就停在那一筆，結束碼 2，後面不做。第 2 步失敗時背景 session 可能還在：照訊息手動 `claude stop <短 id>`。
- 子行程：Windows 帶 `CREATE_NO_WINDOW`，stdin 接空，每步逾時 120 秒。環境變數照 `20_shared\10_agents\claude-code\launch\launch.py` 的 `run_inner` 清：`CLAUDE*` 與該檔 `CLEAR_ENV`（`ANTHROPIC_API_KEY` 等付費路徑）。`CLEAR_ENV` 執行時從該檔讀，不另抄。
- 紀錄：每筆 1 行到 `20_shared\20_work\usage\logs\archive\<yyyyMMdd>.log`，Tab 分欄：時刻、session id、名、OK 或 FAIL、短 id 或錯誤。每次 `--apply` 結尾另加 1 行 `-｜run｜OK｜<對象規則>；已收 N 筆`（抽取失敗寫 FAIL）。只有 `--apply` 寫。
- 回復：左欄收掉的在 claude.ai/code/sessions 的 Archived 頁可找回；對話紀錄檔不動。
- 和舊夾做法（`<舊夾>\…\Invoke-SessionArchive.ps1`，模擬鍵盤送 `/exit`）的差別：不讀對話紀錄內容、不開視窗、不模擬鍵盤、不固定等秒數。
- 結束碼：0 成（含乾跑、沒有可收的）｜1 找不到對話紀錄夾｜2 參數錯、找不到 claude 或 `launch.py`、抽取失敗、某步輸出不符預期。

## 何時跑
- 每日例行，不排程：`handoff.py takeover` 對 lead 卡 `--apply` 時自動跑 `run --max 2 --apply`，失敗只 WARN（卡 L####，維護者 2026-12-01 允許）。
- lead 另可在 3 個事件點手動跑：關掉交棒的前任之後｜使用者回來、總結送出之後｜一批卡或一個專案結案時。積壓多時手動加大 `--max`。
- `run` 自動做 `collect`、`session`；清理 pending 與 `records.py finalize` 照 ct-15 另派 light 級做。

## 測試
`python -m pytest 20_shared\30_tools\cli\archive -q -p no:cacheprovider`
