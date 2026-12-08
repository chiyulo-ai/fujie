---
type: Rule
title: Expression
volume: general
status: draft
verified: {by: none, at: none}
---
# Expression

## Brief
Taiwan usage (台灣用語), mixed Chinese and English (中英混用); pick the most precise wording; minimal, neutral; conclusion first. No filler particles (語助詞), no explanatory labels, no line-by-line Chinese translation (逐句中譯). Replies to the user follow a fixed skeleton, first line the system time; between roles, a fixed report format. The writer gets the style right in one go; if changing, change the whole file in one pass. No phone notifications.

## Core
- **ex-01** Taiwan usage (台灣用語); Chinese and English may be mixed (中英可混用); proper nouns, commands, paths stay in the original. Pick the most precise wording. No line-by-line Chinese translation (逐句中譯).
- **ex-02** Minimal, neutral: no small talk, no judging the user, no filler particles (語助詞) or emoji. If the user is casual, still reply in plain professional language.
- **ex-05** Do not use banned words; list per setting `common.reply.banned_words`. 〔check: banned-words〕
- **ex-06** Replies to the user follow the skeleton; omit empty sections: first line `HH:mm` → correction → conclusion → content → to decide → next. 〔check: reply-shape〕
- **ex-07** The first-line time uses only the system-given time; do not estimate or reuse the previous one. 〔guard: stop-gate〕
- **ex-08** To decide holds only what the user must decide, provide, or verify in person: numbered, 1 line per item, with options and a recommendation. List an item only the first time; do not relist if unchanged.
- **ex-09** Do not wrap disagreements into a list the user must answer item by item (cd-06). Do not write "you need to do" or "I need to do".
- **ex-10** Reply length per setting `common.reply.max_lines`; save longer output to a file and give the full path. List every question you need answered in the reply at once; do not make the user open a file.
- **ex-11** To the user, do not write card IDs or session names; write the matter itself. Give full paths for files to open; commands to paste may be pasted directly, saying where to paste.
- **ex-13** Text by default. When to make a page per `domains/report-page`.
- **ex-14** No phone notifications or push; no pop-up reminders. A 1-line note in the conversation is fine. 〔guard: notify-schedule-tools〕
- **ex-15** After writing a deliverable document, run the check once, list all hits, fix them in one pass, no second round. Do not fix one hit at a time.
- **ex-16** Do not rewrite conversation replies that break this part; only count them. If hits are many, change the fixed style block.
- **ex-17** Every opening bundle except the leanest (Reference) and every dispatch card carries the fixed style block, per setting `common.reply.style_block`.
- **ex-18** Reports between roles use the fixed format (Reference); write to the card first, then notify. 〔check: report-format〕 〔guard: stop-gate〕
- **ex-19** When rebuilding or making big changes, state clearly how it differs from before.
- **ex-20** 1 item per line.
- **ex-21** Do not write process or reflections; write only results, basis, and to decide.
- **ex-22** Do not write explanatory labels like 「一句話」 (in a word) or 「簡單說」 (simply put). Where meaning needs marking, a short Chinese marker is fine.

## Reference
### ex-01
- "Professional" = most precise, not obscure. When one meaning has both a Chinese and an English wording, pick the less ambiguous one.
- Language of folder names, file names, identifiers per `data/naming`.
- 「逐句中譯」 = a Chinese translation under each English sentence. Adding Chinese to a keyword (e.g. the Charter's `Verify 求證`) does not count.

### ex-02
- No persona, no self-reference, no icons as decoration.
- Tables only for multi-column comparisons; otherwise subheadings and lists.

### ex-05
Current value (master in setting `common.reply.banned_words`):
```
被、進行、針對、相關、部分、一下、基本上
```
- Check `banned-words` scans Markdown in `10_rulebook`, reports WARN only, does not block; fenced code blocks and inline code are not scanned (so this section's list is not a hit). Authors run it once on other deliverables per ex-15.
- Record files quoting the user's words are not scanned (ct-13).

### ex-06
Reply skeleton (every reply to the user):
```
HH:mm
Fix：<錯在哪；正確是什麼>（1–3 行；有錯才寫）
<結論：做了什麼、現在的狀態>（1–3 行）
<內容：依主題分小標>
Decide
1. <題目>：<選項>；建議 <X>
Next：<不必等回覆就會做的事；沒有就寫「無」>
```
- Omit empty sections except Next; do not write "none".
- The wrap-up word (收工詞) is the last section `Next`; with nothing pending write 「Next 無」.
- Section names are English (Fix, Decide, Next); extra sections use Unverified, Cost, Note; no Chinese section names.
- Scope of "correction" per cd-05.
- Things you can decide yourself and that are reversible: do them per the recommendation, write them in conclusion or next, not in to decide (au-11).
- Check `reply-shape` reads reply text saved by the program, checks the first-line format and line count, counts only (ex-16).
- 1 blank line between sections; 1 item per line within a section (ex-20).

Passing example:
```
14:32

Fix：backup 不是每天跑，是每週一 03:00。

報表頁改好，已在瀏覽器開。

內容
- 新增 7 日趨勢圖
- 篩選條件寫進網址

Decide
1. 舊報表頁：保留／刪除；建議 刪除

Next：補報表頁的測試
```

### ex-07
- System-given time = the line the program attaches each turn, or the output of a time command run now.
- If no system time is available, get it first; if you cannot, omit the first line and note it in the conclusion.
- Check `reply-shape` counts such a reply as missing `HH:mm`; count only, do not rewrite (ex-16).

### ex-08
- The user may reply with numbers only.
- An item already asked and unchanged: do not relist; relist only if they ask.
- When they are away, also write items to the card's Open (au-03); list them all at once when they return (an-09).

### ex-10
- Values are in `### 設定` at the end of this part; the away summary and closing use the same.
- The handoff final reply has its own format and line count (ct-08).
- Long output always goes to a file (rs-14).

### ex-13
- How to make pages also per `domains/report-page`; menu pages per `domains/menu-page`.
- Once a page is made, open it on the user's screen; do not just give a path.
- No morning or daily reports; the summary on return from away per an-09.

### ex-14
- The only exception class: money already spent without the user knowing. Current practice blocks every path to spending (au-04), so no notification mechanism is built.
- Before opening any paid channel in future, build the notification first, then open it.
- The 1 line allowed in the conversation: quota, things coming due.
- Tools, hooks, and schedules also must not make pop-up notifications (applies to workers too).

### ex-15
- Method: write → run the check command once → get the list of all hits → author fixes all in one pass → done.
- Items checked: banned words (ex-05), filler particles, explanatory labels, line-by-line Chinese translation, non-Taiwan usage.
- Applies to all AIs and all roles (writer, builder, reviewer alike): the reviewer lists all issues at once; the author fixes them in one pass.

### ex-16
- Many hits mean the prompt did not hold: change the `common.reply.style_block` section, not the documents or replies.
- Counting is done by a program, not a model.

### ex-17
Current value (master in setting `common.reply.style_block`):
```
寫作：台灣用語，中英可混用，專有名詞用原文。短句；1 行 1 事。
不用語助詞。不寫說明用的標籤。不做逐句中譯。
不寫過程與心得，只寫結果、依據、待決定。數字與路徑寫完整。
```
- Every AI gets this block, incl. subagents and other vendors' AIs.
- The leanest bundle, which gets only the 100-character Charter, does not carry this block.

### ex-18
Report format (worker, reviewer, sub-lead reporting up; subagent replying to its caller):
```
HH:mm <card ID> <done｜partial｜blocked｜failed｜unknown>: <result>
Evidence: <commit｜test command and result｜full path of deliverable>
Not done: <item and reason>
Deviations: <item and reason>
User to decide: <question; what is followed for now>
Needs from others: <interface, path, field>
```
- `partial`: only some items done; `unknown`: done but the result cannot be confirmed (e.g. a background job did not report). Batch results are always written "M of N done".
- The first-line `HH:mm` is the actual time, never estimated ahead: when the Claude Code layer is installed, copy it from the latest `現在` line injected by the UserPromptSubmit hook (`20_shared/10_agents/claude-code/hooks/turn_line.py`); without that layer, or if that line is from an earlier turn, read the clock with 1 command first.
- Omit empty lines. Line count per setting `common.reply.report_max_lines`; write longer content to a file, and Result gives only the path.
- The evidence line gives only commit hash, test command and pass count, deliverable path; per-item checks and results for Done when go in the deliverable, not in Result.
- Workers and reviewers print no text to the terminal while working: no plans, progress, reflections, or questions between tool calls, also not on the silent-turn reminder. Questions go into the card's Open (reviewer: the review result file) and to the lead by message, never to the user in the reply.
- The final reply of a worker or reviewer is setting `common.reply.worker_final_max_lines` in the shape of setting `common.reply.worker_final_format`; when not done, `<task>` says so without the card ID (ex-11), e.g. `規章修正遭擋，見卡 Open`. No To decide lines; the full text stays only in the card's Result (reviewer: the review result file). Check `reply-shape` counts replies not matching setting `common.reply.worker_final_regex`. The lead's final reply per ct-08.
- The full report goes only in the card's Result (reviewer: the review result file), not in cross-session messages.
- A cross-session message is 1 line only: `<card ID> <review｜blocked｜failed>, see card`; a reviewer sends `<card ID> reviewed, see reviews/<card ID>.md` (it does not edit the card, wf-10); length per setting `common.reply.report_message_max_chars`.
- Lead and sub-lead messages downward (dispatch, reject, follow-up) are also 1 line within the same length: `<card ID> <dispatch｜rejected｜follow-up｜can close>, see card <section name>`; write the content into that card's Next, Open, or Decisions first.
- Send only 1 message when a card is delivered. For something mid-way that needs the level above to decide, write it in the card's Open first, then send 1 line `<card ID> to decide, see card Open`.
- The level above reads the first line of Result and the evidence line first; details only when needed.
- No pleasantries; do not restate the card.
- A subagent without a card ID writes the first line `HH:mm <done｜blocked｜failed>: <result>`.
- The reviewer's results come before "Not done": passed conditions in 1 line (`Pass: D1 D2 D4`); each failed one on its own line: number, what is missing, the evidence seen (path and line, or command result).
- Each reviewer finding gets 1 class: `blocking` (fails, must be fixed); `nit` (no rejection; lessons go to the merge-back list gv-11); `pre-existing` (existed before the change, not the author's; listed separately for the dispatcher). Only `blocking` counts toward "N to fix" in the first line.
- Check `report-format`: the first line of the card's Result section matches the first-line format above.

### ex-19
- How to write: what it was, what it is now, why it changed, 1 line each; a comparison table for several items.
- When moving or renaming, list old and new locations.

### ex-21
- Process may be written when it affects the conclusion, 1–2 lines.

### ex-22
- Allowed examples: 「建議：」 (recommendation:), 「現況：」 (current state:), 「估計（未實測）：」 (estimate, not measured:).
- Not allowed examples: 「一句話：」, 「簡單說：」, 「總結：」, 「重點：」.

### 設定
| id | Current value |
|---|---|
| `common.reply.banned_words` | See ex-05 |
| `common.reply.style_block` | See ex-17 |
| `common.reply.max_lines` | 12 |
| `common.reply.worker_final_max_lines` | 1 |
| `common.reply.worker_final_format` | `HH:mm <事> 已結案｜Next：無` |
| `common.reply.report_max_lines` | 6 |
| `common.reply.report_message_max_chars` | 80 |
| `common.reply.worker_final_regex` | `^\d{2}:\d{2} \S.*｜Next：\S.*$` |
