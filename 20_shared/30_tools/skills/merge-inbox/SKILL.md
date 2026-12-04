---
type: Skill
title: Merge Inbox
name: merge-inbox
description: 把待併清單的教訓與長期決定併回規章對應的條，併完從 inbox.md 刪掉，不留第 2 份。
when: `20_shared\20_work\inbox.md` 累積 10 筆，或規章要改版時。由 lead 發起。
status: draft
source: 設計第 10 節「紀錄」教訓與長期決定列；general/governance
---
# 併回規章

平台：Windows 已驗；Mac、Linux 照 `20_shared/30_tools/skills/README.md` 的「平台」換寫法，unverified。

## 何時用
- inbox 滿 10 筆（`python 20_shared\30_tools\cli\settings\settings.py get common.records.inbox_merge_count` 為準）；規章改版前。
## 何時不用
- 單一家 AI 才會犯的錯：寫進 `20_shared\10_agents\<家名>\notes.md`，不進規章。
- 單一專案的事：寫進該專案 `definition.md` 的 Rules 或 Decisions。

## 步驟
1. 讀 `20_shared\20_work\inbox.md`，每行 1 筆。逐筆判去向：
   | 去向 | 條件 |
   |---|---|
   | 改既有條 | 和某條同一件事，條文要補或收窄 |
   | 新條 | 規章沒有、可判定、會重複發生 |
   | 設定 | 是數值（門檻、上限、時間） |
   | skill | 是步驟 |
   | 專案 | 只和 1 個專案有關 |
   | 某家 notes | 只有 1 家 AI 會犯 |
   | 不收 | 一次性、已過時、和已定案衝突 |
2. 寫併回清單 `20_shared\20_work\scratch\<卡號>\merge-inbox.md`：每筆 1 行 `原文｜去向｜目標檔與條號｜新條文或改法｜理由`。
3. 給使用者看：改規章、設定是「問使用者」（`general/authority`），可整批授權。他沒回就停在這步，記進卡的 Open，改做別的。
4. 使用者同意後寫進目標：
   - 規章：照該份的格式改 Core 或 Reference，條號不重用；出處寫進 `10_rulebook\origins\<卷>.md`（「使用者 <日期> 同意併回，原 inbox」）。
   - 設定、skill、專案、notes：照各自的格式寫。
5. 從 `inbox.md` 刪掉已併回與不收的那幾行（不收的理由留在併回清單）。同一筆不留第 2 份。
6. 驗：`python 20_shared\30_tools\cli\check\check.py`；規章字數上限照 `20_shared\20_work\build\contract.md` 第 5 節，超過就移到 Reference。
7. commit：`docs:rulebook-併回 inbox <N> 筆`，訊息列改到的條號。

## 產出
- 規章、設定、skill 的改動；`origins\` 的出處列；變短的 `inbox.md`；併回清單（隨 scratch 清）。

## 常見錯誤
- 併回後 inbox 還留原行：2 份會分岔。
- 沒問使用者就改規章。
- 把一次性的事寫成規定。
- 一筆拆成好幾條，或好幾筆塞進 1 條：1 條 1 事。
