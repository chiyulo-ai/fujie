---
type: README
title: denylist
status: draft
---
# denylist

由單一禁止清單 `10_rulebook/denylist.json` 產生 Claude Code 的權限設定，並比對是否一致。

## 用法
| 指令 | 做什麼 |
|---|---|
| `python denylist.py build` | 乾跑：列出 6 個設定檔和清單的差異 |
| `python denylist.py build --apply` | 寫入 5 份角色設定檔的 `permissions.allow`、`permissions.deny`、`autoMode` 4 個清單、清單指定的鍵（例 `fastModePerSessionOptIn`），與 `.claude/settings.example.json`（使用者啟用後另含 `.claude/settings.json`）的 `permissions.deny`。其餘鍵不動 |
| `python denylist.py check` | 比對；不一致列出缺哪幾條、多哪幾條。另查：角色設定檔 `denyInsteadOfPrompting` 是 true；專案設定沒有 `autoMode`、`autoContinueAtUsageLimit`、`hooks`、`statusLine`、`permissions.ask` |
| `python denylist.py show <project|角色>` | 印出這個對象算出來的規則 |
| `python denylist.py exceptions [--role 角色]` | 唯讀：列每個專案例外生效或不生效與原因、到期複查提醒 |

結束碼：0 一致或已寫入；`check` 時沒有 Claude Code 層（例如移除了該層；判法用 `check.py` 的 `agent_layer_installed`，夾名取受檢根的 `check/config.json` 的 `agent_layer_dir`；沒有該檔或該鍵算已裝）只驗清單格式、印 SKIP（build --apply 後產生器不管的鍵仍不符：印 WARN 手動改，仍回 0）｜1 拒絕且未動檔（不一致、讀不到、清單結構壞）｜2 寫檔失敗。

## 清單的欄位
- `items[]`：`id`、`name`、`rules`（對應條號）、`scope`（`all`＝專案設定加 5 種角色｜`roles`＝5 種角色｜或列角色名）、`deny`（permissions 規則）、`deny_roles`（只有這幾個角色寫進 deny，其餘角色只走 hook）、`guard`（hook 的檢查）、`env`（啟動器要設的環境變數）、`settings`（角色設定檔要有的鍵）。
- `guard[]`：`tools`、`field`＋`regex`；或 `kind`：`outside-root`（寫夾外）｜`paths`（列出的路徑不可寫；`unless_grant_for` 的角色有使用者授權時放行）｜`only-paths`（只能寫列出的路徑）｜`card-scope`（卡的 Scope 有「可寫：`路徑`」行時只能寫那些）｜`agent-types`（只准列出的子代理型）｜`agent-quota`（子代理數量閘：同級同時 ≤ 設定 `common.session.subagent_quota` 的 `peer_max`，`free_tiers` 不限，高於自己擋，沒寫 `model` 擋；碼在 `20_shared/10_agents/claude-code/hooks/subagent_quota.py`）。
- `allow[]`：不經分類器直接放行的指令（git 的讀取與本機提交）。
- `automode`：`environment`、`allow`、`soft_deny`、`hard_deny` 的文字規則，各有 `scope`。產生時每個清單開頭都放 `"$defaults"`。
- `project_exceptions[]`：`id`、`path`（專案的 `exceptions.json`，相對根、用 `/`）、`sha256`（CRLF 折成 LF 後算）、`consent`（`[{file, quote}]`，使用者點名原話所在檔與片段）、`hold`（true＝暫停）。生效條件全中才放行：hold 為 false、hash 相符、consent 片段找得到、`PINNED` 4 檔與例外檔相對 HEAD 沒有未提交或未追蹤改動、例外檔欄位齊。任一不中＝不生效、印 WARN（fail-closed）。`active_exceptions(root, data, role)` 給 `launch.py`、`pay_guard.py` 用。
- 有 `project_exceptions` 時另查（FAIL）：共用 `allow`、`automode.allow`、角色檔 `permissions.allow` 不得含 `30_projects/` 或 `scratch/L<數字>` 路徑；guard 不得有 `except_commands`。
- 專案 `exceptions.json` 的 `items[]`：必填 `id`、`roles`、`commands`（整串完全相符）、`source`、`card`、`review_after`（到期只提醒）；選填 `cwd`、`command_regex`、`permissions_allow`、`automode_allow`、`excludes`。
- 項目 id 和規章的 guard 名相同：`identity-read`、`no-direct-delete`、`autoload-files`、`push`、`schedule-deny`、`paid-guard`。

## 改清單的流程
1. 改 `10_rulebook/denylist.json`。
2. `python denylist.py build --apply`，再 `python denylist.py check`。
3. `python -m pytest 20_shared/10_agents/claude-code/hooks/tests/test_pay_guard.py -q`（hook 直接讀清單，regex 改了要過測試）。

lead 改整批授權的做法：在 lead 卡的 Decisions 記 1 行「`YYYY-MM-DD HH:mm` 使用者授權：改規章、改設定（至 `YYYY-MM-DD HH:mm`）」；沒寫期限算 24 小時。花錢、push、新排程沒有整批授權，每次都擋。

改專案例外檔：lead 經使用者當次點名改 `exceptions.json`，跑 `python denylist.py exceptions` 看現值 sha256，更新 `project_exceptions` 的 `sha256`，兩檔一起提交。

退回：`git revert <提交>`；或把 `project_exceptions` 的 `hold` 設 true（例外立即不生效）。

## 測試
`python -m pytest 20_shared/30_tools/cli/denylist/tests -q -p no:cacheprovider`
