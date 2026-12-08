---
type: Rule
title: Lifecycle
volume: data
status: draft
verified: {by: none, at: none}
---
# Lifecycle

## Brief
Deletion always goes to the trash folder `20_shared/90_trash/` and is recoverable; only the user empties the trash.
Commit before major changes. After moves, compare file counts, sizes, and hashes.
Back up only when the user asks; the archive is not tidied; to use something, copy it out.

## Core
- **lc-01** Deletion always moves to `20_shared/90_trash/<YYYYMMDD>/`, keeping the original relative path; never delete directly with `Remove-Item`, `del`, `rm`. 〔guard: no-direct-delete〕
- **lc-02** Delete with safe-delete (`20_shared/30_tools/cli/safe-delete/`), comparing and logging before and after the move.
- **lc-03** Only the user empties the trash folder; AI does not empty it or delete from it.
- **lc-04** Delete only what is reproducible or one-off; archive what is costly to re-obtain or of unknown origin.
- **lc-05** Before deleting or moving the user's own files, list them for the user to decide; do not delete files other sessions created.
- **lc-06** Old versions live in git; do not save copies like `_old`, `_v2`, `r2`, `-backup`.
- **lc-07** Commit before major changes: renames, moves, full rewrites, batch edits.
- **lc-08** After moving, copying, or renaming, compare file counts, sizes, and hashes at both ends; on mismatch, stop and do not delete the source.
- **lc-09** After a rename, move, or deletion, update every path in the repo that points to it at once.
- **lc-10** What stays out of git follows settings `common.git.untracked_patterns` and `common.git.max_file_mb`, written into `.gitignore`. 〔guard: git-forbidden-files〕
- **lc-11** Important data kept out of git is registered in `20_shared/30_tools/backup/inventory.md`.
- **lc-12** Back up only when the user asks; no schedules, no reminders.
- **lc-13** Backups follow skill `backup`, confirming each step with the user.
- **lc-14** Verify after backup and truthfully report what was not included.
- **lc-15** The archive is `90_archive\`, keeping the original relative path; `90_archive\README.md` records 1 line per item: what, from where, why.
- **lc-16** Archived things are not tidied or changed; to use something, copy it out. 〔guard: archive-write〕
- **lc-17** Each backup is a full new backup and does not overwrite old ones.

## Reference
### lc-01
- Example: deleting `30_workspace/30_projects/90_lab/demo/a.txt` → `20_shared/90_trash/yyyyMMdd/30_workspace/30_projects/90_lab/demo/a.txt`.
- Scratch follows this rule too: clear scratch files this session created with safe-delete (placement pl-17).
- Files outside the repo are not deleted; ask the user first (authority).
- Enforcement (target): the denylist `10_rulebook/denylist.json` generates each vendor's permission rules, blocking `Remove-Item`, `del`, `rm`, `rmdir`, `git clean`, `git rm -r`; Claude Code also has a PreToolUse hook blocking the same command patterns.
- Enforcement (current): registry `no-direct-delete` (`10_rulebook/enforcement.json`); the denylist and the hook block single-file and recursive deletes.

### lc-02
- Lesson 2026-11-21: a batch delete list wrongly included files in use; for delete lists, first subtract the keep list, search the repo for references, dry-run, then check line by line.
- Tool: `python 20_shared/30_tools/cli/safe-delete/safe_delete.py <path>... --reason <one sentence> [--apply]`, or `--list-file <list file>`.
- Behavior: without `--apply` = dry run, only lists files to move; moves into `20_shared/90_trash/<YYYYMMDD>/<original relative path>` (setting `tools.safe-delete.trash_dir`); compares file counts, sizes, SHA-256 before and after; each entry is written to the trash folder's `delete.log` (tab-separated: time, status, original path, new path, reason).
- Name clash: if the same path already exists for that day, append `_HHmmssfff` to the name; never overwrite.
- Fully refused paths follow setting `tools.safe-delete.protected`; under `10_rulebook`, only committed files may be moved (`tools.safe-delete.guarded`).
- Exit codes: 0 all succeeded; 1 some refused or failed, or bad arguments; 2 failed midway (log not writable, post-move comparison mismatch).
- Restore: move back to the original path per `delete.log`.

### lc-03
- The whole trash folder stays out of git; the user checks how much space it uses and then empties it. Setting `tools.safe-delete.trash_retention` (unset).

### lc-04
| Case | Action |
|---|---|
| Test artifacts, build caches, files regenerable by rerunning | delete (to trash) |
| One-off scratch, intermediate files | delete |
| Downloaded originals, files the user gave, data costly or slow to re-fetch | archive |
| Unknown who placed it or what it is for | archive; README notes "unknown origin" (來歷不明) |

- Moving things into the archive (lc-15) also follows lc-05. When `general/authority` says not to touch the archive unless named, it means things already archived.

### lc-05
- "The user's own files": placed by the user, edited by the user, or marked do-not-delete.
- When the user is away, write the list in the card's Open, leave it untouched, and do something else.
- Files other sessions created go back to their creator or lead.
- Moving files you created within the card's scope to trash is not deleting the user's files.

### lc-06
- Menu rounds and document versions all live in git; do not save `r<N>` or `_vN` copies.
- Exception: client documents kept out of git carry a date `_YYYYMMDD` in final file names, and old files are not changed (naming nm-06); conditions for issuing `_v2` of official documents in the company area follow domains/documents dc-18.
- Basis: lead ruling 2026-11-22.
- Possible program check: file names containing `_old`, `_v\d`, `-backup`, `copy` report WARN.

### lc-07
- `git add` only the literal paths changed this time, not `-A` or `.`; do not include other sessions' uncommitted changes.
- Commit form follows setting `common.git.commit_form`; who may commit follows setting `common.git.commit_roles`.
- Roles that cannot commit (reviewer, worker during build): before a major change, ask lead to commit first, or copy the files to be changed into your own scratch.
- When a project has its own git repo, commit inside the project's repo.
- Files out of git: copy one to scratch before a major change.

### lc-08
- Hashes use SHA-256 (Python `hashlib.sha256`; PowerShell `Get-FileHash`).
- Write the comparison into the card's Log or the tool's output: file counts at both ends, total size, list of mismatches.
- Mismatch: stop, keep the source, report to lead.

### lc-09
- Afterward, full-text search for the old path or name; done only at 0 hits; `origins\`, the archive, and the trash are excluded.
- Bulk renames use skill `rename`. Term replacement: see naming nm-14.

### lc-10
- The master copy of patterns is setting `common.git.untracked_patterns`; examples:
  - Credentials: `20_shared/40_identity/*`, `.credentials.json`, `*.secrets`, `.env`
  - Scratch and runtime: `20_shared/20_work/scratch/*`, `20_shared/20_work/usage/*`, `20_shared/20_work/records/raw/`, `20_shared/90_trash/*`
  - Regenerable: `__pycache__/`, `*.pyc`, `.pytest_cache/`, `node_modules/`, `.gradle/`, `build/`, `*.log`
  - Large binaries: `*.iso`, `*.7z`, `*.apk`, `*.bundle`
  - Archive: `90_archive/*`
- Single-file limit: setting `common.git.max_file_mb`, currently 20 (MB). The check program reads it via `max_file_mb_setting` in `20_shared/30_tools/cli/check/config.json`.
- Enforcement: pre-commit checks the staging area and blocks paths matching the patterns, file names in `forbidden_names`, or single files over the limit.
- No git-lfs: it ties original files to an LFS server, violating "no vendor lock-in".

### lc-11
- Each row: path｜what it is｜size｜how to re-obtain (or why it cannot be). Paths are relative to the repo root (placement pl-16).
- Reason: things out of git get missed in backups unless listed; when copying to the Linux machine, this table tells what is missing.

### lc-12

### lc-13
- The skill lives in `20_shared/30_tools/skills/backup/`, body in plain Markdown; other vendors' AI read the same file and follow it.
- Another layer is done by the user: copy the whole folder to an external drive.

### lc-14
- Verification: file counts, sizes, `git bundle verify`.
- Report: what was backed up, where, what was not included and why.

### lc-15
- The old repo `<舊夾>`, relocated as a whole, goes in `90_archive\` and counts as archived; the whole folder stays out of git.
- Periodic archiving of old sessions in Claude Code's left column is a separate matter, per setting `common.records` (entries starting with `archive_`).
- Possible program check: every first-level item in `90_archive\` has 1 line in `README.md`.

### lc-16
- Useful things in the archive: copy to the proper location, then edit; the original is not moved or changed.
