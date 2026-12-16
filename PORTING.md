---
type: Guide
title: 移植到 macOS、Linux
status: draft
---
# 移植到 macOS、Linux（給接手的 Claude Code 照做）

本 repo 在 Windows 11＋PowerShell 7 上寫成與測過；macOS、Linux 沒有實機跑過，下面全部標 unverified。逐項列出和 Windows 綁在一起的地方與建議改法。改之前先開 1 張卡，照規章做（先測試、再改、跑測試）。

路徑都相對 repo 的根。行號是 2026-12-03 的版本，對不上時以函式名或字樣搜尋。

啟動器、hook、角色設定檔只有 Claude Code 的一套（[`docs/claude-code.md`](docs/claude-code.md)，只支援 Windows）。

## 0. 先做
1. 裝 Python 3.11 以上、git、gitleaks、pre-commit；要截網頁圖（`page-shot`）再裝 Node.js。
2. 在 clone 下來的根跑 `pre-commit install`（設定在 `.pre-commit-config.yaml`）。
3. 跑一次全部測試，記下哪些失敗：`python3 20_shared/30_tools/cli/run-tests/run_tests.py`。失敗清單就是移植的工作清單。
4. 執行期會用到、包裡沒帶的夾，第 1 次用前自己建：`20_shared/20_work/records/`、`20_shared/20_work/usage/`、`20_shared/20_work/scratch/`、`20_shared/20_work/cards/history/`、`20_shared/20_work/cards/reviews/`、`20_shared/90_trash/`。

## 1. 啟動殼（`.bat`、`.ps1`）
| 檔 | 用途 | macOS、Linux 改法 |
|---|---|---|
| [`20_shared/60_review/launch/review.bat`](20_shared/60_review/launch/review.bat) | 從夾外開審查用的 session | 寫 `review.sh`，內容照 `.bat` 逐行改 |
| `20_shared/30_tools/cli/watch/Register-Watch.ps1`、`register-watch.bat`（Claude Code 層） | 在 Windows 工作排程器登記看門（`watch.py`） | macOS 用 `launchd`，Linux 用 `systemd --user` 或 `cron`。登記排程屬紅線（`general/authority` au-04），由使用者自己建 |
| [`20_shared/30_tools/cli/page-shot/Save-PageShot.ps1`](20_shared/30_tools/cli/page-shot/Save-PageShot.ps1) 與其測試 | 用 Edge 截網頁圖 | 改呼叫 `page-shot.mjs`，瀏覽器換 Chrome 或 Chromium 的執行檔路徑；測試改寫成 `.test.mjs` 或 pytest |

- `.bat` 只用 ASCII 的規定（`engineering/code` co-09）在 macOS、Linux 不適用；`.sh` 要 `chmod +x`，換行 LF。
- `.pre-commit-config.yaml` 的本機 hook 用 `python`；只有 `python3` 的機器建別名，或把該檔的 `python` 改成 `python3`。
- clone 後若 hook 不能執行：`chmod +x 20_shared/30_tools/cli/check/git-hooks/pre-commit 20_shared/30_tools/cli/check/git-hooks/commit-msg 20_shared/10_agents/claude-code/launch/launch.sh`（後者屬 Claude Code 層）。

## 2. 禁止清單 `denylist.json`
- deny 同時有 `PowerShell(...)` 與 `Bash(...)` 兩套；刪除類要再補 `rmdir`、`unlink`、`find -delete`、`mv` 到夾外。各家 AI 的權限設定由 [`10_rulebook/denylist.json`](10_rulebook/denylist.json) 產生（[`20_shared/30_tools/cli/denylist/`](20_shared/30_tools/cli/denylist/)）：改 `denylist.json` 再重產，不手改產物。
- 設定 `machines.laptop.shell`（[`10_rulebook/50_settings/machines/laptop.json`](10_rulebook/50_settings/machines/laptop.json)）是 `PowerShell 7`。macOS、Linux 改成自己的 shell（zsh、bash）。
- `denylist.json` 的 `g-drive`、`unc-path` 兩項擋的是 Windows 的雲端碟與 UNC 路徑；macOS、Linux 可拿掉，或改擋自己的外接碟（`/Volumes/...`、`/mnt/...`）。
- `machines.laptop.*` 的電量門檻（`battery_floor` 等）是原作者筆電的值。

## 3. 排程與常駐
- 設定 `common.schedule.*`、`common.watch.*`、`common.records.*` 與 `machines.laptop.*` 有幾筆 `where` 寫「Windows 工作排程器」。macOS 對應 `launchd`（驗法 `launchctl list | grep <名>`），Linux 對應 `systemd --user`（`systemctl --user list-timers`）或 `crontab -l`。
- 擋建排程的規則（[`10_rulebook/denylist.json`](10_rulebook/denylist.json)）已含 `crontab`、`systemctl`；macOS 再加 `launchctl load`、`launchctl bootstrap`、寫入 `~/Library/LaunchAgents/`。

## 4. CLI 工具裡和平台有關的地方
| 檔 | 現況 | 改法 |
|---|---|---|
| [`20_shared/30_tools/cli/card/card.py`](20_shared/30_tools/cli/card/card.py) 的 `role_prefix` | 卡號字首依角色（W、S、M），號碼全域 1 條，不分機器 | 多台機器都建卡時，同步前只在 1 台建；要換字母改 `common.card.role_prefix` 並同步 `check/config.json` 卡號樣式 |
| `card.py` 的鎖檔 | Windows `msvcrt.locking`，其他 `fcntl` | 已有 `fcntl` 分支；跑測試確認 |
| `session-stop/session_stop.py`、`watch/watch.py`（Claude Code 層） | 用 PowerShell `Get-CimInstance Win32_Process` 列行程、`taskkill /T /F` 關 | 非 Windows 分支用 `ps -axo pid,ppid,comm,args` 與 `os.killpg` |
| `run-tests/run_tests.py` | `*.test.ps1` 用 `pwsh` 跑；Windows 用 `taskkill` 收子行程 | 沒有 `pwsh` 時跳過 `.test.ps1`（或裝 PowerShell）；非 Windows 已用 `start_new_session` |
| `check/check.py` 的 `schedule` 檢查 | 用 `Get-ScheduledTask` 列排程；非 Windows 回 SKIP | 加 `launchctl list`、`systemctl --user` 分支；前綴在 `check/config.json` 的 `schedule_prefix` |
| `office-com/office_com.py` | 用 Microsoft 365 的 COM 重算 xlsx、檢查 docx | macOS、Linux 沒有 COM；改用 LibreOffice headless（`soffice --headless --convert-to`）或不用；skill `xlsx`、`docx` 指向它的段落一起改 |
| `safe-delete/safe_delete.py` | 刪除＝搬進 `20_shared/90_trash/<YYYYMMDD>/`；比對路徑一律轉小寫 | 純 Python，應可用；Linux 檔案系統分大小寫，要拿掉 `.lower()` 再測 |

## 5. 其他
- 文件中的 `\` 路徑：規章、README、設定的 `verify` 欄大多寫 `20_shared\30_tools\...`。程式自己找根，功能不受影響；要改就整批改成 `/`，照 `general/expression` ex-15 一次改完。
- [`.gitattributes`](.gitattributes)：`.bat` 設 CRLF；沒有 `.bat` 就不影響。
- `common.models.*`：等級對照與價格是 2026-11 的值，照你的方案改。

## 6. 驗收
1. `python3 20_shared/30_tools/cli/run-tests/run_tests.py` 全過，或列出每個 SKIP 的原因。
2. `python3 20_shared/30_tools/cli/check/check.py` 的預期結果見 [`docs/INSTALL.md`](docs/INSTALL.md) 第 5 步。
