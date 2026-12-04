---
type: README
title: 機器
status: draft
---
# 機器

每台機器 1 個夾、1 份機器規則（規章 machines 卷 mc-01）。全機共用的規定在 `10_rulebook\`，這裡不抄。

| 夾 | 中文叫法 | 狀態 | 機器規則 | 設定 |
|---|---|---|---|---|
| `laptop\` | 筆電（主機、夾的正本） | 使用中，Windows 11，PowerShell | `laptop\rules.md` | `machines.laptop.*` |
| `linux\` | Linux／macOS 機（樣本） | 樣本，還沒接進來，Bash | `linux\rules.md`（接進來時建） | `machines.linux.*` |

- 跑排程的機器：設定 `machines.<機器>.schedule_host = true` 的那台。換台時改這裡與設定。
- 複製整個夾到 Linux 機、之後的同步：`linux\sync.md`。
- 到 Linux 之後還不能用的工具：`linux\setup\tool-compat.md`。
- 重灌 Linux 機：`linux\setup\README.md`。

## 每台的夾
- `README.md`：硬體、系統、現況、工具。
- `rules.md`：機器規則，小節：用途｜shell｜路徑｜電源｜更新（check `machine-rules` 查）；另可加排程、這台才有的規定。
- `setup\`：安裝、設定的文件與腳本（需要時才有）。

## 加新機器
1. 複製一個現有的夾，夾名用英文小寫（例 `desktop`）。
2. 改 `README.md`；`rules.md` 只留這台適用的。
3. 在上表加 1 列；在 `10_rulebook\50_settings\machines\` 加這台的子表；在 `10_rulebook\glossary.md` 登記中文叫法。

## 不放這裡
- 帳密：`20_shared\40_identity\`。
- 共用工具：`20_shared\30_tools\`。
- AI 廠商的設定與啟動：`20_shared\10_agents\`。
