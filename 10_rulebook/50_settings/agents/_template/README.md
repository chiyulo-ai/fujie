---
type: Template
title: Settings template for a new AI
status: draft
---
# Settings template for a new AI

When adding 1 new AI vendor (e.g. codex, gemini, deepseek), copy this folder to `agents/<vendor>/`, replace `<vendor>` in the 6 JSON files with that vendor's id (e.g. `example-vendor`), replace `common.<area>.<name>` with a real `common.*` id, fill each entry, and delete the copied `README.md`. This folder starts with `_`, so `settings.py` does not read it. Steps: `20_shared/30_tools/skills/add-agent/SKILL.md`.

## 5 deliverables
| Item | Where | Done when |
|---|---|---|
| Launcher | `20_shared/10_agents/<vendor>/launch.md` (code, if any, in `launch/`) | Applies settings per role; no-pause flags; first prompt names only the card; finds the repo root by walking up to the folder holding both `10_rulebook` and `20_shared` |
| Denylist mapping | `20_shared/10_agents/<vendor>/denylist-map.md` | Every entry in `10_rulebook/denylist.json` has a row with this vendor's mechanism, or "rules only" plus a gap-table row |
| Gap table | `20_shared/10_agents/<vendor>/gaps.md` | Each hook-driven duty has a substitute or a manual step (vendors without hooks: extract the transcript with a script at handoff) |
| Smoke test | `20_shared/10_agents/<vendor>/smoke-test.md` | Log in with a subscription account (not an API key); 1 worker finishes 1 small card; quota is readable or noted as unreadable; 1 denylist hit is refused without stopping |
| Settings sub-tables | `10_rulebook/50_settings/agents/<vendor>/` | 6 sub-tables filled; each entry points back to `common` via `implements`; after `settings.py index --apply`, `settings.py check` has no more FAIL than before and none naming the vendor |

## 6 sub-tables
| File | Covers | Must have at least |
|---|---|---|
| `limits.json` | Quota windows, conversation length, output limits | Handoff point (implements `common.session.handoff_point`), quota reading source, whether overage charges money |
| `launch.json` | Launcher and flags | Role-to-model map, no-pause flags, no modes that charge money directly |
| `permissions.json` | Permission mode and denylist | Prompts turned into denials (implements `common.autonomy.deny_instead_of_prompting`) |
| `hooks.json` | Hooks or substitute mechanisms | How the stop gate, saving the final reply, and blocked-action records each work; if impossible, write `kind: unset` and the reason |
| `handoff.json` | Handoff | Opening the successor, closing the predecessor, standby |
| `models.json` | Models, prices, plan limits, verification date | 1 entry per tier; consistent with this vendor's column in `common.models.tiers` |

## Rules
- No second copy of a number outside the sub-tables: launchers and tools read via `load_value(<id>)`.
- Folders that must not be sent out go into `<vendor>.permissions`; `40_identity` is never sent.
- Mistakes only this vendor makes go into that vendor's `notes.md`, injected only to it.
