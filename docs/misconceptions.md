---
type: Guide
title: 常見誤解 Common misconceptions
status: draft
---
# 常見誤解 Common misconceptions
每條：誤解、實際、出處。Each item: the misconception, the fact, where it is written.

## 1. 不必寫程式，所以不用碰終端機
- 實際：不必寫程式，但要會開終端機、裝軟體、基本 git、改 JSON 設定檔，看得懂 AI 的回報。
- 出處：`docs/REFERENCE.md`「需要哪些能力」。
- No coding needed, but you do need a terminal, basic git, JSON settings, and to read the AI's reports.

## 2. 貼一行指令，AI 就全部自動裝好
- 實際：AI 照 `docs/INSTALL.md` 代你裝，先問你幾題再動手；裝軟體、花錢、推送、刪改既有檔會停下來問，你單次同意才做。
- 出處：`docs/INSTALL.md` 開頭與第 1 步。
- The AI installs for you but asks first, and stops at red lines for your one-time consent.

## 3. 一定要用 Claude Code
- 實際：主包 `fujie` 不綁廠商；Claude Code 的啟動器在選配包 `fujie-claude-code`。別家 AI 照 `20_shared/30_tools/skills/add-agent/SKILL.md` 接上，未實測。
- 出處：`docs/REFERENCE.md`「選配：Claude Code 層」「用別家 AI」。
- The main package is vendor-neutral; the Claude Code launcher is optional. Other vendors are untested.

## 4. 要先裝完整版才能開始
- 實際：只要規章架構、內容自己寫，用 `fujie-skeleton` 就好，沒有程式。
- 出處：`README.md` 3 包表、`docs/INSTALL.md` 第 1 步第 4 題。
- If you only want the rule structure, `fujie-skeleton` is enough.

## 5. check.py 有 FAIL 就是裝壞了
- 實際：沒裝選配包時固定 3 項 FAIL（`enforcement-registry`、`launch-settings`、`denylist`），屬預期；裝了選配包要 0 FAIL。
- 出處：`docs/INSTALL.md` 第 5 步。
- Without the optional package, 3 FAILs are expected.

## 6. AI 每次都要讀完整本規章
- 實際：啟動器依角色組開場包，只帶 Charter、各卷 Brief、卡用到的條；其餘要用時才讀。
- 出處：`10_rulebook/README.md`「This rulebook」「Layers and who gets what」。
- Each role gets an opening bundle: the Charter, each part's Brief, and the rules its card uses.

## 7. 紅線防護擋得住所有危險指令
- 實際：比對指令字串的正規表示式，屬減速帶；別名、經直譯器呼叫的推送與刪除等不擋。最後一道是使用者審查。
- 出處：`docs/REFERENCE.md`「已知限制」。
- Red-line guards are regex speed bumps, not a sandbox; your review is the last line.

## 8. macOS、Linux 也能直接用
- 實際：只在 Windows 11＋PowerShell 7 驗過；macOS、Linux 照 `PORTING.md` 調整，未實機跑過。
- 出處：`PORTING.md`、`docs/REFERENCE.md`「需要哪些能力」。
- Tested only on Windows 11 with PowerShell 7; see `PORTING.md` for macOS and Linux.

## 9. 同時開多個 session，各自 git commit 也沒關係
- 實際：可能撞 `index.lock`，或把別人未暫存的改動一起提交；多 session 時提交一律走 `card.py do`。
- 出處：`docs/REFERENCE.md`「已知限制」。
- With several sessions, commit through `card.py do` only.
