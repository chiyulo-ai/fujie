---
type: Rule
title: Autonomy
volume: collaboration
status: draft
verified: {by: none, at: none}
---
# Autonomy

## Brief
If the card has a next step, keep going; things needing the user go into Open, then do something else.
Never wait on any question: record a denied action, then switch to another task.
When a session is gone, the watch reopens it from the card; the watch only checks liveness, not progress.

## Core
- **an-01** If the card has Next, keep going; do not stop and wait. 〔guard: stop-gate〕
- **an-03** When Next holds only blocked items or items for the user to decide: set the card status to `blocked`, then stop. No idle spinning. 〔guard: stop-gate〕
- **an-04** All roles (incl. the lead) carry the same no-pause settings via the launcher (Reference): actions that would prompt are denied directly, and the turn continues. Do not change the user's system-level settings. 〔check: launch-settings〕
- **an-05** Blocked actions are logged by programs; workers record them in the card's Open, reviewers in the review result file (wf-10), then send 1 cross-session line to the dispatching lead or sub-lead (ex-18 format); the lead lists them once in the reply.
- **an-06** Whether the user is present or away depends only on what they state; do not infer.
- **an-07** Before the user leaves, the lead lists must-deliver and secondary items; once the user agrees, must-deliver items go into the Must section of the lead card, 1 item per line. 〔check: must-list〕 〔guard: stop-gate〕
- **an-08** When the agreed work is done and the user is not back: must-deliver → secondary → to-do → checks and tidying. Extra work is recorded separately.
- **an-09** When the user returns, give 1 summary: must-deliver per the Must section as "M of N done" with each item's evidence, how far secondary items got, what extra was done, and all to-decide items at once.
- **an-10** When the user says pause: each session writes State, then stops; resume only when they say start. While paused, a quota reset does not count as start.
- **an-11** When waiting for workers, background jobs, or quota reset, write it in Waiting and receive reports via cross-session messages; do not poll while waiting.
- **an-12** When a session is gone, the watch reopens it from the card. The watch checks only 4 things (Reference): whether the process exists, how long since the last tool call (incl. a shorter threshold after the Waiting deadline), whether a worker's card is still todo after launch, and the lead card's deadline and wake interval; it does not judge progress, read conversations, or send notifications.
- **an-13** Standing timed jobs use system schedules and are registered; do not rely on the AI remembering, nor on alarms within a session. System schedules are only those in setting `common.schedule.registered`. 〔check: schedule〕
- **an-14** The stop gate judges by 14 rules in order (Reference): it reads the card and uses no model. Waiting for a card on Running that is still doing or todo is not blocked. 〔guard: stop-gate〕
- **an-15** Progress relies on cards and the gate, not on the user typing commands like `/goal`, `/loop`.
- **an-16** Power loss, nobody logged in, account logged out: not handled.

## Reference
### an-01
- guard `stop-gate`: the stop gate (an-14) reads the card when the AI wants to end its turn; if the card is doing, `drive` is `auto`, and Next is not empty, it blocks and replies "keep going".

### an-03
- Stop only when everything is waiting on the user; if anything is still doable, do it first (order per an-08).
- On a `blocked` card, Open must state clearly what the user needs to decide.
- Before switching to `blocked`, open a check: `card.py set|do --status blocked` auto-generates a check-card draft; the lead dispatches the read-only check card that turn without waiting for the user (wf-20).

### an-04
No-pause settings (Claude Code's implementation; same for all roles except the last row, which is lead and sub-lead only):

| Item | Method |
|---|---|
| Permission mode | Launch arguments set auto mode |
| Actions that would prompt | Role settings file `permissions.denyInsteadOfPrompting: true`: deny directly, turn continues. Also remove the 2 tools that get stuck: the option box and plan mode |
| Quota used up | Launch environment sets `CLAUDE_CODE_RETRY_WATCHDOG=1`; settings file `autoContinueAtUsageLimit: true` |
| Other dialogs | Launch only in trusted folders; cross-session messages set to accept |
| Opening and closing sessions | In the lead and sub-lead role settings files, auto-mode allow rules name the 3 handoff actions: open the successor, close the predecessor of the same card, the old one closing the successor it opened. They also name closing workers and reviewers opened by the launcher (card done); the chief lead may also close sub-leads opened by the launcher (sub-lead card done, no running session in the card's Running). Do not close other leads or the assistant (`session_stop.py`). Not allowed for workers, reviewers, assistant (workers and reviewers do not hand off; the user opens and closes assistant sessions, ct-07) |

- Origin: earlier only workers and reviewers carried this set, the lead did not; that is why the lead stalled on prompts.
- If the 3 session open and close actions are not allowed, handoff is denied without any notice.
- Check `launch-settings`: every role settings file has the keys and values in the table above; all 3 allow rules are present; JSON parses.
- The 10-item test list is in `20_shared/10_agents/claude-code/README.md`; rerun after changing settings files.
- Other vendors' equivalents are in their gap tables (gv-16).

### an-05
- Log file: `20_shared/20_work/usage/blocked.log`.
- When the same action is blocked up to the limit, change approach (au-07).
- Notification format per ex-18; recording only in Open without notifying leaves the dispatcher waiting in vain (e.g. a worker's commit is blocked by a check and the lead waits for a report that never comes).
- After 20 consecutive denials with no progress in between, Claude Code ends the turn: the session sits idle and does not resume on its own. The stop gate catches this kind of stop (if the card still has Next, it blocks and continues); the watch catches a dead process.

### an-06
- If not stated, keep the current state.
- Present or away, questions are never waited on (au-03); being away affects only an-07 to an-09 and au-13.

### an-07
- What to list: must-deliver (must be there when they return), secondary (done after must-deliver), until what time, how to use quota.
- After writing into the lead card, set `drive` to `auto`.
- Must section, 1 item per line: `- M<n>｜原話時刻｜要什麼｜done_when｜target｜狀態｜證據`. target may be empty; write number + unit (e.g. `50 USD`); status todo, doing, blocked, done; evidence for done is a command, path, or commit hash; with a target, also the actual number in the same unit (e.g. `48.5/50 USD`). Template `20_shared/20_work/cards/_template-lead.md`.
- Not only when away: anything the user asks to be delivered goes into Must. A Log line "使用者 HH:mm" marks the matching `M<n>` after ＝; if nothing was assigned, mark `〔無交辦〕`.
- How it is judged: check `must-list`. Start date per setting `common.must.start_date`; earlier Logs are not back-checked; target ratio per setting `common.must.target_ratio`.
- While the user is away, do not ask them questions; progress is written in the conversation and the card, visible when they return or connect remotely.
- "Until what time" goes on the lead card as `deadline: HH:mm` (or `deadline: <ISO time>`) in Waiting or the Must section; the watch wakes the lead 30 minutes before it and at it, once each (an-12).

### an-08
- Examples of checks and tidying: running tests, finding broken links, finding contradictions between rules.
- Extra work is listed separately in the summary (an-09).

### an-09
- Format per ex-06; line count per ex-10.
- The count of must-deliver done follows the Must section status, not impressions; when `check.py --only must-list` fails, do not write things like "all done".
- Replaces morning and daily reports: none made separately.
- With a `deadline:` on the lead card (an-07), the summary is given at the deadline even if the user is not back; the watch's wake at the deadline asks for it (an-12).
- After sending, it is an event point for record tidying and archiving (ct-15, ct-16).

### an-10
- Words used to judge per settings `common.autonomy.pause_words` and `common.autonomy.resume_words`.
- A per-turn hook sets the flag `20_shared/20_work/usage/pause.flag`; it is cleared when the start word appears.
- The lead passes the pause to every session and confirms all have stopped; each session stops the alarms it set.
- When not paused, work resumes automatically after quota reset (rs-07).

### an-11
- How to write Waiting per ct-02: waiting for what｜until when.
- The lead spends no quota while waiting for workers; workers notify via cross-session messages when done.
- Alarms within a session are only a backup.
- Subagent failed due to quota: re-dispatch once after reset.

### an-12
Watch:
- 1 script, no model, runs within 1 second. Scheduled on the machine whose sessions it reopens: at login and every setting `common.watch.interval_minutes`.
- Checks only 4 things:
  1. Whether the processes of sessions that should be alive exist. Should be alive = `owner` of `doing` cards. A standby `previous` does not count: not reopened even if its process is gone.
  2. For cards with status `doing`, `drive` `auto`, and not waiting, whether their session made any tool call within setting `common.watch.idle_minutes`. Times are stamped by a hook, not written to the card by the AI. A card whose Waiting has `until:` also fails if setting `common.watch.waiting_overdue_minutes` has passed since that time with no tool call after the deadline, without waiting for `idle_minutes`.
  3. Not started: a worker launched 10 or more minutes ago whose card (`drive` `auto`) is still `todo` → reopen from the card once, and add 1 Log line to the worker card and the lead card; a second time prints STOP and is left for a person.
  4. Lead wake: the lead card is `doing` or `blocked`, `drive` `auto`, owner set → wake the lead (resume its conversation with a 1-line prompt) 30 minutes before the card's `deadline:` and at it, once each (an-07), and whenever setting `common.autonomy.lead_wake_minutes` has passed since the last tool call, launch, or wake. Not while the lead made a tool call within 5 minutes, nor while quota is used up. Wakes do not count toward the restart limit.
- On failure: first stop the original process, then reopen from the card via the launcher.
- Long steps with an estimated time on the card get a looser limit per the estimate (ct-04 point 4); those waiting for quota reset do not count (judged by reading the quota file). If the quota file's `resets_at` has passed, treat the reset as done and judge by the normal rules (nobody updates the quota file when all sessions are stopped).
- If it breaks, no work is affected.

Each kind of stop, and who catches it:

| Cause of stop | Who catches it |
|---|---|
| AI thinks it is done and stops | Stop gate |
| Permission prompt, option box, red line | Deny that one item and continue |
| 20 consecutive denials, turn ends | Stop gate; watch if the process is gone |
| 5-hour quota used up | Wait variable + auto-continue; watch is the last layer |
| Conversation too long | Hand off at the threshold; auto compact set at the fuse (ct-06) |
| Waiting for workers | Worker sends a message when done; watch wakes the lead every `lead_wake_minutes` |
| Worker launched but never started | Watch (point 3); stop gate rule 9t |
| Lead card `blocked` while a report has arrived | Stop gate rule 9b; watch wake |
| Process crash, terminal closed, reboot | Watch (someone must log in after reboot) |
| Power loss, nobody logged in, account logged out | Not handled (an-16) |

### an-13
- Registered: setting `common.schedule.registered`.
- Creating system schedules is a red line (au-04). Other timed jobs go on the 24-hour machine (`domains/machines`).
- Check `schedule`: schedules created by this system on this machine match the registered list.

### an-14
Stop gate rules, judged in the order listed (4s, 4b, 9b, 9t, 8w are labels, not positions):
1. The card owner is not this session → allow.
2. Pause flag present → allow (an-10).
3. `drive` is `wait` → allow.
4. Quota at this period's limit (wrapping up, or setting `common.quota.five_hour_stop` reached) → allow if State is current; otherwise block once per period as 4s: write State, commit, then stop (rs-07).
4b. lead, sub-lead: a card on the card's Running (or a card with `checked_by: pending`) reports partial, blocked, failed, and has no check card yet → block once, require opening a check card per wf-20. Decided by `card.py checks <lead card> --json`; blocks even if Waiting has a value.
9b. lead, sub-lead card `blocked`, Next has an item that is neither blocked nor waiting, and either a card on Running has reported (review, done, blocked, failed) or Waiting is empty or expired → block once per Next and report set, require status back to `doing`.
5. Waiting has a value (states what and until when), not expired, the awaited party still there → allow.
   Expired `until:` (S-25): the reason the later rule prints carries a WARN with the turn-blocked command, `python 20_shared/30_tools/cli/card/card.py set <id> --status blocked --apply`, plus what was awaited written into Open; the hook never edits the card.
6. Conversation at the handoff threshold (ct-06) → block once, require handoff.
7. Quota at setting `common.quota.five_hour_checkpoint` and State not current → block once.
9t. worker: its own card is still `todo` → block: set status to `doing` and start.
8w. Card doing, every Next item is either blocked or waits for a card on Running that is still `doing` or `todo`, and at least 1 waits → block once, require Waiting with `until:`; not status `blocked`.
8. Next holds only blocked items or items for the user to decide → require status `blocked`, then allow.
9. Card doing, `drive` is `auto`, Next not empty → block: "keep going", naming the first doable item.
10. Otherwise allow.

- Replaces `/goal`: `/goal` needs someone to type it, and the condition lives only in that session.
- The gate is 1 hook, no model; it reads only the card, the quota file, and `blocked.log`.
- "Blocked" in rule 8 also includes: the same action in `blocked.log` has reached setting `common.autonomy.block_retry_limit` times. Then require moving it from Next to Open.
- A "wait" item names only card IDs that are on the card's Running and whose status is `doing` or `todo` (e.g. `收 L#### 交件`). Once that card reports, the item is doable again (rule 9). A card ID not on Running falls back to the word rule of rule 8.

### an-15

### an-16
- 3 things that count only when tested: whether work auto-resumes after quota reset while remote-connected｜how the lead behaves on long runs under the "deny directly" setting｜whether the login schedule runs after a Windows update reboot.

### 設定
| id | Current value |
|---|---|
| `common.autonomy.pause_words` | 暫停、收工 |
| `common.autonomy.resume_words` | 開工 |
| `common.watch.interval_minutes` | 10 |
| `common.watch.idle_minutes` | 45 |
| `common.watch.waiting_overdue_minutes` | 10 |
| `common.schedule.registered` | Per machine; see the settings table |
| `common.quota.five_hour_stop` | 99 (defined in rs-07) |
| `common.quota.five_hour_checkpoint` | 90 (defined in rs-06) |
| `common.autonomy.block_retry_limit` | 2 (defined in au-07) |
| `common.autonomy.lead_wake_minutes` | 40 |
| `common.must.start_date` | 2026-11-30 |
| `common.must.target_ratio` | 0.9 |
