---
type: Rule
title: Dashboard
volume: domains
status: draft
verified: {by: none, at: none}
---
# Dashboard

## Brief
Skeleton: top bar + left column + content area. All lists use one table: fixed header, sort, filter, row count. Position and filters go in the URL; auto-refresh only for live data; errors state the cause by status code.

## Core
- **db-01** The skeleton is fixed: top bar (product name, search, refresh) + left-column navigation + content area. New pages only add areas; they do not change the skeleton.
- **db-02** A new list page or tool page first joins the dashboard as 1 area; do not open a separate site.
- **db-03** On detail pages, short fields sit side by side; long text goes full width below, separated by whitespace.
- **db-04** Below width per setting `tools.dashboard.narrow_px`, switch to one column: the left column becomes a horizontally scrolling top strip; tables scroll horizontally.
- **db-05** All lists use the same table component: fixed header, click a header to sort and mark direction, text filter, show "n / total rows" (n / 總數 筆).
- **db-06** When rows exceed setting `tools.dashboard.batch_rows`, show in batches and state the remaining count.
- **db-07** Filter options: 6 or fewer use segmented buttons; more use a dropdown.
- **db-08** Done, archived, and disabled items stay in place in the secondary text color; done items are hidden by a default filter; rows are not deleted.
- **db-09** Number columns use tabular digits, right-aligned.
- **db-10** In-page position, filters, and sort go in the URL; refresh and Back keep the state.
- **db-11** Global search: Ctrl+K or `/` opens, ↑↓ selects, Enter opens, Esc closes.
- **db-12** Source links carry line numbers; opening the file scrolls to that line and highlights it.
- **db-13** HTML pages open embedded in the dashboard, with "Open in new tab" (新分頁開) beside them.
- **db-14** Auto-refresh only for live data; pause while the user selects text or the tab is hidden.
- **db-15** The frontend writes errors in plain words: 403 protected, 404 not found, 503 module not ready, 0 cannot reach backend.
- **db-17** Paths and code use a monospace font and show the actual name verbatim.

## Reference
### Scope and division
- This part only covers rules specific to the dashboard and list pages. Color, type, spacing tokens, external fonts, dark mode, selectable text, loading/empty/error states, keyboard use, and accessibility follow engineering/frontend.
- Backend status codes by case follow backend be-10; a missing or empty source returns the empty state, not 500, per be-11; one broken module only affects its area per be-12; bind to localhost only per backend.
- Rule ID db-16 is retired (merged into be-11); do not reuse it.
- The dashboard tool's own paths, modules, and security details are in the tool folder's `rules.md` (`20_shared/30_tools/dashboard/rules.md`), with lower precedence than this part; delete rules there that duplicate this part.

### db-01
- The top bar may also hold a color-scheme toggle. The left column's areas and order are fixed, for positional memory; Alt+number switches areas in the same order as the left column.

### db-04
- Old value 860px. Must work on phones; do not build a separate version.

### db-05
- Header sort marks direction with ▴▾, synced with `aria-sort`.
- The whole row is clickable into details; the first link in the row is the keyboard entry; selecting text does not navigate.

### db-06
- Old value 300 rows; add "Show n more" (顯示更多 n 筆).

### db-08
- Collapsible rows inside tables conflict with sorting, so hide by filter (filter state also goes in the URL).
- Check states use text symbols □ ✓; read-only data must not look editable.

### db-10
- Routing uses hash (e.g. `#/tree/<path>`, `#/file/<path>?line=N`); filters and sort also go in the hash.

### db-14
- Old value: session list refreshes every 15 seconds, registered in setting `tools.dashboard.refresh_seconds`. Static data updates only when "Refresh" (重新整理) is pressed.

### db-15
- Technical details go below in small secondary-color text. A filter with no results says "No items match the filter" (沒有符合篩選的項), distinct from "No data" (沒有資料).

### Optional program checks
- `dashboard-error-text` (db-15): scan the dashboard frontend code; each of the 4 status codes 403, 404, 503, 0 has a matching plain-words message; any missing is FAIL.
- `dashboard-smoke` (be-11): a smoke test points each module's source folder at an empty scratch folder and a nonexistent path, calls the API page by page; any 500 is FAIL.
- These 2 are the dashboard tool's own tests (`dashboard\app\...\tests\`), not registered as rulebook checks. For now the rules are reviewed by AI.
