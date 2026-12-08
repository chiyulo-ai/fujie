---
type: Rule
title: Testing
volume: engineering
status: draft
verified: {by: none, at: none}
---
# Testing

## Brief
Components must be testable on their own; fixtures are only those the test builds itself, never real data. Tests that change real state are marked `DO-NOT-RUN` and stay out of regression. Claims of read-only and claims of done both need a rerunnable check. Reproduce before fixing; after fixing, add 1 test against recurrence.

## Core
- **te-01** Components are testable on their own: paths are passed in as parameters; the test builds its own scratch folder.
- **te-02** Fixtures are only those the test builds itself; no real cards, real data, real credentials, or the real user settings folder. 〔check: te-no-real-path〕
- **te-03** Tests go in `tests\`, file names `test_<name>.py`, `<name>.test.mjs`, `<name>.test.ps1`.
- **te-04** Tests leave no cache at the repo root; pytest runs with `-p no:cacheprovider`.
- **te-05** Tests that change real state mark `DO-NOT-RUN` in the file header and stay out of regression; all others are in regression.
- **te-06** Hard-coded fixed-value parameters must have a test comparing each item.
- **te-07** Read-only claims must be verifiable: compare the file list and times of writable paths before and after running.
- **te-08** Claims of done come with a rerunnable check: command, result, deliverable path.
- **te-09** Reproduce a bug before fixing; after fixing, add 1 test against recurrence.
- **te-10** After a change, run the test set the project definition specifies; after an interface change, also run all callers' tests.
- **te-11** Tests must actually run; reports state the command and pass count.
- **te-12** Mutation checks are done only on scratch copies, never on official files.
- **te-13** Processes, browsers, and temp files a test opens are closed and cleared by the test itself at the end; clear only what it created.
- **te-14** Run commands and usage once before writing them into a README.
- **te-15** Anything with a UI is opened in a real browser once before delivery, with a screenshot checked by yourself.
- **te-16** When a test fails, fix the code, not the test: do not delete, skip, or loosen assertions to make it pass unless the card asks; if the test itself is wrong, say why in Deviations. 〔check: test-deletions〕

## Reference
### te-01
- Lesson 2026-11-21: PowerShell variables are case-insensitive, so `$Launcher` and `$launcher` are the same; check test hook variable names for duplicates across the whole file, and dry-run before testing to print the actual paths.
- pytest uses `tmp_path`; Node uses `fs.mkdtemp`; PowerShell receives the scratch folder's absolute path as a parameter.
- Components do not decide the repo root themselves: functions take a `root` parameter, and tests pass in a fake root.

### te-02
- Lesson 2026-11-21: tests do not write scratch to fixed locations; the absolute scratch path is passed in as a parameter.
- Real data means: cards in `20_shared/20_work/cards/`, `records\`, project data in `30_workspace/`, `20_shared/40_identity/`, user-level AI settings folders.
- Programs that need a settings folder or credentials: leave 1 environment variable or parameter to change the location; tests point it to a self-built scratch folder.
- Tests that need a website: the test starts its own fake site.
- Cleanup deletes only what the test created.
- Enforcement `te-no-real-path`: regex scans code files under `tests\`; any of `["'][A-Za-z]:[\\/]`, `/home/`, `/Users/`, `Path\.home\(`, `expanduser\(`, `40_identity` is a hit; `tests\smoke\` is not scanned.
- Read-only smoke tests that read real data go in `tests\smoke\`, also marked `DO-NOT-RUN` in the header (te-05). Reason: the regression entry `run_tests.py` recursively collects all `test_*.py` under `tests\` and skips only by `DO-NOT-RUN`.
- What programs cannot catch: a test getting the real repo root from the repo-root-finding function. AI reviews this: roots in tests always come from self-built folders such as `tmp_path`.

### te-03
- Python test files `test_<name>.py`, collected by pytest. Projects already on `unittest` may keep it, with the command written in `spec.json` (delivery dl-01).
- Tests of shared tools are collected by the regression entry: `20_shared/30_tools/cli/run-tests/`.

### te-04
- Command: `python -B -m pytest <folder> -q -p no:cacheprovider`. `-B` produces no `__pycache__`.
- Cache folders (`.pytest_cache`, `__pycache__`, `node_modules`) stay out of git (lifecycle lc-10).

### te-05
- Marking: the first header comment line states `DO-NOT-RUN` and the reason. Batch files also state `DO-NOT-RUN`.
- Examples of real state: opening a real session, sending a real request, changing user-level settings, installing to a phone, writing the real credentials folder.
- The regression entry skips files with this marker; this behavior is verified in the regression entry's own tests.
- Such tests run only with the user present or when lead explicitly says so.

### te-06
- Examples: deny lists, exit code mappings, thresholds, field name lists. The test lists each expected value; whoever changes a value must change the test too.
- For values from the settings table, the test reads the settings table to compare instead of keeping its own copy.

### te-07
- Method: before running, make 1 list of writable paths (path, size, modified time); after running, make another; read-only only if both are identical.
- Writable paths are listed by the card or the tool's README.

### te-08
- Write the check into the card's Result and the report: which command ran, what output was seen, which path holds the deliverable. The card's evidence field follows workflow wf-09.
- For what programs cannot verify (UI, text quality): state who looked and what they looked at, with the screenshot path.
- Others following the check must get the same result, without relying on the current conversation.

### te-09
- Order: write 1 failing test or minimal reproduction steps → confirm failure → fix → confirm pass → keep the test.
- What cannot be reproduced offline (real devices, real external services): state "not verified on device" (未實機驗) on the card; fixed only once verified on the device.

### te-10
- The project definition's Rules or `spec.json` state "change where → run which tests". If not stated, run `spec.json`'s `commands.test`.
- When the build process includes tests, no artifact is produced unless all tests pass (delivery dl-13).

### te-12
- Mutation check: deliberately break the code and see whether tests catch it.
- Copy 1 file into scratch and edit that; leave official files alone. Reason: other sessions and reviewers would read the broken version.

### te-13
- Lesson 2026-11-21: headless Edge tests leave stray windows after finishing; launch with disable flags and call `Browser.close` at the end.
- Close processes by PID: match the PID to a process you opened, then close it. Never batch-close by window title or process name.
- Headless browsers: launch with the flag that disables tab registration, call `Browser.close` at the end, never force-kill the process.
- Before delivery, check 2 things: none of the processes you opened remain; files you created in scratch are cleared.
- Before clearing scratch, search the whole repo for card references; cards reference scratch by folder name only.

### te-15
- Screenshot tool: `20_shared/30_tools/cli/page-shot/`.
- Check 4 things: whether the layout breaks, whether text is cut off, whether the 3 states appear, whether dark mode is readable.
- For small changes give the user 1 real screenshot; no multi-version review page.
