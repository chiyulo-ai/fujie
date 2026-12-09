---
type: Role Index
title: Role index
status: draft
---
# Role index

Role files say how the role works and where to look. A sentence that adds an obligation, a trigger, or a permission is a rule and lives in the rulebook; role files cite it by part name, rule ID, or setting id. Command recipes for existing rules may stay in role files, but must not add an obligation, a trigger, or a permission.
The master copy of permissions is `general/authority` au-01. Section 2 of this file only states each cell's enforcement and each vendor's mapping; it does not claim to be the master and is never wider than au-01.

## 1 Roles

| Layer | Role | File | Does | Tier | Bundle |
|---|---|---|---|---|---|
| 0 | user | — | Sets direction, decides, reviews outcomes | — | — |
| 1 | lead (only one) | `lead.md` | Single point of contact; sets goals and acceptance, splits cards, dispatches, verifies, collects reports, reports to the user. No detail work | Rotates per setting `common.models.lead_rotation`; the launcher picks from the launch record; rs-08 does not downgrade it (`exempt_roles`) | `lead` |
| 2 | sub-lead (`sub-<line>-<term>`) | `sub-lead.md` | Opened only when needed, closed when done; manages cards and workers in 1 scope | `strong/medium`; no `frontier` unless the user specifies it (rs-02) | `sub-lead` |
| 3 | worker: builder | `functional\builder.md` | Writes code, tools, tests | `strong/medium` | `worker` |
| 3 | worker: researcher | `functional\researcher.md` | Verifies, selects options, gathers sources; delivers conclusions and evidence | `strong/medium` | `worker` |
| 3 | worker: designer | `functional\designer.md` | Proposals for screens, interaction, menu pages, data structures | `strong/medium`; no `frontier` (rs-02) | `worker` |
| 3 | worker: writer | `functional\writer.md` | Text for docs, guides, rulebook drafts, reports | `strong/medium` | `worker` |
| 3 | worker: reviewer | `functional\reviewer.md` | Accepts others' cards; has not seen the process | `strong/medium` | `reviewer` |
| 3 | worker: operator | `functional\operator.md` | Moves files, renames, cleans up, runs checks, machine settings | `standard/medium`; `strong/medium` when judgment is needed | `worker` |
| — | subagent, read-only type | (definition supplied by launcher) | Short, independent, conclusion only: read files, look things up, review external roles | Per setting `common.models.role_tiers`; for simple tasks the opener may pick a lower tier (rs-13) | `baseline` |
| — | subagent, build type | (definition supplied by launcher) | Edits files the caller names: format conversion, mechanical edits | Per setting `common.models.role_tiers`; for simple tasks the opener may pick a lower tier (rs-13) | `baseline` |
| — | assistant | `assistant.md` | Personal assistant; records things the user mentions in passing | `strong/medium` | `worker` |
| — | external role (on trial) | `imported\` | A role someone else built online, during trial | Per role file | `worker` |

- The master for tiers is setting `common.models.role_tiers` (rs-02); the table above is a copy; on mismatch, follow the setting.
- Opening bundle = role front matter `rules` ∪ project definition `rules` ∪ card `rules`, then Charter and each part's Brief added per front matter `bundle`. Mapping: `10_rulebook/bundles.json`.
- Front matter `rules` lists the parts this role gets at start, at the level `role_rules` in `10_rulebook/bundles.json` sets (currently Brief); the launcher removes duplicates.
- In the `worker` bundle, `general/expression` gives only the report format; the bundle handles it, role files do not list it.
- For now lead dispatches only Claude sessions. The user opens other vendors' AIs directly; card and report formats are the same.
- Tier mapping: `10_rulebook/50_settings/common/models.json`. Role files do not name models.

## 2 Permission enforcement

Whether each cell is allowed and whom to ask: per au-01 (Reference of `10_rulebook/00_general/authority.md`). Roles or actions au-01 does not list are forbidden.
This table only says what blocks each au-01 cell.

Enforcement marks:
- 〔deny〕`permissions.deny` in the role settings file, tools removed by launch flags, `tools` in subagent definitions. Blocked by code.
- 〔hook〕PreToolUse hook blocks by path or command and replies 「已擋下。記進卡的 Open，改做下一項」.
- 〔半〕Without an OS sandbox (native Windows; Linux or macOS without one configured): only built-in file tools and recognized commands are caught; scripts opening files on their own are not.
- 〔規〕Rulebook only; spot-checked afterward.
- 〔—〕au-01 says "do"; no enforcement needed.

Columns follow au-01:

| Role＼Action | Write within card scope | Write outside scope, delete | Open session | Open subagent | commit | Change rulebook, settings, hooks | Red line (au-04) | Read secrets |
|---|---|---|---|---|---|---|---|---|
| lead | 〔—〕 | 〔hook〕〔半〕; delete: 〔deny〕〔hook〕 | 〔—〕 | 〔—〕 | 〔—〕 | 〔hook〕 | 〔deny〕〔hook〕 | 〔deny〕 |
| sub-lead | 〔規〕(own scope) | 〔hook〕〔半〕; delete: 〔deny〕〔hook〕 | 〔規〕(own scope) | 〔—〕 | 〔—〕 | 〔hook〕 | 〔deny〕〔hook〕 | 〔deny〕 |
| worker | 〔hook〕〔半〕(card Scope) | 〔hook〕〔半〕; delete: 〔deny〕〔hook〕 | 〔deny〕 | 〔hook〕(read-only type only; counts per rs-19) | 〔—〕 | 〔hook〕 | 〔deny〕〔hook〕 | 〔deny〕 |
| reviewer | 〔hook〕〔半〕(review result file only) | 〔hook〕〔半〕; delete: 〔deny〕 | 〔deny〕 | 〔hook〕(read-only type only; counts per rs-19) | 〔deny〕 | 〔hook〕 | 〔deny〕〔hook〕 | 〔deny〕 |
| assistant | 〔hook〕〔半〕(assistant folder) | 〔hook〕〔半〕; delete: 〔deny〕 | 〔deny〕 | 〔deny〕 | per au-01 | 〔hook〕 | 〔deny〕〔hook〕 | 〔deny〕 |
| subagent, read-only type | 〔deny〕(Write, Edit, shell tools removed) | 〔deny〕 | 〔deny〕 | 〔deny〕(Agent removed) | 〔deny〕 | 〔deny〕 | 〔deny〕 | 〔deny〕 |
| subagent, build type | 〔hook〕〔半〕(files the caller names) | 〔hook〕〔半〕; delete: 〔deny〕〔hook〕 | 〔deny〕 | 〔deny〕(Agent removed) | 〔規〕 | 〔hook〕 | 〔deny〕〔hook〕 | 〔deny〕 |
| external role (on trial) | 〔hook〕〔半〕(trial folder only) | 〔hook〕〔半〕; delete: 〔deny〕 | 〔deny〕 | 〔deny〕 | 〔規〕 | 〔hook〕 | 〔deny〕(external tools other than WebFetch removed)〔hook〕 | 〔deny〕 |

- The assistant and build-type subagent rows: per the assistant row and subagent (build type) row of au-01.
- Moving files you created within card scope and no longer need into the trash folder counts as "write within card scope", not "delete". Real deletion (`Remove-Item`, recursive delete) is forbidden for all; the denylist blocks it.
- Paths covered by reading secrets: master list `10_rulebook/denylist.json`.
- Vendor mapping: Claude Code's 〔deny〕〔hook〕 live in `20_shared/10_agents/claude-code/`; each rule's guard and check are registered in `10_rulebook/enforcement.json` (rule ID → mechanism name and implementing file). Other vendors: keep these columns, write 1 extra "column → that vendor's mechanism" map in that vendor's folder.
- None of the enforcement above has been tested. Until tested, treat 〔deny〕〔hook〕 cells as 〔規〕.
- Actions beyond au-01 go upward: worker → sub-lead or lead → user.

## 3 L1–L5 spoken mapping

L1–L5 were former action risk levels. The numbers are not a master; they may still be said aloud, with a fixed mapping:

| Spoken | Original meaning | au-01 column |
|---|---|---|
| L1 | Read-only, no report needed | Read inside the folder (au-01 Reference) |
| L2 | Create or edit within writable paths, report after | Write within card scope |
| L3 | Edit, move, delete outside the paths | Write outside scope, delete |
| L4 | Change rulebook, settings, hooks, check code | Change rulebook, settings, hooks |
| L5 | Change principles, push, external, paid, new schedule | Red line (au-04) |

- User says "L4 approved" = batch grant for the "change rulebook, settings, hooks" column; "L5 approved" is not valid: each L5 action still needs explicit per-instance consent (au-01).

## 4 Adding a new type

- Condition per ro-09: the same kind of task appears setting `common.roles.new_type_evidence` times｜the general types do it poorly (redone, rejected, or the same explanation added to cards again and again).
- lead may add one without asking the user: add 1 file in `functional\`, format per ro-08 and the existing 6 types (within 40 lines); add 1 row to section 1 of this file; record 1 line in the lead card's Decisions (date, type name, basis card ID).
- A new type's permissions may only narrow the worker row, never widen; widening means changing au-01, which is the "change rulebook" column.
- External roles follow the 5 steps in `imported\README.md`, not this section.
