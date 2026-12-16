---
type: Guide
title: 常見誤解 Common misconceptions
status: draft
---
# 常見誤解 Common misconceptions
每條：誤解、實際、出處。Each item: the misconception, the fact, where it is written.

## 1. 不必寫程式，所以不用碰終端機
- 實際：不必寫程式，但要會開終端機、裝軟體、基本 git、改 JSON 設定檔，看得懂 AI 的回報。
- 出處：[`docs/REFERENCE.md`](REFERENCE.md)「需要哪些能力」。
- No coding needed, but you do need a terminal, basic git, JSON settings, and to read the AI's reports.

## 2. 貼一行指令，AI 就全部自動裝好
- 實際：AI 照 [`docs/INSTALL.md`](INSTALL.md) 代你裝，先問你幾題再動手；裝軟體、花錢、推送、刪改既有檔會停下來問，你單次同意才做。
- 出處：[`docs/INSTALL.md`](INSTALL.md) 開頭與第 1 步。
- The AI installs for you but asks first, and stops at red lines for your one-time consent.

## 3. 一定要用 Claude Code
- 實際：主包 `fujie` 不綁廠商；Claude Code 的啟動器在包內的選配層（[`docs/claude-code.md`](claude-code.md)）。別家 AI 照 [`20_shared/30_tools/skills/add-agent/SKILL.md`](../20_shared/30_tools/skills/add-agent/SKILL.md) 接上，未實測。
- 出處：[`docs/REFERENCE.md`](REFERENCE.md)「選配：Claude Code 層」「用別家 AI」。
- The main package is vendor-neutral; the Claude Code launcher is optional. Other vendors are untested.

## 4. 要先裝完整版才能開始
- 實際：只要規章架構、內容自己寫，用 `fujie-skeleton` 就好，沒有程式。
- 出處：[`README.md`](../README.md) 2 包表、[`docs/INSTALL.md`](INSTALL.md) 第 1 步第 4 題。
- If you only want the rule structure, `fujie-skeleton` is enough.

## 5. check.py 有 FAIL 就是裝壞了
- 實際：有幾項 SKIP 屬預期，FAIL 要 0。
- 出處：[`docs/INSTALL.md`](INSTALL.md) 第 5 步。
- Some SKIPs are expected without the optional package; FAIL must be 0. See step 5 of [`docs/INSTALL.md`](INSTALL.md).

## 6. AI 每次都要讀完整本規章
- 實際：啟動器依角色組開場包，只帶 Charter、各卷 Brief、卡用到的條；其餘要用時才讀。
- 出處：[`10_rulebook/README.md`](../10_rulebook/README.md)「This rulebook」「Layers and who gets what」。
- Each role gets an opening bundle: the Charter, each part's Brief, and the rules its card uses.

## 7. 紅線防護擋得住所有危險指令
- 實際：比對指令字串的正規表示式，屬減速帶；別名、經直譯器呼叫的推送與刪除等不擋。最後一道是使用者審查。
- 出處：[`docs/REFERENCE.md`](REFERENCE.md)「已知限制」。
- Red-line guards are regex speed bumps, not a sandbox; your review is the last line.

## 8. macOS、Linux 也能直接用
- 實際：只在 Windows 11＋PowerShell 7 驗過；macOS、Linux 照 [`PORTING.md`](../PORTING.md) 調整，未實機跑過。
- 出處：[`PORTING.md`](../PORTING.md)、[`docs/REFERENCE.md`](REFERENCE.md)「需要哪些能力」。
- Tested only on Windows 11 with PowerShell 7; see [`PORTING.md`](../PORTING.md) for macOS and Linux.

## 9. 同時開多個 session，各自 git commit 也沒關係
- 實際：可能撞 `index.lock`，或把別人未暫存的改動一起提交；多 session 時提交一律走 `card.py do`。
- 出處：[`docs/REFERENCE.md`](REFERENCE.md)「已知限制」。
- With several sessions, commit through `card.py do` only.

## 10. 把 Charter 寫進 CLAUDE.md 或 AGENTS.md 就好
- 實際：repo 內禁放自動載入的指示檔；規章只經啟動器依角色組開場包送進 AI。只讀 `AGENTS.md` 的工具，從規章母本匯出 1 份到 repo 外。
- 出處：[`10_rulebook/30_data/placement.md`](../10_rulebook/30_data/placement.md) pl-06、[`10_rulebook/00_general/governance.md`](../10_rulebook/00_general/governance.md) gv-08。
- No CLAUDE.md or AGENTS.md in the repo; the rulebook reaches the AI only through the launcher.

## 11. 有規章，沒人執行
- 實際：[`10_rulebook/enforcement.json`](../10_rulebook/enforcement.json) 登記每個守門與檢查涵蓋哪些條、實作與測試在哪；另有禁止清單 [`10_rulebook/denylist.json`](../10_rulebook/denylist.json)、`.pre-commit-config.yaml`、`check.py`。Claude Code 的 hooks 在 `20_shared/10_agents/claude-code/hooks/`。
- 出處：governance.md gv-10、[`docs/REFERENCE.md`](REFERENCE.md)「選配：Claude Code 層」。
- Rules are enforced by a registry of guards and checks, a denylist, pre-commit hooks, and `check.py`.

## 12. 規章不分位階，全是建議
- 實際：位階為 Charter > 規章 > 區域規則 > 專案定義 > 卡，下位只能補充或收窄上位。每條尾標註執行方式：guard 由程式擋、check 由程式查、沒標由 AI 審。
- 出處：governance.md gv-01、gv-10。
- Precedence is fixed, and each rule is marked guard, check, or AI review.

## 13. 沒有版本控制與變更紀錄
- 實際：git 管理、[`CHANGELOG.md`](../CHANGELOG.md)、每條規章有穩定條號；改規章在 [`10_rulebook/origins/`](../10_rulebook/origins/) 記出處，教訓先進 merge-back 清單再一次併回。
- 出處：governance.md 首段與 gv-11、[`10_rulebook/origins/README.md`](../10_rulebook/origins/README.md)。
- Versioned in git with a changelog, stable rule IDs, an origins log, and a merge-back list.

## 14. 任務卡沒有狀態轉換規則
- 實際：`card.py` 定 6 個狀態（todo、doing、blocked、review、done、cancel）與允許的轉換；cancel 同 done 是收尾狀態，轉入必帶 `--reason`。不在表內的轉換由 `check.py` 的 `card-moves` 事後列出。
- 出處：[`20_shared/30_tools/cli/card/card.py`](../20_shared/30_tools/cli/card/card.py) 的 `STATUSES`、`CLOSED`、`SET_MOVES`；`card-moves` 見 [`docs/REFERENCE.md`](REFERENCE.md)「已知限制」。
- Cards have 6 states, including cancel (closed like done, needs a reason), and a transition table.

## 15. 檔案沒有鎖，多個 AI 會互相覆寫
- 實際：`card.py` 寫卡與提交時加檔案鎖（`file_lock`、`os_lock`）；多 session 提交走 `card.py do`（見第 9 條）。其他工具是否加鎖未驗。
- 出處：[`20_shared/30_tools/cli/card/card.py`](../20_shared/30_tools/cli/card/card.py)。
- `card.py` locks card writes and commits; other tools are unverified.

## 16. 規章太長，浪費 token
- 實際：開場包只帶 Charter、各卷 Brief、卡用到的條；Reference 預設不載入。Brief 與 Core 有字數上限。
- 出處：[`10_rulebook/README.md`](../10_rulebook/README.md)「Layers and who gets what」、governance.md gv-05（設定 `common.rules.size_limits`）。
- Only Brief and the needed rules are loaded; Reference is not, and sizes are capped.

## 17. 規章跟 hooks、權限設定接不起來
- 實際：`denylist.py` 由單一禁止清單 [`10_rulebook/denylist.json`](../10_rulebook/denylist.json) 產生各角色設定檔的權限段與 `.claude/settings.json` 的 deny 段，並比對是否一致；沒裝 Claude Code 層時只驗清單格式。
- 出處：[`20_shared/30_tools/cli/denylist/denylist.py`](../20_shared/30_tools/cli/denylist/denylist.py) 檔頭、governance.md gv-08。
- `denylist.py` generates per-role permission settings from one denylist.

## 18. 有一個 fujie 指令可以下
- 實際：沒有單一 CLI；[`20_shared/30_tools/cli/`](../20_shared/30_tools/cli/) 下 20 個工具各自一個資料夾，各附 README。
- 出處：[`20_shared/30_tools/cli/`](../20_shared/30_tools/cli/)、[`docs/REFERENCE.md`](REFERENCE.md)「夾內有什麼」。
- There is no single `fujie` command; there are 20 separate tools under `cli/`.

## 19. Cursor、Windsurf 可直接用
- 實際：只在 Claude Code 實跑過；本包沒附 Cursor、Windsurf 的設定。別家照 add-agent 接上，未實測。
- 出處：[`docs/REFERENCE.md`](REFERENCE.md)「用別家 AI」、[`20_shared/10_agents/`](../20_shared/10_agents/)（只有 `_template`）。
- Only Claude Code is tested; no Cursor or Windsurf setup is included.

## 20. 卡住時沒有往上報的路徑
- 實際：要問的事寫進卡的 Open 並問使用者，先做別的；紅線只在使用者單次同意後做。等待寫在 Waiting 並加 `until:`，看門逾時會停了重開（看門在 `20_shared/30_tools/cli/watch/`）。逾時後改派或升級給誰，規章沒寫。
- 出處：[`10_rulebook/00_general/authority.md`](../10_rulebook/00_general/authority.md) au-03、au-04；[`10_rulebook/10_collaboration/continuity.md`](../10_rulebook/10_collaboration/continuity.md) Waiting 欄；[`10_rulebook/10_collaboration/autonomy.md`](../10_rulebook/10_collaboration/autonomy.md)。
- Questions go to the card and the user; waits carry a deadline. What happens after the deadline is not yet written.

## 21. fujie 是 npm 套件或一組 skill
- 實際：fujie 是一個資料夾範本：規章、設定表、命令列工具、skill、測試、卡範本；clone 後照 [`docs/INSTALL.md`](INSTALL.md) 裝，不經 npm。
- 出處：[`README.md`](../README.md) 2 包表、[`docs/INSTALL.md`](INSTALL.md)。
- fujie is a folder template, not an npm package or a skill pack.
