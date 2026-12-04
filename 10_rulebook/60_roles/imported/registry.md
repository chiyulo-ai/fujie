---
type: Registry
title: External role source registry
status: draft
---
# External role source registry

Intake process and review checklist: `README.md`. No roles brought in yet; skills rewritten and brought in: xlsx, docx (card L####).
Source information comes from the 2026-11-21 survey (design section 9; verification file `designs\v2\roles.md` section 3); not re-checked online this time.

## Sources

| Name | URL | License | What it is | Use for | Status |
|---|---|---|---|---|---|
| obra/superpowers | https://github.com/obra/superpowers | MIT | About 15 software development process skills: brainstorming, writing-plans, TDD, systematic-debugging, code review, verification-before-completion, subagent-driven-development | Working procedures for builder and reviewer | not brought in |
| wshobson/agents | https://github.com/wshobson/agents | MIT | 199 job-role agents, 185 skills, grouped by plugin; includes multi-vendor format generators, validation, eval | Pick subagents and skills by job role; multi-vendor format generators for reference | not brought in |
| alchaincyf/nuwa-skill | https://github.com/alchaincyf/nuwa-skill | MIT | Ways of thinking of 14 real people (Munger, Feynman, Paul Graham, Karpathy, Taleb, Naval, etc.), with a distillation method, FIDELITY scores, and "what it cannot do" | Different perspectives in councils; the distillation method can evaluate others' roles | not brought in |
| msitarzewski/agency-agents | https://github.com/msitarzewski/agency-agents | MIT | 230+ non-programming job roles (about 18 departments: engineering, design, marketing, sales, finance, testing, etc.), each with mission, deliverables, process, success metrics | Work beyond code: marketing, finance, product, compliance | not brought in |
| anthropics/skills | https://github.com/anthropics/skills | Mostly Apache-2.0; check each skill | Official skill examples and the Agent Skills format spec; README marks them as demo and teaching material | Format standard and templates; `skill-creator` can run A/B comparisons with and without a role | xlsx, docx rewritten and brought in (see intake log); others not brought in |

- Notes per source: superpowers has its own process claims (e.g. delete code written before tests); take single skills only, not the whole pack; wshobson is large and uneven, pick only, not the whole pack; nuwa-skill's author says "public statements are not true beliefs", people are snapshots as of the research date, mostly in Chinese; agency-agents structure confirmed only from the README; sample files first.

## Intake log

Fields: Name｜Type (skill, subagent, person, book)｜Source URL｜commit SHA｜License｜Obtained｜Reviewer and date｜What changed｜Permissions (which row of `index.md`)｜Trial result｜Status (`candidate`, `reviewing`, `trial`, `adopted`, `rejected`)｜Last upstream check

| Name | Type | Source URL | commit SHA | License | Obtained | Reviewer and date | What changed | Permissions | Trial result | Status | Last upstream check |
|---|---|---|---|---|---|---|---|---|---|---|---|
| xlsx | skill | https://github.com/anthropics/skills/tree/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/skills/xlsx | e4bb5d960d87126ff3b3a8af1a104b7db67560ba | Apache-2.0 | 2026-11-25 | claude-code builder, card L####, 2026-11-25 | Taken: openpyxl guidelines rewritten as `20_shared/30_tools/skills/xlsx/SKILL.md`; recalculation uses `20_shared/30_tools/cli/office-com/` (Excel COM) instead. Not taken: upstream SKILL.md text, `recalc.py` (needs LibreOffice, not on this machine), `soffice.py` (compiles in temp and preloads native code) | general worker row | L#### A/B: after recalculation all 13 formula cache values present, 0 errors; without recalculation 13 cells had no cached value | adopted | 2026-11-25 |
| docx | skill | https://github.com/anthropics/skills/tree/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/skills/docx | e4bb5d960d87126ff3b3a8af1a104b7db67560ba | Apache-2.0 | 2026-11-25 | claude-code builder, card L####, 2026-11-25 | Taken: `scripts/office/validate.py` with `validators/`, `helpers/`, `schemas/`; `merge_runs.py`, `comment.py`, `templates/` unchanged, in `20_shared/30_tools/skills/docx/third_party/`; SKILL.md rewritten for Word COM tracked changes (`office-com docx-track --author`). Not taken: upstream SKILL.md text, `accept_changes.py` and `soffice.py` (need LibreOffice), the docx-js creation section (needs node, not needed) | general worker row | L#### A/B: Word COM 6 revisions, validate PASSED; L#### test: after author rewrite no logged-in user name in the file | adopted | 2026-11-25 |
