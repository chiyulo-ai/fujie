---
type: Rule
title: Documents
volume: domains
status: draft
verified: {by: none, at: none}
---
# Documents

## Brief
Define the format once; each document only changes content. After a final version is delivered, do not change its content or file name; to change it, issue a new version and explain. The company area issues only 1 official file; conditions for a new version follow dc-18. Sending, signing, and amounts are decided by the user. Business rules stay in the company area's area rules.

## Core
- **dc-01** Each document type's format is defined once, in that type's format rule file; each document only changes content.
- **dc-02** Content uses only style names listed in the format rule file; do not set fonts, bold, or indentation directly.
- **dc-03** Clauses come only from the specified version of the clause library, with numbers and wording copied exactly; AI does not invent clauses or add or remove obligations.
- **dc-04** To write a new clause or rewrite one, issue a draft first with a source on each clause; use it only after the user approves.
- **dc-05** Amounts, dates, and names come from questionnaire fields, not typed by hand.
- **dc-06** Produce the PDF only after the program review fully passes; if it fails, fix the content per the acceptance sheet and reissue.
- **dc-07** Before final, every page of the PDF is stamped "Draft" (草稿); issue the final file only when the user says "final" (定稿). The company area follows dc-18.
- **dc-08** After a final or official file is delivered, do not change its content or file name.
- **dc-09** Sending, signing, sealing, and amounts are decided by the user; AI does not judge legal validity on their behalf.
- **dc-10** When the format is wrong, fix the format rule file, bump its version, and run regression; do not patch format in a single file.
- **dc-11** If the user hand-edited the output: ask whether to change the rule or treat it as a one-time exception; do not absorb it silently.
- **dc-12** Do not paste seal images or embed electronic seals; digital signatures cost money and need the user's consent first.
- **dc-13** Client data, seal request sheets, and signed-back scans stay only in the local case folder, not in git; do not hand them to external services the user has not approved.
- **dc-14** When a tool breaks or a rule lacks a value, stop that case, report, and do something else; do not switch methods or fill rule values yourself.
- **dc-15** Business rules (clause content, fonts, sealing defaults, per-client conventions) go in the company area's area rules, not in the rulebook.
- **dc-16** To change after final: issue a new final file with the date in the name `_YYYYMMDD`; leave the old file untouched and mark it void; the reply states what changed. The company area follows dc-18.
- **dc-17** When the questionnaire lacks values, ask with one complete list, showing last time's values.
- **dc-18** Official documents in the company area have only 1 official file: no draft file, no "Draft" stamp. Minor changes edit this file directly; a major change, a change after delivery, or the user asking to keep the old version issues `_v2`, leaving the old file untouched; the reply states what changed. The major-change threshold is per setting `common.documents.major_change_ratio`.

## Reference
### Scope and terms
- Official documents: outward documents such as contracts, quotations, letters, official correspondence, and meeting minutes. Not internal notes or general Markdown.
- Existing tool: `30_workspace/30_projects/90_lab/sample-docs/skill/` (trial, stopped at round 4; only contracts work). Terms come from its README:
  - Format rule file: 1 document type's layout, style names, fonts, page numbers, sealing defaults; bump the version when changed.
  - Clause library: the clauses available for 1 document type, stored by version.
  - Questionnaire: the fields to fill for each document (client, amount, date, period, sealing switch).
  - Skeleton: the Word template generated from the format rule file.
  - Acceptance sheet: the sheet where the review program lists pass and fail layer by layer.
- Types without a tool or format rule file (quotations, letters, etc.): reply "no rules for this type" (無此類規則) and list it as to-build; this time do it by hand with a Word template and show the user; do not stall.

### dc-01
- 4-stage flow: format rules → skeleton → content → review. The skeleton is generated from the format rules; regenerate only when the format rules bump version or the skeleton hash does not match.

### dc-02
- Each content-file line is `style name｜text`; lines without a style name, missing values, and mixed half/full-width characters are blocked by the output program. The rule layer of the sample-docs review program also checks (dc-06 already requires a full pass).

### dc-03、dc-04
- Mark each draft clause 「新寫」 (new), 「參考 <條款庫條號>」 (based on <clause library number>), or 「依審 <號>」 (per review <number>). After approval, save it as a new clause library version, then write content.
- If the clause library lacks a needed clause, stop that case and ask the user, listing what is missing.

### dc-05、dc-17
- If the user replies 「照舊」 (same as before): use all last values, changing only case name and period. If only 1 field is missing, ask only that 1.
- Values must not be placeholders (待填, ○○); if there is no value, delete the sentence.

### dc-06
- Keep the PDF and acceptance sheet only when all 5 review layers pass; on failure keep only the unverified docx and the error items.
- If Word hangs during review, a tool is missing, or Word has unsaved files: stop that case, report, do not force-close.

### dc-07、dc-08、dc-16
- Final output is `_定稿.pdf` (draft marks removed) plus the seal request sheet; give the other party only the final file for signing.
- Client documents are not in git (dc-13), so old versions cannot be retrieved from git; final files are therefore told apart by a date in the name. This is an exception to naming nm-06 "no dates in file names". During drafting, reissues overwrite directly without a version number.
- If something already sent is changed, the reply's first line says WARN.

### dc-09
- "Sent" (寄出了) and "signed back" (回簽了) are reported by the user; file the signed-back scan as `_用印.pdf` only when its page count matches the delivered file; otherwise list only the missing or wrong pages.
- The seal request sheet does not say "valid only when sealed".

### dc-12
- Reply with this text: 印章圖檔貼在 PDF 上可屬電子簽章（電子簽章法 §2）；依法應簽名或蓋章者，要經相對人同意才得以電子簽章為之（同法 §9）。對方同意前請用紙本用印。
- Source: https://law.moj.gov.tw/LawClass/LawAll.aspx?PCode=J0080037. The old draft cited §5 (2026-11-10); changed to §9 on 2026-11-22 per review, without rechecking the original page: check before use.

### dc-13
- Approved: local AI tools (sessions the user works with) may read case folders; other external services follow general/authority and the approved list in settings; anything not listed is not sent.

### dc-14
- If program output, the acceptance sheet, or your own report contains 「改用」 (switch to) or 「暫以」 (for now use): stop that case; the reply's first line is `WARN: <原句>`.

### dc-15
- The clause library, contract structure, and old contract data belong to the company area (`30_workspace/10_company/`); the company area's `rules.md` holds the business rules.
- Defaults for Chinese formal formatting (DFKai-SB 標楷體, A4, page numbers, binding margin) belong to the format rule file, not the rulebook.

### dc-18
- Scope: official documents in case folders of the company area (`30_workspace/10_company/`); quotations, contracts, and letters all count. Other areas follow dc-07 and dc-16.
- Major-change test: take the old and new content files (if none, plain text extracted from the PDF or docx), strip whitespace; diff ratio = 1 − `difflib.SequenceMatcher(None, 舊, 新).ratio()`; at or above the threshold is major, below is minor. If the user specifies major or minor, follow the user.
- A change after delivery always issues a new version regardless of ratio: the other party holds the old file, client documents are not in git (dc-13), and overwriting leaves no old version to compare (dc-08).
- New versions go `_v2`, `_v3` in order, without dates; this is an exception to lifecycle lc-06 and naming nm-06. Current file names follow the company area rules.

### Optional program checks
- `doc-styles` (dc-02): belongs to sample-docs' own review program (`scripts\驗\審核.py`); not registered as a rulebook check.
- `final-immutable` (dc-08): `manifest.json` in the case folder records the SHA-256 of each delivered file; a later hash mismatch is FAIL. Does not rely on git (client documents are not in git).
- No implementation yet; the rules are reviewed by AI.
