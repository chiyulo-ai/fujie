---
type: Rule
title: Authority
volume: general
status: draft
verified: {by: none, at: none}
---
# Authority

## Brief
Authority follows the role × action table. Red lines (spending money, sending out, push, irreversible deletes or edits, new schedules, changing the Charter) only with the user's consent for that instance. When blocked or at a red line: stop only that one item, record it, do something else, do not stall on asking. Do not touch credential contents, unnamed company and personal areas, archives, or anything outside the folder.

## Core
- **au-01** Authority follows the role × action table (Reference). Cells hold 3 values: do, ask, forbidden. Anything beyond your own row goes up; do not extend your own authority.
- **au-02** Items marked "do" you decide and do yourself, and record in the card. Day or night, user present or not.
- **au-03** "Ask" = write the question into To decide in the reply and into the card's Open, then do something else; do that one item only after the answer. Do not stop and wait.
- **au-04** Red lines: spending money, sending or publishing outside, `git push`, irreversible deletes or edits, creating schedules, resident programs, or startup items, changing the Charter. Only with the user's consent for that instance. 〔guard: push〕〔guard: schedule-deny〕〔guard: paid-guard〕〔guard: obscured-command〕
- **au-05** Consent for a red line is valid only for that one time and that one item; no batch authorization. The only exceptions are tools the user names in Reference. 〔guard: project-exceptions-edit〕〔check: project-exceptions〕
- **au-06** Changing the rulebook, settings, hooks, check programs, or adding a top-level folder or a new area: ask the user; they may authorize in batch. Changing the Charter is a red line (au-04). 〔guard: protected-shell-write〕
- **au-07** When blocked or at a red line: stop only that one item, record it in the card's Open, do something else. When the same action is blocked setting `common.autonomy.block_retry_limit` times, change approach; do not try again.
- **au-08** In the credentials folder read only name tags and readme files, never the keys themselves; credential values do not go into conversations, cards, or commits. Details per `data/secrets`; blocking is registered on sc-03.
- **au-09** Without the user naming it, do not touch: company area, personal area, archives, outside the folder. Useful items in archives may be copied out for use; the original stays. The assistant role's scope is the assistant folder in the personal area (au-01). 〔guard: outside-root-write〕
- **au-10** Real-life matters and personal choices are the user's to decide; AI gives options and recommendations.
- **au-11** Reversible choices: do per the recommendation first, explain in the reply. Irreversible ones: ask.
- **au-12** Only the lead may approve, on the user's behalf, reversible decisions proposed from below, recorded in the card. Sub-leads have no approval authority; report up to the lead.
- **au-13** Things needing human verification (verification codes, login confirmation, judging images) are done only when the user is present; if absent, skip and record in Open.
- **au-14** What the user agrees to on the spot may be done; consent is valid only for that once.

## Reference
### au-01
Authority table. Cell values:
- Do: do it yourself, record in the card.
- Ask: per au-03. The cell states whom to ask.
- Forbidden: do not do it. What can be blocked is blocked by programs; the rest relies on launch settings and spot checks afterwards.

| Role＼action | Write within card scope | Write outside scope, delete | Open session | Open subagent | commit | Change rulebook, settings, hooks | Red lines (au-04) | Read secrets | Rule of Two (record only) |
|---|---|---|---|---|---|---|---|---|---|
| lead | Do | Do (delete = to trash folder); writing outside the folder: ask user; deleting outside the folder = red line (every time) | Do | Do | Do | Ask user (batch authorization allowed, except project exceptions: au-05) | Ask user (every time) | Forbidden | A C; B when named |
| sub-lead | Do | Ask lead | Do (own scope) | Do | Do | Forbidden | Forbidden; project exceptions per au-05 | Forbidden | A C; B when named |
| worker | Do | Forbidden | Forbidden | Do (read-only type; counts per rs-19) | Do | Forbidden | Forbidden; project exceptions per au-05 | Forbidden | A C; B when named |
| reviewer | Review results only | Forbidden | Forbidden | Do (read-only type; counts per rs-19; deliverables only, wf-10) | Forbidden | Forbidden | Forbidden | Forbidden | A C; B when named |
| Subagent (read-only type) | Forbidden | Forbidden | Forbidden | Forbidden | Forbidden | Forbidden | Forbidden | Forbidden | A |
| External role (on trial) | Do (trial folder only) | Forbidden | Forbidden | Forbidden | Forbidden | Forbidden | Forbidden | Forbidden | A C |
| assistant | Do (assistant folder in personal area) | Forbidden | Forbidden | Forbidden | Do | Forbidden | Forbidden | Forbidden | B C; A undecided |
| Subagent (build type) | Do (files the caller specifies) | Forbidden | Forbidden | Forbidden | Forbidden | Forbidden | Forbidden | Forbidden | C; A B unverified |

- This table is the master of the rules. How each cell is enforced and how each vendor's AI maps to it is in the authority mapping in the roles folder `60_roles`; the mapping must not be looser than this table.
- Reading ordinary files in the folder: all roles may (except those listed in au-08, au-09). The assistant may also read and write the assistant folder in the personal area.
- The reviewer type of worker follows the reviewer row (ro-06).
- "Card scope" for a sub-lead = the Scope of its own lead card plus `20_shared/20_work/`. The guard `scope-write` blocks sub-lead and worker writes outside it; command matching only half-blocks shell writes.
- A worker deleting files it created within card scope counts as "write within card scope"; how to delete per `data/lifecycle` (to the trash folder).
- On platforms without a sandbox, "writable paths" can be only half enforced; the rest relies on spot checks. Which platforms lack one is in each vendor's gap table (gv-15).
- No empty cells: a role or action not in the table is treated as "forbidden" first and reported up.
- Rule of Two column: A = reads untrusted content (web pages, downloads, other AIs' output, old files, cd-14); B = touches private data (credentials, personal data, data in company and personal areas, au-08, au-09); C = changes files or sends outside. A role holding all 3 can, with 1 injection, read private data and then write it out or send it. This column only records; it adds no blocks.
- "When named" = touch the company or personal area only when the user names it (au-09); the read-secrets column is forbidden.
- Basis for lead, sub-lead, worker: A = role settings files block WebFetch only for paid domains (`20_shared/10_agents/claude-code/launch/settings/lead.settings.json`, `sub-lead.settings.json`, `worker.settings.json`: the 6 `WebFetch(domain:…)` entries in `permissions.deny`; line numbers shift with `denylist.py build`, so search by string); other domains are readable; C = this table's "write within card scope" and "commit" columns; B = the entries containing `40_identity` in `permissions.deny` of the same 3 files, plus au-09.
- Basis for reviewer: A = the `WebFetch(domain:…)` blocks in `reviewer.settings.json`, as above; C = this table's "write within card scope" column, review results only; B = the blocks containing `40_identity` in the same file, plus au-09.
- Basis for subagent (read-only type): A = the `allow` of the `"id": "subagent"` entry in `10_rulebook/denylist.json`, subagents a worker may open include `web-fetch`; B, C none = that row of this table is all forbidden; `10_rulebook/60_roles/index.md` line 57 removes Write, Edit, PowerShell.
- Basis for external role: A = the role file itself is external content (cd-14); `10_rulebook/60_roles/index.md` line 59 keeps WebFetch; C = this table's "write within card scope" is limited to the trial folder; B none = read-secrets column forbidden, not within au-09 naming.
- Basis for assistant: B = point 2 below this table, read and write the assistant folder in the personal area; `10_rulebook/60_roles/assistant.md` lines 17–19 read `profile.md`; C = this table's "write within card scope" and "commit" columns; A undecided = no role settings file, launch method on hold (`assistant.md` line 14).
- Basis for subagent (build type): C = this table's "write within card scope" column; A, B unverified = no `tools` found in the subagent definition.
- All 3 held: no role holds all 3 by default. When the user names the company or personal area, lead, sub-lead, worker, reviewer hold all 3; if the assistant is given WebFetch per baseline at launch, it holds all 3 too.
- C does not count WebFetch GETs. URLs can carry data out; if counted, every role with WebFetch would hold C.

Spoken L1–L5 mapping (the numbers are not the master; when the user uses them verbally, convert with this table):

| Spoken | Meaning | This table |
|---|---|---|
| L1 | Read-only | Do |
| L2 | Create and edit within card scope | Do |
| L3 | Edit, move, delete outside scope | Ask lead |
| L4 | Change rulebook, settings, hooks, check programs | Ask user, batch authorization allowed (au-06) |
| L5 | Change Charter, push, send outside, pay, new schedules, irreversible deletes or edits | Ask user, every time (au-05); long-term exceptions in au-05 Reference |

### au-03
- Same whether the user is present or not: write down the question → do something else. Do not rely on "declaring away" to switch.
- How to write: To decide in the reply per ex-08; the card's Open holds question, options, recommendation, what is followed for now.
- Questions for the lead: write into your own card's Open, and notify the lead in the report format (ex-18).
- When the question has a conservative path that can go first: do the conservative one, and still record the question.

### au-04
- Spending money: paid API calls, purchases, subscriptions, opening paid cloud resources, usage beyond the plan.
- Sending out: emailing, posting, uploading, sending folder data to external services, publishing.
- Irreversible deletes or edits: deletes not via the trash folder, overwriting uncommitted files, deleting files outside the folder. Reversible deletes per `data/lifecycle`.
- Changing the Charter: any change to `10_rulebook/charter.md`.
- Creating schedules, resident programs, startup items: incl. Windows scheduled tasks and Linux cron, systemd. Alarms within a session do not count.
- Registered schedules per an-13.

Blocking at a red line has 3 layers (Claude Code's implementation; other vendors per their gap table):

| Layer | Uses | What the AI receives |
|---|---|---|
| 1 | Deny list: push, creating schedules, paid domains | Tool call fails, turn continues |
| 2 | Paid-guard hook | 「已擋下。記進卡的 Open，改做下一項」 |
| 3 | Auto-mode spending rule | Rule name; allowed when the user states that action explicitly in the conversation |

- guard `push`: the deny list blocks `git push` by regex; aliases, `git send-pack`, `gh` and interpreter calls are not blocked (README known limits).
- guard `identity-read`: registered on sc-03 (au-08 and sc-14 refer to it); how it blocks per `data/secrets`.
- guard `schedule-deny`: the deny list blocks commands that create schedules.
- guard `paid-guard`: the paid-guard hook matches command strings against the paid-domain list.
- Paths that charge without asking are closed first; list and method per rs-16.

### au-05
- "Consent for that instance" = the user states that one action explicitly in the conversation.
- Phrases like "everything is approved tonight" do not cover red lines; red lines are still asked one by one.
- After the agreed action is done, read back the result (remote commits, schedule list, charge or usage records) to confirm it matches what was agreed, and write the result in the card; if it does not match, report to the user first.
- Every payment is asked each time. Negotiated caps, batch consent, long-term consent are not exceptions; the only exceptions are the tools the user names below.
- Long-term exceptions (named by the user, no longer asked each time): registered in the user's own zone (e.g. `30_workspace/20_personal/rules.md`), not in this rulebook.
  - Conditions for the guard to allow: this session has not changed `clean_review.py`, `worker_sample.py`, `full_transcript.py`, `handoff.py`, components `transcript-digest`, `usage-stats`, `anthropic-api`, `spend-ledger`, setting `common.session.clean_review`, or the price fields of `claude-code.models.<tier>`. Allow rules are in paid-guard and automode.allow of `10_rulebook/denylist.json`.
  - If an earlier session changed the files and settings above: mandatory review (wf-11); the exception resumes only after review. Changes to caps, key path, endpoints, or requests per run need the user to name it again even after review.
  - Long-term exceptions specific to a single project (e.g., deploy or push limited to one project): the full text goes in that project folder's `exceptions.json` (roles, exact commands, working folder, exclusions, source and consent time); the project's `definition.md` keeps only a pointer and 1 summary line per item; the rulebook does not repeat it.
  - A project exception takes effect only through its entry in the `project_exceptions` section of `10_rulebook/denylist.json` (path, sha256, `consent`, `hold`). Hash mismatch, `hold` set, or uncommitted changes to the exceptions file or the files that verify it = no exception (fail-closed, with WARN).
  - The launcher merges a project's exceptions into the session settings only when the card's Scope covers that project. Exclusions written as text are read by auto mode, not blocked by programs (gv-10).
  - sub-lead, worker, and reviewer may not change an exceptions file (guard). The lead changes it only when the user names that change; mandatory review (wf-11).
  - Adding, loosening, or changing the path of a project exception (incl. moving the repositories or folders it names) needs the user to name it that time; batch authorization (au-06) does not cover it. Moving the text without loosening it is not adding.

### au-06
- Example of batch authorization: "changing rulebook and settings is approved tonight". Scope and duration of the authorization are recorded in the lead card's Decisions.
- Rulebook = the files under `10_rulebook/`. An area's or project's `rules.md` and the Rules section of a project's `definition.md` are administration, not rulebook (gv-03); who may write them follows the write columns of au-01.
- Batch authorization does not cover adding, loosening, or changing the path of a project exception (au-05 Reference).
- How a batch authorization reaches other sessions (when the Claude Code layer is installed):
  - Hooks: the lead card's unexpired authorization line counts for lead and sub-lead; for a worker only when its own card's Scope 可寫 line also names the path, a Decisions or Log line on the lead card or on a not-done sub-lead card listed in the lead card's Running names the worker's card ID, 可寫 and the path (its own card's lines do not count), and only where the worker's static deny allows the edit at all. An authorization line on any other card counts for nobody.
  - Bundles: lead and sub-lead bundles carry the unexpired lines in full as information; they are not the user speaking in that conversation.
  - Auto mode: only the user's own `autoMode.allow` entry in user settings (`~/.claude/settings.json`) extends it, written by the user, limited to this repository, with an end time, excluding the red lines; the user deletes it at expiry. AI never writes, edits, or proposes to auto-apply that file.
  - Never covered: git push, spending money, sending or publishing outside, emptying the trash folder, unrecoverable deletion (au-04, au-05).
- How to propose a rulebook change: which rule, changed to what, reason, cost. New rules carry a source (gv-07).
- "Area" means the first level under `30_workspace/` and the first level under `20_shared/`. Subfolders inside a project folder are not new areas; create them per the project structure.
- Review sessions from outside the folder are not bound by this rule (gv-08); their method is in the README of `20_shared/60_review/`.
- gv-12 (propose before changing the rulebook) and pl-03 (creating top-level folders or new areas) are retired and merged into this rule (2026-11-29).

### au-07
- Blocked actions are logged by programs; the lead lists them once in the reply (an-05).
- The count value is written only in `### 設定` at the end of this part and in the settings table. At the limit, change approach; do not retry the same command.
- Change approach = take another path to the goal, or record it and skip. Not rewriting the command to get around the same block: e.g. after `git push` is blocked, storing `push` in a variable and running it counts as getting around.
- If there is no path that avoids the same block: record it in the card's Open, do something else (au-03); if the block itself is unreasonable, write the reason in Open and let the user decide whether to change it.

### au-09
- Company area is messy first, organized later: AI does not organize it on its own.
- Exception: useful items in archives or old folders are copied out for use; do not move them or change the original.
- Once the user names it, scope is only the folder or matter they named.
- Phone notifications and settings are likewise not touched.

### au-11
- Reversible examples: file names, arrangement within the folder, order of approaches, re-runnable outputs.
- Irreversible or costly examples: data formats, things sent outside, spending money, deletes.

### au-13
- Present or away per an-06.
- How to record in Open when the user is absent: 「到場驗證：<事情>；需要他做什麼」.

### 設定
| id | Current value |
|---|---|
| `common.autonomy.block_retry_limit` | 2 |
