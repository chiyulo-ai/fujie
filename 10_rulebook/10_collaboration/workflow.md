---
type: Rule
title: Workflow
volume: collaboration
status: draft
verified: {by: none, at: none}
---
# Workflow

## Brief
One matter, one card: goal, done conditions, scope, which rulebook parts to read.
Choose the approach for new things by size; start only once agreed; done comes with evidence; doing and reviewing are separate.
Hard-to-reverse designs: inventory scope first, then hold a council; councils must deliver alternatives.

## Core
- **wf-01** 1 task card per independently acceptable matter; 1 project card per project and subproject; 1 lead card each for the lead and every sub-lead. Cards are created only through the numbering tool.
- **wf-02** A card must have Goal, Done when, Scope, State; front matter states which rulebook parts to read. Format per Reference. 〔check: card-schema〕
- **wf-04** Work longer than setting `common.session.long_step_minutes` first gets a card with the owning session written on it; without a card it has not started.
- **wf-05** Start only once agreed. Choose the approach for new things by size (Reference); write no product code before it is settled.
- **wf-06** The AI proposes the size with reasons; the user may change it. Small things are agreed in text, no menu.
- **wf-07** Only technical points that must be tried to be known get time-boxed experiment code first, deleted once settled. No "tweak while watching the screen".
- **wf-08** Do only the card's scope. Problems noticed along the way are recorded and reported, not fixed in passing. 〔check: scope-write〕
- **wf-09** Claiming done requires evidence: commit, test command and result, or deliverable path. Without evidence it is not done. 〔check: evidence〕
- **wf-10** Doing and reviewing are separate: the reviewer is a different session from the author, has not seen the process, and looks only at done conditions and the actual output. 1 reviewer as a rule.
- **wf-11** Cards touching the rulebook, settings, the deny list, the launcher, or hooks must be reviewed; others by the lead's risk judgment. For completion reports the lead personally looks at at least 1 actual output. The lead does not edit another role's Result; a wrong Result goes back with `card.py reject`. 〔check: review-required〕
- **wf-12** Review only lists problems; the author fixes them, nobody redoes the work; style issues are only recorded. "Return" names only the review → doing change (wf-02).
- **wf-13** Hard-to-reverse designs (rulebook, architecture, data formats): inventory scope first, then hold a council; levels and gates per Reference. Others per wf-10, wf-11.
- **wf-15** Every council designer delivers alternatives. Independence comes from different inputs. No multi-round debate by default; peer critique only 1 round, when the user names it or at level 4.
- **wf-16** Council members do not review frameworks they wrote. The card records who read what; the user's approval counts only for sections they actually read.
- **wf-17** Which level: if the user names one, follow it; otherwise the lead judges and writes 1 line of reasons on the card.
- **wf-18** When the user is present, give a 1-page skeleton first; write no details before getting their reply on scope.
- **wf-19** Task cards' done conditions cite the project definition's numbers; every done condition in the project definition is covered by at least 1 card.
- **wf-20** When a report is partial, blocked, or failed, the lead opens 1 separate read-only check card that turn, to check whether the problem holds and whether there is an alternative; it does not wait for the user. Several such reports in the same turn share 1 check card. Only once per problem. Method per Reference. 〔guard: stop-gate〕
- **wf-21** A project moves through the project stages in Reference, from idea to sharing outside; each stage has an entry, outputs, and who approves. Changing the project definition's `status`, closing included, needs the user's approval.
- **wf-22** Medium or large cards, and cards whose Done when is not detailed (setting `common.card.plan_trigger`): the same worker first writes a plan into the card, then continues without waiting. Hard-to-reverse designs are planned separately and built only after review (wf-13). Small cards get no plan. Method per Reference.

## Reference
### wf-01
| Card | Location | Count |
|---|---|---|
| Lead card | `20_shared/20_work/cards/`, short name starting with `lead` | 1 for the lead; 1 per sub-lead |
| Project card | `card.md` in the project folder | 1 per project and subproject |
| Task card | `20_shared/20_work/cards/<id>_<short name>.md` | 1 per independently acceptable matter |

- Finished cards are not deleted.
- Things the user mentions in passing, not yet on a card: record in the lead card's Notes or to-do; the lead reads them once at takeover.
- Things to tell the lead: write into the card's Log or Open, or send a cross-session message. `20_shared/20_work/inbox.md` is only the merge-back list for lessons and long-term decisions (gv-11), not an inbox.
- The numbering tool takes a serial number and locks the file: several sessions creating cards at once do not collide. No hand-picked numbers, no hand-made files.
- The prefix shows the role that works the card (setting `common.card.role_prefix`): W worker, S sub-lead, M lead. Numbers form one sequence across all prefixes. Old cards keep their machine prefix (L, X) and number.
- Card numbers are only serial numbers, not indicating project or order. Cards created on two machines before syncing can collide; create cards on one machine at a time.
- Numbering format is checked together by `card-schema`.
- wf-03 (cards only through the numbering tool) is retired and merged into this rule (2026-12-03).

### wf-02
Card format:
```markdown
---
type: Card
id: W0001                 # given by the numbering tool; prefix per role
title: <1 sentence>
kind: task                # lead｜project｜task
status: todo              # todo｜doing｜blocked｜review｜done｜cancel
drive: auto               # auto = drives itself｜wait = waits for the user
owner: <owning session name; empty if unclaimed>
previous: <predecessor session name on handoff standby; empty if none>
tier: strong/medium       # tier/effort
rules: [engineering/code] # rulebook parts to read (Core given)
rules_ref: []             # parts given with Reference
created: 2026-11-22
---
## Goal
## Done when
## Scope
## State
- Now:
- Next:
- Waiting:
- Open:
- Running:
- Notes:
## Decisions
## Log
## Result
```
- Done when: checkable conditions, 1 per line, stating how to verify.
- Scope: which folders and files may be touched; what is not done.
- How and when to write State per ct-02 to ct-04. Decisions and Log are append-only (cleanup per ct-02); each line starts with `YYYY-MM-DD HH:mm`.
- How to write `rules`: `<volume>/<part>`, volume name without its number (e.g. `engineering/frontend`). Task cards always have a `rules` field; write `[]` if there is nothing to read.
- Check `card-schema`: front-matter fields complete and values within the enums; `id` unique and in numbering format; Goal, Done when, Scope, State all present; all 6 State items present, line count within setting `common.card.state_max_lines`; every Decisions and Log line starts with a time; parts named in `rules` exist.

Who changes status. This table is the only definition of allowed moves; command syntax per `20_shared/30_tools/cli/card/README.md`:

| Change | Who | Via | Does |
|---|---|---|---|
| todo → doing | The session taking it | `set`, `do` | `card.py set <id> --status doing --owner <self> --apply` |
| doing → review | Author (worker) | `set`, `do` | Write Result first (evidence per wf-09), then set `review`, send 1 line to the dispatching lead or sub-lead (ex-18) |
| review → done | Dispatching lead or sub-lead, not the card's owner | `accept` only | Read the review result file; not reviewing: `accept --no-review "<reason>"`, Log records 不審收件 (wf-11); close that worker's session |
| review → doing | Dispatching lead or sub-lead, not the card's owner | `reject` only | Review has items to fix: return to the original author or open a new worker; which one per setting `common.session.cold_resume` |
| todo, doing, review → blocked | Owning session | `set`, `do` | Per an-03; the card tool auto-generates a check-card draft (wf-20) |
| blocked → doing | Owning session | `set`, `do` | What it waited for has arrived; empty State Waiting |
| blocked → todo | Dispatching lead or sub-lead | `set`, `do` | Release the owner and requeue |
| todo, doing, review, blocked → cancel | Dispatching lead or sub-lead | `set`, `do` | Dropped, not done: `--status cancel --reason "<reason>"` (required); the tool writes `取消 <old>→cancel：<reason>` to Log. cancel is closed like done; leaving it needs `--force` (S-1). On task cards the tool refuses `AI_ROLE` worker, reviewer, baseline (mistake guard, like self-close) |
| Outside the table (incl. done, cancel → any) | Lead or sub-lead, not the card's owner | `set`, `do` with `--force "<reason>"` | The tool writes the reason to Log; never reaches done |
| review → done, blocked on a sub-lead's card (kind `lead`) | The upper lead that opened the sub-lead, not the sub-lead | `set`, `do` | Sub-lead writes its summary and sets `review`; upper lead closes the card and the session (`60_roles/lead.md` When to open a sub-lead) |
| Any move on kind `lead`, `project` | The card's own session | `set`, `do` | Not checked |

- Self-accept gate: a caller whose `AI_SESSION` equals the card's `owner` cannot run `accept`, `reject`, or `--force`. For kinds other than `lead`, `project`, `set` and `do` never reach done, including with `--force` or an old status outside the enum; done comes only through `accept`. `AI_ROLE` is only an aid.
- Verify gate: a card's optional front-matter `verify: <1 command>` runs once from the repo root, without a shell. At doing → review it only warns. Before any move to done (`accept`, `set`/`do --status done`), a non-zero exit or a command that cannot run refuses and prints the last 20 output lines; status is not changed. With `--apply` the refusal is written back for retry: the card's Open gets `〔verify 失敗 #n（HH:mm，<exit>）：<last 20 lines joined by ｜>〕` (replacing the previous one, cut to the Open limit) and Log gets `verify 失敗 #n`; n counts those Log lines. From the 3rd failure on the same card the tool prints the turn-blocked command (WARN, not applied). `--skip-verify "<reason>"` passes without running it and writes the reason to Log.
- Checklist against cards: `card.py board <checklist.md>` (read-only) compares a GFM task list's ticks with card status and lists the drift; the tracked card is the card ID after the last `｜` of the line.
- Not gated: empty `AI_SESSION` (the user's own terminal, tests, check). Subagents opened by a lead inherit `AI_ROLE=lead` and `AI_SESSION` (measured), so the gate cannot stop them; check `card-moves` (WARN) finds them afterwards. The gate prevents misuse, not deliberate bypass (`accept --as` is self-reported).
- A sub-lead accepts only cards it dispatched: if the card carries a dispatcher field, the tool compares it; otherwise not blocked, left to `card-moves`.
- Closing a worker's session: `20_shared/30_tools/cli/session-stop/session_stop.py`. It finds only Claude Code processes; for any other agent it prints SKIP 「非 Claude agent 請手動關」 and the closer ends that process by hand.
- `card.py`'s `SET_MOVES`, `FLOW_MOVES`, `FREE_KINDS` implement this table; a test parses the Change and Via columns and compares them (`20_shared/30_tools/cli/card/tests/test_state.py`). `card.py stats` counts forced moves, no-review accepts, and returns without a review file.
- todo → doing is a worker's first step, within 10 minutes of launch: the stop gate blocks a worker from ending its turn while its own card is `todo` (an-14 rule 9t); a worker card still `todo` 10 minutes after launch is reopened from the card once by the watch, with a Log line on the worker card and the lead card (an-12 point 3).
- doing → todo (a worker giving a card back) is not in the table: use `--force` for now. When `card.py stats` shows exceptions above 30%, turn the most common one into a table row or a named command.

- The reviewer does not change the card; it writes only the review result file. What the watch checks: an-12 Reference.
- Original author or new worker: if the author's last turn is older than `idle_minutes` of setting `common.session.cold_resume` (cache expired) and its conversation exceeds `min_context_tokens`, open a new worker that reads the card; otherwise return to the original author. Basis: past the cache lifetime the next request recomputes the full input (https://code.claude.com/docs/en/prompt-caching#cache-lifetime); the official docs give no resume-versus-new cost comparison, so the threshold is an estimate.
- Closing worker and reviewer sessions: `card.py accept` at review → done is the main path; the daily wrap-up (ct-16 Reference) only closes those it missed.

### wf-04
- Current value: `common.session.long_step_minutes` = 10 minutes.
- Very short things (checking 1 file, answering 1 question) need no card.

### wf-05
| Size | Criteria | Default approach | Output |
|---|---|---|---|
| Small | Within half a day; 3 decisions or fewer; no screens to look at | Text: AI replies "do it this way: …" or lists 1–3 questions with recommendations; act once the user replies | Conversation record; add to an existing project's definition when needed |
| Normal | Has screens or several outputs; within a few days; 4–10 decisions | Clarify in text → single-page menu (rules + screens + questions + trade-offs) | `definition.md`, settled screens |
| Large | Several components; long-lived; dozens of rules | Clarify in text → chaptered menu, settled chapter by chapter | The above + `spec.json`, reference material, assessment verdict |
| Large with subprojects | Can be split into separately accepted parts | First settle the parent's definition and subproject list; each subproject then follows its own size | 1 definition each for parent and children |
| Change to an existing project | Purpose and scope unchanged | 1 change proposal | Merged back into the definition when done |
- Assessment verdict (Large, and the parent of Large with subprojects): `definition.md` field `assessment` is `go｜needs-clarification｜kill` plus 1 line of reason; only `go` counts as settled; `kill` closes the card with that reason.

- Order: idea → clarify in text (what problem, for whom, where used, what not done) → menu → user replies, possibly several rounds → settled → split into cards and build → polish by actual use.
- Menu page rules per `domains/menu-page`; project definition format per the project definition template.
- When the direction has 2 or more truly different solutions: the first round gives 3 menu versions, 1 marked recommended.
- Question-by-question probing (1 question at a time, with a suggested answer) is not the default: only for the 1–2 least certain menu questions, when the user asks for it.
- Spending money or large projects add 1 decision sheet: cost, worst case, cost of not doing it.
- Steps are written in skill `new-project`.

### wf-06
- Menus over 1 page: over 10 questions are split into chapters, 1 index page plus 1 page per chapter; send only 1–2 chapters per round; later chapters only after earlier ones are settled; settled chapters are not resent.

### wf-07
- Experiment code goes in the project folder's temp location, with a deadline on the card; once settled, to the trash folder per `data/lifecycle`.

### wf-08
- During planning, no side work that was not asked for.
- Report it under "Deviations" or open another card (ex-18).
- Matching rules when writing code per `engineering/code`.

### wf-09
- Lesson 2026-11-21: done conditions were not checked item by item before handoff and close, and State was not updated; before handoff and close, check Done when item by item and update State.
- Lesson 2026-11-21: first-round reviews rejected work for missed scope scans and processes left open at wrap-up; workers run the card's verification before delivering, and check processes and scratch at wrap-up.
- Evidence, whichever applies: commit hash; test command and pass count; full path of the deliverable.
- Claims of read-only or of not touching somewhere likewise need a rerunnable verification (`engineering/testing`).
- Do not re-verify things that already have evidence.
- Check `evidence`: cards with `status` `review` or `done` have a non-empty Result containing at least 1 of: commit hash, test result, or an existing path.

### wf-10
- Reviewer type and authority per ro-06.
- Review result file: `20_shared/20_work/cards/reviews/<card ID>.md` (unless the card specifies otherwise). The reviewer's opening bundle carries only the card's Goal, Done when, Scope, Result. When `launch.py` opens a reviewer, the first sentence states this path.
- The reviewer writes results into the review result file, format per ex-18; the dispatcher writes a 1-line conclusion and the result file path into the card's Log.
- The reviewer does not commit (au-01); the lead commits the review result file together with the card at accept.
- The review result file names the commit it reviewed; commits to the card's deliverables after it get a diff-only re-review before accept (https://claude.dev/blog/solving-code-review-at-anthropic/).
- At most 3 review rounds per card (this framework's own cap; the source only suggests rethinking the approach after 3 rounds); still `blocking` after round 3: no round 4, the lead decides or puts it in Open for the user (https://claude.dev/blog/solving-code-review-at-anthropic/).

### wf-11
- Mandatory review scope per Core; `10_rulebook/` includes the settings (`10_rulebook/50_settings/`) and the deny list (`10_rulebook/denylist.json`).
- High-risk examples: hard to reverse, touching several projects, touching data formats.
- Cards not reviewed: the dispatcher writes 1 line of reasons in the card's Log.

### wf-13
Council gates:

| Gate | Who | Reads | Delivers |
|---|---|---|---|
| G0 scope inventory | 1 person, `strong` tier | Only the user's words and the source files' directories and headings. No summaries | Scope list; whether each of the summarizer's definitions traces to the user's words |
| G1 divergence | Subagents of different tiers, each with a different phrasing | Generic questions, no private data | Terms and possible failure cases, compiled into a 30–60 item checklist |
| G2 design | 1–2 people, `frontier` tier | User's words, source files, G0, G1 | Page 1 shows "covered and not covered"; top 3 decisions each with 2 or more options; 1 alternative framework split differently |
| G3 review against the user's words | 1 person, ideally another vendor's model | Reads only the user's words and source files, then the output | Scope list checked item by item; user's words compared sentence by sentence; 5 most likely failure causes |
| G4 council | The dispatching lead; if it wrote the framework, someone else | All outputs; on disputes, go back to the source files | Agreements, disagreements, points raised by only one side, rejected options and reasons |
| G5 skeleton to the user first | When the user is present | 1 page: scope table + contents + options for the 3 big decisions | Whether scope is right. No details before the reply |

Levels and cost (doing it once = 1; estimate, not measured):

| Level | Used for | Gates | About |
|---|---|---|---|
| 1 | Small, reversible | Author self-checks against a G0 list | 1.05 |
| 2 | Normal design | Lean G0 + G2 single designer with alternatives + G3 | 1.5 |
| 3 | Hard to reverse: rulebook, architecture, data formats | G0 + G1 + G2 single designer + a 2nd person writing only an alternative framework + G3 + G4; add G5 if the user is present | 2.3 |
| 4 | System-level, named by the user | Level 3, with G2 as 2 full designs and G3 by another vendor | 3.1 |

- Default level for normal design per setting `common.council.default_level`.
- Until there is a second vendor, level 4's G3 uses a `strong` reviewer who has not seen the process.
- The extra weight falls only on "settling scope and design"; building is reviewed per wf-11. Overall cost must not become 3–5×.
- How to downgrade when quota is low per rs-11.

### wf-15
- Alternatives are written by people given different material or different models; the same person pretending to object is weak.
- At least 1 starts from the source files; at least 1 does not read the summarizer's summary. Switching models or vendors is a plus.
- How G1 divergence works: ask 3 vendors the same question, 2 phrasings each (list the scope; assume it failed after 3 months, why). Returned terms and cases are compiled and deduplicated by `light` tier; `strong` tier checks the output against the checklist, marking each item "covered, not covered, not applicable". Items that appear only once are not dropped.
- Each designer also delivers 1 premortem: assume the plan has failed, write the most likely cause.
- Limits on external models per rs-15.

### wf-16
- Questions for the user to decide go in a single list; do not write "later discussion will resolve it".
- The next time it is shown to the user, put the original definition table back on page 1.

### wf-19
- The project definition's Done are acceptance conditions approved by the user (D1, D2…); Rules are the project's own rules (R1, R2…).
- A task card's Done when cites numbers like "D2, R5", plus the shared thresholds of the engineering volume.
- For single matters without a project definition, done conditions are written directly on the card.

### wf-20
- Triggers: `card.py accept` receiving a card whose Result first line is partial, blocked, failed; `card.py set|do --status blocked`. The tool writes a draft `20_shared/20_work/scratch/check-drafts/<card ID>-<key>.md`, marks the original card's front matter `checked_by: pending#<key>`, and prints the dispatch command.
- The lead dispatches with the printed command: `python 20_shared/30_tools/cli/card/card.py dispatch --from <draft> --title "檢查 <卡號>：問題是否成立" --short <short name> --tier strong/medium --checks <card ID> --apply`. After the card is created, the original card becomes `checked_by: <check card ID>#<key>`.
- If missed: `python 20_shared/30_tools/cli/card/card.py checks <lead card> --apply` lists cards on the lead card's Running and cards with the pending mark, and writes the missing drafts; stop_gate rule 4b blocks once (an-14).
- Same problem: key = first 8 chars of sha1(card ID + problem text). Problem text is the Result first line (minus HH:mm); if absent, for status blocked, from Open. If the key matches and a check card exists, `dispatch --checks` refuses (exit code 1). Changed problem text counts as a new problem.
- Exception: when the cause is the lead's own error (e.g. a Scope the lead wrote wrong), the lead writes 1 Log line with the reason on its own lead card instead of opening a check card.
- Check card template `20_shared/30_tools/cli/card/check_template.md`: Done when (a) reproduce or disprove the problem (b) at least 1 alternative and its cell in au-01 (c) conclusion, 1 of 3: does not hold, continue the original card｜holds, with an alternative｜holds, no solution; Scope read-only. If the alternative hits a red line or needs human verification, the conclusion is "holds, solvable, pending the user", into Open.
- Not retroactive: old cards from before launch are not scanned. Triggers for blocks reaching the limit (blocked.log) and check marks for Must items are not done yet.

### wf-21
Project stages (glossary: project stage; not "lifecycle", which is `data/lifecycle`):

| Stage | Entry | Outputs | Rules | Who approves |
|---|---|---|---|---|
| Idea | The user says they want to make something | `<project>/docs/menu/00_idea.md` | skill `new-project` step 1 | — |
| Size | Idea saved | Size with 1 line of reasons | wf-05, wf-06 | AI proposes; the user may change it |
| Definition settled | The user says 「定案」 | `definition.md`, project card `card.md`, README; `spec.json` if needed | wf-05, wf-18; `new-project` step 10 | User |
| Cards and build | Definition settled | Task cards covering every D | wf-01, wf-19, wf-22 | Lead, per card (wf-10, wf-11) |
| Run and change | First version in use | `changes/<name>.md` change proposal, merged back into the definition | wf-05 Reference, dl-12 | User, when purpose or scope changes |
| Closing | Every Done item passes | The 3 actions below | `new-project` step 15 | User |
| Archive | The project is no longer used | Moved to `90_archive/`, 1 line in its README | lc-15 | User |
| Share outside | The user asks to share | One-way export copy with LICENSE, README, CHANGELOG | dl-15, dl-17, dl-18 | User, per instance |

- Closing, 3 checkable actions: `definition.md` front matter `status: done`; the project card set to done; the project README gets 1 line of current state (date, last version, where the outputs are). Verification per `new-project` step 15.
- The table links existing rules and does not restate them; each stage's details stay in the rule it cites.
- Moving closed cards: a card setting for the move limit, value set by the lead; not part of this rule.

### wf-22
- Trigger, any 1 of: Done when has at least `done_items_min` lines of setting `common.card.plan_trigger`; a Done when line lacks how to verify (wf-02 Reference); the card names deliverables in 2 or more folders.
- Where the plan goes, in the first batch of tool calls after setting doing: State Next lists the steps in order, each with the Done when item it serves and how it is verified; State Open lists risks and assumptions; State Notes lists candidates or verification directions. No new card section; length within setting `common.card.state_field_max_chars`.
- Continue in the same session right after writing; do not wait for approval. The lead sees the plan at review; plan problems are review items (wf-12).
- Separate plan: only for hard-to-reverse designs (rulebook structure, architecture, data formats), per wf-13; the build card starts only after that plan passes review.
- Small cards (below the trigger): no plan; start directly.
- (Claude Code layer) Workers do not use Claude Code plan mode: edits stay blocked until approval, so an unattended worker stalls (https://code.claude.com/docs/en/permission-modes#analyze-before-you-edit-with-plan-mode); agent-team teammates in plan mode use about 7× the tokens (https://code.claude.com/docs/en/costs#manage-agent-team-costs). A separate planner session reads the bundle and card again as fresh input; the docs give no cost comparison of a separate planner session against same-session planning. Other agents: an unattended worker writes its plan into the card (wf-22), never in a mode that blocks edits.

### 設定
| id | Current value |
|---|---|
| `common.session.long_step_minutes` | 10 |
| `common.session.cold_resume` | 60 minutes; 60000 tokens |
| `common.card.plan_trigger` | Done when 4 lines or more |
| `common.card.state_field_max_chars` | Now 300, Next 600, Waiting 300, Open 1000, Running 300, Notes 1000 |
| `common.card.state_max_lines` | 15 |
| `common.council.default_level` | 2 |
