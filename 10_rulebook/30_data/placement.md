---
type: Rule
title: Placement
volume: data
status: draft
verified: {by: none, at: none}
---
# Placement

## Brief
Everything has exactly one location; place by ownership; only things used by two or more areas go into shared.
The repo root holds only allowlisted items; scratch goes only in `20_shared/20_work/scratch/`; no auto-loaded instruction files in the repo; in-file paths are relative to the repo root.
General matters are in the rulebook, single-project matters in the project definition, values in the settings table.

## Core
- **pl-01** Everything has exactly one location; elsewhere, reference the master copy instead of copying.
- **pl-02** The repo root holds only items listed in setting `common.layout.root_allowlist`. 〔check: root-allowlist〕
- **pl-04** Place by ownership: things used by only 1 project go in that project folder; only things used by two or more areas go into `20_shared/`.
- **pl-06** No auto-loaded instruction files anywhere in the repo: `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.cursorrules`, `.claude/skills/`, `.claude/agents/`. 〔guard: autoload-files〕
- **pl-07** `.claude/settings.json` holds only protective settings: permission rules and protective hooks that inject no text into AI.
- **pl-08** Scratch goes only in `20_shared/20_work/scratch/<card ID or date>/`; a tool's fixed scratch folder uses `<tool name>/`.
- **pl-09** Output for the user goes in its project or area, not in scratch.
- **pl-10** Runtime files (quota readings, session state, flags) go only in `20_shared/20_work/usage/`.
- **pl-12** One folder per tool, in `20_shared/30_tools/cli/<tool>/`; tools with a UI or a service go in `20_shared/30_tools/<tool>/`; skills go in `20_shared/30_tools/skills/<name>/`.
- **pl-13** Shared external reference material goes in `10_rulebook/80_library/`; material used by only 1 project goes in that project's `reference/`.
- **pl-14** Project folders always have `README.md`, `definition.md`, `card.md`; the rest follows the structure in Reference, created only when needed.
- **pl-15** The company area `30_workspace/10_company/` is exempt from structure rules; AI does not tidy or move things there on its own.
- **pl-16** References to things in the repo use paths relative to the repo root, without drive letter or the repo root's folder name; the separator is `/` (history files in Reference). 〔check: stale-paths〕〔check: path-sep〕
- **pl-17** Clearing scratch clears only scratch files this session created, using safe-delete. 〔check: scratch-stale〕

## Reference
### pl-01
- Read the target folder's `README.md` before placing.
- If unsure where something goes: judge ownership per pl-04; if still unclear, write it in the card's Open, put it in scratch for now, and do not invent a new folder.
- Credentials location: see secrets sc-02. pl-11 (credentials location) is retired, merged into sc-02; the rule ID is not reused.
- pl-03 (creating top-level folders or new areas) is retired, merged into au-06; pl-05 (where rules, project definitions, and settings go) is retired, merged into gv-03. Rule IDs are not reused (2026-11-29).

### pl-02
- Allowlist (current as of 2026-11-22):

| Item | Purpose |
|---|---|
| `README.md` | positioning, purpose of the rulebook, what each of the 4 folders holds |
| `10_rulebook/` | rulebook, settings, roles, reference material |
| `20_shared/` | each vendor's AI, work records, tools, credentials, trash folder |
| `30_workspace/` | `10_company/`, `20_personal/`, `30_projects/` |
| `90_archive/` | archive |
| `.git/`, `.gitignore`, `.gitattributes` | git |
| `.claude/` | only the protective `settings.json` (pl-07) |
| `.gitleaks.toml`, `.pre-commit-config.yaml` | pre-commit checks (secrets sc-10) |

- The master copy is setting `common.layout.root_allowlist` (currently 11 items, same as this table); this table follows the setting. Claude Code's root guard hook has its own implementation value `claude-code.hooks.root_guard_allow`, which must match.
- Enforcement: list the repo root items; anything not on the list is FAIL.

### pl-04
- Order for judging ownership: location stated in the card → project folder → area → `20_shared/`.
- If something used by only 1 project is later needed in a 2nd place: move it to shared and change the original to a reference. Moves follow lifecycle lc-08, lc-09.

### pl-06
- Reason: when an AI opened outside the repo or another vendor's tool comes in, these files are injected automatically and pollute the opening content. The rulebook is delivered only through the launcher.
- When a tool that only reads `AGENTS.md` needs it, export 1 copy from the rulebook master to outside the repo.
- Enforcement: pre-commit scans staged paths and blocks any listed file or folder name at any level; the check command also scans the whole work tree.
- The master list is setting `common.layout.autoload_files`.

### pl-07
- Allowed: `$schema`, `permissions` (generated from `10_rulebook/denylist.json`), hooks that only block and inject no text (e.g. root guard, blocking credential reads).
- Not here: model, hooks that inject text into AI, status line, environment variables. The launcher supplies these by argument or per-role settings files.
- Sessions not opened via the launcher are blocked only by this layer.
- Possible program check: top-level keys are only `$schema`, `permissions`, `hooks`, and the programs the hooks point to are in the registry.

### pl-08
- Card-ID folders keep multiple sessions' scratch from overwriting each other; work without a card uses `YYYYMMDD`.
- Tool-named scratch folders (e.g. `run-tests/`, `page-shot/`) are created and cleared by that tool.
- The whole scratch folder stays out of git. Anything to keep is moved to its proper location, not left in scratch.

### pl-10
- Fields and file names are set by the launch and handoff tools, documented in `20_shared/10_agents/claude-code/README.md`.
- Location setting: `common.session.runtime_dir`. The whole folder stays out of git.

### pl-12
- Folder structure: `<tool>.py`, `README.md`, `tests/`.
- Shared code components go in `20_shared/30_tools/components/`.

### pl-13
- Source card and original file formats: see sources sr-05 to sr-10.

### pl-14
```
<project>/
  README.md  definition.md  card.md      entry, project definition, project card (always)
  spec.json                              rules programs can query (only if needed)
  docs/  src/  tests/  data/  output/    plans and decisions, code, tests, data, deliverables
  reference/  changes/                   the project's own reference material, change proposals (only if needed)
  <subproject>/                          same structure; at least definition.md and card.md
```
- Possible program check: every project folder under `30_projects/` has these 3 files.

### pl-15
- Basis: the company area is the user's own space; AI does not tidy it on its own.
- When a card explicitly asks for work in the company area, touch only the files the card names.
- Existing Chinese folder and file names in the company area stay unchanged (naming nm-08).

### pl-16
- Form: `20_shared/30_tools/cli/check/check.py`. New text always uses `/`, in Markdown too; existing `\` in history files (cards, records, reviews) stays as written. Commands for PowerShell accept `/`.
- Enforcement of `/`: check `path-sep`, WARN only; looks only at changed files within the fm-02 scope, cards and reviews skipped (source: user decision).
- Programs find the repo root by walking up from their own location (the level holding both `10_rulebook` and `20_shared`), then append the relative path.
- Exception: for things outside the repo (user-level settings, external drives), write the full path and state which machine. `origins/` and review and build records citing the old repo `<舊夾>/` keep it as written.
- Enforcement: `stale-paths` scans for paths starting with a drive letter that point into this repo.

### pl-17
- Lesson 2026-11-21: clearing scratch deleted files a card still referenced; before clearing, search the whole repo for card references. Cards reference scratch by folder name only, not file names.
- Clear only files this session created in `scratch/<card ID or date>/`; leave others' files alone.
- Command: `python 20_shared/30_tools/cli/safe-delete/safe_delete.py <path> --reason <one sentence> --apply`; tool-named scratch folders use that tool's own cleanup command. The `Remove-Item` ban stands (lifecycle lc-01).
