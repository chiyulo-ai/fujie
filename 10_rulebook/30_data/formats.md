---
type: Rule
title: Formats
volume: data
status: draft
verified: {by: none, at: none}
---
# Formats

## Brief
Text uses Markdown (with front matter), structured data uses JSON and CSV, databases use SQLite; open formats first.
Vendor-specific things go only in that vendor's folder. Values for program matching are kept apart from text shown on screen.
External originals keep their original names and form.

## Core
- **fm-01** Open formats first: text in Markdown, structured data in JSON or CSV, databases in SQLite; produce proprietary formats only when the recipient requires them.
- **fm-02** Every `.md` has YAML front matter with required `type`, `title`, `status`. 〔check: md-frontmatter〕
- **fm-03** Front matter fields borrow OKF names and meanings: `type`, `title`, `description`, `status`, `verified`, `sources`, `stale_after`, `superseded_by`; custom fields follow naming nm-09.
- **fm-04** The allowed values of `status` depend on `type`, per the table in Reference; `deprecated` must have `superseded_by`. 〔check: md-frontmatter〕
- **fm-05** Text files use UTF-8 without BOM. 〔check: text-encoding〕
- **fm-06** Times for people in files use local time `YYYY-MM-DD HH:mm`; machine-read fields use ISO 8601 without time zone; dates in file and folder names are `YYYYMMDD`.
- **fm-07** JSON uses 2-space indentation, 1 root object per file; records appended one by one use JSON Lines.
- **fm-08** CSV row 1 is the header, comma-separated, quoting per RFC 4180.
- **fm-09** SQLite schemas go in `schema.sql` in the same folder; schema changes come with migration steps.
- **fm-10** Values for program matching are lowercase English, words joined by underscores; text shown on screen uses a separate mapping table; never match on display text.
- **fm-11** Rules for programs to read are JSON; rules for people are Markdown.
- **fm-12** Files only one vendor's tool understands go in `20_shared/10_agents/<vendor>/`, and that vendor's setting values in `10_rulebook/50_settings/agents/<vendor>/`; general content is not written in vendor-specific formats.
- **fm-13** External originals keep their original names and form: do not edit, annotate, or overwrite by conversion; derived files are saved as new files.
- **fm-14** Markdown body follows CommonMark plus GFM tables; footnotes only in the Reference layer.
- **fm-15** New files use LF line endings, `.bat` and `.cmd` use CRLF; when editing old files keep their line endings.

## Reference
### fm-01
- Reason: the user wants open source first and no vendor lock-in. Open formats stay readable across tools, AIs, and machines.
- Examples of required proprietary output: `.docx`, `.xlsx`, `.pdf` handed to the other party. The master copy stays in an open format or a regenerable source.
- Office files and PDFs are deliverables, not master copies of data.

### fm-02
- `type` values are not registered centrally; currently used: `Rule`, `Charter`, `Origins`, `Role`, `Skill`, `Reference`, `Readme`, `Note`, `Card`, `Project Definition`, `Record`, `Build Contract`, `Build Plan`, `Build Notes`, `Review`.
- Files whose external spec defines its own front matter follow that spec, then add `type`, `title`, `status`: `SKILL.md` must have `name`, `description`.
- Applies to documents the system writes itself. `10_rulebook/` (except `80_library\external\*\original\`, `private\`); folder READMEs, cards, skills, and tool READMEs in `20_shared/`; `README.md`, `definition.md`, `card.md`, `rules.md` at the root of each area and project in `30_workspace/`.
- Not checked: project data and deliverables, `20_shared/20_work/records/legacy/`, `records\raw\`, `20_shared/20_work/build/`, `20_shared/60_review/history/`, `20_shared/90_trash/`, `90_archive\`.
- Enforcement: each `.md` starts with YAML wrapped in `---` that parses to a mapping, and the 3 required fields are non-empty.

### fm-03
| Field | Meaning | Source |
|---|---|---|
| `type` | what this document is | OKF, required |
| `title` | name | OKF |
| `description` | when to read it (lets AI decide whether to read) | OKF |
| `status` | allowed values in fm-04 | OKF |
| `verified` | `{by, at}`: who checked it and when; the user writes `human:owner` | OKF |
| `sources` | list of sources, each with required `resource` | OKF |
| `stale_after` | date by which it should be rechecked | OKF |
| `superseded_by` | path of the replacement | OKF |
| `volume` | the rulebook volume it belongs to | custom |

- Borrow fields only; do not depend on OKF tools; OKF is still 0.x; evaluate full adoption at 1.0 or when mainstream tools support it natively.
- Last commit later than `verified.at` = changed but not yet reviewed; a program can compare with git history.
- `stale_after` reached = due for recheck, not an error.

### fm-04
| `type` | allowed `status` values |
|---|---|
| Rulebook types: `Rule`, `Charter`, `Origins`, `Role`, `Skill`, `Reference` (incl. source cards), `Readme`, `Note` | `draft`, `stable`, `deprecated` |
| `Card` | `todo`, `doing`, `blocked`, `review`, `done` |
| `Project Definition` | `draft`, `active`, `done`, `frozen`, `archived` |
| Build documents: `Build Contract`, `Build Plan`, `Build Notes`, `Review` | `active`, `done` (`Review` also `draft`) |
| `type` not in table | values not checked, only non-empty |

- Enforcement: look up by `type`; a value outside its allowed set is FAIL; `status: deprecated` without `superseded_by` is also FAIL.
- Basis: lead ruling 2026-11-22.

### fm-05
- Enforcement: the first 3 bytes are not `EF BB BF`; the whole file decodes as UTF-8. Scope: `.md`, `.json`, `.csv`, `.py`, `.ps1`, `.sh`, `.txt`, `.yaml`, `.toml`. Shares the same check with `engineering/code`.
- `.bat` and `.cmd` use ASCII only.
- Python file reads and writes always specify `encoding='utf-8'`.
- CSV exported for opening directly in Excel may have a BOM, with `-excel` in the file name; it is not the master copy.

### fm-06
- Examples: card Log line start `2026-11-22 03:00`; card `until: 2026-11-22T03:00`; file name `20261122.md`.
- Time zone is recorded in 1 place only, the machine setting (setting `machines.<machine>.timezone`), not in every field.
- Card fields and Log follow the card format (contract §7).
- Epoch seconds stay inside programs; convert to local time when writing to files for people.
- Basis: lead ruling 2026-11-22.

### fm-07
- Keys follow naming nm-09.
- A setting entry: `id`, `name`, `kind`, `value`, `status`, `implements`, `where`, `source` (settings volume).
- Large or frequently appended data uses JSON Lines (`.jsonl`, 1 record per line).

### fm-09
- Database files that can be regenerated from sources stay out of git; schema and regeneration commands go in git.

### fm-10
- Example: card `status: doing`, displayed as 「做中」 (doing).
- Mapping tables live in the program or project settings that use them; display names shared repo-wide go in `10_rulebook/glossary.md`.

### fm-11
- Projects: `definition.md` for people, `spec.json` for programs.
- Repo-wide values go in the settings table (`10_rulebook/50_settings/`), read directly by programs; programs do not keep their own copy of the numbers (governance gv-04).

### fm-12
- Example: Claude Code's launcher, hooks, and role settings files go in `20_shared/10_agents/claude-code/`; that vendor's limits, permissions, handoff values, etc. go in `10_rulebook/50_settings/agents/claude-code/`.
- The protective settings in the repo root `.claude/settings.json` are an exception (placement pl-07).
- Files exported from the rulebook master for a vendor's tool (e.g. `AGENTS.md`) go outside the repo, not inside.

### fm-13
- Reference library originals go in `original\`; summaries and text conversions go in the body of `source.md` or `derived\` (sources sr-08).

### fm-14
- When the launcher injects only Core, footnote definitions are absent and references dangle, so Core has no footnotes.
- Heading anchor rules differ across tools; link to a rule by its rule ID text, not by `#fragment`.

### fm-15
- Basis: `.gitattributes` is `* -text` (no line-ending conversion), so `.bat` keeps the CRLF it was written with.
- Possible program check: line endings of new files (not yet tracked by git) match their extension.
