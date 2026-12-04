---
type: Rule
title: Report Page
volume: domains
status: draft
verified: {by: none, at: none}
---
# Report Page

## Brief
Build one only when the user must see evidence to decide, or asks for it; 4 options or fewer use text. Conclusion on top, items to decide right after, sources with full URLs. Before delivery, take a full-page screenshot and self-check once.

## Core
- **rp-01** Build a report page in only 2 cases: the user must see evidence to decide; the user asks.
- **rp-02** If the user did not ask for a page and there are 4 options or fewer, each clear in 1 line, list the options with a recommendation as text in the conversation; no page.
- **rp-03** Each item for the user to decide comes with a recommendation and the consequences of each option.
- **rp-04** Page order: conclusion, items to decide, lists and evidence, paths.
- **rp-05** External sources carry full URLs; in-repo sources carry path and line number.
- **rp-06** Single-area page: no left-column navigation; long-text width uses the shared token `--doc-max`.
- **rp-07** 1 HTML file that opens directly without a backend; shared styles are linked by relative path so it works both opened directly and embedded in the dashboard.
- **rp-08** The page does not show internal IDs the user does not know (card IDs, session names, section numbers); use plain words when needed.
- **rp-09** No input boxes, local servers, or reply mechanisms on the page; the user replies in the conversation.
- **rp-10** Before the screenshot, write the 3–6 points the page must get across, 1 line each.
- **rp-11** Before delivery, take a full-page screenshot and self-check once, point by point; fix anything missing or unclear before delivering.
- **rp-12** The reply delivering the page is 1–3 lines: page path, where to look first, what you are least sure of.
- **rp-13** Reports converted to PDF are exempt from the list-interaction and keyboard rules.
- **rp-14** Page text follows general/expression: simpler, not colloquial; no explanatory sections, decorative blocks, or repeated summaries.

## Reference
### Scope and division
- This part covers one-off HTML for people to read: report pages, choice pages, research reports, work reports.
- General frontend rules (tokens, no external resources, dark mode, selectable text, 3 states, keyboard) follow engineering/frontend; this part only adds what is extra.
- Menu pages follow domains/menu-page; the dashboard follows domains/dashboard.

### rp-01、rp-02
- If the user asks for a page, build it regardless of the number of options.
- When using text: number the options, mark 〔建議〕 (recommended) with a 1-sentence reason; the user can reply with the number.
- A choice page (several questions answered one by one) is also a report page: build it only when there are many questions and evidence is needed; follow this part.

### rp-03
- Each item states: what to decide, the options, each option's consequences (time, quota, risk), the recommendation.

### rp-05
- In-repo sources are written `path:line`; opened inside the dashboard they scroll to that line (domains/dashboard db-12).

### rp-06
- Single-area pages skip the left column; when the outline is long, put section links at the top of the page.

### rp-09
- The old approach (AI input box at page bottom, `attach.py`, fake-it workbench `serve.py`) is not continued: feedback goes in the conversation.

### rp-10、rp-11
- Points cover: what the page is about, what the user must do or decide, how the options differ, what happens next.
- Screenshots use `cli\page-shot` for the full page (1600px tall per segment); steps follow the screenshot self-check skill.
- In the self-check, look only at the screenshot and answer 5 questions: what is the page about, what am I asked to do, how do the options differ and which is recommended, what happens next, which words are unclear. If any point is missing or misread, fix it.
- Wording-only changes that do not touch structure need no new screenshot; structural changes need a new one.
- Screenshot scratch goes in `20_shared/20_work/scratch/<card ID>/page-shot/`; the master copy of evidence is the card's Result: write the points and check results in 1–3 lines. Screenshots to keep long-term go in the project's `docs\`.

### rp-14
- The page holds only conclusion, items to decide, evidence, sources; the same thing is not rewritten in 2 places.

### Optional program checks
- `report-sources` (rp-05): every external `<a href>` on the page must be a URL with `https://` or `http://` and a full path; domain only or site name only is FAIL. First define how to recognize a report page (e.g. `<meta name="page-kind" content="report">`).
- `page-shot-record` (rp-11): not built. Cards have no "delivered page" field and scratch gets cleaned, so it cannot be looked up. AI reviews the card's Result instead.
- No implementation yet; the rules are reviewed by AI.
