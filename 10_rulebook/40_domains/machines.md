---
type: Rule
title: Machines
volume: domains
status: draft
verified: {by: none, at: none}
---
# Machines

## Brief
Each machine has 1 set of machine rules: purpose, shell, paths, power, and updates. Each machine runs 1 shell. Scheduled jobs run only on the machine you designate for them. This file is a template: write your own machines' facts in `20_shared/50_machines/<machine>/rules.md` and setting `machines.<machine>.*`, not here.

## Core
- **mc-01** Each machine has 1 folder and 1 set of machine rules covering purpose, shell, paths, power, and updates. 〔check: machine-rules〕
- **mc-02** Machine rules cover only what differs from other machines; rules shared by all machines are in the rulebook and are not copied.
- **mc-03** Each machine's rules are independent; one machine's rules are not written into another's folder.
- **mc-04** Each machine runs 1 shell, named in its machine rules and setting `machines.<machine>.shell`.
- **mc-05** Scheduled jobs run only on the machine designated for them in machine rules; any other machine has at most 1 watch schedule. 〔check: schedule〕
- **mc-07** Long, independent work goes to the machine designated for it, if there is one; do not move another machine's work over wholesale.
- **mc-08** A machine that runs work is not a backup destination.
- **mc-09** While a machine is not yet enabled or is disabled, schedule no work and open no cards for it.
- **mc-10** Each machine's power, sleep, CPU cap, and battery rules follow its machine rules and setting `machines.<machine>.*`; temporary changes are reverted when done.
- **mc-14** Reinstalls, writing USB drives, and signing in to AI accounts are done by the user, or while the user is present.
- **mc-16** To add a machine: copy an existing folder, edit its content, and register its name and settings sub-table.
- **mc-17** The whole folder can be copied to another machine and run: in-file paths are relative to the repo root; machine-specific values live only in setting `machines.<machine>.*` and that machine's rules.

## Reference
### mc-01
- Folder: `20_shared/50_machines/<lowercase English name>/`. It contains `README.md` (hardware, OS, purpose, status, tools and paths), `rules.md` (machine rules), and `setup/` when needed.
- Values (power, sleep, shell, paths) go in setting `machines.<machine>.*`; machine rules say "per setting".
- check `machine-rules`: every machine folder under `50_machines/` has `rules.md` containing the 5 subsection headings 「用途」「shell」「路徑」「電源」「更新」 (purpose, shell, paths, power, updates).

### mc-05
- Creating any new schedule is a red line and needs the user's per-instance consent (per general/authority).
- check `schedule`: list the schedules this folder created; more than allowed is FAIL. Schedule name follows setting `machines.<machine>.watch_task`, not hard-coded.

### mc-17
- Programs find the repo root by walking up from their own location (per engineering/code); do not hard-code drive paths.
- Credentials do not sync with the folder; carry the repo over with `git clone` or `git bundle`.
