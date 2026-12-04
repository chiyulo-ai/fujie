---
type: Rule
title: Architecture
volume: engineering
status: draft
verified: {by: none, at: none}
---
# Architecture

## Brief
Dependencies are one-way: projects, skills → shared components → external packages; when reversed, extract a component. Don't reinvent the wheel: repo → official → open source → write your own; self-written code over 50 lines first looks for usable snippets; over 300 lines, or involving parsing untrusted input, encryption, or authentication, use mature open source. Only things used in two or more places go into shared; interfaces are fixed, business numbers are passed in by the caller.

## Core
- **ar-01** Code has 3 kinds: skill (a folder with `SKILL.md`), CLI tool (has a command entry), component (loaded by other code).
- **ar-02** Only code used by 2 or more projects or areas goes in the shared tools folder; code used by only 1 skill goes in that skill's folder.
- **ar-03** 1 purpose has only 1 skill or tool; subcommands are not split out; if too large, split files, not skills.
- **ar-04** Skills specific to one vendor's agent go only in that vendor's folder; shared tools do not go there.
- **ar-05** Dependencies are one-way: projects, skills → components → external packages; skills and components do not load projects. 〔check: ar-dep-direction〕
- **ar-06** When a dependency is reversed, extract a component; do not change callers to fit.
- **ar-07** Component interfaces are fixed, not copied and edited separately; business numbers are passed in by the caller.
- **ar-08** When changing an interface, change all callers at once, or keep the old signature forwarding with a stated deadline.
- **ar-09** Cross-layer data access: queries go through CLI + JSON; stateful things load the component directly.
- **ar-10** Define the need first, then look for existing solutions, in order: repo → official → open source → write your own.
- **ar-11** Self-written code within 50 lines: just write it; 51–300 lines: first look for usable snippets; over 300 lines, or involving parsing untrusted input, encryption, or authentication: use mature open source. If nothing qualifies, report before writing your own.
- **ar-12** Before adopting open source, check: license is MIT, BSD, Apache-2.0, or ISC; not archived; updated in the last 12 months. Stars are only a first filter; report other licenses first.
- **ar-13** Unlicensed, GPL, and AGPL code is not copied into the repo; it may be called externally.
- **ar-14** Adopted packages and tools are pinned to versions; upgrading is 1 job with a card, never automatic.
- **ar-15** Copied-in code is not reformatted; keep the license file in the same folder; README records URL, commit, and what changed.
- **ar-16** Every external tool and package has 1 entry in setting `tools.external`; unregistered ones are not used.
- **ar-17** If the official side offers the same function, use the official one; keep only 1 tool for the same job.
- **ar-18** Selection is mainly open source; for solutions that lock into a single vendor, first report the cost and fallback.

## Reference
### ar-01
- Classify in order: has `SKILL.md` → skill; otherwise has a command entry → CLI tool; otherwise → component.
- Locations: skills in `20_shared/30_tools/skills/<name>/`; CLI tools in `20_shared/30_tools/cli/<tool>/`; components in `20_shared/30_tools/components/<component>/`.
- Skill folders: `SKILL.md` within 150 lines, overflow moved to `references\` in the same folder; the top level holds only `SKILL.md` and package config files.
- Skills are plain Markdown, delivered via the opening bundle's skill list, never placed in auto-loaded locations (placement pl-06).

### ar-02
- Code used by only 1 project stays in that project folder. Move it to shared only when a 2nd place needs it; whoever moves it updates references in the same batch (lifecycle lc-09).
- Templates (files copied and edited in each place) are not components; they go in project folders.
- Subfolders of the shared tools folder: `cli/`, `skills/`, `components/`, and UI or service tools `backup/` (placement pl-12).

### ar-04
- Example: hooks and launchers usable only by Claude Code go in `20_shared/10_agents/claude-code/`. Tools other vendors' AI can also use go in `20_shared/30_tools/`.

### ar-05
- Direction:
```
專案、skill  →  零件  →  外部套件
CLI 工具     →  零件  →  外部套件
```
- CLI tools do not load each other; to share, extract a component.
- Enforcement `ar-dep-direction`: regex scans code files under `20_shared/30_tools/components/` (`.py`, `.mjs`, `.js`, `.ps1`, `.sh`); `30_workspace|30_projects` is a hit. Documents and `node_modules\` are not scanned.
- Skill code may reasonably write to workspace locations (e.g. creating project folders); programs cannot tell "reading/writing data" from "loading code", so the skill half is reviewed by AI.
- When a tool needs to read project data, the caller passes the path as a parameter; components do not hard-code project locations.

### ar-07
- Interface size limits follow backend be-13 (applies to APIs, CLI parameters, and component functions alike).

### ar-08
- Old signature forwarding: the old function only calls the new one, with a comment stating the removal date and card ID. When due, a follow-up card of the interface-changing card removes it.
- After an interface change, run all callers' tests (testing te-10).

### ar-09
- Query example: the tool prints 1 line of JSON to stdout, and the caller parses it; errors follow code co-03, co-04.
- Stateful examples: ID allocation, locks, queues are used by loading the same component, not relayed through a CLI.

### ar-10
- Repo: the shared tools folder, other projects, source cards in `10_rulebook/80_library/`.
- Official: the language's standard library, OS built-ins, the vendor's official features (hooks, status line, launch arguments).
- Open source: the 3 checks in ar-12.
- Record the search on the card: where you looked, candidates, reasons for rejection.
- Inventoried and ready to use (checked 2026-11-21):

| Purpose | Existing tool | License | Usage |
|---|---|---|---|
| Pre-commit checks | pre-commit (or compatible prek) | MIT | use directly |
| Secret scanning | gitleaks | MIT | use directly |
| JSON schema checks | check-jsonschema | Apache-2.0 | use directly |
| Banned strings | pre-commit's pygrep | MIT | use directly |
| Banned syntax structures | ast-grep | MIT | use directly |
| CSS checks | stylelint | MIT | use directly |
| Accessibility checks | axe-core CLI, pa11y | MPL-2.0, LGPL-3.0 | external call only |
| Send to recycle bin | send2trash | BSD-3-Clause | use directly |
| Markdown to HTML | Python-Markdown | BSD-3-Clause | use directly |


### ar-11
- Line counts are estimated self-written code, excluding tests and blank lines.
- Examples of "parsing untrusted input": HTML, PDF, archives, external JSON or YAML, URLs.
- "Mature" follows ar-12.
- If nothing qualifies: write in the card's Open where you looked and why each failed, then write your own; do not stop and wait.

### ar-12
- Read the license from the repo's LICENSE file, not only the platform's detected value. Additional clauses (e.g. Commons Clause) and non-standard terms are not accepted.
- LGPL and MPL count as "other licenses": report first. axe-core and pa11y are listed as external-call candidates by design §17; not yet reviewed by the user.
- The 1,000-star threshold only narrows candidates; it is not a qualification.
- Also check 4 things and record them in the registry:
  - Runs on both Windows and Linux. If the README doesn't say, try it locally first.
  - Dependency count: prefer a single executable or pure Python.
  - Data destination: whether it stores input locally, sends it out, or uses it for training. If so, send no secrets or personal data (secrets).
  - Research-preview or experimental features: record the version at the time and retest after upgrading.

### ar-14
- pre-commit: `rev:` uses a tag or commit SHA, not a branch.
- npm: `npx 套件@x.y.z`, or write the exact version in `package.json` and commit the lock file.
- pip: `requirements.txt` writes `套件==x.y.z`.
- Enforcement: see delivery dl-03.

### ar-15
- "Not reformatted": do not change formatting, file order, or naming, so it can be diffed against upstream later.
- Files in the same folder: `LICENSE-<source>` (full original license), upstream `NOTICE` if present, and `README.md` recording upstream URL, commit or version, which files were taken, and what changed.
- Keep the original author's license notice in file headers.

### ar-16
- Registry: setting `tools.external` (`10_rulebook/50_settings/tools/registry.json`).
- Fields per entry: `name`, `url`, `license`, `version`, `use` (purpose), `mode` (`copy` or `external`), `added` (date adopted), `owner` (who handles upgrades).
- Source cards for reference material and spec originals are in `10_rulebook/80_library/` (sources). No duplicate registration: if a source card exists, `url` may point to it.
- If the version cannot be found, write `unknown` and fill it in later; `unknown` does not qualify.

### ar-18
- Openness of file formats: see formats. Vendor-specific things go only in that vendor's folder (ar-04).
- "Fallback" states: which files must change to replace it, and how data is exported.

### Optional program checks
- `ar-external-registry` (ar-16): Python standard library reads `tools.external`; each entry has all 8 fields; `license` is in ar-12's accepted list, or `mode` is `external`; `version` is not `latest`, `*`, `unknown`, or a branch name.
