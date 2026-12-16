---
type: Glossary
title: Glossary
status: draft
verified: {by: none, at: none}
source: origins/data.md table 2 T01–T32; rules of the 5 volumes
---
# Glossary

One name per thing; this table decides. Check it before using a new term; do not invent metaphors outside it (nm-12, nm-13). Rules define the meaning; parentheses hold rule IDs or old term numbers.

## The rulebook itself
| Term | English or code | Definition | Avoid |
|---|---|---|---|
| Charter | `charter.md` | Principles across all volumes; highest precedence; changing it is a red line (gv-01, au-04) | 憲章、總綱 |
| rulebook (規章) | rulebook | Written rules for how work is done in this folder; 5 volumes, 28 parts (gv-03) | 規則集、守則 |
| volume (卷) | volume | Top grouping of the rulebook: general, collaboration, engineering, data, domains (nm-15) | 冊、章 |
| part (份) | part | 1 rulebook file within a volume, e.g. `data/naming` (nm-15) | 篇、節 |
| Brief | Brief | 2–3 lines at the top of each part: what it covers, what matters most (gv-05) | 摘要、提要 |
| Core | Core | Rules each part must keep; each has a stable rule ID (gv-05, gv-06) | 正文、主條 |
| Reference | Reference | Details, exceptions, sources of each part; not in the opening bundle by default (exceptions: `partial` lines, card `rules_ref`); read when needed (gv-09) | 附錄、附註 |
| bundle (組合) | bundle, `bundles.json` | Map of which parts, at which layer, each role gets at opening (gv-09; T13) | profile、規章組合 |
| pyramid (金字塔) | pyramid | Bundle rule: per part, a lower layer never gets a higher level than the layer above; the public package is its tip (gv-09) | 階層、分層包 |
| public package (公開包) | public package | The part of this folder released for others to reuse; its rules are the tip of the same pyramid, not a separate rulebook (gv-09) | 發行版、開源版 |
| opening bundle (開場包) | bundle file | Text the launcher builds from the bundle and the card and injects into a new session (gv-09, ex-17) | 開場 prompt、初始指令 |
| inject (注入) | inject | The launcher puts the opening bundle into the launch arguments; "prompt" means a single prompt only (T15) | 把 prompt 塞進去 |
| area rules (區規則) | `rules.md` | Rules of the company area or personal area; below the rulebook in precedence (gv-01, dc-15) | 區規章、部門規則 |
| audience (受眾) | `audience` | Project definition field: who uses the product; decides which domains/public-product rules apply (pb-01) | 曝光等級、exposure |
| project definition (專案定義) | `definition.md` + `spec.json` | What one project needs and when it counts as done (gv-03) | 專案規章、需求書 |
| settings sub-table (設定子表) | `50_settings\<class>\<name>.json` | Values live here; the rulebook writes "per setting `<id>`" (gv-04) | 參數檔、config 表 |
| merge-back list (待併清單) | `20_shared/20_work/inbox.md` | Lessons and long-term decisions go here first, then are merged into the rulebook (gv-11) | 收件匣、留言板 |

## Roles and work
| Term | English or code | Definition | Avoid |
|---|---|---|---|
| role (角色) | role | Who does what and may do what; 1 role file per role (ro-08) | 職位、人設 |
| lead | lead | The only overall owner: sets goals, splits cards, dispatches, verifies, faces the user; does not do details (ro-01, ro-03; T04, T05) | 統籌、總統籌、orchestrator |
| sub-lead | sub-lead | A lead for 1 scope, opened only when needed; session name per the launcher, card short name `lead-<scope>` (ro-04; T04) | 子統籌 |
| worker | worker | Finishes 1 task per 1 card and reports with evidence (ro-05; T06) | 受派方、施工棒 |
| reviewer | reviewer | A worker type: reviews only, does not edit; a different session from the author (ro-06, wf-10; T07) | 審查員 |
| subagent (子代理) | subagent | Short, independent agent opened inside a session; returns only a conclusion (ro-07, rs-13) | 小幫手、分身 |
| session | session | 1 AI conversation process; open, close, switch all say session (T01, T02) | 棒、開棒、關棒、換棒 |
| card (卡) | card | 1 card per independently acceptable task; also project cards and lead cards (wf-01; T03) | 交辦卡、工單 |
| project stage (專案階段) | project stage | 1 row of the wf-21 table, from idea to sharing outside; closing is a stage (wf-21) | 生命週期、lifecycle（`data/lifecycle` 已佔） |
| no-review accept (不審收件) | `accept --no-review` | Accepting a card without a review file; a reason is required and Log records it (wf-02, wf-11) | 免審、跳審 |
| one-way export (單向匯出) | one-way export | Building an external copy from this repo by allowlist; edits never flow back from the copy (dl-17) | 同步、鏡像 |
| State | State | The card's 6 current-status items, rewritten in place; a successor can continue from it alone (ct-01, ct-02) | 進度表、狀態欄 |
| dispatch (派工) | dispatch | The lead opens a worker or subagent and hands over a card (ro-03; T16) | 指派、下單 |
| handoff (交棒) | handoff | The 6 steps at the threshold: write the final reply, open the successor, hand over ownership (ct-07; T08) | 交接、換手 |
| standby (待命) | standby | After handoff the old session takes no dispatch, edits no files, only answers questions (ct-09) | 休眠、掛著 |
| watch (看門) | watch | A program run by the system scheduler: restarts a missing session from its card; does not judge progress (an-12, an-13) | 守護、監控 AI |
| stop gate (收工閘門) | stop gate | At turn end, reads the card with the rules of an-14 to decide whether to stop; no model (an-14) | 停止檢查、收尾檢查 |
| council (會診) | council | For hard-to-reverse designs, several designers each submit alternatives (wf-13, wf-15) | 辯論、開會 |
| red line (紅線) | red line | Spending money, external actions, push, irreversible deletion or change, new schedules, changing the Charter; per-instance consent each time (au-04, au-05) | L5、高風險動作 |
| retry limit (熔斷) | retry limit | When the same action is blocked up to the limit, switch approach; do not retry (au-07; T14) | 斷路、無限重試 |
| tier (等級) | tier | Models are given only as tier and effort, not model names (rs-01) | 型號名 |
| frontier | `frontier` | The vendor's strongest reasoning (rs-01) | 頂級、旗艦 |
| strong | `strong` | Can finish multi-step engineering work alone (rs-01) | 高階 |
| standard | `standard` | Executes correctly when the spec is clear (rs-01) | 中階 |
| light | `light` | Cheap, fast, high volume (rs-01) | 小模型、低階 |
| menu page (菜單頁) | menu page | The page for opening a new project: rules on top, screens below (mp-01; T12) | 假裝完成稿、假 v1、mockup |
| polling (批看) | polling | Check status at intervals; do nothing while waiting (an-11; T17) | 輪巡 |
| implement (實作) | implement | Write code; 「施工」 means only the build-out of this folder (T26) | 施工（指寫程式時） |

## Data and files
| Term | English or code | Definition | Avoid |
|---|---|---|---|
| repo root (根目錄) | repo root | The level that has both `10_rulebook` and `20_shared`; paths are relative to it (co-07, pl-16; T18) | 站根、站 |
| agent folder (agent 夾) | `20_shared/10_agents/<vendor>/` | Files only one vendor can read go here (fm-12; T19) | 家、本家 |
| README | README.md | Description file of each folder (pl-01; T21) | 夾說明 |
| changelog | git log | History comes from git; no copies of old versions (lc-06; T20) | 沿革檔 |
| scratch | `20_shared/20_work/scratch/` | Temporary files go only here, in subfolders by card ID or date (pl-08, pl-17; T09) | 暫存區、tmp |
| trash folder (垃圾夾) | `20_shared/90_trash/<YYYYMMDD>/` | Every deletion is a move into here, recoverable; only the user empties it (lc-01, lc-03) | 回收桶 |
| archive (封存) | archive | 2 meanings: closing sessions shut in the claude.ai sidebar (ct-16); putting things no longer used in `90_archive/`, untidied (lc-15, lc-16) | 歸檔、備份 |
| source card (來源卡) | `source.md` | Registry card for each external original in the reference library (sr-05, sr-06) | 書目卡、出處檔 |
| secret (機密) | secret | Keys, tokens, account passwords, certificate private keys, session cookies (sc-01) | 敏感資料（泛稱時） |
| context window | context window | How much context a model can read at once (T24) | 窗、脈絡窗 |
| terminal window | terminal window | A terminal window (T25) | 窗 |
| deliverable (產物) | deliverable | What a card or job hands over: documents, code, data files; the Result gives its path (ex-18) | artifact (only for build artifacts) |
| build artifact (建置產物) | build artifact | Files produced by build, compile, or test runs; reproducible, not committed; same for 成品 | deliverable |

## Mechanisms and common terms
| Term | English or code | Definition | Avoid |
|---|---|---|---|
| launcher (啟動器) | launcher, `launch.py` | Program that opens sessions: builds the opening bundle, picks the role settings file, injects; the rulebook reaches AIs only through it (gv-08) | 開機程式 |
| hook | hook | A program a vendor's AI runs automatically before or after tool calls or turns, to block red lines and log; rules do not depend on hooks (gv-15) | 鉤子 |
| skill | skill, `SKILL.md` | A step-by-step method, 1 per folder, in `20_shared/30_tools/skills/`; the rulebook wins on conflict | 技能包 |
| denylist (禁止清單) | `10_rulebook/denylist.json` | Single source of each vendor's deny and guard; vendor settings are generated from it (gv-16) | 黑名單 |
| gap table (缺口表) | gap table | Mechanisms a vendor's AI cannot do, and substitutes; required for each new vendor (gv-15, gv-16) | — |
| machine rules (機器規則) | `rules.md` (machine folder) | 1 per machine; only what differs from other machines (mc-01, mc-02) | 機器設定 |
| quota (額度) | quota | Plan usage limits, 5-hour and 7-day; checkpoints and what to do when used up per setting (rs-05 to rs-09, rs-18) | 配額 |
| user's words (原話) | user's words | What the user said, stored as said after removing filler words, not turned into a list (ct-13) | 逐字稿 |
| message (跨 session 訊息) | message | 1-line message between sessions, e.g. `<card ID> review, see card` (ex-18, an-05) | 留言 |
| Next, Open | State items | Next = the next step; Open = things that cannot go first, await a decision, or are blocked (ct-02) | 待辦 |
| Decisions | card section | Decisions made and reasons, 1 per line; settled items are not asked again (cd-11) | 決議 |
| Must (必交) | Must | Items the user approved before leaving, in the lead card's Must section, 1 per line (an-07) | — |
| assistant | assistant | Personal assistant role; scope is the assistant folder in the personal area (au-09) | 秘書 |
| trial folder (試用夾) | trial | The only writable folder for an external role on trial (ro-13, au-01) | — |
| read-only type, build type (唯讀型、施工型) | subagent type | 2 subagent types: read-only has write tools removed from its tool list (ro-07); build type edits only files the caller names (au-01) | — |
| Rule of Two | Rule of Two | Record column of the permission table: A reads untrusted content, B touches private data, C edits files or sends out; record when all 3 apply (au-01 Reference) | — |
| intake, bring in (引進) | intake (noun), bring in (verb) | Taking in an external role, script, or open-source code for use; review first, then take in (ro-14) | 收件 (收件 is accept) |
| placeholder (佔位字) | placeholder | A `<…>` to be replaced in a template; the English version uses lowercase English, e.g. `<tool>`, `<port>`, `<path>`; strings matched by programs stay as in the original | — |

## Card status values (fm-10; contract section 7)
| Term | Code | Definition | Avoid |
|---|---|---|---|
| todo (待辦) | `todo` | Not started (T27) | 待做 |
| doing (做中) | `doing` | A responsible session is working on it; the watch checks these per an-12 (T28) | `in_progress`、做到一半 |
| blocked (卡住) | `blocked` | Waiting on the user or outside; what it waits for goes in State's Waiting (T22, T29) | 卡點、待輸入、blocker |
| review (待審) | `review` | The worker finished and wrote the Result; waiting for the lead to read the review result (wf-02) | 待驗 |
| done (完成) | `done` | Set only through `card.py accept` by the dispatching lead or sub-lead, after reading the review result or with `--no-review` (wf-02); failed or cancelled also go to `done` with the reason in Result (T30, T31, T32) | `failed`、`cancelled`、作廢 |

## No longer used
- board, 站板, 留言板 (T10): status lives on the card.
- 晨報, 早報, daily-report (T11): replaced by a summary when the user returns (an-09).
- 席位 (T23): it is a value; see setting `common.autonomy.session_cap`.

## 常用詞（公開版補）
| 標準詞 | 英文或代號 | 定義 | 不要用 |
|---|---|---|---|
| hook | hook | Claude Code 在工具呼叫前後、對話開始與結束時自動跑的程式；用來擋紅線、擋讀機密、提醒寫卡。本包只附 Claude Code 的實作（`20_shared/10_agents/claude-code/hooks/`）；條文不靠 hook 成立（gv-15） | 攔截器 |
| skill | skill | 1 種工作的打包做法（`SKILL.md`＋範本或腳本），放 `20_shared/30_tools/skills/<名>/`；用到才載入 | 外掛 |
| 啟動器 | launcher | 開 AI session 的程式：依角色給權限設定與開場包；本包只附 Claude Code 的（`20_shared/10_agents/claude-code/launch/`） | 開機腳本 |
| 開場包 | opening bundle | 啟動器注入 session 的開頭文字：Charter、角色該讀的規章、設定摘要、卡 | 系統提示 |
| 額度 | quota | 訂閱方案的用量上限（5 小時與 7 天兩種）；交棒、檢查點的門檻照設定 `common.quota` | 點數 |
| 原話 | user's words | 使用者當時說的話，去語助詞後存檔，不改寫成條列；規章出處引用它 | 需求摘要 |
| Now／Next／Open／Decisions | card State 欄 | 卡的狀態欄：Now 正在做、Next 下一步、Open 卡住或要人定的事、Decisions 已定的事（每行帶時刻） | 待辦 |
| 禁止清單 | denylist | `10_rulebook/denylist.json`：各角色不能做的事的單一正本；各家權限設定由它產生（`cli/denylist`） | 黑名單 |
| 缺口表 | gap table | 每家 AI 1 張：規章要求的強制手段在該家有沒有、用什麼代替（gv-15、gv-16） | 差異表 |
| Rule of Two | Rule of Two | A 讀不信任內容、B 碰私人資料、C 改檔或對外傳送；3 樣同時占的角色風險最高（authority.md 的表） | 二選規則 |
| assistant | assistant | 個人助理角色：讀寫個人區的 assistant 夾，啟動方式擱置（`60_roles/assistant.md`） | 秘書 |
| 必交 | Must | 使用者離席前講好、回來時一定要有的項目，寫在 lead 卡的 Must 段（an-07） | 必做 |
| 跨 session 訊息 | cross-session message | session 之間的 1 行通知，格式 `<卡號> <狀態>，見卡`；全文寫在卡（ex-18） | 私訊 |
| 機器規則 | machine rules | 單一機器的規則與設定（電量、shell、根目錄、排程主機），放 `20_shared/50_machines/<機器>/rules.md` 與設定 `machines.<機器>` | 主機設定 |
| 試用夾 | trial folder | `20_shared/20_work/trial/`：外來角色與新做法先在這裡試，不碰正式檔 | 沙盒 |
| 唯讀型／施工型子代理 | read-only / builder subagent | 子代理分 2 種：唯讀型只查不寫；施工型可在卡的範圍內寫檔 | 小幫手 |
