---
type: Skill
title: Handoff
name: handoff
description: 交棒：舊的寫最後回覆並補齊卡的 State，經啟動器開接手者，待命到接手者關掉它；接手者只讀卡就開工。
when: 對話到交棒門檻（hook 提醒）、使用者說「交棒」「換一個 session」，或工作要交給別的 session、別家 AI。接手者開場、首句指到卡時照第 6 步起做。
status: draft
source: 設計第 10 節「交棒」；改寫上一輪 handoff skill
---
# 交棒

平台：Windows 已驗；Mac、Linux 照 `20_shared/30_tools/skills/README.md` 的「平台」換寫法，unverified。

## 何時用
- 門檻照設定 `common.session.handoff_point`。數值以 `python 20_shared\30_tools\cli\settings\settings.py get common.session.handoff_point` 為準。
- 使用者叫交棒；工作要換別家 AI。
## 何時不用
- 一件事做完、下一件無關：直接結案（`close-card`），開新 session 不必交棒。
- 不用自動 compact 代替交棒。

## 步驟（舊的）
1. 把手上這一小步停在乾淨的點：檔已存、測試結果已記。不開新的一步。背景工作照 `collaboration/continuity` ct-07 第 1 步處理。
2. 同一則回應裡做 3 件事：
   - 寫最後回覆（給使用者看的完整版，格式見下）。
   - 補齊卡的 State 6 項（`continuity` 的事件點「交棒前」），格式照 `20_shared\20_work\build\contract.md` 第 7 節。
   - commit：`docs:<範圍>-交棒`。未提交的檔寫進最後回覆的「未提交」。
   然後查：`python 20_shared\30_tools\cli\handoff\handoff.py check <卡路徑>`。
3. 開接手者（只有 lead、sub-lead 自己做；worker、reviewer、assistant 寫完第 2 步後回報派它的 lead，由 lead 做這步）：`python 20_shared\30_tools\cli\handoff\handoff.py start <卡路徑> --to <新 session 名> --apply`。工具把卡的 `owner` 改成接手者、`previous` 改成自己、Log 記 1 行，並印出開接手者的 `launch.py` 指令；照印出的指令經啟動器開 session，首句只寫卡路徑。
4. 確認接手者起來了（工具輸出 OK，或 session 清單看得到名稱）。沒起來重開 1 次；仍失敗在卡的 Open 記下，自己繼續當負責人。
5. 待命：停掉自己設的鬧鐘，不派工、不改檔，只回答問題。使用者叫你介入時：`python 20_shared\30_tools\cli\handoff\handoff.py reclaim <卡路徑> --as <自己> --reason "<理由>" --apply`（`--reason` 必填；Log 記「收回負責：…；理由：<理由>」、`owner` 改回自己），再照印出的指令關掉新的，重開或調方向。

## 步驟（接手者）
6. 只讀卡（與卡 `rules` 列的規章）。核對實物：`git status --short`、最新提交、State 的 Running 列的東西是否還在；對不上以實物為準。
7. 上任：`python 20_shared\30_tools\cli\handoff\handoff.py takeover <卡路徑> --now <現況> --next <下一步> --as <自己> --apply`（Log 3 行），然後照 Next 開工。
8. 上任滿 20 分、已在卡上寫下第 1 筆有證據的進度、卡上沒有「收回負責」或「使用者要求介入」：`python 20_shared\30_tools\cli\handoff\handoff.py release <卡路徑> --apply`（清空 `previous`、Log 記「放行關前任」），再照印出的指令關舊的：`python 20_shared\30_tools\cli\session-stop\session_stop.py --name <舊的> --card <卡路徑> --as <自己> --apply`。舊的最晚留 55 分；使用者說「留著」就留到他說關。

## 最後回覆格式（10 行內；沒內容的行不寫）
```
HH:mm 交棒｜<事情>：<現況>
完成：<項目>（證據：<提交｜測試結果｜產物路徑>）
在跑：<誰在做什麼，約幾點交>
未提交：<路徑>
待你定：<題目，建議 X>
接手：<新 session 名>；先讀 <卡的完整路徑>
新的第 1 步：<動作>
舊的：待命，不改檔；<HH:mm> 前由新的關。新的出錯可以叫我關掉它、重開
```

## 別家 AI
- 首句「先讀開場包檔 <路徑>，再讀卡 <路徑>」。最後回覆由它自己存到 `20_shared\20_work\records\sessions\<session 名>.md`（沒有 hook 時）。

## 常見錯誤
- 先開接手者才寫最後回覆：使用者看不到舊的交代了什麼。
- 為了寫 State 另外送一次請求：State 跟當步的工具呼叫一起送。
- 舊的交出後繼續改檔：兩個負責人同時寫卡。
- 交棒內容只留在對話：一律寫在卡。
