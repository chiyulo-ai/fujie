---
type: Rule
title: Research
volume: domains
status: draft
verified: {by: none, at: none}
---
# Research

## Brief
For selection and purchasing, list candidates first: name, price, specs, full URL. Conclusion first, evidence after; items with insufficient evidence are pending. List what was not found and what is uncertain.

## Core
- **rc-01** For selection and purchasing, list a candidate table first: name, price, specs, full URL; if the URL is missing, write "URL missing" (網址缺).
- **rc-02** Selection and purchasing need at least 3 candidates; with fewer than 3, state where you looked.
- **rc-03** Price-comparison sites, reviews, and forums are only leads, not sources for decision numbers.
- **rc-04** Prices state currency, tax included or not, and the price-check date.
- **rc-05** Comparisons use the same set of fields and the same units; missing values are written "not found" (未查到), never left blank or estimated.
- **rc-06** Conclusion first, evidence after; the conclusion states which one is recommended and a 1-sentence reason.
- **rc-07** Items with insufficient evidence are listed as pending, with what evidence is missing and how to get it.
- **rc-08** List "not found" (沒查到的) and "uncertain" (不確定的) separately; do not merge them into the conclusion.
- **rc-09** After the conclusion, state the research scope: what was checked, what was not, the verification date.
- **rc-10** If the user must see evidence to choose, build a page per domains/report-page; otherwise list it as text in the conversation.
- **rc-11** Purchasing stops at a recommendation and an action list; the user places orders and pays.
- **rc-12** Research results are saved as a file in the project or card folder; the reply only carries a summary and the path.

## Reference
### Scope and division
- General verification rules (open and read the original page, record full URL and date, take decision numbers from the original publisher, mark unverified numbers, register sources of external data) follow data/sources. This part only adds what is extra for research, selection, and purchasing.
- Research that does not compare products (e.g. how to use a tool) needs no candidate table; rc-05 onward still applies.
- Heavy reading goes to a subagent; divergent questions (what could go wrong, terms to watch) can go to subagents with different phrasings, then be sorted into the pending or uncertain section (per collaboration/resources).

### rc-01
- Candidate table columns: name｜price｜specs (3–6 key specs chosen by topic)｜full URL｜notes.

### rc-03
- Specs and prices come from the vendor's official page or original datasheet (per data/sources sr-02).

### rc-04
- Foreign currency also states the converted NT$ amount and the exchange-rate date.
- If prices were checked more than 30 days ago, recheck before deciding.

### rc-06
- Selection conclusions use a selection decision sheet: candidate table, recommendation, reason, why not the others; reply options 「定 X｜都不要｜要改｜再查」 (pick X｜none｜change｜research more).
- On 「再查」 (research more), list up to 3 items to verify; reissue after rechecking.

### rc-11
- Spending money is a red line (per general/authority). The action list states: which to buy, where (full URL), price, options to watch.

### Optional program checks
- `candidate-table` (rc-01): first define how to recognize a research output file (e.g. front matter `type: Research` and `kind: selection`). When recognized, the header of the first table must contain the 4 columns 「名稱」「價格」「規格」「網址」 (name, price, specs, URL), and each row's URL cell is a URL starting with `http` or 「網址缺」; otherwise FAIL.
- No implementation yet; the rules are reviewed by AI.
