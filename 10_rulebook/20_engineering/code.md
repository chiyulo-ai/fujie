---
type: Rule
title: Code
volume: engineering
status: draft
verified: {by: none, at: none}
---
# Code

## Brief
File headers state purpose, usage, exit codes. Output `[tool] OK｜WARN｜FAIL｜STOP｜SKIP`; exit code 0 success, 1 refused or problems found with no files changed, 2 failed midway. State-changing tools dry-run by default and execute only with `--apply`; paths are written whole, relative to the repo root; UTF-8 without BOM. Change only the card's scope; record and report problems noticed along the way.

## Core
- **co-01** The first 10 lines of the file header state 3 items: purpose, usage, exit codes. 〔check: co-header〕
- **co-02** One folder per tool: code, `README.md`, `tests\`. README states purpose, usage, parameters, exit codes, how to roll back.
- **co-03** Each output line is `[工具名] OK｜WARN｜FAIL｜STOP｜SKIP 訊息`.
- **co-04** Exit codes: 0 success; 1 refused with no files changed, or a check tool found problems; 2 failed midway. Hooks follow their vendor's protocol.
- **co-05** State-changing tools dry-run by default and execute only with `--apply`.
- **co-06** When a path parameter is relative, first convert it to absolute using the current directory and print it.
- **co-07** The repo root is found by walking up from the file's location; code never hard-codes drive paths; path constants are gathered in 1 place. 〔check: co-no-abs-path〕
- **co-08** Reads and writes always specify UTF-8 without BOM. Edits keep the original line endings; new files use LF, `.bat` CRLF. 〔check: text-encoding〕
- **co-09** `.bat` and `.cmd` contents are ASCII only; non-ASCII paths are computed at runtime. 〔check: co-bat-ascii〕
- **co-10** Logic in shared tools and hooks uses Python 3, standard library only by default, running on both Windows and Linux; `.ps1` and `.sh` are only launch shells.
- **co-11** Python entry points use `sys.exit(main())` and `argparse` for parameters; other languages follow Reference.
- **co-12** Comments state only what the code doesn't show. Comments and identifiers are in English; output for people uses Taiwan Mandarin usage.
- **co-13** Logs go in `20_shared/20_work/usage/logs/<tool>/<yyyyMMdd>.log`, tab-separated, column 1 is the time.
- **co-14** Before starting a child process, confirm the paths it reads and writes match the parent's.
- **co-15** Write files with edit tools or the program's file API, never by building content in shell strings.
- **co-16** When changing scripts that multiple sessions read: edit a copy first, test it, then overwrite the whole file.
- **co-17** Change only the card's scope; record and report problems noticed along the way instead of fixing them on the side.
- **co-18** Build the minimum usable version first; check the external specs and limits involved before writing.
- **co-19** Paths in docs, settings, and code constants are written whole, relative to the repo root, never split and joined.

## Reference
### co-01
- The 3 items in order within the first 10 lines; `#` comments or docstrings both work.
- Prefixes in English or Chinese are accepted; new code uses English:
  - Purpose: `Purpose:`｜`用途：`; or state the purpose directly on the first line of the header comment or docstring.
  - Usage: `Usage:`｜`用法：`.
  - Exit codes: `Exit codes:`｜`結束碼：`; existing tools' `Exit:` also counts.
```python
"""Purpose: list cards whose state is stale
Usage: python card_list.py [--apply]
Exit codes: 0 ok, 1 refused (nothing changed) or problems found, 2 failed midway
"""
```
- With a shebang or encoding declaration, the 3 items follow it. PowerShell, Bash, Node use their own comment symbols with the same prefixes.
- Enforcement `co-header`: regex scans the first 10 lines; each of the 3 items must match once; missing any is a hit:
  - Purpose: `(Purpose|用途)\s*[:：]`, or the first non-empty, non-shebang, non-encoding line of the header is a comment or docstring with text (`^\s*(#|//|"""|''')\s*\S`).
  - Usage: `(Usage|用法)\s*[:：]`.
  - Exit codes: `(Exit codes|Exit|結束碼)\s*[:：]`.
- Scope: code files with a command entry under `20_shared/30_tools/cli/` and `20_shared/10_agents/`; `tests\` is not checked.

### co-02
- Folder layout:
```
cli\<tool>\
  <tool>.py
  README.md
  tests\test_<name>.py
```
- README's 5 items: purpose, usage (pasteable commands), parameters, exit codes, how to roll back (what changed, how to revert).
- Run commands once before writing them into the README (testing te-14).

### co-03
- Format: `[<tool>] <OK|WARN|FAIL|STOP|SKIP> <message>`, 1 line per item.
```
[safe-delete] OK moved 3 files to 20_shared/90_trash/yyyyMMdd
[safe-delete] OK 乾跑：將搬 3 個檔；加 --apply 才搬
[safe-delete] FAIL hash mismatch: a.txt
[bundle] STOP over limit: lead 16,480 > 16,000
[check] SKIP spec-commands: no spec.json found
```
- `OK` done｜`WARN` done but something needs attention｜`FAIL` this item failed｜`STOP` refused or aborted｜`SKIP` item not applicable or nothing to check (for check tools).
- Results for programs use `--json` separately, printing 1 line of JSON to stdout; status lines then go to stderr.
- Messages state full paths and numbers.

### co-04
- 1: bad parameters, unmet preconditions, dry run found it can't be done; guaranteed no files changed. Check tools that find FAIL also return 1.
- 2: failed after changing some things; the message states how far it got and how to roll back.
- Hook exit codes follow that vendor's AI hook protocol (e.g. the code for blocking an action is set by the protocol); this rule does not apply.

### co-05
- Dry run prints each thing it would do and the counts; the message states "dry run" (乾跑) and `--apply`.
- Parameter names: Python, Node, Bash use `--apply`; PowerShell launch shells use `-Apply` and pass it through unchanged.
- Read-only tools need no `--apply`.

### co-06
- Print the converted absolute path on the first output line for checking.
- Build paths with `pathlib` (Python) or each language's path API, not string concatenation; `pathlib` takes whole repo-root-relative strings (co-19).
- Normalize received paths first; for range limits follow backend be-14.

### co-07
- Root detection: walk up from the code file's own location to the level holding both `10_rulebook` and `20_shared`. Do not rely on `.git`, any instruction file, or the current working directory.
- Code inside projects: the root is the project folder, derived from the file location; paths are gathered in 1 path file in the project (e.g. `paths.py`).
- Locations of external tools and data go in settings or environment variables, read by the path file.
- Enforcement `co-no-abs-path`: regex scans code files (`.py`, `.mjs`, `.js`, `.ps1`, `.sh`, `.bat`, `.cmd`); `["'][A-Za-z]:[\\/]` or `["']/(home|Users)/` is a hit. `tests\` and READMEs are not checked; the existing `20_shared/30_tools/dashboard/app/web/mock/_gen_mock.py` is on the allowlist.

### co-08
- Lesson 2026-11-21: Python `subprocess` text mode on Windows turns `\n` into `\r\n`, so file names git reads from stdin get an extra `\r`; pass bytes, or use `-z` for NUL separation.
- Python: `open(p, encoding='utf-8', newline='')` keeps original line endings.
- Printing Chinese on Windows: `sys.stdout.reconfigure(encoding='utf-8')`.
- Enforcement `text-encoding`: the same check as formats fm-05. Regex scans bytes; a file starting with `\A\xEF\xBB\xBF` is a hit; scope is all text files. Line ending type is reviewed by AI.

### co-09
- Reason: `cmd.exe` reads batch files in the system code page, garbling non-ASCII characters.
- Chinese paths are computed from the batch file's location with `%~dp0`, or left to the program.
- Enforcement `co-bat-ascii`: regex scans `.bat` and `.cmd` bytes; `[^\x00-\x7F]` is a hit.

### co-10
- Lesson 2026-11-21: PowerShell `@(@(a,b))` flattens to 1 level; use `,@(a,b)` to keep nesting.
- Lesson 2026-11-21: `pwsh -File x.ps1 -Id A,B` treats `A,B` as 1 string; split on commas in the script, or write `-Command "& '<path>' -Id 'A','B'"`. Write usage into the README only after actually running it (te-14).
- When the standard library isn't enough, adopt per architecture ar-10 to ar-16 and register.
- Existing PowerShell and Node tools may stay; when rewritten in Python, the old files go to the trash folder.
- A project's own programming language is decided by the project definition and is not bound by this rule.

### co-11
**Python**
- Entry `sys.exit(main())`; parameters via `argparse`.
- Text mode of `open()` and `subprocess` always passes `encoding='utf-8'`.
- `subprocess` uses `check=True`, or reads `returncode` to handle it.
- Passing file names to git and other programs: use bytes, or `-z` for NUL separation. Reason: Windows text mode turns `\n` into `\r\n`, leaving a trailing `\r` on file names.
- File names `snake_case.py`.

**PowerShell (launch shells and existing tools)**
- Header `#requires -Version 7`, `$ErrorActionPreference = 'Stop'`.
- Parameters in PascalCase; file operations use `-LiteralPath`.
- No `Write-Host`; `ConvertTo-Json` with `-Depth`.
- Nested arrays use `,@(a,b)`; `@(@(a,b))` flattens.
- Variables are case-insensitive: `$Launcher` and `$launcher` are the same. Check test hook variable names for duplicates across the whole file.
- Array parameters: `pwsh -File x.ps1 -Id A,B` treats `A,B` as 1 string. Split in the script, or use `-Command "& '<path>' -Id 'A','B'"`.
- File names `Verb-Noun.ps1`.

**Node**
- ESM, extension `.mjs`; built-in modules use the `node:` prefix.
- Parameters `--key=value`, parsed with `util.parseArgs`.
- Tests use `node:test`; paths use `import.meta.dirname`.

**HTML strings**
- Escape any string before inserting it into HTML (frontend fe-21).

### co-13
- `usage\` holds runtime files and stays out of git (excluded by `.gitignore`). Not in scratch: scratch is cleared at delivery.
- Each line: `<ISO time>\t<level>\t<message>`.
- Keep 30 days; the tool itself clears expired files.
- Logs contain no credential values (backend be-16).

### co-14
- Examples: the child process's working directory, the settings folder an environment variable points to, drive letters used. Print and check once before starting.
- Child processes in tests: point the settings folder to a scratch folder the test built (testing te-02).

### co-15
- Reason: `\`, `$`, and quotes in shell strings get expanded or eaten, corrupting content without an error.

### co-16
- Examples: launchers, hooks, status line scripts. Other sessions may read them at any time; a half-edited version makes them fail.
- Copies go in scratch; after testing, overwrite the official file in one go, then commit.

### co-17
- Record it in the card's Notes or the report's "Not done" or "Deviations" (ex-18).
- Exception: if the card can't be finished without fixing it, fix it and state so in the report.

### co-18
- Minimum usable: first get 1 complete path working (input → processing → output), then add options and exception handling.
- Examples of things to check first: API rate and size limits, file format versions, platform path length and encoding limits. Write found values into the card; they become the interface's limits (backend be-13).
- When docs grow with the code, consolidate: delete outdated sections instead of stacking.

### co-19
- Reason: renames and folder moves rely on searching the whole repo for old paths to fix references (lifecycle lc-09, delivery dl-12, dl-16); split paths can't be found.
- Python: `root / "20_shared/30_tools/cli"`, not `root / "20_shared" / "30_tools" / "cli"`.
- Docs and settings write `20_shared/30_tools/cli/` (or `/`-separated), not "`cli` under the shared tools folder".
