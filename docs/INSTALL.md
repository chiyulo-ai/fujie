---
type: Readme
title: fujie 安裝說明（給 AI agent）
status: stable
---
# fujie 安裝說明（給 AI agent）
Install guide for an AI agent. The user pasted one line asking you to read this file. Follow the steps in order; talk to the user in their language (default Traditional Chinese).

使用者貼了一行指令要你讀這份。由你代使用者全部裝好，只在紅線停下來問。照下面順序做，每做完 1 項把 `- [ ]` 當成已勾：
- 先問完第 1 步的問題、等使用者確認，才動手。
- 每步做完，用一兩句告訴使用者結果；失敗就停下來說原因，不要猜著繞過。
- 安裝軟體、花錢、推送到網路、刪改使用者既有的檔，先問、單次同意才做。
- 不要設 `ANTHROPIC_API_KEY` 或任何付費 API 金鑰。
- 本檔不是自動載入的指示檔，裝完可以留著或刪掉，不影響使用。

## 1. 先問使用者
- [ ] 用哪家 AI？（Claude Code、Codex CLI、Gemini CLI、其他）
- [ ] 作業系統？（只在 Windows 11＋PowerShell 7 驗過；macOS、Linux 要照 [`PORTING.md`](../PORTING.md) 調整）
- [ ] 要放在哪個資料夾？給上層路徑；夾名不限。
- [ ] 要哪一包？
   - `fujie`：完整版，規章、工具、測試都有；Claude Code 的啟動器、hooks、看門也在包內。用 Claude Code 或別家 AI 都選這個。
   - `fujie-skeleton`：只要規章架構，內容自己寫；只附無依賴自檢 `check.py`。
- [ ] 缺的軟體要不要由你代裝？（見第 2 步清單）
- [ ] 要不要裝選配套件？pdf-kit（`pypdf`、`pypdfium2`、`Pillow`）、office-com（`python-docx`、`openpyxl`、`pywin32`）、截圖工具 page-shot（Node.js＋`npm install`）。不裝只是那幾組測試不過。
- [ ] 把答案複述一次給使用者確認。

## 2. 檢查前置軟體
骨架版只要 git；跑自檢 `check.py` 要 Python 3。其餘：
- [ ] 跑下面 5 行，記下缺的：
```
python --version        # 3.11 以上；macOS、Linux 用 python3
git --version
gitleaks version
pre-commit --version
python -m pytest --version
```
- [ ] 缺的列給使用者，經同意再裝（`pip install pre-commit pytest`；gitleaks 照 https://github.com/gitleaks/gitleaks 的安裝方式）。
- [ ] git 身分：跑下面 2 行，有空白的請使用者給名字與 email，再用後 2 行設定（不設的話第一次 commit 會失敗）：
```
git config user.name
git config user.email
git config --global user.name "<名字>"
git config --global user.email "<email>"
```
- [ ] 用 Claude Code：另要 Claude Code CLI，照 https://code.claude.com/docs 安裝，用訂閱帳號登入。

## 3. 下載到使用者指定的資料夾
- [ ] 在第 1 步第 3 題的上層資料夾執行，只 clone 選到的包；要改夾名就在指令最後加夾名：
```
git clone https://github.com/chiyulo-ai/fujie.git
git clone https://github.com/chiyulo-ai/fujie-skeleton.git
```

## 4. 設定
完整版（在 `fujie` 夾內）：
- [ ] 裝 git hook：
```
pre-commit install --hook-type pre-commit --hook-type commit-msg
```
- [ ] 選了 page-shot：在 [`20_shared/30_tools/components/browser-driver/`](../20_shared/30_tools/components/browser-driver/) 跑 `npm install`。

用 Claude Code 才做的選配步驟（在 `fujie` 夾內；不做也能用啟動器）：
- [ ] 先告訴使用者這份設定會做什麼：加一組 deny 規則、關自動記憶、內建 skill、claude.ai connectors 與 workflows、對話紀錄保留 36500 天。使用者同意才複製；`.claude/settings.json` 已存在時，下面這行會報 `FileExistsError` 停下、不動原檔，這時先問使用者。內容與移除方式見 [`docs/claude-code.md`](claude-code.md)。
```
python -c "d=open('.claude/settings.example.json','rb').read(); open('.claude/settings.json','xb').write(d)"
```

骨架版：
- [ ] 把 `START-HERE.md` 複製成這家 AI 會自動讀的檔名（Claude Code 是 `CLAUDE.md`，Codex CLI 是 `AGENTS.md`，其他問使用者），之後照骨架版 [`README.md`](../README.md)「怎麼填」。

## 5. 驗證
完整版（在 `fujie` 夾內）：
- [ ] 跑下面 3 行：
```
python 20_shared/30_tools/cli/settings/settings.py check
python 20_shared/30_tools/cli/check/check.py
python 20_shared/30_tools/cli/run-tests/run_tests.py
```
- [ ] `run_tests.py` 約 6 分鐘（實測 362s，Windows 11、同機負載高時）；加 `--jobs 4` 組間並行約 3.5 分鐘（實測 210s）。放背景跑，或把指令逾時拉到 15 分鐘以上，免得中途斷掉。office-com 真開 Excel、Word 的 3 項預設 SKIP，要跑設 `RUN_OFFICE_TESTS=1`（多 40–105s）。
- [ ] `settings.py check` 沒有 FAIL。
- [ ] `check.py`：0 FAIL。有沒有做第 4 步的選配步驟都一樣；SKIP 1 屬預期：`reply-shape`（還沒有存下的回覆）。WARN 可留。本項是 check 預期結果的唯一出處，其他文件連到這裡。
- [ ] 用 Claude Code：跑 `python 20_shared/10_agents/claude-code/launch/launch.py lead --dry-run`（只印指令，不開視窗）。沒做選配步驟時多 1 行 SKIP（沒啟用 `.claude/settings.json`），屬預期。
- [ ] `run_tests.py` 全過，或每個 SKIP、不過都能對到 [`docs/REFERENCE.md`](REFERENCE.md)「安裝細節」列的已知例外（沒裝的選配套件印 SKIP、設了 `RUN_OFFICE_TESTS=1` 又開著 Office 時 office-com 不過）。

骨架版：
- [ ] 在骨架夾內跑 `python 20_shared/30_tools/check/check.py`（macOS、Linux 用 `python3`），回 `[check] OK`。
- [ ] `git status` 只多出第 4 步複製的入口檔（例 `CLAUDE.md`），沒有別的改動。

## 6. 回報與下一步
- [ ] 用幾行告訴使用者：裝了哪些包、放在哪、驗證結果（含預期的例外）。
- [ ] 提醒個人設定要自己改：模型等級、額度門檻、機器規則等，見 [`docs/REFERENCE.md`](REFERENCE.md)「原作者的個人設定」表。
- [ ] 提醒怎麼開始用：Claude Code 雙擊 `20_shared\10_agents\claude-code\launch\lead.bat`；別家 AI 照 [`20_shared/30_tools/skills/add-agent/SKILL.md`](../20_shared/30_tools/skills/add-agent/SKILL.md) 接上。第 1 張卡是 [`20_shared/20_work/cards/L0001_lead.md`](../20_shared/20_work/cards/L0001_lead.md)，內容全空；開口第一句可照這樣說：「你是 lead，卡號 L0001；我要做 ＿＿」，lead 會接著問清楚、填卡。
- [ ] 提醒說明頁：[`docs/index.zh-TW.html`](index.zh-TW.html)，用瀏覽器開；常見誤解見 [`docs/misconceptions.md`](misconceptions.md)。
