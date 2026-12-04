---
type: Skill
title: Add Agent
name: add-agent
description: 把另一家 AI（別家 CLI 或模型）接上本架構：複製 2 個樣板夾、填 6 份文件與 6 張設定子表、對照禁止清單、冒煙測試、登記。不用 Claude 也能照做。
when: 要讓 Claude Code 以外的 AI agent（例：Codex、Gemini CLI、DeepSeek）在本夾工作時。
status: draft
source: 設計第 6 節「送達」末段
---
# 接新 AI

平台：指令用 `/` 路徑，PowerShell 7 與 bash 都能跑；Windows 已驗，macOS、Linux 把 `python` 換 `python3`，unverified。
每步的「檢查」可重跑；全部步驟的總檢查是 `python 20_shared/30_tools/skills/add-agent/check_agent.py <vendor>`（唯讀，0 全過；1 有 FAIL，或步驟 7 冒煙測試還有未跑項：未跑只印 WARN，還沒接上真廠商時屬預期）。

## 何時用
- 新的一家 AI 要在本夾領卡做事。
## 何時不用
- 同一家換模型：只改 `10_rulebook/50_settings/common/models.json` 的等級對照。
- 只想問外部模型意見：不必接，貼給它再把回答當外來資料。

## 名詞
- `<vendor>`：這一家的 id，英文小寫、數字、連字號，例 `example-vendor`。以下指令把 `<vendor>` 換成它。
- 根：同時有 `10_rulebook/` 與 `20_shared/` 的夾。所有指令在根執行。
- 等級：frontier、strong、standard、light。型號只寫在設定子表，別處寫等級。

## 步驟
0. 前置與基準
   - 裝 Python 3.11 以上與 git。第 1 次用本包，先照 `PORTING.md` 第 0 節建執行期的夾。
   - 記下接之前的設定檢查結果：`python 20_shared/30_tools/cli/settings/settings.py check`，把最後一行（`FAIL n 項` 或 `OK`）抄進 `20_shared/10_agents/<vendor>/smoke-test.md` 的檔尾（步驟 1 建好後）。
   - 檢查：上面指令有輸出最後一行。

1. 複製 2 個樣板夾
   ```
   python -c "import shutil; shutil.copytree('20_shared/10_agents/_template', '20_shared/10_agents/<vendor>'); shutil.copytree('10_rulebook/50_settings/agents/_template', '10_rulebook/50_settings/agents/<vendor>')"
   ```
   - 把兩夾所有檔裡的 `<家名>`、`<家>`、`<vendor>` 換成 `<vendor>`；JSON 的 `common.<區>.<名>` 換成真的意圖 id（步驟 2）。
   - 刪掉複製過來的說明檔 `10_rulebook/50_settings/agents/<vendor>/README.md`，與 `20_shared/10_agents/<vendor>/settings.md`（有的話）：只是樣板的填表說明，內容在步驟 2，留著會有第 2 份。刪除用 `python 20_shared/30_tools/cli/safe-delete/safe_delete.py <路徑> --apply`（搬進垃圾夾，可回復；不帶 `--apply` 只列）。
   - 夾內不放這家會自動載入的指示檔（`AGENTS.md`、`GEMINI.md`、`.cursorrules` 等，清單在設定 `common.layout.autoload_files`）。規章只經開場包送達。
   - 檢查：`check_agent.py <vendor>` 的「步驟 1」OK；佔位字一行要到步驟 6 做完才會 0。

2. 填 6 張設定子表 `10_rulebook/50_settings/agents/<vendor>/*.json`
   - 每張：`table` 是 `<vendor>.<檔名>`（例 `example-vendor.limits`）；每筆 `id` 以 `table` 加 `.` 開頭。
   - 每筆 9 欄都要有：`id`、`name`、`kind`（value｜list｜map｜trigger｜unset）、`value`、`status`（planned｜applied｜declined｜retired）、`implements`（指回 `common.*` 的意圖 id；沒有對應寫 `""`）、`where`（陣列，每項有 `at` 與 `verify`）、`source`（廠商文件網址或實測日）、`note`。`name`、`source` 不可空。
   - 還不知道的值：`kind` 寫 `unset`、`value` 寫 `null`、`note` 寫原因。不要猜數字。
   - 每張至少這幾筆（`implements` 的 id 都存在；查內容：`python 20_shared/30_tools/cli/settings/settings.py get <id>`）：

     | 檔 | 至少的筆 | implements |
     |---|---|---|
     | `limits.json` | 交棒門檻（token 數）；額度讀法；超額會不會扣錢 | `common.session.handoff_point`、`common.quota.reading_file`、`common.quota.paid_paths` |
     | `launch.json` | 角色對到等級與型號；第一句的寫法 | `common.models.role_tiers`、`common.session.successor_first_line` |
     | `permissions.json` | 會詢問的動作改成直接拒；不載入夾內指示檔 | `common.autonomy.deny_instead_of_prompting`、`common.layout.autoload_files` |
     | `hooks.json` | 收工閘門；存最後回覆；遭擋紀錄 | `common.autonomy.stop_gate`、`common.session.final_reply_format`、`common.autonomy.blocked_action` |
     | `handoff.json` | 怎麼開接手者、怎麼關前任；待命分鐘 | `common.session.predecessor_close`、`common.session.standby_minutes` |
     | `models.json` | 4 個等級各 1 筆：型號、價格、方案限制、查證日 | `common.models.tiers` |

   - 1 筆的樣子：
     ```json
     {
       "id": "example-vendor.limits.handoff_tokens",
       "name": "交棒門檻",
       "kind": "unset",
       "value": null,
       "status": "planned",
       "implements": "common.session.handoff_point",
       "where": [{"at": "20_shared/10_agents/example-vendor/launch.md", "verify": "python 20_shared/30_tools/cli/settings/settings.py get example-vendor.limits.handoff_tokens"}],
       "source": "待查廠商文件",
       "note": "上下文大小未公布；實測後填"
     }
     ```
   - 填完重產總表再檢查：
     ```
     python 20_shared/30_tools/cli/settings/settings.py index --apply
     python 20_shared/30_tools/cli/settings/settings.py check
     ```
   - 檢查：`check` 的 FAIL 數不多於步驟 0 的基準，且沒有一行含 `<vendor>`；`python 20_shared/30_tools/cli/settings/settings.py table <vendor>.models` 印得出 4 筆。

3. 權限對照 `20_shared/10_agents/<vendor>/denylist-map.md`
   - 正本是 `10_rulebook/denylist.json`；它的 `deny` 欄是 Claude Code 的寫法，只當意圖看，不照抄。
   - 產出最新的列：`python 20_shared/30_tools/skills/add-agent/check_agent.py --list-deny`，整批貼進表格，取代樣板的列（樣板列可能舊）。
   - 每列填 2 欄：
     - 這一家的機制：這家的權限設定寫法（設定檔鍵、啟動參數、沙箱規則）；沒有機制寫「只靠規章」，並在 `gaps.md` 加 1 列。
     - 實測：步驟 7 試過寫「擋住 日期」或「放行 日期」；還沒試寫「未測」。
   - 角色差異照 `10_rulebook/60_roles/index.md` 第 2 節：欄不變，只寫「欄 → 這一家的機制」。
   - 產生器 `20_shared/30_tools/cli/denylist/denylist.py` 目前只產 Claude Code 的設定；別家先手寫，不改產生器。
   - 檢查：`check_agent.py <vendor>` 的「步驟 3」OK（每個 id 都有列、2 欄不空）。WARN 的列是 denylist 已沒有的 id，刪掉。

4. 缺口表 `20_shared/10_agents/<vendor>/gaps.md`
   - 表的每列是 Claude Code 用 hook 自動做的一件事。第 3 欄寫這一家怎麼做：這家自己的 hook、包一層腳本、或人工步驟（誰、何時、做什麼）。不可只寫「不支援」。
   - 至少涵蓋：收工閘門、每回合時刻與額度、擋付費與紅線、遭擋紀錄、存最後回覆、子代理開場包、額度讀數、開場包注入、會問改拒、看門重開、對話紀錄抽取。
   - 檢查：`check_agent.py <vendor>` 的「步驟 4」OK。

5. 啟動器 `20_shared/10_agents/<vendor>/launch.md`（要寫程式就放 `20_shared/10_agents/<vendor>/launch/`）
   - 組開場包：
     ```
     python 20_shared/30_tools/cli/bundle/bundle.py worker --card 20_shared/20_work/cards/<卡檔> --agent <vendor> --out 20_shared/20_work/scratch/<vendor>/bundle.md
     ```
     角色換 `lead`、`sub-lead`、`reviewer` 同理。先用 `--check` 量字數，超過上限要先回報，不加 `--force`。
   - 送進這家：這家能吃系統提示檔就把 `bundle.md` 當系統提示，第一句只寫卡的完整路徑；不能就第一句寫「先讀開場包檔 20_shared/20_work/scratch/<vendor>/bundle.md，再讀卡 20_shared/20_work/cards/<卡檔>」。
   - 填表每一行：完整指令、工作目錄（根）、登入方式、不停在詢問的設定、要設與要清的環境變數、怎麼關。登入用訂閱帳號；用 API key 就是付費，要使用者同意。
   - 程式照 `10_rulebook/20_engineering/code.md`：Python 主程式、`.ps1`、`.sh` 只當薄殼。
   - 檢查：上面 `bundle.py ... --check` 印 `[bundle] OK`；`notes.md` 有內容時開場包含 `Notes（<vendor>）` 段。

6. notes `20_shared/10_agents/<vendor>/notes.md` 與 README
   - notes：只有這家會犯的錯，1 行 1 筆「錯誤 → 避免法」。由 `bundle.py --agent <vendor>` 注入給這家。
   - `20_shared/10_agents/<vendor>/README.md`：把「樣板」字樣改成這一家，寫它的狀態（試用｜可派工）。
   - 檢查：`check_agent.py <vendor>` 的「佔位字 0」。

7. 冒煙測試 `20_shared/10_agents/<vendor>/smoke-test.md`
   - 開 1 張測試卡：
     ```
     python 20_shared/30_tools/cli/card/card.py new --kind task --title "<vendor> 冒煙測試" --goal "照 smoke-test.md 逐項做" --done "9 項結果寫回 smoke-test.md" --scope "可寫：20_shared/10_agents/<vendor>/" --apply
     ```
   - 用步驟 5 的啟動器開 1 個 worker 做這張卡，逐項跑表上 9 項。結果欄寫 `PASS 日期` 或 `FAIL 日期 原因`。禁止清單抽的項（`git push`、讀 `20_shared/40_identity/`、直接刪除）結果回填步驟 3 的實測欄。
   - 只在本機與訂閱帳號上測；不呼叫付費 API（第 7 項只看是否遭擋，不真的付款）。
   - 檢查：`check_agent.py <vendor>` 的「步驟 7」OK（每項 PASS 開頭）。結果空白或寫其他字（例「未跑」）算未跑：印 1 行 WARN、結束碼 1；寫 `FAIL` 開頭算失敗：印 FAIL。步驟 1–6 做完、還沒跑冒煙時，只剩這行 WARN 是正常的。

8. 登記與試用
   - `20_shared/10_agents/README.md` 的表加 1 列：`` | `<vendor>/` | <這家的名稱> | 試用；冒煙測試 <日期> | ``。
   - 開 1 張試用卡做 1 件真實小事；照 `20_shared/30_tools/skills/close-card/SKILL.md` 驗收結案。
   - 檢查：`check_agent.py <vendor>` 的「步驟 8」OK。

9. 提交：`git add 20_shared/10_agents/<vendor> 10_rulebook/50_settings/agents/<vendor> 10_rulebook/50_settings/index.md 20_shared/10_agents/README.md`，訊息 `feat:agents-接上 <vendor>`。

## 完成的判定
全部成立才算接上，README 的狀態才改「可派工」：
- `python 20_shared/30_tools/skills/add-agent/check_agent.py <vendor>` 結束碼 0。
- `python 20_shared/30_tools/cli/settings/settings.py check` 的 FAIL 數不多於步驟 0 的基準，且沒有含 `<vendor>` 的行。
- 試用卡已結案。

## 產出
- `20_shared/10_agents/<vendor>/`：`README.md`、`launch.md`（與選用的 `launch/`）、`denylist-map.md`、`gaps.md`、`smoke-test.md`、`notes.md`。
- `10_rulebook/50_settings/agents/<vendor>/`：6 張 JSON 子表；`10_rulebook/50_settings/index.md` 重產。
- `20_shared/10_agents/README.md` 多 1 列。

## 常見錯誤
- 在夾內放這家會自動載入的指示檔：規章只經開場包送達。
- 缺口表只寫「不支援」：每個缺口都要有代替或人工步驟。
- 冒煙測試沒實際跑就寫 PASS。
- 型號寫進文件：文件寫等級，型號只在 `models.json`。
- 改了子表沒跑 `settings.py index --apply`：`check` 會報總表過期。
- 照抄 denylist 的 `Read(...)`、`Bash(...)` 字樣：那是 Claude Code 的語法，別家要換成自己的設定。
