---
type: Rule
title: Continuity
volume: collaboration
status: draft
verified: {by: none, at: none}
---
# Continuity

## Brief
State lives in files, not in the conversation. The card's State is written at 5 event points, sent with that step's tool calls.
Hand off at the threshold: write the final reply first, then open the successor; close the old one only after standby.
The user's words are saved with filler particles removed, not turned into lists.

## Core
- **ct-01** State lives in files, not in the conversation. If a session is gone, a new session or another vendor's AI must be able to take over by reading only the card.
- **ct-02** The card's State has only 6 items, rewritten in place; line count per setting `common.card.state_max_lines`. Decisions and Log are append-only; when cleaned, lines move as-is to the history file, timing per setting `common.card.cleanup_every_terms`. 〔check: card-schema〕〔check: decisions-append〕
- **ct-03** State is written for a successor who knows nothing: no pronouns, no reliance on information only in the conversation.
- **ct-04** State is written only at 5 event points (Reference), sent in the same message as that step's tool calls. Do not send a separate request just to write State. 〔check: recheck-due〕
- **ct-05** User decisions go into Decisions: time plus the user's words; if long, conclusion plus the words file.
- **ct-06** Hand off at `common.session.handoff_point`; workers and reviewers auto-compact at `common.session.compact_window`. Fuse `common.session.compact_fuse`. After compacting, reread the card first.
- **ct-07** Handoff follows 6 steps (Reference): first write the final reply, complete State, commit; then the lead or sub-lead opens the successor via the launcher and hands over ownership; for the assistant, which has no card, the user does (Reference). Workers and reviewers do not hand off; they rely on auto-compact (ct-06). No separate handoff file. 〔check: handoff〕 〔guard: stop-gate〕
- **ct-08** The final reply follows a fixed format (Reference); it is the full version for the user.
- **ct-09** On standby, the old one does not dispatch or edit files, only answers questions. Standby minimum and maximum per setting `common.session.standby_minutes`; if the user says keep it, keep it until they say close.
- **ct-10** The successor reads the card and its role file's opening list, writes the current state and next step into Log in 3 lines, then starts. Conditions for closing the old one per step 6.
- **ct-11** When the new one runs into trouble, the user may have the old one step in: the old one first records "reclaim ownership" and the reason in the card, takes back ownership, then closes the new one.
- **ct-12** A session vanishes without warning: a new session reads the card and takes over. Only if the card is not enough, resume the old conversation, solely to complete State.
- **ct-13** Save the user's words. For voice: remove filler particles and repetition, fix recognition errors, convert to Taiwan usage; keep wording, order, tone. Do not turn into lists, merge topics, or add what they did not say. Typed input is saved as is. 〔guard: raw-readonly〕
- **ct-14** Each session leaves 1 record: recap plus the full final reply.
- **ct-15** Tidying of the user's words and records is not done per message: the lead dispatches `light` tier at 3 event points (Reference).
- **ct-16** Archiving has 2 kinds. Lead and sub-lead sessions: the lead lists what can be archived at 4 event points (Reference), archiving only sessions closed before the cutoff (Reference) and after which the user has returned; extract the user's words and final reply first. Worker and reviewer sessions: the daily wrap-up archives them after their cards close, without waiting or extracting first (Reference).

## Reference
### ct-01
- Fact: on 2026-11-21 a Windows update rebooted automatically and all sessions vanished without warning; what saved progress then was the progress section written along the way.
- Cards use plain text only, not depending on any one vendor's features.

### ct-02
The 6 items of State:

| Item | What to write |
|---|---|
| Now | The step being done |
| Next | Following steps, incl. commands or paths |
| Waiting | Waiting for what｜until when (e.g. `worker 回報｜until: 2026-11-22T03:00`) |
| Open | Things for the user (or lead) to decide: question, options, recommendation, what is followed for now |
| Running | Running sessions, subagents |
| Notes | Things the successor must know that do not fit the 5 items above |

- Current value: `common.card.state_max_lines` = 15 lines.
- Overall card format per wf-02.
- No running diary: State records only status; process goes in Log, 1 entry per line.
- Cleanup: lead cards are cleaned once every setting `common.card.cleanup_every_terms` terms, done by that term after taking over; `card.py lint` prints WARN at the threshold.
- Clean with `card.py trim <card> --log-before <time> --decisions-before <time> --apply`: old lines move as-is to `20_shared/20_work/cards/history/_<card file name>`, leaving 1 pointer line in the card; nothing deleted, no wording changed.
- Before moving Decisions, judge line by line: standing decisions still in effect stay (`--keep`); only those done or replaced by newer decisions move. Unexpired "使用者授權" and "使用者同意：註冊排程" lines are always kept by the program (the guard matches them).
- Check `decisions-append`: staged cards against HEAD; WARN if old Decisions lines are gone; lines moved into the history file by the same `card.py trim` do not count. Not part of the pre-commit check.

### ct-03
- Each Next, Open, Waiting, Notes entry carries a textual source: time plus origin; origin written per cd-01 Reference. Entries without a source are not followed; the successor first adds the source or verifies.
- State does not copy what can be read from files or git; it records only what was inferred and would be lost if not written.

### ct-04
5 event points:
1. An item is done with evidence.
2. A worker is dispatched or recalled.
3. Something arises for the user to decide.
4. Before starting a step longer than setting `common.session.long_step_minutes` (also write the estimated end time into Waiting or Notes).
5. Before handoff.

- What costs extra quota is "sending a separate request just to write State": every request rereads the whole conversation. In the same response as that step's other tool calls, there is no extra request.
- Estimate (not measured): writing separately at each step adds about 33% requests; sending along, close to 0.
- Times, final replies, and blocked actions are saved to files by programs, not via the model.
- After setting `common.session.state_reminder_calls` consecutive tool calls without writing the card, a program attaches a 1-line reminder.
- Exception: ct-12 recovery, where an old conversation is resumed solely to complete State.

### ct-05
- Write it that turn. Long = the user's words exceed setting `common.card.decision_quote_max_chars`. Core is at its size limit (setting `common.rules.size_limits`), so timing and threshold are written here.
- The full words are in the ct-13 words file (location per ct-13; the hook's raw originals are in `20_shared/20_work/records/raw/`); the Decisions line gives a path or time sufficient to find the original. Basis: among the 45 still-valid lines in the lead card's Decisions, lines over 200 characters totaled 6,470 characters, loaded at every term's opening.
- Long-term decisions also go into the merge-back list (gv-11).
- For council-level or irreversible decisions, the Decisions line adds "Expected: …"; the card's owner writes 1 Log line "expected vs actual" when setting the card to `review` (lead cards: before handoff); the lead checks it at accept.
- When a new Decisions line overrides an old one, write "replaces HH:mm" (the old line's time) in the line; the old line is not changed (ct-02).
- Project-level decisions are also recorded in the project definition's Decisions.

### ct-06
- Handoff threshold per setting `common.session.handoff_point`, deadline per `common.session.handoff_deadline`; values per `python 20_shared/30_tools/cli/settings/settings.py get <id>`. `common.session.compact_fuse` see this file's 設定 section.
- Workers and reviewers: `common.session.compact_window` 172000 × the role settings file's `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE` 87% = auto-compact at about 150k; they have no handoff threshold (`handoff_point` lists only lead and sub-lead). After compacting, the SessionStart hook `compact_reread.py` reminds to reread the card (Goal, Done when, Scope, State).
- Workers and reviewers never hand off (ct-07). If the card is not done after its first auto-compact and would need a second one, it reports `partial` per ex-18 with what is done and what is left; the lead opens a new card for the rest (wf-20 applies).
- Basis: records of 45 workers and reviewers: handoff at 150k saves 5.4%, auto-compact saves 6.5%; each handoff costs the lead about 3 extra calls. Reviewer peak 97,483, never reaching the threshold.
- After compacting, leads and sub-leads also record 1 lesson.
- Idle return: when the user returns to lead after more than `idle_minutes` of setting `common.session.idle_handoff` (conversation cache expired) and the conversation has grown by at least `min_growth_tokens` since start, lead hands off first; the new lead continues.
- Idle compact is off.

### ct-07
- Lesson 2026-11-21: windows were batch-closed by window title; titles were stale and a running session was closed; to close the predecessor, do not use window titles; first map the PID to the process, then close.

6 handoff steps:

| Step | Who | Does |
|---|---|---|
| 1 | Old one | Stop background jobs it scheduled, or, for a job that must keep running, hand it to an operator card before handoff (a job left in the old session keeps it calling after handoff; lead<N>: 7 calls, 1.27M input tokens); schedule none after handoff. Write the final reply (full version for the user), and in the same response complete the card's State and commit; `handoff.py check <card>` |
| 2 | Old one (lead, sub-lead) | `handoff.py start <card> --to <new> --apply`: `owner` becomes the successor, `previous` records itself; commit the card file; open the successor via the launcher with the printed command, first sentence only the card |
| 3 | Old one | Standby: stop the alarms it set, no dispatching, no file edits, only answers questions. When the successor's 3 takeover lines appear in the card's Log, it is up. It is no longer owner, so the stop gate does not block it |
| 4 | Successor | Reads only the card; `handoff.py takeover <card> --now … --next … --apply` writes 3 Log lines; for each card on its Running not yet done, it also writes a dispatch Log line naming the successor and prints 1 `SendMessage` line to paste (Claude Code layer; other agents send the same line through their own messaging channel), so running workers report to the successor; add 1 Next item "close predecessor before HH:mm" (standby maximum); when `card.py lint` prints a cleanup WARN on a lead card, add 1 Next item for cleanup (ct-02); `takeover` writes a 4th Log line "用量：<predecessor> …" (computed by program, no model); for lead cards it also prints "Next 加 1 項：建卡派 strong/medium worker 檢討 <predecessor> 的對話用量"; add it; on lead cards `takeover --apply` then runs the clean review `clean_review.py` (frequency per setting `common.session.clean_review`; requests and caps per au-05 Reference); the result is 1 Log line, full text in `20_shared/20_work/usage/clean-review/<predecessor>.md`; on failure it prints WARN and writes 1 Log line with the reason, without blocking handoff; start work |
| 5 | User to the old one | When the new one runs into trouble, have the old one step in: `handoff.py reclaim <card> --as <self> --reason "<reason>" --apply` (records "收回負責：…；理由：<reason>", `owner` back to itself); after closing the new one, clear `previous` (`card.py set <card> --previous "" --apply`), commit the card file, then reopen or change direction |
| 6 | Successor | `handoff.py release <card> --apply`: only after the standby minimum since takeover, the first progress Log entry containing one evidence word of setting `common.session.handoff_evidence_words` (證據, Evidence, evidence; template `進度：<做了什麼>；證據：<commit｜測試指令與結果｜路徑>`), and no step-in record, clears `previous`; close the old one with the printed command, commit the card file |

- Command details: `20_shared/30_tools/cli/handoff/README.md`.
- `handoff.py check` without a Stop hook that saves the last reply (agents other than Claude Code): save the final reply to a file and pass `--reply <file>`.
- No-card branch (assistant): no card, no launcher support, and neither the assistant (au-01) nor the lead (an-04) may open or close its sessions; the user does steps 2–6 by hand. Steps per `10_rulebook/60_roles/assistant.md` 交棒.

- Handoff is also used for switching models (rs-03) and dispatching to other vendors (rs-12).
- The card is the handoff: no separate handoff file.
- The 3 session open and close actions are allowed only in the lead and sub-lead role settings files: open the successor, close the predecessor of the same card, the old one closing the successor it opened. Closing workers and reviewers opened by the launcher is also allowed only for leads and sub-leads; closing sub-leads only for the chief lead (an-04).
- Check `handoff`: when the card's `previous` has a value, `owner` has a value and differs from `previous`; the record file of the `previous` session exists (final reply saved); the card has no uncommitted changes.

### ct-08
Final reply format (line count per setting `common.reply.final_reply_max_lines`; omit lines with no content):
```
HH:mm 交棒｜<事情>：<現況>
完成：<項目>（證據：<提交｜測試結果｜產物路徑>）
在跑：<誰在做什麼，約幾點交>
未提交：<路徑>
待你定：<題目，建議 X>
接手：<新 session 名>；先讀 <卡的完整路徑>
新的第 1 步：<動作>
舊的：待命，不改檔；<HH:mm> 前由新的關。新的出錯可以叫我關掉它、重開
```
- This message is saved by a program: the user can still see it after the old session closes.
- Session names appear only on the 「接手」 and 「舊的」 lines (exception to ex-11: needed for takeover).
- To-decide items already reported and unchanged are not relisted (ex-08).

### ct-09
- Current value: `common.session.standby_minutes` = minimum 20 minutes; maximum 55 minutes.
- Origin of the maximum: the subscription plan's conversation cache expires after 1 hour; calling the old one after that rereads the whole conversation (a 400k conversation ≈ 800k tokens, estimate).
- The minimum is checked by `handoff.py release`. The maximum is the successor's responsibility: at takeover it writes 1 Next item with the time to close the predecessor (ct-07 step 4); no separate program.
- Maximum reached but step 6 conditions not met: the successor records the reason in the card and closes the old one with `20_shared/30_tools/cli/session-stop/session_stop.py --name <old> --card <card> --as <self> --apply` (allowed while `previous` is the old one; it clears `previous`); `handoff.py release` has no override. Who closes the old one: per ct-07 Reference step 6 and its no-card branch. If the new one errs afterwards, it can only be reopened from the card.
- Do not close while the user is giving instructions to the old one.

### ct-10
- The 3 lines: where things stand; next step; anything unclear or missing.
- These 3 lines are the successor's; lines that `takeover` appends (usage, clean review) are per ct-07 step 4.
- The successor asks the old one about what it does not understand; answers go into the card, not left in the conversation.
- If the user is present, the successor first tells them the current state in a few lines; if absent, it just continues.

### ct-12
- Whether the card is enough: State's Now and Next can be followed.
- After resuming the old conversation to complete State, hand off per ct-07; do not continue work in the old conversation.
- If the card was not enough, record 1 lesson (gv-11).

### ct-13
- At self-corrections keep the final wording and note the correction.
- 1 paragraph per message, timestamped. There is also an index: time｜topic｜which card it affects.
- Location: `20_shared/20_work/records/user/<date>.md`.
- Records of the user's words are not scanned for banned words (ex-05).

### ct-14
- Location: `20_shared/20_work/records/sessions/<session name>.md`.
- Recap line count per setting `common.records.recap_max_lines`.

### ct-15
3 event points:
1. At handoff.
2. After the user returns and the summary is sent.
3. Before archiving.

- Handoff event point: when the successor is a lead or sub-lead, it dispatches after taking over; when the assistant hands off, the lead dispatches at its next ct-15 event point (workers and reviewers do not hand off, ct-07). The predecessor on standby does not dispatch.
- Tools: `records.py collect`, tidy, `finalize`, `session` (`20_shared/30_tools/cli/records/README.md`).
- In Claude Code, a hook saves each original message as a temp file (no quota cost); tidying reads the temp files.
- Other vendors' AIs have no hooks: at their handoff or card close, extract from their conversation logs with a script.
- When tidying finds errors in old words files, indexes, or records (time, owning card, recognition errors), correct the original place and note in the index what changed; do not only write a new summary.

### ct-16
- Archiving = putting away closed old sessions in the session list (Claude Code: left panel, incl. claude.ai/code). Conversation log files are not copied; they are kept anyway.
- Program: `archive.py list` lists, `archive.py run` archives (`20_shared/30_tools/cli/archive/README.md`).
- Daily wrap-up: on its first run each day after `at` of setting `common.session.daily_close`, `20_shared/30_tools/cli/watch/watch.py` closes workers and reviewers whose cards closed at least `done_grace_minutes` of the same setting ago (process and terminal window) and archives the left panel; it does not wait for the user to return and does not extract words first (conversation logs and hook originals are kept; `records.py collect` picks up every raw file not yet collected, at the lead's next ct-15 event point or the `collect` that `archive.py run` runs first). Leads and sub-leads are excluded.
- 4 event points (lead and sub-lead kind): after closing a handed-off predecessor｜at a lead takeover (`handoff.py takeover --apply` runs `archive.py run`, up to 2 sessions)｜after the user returns and the summary is sent｜when a batch of cards or a project closes.
- Cutoff: at the takeover event point, closed before today 00:00 (`archive.py run` without `--hours`; it runs `records.py collect` and `session` first); at the other 3, closed for setting `common.records.archive_closed_hours` (`archive.py list|run --hours`). Both check that the user has returned after closing (`archive.py`).
- The daily wrap-up above is the worker and reviewer kind; ct-15 event point 3 (extract before archiving) applies only to the lead and sub-lead kind.
- Current value: `common.records.archive_closed_hours` = 24 hours.
- More than 24 hours since the last archive: the next event point must do it.
- The data-layer archive folder (`90_archive`) is a separate matter, per `data/lifecycle`.

### 設定
| id | Current value |
|---|---|
| `common.card.state_max_lines` | 15 |
| `common.card.cleanup_every_terms` | 1 |
| `common.card.decision_quote_max_chars` | 200 |
| `common.rules.size_limits` | Value per `settings.py get common.rules.size_limits` |
| `common.session.compact_window` | lead, sub-lead 400k; others 172k |
| `common.session.handoff_deadline` | Value per `settings.py get common.session.handoff_deadline` |
| `common.session.idle_handoff` | Value per `settings.py get common.session.idle_handoff` |
| `common.session.clean_review` | Value per `settings.py get common.session.clean_review` |
| `common.session.daily_close` | Value per `settings.py get common.session.daily_close` |
| `common.session.handoff_point` | By role; value per `settings.py get common.session.handoff_point` |
| `common.session.compact_fuse` | lead, sub-lead 350k; others 250k |
| `common.session.standby_minutes` | Minimum 20; maximum 55 |
| `common.session.long_step_minutes` | 10 |
| `common.session.state_reminder_calls` | 10 |
| `common.reply.final_reply_max_lines` | 10 |
| `common.records.recap_max_lines` | 5 |
| `common.records.archive_closed_hours` | 24 |
