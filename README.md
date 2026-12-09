# fujie
符節（fujie）是放進你電腦的一個資料夾，人和 AI 共用，設定齊全，重點是人機協作的工作流；也是 1 個人帶一隊 AI agent 的做法。CLAUDE.md 是「一張寫給單一員工的備忘錄」，符節是「一整間辦公室的運作規章與共享資料夾」。純文字的規章、守門與任務卡；用 Claude Code 建置與測試，規章本身不綁廠商。給 AI 讀的入口：[`llms.txt`](llms.txt)。English summary: [English](#english).

狀態：`preview`（預覽）。沒有正式 Release、只在 Windows 11 驗過、有已知限制；字樣定義見 [`CONTRIBUTING.md`「專案狀態」](CONTRIBUTING.md#專案狀態-project-status)。

**AI 會換，你的工作方式不該跟著重來。**

- 你定方向、看成果；AI 照任務卡分工、互審、交接。
- 核心是一套寫給 AI 的規章，放在你自己的資料夾，不寫進各家指示檔（AGENTS.md 這類），每個 agent 照同一份做事。
- 全是純文字：換 AI、換廠商照樣用；沒有 AI，資料夾也看得懂。
- 規章是作者的建議，每章都能改、能抽換。

<!-- docsync:packs -->
同帳號 chiyulo-ai 下 3 包：[`fujie`](https://github.com/chiyulo-ai/fujie)、[`fujie-claude-code`](https://github.com/chiyulo-ai/fujie-claude-code)、[`fujie-skeleton`](https://github.com/chiyulo-ai/fujie-skeleton)；選 1 包就能用，完整版不是必經的路：

| 包 | 內容 | 誰需要 |
|---|---|---|
| `fujie`（本包） | 規章、設定表、命令列工具、skill、測試、卡範本、說明頁 | 想照現成做法直接用 |
| [`fujie-claude-code`](https://github.com/chiyulo-ai/fujie-claude-code) | Claude Code 的啟動器、hooks、看門、設定表，疊在本包上 | 用 Claude Code |
| [`fujie-skeleton`](https://github.com/chiyulo-ai/fujie-skeleton) | 規章架構與示範條、角色表、卡範本；只附無依賴自檢 `check.py`（跑自檢要 Python 3） | 想自己填內容 |
<!-- /docsync:packs -->

## 適合誰
- 已在用 CLI 型 AI agent（Claude Code、Codex CLI 等）、1 人帶多個 agent、要長期可交接、做和審分開、要部分紅線有程式減速（推送、花錢、建排程等；其餘只靠規章文字，對照見 [`docs/REFERENCE.md`](docs/REFERENCE.md)「已知限制」）的人。
- 不適合：雲端託管、多人權限分級，或只想補 1 項能力（裝單一 skill 較輕）；修 bug 與更新不承諾時程。
- MIT，免費；不必寫程式，但要會開終端機、看懂 AI 回報。

## 快速開始
把這行貼給你電腦上能讀寫檔、執行指令的 AI agent：
```
請讀 https://github.com/chiyulo-ai/fujie/blob/main/docs/INSTALL.md 照裡面的步驟先問我問題，我確認後再幫我安裝。
```
自己動手（Python 3.11 以上、git、gitleaks、pre-commit、pytest）：`git clone` 後跑 `pre-commit install --hook-type pre-commit --hook-type commit-msg` 與 `python 20_shared/30_tools/cli/run-tests/run_tests.py`（約 6 分鐘；加 `--jobs 4` 約 3.5 分鐘）。細節見 [`docs/INSTALL.md`](docs/INSTALL.md)。只在 Windows 11＋PowerShell 7 驗過；macOS、Linux 見 [`PORTING.md`](PORTING.md)。

下一步：起 lead，跟它講要做的事，它會填第 1 張卡 [`20_shared/20_work/cards/L0001_lead.md`](20_shared/20_work/cards/L0001_lead.md)、建任務卡、開 worker；見 [`docs/REFERENCE.md`](docs/REFERENCE.md)「第 1 張卡」。

## 文件
- [`docs/REFERENCE.md`](docs/REFERENCE.md)：完整說明、個人設定、別家 AI、已知限制
- 說明頁（流程圖、3 包比較）：[`docs/index.zh-TW.html`](docs/index.zh-TW.html)｜[`docs/index.html`](docs/index.html)
- [`CHANGELOG.md`](CHANGELOG.md)、[`CONTRIBUTING.md`](CONTRIBUTING.md)、[`docs/misconceptions.md`](docs/misconceptions.md)、[`docs/rule-change-checklist.md`](docs/rule-change-checklist.md)、[`docs/claude-projects.zh-TW.html`](docs/claude-projects.zh-TW.html)
- 規章從這讀起：[`10_rulebook/charter.md`](10_rulebook/charter.md)、[`10_rulebook/README.md`](10_rulebook/README.md)、[`10_rulebook/glossary.md`](10_rulebook/glossary.md)

## 長期維護
- 修 bug；工作流與規章隨實際使用更新。
- 補丁另外發布（見 CHANGELOG 的遷移步驟）；配套 skill 另外發布。
- 維護說法（人力、回應方式）只寫在 [`CONTRIBUTING.md`](CONTRIBUTING.md)。

## 授權
MIT © 2026 CHIYULO（[`LICENSE`](LICENSE)）。[`NOTICE.md`](NOTICE.md) 列出的外部來源依各自授權。本專案為獨立作品，與 Anthropic、OpenAI、Google 無隸屬，未獲其背書；Claude、Claude Code 為 Anthropic 的商標。

## English
fujie is an agent harness: a folder on your computer shared by you and AI, fully set up, centred on the human–AI workflow; it is also how one person runs a team of AI agents. A plain-text rulebook, guardrails and task cards; built and tested with Claude Code, the rulebook itself is vendor-neutral.

- Status: `preview` — no formal release yet, verified only on Windows 11, with known limitations; definitions in [`CONTRIBUTING.md`](CONTRIBUTING.md#專案狀態-project-status).
- AI tools change; your way of working should not start over.
- You set direction and review; agents split work by task cards, review each other and hand off.
- The rulebook lives in your folder, not in any vendor's instruction file; it is plain text, so you can switch vendors, or use no AI, and the folder still makes sense. Edit or swap any chapter.
- Fits one person running several CLI AI agents who wants handoffs, separate review and code speed bumps on some red lines (push, spending, schedules; the rest rely on written rules, see Known limitations in [`docs/REFERENCE.md`](docs/REFERENCE.md)); not for cloud hosting or multi-user teams; no promised timeline for fixes or updates. MIT, free; no programming, but you need a terminal.
- Quick start: paste the line under 快速開始 to a local AI agent, or follow [`docs/INSTALL.md`](docs/INSTALL.md); full reference: [`docs/REFERENCE.md`](docs/REFERENCE.md); guide page: [`docs/index.html`](docs/index.html).
- Patches and companion skills are released separately; maintenance terms: [`CONTRIBUTING.md`](CONTRIBUTING.md).
- fujie is an independent project, not affiliated with or endorsed by Anthropic, OpenAI or Google.
