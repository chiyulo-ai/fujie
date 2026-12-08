---
type: README
title: card
status: draft
---
# card

建卡、查卡、改卡。卡的格式照施工約定第 7 節。Python 3 標準庫；Windows、Linux 都能跑。

## 指令
| 指令 | 做什麼 |
|---|---|
| `card.py new --kind lead\|project\|task --title <字> [--project <專案夾>] [--short <短名>] [--rules a,b] [--tier strong/medium] [--drive auto\|wait] [--from <檔>] [--goal …] [--done …] [--no-dod] [--scope …] [--now …] [--next …] [--waiting …] [--open …] [--running …] [--notes …] [--apply]` | 取號建卡。task、lead 寫到 `20_work/cards/<id>_<短名>.md`；短名只收英文 kebab-case `^[a-z0-9]+(-[a-z0-9]+)*$`（nm-02、nm-10；舊名 `--name` 仍可用）：title 含非 ASCII 字時必給 `--short`，沒給印 FAIL、回 1、不建卡、不取號；ASCII title 沒給時轉小寫、非英數換 `-` 算出；`--short` 不合樣式同樣回 1；project 寫到 `<專案夾>\card.md`。可一次寫入 Goal、Done when、Scope、State：`--from` 讀 Markdown 檔的 `## Goal`、`## Done when`、`## Scope`、`## State` 段（其他段拒收）；同名參數蓋過檔內內容。卡樣板 `20_work/cards/_template.md` 的 Done when 行是共通預設，接在 `--done` 後（`dispatch` 同）；`--no-dod` 不附。建好後跑 lint，不合格回 1 |
| `card.py lint [卡號或路徑…]` | 查格式（卡號同 show）；沒給就查全部卡（含 `30_workspace` 底下各專案的 `card.md`） |
| `card.py show <id>` | 印檔頭與 State |
| `card.py show <id> --brief` | 只印 Now、Result 首行與「證據：」「沒做或做不到：」「待使用者定：」行；`cards/reviews/<id>.md` 存在時加印含「審查：」的行與編號問題行 |
| `card.py list [--status doing] [--owner x] [--kind task] [--ready] [--json]` | 列卡：`id｜kind｜status｜owner｜title｜路徑`。`--ready` 只列 todo 且檔頭 `depends: [<id>, …]` 的卡都 done 的卡（卡號找不到算未好）；`--json` 印陣列，欄 `id kind status owner title depends path` |
| `card.py show <id> --json` | 印 JSON：`path`、`head`、`state`、`sections` |
| `card.py search <字> [--max-lines 3] [--json]` | 全文找卡（檔頭、State、Decisions、Log、Result；不分大小寫）：每張印 `id｜status｜title｜路徑` 與前 N 個命中行 `行號: 內容`（截 120 字）；`--json` 含全部命中行 |
| `card.py stats [--since YYYY-MM-DD]` | 退回率（唯讀，AA10）：任務卡（不含 lead 卡）有 `cards/reviews/<id>.md`，或 Log（含 `cards/history/_<卡檔名>`）有「審完」「收件」「退回」行的算審過；Log 有退回動作行的算退回過：行首（可前接 1 個詞加空白，如 `lead 退回：`）是 `退回：`、`退回（…）`、`退回 L0xxx` 或 `rejected`；「收件：退回後補齊」「退回項補完」「不退回」「退回未附審查（」不算。每張退回過的印 `<id>｜退回 N 次`，末行 `審過 N 張，退回過 M 張（退回率 x%），退回 K 次`。lead 卡 Log 裡「退回 L0xxx」不另算。再印例外次數（不論審過與否，不含 lead 卡）：Log 行首是 `強制轉換 <舊>→<新>（<指令>）` 的依轉換別各 1 行 `強制轉換 <舊>→<新>（<指令>）｜N 次`，`不審收件｜N 次`、`退回未附審查｜N 次`，末行 `例外：強制轉換 N 次，不審收件 N 次，退回未附審查 N 次` |
| `card.py set <id> [--status x] [--owner y] [--previous z] [--drive auto] [--force "<理由>"] [--reason "<理由>"] [--skip-verify "<理由>"] [--apply]` | 改檔頭；status 照下一列轉換表；給空字串＝清空。改成 review 且 `--apply` 時，寫完再跑 `check.py --only card-schema,report-format,evidence,handoff <該卡>`，印 `交件前 check（…；不擋）：<末行>`；check.py 不在印 SKIP，失敗或逾時（120 秒）印 WARN，不改結束碼。check 之前，卡檔頭有選填的驗法 `verify: <1 行指令>` 就在根目錄跑 1 次（指令只取卡檔，以 shlex 拆成 argv、不經 shell；含 shell 符號 | & ; < > 反引號 $ 或換行的不跑、印 WARN；逾 60 秒中止）：結束碼 0 印 OK；非 0 印 WARN 與輸出末 5 行（`驗法輸出｜…`），不擋、不改結束碼；`do --status review` 同。到 done（`accept`；lead、project 卡的 `set`、`do --status done`；乾跑也跑）時同一驗法改成擋：非 0 印 `FAIL 驗法結束碼 N，不可到 done：<指令>` 與輸出末 20 行，含 shell 符號、拆不開、逾時、沒跑成也印 FAIL；都回 1、status 不改。`--apply` 時把失敗寫回卡：Open 末尾加 `〔verify 失敗 #n（HH:mm，原因）：末 20 行以｜相接〕`（換掉舊的那段，超過 Open 上限先丟最舊行），Log 記 `verify 失敗 #n：…`；n 從 Log 計數，同卡第 3 次起印 WARN 提示 `card.py set <id> --status blocked --apply`（不自動改）。乾跑只印會寫什麼、不動檔。`--skip-verify "<理由>"` 不跑驗法、照做，卡 Log 記 `略過驗法（<指令>）：<理由>`；理由空白回 1；卡沒有 verify 時印 WARN、不記 |
| 狀態轉換 | 轉換照 `10_rulebook/10_collaboration/workflow.md` wf-02 表；`tests/test_state.py` 的 `test_code_matches_wf02_table` 把程式綁到該表（表有 Via 欄前標 xfail）。不合印 `FAIL <舊> → <新> 不在 wf-02 轉換表：<該用的指令>`、回 1、不動檔。`--force "<理由>"` 只給表外轉換：照做並在卡 Log 寫 `強制轉換 <舊>→<新>（<指令>）：<理由>`；給空白回 2。`cancel`：todo、doing、review、blocked 都可經 `set`、`do` 轉入，必帶 `--reason "<理由>"`（缺或空白回 1、不動檔；`--reason` 配別的 status 也回 1）；task 卡只給派工者：`AI_ROLE` 是 worker、reviewer、baseline，或 `AI_SESSION` 是該卡 owner，印 `FAIL --status cancel 只給派工者…`、回 1（同自收檢查，只防誤用，env 空放行），Log 記 `取消 <舊>→cancel：<理由>`；cancel 跟 done 一樣是收尾狀態，離開要 `--force`。task 卡 `set`、`do` 一律不可到 done（帶 `--force`、舊 status 不在值域也一樣）：印 `FAIL done 只經 card.py accept…`、回 1；done 只經 `accept`。不審收件用 `accept --no-review "<理由>"`，不用 `--force`。擋自收：`accept`、`reject` 的呼叫者 `AI_SESSION` 等於卡 owner，或 `AI_ROLE` 是 worker、reviewer、baseline，印 `FAIL <指令> 不可自收（…）：請派工者執行 <完整指令>`、回 1。只防誤用：env 是自報；lead 開的子代理繼承 lead 的 `AI_ROLE`、`AI_SESSION`，擋不到；env 空（使用者手開終端、測試、check）放行；卡沒有派工者欄，sub-lead 收別人派的卡不擋，靠事後 check。kind 是 lead、project 的卡都不查。程式在 `card.py` 的 `SET_MOVES`、`FLOW_MOVES`、`move_problem`、`done_problem`、`self_close_problem` |
| `card.py log <id> "<一行>" [--apply]` | Log 加 1 行，自動加 `YYYY-MM-DD HH:mm` |
| `card.py state <id> [--now …] [--next …] [--waiting …] [--open …] [--running …] [--notes …] [--apply]` | 原地改寫指定的 State 項 |
| `card.py state <id> --field <Now\|Next\|Waiting\|Open\|Running\|Notes> (--text <字> \| --from <檔>) [--apply]` | 只換 1 欄；其餘欄與其他段逐位元不動，原換行（LF 或 CRLF）保留。`--from` 讀 UTF-8 檔，不經 shell，`\`、`$`、反引號照原樣；多行併成 1 行。欄名不存在印 FAIL、回 1、不動檔 |
| `card.py trim <id> [--log-before "YYYY-MM-DD HH:mm"] [--decisions-before "…"] [--keep <regex>]… [--keep-from <檔>] [--history <檔>] [--apply]` | 早於時刻的 Decisions、Log 行原樣搬到歷史檔（預設 `20_shared/20_work/cards/history/_<卡檔名>`，沒有就建，有就接在各段尾），卡的 Log 加 1 行 `清理（card.py trim）：…` 指過去。續行跟著上一行走。一律留：符合 `--keep`／`--keep-from`（每行 1 個 regex）的行；Decisions 內未到期的 `使用者授權：…（至 <時刻>｜至卡 <id> 結案）`（沒寫到期＝24 小時；看不懂的到期寫法照留）與 `使用者同意：註冊排程 …`，以及 `10_rulebook/denylist.json` 的 `project_exceptions` consent 引用本卡的句（denylist 讀不到就拒、不動檔）。同一判斷 `grant_live(root, line, at, strict=False)` 也給授權閘用，那邊傳 `strict=True`：只認 `YYYY-MM-DD HH:mm`、`至卡 <id> 結案`、沒寫到期，其餘寫法與讀不到的卡一律當過期。印每段原、留、搬的行數與規則保留的行。回復：`git checkout` 卡與歷史檔 |
| `card.py do <id> [--now …] [--next …] [--waiting …] [--open …] [--running …] [--notes …] [--status x] [--force "<理由>"] [--reason "<理由>"] [--owner y] [--log "<一行>"] [--decision "<一行>"]… [--result "<多行>" \| --result-from <檔>] [--add <檔>]… [--add-card <別張卡>]… [--commit "<類型>:<範圍>-<改了什麼>"] [--body <段>]… [--by <reviewer>] [--apply]` | 1 次呼叫做完改卡與提交（程式在 `card_do.py`）。順序：先查、再寫、再提交。先查不動檔，有問題印 FAIL、回 1：提交訊息首行（樣式讀 `20_shared/30_tools/cli/check/config.json` 的 `commit_msg_pattern`）、`--add` 路徑存在且在根目錄內、`--add` 給目錄時展開為該目錄內 git 有改動的檔（含未追蹤、不含 .gitignore 排除與已刪除的檔），印 `--add 目錄 <目錄> 展開為 N 個改動檔：<清單>`；沒有改動檔印 `FAIL --add 目錄內沒有 git 改動的檔：<目錄>`（取代 L#### 的拒收）、`--add` 的檔有變更（和 HEAD 相同的檔 git 會默默略過；印「--add 沒有變更（和 HEAD 相同）」；要補檔頭的審查結果檔不查）、卡改後的 lint 與 State 每欄字數。寫：State 多欄、檔頭 status／owner、Log 1 行、Decisions 每個 `--decision` 1 行（自動加時刻）、Result 整段換掉（`--result-from` 讀 UTF-8 檔；首行開頭的時刻換成現在 `HH:mm`，沒寫就補）；status 由別的狀態改 review 時 Log 自動加 `交 review：<--commit 首行>`（沒給 `--commit` 只寫 `交 review`），排在 `--log` 那行前（a2-F18）；status 改 review 時寫完、提交前跑同 `set` 的交件前 check，不擋；`--add` 指到別張卡（`cards/` 下卡號開頭的 `.md`，`reviews\`、`history\`、`_` 開頭不算）印 `FAIL --add 指到別張卡 <路徑>…改用 --add-card <路徑>`、回 1、未動檔（原為略過）；`--add` 目錄展開到的別張卡仍略過不提交，印 `WARN 略過別張卡 <路徑>…`；確定要帶別張卡用 `--add-card`（a2-F18：`--add` 別張卡會連帶提交別人未提交的改動）；`git status` 裡同卡的 trim 歷史檔 `cards/history/_<卡檔名>` 自動帶進提交；`--add` 的 `20_shared/20_work/cards/reviews/*.md` 沒檔頭就補 `type: Review` 檔頭。提交：`git add` 卡（有改才帶）與 `--add` 的檔，`git commit -- <這些路徑>`，別的 session 已暫存的檔不會帶進來；`index.lock` 被佔等 1 秒重試最多 3 次；hook 期間檔案被改動重試 1 次；git 不接 stdin，每次逾 90 秒中止並印 FAIL。提交被擋回 2，印 hook 的 FAIL 行與每項要改什麼，加上只提交的重跑指令。提交後用 `git show --name-only <hash>` 核對每個路徑都在提交裡；缺檔印 `FAIL 提交缺 N 檔：<路徑>`、該提交 hash 與實含的檔，回 2，不印「已提交」。成功印 commit hash 與「git show 核對過」。回復：`git revert <hash>` |
| `card.py dispatch --from <檔> --title <字> [--tier strong/medium] [--type <worker 型>] [--short <短名>] [--rules a,b] [--lead <id>] [--card <id>] [--now …] [--next …] [--log …] [--force-quota "<理由>"] [--apply]` | 派工 1 次（程式在 `card_flow.py`）。`--now`、`--next` 和 Running、Log 同一次寫進 lead 卡 State，改後先過 lint；`--log` 在 lead 卡 Log 再加 1 行，接在派工那行後（accept、reject 同）。先查不動檔：內容檔要有 `## Goal`、`## Done when`、`## Scope` 且段名不重複，Scope 可寫行逐檔或逐目錄全路徑（每個反引號路徑含 `/`、不含「到」），新卡過 lint，短名規則同 `new`（title 含非 ASCII 字時必給 `--short`）；不合印 FAIL、回 1。再看額度與 CPU（rs-05）：`20_shared/20_work/usage/quota.json` 的 5 小時用量 ≥ 設定 `common.quota.five_hour_stop_new_workers`，或 CPU（100 ms 兩次取樣）≥ 設定 `claude-code.hooks.load_limits` 的 `cpu_pct`（同設定說明；用電池時改看 `cpu_pct_battery`，電量 ≤ `machines.laptop.battery_floor` 也擋，用電池的判法見該設定 note），`--apply` 印 STOP、回 1、不建卡不開 worker（乾跑只印 WARN）；找不到設定鍵、quota.json 讀不到或過舊、CPU 讀不到只印 WARN、不擋，程式不寫死門檻。`--force-quota "<理由>"` 照派，lead 卡 Log 先寫 `越過額度把關（<原因>）：<理由>`。再依序：取號建 task 卡填 3 段 → 任務卡 Log 加 `派工（<lead 卡號> <lead 卡 owner>）：開 <型>` 與開工額度行（a2-F16）→ 經啟動器開 worker（路徑讀設定 `common.session.launchers`，每 agent 1 筆；Claude Code 是 `20_shared/10_agents/claude-code/launch/launch.py worker --card <id> --type <型>`）；沒有啟動器時不開 worker，印 `[card] OK 已建卡；沒有啟動器，請手動開 worker：<步驟>`、回 0 → lead 卡 State Running 加 `<id> <session>`（`；` 分隔）、Log 加 `派 <id>（<session>）：<title>`。lead 卡預設取唯一一張未結案的 lead 卡；有多張時，若只有 1 張短名不以 `lead-` 開頭（sub-lead 卡是 `lead-<名>`），取它並印 OK。任一步失敗印「停在、已做、接著做」，回 2；卡已建、啟動器失敗時用 `--card <id>` 只重開，不再建卡。回復：卡搬進垃圾夾、lead 卡 `git checkout` |
| `card.py accept <id> --verdict "<一行>" [--now …] [--next …] [--log …] [--lines N] [--lead <id>] [--as <session>] [--add <檔>]… [--commit "<訊息>"] [--force "<理由>"] [--no-review "<理由>"] [--skip-verify "<理由>"] [--verbose] [--apply]` | 收件 1 次。卡檔頭有 `verify:` 時先跑、非 0 就擋（見 set 列，含失敗寫回 Open 與 Log；`--skip-verify` 越過並記 Log）。輸出預設短：只印 WARN、FAIL、STOP、SKIP 行、`已收`、`已提交`、乾跑行；結束碼不是 0 時印全部。`--verbose` 印全部細節，含該卡 Result 前 N 行（預設設定 `common.reply.report_max_lines`，讀不到 6）；不加 `--verbose` 時給 `--lines N` 也印 Result 前 N 行。先查不動檔：Result 不可空；task 卡 status 要是 review；task 卡要有 `cards/reviews/<id>.md` 且內文首行不是佔位（首個標題冒號後的結論整段是空、`<…>`、待填、TBD、TODO、審查中、`...`、`…`；結論裡提到這些字不算），不合印補救指令；不審（wf-11）帶 `--no-review "<理由>"`，卡 Log 寫 `不審收件（<缺什麼>）：<理由>`，卡 Scope 含 `10_rulebook/`、`denylist`、`launch/`、`hooks/` 時另印 WARN「wf-11 必審範圍」、不擋，已有審查結果檔時印 WARN、不記；status 不是 review 才帶 `--force "<理由>"`；呼叫者是卡 owner 或 worker 側角色就擋（見狀態轉換列）；卡已是 done（例：sub-lead 手動結案）不算錯，印 SKIP、不改該卡，只做關 session、lead 卡 Running 與 Log，evidence 檢查不過只印 WARN、不擋，提交時該卡已在 HEAD 就不收；該卡過 `check.py --only evidence <卡檔>`，FAIL 就印它的 FAIL 行、回 1；寫任何檔前再過 3 關：該卡 `card.py lint`、`check.py --only card-schema,report-format` （同一份 check.py 在程序內跑；FAIL 才擋，WARN 照印），以及本次會提交的檔（該卡、lead 卡、`reviews\<id>.md`、`--add` 的檔）經 `check.py --secrets` 的 gitleaks 掃描；任一不合印 FAIL 與細項（等同 `-v`）、回 1、不動檔；沒裝 gitleaks 只印 WARN、不擋（提交時 pre-commit 仍會掃）；`--now`、`--next` 寫進 lead 卡後過 lint；卡的 owner 行程還在時，經 `session_stop.py` 的權限檢查（呼叫者預設 lead 卡 owner），且它底下沒有在跑的 git 子行程，有就 FAIL、回 1。再依序：卡改 done、State Now 改 `done（收件 HH:mm）`、Next 清空、Waiting 與 Running 清空、Log 加 `收件（<呼叫者>）：<驗收>`，有 `reviews\<id>.md` 時接 `；審查 20_shared/20_work/cards/reviews/<id>.md`（wf-10）→ 關該卡 session（行程不在就 SKIP）→ 逐個關該卡的 `rev-<id>`、`rev-<id>-<n>`（舊式 `reviewer-<id>[-<n>]` 照關；經 `session_stop.py` 同一權限檢查，1 次 1 個；被拒、有在跑的 git 子行程、列不出行程只印 WARN，不擋收件，照 WARN 另關，a2-F09）→ lead 卡 Running 拿掉該卡、Log 加 `收 <id>：<驗收>；已關 <session>、<reviewer>…`。中途失敗同 dispatch，回 2。給 `--commit`：再用 `do` 的提交流程提交該卡、lead 卡、`reviews\<id>.md`（有改或缺檔頭才帶）與 `--add` 的檔（該卡經 `--add-card` 傳給 `do`）；訊息格式與 `--add` 檔先查，不合不動檔、回 1；提交失敗回 2，收件已寫入，照 FAIL 行補提交。回復：`card.py set <id> --status review --force "撤回收件" --apply`（done→review 不在 wf-02 表）；有提交時另 `git revert <hash>`內建檢查預設只印 1 行總數 `收件檢查（lint、card-schema、report-format、秘密掃描）：過｜不過 <n> 項[；警告 <m> 項（細節加 --verbose）]` 與 FAIL 行，WARN 細節加 `--verbose` 才印。 |
| owner 與關 session | `do`、`set` 的 `--owner`：環境 `AI_ROLE` 是 worker、reviewer、baseline 且值不是自己的 `AI_SESSION` 就擋、回 1、不動檔。accept 時 owner 找不到行程：在跑的 claude 行程中，`20_shared/20_work/usage/launch/<名>.json` 的 `role` 是 worker 且 `card` 指這張卡的恰好 1 個，印 WARN 改關它；0 個或多個照舊 SKIP |
| 並行派工 | `dispatch`、`accept` 改 lead 卡 Running 時在卡鎖內重讀再寫，同時派或收多張不互相蓋掉 |
| 額度 Log（dispatch、accept 都做、rs-17） | 開 worker 前在該卡 Log 加 `開工額度（<tier>）：5h <n>%｜7d <n>%｜讀數 HH:mm`；accept 在 `收件` 那行前加 `收工額度（…）：…`。讀 `20_shared/20_work/usage/quota.json`，解析借 `20_shared/10_agents/claude-code/hooks/common.py` 的 `read_quota`、`quota_window_state`。檔不在、格式壞、讀數超過設定 `common.quota.reading_stale_minutes`（讀不到 15）分：寫 `額度未知（原因）`，不擋、不改結束碼 |
| `card.py reject <id> --reason "<一行>"\|--from-review [--new-worker] [--force "<理由>"] [--now …] [--next …] [--log …] [--lead <id>] [--apply]` | 退回 1 次（只收 review 的卡；`--from-review` 要審查結果檔存在且不是佔位，同 accept；例外帶 `--force`，理由寫進卡 Log；擋自收同 accept）：卡改 doing、State Next 寫 `退回：<原因>；改完再交 review`、Log 1 行；lead 卡 Log 加 `退回 <id>：<原因>`。`--now`、`--next`、`--log` 寫 lead 卡（同 dispatch、accept），改後先過 lint。session 不關。通知自動送 1 則 `<id> rejected, see card` 給卡的 owner：送訊器是環境變數 `AI_SEND_CMD` 指的指令，呼叫成 `<指令> <owner> <訊息>`，結束碼 0 算送到，印 `[card] OK 已送 <owner>：…`。repo 沒附送訊器（SendMessage 是 session 內的工具），沒設或送不到只印 `[card] WARN 通知未送（<原因>）；照貼：SendMessage({"to": "<owner>", "message": "<id> rejected, see card"})`，不擋退回；owner 空時 `to` 是 `<session>`，另印查 lead 卡 Running 換掉。`--new-worker` 換人重做：另清 owner，印 `card.py dispatch --card <id> --lead <lead> --apply` 與原 session 的 `session_stop.py` 指令，不送通知、不關原 session |
| `card.py send-review <id> --reviewer <session> [--apply]` | 送審 1 行（a2-F16）：`launch.py reviewer --card <id>` 之後由 lead 跑，任務卡 Log 加 `送審（<reviewer>）：結果檔 20_shared/20_work/cards/reviews/<id>.md`。`--reviewer` 含空白印 FAIL、回 2。乾跑印會加的行。回復：`git checkout` 該卡，或手刪該行 |
| `card.py scope <id> --add-path <路徑>… [--reason "<一行>"] [--apply]` | 改別張卡 Scope（lead 不 Edit 別張卡）：路徑加到 Scope 第 1 個可寫行尾（沒有就在 Scope 首行加 `- 可寫：…。`），卡 Log 記 `Scope 可寫加 <路徑>[；<理由>]`。路徑規則同 dispatch（含 `/`、不含「到」、不寫磁碟路徑）；已有的路徑略過，全有印 SKIP、回 0；done 卡、改後 lint 不過都 FAIL、回 1、未動檔。 |
| lead 卡預設（dispatch、accept、reject） | 沒給 `--lead`：環境變數 `AI_CARD`（啟動器設）指向本根目錄卡夾內未結案的 lead 卡就用它，sub-lead 不必記得帶 `--lead`；否則唯一一張未結案 lead 卡，多張時取短名不是 `lead-` 開頭的主 lead 卡 |
| `card.py must [<lead 卡號>] [--summary] [--json]` | 唯讀（A3）。讀 lead 卡 `## Must`，判法同 `check.py --only must-list`（載入 check.py 的 `has_evidence`、`must_path_hit`、`must_reached`）：done 且證據過、有 target 的達 target × `common.must.target_ratio` 才算完成。印 `[card] OK <卡檔>：必交 N 項中完成 M、blocked K、未做 J`，有未完成再印 `[card] WARN 未完成：M2 …（原因；target …）`。`--json` 印 1 行 JSON（`n` `done` `blocked` `left` `summary` `unfinished` `items`，items 含 `probe: path` 的路徑），給 `hooks\stop_gate.py` 規則 0c、5p 用。不給卡號＝唯一一張未結案的主 lead 卡。結束碼 0（有未完成也是 0）；找不到卡、check.py 載不起來回 2 |
| `card.py board [<大事表.md>] [--format md\|html\|json] [--orphans] [--cards <卡夾>]` | 唯讀（S-8；程式在 `card_board.py`）。大事表預設 `20_shared/20_work/board.md`，是 GFM task list `- [ ] <n> <事>｜<追蹤卡號> <owner>`，`## ` 標題分區；追蹤卡＝最後一個 `｜` 之後的卡號（L/M/S/W/X＋4 位數），該欄沒卡號才取全文卡號。該欄卡號後面到下一個卡號之間有「後開」的算條件（「後台、後端、之後」不算）（如 `｜W0940 …後開`），json 列 `waits`，不當追蹤卡。待使用者的項目不配卡號，標 `無卡號`。讀卡夾第 1 層各卡的 status、owner、State Now，印進度表到 stdout：總完成數、各區完成數、每項的卡、卡狀態、卡 Now、落差。落差 5 種：`卡已 done 未打勾`、`已打勾但卡未 done`、`卡 blocked`、`找不到卡 <id>`、`無卡號`。`--orphans` 另列 doing、review、blocked 但大事表沒提到的卡。相對路徑先轉絕對；表頭與 json 的 `checklist` 印 repo 根相對路徑（在 repo 外則印絕對）。不打勾、不改卡、沒有 `--apply`；要存檔自己轉向。結束碼 0；大事表找不到印 FAIL、回 1 |
| `card.py checks [<lead 卡號>] [--json] [--apply]` | 問題回報的檢查卡（防誤報 C3；程式在 `card_check.py`）。問題＝Result 首行是 `partial`／`blocked`／`failed`，或 status 是 blocked（取 Open）。key＝sha1(卡號＋問題文字，首行的 HH:mm 不算)前 8 碼。查的卡：lead 卡 Running 上的卡＋檔頭 `checked_by: pending#<key>` 且由這張 lead 卡派的卡（看卡 Log 最後一行 `派工（<lead 卡號> …）`；沒有派工行的只歸主 lead）；檔頭 `checked_by: <檢查卡號>#<同 key>` 的不再列；status 是 todo、doing 而首行是 `partial` 的算進度，列在 waived「進度 partial」，不要檢查卡；任務卡 Log 有 `送審（…）` 行且晚於最後 1 行退回的，列在 waived「已送審」（reviewer 還沒寫結果檔時）；送審超過設定 `common.card.review_wait_minutes`（讀不到用 60）分鐘仍沒有 `reviews/<卡號>.md` 就不豁免。唯讀印每張的問題；`--apply` 寫草稿 `20_shared/20_work/scratch/check-drafts/<卡號>-<key>.md`（範本 `check_template.md`：Goal、Done when (a)(b)(c)、唯讀 Scope）、原卡檔頭寫 `checked_by: pending#<key>`，印 `dispatch --checks` 指令。`--json` 印 1 行 `{"lead","need":[{id,key,problem,pending,card,draft,cmd}]}`，給 `hooks\stop_gate.py` 規則 4b。自動觸發：`accept --apply`、`set --status blocked --apply`、`do --status blocked` 或 `do --result…`（寫完、提交前）。`dispatch --checks <原卡號>`：建卡後、開 worker 前把原卡改成 `checked_by: <新卡號>#<key>`、Log 1 行；同一問題已有檢查卡 FAIL、回 1、不動檔。結束碼 0；找不到 lead 卡回 2。回復：原卡檔頭刪 `checked_by` 行，草稿搬進垃圾夾 |
| 參數錯（全部子命令） | argparse 的錯與卡層的 FAIL 之後印 1 行 `[card] FAIL 正確用法：<該子命令的範例>`；argparse 錯回 1（co-04） |
| `card.py review-header <id>…\|--all [--by <reviewer>] [--apply]` | 審查結果檔 `20_shared/20_work/cards/reviews/<id>.md` 沒檔頭就在最前面補 `type: Review` 檔頭（和 `do --add` 同一份格式），已有檔頭的不動；內文換行轉 LF、去 BOM。`--all` 查 `reviews\` 下全部 `.md`。給的卡號找不到檔或格式不對印 FAIL、回 1、不動檔。乾跑印會補哪幾份。回復：刪掉檔頭那 7–8 行，或 `git checkout` 該檔 |

## lead 常用組合
```
card.py do L0001 --now "…" --next "…" --log "…" --decision "使用者 HH:mm：原話" --apply   # 多欄 1 次寫
card.py do <id> --status review --add <檔…> --commit "feat:x-…" --apply      # 卡有改自動帶；別張卡用 --add-card
card.py state L0001 --field Notes --from <UTF-8 檔> --apply                  # 長文或含 \ $；短句 --text
card.py list --ready                                                          # 可開的 todo 卡（depends 都 done）
card.py search "<字>"                                                         # 找舊決定、舊證據
card.py dispatch --from <檔> --title "…" --short <kebab> --type builder [--rules engineering/code,engineering/testing] [--apply]   # 不加 --apply＝乾跑；--rules 寫 `<卷>/<檔>`（卷名＝10_rulebook/ 子夾名去掉數字前綴）；過門檻 STOP，越過 --force-quota "<理由>"
card.py board --orphans                                                       # 大事表 20_shared/20_work/board.md × 卡狀態，唯讀報落差
card.py show <id> --brief                                                     # 驗收先讀；審查 Pass 無待修：照 Evidence 驗證 && accept
card.py accept <id> --verdict "D1–D5 過" --now "…" --next "…" [--add <檔…> --commit "…"] --apply
card.py reject <id> --from-review [--new-worker] --apply                      # 原因取審查檔首行
card.py send-review <id> --reviewer <名> --apply
card.py scope <id> --add-path <路徑> --reason "…" --apply
card.py trim L0001 --log-before "YYYY-MM-DD HH:mm" --apply                    # lint 提醒時
handoff.py takeover L0001 --now "…" --next "…" --apply
handoff.py check L0001 && handoff.py start L0001 --to lead<N> --next-from <檔> --apply
safe_delete.py <路徑> --reason "<一句>" --apply
```
- `--commit` 首行樣式不合先 FAIL、不動檔；卡與 `--add` 都沒改時 FAIL 並列卡夾改動檔當提示。
- 不審收件：`accept --no-review "<理由>"`；`--force` 只給表外轉換。

## do、state 細節
- State 字數上限（設定 `common.card.state_field_max_chars`）：Now 300、Next 600、Waiting 300、Open 1000、Running 300、Notes 1000；超過 WARN。
- `--add` 的檔與卡一起提交；1 個 `--add` 可接多個檔（`--add a b c`），也可重複寫；只差範圍後的 `-` 時印 `建議：<改好的訊息>`。
- `state` 改 Waiting 時先查 `until:` 時刻格式（同 lint），不合 FAIL、不動檔。
- `do --commit` 自動帶先前改過的卡檔與它的 trim 歷史檔（`cards/history/_<卡檔名>`）；別張卡提示成 `--add-card`，不自動帶。
- `do` 輸出的檔名清單超過 10 檔只印檔數，寫 `（超過 10 檔不列名）`；上限在 `card_do.py` 的 `MAX_LIST_FILES`。
- `do --commit` 遭提交前檢查擋時，輸出點名的 `NN_…/` 路徑不在本次提交的檔內，加印 `擋項在本次提交以外的檔 <路徑>（別的 session 的暫存）：git diff --cached -- <路徑> 查，報 lead，不要改`。

## 共用選項與結束碼
- `<id>` 也可以給卡的路徑。
- 會寫檔的指令預設乾跑，`--apply` 才寫。寫入先鎖 `<檔>.lock`，再寫暫存檔、`os.replace`。
- 共用選項 `--root <根目錄>`：預設從本檔往上找同時有 `10_rulebook` 與 `20_shared` 的夾；環境變數 `AI_ROOT` 也可指定；`AI_ROOT` 和往上找到的根不同時印 WARN、仍用 `AI_ROOT`。
- 輸出 `[card] OK｜WARN｜FAIL …`。結束碼：0 成｜1 WARN、lint 不合格、或拒絕且未動檔（`state --field` 欄名不存在）｜1 也含參數錯、找不到卡、鎖不到（都未動檔）｜2 寫到一半失敗（do 卡已寫入但提交遭拒、dispatch／accept 中途停）。

## 取號
- 字首依角色：`--kind lead` 且短名 `lead` 為 lead（`M`）；其他 lead 卡為 sub-lead（`S`）；task、project、check、`dispatch` 建的卡為 worker（`W`）。字母讀設定 `common.card.role_prefix`，讀不到或不是 1 個大寫字母就用預設。
- 號全域 1 條：max（`.counter.json` 所有值，現有任何字首的卡號）＋1，4 位數補零，寫回 `seq`。舊的 `L`、`X` 鍵留著不動。乾跑不動計數檔。
- 舊卡（`L`、`X`）不改號；工具同時認舊字首與新字首（`check/config.json` 的卡號樣式 `[LXWSM]`，改字母要一起改）。
- 兩台機器同步前各自建卡會撞號；同時只在 1 台建卡。`machine_prefix()` 留著讀舊設定，取號不再用。
- 取號鎖：對 `.counter.json` 本身加作業系統層的鎖（Windows `msvcrt.locking`、Linux `fcntl.flock`），原地改寫；持有的行程結束或被砍，鎖由系統放掉，不用 `.lock` 檔、不靠時間判斷過期。等不到 30 秒回 2。
- 舊版留下的 `.counter.json.lock` 已不再使用，可搬進垃圾夾。

## lint 查什麼
- 檔頭 12 欄齊：`type`（Card）、`id`（大寫字母＋至少 4 位數）、`title`、`kind`、`status`、`drive`、`owner`、`previous`、`tier`（`<frontier|strong|standard|light>/<low|medium|high|xhigh|max>`）、`rules`、`rules_ref`（清單）、`created`（YYYY-MM-DD）。
- 不算卡：`20_work/cards/` 內 `_` 開頭的檔與 `README.md`；`30_workspace` 底下路徑中有 `_` 開頭夾的 `card.md`（例：`30_workspace/30_projects/_template/card.md` 是樣板）。`list`、`lint` 都略過。
- 位置：專案卡檔名 `card.md`；lead、task 檔名 `<id>_<短名>.md`；lead 短名以 `lead` 開頭。
- 段：Goal、Done when、Scope、State、Decisions、Log、Result，依序、不重複、不多。
- State：6 項依序 Now、Next、Waiting、Open、Running、Notes；非空行 ≤15；Waiting 的 `until:` 要是 ISO 時刻。
- State 每欄字數上限：設定 `common.card.state_field_max_chars`（map，鍵為小寫欄名）；讀不到用程式內預設 now 300、next 600、waiting 300、open 1000、running 300、notes 1000。超過只印 WARN，不算不合格，結束碼不變。
- 寫入時：`state`、`do` 本次要寫的欄超上限就全部列出 `State 的 <欄> N 字，超出 M 字（上限 C）；建議截到 0.9C 字：<截好的文字>`，FAIL、回 1、不動檔；本次沒寫的欄已超上限只印 WARN，不擋 `--decision`、`--log`。兩種情形上限內有句號或分號（`。；;`）時都多印 1 行 `State 的 <欄> 建議截點（上限內最後一個句號或分號，N 字）：<截好的文字>`。
- 轉 review 時：`do --status review`、`set --status review` 先對改後的卡跑 accept 同一段 evidence 檢查（check.py 的 `evidence()`）；不過印 FAIL、不合的那行（Result 的證據行，沒有就首行）與正確寫法例，回 1、不動檔。
- Decisions、Log：每個非空行以 `YYYY-MM-DD HH:mm` 開頭（可帶 `- `）。
- 清理提醒（只限 lead 卡）：上次 `清理（card.py trim）` 那行之後的 `接手：<名> 上任` 行數 ≥ 設定 `common.card.cleanup_every_terms`（讀不到用 5）就印 WARN。不算不合格，結束碼不變。

## 給別的程式用
```python
import sys; sys.path.insert(0, r"<root>\20_shared\30_tools\cli\card")
import card
c = card.read_card(path)
c["head"]      # dict：檔頭欄位；rules 類是 list，空值是 ""
c["sections"]  # dict：段名 → 段內文字（不含段名行）
c["order"]     # list：段名出現順序
c["state"]     # dict：Now/Next/Waiting/Open/Running/Notes → 文字（續行以 \n 接）
card.log_lines(c)       # [(時刻, 文字)]：Log 裡以時刻開頭的行
card.lint_card(path)    # [問題…]；空＝合格
card.all_cards(root)    # 全部卡的路徑
card.find_card(root, "L0001")
card.load_setting(root, "common.session.standby_minutes", 20)  # 經 cli\settings\settings.py 的 load_value；讀不到回預設
```
- 收工閘門、看門讀 `head["owner"]`、`head["drive"]`、`head["status"]`、`state["Next"]`、`state["Waiting"]`（`until:`）。

## 測試
`python -m pytest 20_shared/30_tools/cli/card -q -p no:cacheprovider`（fixture 自建在 `tmp_path`）。
