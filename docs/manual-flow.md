---
type: Guide
title: 沒有啟動器時的手動流程 Manual flow without a launcher
status: draft
---
# 沒有啟動器時的手動流程 Manual flow without a launcher
移走 Claude Code 層、或用別家 AI 又還沒接啟動器時，開與關 session 由你手動做；建卡、寫 Log、提交照常用工具。每步列手動動作與卡 Log 會出現的行。卡號、名字用 `L####`、`<名>` 代替。

Without the Claude Code layer, or with another vendor's AI and no launcher yet, you open and close sessions by hand. Cards, Log lines and commits still go through the tools. Each step lists the manual action and the Log line it leaves.

## 1. 派工 Dispatch
1. lead 跑 `python 20_shared/30_tools/cli/card/card.py dispatch --from <3 段檔> --title "<1 句>" --apply`。
2. 印出 `[card] OK 已建卡；沒有啟動器，請手動開 worker：<步驟>`，結束碼 0。
3. 你照印出的步驟開 1 個新的 AI session，第一句貼該卡的開場包（`bundle.py <角色> --card <卡>` 印出的檔）。
- Log：lead 卡「派工（L#### <lead 名>）：開 <worker 型>」；任務卡「建卡」。

The lead runs `card.py dispatch`; it prints `[card] OK 已建卡；沒有啟動器，請手動開 worker：<步驟>` and exits 0. Open a new AI session yourself and paste the card's opening bundle as the first message.

## 2. 送審 Send to review
1. worker 把卡改 `review`、寫好 Result，用 1 行通知 lead；沒有跨 session 訊息工具時，由你把這行轉給 lead。
2. 你手動開 reviewer session，第一句貼 reviewer 開場包，並寫明結果檔路徑 `20_shared/20_work/cards/reviews/L####.md`。
3. lead 跑 `python 20_shared/30_tools/cli/card/card.py send-review L#### --reviewer rev-L#### --apply`。
- Log：任務卡「送審（reviewer-L####）：結果檔 20_shared/20_work/cards/reviews/L####.md」。

The worker sets the card to `review` and sends the lead 1 line (relay it yourself if there is no messaging tool). Open the reviewer session by hand, then the lead runs `card.py send-review`.

## 3. 收件與關 session Accept and close
1. lead 跑 `python 20_shared/30_tools/cli/card/card.py accept L#### --verdict "<1 行>" --commit "<訊息>" --apply`。
2. 關 session 那步找不到行程時印 `SKIP 不關 session：<名> 的行程已不在或不是 Claude 行程；Claude 不用關，非 Claude agent 請手動關`，收件照做；你手動關掉該 worker 與 reviewer 的視窗。
- Log：任務卡「收件（<lead 名>）：<驗收 1 行>」；lead 卡「收 L####：<驗收 1 行>」。

`card.py accept` marks the card done and commits. When it cannot find the process it prints SKIP (非 Claude agent 請手動關); close the worker and reviewer windows yourself.

## 4. 交棒 Handoff
1. 舊 session 寫好最後回覆、State、提交，跑 `python 20_shared/30_tools/cli/handoff/handoff.py check <卡>`；沒有自動存回覆時，把最後回覆存成檔，加 `--reply <檔>`。
2. 舊 session 跑 `handoff.py start <卡> --to <新名> --apply`；你照印出的指令手動開接手的 session，第一句只給卡。
3. 接手者跑 `handoff.py takeover <卡> --now "…" --next "…" --apply`。
4. 接手者確認上手後跑 `handoff.py release <卡> --apply`；你手動關掉舊 session。
- Log：start 記前任與接手者；takeover 寫 3 行接手紀錄加 1 行前任用量；release 清 `previous`。

Write the final reply and State, run `handoff.py check` (add `--reply <file>` if no reply file was saved), then `start`. Open the successor by hand; it runs `takeover`, later `release`; close the old session yourself.

步驟細節：[`10_rulebook/10_collaboration/continuity.md`](../10_rulebook/10_collaboration/continuity.md) ct-07、[`20_shared/30_tools/cli/handoff/README.md`](../20_shared/30_tools/cli/handoff/README.md)。
