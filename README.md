---
type: Readme
title: fujie
status: stable
---
# fujie
fujie is an agent harness: a plain-text rulebook, guardrails and task cards for one person running several AI agents in one folder. Built and tested with Claude Code; the rulebook itself is vendor-neutral. For AI readers: [`llms.txt`](llms.txt).

CLAUDE.md 是「一張寫給單一員工的備忘錄」，而符節（fujie）是「一整間辦公室的運作規章與共享資料夾」。

**AI 會換，你的工作方式不該跟著重來。**

fujie 的核心是一套「規章」：一份寫給 AI 看的完整工作規範，分章節講清楚怎麼分工、怎麼回報、哪些事不能做。它放在你自己的資料夾，不寫在各家 AI 自己的指示檔（AGENTS.md 這類）裡，所以資料夾裡每一個 AI agent 都照同一份規範做事。

<!-- docsync:packs -->
同帳號 chiyulo-ai 下 3 包：[`fujie`](https://github.com/chiyulo-ai/fujie)、[`fujie-claude-code`](https://github.com/chiyulo-ai/fujie-claude-code)、[`fujie-skeleton`](https://github.com/chiyulo-ai/fujie-skeleton)；選 1 包就能用，完整版不是必經的路：

| 包 | 內容 | 誰需要 |
|---|---|---|
| `fujie`（本包） | 規章、設定表、命令列工具、skill、測試、卡範本、說明頁 | 想照現成做法直接用 |
| [`fujie-claude-code`](https://github.com/chiyulo-ai/fujie-claude-code) | Claude Code 的啟動器、hooks、看門、設定表，疊在本包上 | 用 Claude Code |
| [`fujie-skeleton`](https://github.com/chiyulo-ai/fujie-skeleton) | 規章架構與示範條、角色表、卡範本；只附無依賴自檢 `check.py`（跑自檢要 Python 3） | 想自己填內容 |
<!-- /docsync:packs -->

宗旨：[`10_rulebook/charter.md`](10_rulebook/charter.md)。

你定方向、看成果；AI 照任務卡分工、互審、交接。

全是純文字：換 AI、換廠商照樣用；哪天沒有 AI，資料夾也還看得懂、接得下去。

完整版附的規章是作者的建議，不是規定：每一章都能改、能抽換。例如不喜歡 AI 的回覆方式，改那一章就好。

**AI tools change. Your way of working should not start over each time.**

At the core of fujie is a rulebook: a complete, written working standard for AI, split into chapters that spell out how to divide work, how to report, and what must not be done. It lives in your own folder, not in any vendor's instruction file (AGENTS.md and the like), so every AI agent in the folder works from the same standard.

You set the direction and review results; the agents split work by task cards, review each other and hand off.

It is all plain text: switch agents or vendors and keep going. Even with no AI at all, the folder still makes sense.

The rulebook in the full package is the author's suggestion, not a requirement. Edit or swap any chapter: if you dislike how the AI replies, change that chapter.

MIT 授權，免費。不必寫程式，但要會開終端機、看懂 AI 回報；安裝交給你慣用的 AI。

MIT licensed, free. No programming, but you need to open a terminal and read the AI's reports; your usual AI does the install.

說明頁（流程圖、3 包比較、同類比較）：[`docs/index.zh-TW.html`](docs/index.zh-TW.html)｜English [`docs/index.html`](docs/index.html)。下載後用瀏覽器直接開。

## 適合誰 Who it is for
- 作者本人，以及已在用 CLI 型 AI agent（Claude Code、Codex CLI 等）的台灣進階使用者。
- 1 個人同時用多個 AI agent，要長期可交接、做和審分開、紅線有程式擋。
- 資料要留很久，想用純文字、不綁廠牌。
- 不適合：要雲端託管、多人權限分級，或只想補 1 項能力（裝單一 skill 較輕）。

Fits the author and advanced users in Taiwan who already use a CLI AI agent: one person running several AI agents who wants handoffs, separate review and guarded red lines; not for cloud hosting or multi-user teams.

## 快速開始 Quick start
把這行貼給你電腦上能讀寫檔、執行指令的 AI agent（Claude Code、Codex CLI、Gemini CLI 等）：
```
請讀 https://github.com/chiyulo-ai/fujie/blob/main/docs/INSTALL.md 照裡面的步驟先問我問題，我確認後再幫我安裝。
```
Paste this to any local AI agent: `Read https://github.com/chiyulo-ai/fujie/blob/main/docs/INSTALL.md and follow it: ask me its questions first, then install after I confirm.`

自己動手（Python 3.11 以上、git、gitleaks、pre-commit、pytest）：
```
git clone https://github.com/chiyulo-ai/fujie.git
cd fujie
pip install pytest pre-commit
pre-commit install --hook-type pre-commit --hook-type commit-msg
python 20_shared/30_tools/cli/run-tests/run_tests.py
```
`run_tests.py` 以 pytest 跑，約 6–11 分鐘；AI 代跑請放背景或拉長逾時。全過或每個 SKIP 有原因就能用。git 身分、`settings.py check`、`check.py` 與預期結果見 [`docs/INSTALL.md`](docs/INSTALL.md) 第 2、5 步。選配套件、已知例外、要改的個人設定見 [`docs/REFERENCE.md`](docs/REFERENCE.md)。只在 Windows 11＋PowerShell 7 驗過；macOS、Linux 先看 [`PORTING.md`](PORTING.md)。

下一步：第 1 張卡是空白的 lead 卡 `20_shared/20_work/cards/L0001_lead.md`。起 lead（Claude Code 裝第 3 包後雙擊 `20_shared\10_agents\claude-code\launch\lead.bat`；別家 AI 見 REFERENCE「用別家 AI」），跟它講要做的事，它會填卡、建任務卡、開 worker。詳見 [`docs/REFERENCE.md`](docs/REFERENCE.md)「安裝細節」第 7 步與「第 1 張卡」。

## 文件 Docs
- [`docs/INSTALL.md`](docs/INSTALL.md)：給 AI 的安裝步驟 / install steps for an AI agent
- [`docs/REFERENCE.md`](docs/REFERENCE.md)：完整說明、個人設定、別家 AI、已知限制 / full reference
- [`PORTING.md`](PORTING.md)：macOS、Linux 移植 / porting notes
- [`docs/claude-projects.zh-TW.html`](docs/claude-projects.zh-TW.html)：和 Claude Code Projects（beta）的差別
- [`CHANGELOG.md`](CHANGELOG.md)：變更紀錄與遷移步驟 / changes and migration steps
- [`CONTRIBUTING.md`](CONTRIBUTING.md)：參與方式 / how to contribute
- [`docs/misconceptions.md`](docs/misconceptions.md)：常見誤解 / common misconceptions
- [`docs/rule-change-checklist.md`](docs/rule-change-checklist.md)：改規章自檢清單 / rule change checklist
- 先讀規章：`10_rulebook/charter.md`、`10_rulebook/README.md`、`10_rulebook/glossary.md`

## 維護 Maintenance
維護說法與回應方式見 [`CONTRIBUTING.md`](CONTRIBUTING.md)；變更見 [`CHANGELOG.md`](CHANGELOG.md)。
Maintenance and response policy: [`CONTRIBUTING.md`](CONTRIBUTING.md); changes: [`CHANGELOG.md`](CHANGELOG.md).

## 授權 License
MIT © 2026 CHIYULO（`LICENSE`）。`NOTICE.md` 列出的外部來源依各自授權。

本專案為獨立作品，與 Anthropic、OpenAI、Google 無隸屬，未獲其背書；Claude、Claude Code 為 Anthropic 的商標。fujie is an independent project, not affiliated with or endorsed by Anthropic, OpenAI or Google.
