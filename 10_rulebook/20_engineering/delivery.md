---
type: Rule
title: Delivery
volume: engineering
status: draft
verified: {by: none, at: none}
---
# Delivery

## Brief
Every project has fixed build, run, and test commands, written in `spec.json`; dependencies are pinned. Commit after each step, with a message stating what changed and why; no push, no skipping pre-commit checks. Before release, all required tests in the project definition pass; ask before installing to a phone or publishing externally.

## Core
- **dl-01** Every project has fixed build, run, and test commands in `spec.json`'s `commands`; missing ones are `null`.
- **dl-02** README states how to open, how to test, and the required environment; commands match `spec.json`.
- **dl-03** Dependencies are pinned to exact versions; lock files go in git. 〔check: dl-pinned-deps〕
- **dl-04** Build artifacts and things that can be regenerated or downloaded stay out of git; README states the rebuild or restore command.
- **dl-05** Generated files are not hand-edited; when the source changes, regenerate with the project's stated command.
- **dl-06** Commit after each step; check `git status` before committing and include only files this step changed.
- **dl-07** Commit message first line `<type>:<scope>-<what changed>`, body states why. 〔check: dl-commit-msg〕
- **dl-08** No push. 〔guard: push〕
- **dl-09** Never skip pre-commit checks or use `--no-verify`; if checks fail, fix. 〔guard: no-skip-hooks〕〔guard: pre-commit-check〕
- **dl-10** Projects with their own git repo commit inside it; the parent repo ignores it.
- **dl-11** Versions are recorded with git tags; existing tags are never moved.
- **dl-12** When behavior, commands, or paths change, update the README and docs in the same commit. 〔check: readme-drift〕
- **dl-13** Before release, all required tests in the project definition pass; otherwise no artifact is produced.
- **dl-14** Releases include a fallback: how to return to the previous version.
- **dl-15** Ask the user before installing to a phone, publishing externally, or sending outside the repo.
- **dl-16** When going live replaces an old version: stop old processes first, update all references in the same batch, and move the old version to the archive or the trash folder.
- **dl-17** External releases go only through a one-way exported copy; what goes out is set by an allowlist; after export, secret scan, personal-data term scan, and a clean-clone test must pass before the user reviews it.
- **dl-18** An external package always has LICENSE, a README for outsiders, and CHANGELOG; license and copyright holder per the project definition.

## Reference
### dl-01
- `spec.json`'s `commands`:
```json
{
  "commands": {
    "build": null,
    "run": "python -X utf8 app/core/server.py",
    "test": "python -B -m pytest tests -q -p no:cacheprovider"
  }
}
```
- All 3 keys are required; values are strings or `null` (not applicable). Commands run from the project folder, with no absolute paths.
- Multiple build targets: `build` holds the main one, the rest go in `commands.extra` (name → command).
- Document-only projects with no code need no `spec.json`.
- Commands must run on both the laptop and the Linux machine (on Linux `python` may be `python3`); if not possible, add `commands.linux` (name → command).

### dl-02
- Environment covers: language and version, external tools to install first, environment variables to set, local settings files not in git.
- README may list the commands again for easy pasting; if the two differ, `spec.json` wins and the README is fixed.
- Run commands once before writing them in (testing te-14).

### dl-03
- pip: each line of `requirements.txt` is `套件==x.y.z`.
- npm: `package.json` uses exact versions, no `^`, `~`, `*`, `latest`; `package-lock.json` goes in git.
- Gradle: wrapper version and plugin versions are exact values.
- pre-commit: `rev:` uses a tag or commit SHA.
- Upgrades follow architecture ar-14: open a card, change the version, run tests, update `tools.external`.
- Enforcement `dl-pinned-deps`: regex scans files.
  - `requirements*.txt`: `^(?!\s*(#|-|$))(?!.*==).+$` is a hit (lines that are not comments, blank, or options and lack `==`).
  - `package.json`: only the `dependencies` and `devDependencies` blocks (flat objects); `"(dev)?[dD]ependencies"\s*:\s*\{[^}]*"\s*:\s*"([\^~*<>]|latest)` is a hit; `engines` is not checked.

### dl-04
- Out of git: build output folders, compiled artifacts, installers, downloaded tool and package folders, data regenerable by pipelines, caches. Patterns and registration follow lifecycle lc-10, lc-11.
- In git: sources, settings, lock files, index files the generation process reads.
- README states 1 line of pasteable restore command (e.g. `python -m pip install --target app/vendor_py <package>==<version>`).
- Artifacts to keep go in the project's `output\`, with no version in file names (naming).

### dl-05
- Examples of generated files: indexes scanned from READMEs, data files exported from CSV, embedded font subsets, derived files built from source data.
- The project definition or README states "what changed → which command to rerun".
- The generated file's header or the same folder's README notes that it is a deliverable and the command that generates it.
- Source data is read-only; derived content goes only into derived files.

### dl-06
- Lesson 2026-11-21: after changing the executable bit, committing with paths lets the work tree reset the mode to 100644; after `git update-index --chmod=+x`, stage only that file, commit without paths, then check with `git show --stat HEAD`.
- One step = one change that can be explained on its own. Do not merge unrelated changes into 1 commit.
- Multiple sessions sharing one repo: `git status` shows others' changed files; `git add` only your own files, never `git add -A` or `git commit -a`.
- Who may commit follows authority's permission table (reviewers and subagents do not commit).
- If a commit is blocked: follow authority au-07, record it in the card's Open, and do something else.
- Commit the current state before major changes (lifecycle lc-07).
- Changing a file's executable bit: `git update-index --chmod=+x <file>`, stage only that file, commit without paths, then check the mode with `git show --stat HEAD`.

### dl-07
- Types: `feat` (new feature), `fix` (bug fix), `docs` (docs, rulebook), `chore` (chores, settings), `refactor` (restructuring without behavior change), `test` (tests only).
- Scope: project name, tool name, or card ID.
- Example:
```
fix:dashboard-來源夾不在時回空清單

原本回 500；規章 backend be-11 要求回空狀態。
```
- Messages contain no credential values or personal data.
- Enforcement `dl-commit-msg`: at the `commit-msg` stage, regex scans the message file; a start not matching `\A(feat|fix|docs|chore|refactor|test):[^\s-][^\n]*-[^\n]+` is a hit. Messages starting with `Merge ` or `Revert "` are not checked.

### dl-08
- Push is a red line: only with the user's consent at the time (authority au-04, au-05).
- Enforcement `push`: the same guard as authority au-04. The deny list (`denylist.json` id `push`) blocks `git push` by regex.
- Repos without a remote do not get a remote added either.

### dl-09
- Pre-commit checks are run by pre-commit: secret scanning (secrets sc-10) and the checks listed in `20_shared/30_tools/cli/check/config.json` `precommit_checks` (from this volume only `text-encoding` and `co-bat-ascii`; `dl-commit-msg` runs at the commit-msg stage). The other items marked check run only when `check.py` is run by hand, and report WARN.
- If checks fail: fix until they pass; if unfixable, do not commit, record it in the card's Open, and report.
- Enforcement `no-skip-hooks`: the deny list (`10_rulebook/denylist.json`) blocks git commands with `--no-verify` by regex `(?i)\bgit\b[^\n;|&]*\s--no-verify\b`.
- `git commit -n`, `git config core.hooksPath`, `-c core.hooksPath=` are not blocked yet and are reviewed by AI; do not use them either.

### dl-10
- The parent repo's `.gitignore` lists that project folder.
- The project's own versions, tags, and branches live in its own repo.

### dl-11
- Tag names per the project definition; if it states none, `v<major>.<minor>`. Tagged at release time, pointing to the release commit.
- Wrong tag: add a new tag; do not move or delete the old one.
- Current file names have no version; old versions rely on git (naming, lifecycle lc-06).
- The app's version number is written in 1 place, the build config file.

### dl-12
- Docs: README, user guide, install guide, manual drafts. Retake screenshots when the UI changes.
- Moved locations or renamed files: in the same batch, search the whole repo for the old path and fix it (lifecycle lc-09).

### dl-13
- Required tests are written in the project definition's Done; each has a check.
- Build commands include tests; if tests do not all pass, do not copy artifacts to `output\`.
- If data pipeline checks have any FAIL, do not continue building.
- Release packages: unpack in a clean scratch folder and run once the way the user would.
- Check the artifact's actual content once (e.g. the installer's version number, target platform).

### dl-14
- Write in the install guide or README: where the previous version is, how to reinstall it, whether data is affected.
- When the previous version is kept as a fallback, it is no longer changed or rebuilt.
- Actions that wipe user data (e.g. changing signatures requires uninstalling first): inform first.

### dl-15
- All are red lines or actions needing the user present: `adb install`, store listing, public links, sending to others, uploading to the cloud.
- Go as far as "artifact ready + install guide", record it in the card's Open, and do something else.
- Projects whose definition says "for personal use only" do not produce external release packages.

### dl-16
- Order: stop old-version processes (confirm the PID is gone, backend be-15) → put the new version in place → search the whole repo for references to the old location and fix them → move the old version to `90_archive\` or the trash folder → compare file counts, sizes, hashes (lifecycle lc-08).
- Old paths in historical records (card Log, old reports) are not changed.
- Entry points (shortcuts, launch files) point to the new version; list for the user those that cannot be changed.

### dl-17
- One-way: the copy is built from this repo; nothing edited in the copy comes back. Fix in the repo, then export again.
- The allowlist has 1 location: the project definition JSON of the package being released (for the public package, its own project folder; location set by the lead). Not in `10_rulebook/50_settings/`: a single-project matter (gv-04). Files not on the list do not go out; the export program prints the top-level folders not on the list for the user to see.
- Scans: secrets per sc-10; personal-data terms. Company and client names are not scanned; no alias list.
- A smaller edition (the public package's skeleton edition) is generated by a program from the full edition, never written by hand as a second set; show the user 1 sample before fixing the generation rules.
- Steps: the publisher's own procedure (the maintainer's publish skill is not shipped). Uploading follows dl-15; push follows dl-08.

### dl-18
- LICENSE: license and copyright holder per the project definition. MIT covers only what this folder wrote; external content quoted in `origins/` (videos, articles, others' skills) goes in `NOTICE.md` or stays off the allowlist.
- README for outsiders: what it is, how to install and run; no paths or names that exist only in this folder.
- CHANGELOG and tag messages: what changed in each release; no source-repo name or source commit.
- Version names per dl-11.

### Optional program checks
- `dl-spec-commands` (dl-01): Python standard library `json` reads each project's `spec.json`; when `commands` exists, the 3 keys `build`, `run`, `test` are all present, with string or `null` values; returns `SKIP` when the folder has no `spec.json`.
