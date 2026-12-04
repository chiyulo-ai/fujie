---
type: Rule
title: Backend
volume: engineering
status: draft
verified: {by: none, at: none}
---
# Backend

## Brief
Not resident: stop when done; staying resident is a red line. State files have a single writer, atomic writes, cross-process locks; one instance per port. Write the interface contract first; errors return a human-readable reason; one broken module affects only its own area. Limits belong to the interface; exceeding one reports its name instead of failing by timeout.

## Core
- **be-01** Not resident: start only when needed, stop on your own when done. Resident processes, auto-start at boot, and new schedules follow authority au-04.
- **be-02** Long batches run in the foreground and exit when done; they can be interrupted and resumed, skipping what is done.
- **be-03** Local services bind only to 127.0.0.1 and check Host. 〔check: be-loopback-only〕
- **be-04** Read-only by default. Write endpoints are listed one by one in the contract, requiring same origin, a page token, and JSON.
- **be-05** One instance per port: if already running, reuse it, do not restart. Port numbers are registered in setting `tools.ports`; new services register before use.
- **be-06** State files have only 1 writer; other programs change them via its commands or API, never by hand.
- **be-07** Writes use atomic writes (write a temp file, then rename); cross-process access uses lock files.
- **be-08** Write the interface contract before implementing: paths, parameters, return fields, error codes.
- **be-10** Errors return a human-readable reason, with codes by case: protected, not found, not ready.
- **be-11** If the source is missing or empty, return an empty state, not 500.
- **be-12** One broken module affects only its own area: a load failure makes only its own routes return not ready.
- **be-13** Size limits belong to the interface: reject anything over the limit, report the limit's name and parameter, never fail by timeout.
- **be-14** Normalize received paths first and confine them to the allowed root; block `..`, absolute paths, and links jumping out.
- **be-15** Stopping must confirm the process is actually gone, force-kill on timeout; child processes you started end too.
- **be-16** Responses and logs contain no credential values.
- **be-17** Service logs follow code co-13's location and format, recording start, exit, each write, and errors.
- **be-18** When a service exits on its own (self-stop, Ctrl+C, SIGTERM), it closes its listening port and deletes its own lock and PID files.
- **be-19** A leftover lock may be taken over only if the PID in the lock file is gone or the tool's configured timeout has passed; log the takeover.

## Reference
### be-01
- Resident means: processes left running when no one is using them, items auto-started at boot or login, Windows schedules, system services. These are red lines (authority au-04), done only with the user's consent at the time.
- The only currently approved schedule: the laptop's watch (machines).
- Self-stop method (current dashboard): stop about 5 seconds after all tabs close; also stop if no tab connects within 90 seconds of start.
- Process count when idle is 0.

### be-02
- Conditions for a long batch not counting as resident: runs in the foreground, exits when done, no auto-start at boot, no schedule or service created.
- Resume: write to file after each item; on rerun, skip items with results; redo only with `--force`.
- Intake is confirmed by writing to file: questions and work items count as received only once written; after a restart nothing is lost or duplicated.
- Set deduplication for batch output first: the same input produces output only once, judged by the input's key.
- Large batches run on the 24-hour machine (machines).
- Rate and etiquette for fetching external data follow sources.

### be-03
- Bind `127.0.0.1`, not `0.0.0.0` or an empty string.
- Each request checks that the `Host` header is `127.0.0.1:<port>` or `localhost:<port>`; otherwise return 403.
- Letting other machines connect counts as external; ask the user first.
- Enforcement `be-loopback-only`: scan code files; a standalone `0.0.0.0` (pattern `(?<![\d.])0\.0\.0\.0(?![\d.])`), or binding to an empty-string host (pattern `\(\s*["']{2}\s*,`), is a hit. Method: regex scan of files.
- Programs cannot tell whether the Host check exists; that half is reviewed by AI.

### be-04
- Reads use GET; writes use POST.
- Write endpoints must pass all 3 conditions: `Origin` is same-origin with this service; carries the token issued at page load; content type is JSON.
- Endpoints that return user file content as-is (HTML, SVG): add CSP sandbox so it cannot get the page token.
- The contract lists all write endpoints; anything unlisted is read-only.

### be-05
- Services provide `GET /api/health`, returning `{"tool": "<tool>", "version": "<version>"}`.
- On start, first hit `/api/health` on the port: if `tool` matches, it is your own service; just open the page, do not start a 2nd instance; if unreachable or `tool` differs, it belongs to someone else.
- Port taken by someone else: try onward within the registered range; if none works, exit code 1 and report the port.
- Each `tools.ports` entry: key is the tool name; value has `port` (port, range, or "random free port") and `use`. No overlap with existing ranges.
- The dashboard currently has no `/api/health` and relies on its own endpoint; add it in the next revision.
- Same for exclusive resources such as terminals and browsers: if 1 already exists, return "already in use" instead of grabbing it.

### be-06
- Single writer: 1 state file is written by only 1 program (or 1 module). Other programs that need changes call its subcommands or API.
- Neither people nor AI hand-edit state files; in-memory values in the program would overwrite them.
- One output folder takes only 1 batch at a time; conflicts are rejected.

### be-07
- Atomic write: write to a temp file in the same folder → flush → rename with `os.replace`. Readers always see a complete old or new version.
- Lock files: create with `os.open(path, O_CREAT | O_EXCL)`; delete when done; the lock file holds PID and time for judging leftovers (be-19).
- User records (progress, scores): keep a same-day backup before writing; never overwrite or delete.
- Actions that must guarantee uniqueness, such as ID allocation, are always done inside the lock.

### be-08
- Contracts go in the tool's or project's `docs\`: 1 line per endpoint, stating method, path, parameters, returned JSON shape, possible error codes.
- When frontend and backend are built by different people, both follow only the contract; contract changes follow architecture ar-08.
- Example:
```
GET /api/file?path=<rel>
→ {"path","kind":"md|text|html|image|binary","size","mtime","content"|null,"truncated":bool}
錯誤：403 受保護｜404 找不到｜400 路徑不合
```
- Contract format (moved from old be-09):
  - Returns JSON, UTF-8.
  - Time: ISO 8601, per formats' timestamp format.
  - Paths: relative to the root, separated by `/`.
  - Field names and enum values follow formats and naming; values for program matching are kept apart from display text.

### be-10
- Mapping (HTTP):

| Code | Meaning | Message for people |
|---|---|---|
| 400 | bad parameter | which parameter and why |
| 403 | protected | this location is not open |
| 404 | not found | what was looked for |
| 409 | conflict | 1 instance is already in use |
| 413 | over limit | the limit's name and value (be-13) |
| 415 | unsupported type | the type received |
| 503 | module not ready | which module |

- Return `{"error": "<reason>", "detail": "<detail>"}`. Frontend display follows frontend fe-15.
- Failure to reach the backend is judged and shown by the frontend itself.

### be-11
- Examples: project folder not yet moved in, list file missing, folder empty → return an empty list or a "not moved in" (未搬入) state.
- 500 is reserved for the program's own errors.

### be-12
- Method: the main program loads modules one by one; if one fails to load, only its routes are registered to return 503 `{"error":"module missing"}`; others run as usual.
- Modules do not load each other; shared logic goes in the core module.
- Optional features (e.g. assessment, statistics) are separate modules: deleting the whole module leaves the main flow working.

### be-13
- Applies to: APIs, CLI parameters, component functions.
- Limits have names (e.g. `max_question_chars`); check at intake and reject immediately if over, with a message stating component name, parameter name, limit value, and value received.
- Do not let over-limit input run until timeout.
- Truncation must be stated too: return `truncated: true`.

### be-14
- Steps: resolve to an absolute path (resolving symlinks) → confirm it lies within the allowed root → only then open the file.
- Block: `..`, absolute paths, drive letters, NUL, links jumping out.
- Protected areas (credentials folder, unnamed company and personal areas) are listed by name only or not at all, judged by 1 gatekeeper module that all other modules call.
- Endpoints that forward to external hosts: allow only allowlisted hosts.

### be-15
- After stopping, check whether the PID still exists; on timeout, force-kill by process tree.
- When a connection drops (e.g. SSE interrupted), end the child processes it started.
- When a service exits on its own, it also ends the terminals, browsers, and child processes it opened.
- Identify processes by PID; never batch-close by window title or process name.
- Health-check long-lived connections (e.g. a browser's debug connection) before use; a connection object saying it is connected does not mean it works.

### be-16
- Credentials are read by the program only at runtime, never put in responses, logs, or error messages; mask them if displayed.
- When the credentials folder is missing, disable the feature and return "not moved in" (未搬入), creating no files.
- Everything else follows secrets.

### be-17
- Location: `20_shared/20_work/usage/logs/<tool>/<yyyyMMdd>.log`; retention days follow code co-13.
- When a single file exceeds 10 MB, start a new file (`<yyyyMMdd>-2.log`); the threshold will later be registered in the tool's settings sub-table.
- Record: start (port, PID, version), exit (reason), write endpoint calls (endpoint, target path), errors; never the full request content.

### be-18
- Hook `SIGINT`, `SIGTERM`, and the self-stop timer to the same cleanup function; Python adds `atexit` as backup.
- Order: stop accepting new requests → end child processes (be-15) → close listening → delete lock and PID files → log the exit reason.
- Forced exit (process killed) leaves no time to clean up: the next start judges leftovers per be-19.

### be-19
- Judging: read the PID and time in the lock file. If the PID is gone, or the PID exists but the time exceeds the tool's timeout, it is a leftover. If waiting for the lock times out with no leftover: return 2 per code co-04 (current `card.py` behavior).
- Takeover: rename the old lock file to `<name>.stale` (not deleted) → create a new lock with `O_EXCL` → log the old PID, old time, and takeover time.
- PID exists and not timed out: no takeover; exit code 1 and report the occupying PID.
- PIDs get reused: when the PID exists, also check the process's start time or command line; if they don't match, treat it as gone.
