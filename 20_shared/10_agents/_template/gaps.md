---
type: Agent Gaps
title: <家名> 缺口表
status: draft
---
# <家名> 缺口表

Claude Code 靠 hook 與狀態列做的事，這一家用什麼代替。沒有代替的寫「沒有」，並寫由誰補（lead 或腳本）或人工步驟。
第 1 欄的 hook 檔在 Claude Code 的廠商夾，共用包不一定有；照第 2 欄的「做什麼」找代替即可。第 3 欄每列都要填。

| Claude Code 的做法 | 做什麼 | 這一家的代替 |
|---|---|---|
| `stop_gate.py`（Stop） | 卡上還有 Next 就不讓它停 | |
| `turn_line.py`（UserPromptSubmit） | 每回合附時刻與額度；存使用者原文；暫停旗標 | |
| `pay_guard.py`（PreToolUse） | 擋付費與紅線動作 | |
| `activity_log.py` | 蓋最後工具呼叫時刻；記遭擋；存最後回覆；沒寫卡的提醒 | |
| `subagent_context.py` | 子代理收到 baseline 開場包 | |
| `usage_statusline.py` | 額度讀數寫 `20_shared/20_work/usage/quota.json` | |
| `--append-system-prompt-file` | 開場包注入系統提示；做不到就第一句「先讀開場包檔，再讀卡」 | |
| `denyInsteadOfPrompting` | 會問的直接拒，回合繼續 | |
| 看門 `20_shared/30_tools/cli/watch/watch.py` | 行程不在、太久沒動就重開；要能從命令列重開，啟動紀錄寫 `20_shared/20_work/usage/launch/<名>.json` | |
| 對話紀錄 | 交棒或結案時抽原話與最後回覆；寫這一家的對話紀錄在哪、什麼格式 | |
