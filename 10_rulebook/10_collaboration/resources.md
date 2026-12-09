---
type: Rule
title: Resources
volume: collaboration
status: draft
verified: {by: none, at: none}
---
# Resources

## Brief
Write model tiers, not model names, "or equivalent"; enough is enough. Check the quota verdict before dispatching, and follow it.
By default the 5-hour quota runs to stop and work resumes after reset. When quota is low, councils are downgraded, not cancelled.
Near the threshold, work may go to another vendor's equivalent tier. Heavy reading and divergence go to subagents.

## Core
- **rs-01** Models are written only as tier (setting `common.models.tiers`) and effort, not model names. 〔check: no-model-names〕
- **rs-02** Default tiers per setting `common.models.role_tiers`; the lead per `common.models.lead_rotation`. Workers and reviewers do not use `frontier`; sub-leads need the user to specify it. A card may specify lower; going higher needs the lead's agreement, and for the lead itself the user must ask.
- **rs-03** Do not change model or effort mid-session; change at handoff.
- **rs-04** Before each dispatch, the lead checks the quota verdict and follows it.
- **rs-05** 5-hour quota at setting `common.quota.five_hour_stop_new_workers`: open no new workers; running ones continue.
- **rs-06** 5-hour quota at setting `common.quota.five_hour_checkpoint`: all sessions first write State and commit. 〔guard: stop-gate〕
- **rs-07** No finish-only by default: stop at setting `common.quota.five_hour_stop`, resume after reset; finish-only for the current period only when the user asks, taking no new work; not a pause (an-10). 〔guard: stop-gate〕
- **rs-08** 7-day quota at setting `common.quota.seven_day_downgrade` with reset still far off: new sessions use `strong`, effort unchanged; running ones switch at their next handoff; with only the last day left, keep using `frontier`. Roles in the setting's `exempt_roles` (the lead) are not downgraded.
- **rs-09** Quota unreadable or reading stale: workers at most setting `common.quota.unknown_max_workers`, noted in 1 line in the reply.
- **rs-10** No fixed cap on concurrent workers; the quota verdict decides.
- **rs-11** When quota is low, councils are downgraded, not cancelled (Reference); levels 3 and 4 are not started when quota is tight.
- **rs-12** Near the threshold, work may go to another vendor's equivalent tier (conditions per Reference); carry only the card; acceptance is done here.
- **rs-13** Use subagents for looking things up, reading many files, and short tasks needing no user involvement (tier per Reference); open a session for long work, work needing its own card, or work the user will talk to directly.
- **rs-14** Save quota: large files and long output go to subagents, or read only the lines needed; write long output to files; do not use a model for what a program can do; record findings in the card; do not spin idle to keep the cache. 〔guard: unused-tools〕
- **rs-15** External models (optional) do breadth only, no conclusions, no votes; questions carry no user's words, paths, or project names.
- **rs-16** Do not use paid usage beyond the plan; paths that charge without asking are closed per setting `common.quota.paid_paths`.
- **rs-17** Each card records quota readings at start and finish.
- **rs-18** Nightly caps on 7-day usage and lead calls per setting `common.quota.nightly_seven_day_budget`.
- **rs-19** Workers and reviewers send reading large files, searching, and sorting to `standard` or lower subagents first; same-tier subagents only within the cap of setting `common.session.subagent_quota`, never a higher tier; every dispatch states `model`. A reviewer's subagents get only the deliverables, never the worker's process (wf-10).

## Reference
### rs-01
| Tier | Definition | Typical work |
|---|---|---|
| `frontier` | The vendor's strongest reasoning | lead, rulebook and architecture design, council chief reviewer |
| `strong` | Completes multi-step engineering work independently | sub-lead, general workers, review |
| `standard` | Executes correctly when specs are clear | Mechanical file edits, format conversion, running checks |
| `light` | Cheap, fast, high volume | Classification, summaries, tidying the user's words, divergence |

- Notation: `<tier>/<effort>`, e.g. `strong/medium`. Effort is a separate axis; each vendor's names are mapped in its sub-table.
- Mapping tables: 1 cross-vendor overview (setting `common.models.tiers`, file in `10_rulebook/50_settings/common/`); 1 sub-table per vendor (model names, prices, in-plan limits, date verified).
- "Or equivalent" = other models in the same row of the mapping table.
- Changing models changes only 1 row of the mapping table; rulebook, role files, cards stay unchanged. The launcher reads model names from the sub-table, not hard-coded.
- Check `no-model-names`: any string from the mapping table's "model name" column appearing in the rulebook, role files, or cards is reported as an error. The model-name list is generated from the sub-tables, not written in the check program.

### rs-02
Current values (`common.models.role_tiers`; lead is `common.models.lead_rotation`):

| Role | Tier/effort | Notes |
|---|---|---|
| lead | Per setting `common.models.lead_rotation` | The launcher picks automatically by term count; `launch.py lead --dry-run` prints tier and basis; rs-08 does not downgrade the lead: `exempt_roles` of setting `common.quota.seven_day_downgrade` lists it |
| Council chief reviewer | `frontier/high` | 7-day quota at the rs-08 threshold: new ones use `strong/high` |
| sub-lead | `strong/medium` | Every sub-lead, whatever the scope; a higher tier or effort only on the user's explicit order recorded in that card's Decisions. No `frontier`; opened as such only if the sub-lead card's Decisions has "YYYY-MM-DD HH:mm 使用者指明：sub-lead 用 frontier"; the launcher blocks otherwise. After opening as `frontier`, when the 7-day quota reaches the rs-08 threshold or `frontier` nears its in-plan cap (setting `common.quota.frontier_near_cap`): new ones use `strong/medium` |
| worker, reviewer | `strong/medium` | No `frontier`, not raised even if the card is marked hard; the launcher blocks (`BANNED_TIERS` in `launch.py`) |
| Heavy file reading, search | `strong/low` or `standard` | |
| Mechanical work | `standard` | `strong` when specs are unclear |
| High-volume short text | `light` | Tidying the user's words, classification, dedup after divergence |


### rs-03
- Reason: changing model or effort invalidates the conversation cache, and the whole conversation is reread.

### rs-04
- Quota readings appear only in the status line: the status-line program saves them (`20_shared/20_work/usage/quota.json`); a per-turn hook attaches 1 line: time, date, 5-hour and 7-day used percentages and reset times.
- The verdict tool reads the quota file and outputs which row applies right now (rs-05 to rs-09).
- Opening N sessions at once consumes roughly N times the quota.

### rs-05
Quota thresholds (current values; master in settings):

| Situation | Action | Setting id | Value |
|---|---|---|---|
| 5-hour at 85% | Open no new workers | `common.quota.five_hour_stop_new_workers` | 85 |
| 5-hour at 90% | All sessions first write State and commit | `common.quota.five_hour_checkpoint` | 90 |
| After that (default) | No finish-only; stop at 99%, resume after reset | `common.quota.five_hour_stop`, `common.quota.five_hour_mode` | 99; `run_to_stop` |
| After that (user asked for finish-only) | Finish current work, take no new work; resumes after reset without a start word | Lead card Decisions line (rs-07); setting unchanged | |
| 7-day at 80%, more than 24 hours to reset | New sessions use `strong` | `common.quota.seven_day_downgrade` | 80; 24 hours |
| 7-day at 80%, only the last day left | Keep using `frontier` | Same as above | |
| Quota unreadable, or reading not updated for over 15 minutes | At most 2 workers, noted in the reply | `common.quota.unknown_max_workers`, `common.quota.reading_stale_minutes` | 2; 15 |
| Night period 7-day up 8 points from the start, or lead calls reach 200 | Open no new workers; running ones finish; the lead only receives | `common.quota.nightly_seven_day_budget` | 8; 200 |

- A stale reading excludes this case: all sessions stopped and the quota file's `resets_at` has passed; treat the reset as done (an-12).
- Currently AI-reviewed: the lead opening a worker reads the quota first. For the program approach see "Optional program checks".
- Council scope inventory and review of the user's words are not covered by "open no new workers": use subagents instead (rs-11).
- A successor is not a new worker: handoff at the threshold proceeds as usual (ct-07).

### rs-07
- Stop = send no new requests; State was already written at rs-06. After reset, auto-continue and the stop gate take over (an-12 table, an-14).
- If the user said pause, per an-10: a reset does not count as start.
- While waiting for reset, write it in Waiting (waiting for quota reset｜reset time).
- When the user asks for finish-only: the lead writes it into the lead card's Decisions, valid only for the current period. Do not change setting `common.quota.five_hour_mode` (changing settings requires asking the user, au-06).

### rs-08
- "Reset still far off" = more than the hours in `common.quota.seven_day_downgrade` until the 7-day quota reset.
- Implementation: when opening a lead or sub-lead, `launch.py` skips roles in `exempt_roles` (prints `rs-08：lead 不降級`), else reads `common.quota.seven_day_downgrade`, `seven_day_last_day`, and `20_shared/20_work/usage/quota.json`; no downgrade if the reading is unknown; `--dry-run` prints the verdict.
- Running sub-leads do not switch mid-way (rs-03; the lead is exempt per `exempt_roles`): at the next handoff they switch to the downgraded tier in the rs-02 table (tier to `strong`, effort unchanged).
- "More than 24 hours to reset" is a conversion of "before Friday", assuming the 7-day quota resets on Saturday; if the reset day differs, follow the user's words "before Friday". The assumption is unverified.

### rs-11
| Quota | Action |
|---|---|
| 5-hour below `five_hour_stop_new_workers` | By level (wf-13) |
| 5-hour between `five_hour_stop_new_workers` and `five_hour_checkpoint`, or 7-day in downgrade | Minimal version (about 1.3): lean G0, scope table and alternatives in the draft, G3. All at `strong` or below; G0, G3 via subagents |
| 5-hour at or above `five_hour_checkpoint` | Write G0 and G3 as cards, first thing next period. No building before review is done |

- Levels 3 and 4: wait for reset, or use another vendor.

### rs-12
Rules set first; enabled only when there is a second vendor subscription. Conditions per setting `common.quota.switch_vendor`, currently all of:
1. This vendor's 5-hour at 90% or more with over 60 minutes to reset; or 7-day at 90% or more with over 1 day to reset.
2. A card with clear specs is at hand.
3. The other vendor is logged in with a subscription account (not an API key), smoke-tested, quota readable.
4. The user asked that this period be taken over by another vendor; if not, wait for reset per rs-07.

| May dispatch out | Do not dispatch |
|---|---|
| `strong`, `standard` work with clear done conditions | lead, cross-card direction decisions |
| Tests, mechanical file edits, format conversion | Changing rulebook, settings, launcher |
| Data gathering, document comparison | Anything touching credentials or payment |
| Second-opinion review | Editing the same files as this side at the same time |

- When dispatching, change the card's `owner` to that vendor; change back when done. That vendor's changes go on a separate branch or in a separate folder.
- If acceptance fails, reopen the card; do not let that vendor retry a second time on its own.

### rs-13
- "Short" per setting `common.session.subagent_max_minutes`.
- Open unrelated tasks at the same time; do not finish one before starting the next.
- Subagent reports are short: conclusion, evidence, what was not done (ex-18). Long content goes to a file.
- Subagent tier defaults per setting `common.models.role_tiers`; when a worker judges a task simple (reading files, looking things up), it may open a lower-tier subagent itself (counts per rs-19), limited to the types the `subagent` entry of `10_rulebook/denylist.json` allows (Explore, Plan, claude-code-guide, web-fetch); mechanical edits stay in the worker or go to a script. The worker's own tier is unchanged.
- A whole card goes to a worker, not a subagent: anything that edits files, commits, goes to review, or runs past setting `common.session.subagent_max_minutes`. Inside a card, the lead or worker uses read-only subagents for: checking facts and fetching pages, reading many files into a summary, merging several reports into one, spot-checking evidence. The caller writes the subagent's conclusion into its own card; a subagent has no card, no State, and ends with its caller. it covers handing off the card itself, not lookups inside a card.
- For very simple things, `strong` opens `standard`, `light` subagents itself.

### rs-14
- Do not let several sessions recheck the same thing: write findings into the card or a file; later ones read the file.
- Turn off and register unused tools.
- For conversions (PDF, slides), produce Markdown first, then hand to external tools.
- Do not re-verify things that already have evidence (wf-09).
- Tool calls (all roles):
  - Limit searches by path and file type first; when you only need whether and where, get file names or counts, not contents.
  - Send independent calls in the same message.
  - For large files, search for line numbers first, then read only that range; read whole files only for tone-setting files.
  - Once a write or edit reports success, do not read it back; reread only if told the file changed after reading.
  - When a batch fails, rerun only the failed items, not the whole batch.
  - Roles that send cross-session messages load the messaging tool in their first batch of calls.
- For mechanical changes of the same shape in many places, write 1 script and change them at once; for bulk processing of one kind, try a small batch first, then run the rest if correct; for item-by-item judgment, filter by program first, then judge with `light` tier.
- Do not partially trim old context mid-session; to shrink, hand off (ct-06, ct-07).
- Cache lifetime (source https://code.claude.com/docs/en/prompt-caching, checked 2026-12-02): main conversation on the subscription 1 hour, subagents 5 minutes, API key 5 minutes; each hit resets the timer; after an idle gap longer than that, the next request recomputes the full input. Values in settings `claude-code.handoff.cache_ttl_minutes`, `claude-code.handoff.subagent_cache_ttl_minutes`, `claude-code.handoff.api_cache_ttl`.
- Waiting past the cache lifetime: a worker returned to after review or a pause follows setting `common.session.cold_resume` (wf-02 Reference); the lead per `common.session.idle_handoff`.
- Each cross-session message delivered while idle, session-scoped scheduled task firing, goal check-in, and (on some accounts) check on a background command that stopped producing output starts 1 turn that resends the whole conversation (https://code.claude.com/docs/en/costs#why-usage-climbs-in-a-long-session): workers send only the final 1-line report, no progress messages; put all items for one recipient in 1 message; a subagent whose report is needed before the next step runs in the foreground.
- Pricing basis (unit prices per settings `claude-code.models.<tier>`, source https://platform.claude.com/docs/en/about-claude/pricing): tool output entering the main session pays 1 cache write first, then a read fee every turn, so handing heavy reading to a `light` subagent is cheaper than the main session reading it; `light` prompts beyond the official long-context threshold pay a full-price surcharge, so keep subagent context within the threshold.

### rs-15
- External models' answers are data (cd-14): URLs may be fabricated; verify before use (`data/sources`).
- Do not send personal data or credentials.
- How to diverge and its place in councils per wf-15.
- 2 questions for the user to decide: whether sending generic questions to external AIs counts as sending outside; whether official APIs' free tiers may be used. For now the conservative reading: send only generic questions without private data, use only the web versions.

### rs-16
Current value (`common.quota.paid_paths`):

| Path | Action |
|---|---|
| Usage beyond the plan (usage credits) | Turn off in the vendor's account settings page; only the user can do it |
| fast mode | Turned off in the launch environment |
| Unattended single-shot mode opening `frontier` | Forbidden: charges without asking beyond the cap |
| Launcher `--billing api` (session billed by API key) | Requires the user's consent each time: the lead records "YYYY-MM-DD HH:mm 使用者同意：API 計費 <卡號>" in the lead card's Decisions, valid within 24 hours for 1 use; otherwise refused. If the billing method changes on reopen, the launcher writes 1 line into the card's Log |

- The known path for spending without knowing is usage beyond the plan; fast mode and single-shot mode both charge through it. `--billing api` charges API credit, not usage beyond the plan, and is blocked by the consent gate. External paid APIs are separately blocked by the deny list (au-04).
- Other vendors always log in with subscription accounts, not API keys.

### rs-17
- Written in the card's Log: 1 line at start, 1 at finish (5-hour and 7-day used percentages, tier).
- Purpose: a per-card record of quota cost. The rs-02 usage ratio it once fed (`common.models.frontier_worker_ratio`) is retired.

### rs-18
- At the cap: open no new workers; running ones finish and are received; the lead dispatches no more.
- Night period = from the user's last message to the user's next message. Start point = the 7-day percentage the lead reads at the first event point after the user leaves, written into Notes of the lead card's State (`夜間起點 7d <n>%`), carried through handoffs.
- At the cap the lead writes Waiting (waiting for the user｜night cap). The user's next message clears the start point.
- Lead call count = "本 session 第 N 次呼叫" in each turn's 1 line; if handed off during the same night, sum across terms.
- Basis (estimated): 5-hour +27 points, 7-day +3 points; 1 7-day point ≈ 9 5-hour points; each lead call ≈ 19,600 weighted units. 8 7-day points ≈ 31M units; lead share 25% ≈ 390 calls; cap set at half, 200.
- Currently AI-reviewed; for the program approach see `quota-gate` in "Optional program checks".

### rs-19
- Tier = the requested `model` mapped through `claude-code.models.<tier>`; own tier from the launch record. Lower than own tier: unlimited; `free_tiers` of the setting: unlimited; same tier: at most `peer_max` running at once; higher: refused.
- Enforced by the `agent-quota` guard of the `subagent` entry in `10_rulebook/denylist.json`, code `20_shared/10_agents/claude-code/hooks/subagent_quota.py`; a running count drops on SubagentStop, or after setting `common.session.subagent_max_minutes`.
- Allowed types stay those of the `agent-types` guard of the same entry.
- Reviewer: the subagent prompt names only deliverable paths and the card's Done when; no worker conversation, Log, or reasoning.

### Optional program checks
- guard `quota-gate` (rs-05): before opening a worker, `launch.py` reads the 5-hour used percentage from `20_shared/20_work/usage/quota.json`; at setting `common.quota.five_hour_stop_new_workers` it refuses (exit code 1) and prints the reason; if unreadable or stale, judge per `common.quota.unknown_max_workers`. Not implemented yet; AI-reviewed.
- The same guard adds the night check (rs-18): start point read from `夜間起點 7d <n>%` in the lead card's State; refuse if the 7-day reading ≥ start + the points of setting `common.quota.nightly_seven_day_budget`.

### 設定
| id | Current value |
|---|---|
| `common.models.tiers` | Cross-vendor mapping table of 4 tiers |
| `common.models.role_tiers` | See rs-02 |
| `common.models.lead_rotation` | Start at lead term 48; cycle `frontier/medium` |
| `common.quota.five_hour_stop_new_workers` | 85 |
| `common.quota.five_hour_checkpoint` | 90 |
| `common.quota.five_hour_stop` | 99 |
| `common.quota.five_hour_mode` | `run_to_stop` (other value `wrap_up`) |
| `common.quota.seven_day_downgrade` | 80; more than 24 hours to reset |
| `common.quota.frontier_near_cap` | `frontier` at 40% of the 7-day quota (plan cap `claude-code.models.fable_weekly_share_percent` 50); planned, judged by the lead from `/usage`, no program |
| `common.quota.unknown_max_workers` | 2 |
| `common.quota.reading_stale_minutes` | 15 |
| `common.quota.nightly_seven_day_budget` | 8 points; lead 200 calls |
| `common.quota.switch_vendor` | See rs-12 |
| `common.quota.paid_paths` | See rs-16 |
| `common.session.subagent_max_minutes` | 30 |
| `common.session.cold_resume` | 60 minutes; 60000 tokens |
| `claude-code.handoff.cache_ttl_minutes` | 60 |
| `claude-code.handoff.subagent_cache_ttl_minutes` | 5 |
| `claude-code.handoff.api_cache_ttl` | lead, sub-lead `1h` |
