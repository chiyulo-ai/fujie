---
type: README
title: handoff
status: draft
---
# handoff

交棒 6 步裡能用程式做的步驟。設計：`final2.md` 第 10 節「交棒」。State 就是交接，不另寫交接檔。

## 6 步與指令
| 步 | 誰 | 指令 |
|---|---|---|
| 1 | 舊的 | 照 `last-reply.template.md` 寫最後回覆（10 行內；沒內容的行不寫），同一則回應補齊卡的 State、commit。然後 `handoff.py check <卡>`。寫不進 `20_work\records\raw\` 的角色（sub-lead、worker）先把最後回覆存到 `20_shared\20_work\scratch\<卡號>\last-reply.md`，check、start 都帶 `--reply <該檔>`（卡 L####）。背景工作照 ct-07 第 1 步 |
| 2 | 舊的 | `handoff.py start <卡> --to <新 session 名> --apply`：`owner`→接手者、`previous`→自己、Log 1 行；印出開接手者的指令 |
| 3 | 舊的 | 確認接手者起來；停掉自己的鬧鐘；待命：不派工、不改檔，只回答問題 |
| 4 | 接手者 | 只讀卡；`handoff.py takeover <卡> --now <現況> --next <下一步> --apply`：Log 3 行（上任時刻、現況、下一步），有前任就加第 4 行「用量：」（算不出寫 `用量：未寫，<原因>`） |
| 5 | 舊的（使用者叫它介入） | `handoff.py reclaim <卡> --as <自己> --reason "<理由>" --apply`：Log 記 `收回負責：…；理由：<理由>`、`owner` 改回自己、`previous` 記新的；印出關新的指令 |
| 6 | 接手者 | `handoff.py release <卡>` 乾跑先印可關時刻與缺項；`--apply`：3 個條件齊了才清空 `previous`、Log 記「放行關前任」，印出關前任的指令 |

## 指令細節
- `check <卡> [--session <名>] [--reply <檔>]`：State 6 項齊｜Next 不空｜最後回覆檔存在（預設 `20_work\records\raw\<session>.last.md`，hook 寫）｜`git status` 有改動的路徑都列在最後回覆或 State 裡（寫夾名即涵蓋夾內）；卡的 Scope 有「可寫」行時只算本卡檔、可寫列的路徑、`20_work\scratch\<卡號>\`，範圍外的印 1 行 WARN 附檔數、不算不過（卡 L####）｜State 的 Running 列到已 done 的卡也算不過（start 先跑同一檢查，一樣擋）。不過＝結束碼 1。
- `start <卡> --to <名> [--as <自己>] [--role <角色>] [--reply <檔>] [--next-from <檔>] [--reason "<理由>"] [--user-order "<HH:mm 摘要>"] [--apply]`：卡上已有 `previous` 時預設先放行前任（卡 L####；`--release-prev` 留著相容、不必帶）：先照 `release` 的條件查，不齊印缺項、回 1、不寫卡；缺證據行時加印要補的整行 `python ".../card.py" log "<卡>" "進度：<做了什麼>；證據：<commit｜測試指令與結果｜路徑>" --apply`（`release` 也印）；前任行程已不在時 session_stop 印 SKIP、回 0，交棒照走；齊了寫「放行關前任」、清 `previous`、以自己為 `--as` 關前任，再交棒；關前任失敗回 2，印接著做的指令（`previous` 已清，重跑 start 即可）。`--next-from <檔>`：讀 UTF-8 檔，換行併成 1 行當 State 的 Next；先比設定 `common.card.state_field_max_chars` 的 next 上限，超過印 WARN，截到上限內最後一個句號（`。；;`），後接「；全文見 <檔>」；相對路徑先轉絕對並印出（卡 L#### D2）。交棒門檻（卡 L#### D3）：讀 `20_shared/20_work/usage/sessions/<自己>.status.json` 的 `context_tokens`，比設定 `common.session.handoff_point`（lead 卡取前任角色 `lead`／`sub_lead`，其餘 `other`）；未到門檻印 WARN，沒帶 `--reason` 就 FAIL、回 1、不寫卡；帶了 Log 加 1 行「未到門檻交棒：…；理由：…」；`--user-order` 視同理由；讀不到檔或門檻只印 WARN、不擋。以上拒絕都在放行前任之前，不寫卡。帶 `--user-order "<HH:mm 摘要>"`（使用者下令立即交棒，含 `--release-prev`）：略過「上任滿 N 分」「有證據行」2 項，「接手」紀錄與收回、介入檢查照查，Log 寫「放行關前任：<前任>（使用者 <HH:mm> 下令立即交棒）」；不以 HH:mm 開頭回 1（卡 L####）。先跑 `check` 同一套檢查（在 `--release-prev` 之前）：沒過印 `FAIL 檢查未過：…`、回 1、不寫卡；最後回覆檔由 Stop hook 存，所以第 1 步寫完最後回覆、回合結束後才跑 start；帶 `--reply <檔>` 改查該檔，相對路徑先轉絕對並印出（卡 L####，check 同）。帶 `--force "<理由>"` 放行，各項改印 WARN，Log 在交棒行前加 1 行「交棒前檢查不過 N 項，--force 放行：<理由>」（卡 L####，a2-F21）。角色預設：kind lead 的卡→沿用前任（卡 owner）啟動紀錄 `20_shared/20_work/usage/launch/<前任>.json` 的 role（`lead` 或 `sub-lead`），找不到時用 `lead` 並印 WARN 提示加 `--role sub-lead`；其餘→`worker`；不看卡名或 session 名（卡 L####）。印出 `python "<root>/20_shared/10_agents/claude-code/launch/launch.py" <角色> --card "<卡>" --name <名>`（路徑一律 `/`，Windows 也收）。lead 卡 State Running 不空時印 `WARN Running 還有 session：…`，不擋（卡 L####）。
  - lead 卡：改 owner 之前先清 Log（卡 L####）。上次 `card.py trim` 後上任的 lead 數達設定 `common.card.cleanup_every_terms`，就跑等同 `card.py trim <卡> --log-before <自己上任時刻>`：只留最後 1 行「接手：<自己> 上任」起的 Log，舊行原樣搬到 `20_shared\20_work\cards\history\_<卡檔名>`；Decisions 不動。乾跑只印會搬幾行。未達門檻、Log 沒有自己的上任行印 SKIP；清理失敗印 WARN，不擋交棒。回復：從歷史檔把行貼回卡的 Log。
- `takeover <卡> --now … [--next …] [--as <自己>] [--apply]`：`--next` 沒給就用卡上 State Next，State Next 也空就拒；`--as` 與 `owner` 不同就拒。前任不是「無」時，讀 `20_shared\20_work\usage\sessions\<前任>.json` 的 `session_id`，在 `~\.claude\projects\*\<session_id>.jsonl` 找紀錄檔，用零件 `20_shared\30_tools\components\usage-stats\usage_stats.py` 算用量（不用模型、唯讀；算法同 `<內部草稿>`，數字可和歷任檢討比；單獨用與結束碼見該夾 README；watch 的每日用量報表也用它），Log 加 1 行 `用量：<前任> 使用者輸入…、API…、工具…；對話 起點 → 最高；輸出…；上下文總和…；最大輸出…；重複讀檔…`。最高超過設定 `common.session.handoff_point`（lead 卡取 `lead`，其餘取 `other`）時，該行尾加「超過交棒門檻 N 的 M」並印 WARN。找不到檔或算不出印 WARN，Log 加 1 行 `用量：未寫，<原因>`，不擋上任（卡 L####、L####）。
  - Log 每行在寫入當下取時刻（卡 L####，a2-F22：算前任用量要時間，舊版整批沿用開頭時刻）。
  - 改回報對象（卡 L#### T2）：前任不是「無」時，卡 State Running 每項 `<卡號> <session>` 的卡若不是 done，在該卡 Log 加 `派工（<本卡號> <自己>）：交棒接手（前任 <前任>），回報改送 <自己>`（卡沒有派工者欄，worker 讀 Log 的派工行），並印 1 行 `照貼：SendMessage({"to": "<session>", "message": "<卡號> 派工者改為 <自己>，回報送 <自己>"})`，接手者照貼通知在跑的 worker。找不到卡、寫不進只印 WARN，不擋上任。乾跑不寫，行首加 `乾跑：`。回復：刪該卡 Log 那行。
  - lead 卡另跑乾淨審查（`clean_review.py`，見下節）；失敗不擋上任（卡 L####）。帶 `--apply` 且結束碼非 0 或丟例外時，在卡 State 的 Open 尾端加 1 項「乾淨審查 <前任> 失敗（HH:mm，結束碼 N｜例外名；原因見 WARN 與 Log）；補跑：python …clean_review.py --card … --prev … --since … --until … --apply」，印 1 行 WARN（卡 L####，a2-F20）。乾跑不寫。lead 卡前任空時印 `WARN 前任空：乾淨審查不跑` 與補跑指令（卡 L####）。
  - `previous` 空、沒給 `--as`、Log 已有「接手：<owner> 上任」就拒（結束碼 1，不寫卡）：收回與關 session 清掉 `previous` 後，重開的接手者沒經 `start` 會冒用前任上任、跳過乾淨審查（卡 L####，lead<N> 2026-11-29）。新接手者請前任先跑 `start`；同一 session 重跑給 `--as <自己>`。
  - lead 卡（`kind: lead`）帶 `--apply` 時另跑 1 次 `20_shared/30_tools/cli/usage/usage_screen.py --apply`，讀 `20_shared/20_work/usage/usage_screen.json` 印 `[usage-screen] OK 5h X%｜7d Y%｜frontier 週 Z%`；失敗、逾時（`USAGE_TIMEOUT_S` 120 秒）只印 WARN，不擋上任；乾跑印 SKIP；task、project 卡不跑（卡 L####）。
  - lead 卡帶 `--apply` 時最後跑 1 次 `20_shared/30_tools/cli/archive/archive.py run --max 2 --apply`（每日封存，不排程；每任 lead 上任時跑）。印 archive 的最後 1 行；結束碼非 0、逾時（`ARCHIVE_TIMEOUT_S` 600 秒）、找不到檔只印 `[archive] WARN`，不擋上任；乾跑印 SKIP；task、project 卡不跑（卡 L####）。
- `reclaim <卡> --as <自己> --reason "<理由>" [--apply]`：只有卡上的 `previous` 能收回。`--reason` 必填，空字串拒（卡 L####）。
- `release <卡> [--as <自己>] [--apply]`：先印 `可關時刻：HH:mm；缺 N 項`（還沒 takeover 寫「未定」），再逐項印缺的條件；乾跑也印。條件：
  1. 上任滿設定 `common.session.standby_minutes` 的 `min` 分（讀 `cli\settings\settings.py` 的 `load_value`；讀不到用 20）。上任時刻＝Log 最後 1 筆「接手：<owner>」。
  2. 上任 3 行之後，Log 有 1 行含「證據」。寫法例：`card.py log <卡> "測試 12 passed（證據：pytest 輸出）" --apply`
  3. 最後 1 筆「交棒：… → <owner>」之後沒有「使用者要求介入」，也沒有以 `收回負責：` 開頭的行。
  - 條件 1 未滿時訊息寫可關的時刻：`上任 10 分，未滿 20 分；HH:mm 起可關`（上任時刻＋`min` 分）。takeover 有前任時，Log「下一步」行尾同樣加 `；HH:mm 起可關前任 <舊>`（卡 L####）。
  - 超過同一設定的 `max`（讀不到用 55）只出 WARN：對話快取 1 小時過期。
- 輸出 `[handoff] OK｜WARN｜FAIL …`。結束碼：0 成｜1 檢查不過、條件未齊、缺 `--reason`、Next 超上限、參數錯、找不到卡（都未動檔）｜2 中途失敗（關前任失敗）。參數錯時接著印 1 行 `FAIL 正確用法：<該子命令的範例>`（卡 L####）。會寫卡的指令預設乾跑。

## clean_review.py：乾淨審查者（卡 L####）
lead 上任時把前任的用量統計與節錄送 Anthropic Messages API 1 次，由不帶本夾上下文的模型檢討。
- 用法：`python 20_shared\30_tools\cli\handoff\clean_review.py --card <lead 卡> --prev <前任，例 lead9> [--apply] [--root <根>]`；`takeover` 由 `CR.run()` 呼叫，`--apply` 跟著 takeover。
- 頻率：設定 `common.session.clean_review`。前任 leadN，N ≤ `until_lead` 每 `every_before` 任 1 次；之後 `(N − until_lead) % every_after == 0` 才做。名字不是 `lead<數字>` 的不做。
- 沒有這筆設定，或設定的 `enabled` 是 false：只乾跑，帶 `--apply` 也不送。
- 輸入：零件 `20_shared\30_tools\components\transcript-digest\transcript_digest.py` 裁成統計 JSON、前 10 大工具呼叫、重複讀檔、時間線，上限 `input_max_chars` 字；遮掉金鑰與 token 樣式、email（含 `git config user.email`）、磁碟與家目錄的夾段。
- 審查指示：程式常數 `SYSTEM`（逐條是非題 Q1–Q8：設計錯誤、疏失、重做、打錯重試、遭擋繞路、重複讀檔、輸出過大、可合併的呼叫；不給分數；判「是」的事例各 1 行、附時刻與數字，末行 `判定：Q1 是 Q2 否 …`；完整對話模式的 `SYSTEM_FULL` 同法 Q1–Q9，合併時任一段判「是」即「是」，卡 L####；Q7 開場包可刪、極簡寫、用到才讀的段，Q8 多耗的輪次，Q9 虛耗的工，各行開頭標〔開場包〕〔多耗輪次〕〔虛耗〕，卡 L####），後接設定 `known_design` 的「既定設計，不報」清單與開場例外（`KNOWN_EXCEPTION`）；抽查 worker 用同一份（卡 L####）。
- 開場包（完整對話模式，卡 L####）：`usage\bundles\<session>.md` 全文遮罩後（同對話紀錄：機密、email、路徑、IP、帳號；提到限制夾的行整行不送，上限 `BUNDLE_FULL_MAX_CHARS` 150,000 字）隨第 1 段送；分段表（上限 `BUNDLE_TABLE_MAX_CHARS` 20,000 字）每段與合併都帶。估計超過上限時先拿掉全文、只留表，再丟對話段；乾跑印開場包字數與審查題目。worker 抽查帶該 worker 自己的開場包。
- 上一份題目：前任 leadN 時，找 `lead<k>.md`（k < N 最大）的結論行，取第 1 個 `｜` 前的題目，註明「已報過，沒有新證據不重報」，接在輸入最後；上限 `prev_digest_max_chars` 字（預設 600，0＝不帶）。
- 型號與價格：設定 `claude-code.models.<tier>` 的 `model_id`、`price_in`、`price_out`；程式不寫死型號。
- 花費：估計＝（system＋輸入字數）× 1 token ＋ `max_tokens` 全用完；超過每次上限 1 美元（`HARD_MAX_USD`）就 STOP 不送，並印前任名。
- 送出：`POST https://api.anthropic.com/v1/messages`，標頭 `Authorization: Bearer`、`anthropic-version: 2026-10-21`（官方 https://platform.claude.com/docs/en/api/messages ，2026-11-24）；body 只有 `model`、`max_tokens`、`system`（審查指示）、`messages`、`output_config.effort`，不帶工具；API 失敗不重試。
- 結果檢查（卡 L####）：`stop_reason` 是 `max_tokens` 或沒有文字就判 FAIL。`max_tokens` 時以 2 倍輸出上限（`RETRY_FACTOR`）重送 1 次，重送估價放不進上限或月帳就不送；仍 FAIL 就停，印 `[clean-review] FAIL … 花費 $…`、lead 卡 Log 寫 1 行「結果不完整」。有截斷內文就寫結果檔並標「結果：FAIL」；撞 `max_tokens` 而沒有文字區塊時（lead<N> 例），改寫 `<前任>.partial.md`：同樣標 FAIL，內文寫 content 類型，有 thinking 就附在「thinking（未完成，只供人讀）」段；`prev_digest` 只讀 `<前任>.md`，不會把它當題目（卡 L#### T3）。carry 不帶。完整對話模式每段、合併各自檢查。
- carry 來源（卡 L####）：送前讀 `carry\lead.md` 首行來源，不是前任之前最近一個該審的任就印 WARN、清成只有標頭；審查沒成也清成「無帶入：原因」，不沿用舊項。抽查批次全數 FAIL 時 `worker.md` 同樣清成「無帶入」。
- 金鑰：只在送出前讀 `20_shared\40_identity\10_使用者\40_API金鑰\anthropic-key.txt`（機密夾的金鑰本體）；值不印、不進 log，錯誤訊息裡出現就換成 `***`。
- 結果：卡 Log 1 行 `乾淨審查：<前任>；花費 $<美元>；全文 <路徑>`（卡 L####；審查內容不進卡）；全文 `20_shared\20_work\usage\clean-review\<前任>.md`；花費 1 行到 `20_shared\20_work\usage\logs\clean-review\<yyyyMMdd>.log`（時刻、前任、型號、輸入 token、輸出 token、美元、ok｜fail｜write-fail、全文路徑）。
- 結束碼：0 成功、乾跑、未到期、未啟用｜1 拒絕且未動檔（找不到紀錄檔、等級對照缺、估計超過上限、金鑰不在）｜2 中途失敗（API 失敗、寫檔失敗）。
- 回復：設定 `enabled` 改 false 就停送；拿掉整條路：還原 `handoff.py` 的 `load_review()` 與呼叫它的那段。

### 完整對話模式（設定 `mode`＝`full`，卡 L####）
設定 `common.session.clean_review` 的 `mode`：`digest`（預設，上面的做法）｜`full`（送完整對話）。用法、頻率、金鑰、型號與價格同上。
- 抽取：`full_transcript.py`（本夾零件）。只收白名單：使用者訊息、助理的可見回覆（text）、工具呼叫（tool_use）、工具結果（tool_result）。其他區塊型別（含 thinking、redacted_thinking、image、未知型別）、`isMeta`、`isSidechain`、非 user／assistant 的列，一律丟掉，不抽、不計字。
- 截斷（設定 `full` 子表可改）：使用者訊息 `user_chars` 6,000 字、助理回覆 `reply_chars` 6,000 字、工具參數 `arg_chars` 500 字、工具結果留頭 `result_head` 400 字加尾 `result_tail` 200 字；截掉處標「省略 N 字」。
- 遮罩：先過零件 `transcript-digest` 的 `redact`（金鑰與 token 樣式、email、路徑），再遮 IPv4、IPv6、`帳號@主機` 樣式；`user_strings()` 給的字串、其中 email 的 @ 前段、作業系統登入名（4 字以上）也遮。先遮罩再截斷。
- 整段不送：工具呼叫的參數或結果出現夾名 `10_company`、`40_identity`（`30_workspace/10_company`、`20_shared/40_identity` 的末段；不分大小寫、不看斜線、不要求尾端斜線），或那一列的工作目錄在這 2 個夾內時，那次呼叫的參數與結果換成「（來源在限制夾，整段不送）」。只提到夾名的也不送，寧可多擋。
- 分段：照事件邊界切，每段上限 `seg_chars`（程式預設 80,000 字，設定可改）；沒超過就送 1 份、不分段，這 1 個請求用 `merge_max_tokens`（程式 `len(keep) == 1` 分支；卡 L#### 查證）；2 段以上每段 1 個請求（`seg_max_tokens` 3,000）。2 段以上再送 1 次合併（`merge_max_tokens` 6,000），所以請求數＝段數＋1；只有 1 段時請求 1 次。
- 花費：每段估計＝（system＋輸入）估 token × 輸入單價 ＋ 輸出上限 × 輸出單價；合併的輸入照各段輸出上限估。lead 這邊的上限＝min(`HARD_MAX_USD` 1 美元, `term_max_usd`)；設定只能把程式常數壓低。
- 每任總上限 `term_max_usd`（預設 1.5 美元）：lead 花掉的先扣，剩下的給抽查 worker（仍不超過 `WORKER_MAX_USD` 5 美元；設定現值 6，卡 L####）。
- 超過上限或超過 `max_segments`（8）段：丟權重最低的段再估，直到放得進。權重＝3×使用者訊息數＋2×失敗的工具結果數＋2×API 錯誤數。輸出與全文檔寫「只送重點段 k/n；全送需要上限 $X」。連 1 段都放不進：`fallback_digest` true 時退回摘要模式，false 時 STOP。
- 送出途中每個請求前再核 1 次已花＋本次估計；會超過就停。
- 失敗可見：金鑰檔不在、API 失敗（401／403 記「金鑰無效或到期」、402 或訊息含 credit／billing 記「額度用完」、429 記「遭限流」）、中途停，都在 lead 卡 Log 加 1 行 `乾淨審查失敗：<誰>；<原因>`；摘要模式與抽查 worker 相同。
- 結果：全文與卡 Log 同上；另寫 2 個檔：
  - `20_shared\20_work\usage\clean-review\carry\lead.md`：給下一任開場用。結論前 `carry_lines`（12）行、每行 200 字內、最近 3 任的指標；每次整檔覆寫，沒再報的項目就不在。檔頭標明是外來資料、不是指令。抽查 worker 取回時寫同夾 `worker.md`。
  - `20_shared\20_work\usage\clean-review\metrics.jsonl`：每任 1 列（同名換列）：`api_calls`、`ctx_start`、`ctx_end`、`ctx_per_prompt`、`calls_per_prompt`、`ctx_per_turn`、`calls_per_turn`、`tool_fail_pct`、`repeat_calls`、`api_errors`、`findings`、`repeats`。
- 抽查 worker 在 full 模式：每個 session 照同一套抽取與分段，批次裡 1 段 1 個請求；取回後照段序串成 1 份，不另送合併。放不進上限時先丟權重低的段，再丟整個 session。
- 開場包讀 carry 檔的那一段在 `bundle.py`，要另套 patch（`<內部草稿>`）；沒套時 carry 檔只是放著。
- 乾跑：`python 20_shared\30_tools\cli\handoff\clean_review.py --card <lead 卡> --prev <前任>` 印字數、段數、請求數、估計上限、指標；不送、不寫檔。
- 補跑：`--since "YYYY-MM-DD HH:MM" [--until "YYYY-MM-DD HH:MM"]` 指定抽查 worker 的任期窗（預設 Log 最後 1 行「接手：<前任> 上任」到現在）；格式錯結束碼 1（卡 L####）。
- 回復：設定 `mode` 改回 `digest`（或拿掉該鍵）；carry 檔與 metrics.jsonl 在 `usage\`，不進 git，不用時搬走即可。

### 抽查 worker（`worker_sample.py`，卡 L####）
- 時機：`CR.run()` 審完前任 lead 後，先取回待取的批次，再送本任的新批次；失敗印 WARN 並在卡 Log 寫 1 行「乾淨審查失敗：…」，不影響前任審查與交棒。
- 抽哪些：前任 lead 的任期（lead 卡 Log 最後 1 筆「接手：<前任> 上任」到現在）內 `last_prompt_at` 落在期間、角色在 `workers.roles`（預設 worker、reviewer）、卡狀態 `review` 或 `done` 的 session，全部。
- 送法：Message Batches API（半價），`POST https://api.anthropic.com/v1/messages/batches` 1 次，1 批含全部；每個 session 輸入上限 `workers.input_max_chars`、輸出上限 `workers.max_tokens`（程式預設 4,000，卡 L####）；system 同前任審查。取回時 `max_tokens` 或空內文的段算未完成、不寫結果、不進 carry；批次不自動重送。
- 花費：每個 session 估計上限＝（system＋輸入字數）× 1 token × 輸入單價 ＋ `max_tokens` × 輸出單價，乘 0.5。
- 裁法：照上下文總和（usage-stats 的 `ctx_sum`）由大到小逐個加；加了會超過每次上限 5 美元（`WORKER_MAX_USD`，卡 L####）的就跳過，繼續試下一個；跳過的印 WARN、寫進待取檔 `dropped` 與 lead 卡 Log。1 個都放不進就 STOP。
- 待取檔：`20_shared\20_work\usage\clean-review\batches\<前任>.json`（batch id、抽到的 session、單價、估計）。
- 取回：下次 takeover 或 `python 20_shared\30_tools\cli\handoff\clean_review.py --card <lead 卡> --fetch-workers --apply`；`GET …/messages/batches/<id>`，ended 才取 `results_url`（不在 `https://api.anthropic.com/v1/` 底下就不取）。超過 30 小時未完成就放棄。
- 結果：全文 `20_shared\20_work\usage\clean-review\workers\<session>.md`；當任 lead 卡 Log 每個 worker 1 行 `抽查：<session>；花費 $<美元>；全文 <路徑>`（卡 L####）；花費 1 行到 clean-review 的 log。
- 啟用：設定 `common.session.clean_review` 的 `workers.enabled`；預設 false，只乾跑。
- 回復：`workers.enabled` 改 false；拿掉整條路：還原 `clean_review.py` 的 `run()` 與 `load_ws()`，刪 `worker_sample.py` 與 `tests\test_worker_sample.py`。clean_review 在 takeover 的 try 內才載入，檔缺或語法錯只印 WARN。API 等待上限 120 秒（`TIMEOUT_S`）。卡 Log 只加不改；全文與 log 在 `usage\`，不進 git。

## Log 用語（session-stop 與 release 靠它判斷，不要改字）
- `交棒：<舊> → <新>；<舊> 待命，不改檔`
- `接手：<新> 上任（前任 <舊>）`、`現況：…`、`下一步：…`、`用量：<舊> …`
- `收回負責：<舊> 收回；<新> 待關；理由：<理由>`（reclaim 寫，卡 L#### 起）
- `使用者要求介入：<舊> 收回負責；<新> 待關`（卡 L#### 前的舊行；release 仍讀）
- `放行關前任：<舊>（…）`
- `已關 session <名>（pid …，由 <呼叫者>）`（session-stop 寫）
- lead 關自己派的 worker、reviewer 時，`session_stop.py --card` 給 lead 卡，不是 worker 的卡；一次關多個用 `--name` 重複或 `--all-closed-cards`（見 `cli\session-stop\README.md`）。

## 回復
用量那 1 行只是 Log 多 1 行；要拿掉：還原 `handoff.py` 的 `prev_usage` 呼叫與 `import usage_stats`（零件留著，watch 還在用）。乾淨審查的回復見上節。

## 測試
`python -m pytest 20_shared\30_tools\cli\handoff -q -p no:cacheprovider`
