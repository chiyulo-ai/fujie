---
type: Readme
title: fujie 完整說明
status: stable
---
# fujie 完整說明 Reference
[`README.md`](../README.md) 的細節版：目的與 3 區、選配層、需要的能力、安裝細節、個人設定、別家 AI、夾內配置、已知限制。給 AI 的安裝步驟見 [`INSTALL.md`](INSTALL.md)。
The long version of [`README.md`](../README.md). Install steps for an AI agent: [`INSTALL.md`](INSTALL.md).

## 本夾目的與 3 區 Purpose and the 3 areas
目的：放進你電腦的一個資料夾，人和 AI 共用，設定齊全，重點是人機協作的工作流；也是 1 個人帶一隊 AI agent 的做法。規章與 AI 工作流都為這個目的而訂。

`30_workspace/` 下 3 區並排：
- 公司夾 [`30_workspace/10_company/`](../30_workspace/10_company/)：公司資料只要不是嚴格機密、限地端的，都會交給 AI 讀、改、優化。不可能在夾外另放一個資料夾、另做一套設定，所以和個人區並排放在夾內。
- 專案區 [`30_workspace/30_projects/`](../30_workspace/30_projects/)：用 AI 的人都會開發東西，開發的東西不一定只給自己用。
- 個人區 [`30_workspace/20_personal/`](../30_workspace/20_personal/)：每個人自己的需求。

公司夾豁免：公司夾跟著公司走，不可能全照本夾規章，所以公司夾有自己的區規則（例如 `30_workspace/10_company/rules.md`），可以擋掉規章的要求，兩邊不一致時以公司夾為準，同時照樣用夾內的工具與工作流；專案的 rules 是同一個道理（在 gv-01 範圍內）。Charter、紅線（花錢、對外送出、不可逆刪改）、機密規則不豁免；細節見 [`10_rulebook/README.md`](../10_rulebook/README.md) 前言與 gv-01。

Purpose: a folder on your computer shared by you and AI, fully set up, centred on the human–AI workflow; also a way for one person to run a team of AI agents. The rulebook and the AI workflow exist for this purpose.

Three areas sit side by side under `30_workspace/`: company (`10_company/`), because company data that is not strictly confidential or on-premises-only gets read, edited and improved by AI, and you cannot keep a second folder with a second setup outside; projects (`30_projects/`), because AI users build things that are not always only for themselves; personal (`20_personal/`), for your own needs.

Company-folder exemption: the company folder follows the company and cannot follow this rulebook in full. So the company folder has its own folder rules (such as `30_workspace/10_company/rules.md`) that can override the rulebook, with the company side winning on conflict, while still using the folder's tools and workflow; project rules work the same way, within gv-01. The Charter, red lines (spending money, sending out, irreversible deletes or edits) and secrets rules are never exempt; see the preface of [`10_rulebook/README.md`](../10_rulebook/README.md) and gv-01.

## 人怎麼用 How you work with it
1 天大致這樣：
1. 開 lead，用一兩句話說要做的事。
2. lead 建任務卡，寫目標、完成條件、範圍，派 worker 照卡做；做完由另一個 reviewer session 審。
3. 過程不必盯：狀態寫在卡上，隨時打開 [`20_shared/20_work/cards/`](../20_shared/20_work/cards/) 看。
4. 遇到花錢、對外發布、`git push`、不可逆刪改，AI 停下來問你，你單次同意才做。
5. 看成果：每項回報附 commit、測試結果、產出路徑；不滿意就退回，理由寫在卡上。
6. 隔天、session 掉了或換別家 AI：讀卡接著做。

A typical day: start the lead and say what you want in a sentence or two. The lead writes task cards (goal, done conditions, scope) and dispatches workers; a separate reviewer session checks the result. You need not watch: state lives on the cards in [`20_shared/20_work/cards/`](../20_shared/20_work/cards/). Spending money, publishing, `git push` and irreversible deletes stop and wait for your one-time consent. You review results that come with a commit, test output and file paths, and send back what falls short. Next day, after a dropped session or with another vendor's AI, the cards let work carry on.

## 選配：Claude Code 層 Optional Claude Code layer
Claude Code 層在本包內：啟動器、hooks、看門 `cli/watch/`、Claude Code 設定表 `10_rulebook/50_settings/agents/claude-code/`、專案設定範本 `.claude/settings.example.json`。用法見 [`claude-code.md`](claude-code.md)。
不用 Claude Code 就不必理它，也可以整層移走（見該頁「移除」）；要啟用專案設定，照 [`INSTALL.md`](INSTALL.md) 第 4 步的選配步驟。不用 Claude 見「用別家 AI」。
移走這一層後，規章與設定表裡指到 `claude-code.*`、`20_shared/10_agents/claude-code/` 的地方是懸空的參照；`settings.py check` 對這些每個廠商印 1 行 SKIP（廠商層未裝），不算 FAIL，摘要仍標 OK。
`check.py` 的預期結果見 [`INSTALL.md`](INSTALL.md) 第 5 步。
For the expected `check.py` result, see step 5 of [`INSTALL.md`](INSTALL.md).

**English.** Agents work from task cards; the human sets direction and reviews results. The rulebook defines the per-role opening bundle and the red lines; the Claude Code launchers and hooks ship in this repo as an optional layer ([`claude-code.md`](claude-code.md)); other vendors have no launcher here. Docs are in Traditional Chinese. Built and tested on Windows 11 with PowerShell 7; macOS and Linux are unverified, see [`PORTING.md`](../PORTING.md).

本 repo 從原作者在用的夾單向匯出，拿掉了私人內容（卡、紀錄、公司區、個人區、專案、帳密、封存、原作者機器的設定）與外部模型代理工具。

開場包只附 Claude Code 版（[`10_rulebook/bundles.json`](../10_rulebook/bundles.json)，精簡版）；各家 AI 與各 lead 可在規章範圍內自訂。

位階：Charter ＞ 規章 ＞ 區規則（`rules.md`）＞ 專案定義（`definition.md`）＞ 卡。先讀：[`10_rulebook/charter.md`](../10_rulebook/charter.md)、[`10_rulebook/README.md`](../10_rulebook/README.md)、[`10_rulebook/glossary.md`](../10_rulebook/glossary.md)。

## 需要哪些能力 What you need
- 不必寫程式，但要看懂 AI 回報；要讀得懂 Markdown、JSON 與終端機輸出。
- 會開終端機、裝軟體：Python 3.11 以上、git、gitleaks、pre-commit（見「安裝細節」第 1 步）。
- 會基本 git：clone、看狀態、commit。
- 會改 JSON 設定檔：模型等級、額度、機器規則（見「原作者的個人設定」）。
- 有 1 個 CLI 型 AI agent 可用：Claude Code 用包內的 Claude Code 層；別家照「用別家 AI」自己接（未實測）。
- 只在 Windows 11＋PowerShell 7 驗過；macOS、Linux 先看 [`PORTING.md`](../PORTING.md)。
- 上手比裝 1 個 skill 重：先讀 Charter 與規章表。

## 安裝細節 Install details
共同步驟：
1. 裝 Python 3.11 以上（核心工具只用標準函式庫；測試要 `pip install pytest`；選配工具另要套件：pdf-kit 要 `pypdf`、`pypdfium2`、`Pillow`，office-com 要 `python-docx`、`openpyxl`、`pywin32`，usage `--apply` 要 `pywinpty`；沒裝的那幾組測試不過）、git、gitleaks、pre-commit；`.test.mjs` 測試要 Node.js、`.test.ps1` 要 PowerShell 7。用 Claude Code 再裝 Claude Code CLI（照官方文件 https://code.claude.com/docs ），用訂閱帳號登入；不設 `ANTHROPIC_API_KEY`：用 API key 就是另外付費。
2. clone 到你要的位置。夾名不限，程式由檔案位置往上找根。
3. 在根跑 `pre-commit install --hook-type pre-commit --hook-type commit-msg`（裝提交前檢查與提交訊息檢查）。
4. 在 [`20_shared/30_tools/components/browser-driver/`](../20_shared/30_tools/components/browser-driver/) 跑 `npm install`（裝 Playwright 套件，截圖工具 page-shot 與其測試要用；瀏覽器用系統的 Edge）。
5. 跑測試：`python 20_shared/30_tools/cli/run-tests/run_tests.py`（macOS、Linux 用 `python3`），到全過或每個 SKIP 有原因。已知例外：沒裝選配套件的組不過；office-com 真開 Office 的測試預設 SKIP，設 `RUN_OFFICE_TESTS=1` 才跑；它比對整台機器的 Excel、Word 行程，機器上開著 Office 時會不過。
6. 改下面「原作者的個人設定」。
7. 起 lead：用 Claude Code：雙擊 `20_shared\10_agents\claude-code\launch\lead.bat`。用別家 AI：照「用別家 AI」接好，照該家 `20_shared/10_agents/<vendor>/launch.md` 手動開 session。

macOS、Linux 在第 1 次用前先看 [`PORTING.md`](../PORTING.md)：權限規則、刪除防護、電量、排程有幾處只寫了 Windows 的做法。

第 1 張卡：[`20_shared/20_work/cards/L0001_lead.md`](../20_shared/20_work/cards/L0001_lead.md) 是空白的 lead 卡。跟 lead 講要做的事，它會填 Goal、Done when、Scope；任務卡由它用 [`20_shared/30_tools/cli/card/`](../20_shared/30_tools/cli/card/) 建，再開 worker。

原作者的個人設定，要自己改：
| 項目 | 在哪 | 說明 |
|---|---|---|
| 模型等級 | [`10_rulebook/50_settings/common/models.json`](../10_rulebook/50_settings/common/models.json) 的 `tiers`、`role_tiers`、`lead_rotation`；各家子表 `10_rulebook/50_settings/agents/<家>/models.json`（Claude Code 的在 `agents/claude-code/`） | lead 輪替（`lead_rotation`）出廠是 `start_session: 1`、`cycle: ["strong/medium"]`；`common.quota.seven_day_downgrade` 的 `exempt_roles` 出廠是空清單 |
| 額度門檻 | [`10_rulebook/50_settings/common/quota.json`](../10_rulebook/50_settings/common/quota.json)、`common/session.json`；各家 `agents/<家>/limits.json`（Claude Code 的在 `agents/claude-code/`） | 依原作者的方案定；換成你的方案與習慣 |
| 付費 API | `common.session.clean_review`、[`20_shared/30_tools/cli/folder-review/`](../20_shared/30_tools/cli/folder-review/)、`cli/handoff/clean_review.py` | 會用 API key 花錢的工具。`common.session.clean_review` 出廠 `enabled: false`、`mode: digest`；改成 `true` 又放了金鑰檔，每次 lead `handoff.py takeover --apply` 都會把前任對話（遮罩後）送 API 並付費。`common.quota.api_month_cap_usd` 出廠 0：花費帳拒送一切付費呼叫，要用再照自己方案填 |
| 長期例外 | [`10_rulebook/denylist.json`](../10_rulebook/denylist.json) 的 `project_exceptions`（空清單，範例在 `project_exceptions_example`）；[`10_rulebook/00_general/authority.md`](../10_rulebook/00_general/authority.md) 的長期例外 | 例外登記在自己的使用者區，不寫進規章 |
| 機器規則 | [`10_rulebook/50_settings/machines/laptop.json`](../10_rulebook/50_settings/machines/laptop.json)、`linux.json`；[`10_rulebook/40_domains/machines.md`](../10_rulebook/40_domains/machines.md) | 已換成通用樣本（`<根目錄>`、`<備份夾>`）；自己建 `20_shared/50_machines/<機器>/rules.md` |
| 手機 | [`10_rulebook/50_settings/tools/android.json`](../10_rulebook/50_settings/tools/android.json) | 型號、規格已改成範例值；不做 Android 可不管 |
| 規章裡的出處 | 各卷 Reference；[`10_rulebook/origins/README.md`](../10_rulebook/origins/README.md) | 「維護者 <日期>」是原作者的決定出處；出處檔與原話沒附，設定表的 source、note 欄留有日期。照你的需要改，改法照 [`10_rulebook/00_general/governance.md`](../10_rulebook/00_general/governance.md) |

## 用別家 AI Other vendors
最小用法（不接廠商層、不填子表）：在根跑
```
python 20_shared/30_tools/cli/bundle/bundle.py lead --card 20_shared/20_work/cards/L0001_lead.md
```
最後一行印出開場包檔路徑（`20_shared/20_work/usage/bundles/lead-<時間>.md`），整份當第一句貼給任何 AI。這樣只帶規章與卡：守門（權限規則、hooks）與看門（`cli/watch/`）都不生效，刪檔、push、付費要自己把關。原作者只在 Claude Code 實跑過，他家未實測。沒有啟動器時派工、送審、收件、交棒的手動做法見 [`manual-flow.md`](manual-flow.md)。

完整接法：不用 Claude 就不用 Claude Code 層。照 skill [`20_shared/30_tools/skills/add-agent/SKILL.md`](../20_shared/30_tools/skills/add-agent/SKILL.md) 把另一家 AI（例：Codex、Gemini CLI）接上；每步有可重跑的檢查，總檢查 `python 20_shared/30_tools/skills/add-agent/check_agent.py <vendor>`。前 2 步：
1. 複製 2 個樣板夾（`<vendor>` 換成這家的 id，英文小寫、數字、連字號）：
   ```
   python -c "import shutil; shutil.copytree('20_shared/10_agents/_template', '20_shared/10_agents/<vendor>'); shutil.copytree('10_rulebook/50_settings/agents/_template', '10_rulebook/50_settings/agents/<vendor>')"
   ```
   兩夾檔內的 `<家名>`、`<家>`、`<vendor>` 換成 id；刪掉 `10_rulebook/50_settings/agents/<vendor>/README.md`（樣板的填表說明）。
2. 填 6 張設定子表 `10_rulebook/50_settings/agents/<vendor>/*.json`（limits、launch、permissions、hooks、handoff、models）：每筆 9 欄，`implements` 指回 `common.*`；不知道的值寫 `kind: unset`、`value: null`，不猜。填完：
   ```
   python 20_shared/30_tools/cli/settings/settings.py index --apply
   python 20_shared/30_tools/cli/settings/settings.py check
   ```
   `check` 0 FAIL、`python 20_shared/30_tools/cli/settings/settings.py table <vendor>.models` 印得出來就過。
3. 第 3 步起照 skill：權限對照 `denylist-map.md`、啟動與交棒寫法、冒煙測試、登記。原作者只實跑過 Claude Code；別家的接法是樣板，未實測。

## 部署推薦 Deploy
本機工具，不需要主機或雲端服務，免費。
- 推薦：Windows 11＋PowerShell 7，clone 下來直接用。
- 替代：macOS、Linux 照 [`PORTING.md`](../PORTING.md) 調整（unverified）。
- 費用：本包免費；AI 的費用看用哪家（原作者用 Claude Code 訂閱）。付費 API 的工具出廠關閉（`clean_review.enabled: false`、月上限 0）。

## 夾內有什麼 Layout
| 夾 | 放什麼 |
|---|---|
| `10_rulebook/` | `charter.md`（7 條原則）、5 卷規章、`50_settings/` 設定表、`60_roles/` 角色檔、`glossary.md`、`denylist.json`（禁止清單）、`80_library/`（外部參考的登記） |
| [`20_shared/20_work/`](../20_shared/20_work/) | 卡、待併清單 `inbox.md`、試用夾；執行期才建的夾見 [`PORTING.md`](../PORTING.md) 第 0 節 |
| [`20_shared/30_tools/`](../20_shared/30_tools/) | `cli/` 命令列工具、`skills/`、`components/` 零件 |
| [`20_shared/40_identity/`](../20_shared/40_identity/) | 帳密；內容不進 git。AI 讀取靠禁止清單擋常見讀法，屬減速帶，擋不住所有繞法（見「已知限制」） |
| `30_workspace/` | `10_company/`、`20_personal/`、`30_projects/`（含分類夾）的空骨架，每夾 1 份 README；內容不進 git |
| `90_archive/` | 封存（空） |
| `docs/` | 說明頁 `index.html`、`index.zh-TW.html`、Projects 對照 `claude-projects.zh-TW.html`；`github-topics.txt` |

## 已知限制 Known limitations
- 多個 session 共用同一工作目錄：`card.py do` 只提交指名的檔，`index.lock` 佔用中時重試；自己下 `git commit` 的 session 仍可能撞鎖，或把別人未暫存的改動一起提交。同時開多個 session 時，提交一律走 `card.py do`。
- 測試隔離靠規章（[`10_rulebook/20_engineering/testing.md`](../10_rulebook/20_engineering/testing.md) 的 te-01、te-02：自建暫存夾、port 0）與 `check.py` 的 WARN，沒有程式強制；多個 session 同時跑測試時，不照規章寫的測試會互相干擾。
- 卡片狀態機的閘門看 `AI_SESSION`：值為空（自己的終端機、沒經啟動器開的 AI）或 lead 開的 subagent 繼承同值時不擋；`check.py` 的 `card-moves` 會事後列出不在轉換表內的卡狀態轉換，只報告、不阻擋。接別家 AI 時，由它的啟動器設好 `AI_SESSION`。
- 權限表的 Rule of Two 欄只記錄、不擋：使用者點名公司區或個人區後，lead、sub-lead、worker 可同時讀外部網頁、碰私人資料、寫檔或提交，遇 prompt injection 有外洩風險。點名私人區的卡，不要同時要它讀外部網頁。
- 開場包依條號、段名、正規表示式切規章：條號或段名對不到會印 WARN 並改給 Brief；`bundles.json` 的 `ref_match` 對不到時只少帶 Reference 行，不提醒。改規章標題或編號後，用 `bundle.py <角色>` 重組一次看輸出。
- worker、reviewer 固定 `strong` 等級，`standard`、`light` 只做機械或大量文字工作；小模型能否穩定跑完「讀卡到提交」整條流程未實測。
- 目前只實跑過 1 家廠商：所有角色與審查同屬一個模型家族，盲點會一起出現；每任清理、強制審查、多層守門的 token 與維護成本未量測。
- 紅線防護是正規表示式比對指令字串，屬減速帶：`git push` 的別名、`git send-pack`、`gh`、經直譯器（python、node）呼叫的推送與刪除不擋；`git commit -n`、改 `core.hooksPath` 不擋；寫根目錄外只擋 Write、Edit、NotebookEdit，shell 指令寫檔不擋；讀帳密夾只擋常見讀法。最後一道是使用者審查。
- 上傳外送與間接刪除的禁止規則只比對常見寫法（`curl -F`／`--data-binary @`、`-T`、`-InFile`、`scp`、`find -delete`、`pwsh -c Remove-Item`、`cmd /c del`）；經腳本或其他工具上傳、刪除不擋。
- 紅線逐項對照（[`10_rulebook/00_general/authority.md`](../10_rulebook/00_general/authority.md) au-04）：有登記 guard 的是上面說的減速帶，「只靠文字」的沒有程式擋。

| 紅線（au-04） | guard（enforcement.json） |
|---|---|
| 花錢 | `paid-guard` |
| 對外送出、發布 | 只靠文字 |
| 推送（push） | `push` |
| 不可逆刪改 | `no-direct-delete` |
| 改 Charter | `protected-shell-write` |
| 建排程、常駐程式、開機啟動項 | `schedule-deny`、`notify-schedule-tools` |
| 看不出目標的指令（各紅線共用） | `obscured-command` |

表由包根跑這行產出（比對 guard 的 how 欄關鍵字；上一條的上傳禁止規則沒登記在 enforcement.json，不列）：`python -c "import json;E=[e for e in json.load(open('10_rulebook/enforcement.json',encoding='utf-8'))['entries'] if e['kind']=='guard'];q=chr(96);R=[('花錢','花錢'),('對外送出、發布','對外'),('推送（push）','push'),('不可逆刪改','刪除'),('改 Charter','10_rulebook'),('建排程、常駐程式、開機啟動項','排程'),('看不出目標的指令（各紅線共用）','看不出')];print('| 紅線（au-04） | guard（enforcement.json） |');print('|---|---|');[print('| '+n+' | '+('、'.join(q+e['name']+q for e in E if k in e['how']) or '只靠文字')+' |') for n,k in R]"`

- [`10_rulebook/enforcement.json`](../10_rulebook/enforcement.json) 的 test 欄有的寫的是規劃中的測試，不是每條都已有對應測試檔。
- `.pre-commit-config.yaml` 的本機 hook 呼叫 `python`；macOS、Linux 只有 `python3` 時先建別名或改這行（見 [`PORTING.md`](../PORTING.md)）。
- 在 Windows 建的 commit 不一定帶執行權限位元；macOS、Linux clone 後若 `pre-commit`、`commit-msg`、`launch.sh` 不能執行，跑 `chmod +x`（見 [`PORTING.md`](../PORTING.md)）。
- 外部文件摘要（`10_rulebook/80_library/notes/claude-kb/` 等）因授權未明不附；cc-update、whats-new 工具會在本機重建。
- 跨家派工未支援：lead 只能派同一家 AI 的 worker，不能把卡派給別家 AI。
- 20 個以上 session 並行未實測。

**English.**
- Several sessions in one working folder: `card.py do` commits only the named files and retries on `index.lock`; a session running plain `git commit` can still hit the lock or commit another session's unstaged edits. Commit through `card.py do` when running several sessions.
- Test isolation is a rule (te-01, te-02 in [`10_rulebook/20_engineering/testing.md`](../10_rulebook/20_engineering/testing.md): own temp folder, port 0) plus a `check.py` WARN; nothing enforces it. Tests that ignore the rule can interfere when sessions run tests at the same time.
- The card state gate keys on `AI_SESSION`. It does not block when the value is empty (your own terminal, an AI not started by a launcher) or when a lead's subagent inherits the same value; the `card-moves` check in `check.py` lists transitions outside the transition table after the fact; it reports, it does not block. When wiring another vendor, have its launcher set `AI_SESSION`.
- The Rule of Two column in the authority table records only; it blocks nothing. Once the user names the company or personal area, a lead, sub-lead, or worker can read web pages, touch private data, and write or commit in the same session, so a prompt injection could leak data. Do not ask a card that names a private area to read web pages too.
- Opening bundles cut the rulebook by rule ID, section name, and regex. A missing ID or section prints a WARN and falls back to the Brief; a `ref_match` in `bundles.json` that matches nothing just drops Reference lines with no warning. After renaming or renumbering rules, rebuild with `bundle.py <role>` and check the output.
- Workers and reviewers always run at the `strong` tier; `standard` and `light` only do mechanical or bulk-text work. Whether smaller models can reliably run the whole read-card-to-commit chain is untested.
- Only one vendor has been run end to end, so every role and review shares one model family and its blind spots. The token and upkeep cost of per-term cleanup, mandatory review, and layered guards has not been measured.
- Red-line guards match command strings by regex; they are speed bumps. Aliases of `git push`, `git send-pack`, `gh`, and pushes or deletes through interpreters (python, node) are not blocked; `git commit -n` and changing `core.hooksPath` are not blocked; writes outside the root are blocked only for Write, Edit, NotebookEdit, not shell commands; reading the credentials folder is blocked only for common commands. The last line of defence is the user's review.
- Deny rules for uploads and indirect deletes match only common forms (`curl -F`/`--data-binary @`, `-T`, `-InFile`, `scp`, `find -delete`, `pwsh -c Remove-Item`, `cmd /c del`); uploads or deletes through scripts or other tools are not blocked.
- Red line by red line (au-04): see the table in the Chinese list above, generated from `enforcement.json` by the command under it. Spending, push, direct deletes, Charter edits by shell, schedules and obscured commands have registered guards (speed bumps as above); sending or publishing outside relies on written rules only.
- Some `test` entries in [`10_rulebook/enforcement.json`](../10_rulebook/enforcement.json) name planned tests; not every rule has a test file yet.
- The local hooks in `.pre-commit-config.yaml` call `python`; on macOS or Linux with only `python3`, add an alias or edit that line (see [`PORTING.md`](../PORTING.md)).
- Commits made on Windows may lack the executable bit; if `pre-commit`, `commit-msg` or `launch.sh` will not run after cloning on macOS or Linux, run `chmod +x` (see [`PORTING.md`](../PORTING.md)).
- Summaries of external docs (`10_rulebook/80_library/notes/claude-kb/` etc.) are not shipped because their licence is unclear; the cc-update and whats-new tools rebuild them locally.
- Cross-vendor dispatch is not supported: a lead can dispatch only workers from the same AI vendor, not hand a card to another vendor's AI.
- Running 20 or more sessions in parallel is untested.

## 關鍵字 Keywords
Repo：`fujie`。description 與 topics 見 [`repo-meta.md`](../repo-meta.md)、[`docs/github-topics.txt`](github-topics.txt)。
claude-code, ai-agents, multi-agent, multi-agent-systems, agent-workflow, agent-orchestration, agentic-ai, agentic-coding, context-engineering, prompt-engineering, agent-skills, ai-guardrails, ai-safety, rulebook, workspace-template, project-template, task-management, llm, anthropic, claude
