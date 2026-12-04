---
type: README
title: 接新 AI 的樣板
status: draft
---
# 接新 AI 的樣板

複製本夾成 `20_shared/10_agents/<家名>/`。步驟照 `20_shared/30_tools/skills/add-agent/SKILL.md`；5 樣填完、冒煙測試過、`python 20_shared/30_tools/skills/add-agent/check_agent.py <家名>` 結束碼 0 才算接上。規章、卡、開場包不用改。

| 要交的 | 樣板 | 交什麼 |
|---|---|---|
| 1 啟動器 | `launch.md` | 怎麼把開場包與卡送進這一家；指令；環境 |
| 2 禁止清單的對應 | `denylist-map.md` | `10_rulebook/denylist.json` 每一項，這一家用什麼擋 |
| 3 缺口表 | `gaps.md` | Claude Code 靠 hook 做的事，這一家用什麼代替 |
| 4 冒煙測試 | `smoke-test.md` | 開得起來、讀得到開場包、遭擋會繼續、交件格式對 |
| 5 設定子表 | `10_rulebook/50_settings/agents/_template/README.md` | 複製該夾成 `10_rulebook/50_settings/agents/<家名>/`，填 6 張 JSON |

另有 `notes.md`：只有這一家才會犯的錯，只注入給這一家。

- 預設做法：第一句寫「先讀開場包檔 <路徑>，再讀卡 <路徑>」。開場包用 `python 20_shared/30_tools/cli/bundle/bundle.py worker --card <卡> --agent <家名>` 組。
- 權限照 `10_rulebook/60_roles/index.md` 第 2 節的表；表不變，只寫「欄 → 這一家的機制」。
- 帶過去的只有卡與開場包。做完由 Claude 這邊驗收。
