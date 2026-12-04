---
type: Rule
title: Menu Page
volume: domains
status: draft
verified: {by: none, at: none}
---
# Menu Page

## Brief
Rules on top, screens below; rules are numbered and state condition, action, exception, so each can be checked. Settled rules are the acceptance criteria. Do not rewrite the user's feedback; a revision changes only what the user named. Over 10 questions, split into chapters and send only 1–2 chapters per round.

## Core
- **mp-01** The top half of a menu page holds rules, the bottom half screens; without screens, use input/output examples instead.
- **mp-02** Rules are numbered; each states condition, action, exception, and can be judged one by one.
- **mp-03** Settled rules go verbatim into the project definition's Rules and are the acceptance criteria; implementation and acceptance are checked rule by rule.
- **mp-04** Every item that can be answered has a number: rule R, screen S, example E, question Q, trade-off T, decided D.
- **mp-05** Numbers are never reused; deleted items stay in place, marked "deleted" (已刪) with the round.
- **mp-06** Each question has options, a recommendation, and a 1-sentence reason; ask only what changes the approach.
- **mp-07** The user's feedback is saved verbatim as user's words, not rewritten; AI's interpretation is written separately and labeled.
- **mp-08** A revision changes only the items the user named and the items they affect; unnamed text stays unchanged.
- **mp-09** When a single page has more questions than setting `common.menu.page_questions`, split into chapters: 1 index page + 1 page per chapter.
- **mp-10** After splitting, numbers are prefixed with the chapter number, e.g. `2R3`.
- **mp-11** Send only 1–2 chapters per round; issue the next chapter only after the previous is settled; settled chapters are not resent.
- **mp-12** Chapter order: definition skeleton, architecture and subprojects, rules, data, screens, workload and risk.
- **mp-13** Each round's page has styles inline and opens offline; if not split and only 1 version, use 1 file.
- **mp-14** No input boxes, servers, or reply mechanisms on the page; the user replies by number in the conversation.
- **mp-15** When there are 2 or more genuinely different solutions, the first round gives 3 versions and marks 1 as recommended; otherwise give 1 version.
- **mp-16** Screens use fake data; unverified values are marked; facts for research and purchasing go in only after checking.
- **mp-17** The last item in the trade-off section is "the most likely reason to fail".
- **mp-18** A decision is settled only when the user says so explicitly; AI does not decide on its own.
- **mp-19** The previous round is retrieved from git, not saved as a copy; commit once before each round is delivered, with the round in the message.

## Reference
### Scope and division
- When to build a menu, choosing the approach by size, and opening a project folder: follow the `new-project` skill and collaboration/workflow. This part covers only the menu page itself.
- A menu page is also HTML for people: general frontend rules follow engineering/frontend; the full-page screenshot self-check before delivery follows domains/report-page rp-10, rp-11; text follows rp-14.
- Template: `20_shared/30_tools/skills/new-project/menu-template.html`; filled example: `example-menu.html` in the same folder.

### Page sections (fixed order)
1. Header: project name, round number, date, direction (1 line: once done, who uses it when for what), size, which numbers to look at first this round.
2. Rules R.
3. Screens S; points to discuss on a screen get sub-numbers (`S1.3`). Without screens, use input/output examples E (what goes in, what comes out, what happens on error).
4. Questions Q: options `a b c`, 〔建議〕 (recommended), a 1-sentence reason.
5. Trade-offs T: each "won't do" with its cost; each "open to discuss" with what it would add; the last item is the most likely reason to fail (assuming it is built and unused after 1 month, the 2–3 most likely reasons).
6. How to reply: just refer to numbers, e.g. 「Q2 選 b」「R3 改成週末也要」「S1.3 拿掉」「定案」 (Q2 pick b; R3 also on weekends; drop S1.3; settled).
- From the header to question 1, the user must see it within 1 minute.

### mp-02
- Rules list only the main rules pending approval; details go in the card or the project's reference material. Rules rank below the rulebook; anything touching the rulebook is linked, not rewritten.
- Example: "R4 Condition: user away over 30 minutes. Action: pause auto-refresh. Exception: live data areas keep refreshing."

### mp-03
- If implementation shows a rule is insufficient or wrong: first change the project definition's Rules, then the code, and list it in the next reply for the user to confirm afterward; do not re-review screens.
- Each rule in the project definition's Done maps to at least 1 verification method.

### mp-07
- The master copy of the user's words is saved per collaboration/continuity to `20_shared/20_work/records/user/<date>.md`.
- The project's `menu\answers.md` holds only "number + original sentence" excerpts, 1 section per round (`## 第 N 輪 HH:mm`), append-only, linked to that day in records.
- If the meaning is unclear and affects the outcome, ask once; otherwise act on the most reasonable reading and write "Understood as: …" (這樣理解：…) at the top of the next round.
- Every reply item gets a response: do it, or give a 1-sentence reason for not doing it.

### mp-08
- Answered questions move to the "decided" D section with answer and round; answered questions are not asked again.

### mp-09
- Suggested value 10 questions (design section 14).
- The index page `menu\index.html` lists chapters with status (not issued, in reply, settled) and each chapter's settled D numbers. Chapters are `menu\c1-definition.html`, `menu\c2-architecture.html`…

### mp-10
- Cross-chapter references copy the full number (`3S2.1`).

### mp-11
- A later chapter may overturn an earlier one, but must say so explicitly and go back to fix the earlier chapter.
- Long texts (white papers, external specs, PDFs) do not go in the menu; put them in the project's reference material with sources; the menu only links.
- Subprojects each open their own menu after the skeleton is settled; do not stuff them back into the parent project's page.

### mp-13
- Location: `<project>\menu\menu.html` is the current page. When split, it is the index page plus chapter pages; with 3 versions in the first round, `menu\menu-a.html`, `menu-b.html`, `menu-c.html`, returning to `menu.html` after converging.
- If rounds reach the cap (setting `common.menu.round_max`, old value 3) without converging: list the unsettled questions at the top and ask the user to choose 「定案（未定的照建議）」 (settle; unsettled per recommendation) or 「再一輪」 (one more round).

### mp-15
- The 3 versions must differ in direction for real; then converge to 1.
- For the 1–2 menu questions you are least sure of, if the user wants, switch to one-by-one follow-up (1 question at a time, with a suggested answer).

### mp-16
- How to write the unverified mark follows data/sources.
- Projects involving money, personal safety, or regulation: at least 1 trade-off item states a risk.

### mp-19
- Per data/lifecycle lc-06 and naming nm-06: do not save `r<N>.html` copies. To see the previous round, retrieve it from git.

### Large projects and spending: decision sheet
- Before settling, add a decision sheet section: cost, worst case, cost of not doing, items to verify; reply options 「開工｜不做｜要改｜再查」 (start｜don't｜change｜research more). Research and purchasing use the selection decision sheet instead (candidate table plus recommendation), per domains/research.

### Optional program checks
- `append-only` (mp-07): the diff of `menu\answers.md` against the previous commit has only added lines; deleting or changing existing lines is FAIL.
- `menu-size` (mp-09): count `id="Q\d+"` anchors in a single-page HTML; above the setting and no index page is FAIL.
- `menu-ids` (mp-10): numbers in chapter pages all match `^\d+[RSEQTD]\d+(\.\d+)?$`; the chapter number is taken from the file name `c<N>-`; a mismatch with the number's chapter is FAIL.
- No implementation yet; the rules are reviewed by AI.
