---
type: Rule
title: Naming
volume: data
status: draft
verified: {by: none, at: none}
---
# Naming

## Brief
Folder names, file names, identifiers, and setting keys are in English; code files follow each language's conventions.
Body text uses Taiwan usage; technical terms stay in the original. One thing has only one name; check `10_rulebook/glossary.md` before using a new term.
Current file names carry no version; old versions live in git.

## Core
- **nm-01** Folder names, file names, identifiers, and setting keys are in English.
- **nm-02** File and folder names use only ASCII letters, digits, and `-`, `_`, `.`; no spaces, full-width characters, or brackets; no names in the same folder that differ only by case; no Windows reserved names. 〔check: filename-chars〕
- **nm-03** Ordinary folder and file names use lowercase kebab-case; those needing a fixed order get an `NN_` prefix, numbered in steps of 10. Files named by an ID from a numbering tool (cards, reviews, build reports) keep the ID's case.
- **nm-04** Code files follow language conventions: Python `snake_case.py`, tests `test_*.py`; JS and TS kebab-case; PowerShell `Verb-Noun.ps1`.
- **nm-05** Folder names use industry-standard names first: `src`, `tests`, `docs`, `data`, `output`, `reference`, `config`, `assets`.
- **nm-06** Current file names carry no version or date; dates are used only for records, snapshots, backups, the trash folder, and client final documents kept out of git, written `YYYYMMDD`.
- **nm-07** External originals (contracts, license files, external specs, downloaded files) keep their original names.
- **nm-08** The company area `30_workspace/10_company/` and files the user placed themselves are exempt from nm-01 to nm-06; AI does not rename them on its own.
- **nm-09** Custom front matter keys and JSON keys use lowercase snake_case, unabbreviated; for setting IDs only the last segment follows this, and the table segment keeps the folder or tool name; keys of external formats follow the original spec.
- **nm-10** Card file names are `<id>_<short name>.md`, short name in English kebab-case; the id comes from the numbering tool.
- **nm-12** One thing has only one name, per `10_rulebook/glossary.md`.
- **nm-13** Check the glossary before using a new term; do not invent metaphors outside it.
- **nm-14** When replacing an old name, change the wording across the whole repo at once.
- **nm-15** Rulebook citations give volume, part name, and rule ID, e.g. `data/naming nm-03`.
- **nm-16** When a folder has a Chinese name, register it in that folder's `README.md`; when the user uses the Chinese name, AI maps it to the path.

## Reference
### nm-01
- Reason: command lines, batch files, and various tools handle non-ASCII paths inconsistently; Chinese paths break builds and commands.
- Body text, UI text, and document titles are not bound by this rule; they follow ex-01.

### nm-02
- Allowed characters: `A-Z a-z 0-9 - _ .`. Names may start with `.` or `_` (`.gitignore`, `_template.md`).
- Case-only differences: Windows treats them as one file; copied to the Linux machine they become two, overwriting each other or breaking references.
- Windows reserved names (case-insensitive, any extension): `CON`, `PRN`, `AUX`, `NUL`, `COM1`–`COM9`, `LPT1`–`LPT9`.
- Exceptions (not checked):
  - Company area `30_workspace/10_company/` (nm-08)
  - External originals (nm-07)
  - Old Chinese names kept in a project because code and data reference each other: listed in that project's `README.md` and in `naming_exceptions` of `spec.json`
  - `90_archive/`, `20_shared/90_trash/` (kept as-is)
- Enforcement: walk the work tree (skipping `.git\` and the exceptions above); a name with characters outside the list, case-only duplicates in a folder, or a reserved name is FAIL. The master exception list is setting `common.layout.naming_exempt_paths`.

### nm-03
- Examples: `20_shared`, `sample-shelf`, `safe-delete`.
- File names conventionally in caps stay so: `README.md`, `SKILL.md`, `LICENSE`, `NOTICE`.
- Prefix numbers step by 10 to allow inserts; `90_` is reserved for the archive and trash folders.

### nm-04
- PowerShell uses approved verbs (`Get-Verb`) and does not share names with built-in aliases.
- New tools in this repo are all Python (engineering volume); `.ps1` is only a launch shell.

### nm-06
- Old versions are not saved as copies (lifecycle lc-06).
- A date may be the whole name (`records\user\20261122.md`) or follow the name; consistent within a folder.
- Client documents kept out of git: old versions cannot be retrieved from git, so final file names carry a date `_YYYYMMDD` and old files are not changed; consistent with `domains/documents` dc-16. During drafting, overwrite directly without a date.
- Official documents in the company area carry no date: there is only 1, and conditions for issuing `_v2` follow `domains/documents` dc-18.
- Backup file names carry a date (lifecycle lc-17: each full new backup is told apart by date).

### nm-07
- Derived files (text conversions, summaries) get their own names and do not overwrite the original (formats fm-13).
- Meaningless original file names in the reference library are renamed `<slug>-<version>.<ext>` (sources sr-08).

### nm-08
- Basis: the company area is the user's own space; AI does not tidy it on its own.
- When a card explicitly asks for a new file in the company area, the new file follows nm-02; existing Chinese folder and file names stay unchanged.

### nm-09
- Examples: front matter `stale_after`, `rules_ref`; settings `common.session.handoff_point`, `tools.run-tests.timeout_seconds`, `claude-code.hooks.root_guard`.
- Table segments (`claude-code`, `run-tests`, `safe-delete`) are vendor or tool IDs; they keep their folder names and may contain `-`.
- External formats follow the original spec: `package.json`, Claude Code's `settings.json` (camelCase), `name` and `description` in `SKILL.md`.
- The old rule "JSON keys camelCase" is dropped: the OKF fields borrowed for front matter are snake_case, and one repo does not mix both.

### nm-10
- Examples: `M0001_lead.md`, `S####_lead-travel.md`, `W####_rulebook-data.md`. id prefix by role: W worker, S sub-lead, M lead; old cards keep L (laptop) or X (Linux). Lead card short names start with `lead`.
- The Chinese title goes in the card's front matter `title`.
- Card fields and status values follow the card format (collaboration volume). The session name format is set by the launcher.
- Possible program check: file names in the card folder match `^[LXWSM]\d{4}_[a-z0-9-]+\.md$` (templates excepted).

### nm-12
- Glossary columns: standard term｜English｜meaning｜retired old terms.
- When talking to the user, use plain fixed names, not internal IDs.

### nm-13
- To add a name, update the glossary first, then use it.
- "Metaphor" means calling a system thing by an everyday object (e.g. the old repo's 「棒」). Names already in the glossary are not invented.

### nm-14
- Bulk renames use skill `rename`: map-driven, dry run by default; longer terms first, word boundaries for English, deepest first.
- Afterward, confirm by full-text search that the old term has 0 hits (except the glossary's retired-terms column, `origins\`, and the archive).
- References after path and file renames: see lifecycle lc-09.

### nm-15
- Rule IDs are stable and never reused; citations do not say "section N".

### nm-16
- 常用的中文叫法：規章＝`10_rulebook`、共用＝`20_shared`、工作區＝`30_workspace`、公司＝`30_workspace/10_company`、個人＝`30_workspace/20_personal`、專案＝`30_workspace/30_projects`、帳密＝`20_shared/40_identity`、垃圾夾＝`20_shared/90_trash`、封存＝`90_archive`。
- Speech-input typos are not listed in a mapping table; interpret from context.
