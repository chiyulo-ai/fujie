---
type: Rule
title: Frontend
volume: engineering
status: draft
verified: {by: none, at: none}
---
# Frontend

## Brief
Usable without explanatory text; hierarchy comes from whitespace, font weight, and alignment; the accent color is only for selection and primary actions. Colors, type, and spacing come only from shared tokens; no external fonts or CDNs; dark mode follows the system. Text is selectable and copyable; every data area has loading, empty, and error states; all functions work by keyboard.

## Core
- **fe-01** Applies to all HTML and web screens for people; native Android screens follow domains/android. Pages converted to PDF are exempt from keyboard operation; delivered one-off pages are not revisited.
- **fe-02** Usable without explanatory text. No help pages; if unavoidable, ask the user first.
- **fe-04** The accent color is only for selection and primary actions; semantic colors only signal state.
- **fe-05** Shared styles are referenced in order: `tokens.css` → `base.css` → `components.css` → page-specific. Tokens are defined only in `tokens.css`.
- **fe-06** Pages define no values of their own for color, font size, spacing, radius, shadow, or motion, and set no `:root` font-size; missing ones are added to the shared files.
- **fe-07** Hierarchy comes from whitespace, font weight, and alignment; use few icons, borders, color blocks, shadows; no gradients or image decoration.
- **fe-08** No fonts, scripts, or styles loaded from the network (incl. CDNs); system fonts by default. A project definition may specify fonts; font files go in the project folder and load locally. 〔check: fe-no-external〕
- **fe-09** Dark mode follows the system. Contrast: text ≥4.5:1, borders ≥3:1.
- **fe-10** Motion ≤180ms, 0 when the system requests reduced motion; shadows only for overlays.
- **fe-11** Skeleton: top bar + content area; multi-area pages add a left column. Narrow screens switch to a single column; tables scroll horizontally.
- **fe-12** Text can be drag-selected and copied; selecting does not navigate or refresh.
- **fe-13** Folder and file names are shown exactly as their actual names. Numeric columns are tabular and right-aligned; paths and code use monospace.
- **fe-14** The same words are not repeated on every row. Buttons, links, and column names state purpose, not how to operate.
- **fe-15** Every data area has loading, empty, and error states. No filter results and no data are worded differently; errors state the reason with a retry.
- **fe-16** All functions work by keyboard; the 1st Tab is "skip to content"; keep a visible focus ring.
- **fe-17** Use semantic tags and native controls; controls have `<label>`, not placeholder as a substitute.
- **fe-18** Color is not the only signal: selection also uses bold, state also uses text.
- **fe-19** Touch targets ≥24×24 CSS px.
- **fe-20** Input boxes where the user gives AI instructions get a microphone button; hidden when the browser doesn't support it.
- **fe-21** Insert data into pages with `textContent`, or escape first; never build data into `innerHTML`. 〔check: fe-no-innerhtml〕

## Reference
### fe-01
- Scope: dashboard, tool pages, report pages, menu pages, project web screens, PDFs converted from HTML.
- Native Android screens are outside this part and follow domains/android; only the principles of fe-02, fe-04, fe-07, fe-15, fe-18 carry over.
- Pages converted to PDF: keyboard operation (fe-16) does not apply; everything else does.
- Extra rules for a single screen type are in the domain volume: `domains/dashboard`, `domains/report-page`, `domains/menu-page`. Domain parts only add; they do not rewrite this part.
- A project's own palette goes in its `spec.json`, chosen or narrowed only within the shared tokens; new values are added to the shared files per fe-06. Fonts follow fe-08.
- One-off pages: reports, menus, review pages are not revisited after delivery because of rulebook revisions.

### fe-02
- No help rows or shortcut hints on the page; use the `title` attribute or nothing.
- If complex enough to need a help page: ask the user first. If made, each item is expandable, explaining in plain words what every button and field does.
- Prefer text buttons over icons. The default state is the most commonly used state.

### fe-04
- Color composition: neutral grays + 1 accent + 4 semantic colors (success, warning, danger, info).
- Links use the main text color + a thin underline, not the accent. The focus ring has its own `--focus-ring`.
- Semantic colors only signal state; errors use `--danger`.

### fe-05
- Location: `20_shared/30_tools/components/ui/`.

| File | Content |
|---|---|
| `tokens.css` | all tokens (color, font, font size, spacing, radius, shadow, z-index, motion, layout), incl. dark |
| `base.css` | element base: headings, tables, forms, focus ring, `.skip`, `.path` |
| `components.css` | components: skeleton `.app`, badge `.badge`, 3 states `.state`, mic button `.mic` |
| `mic.js` | voice input (fe-20) |
| `demo.html` | demo page of all tokens and components, open directly |

- Static pages reference them by relative path; pages served by a local service get these 3 files from the service.
- Pages delivered as a single file (reports, menus): inline the 3 files in order at build time; never hand-copy values.
- After changing `tokens.css`, `base.css`, `components.css`: search the whole repo for pages referencing these 3 files and open each once (once light, once dark).

### fe-06
- Units for font size and spacing (use `var(--…)`, not `px`, `rem`, `em`), no `font-size` on `:root` or `html`, no hard-coded times in `transition` and `animation`: reviewed by AI.
- Exceptions state the reason in a comment on that line; the reviewer checks each one.
- Token list (values per `tokens.css`; light / dark):

| Class | Token | Value | Use |
|---|---|---|---|
| Background | `--bg` `--bg-sub` `--bg-raised` | #ffffff #f6f7f9 #ffffff ／ #121418 #181b20 #1d2026 | content, sidebar and table header, overlays and cards |
| Interactive background | `--bg-hover` `--bg-active` | #eef0f3 #e6e9ee ／ #232730 #2a2f39 | hover, pressed |
| Text | `--fg` `--fg-muted` `--fg-subtle` | #16181d #5c6270 #858b98 ／ #e6e8ec #a3a9b5 #7c8390 | main text, secondary text, icons and placeholders (not body text) |
| Line | `--line` `--line-strong` `--line-input` | #e3e6eb #c9ced6 #858b98 ／ #2a2e36 #3a3f4a #6f7684 | dividers, borders, input boxes |
| Accent | `--accent` `--accent-hover` `--accent-fg` `--accent-bg` `--accent-line` | #2456c7 #1c46a6 #ffffff #ecf2fd #b7cbf3 ／ #7ea6f8 #a2c0fb #0d1526 #1c2a45 #34507f | selection and primary actions |
| Link, focus | `--link` `--focus-ring` | same as main text; #2456c7 ／ #7ea6f8 | links, focus ring |
| Semantic | `--success` `--warning` `--danger` `--info` (each with `-bg`, `-line`) | #1b7a3a #8f5b00 #b42318 #0e6a8f ／ #5cc97e #e0b453 #f2837a #67c1e0 | states, alert boxes |
| Backdrop | `--backdrop` | rgba(15,18,25,0.38) ／ rgba(0,0,0,0.55) | dialog backdrop |
| Typeface | `--font` `--mono` | system font stack | body text; paths and code |
| Font size | `--fs-xs` `--fs-sm` `--fs` `--fs-lg` `--fs-xl` | 12 13 14 16 20 px | labels, tables, body, section titles, page titles |
| Weight, line height | `--fw` `--fw-medium` `--fw-bold` `--lh` `--lh-tight` | 400 500 600 1.55 1.3 | |
| Spacing | `--s1` to `--s6` | 4 8 12 16 24 32 px | multiples of 4 only |
| Radius | `--r-sm` `--r` `--r-lg` `--r-pill` | 4 6 10 999 px | labels, buttons and inputs, cards and dialogs, badges |
| Shadow | `--shadow-pop` `--shadow-dialog` | see file | overlays and dialogs only |
| z-index | `--z-sticky` `--z-skip` `--z-pop` `--z-dialog` `--z-toast` | 10 20 100 300 400 | |
| Motion | `--dur-fast` `--dur` `--ease` | 120ms 180ms; 0 under reduced motion | hover, fade-in |
| Layout | `--top-h` `--side-w` `--content-max` `--doc-max` `--field-w` `--ctl-h` `--ctl-h-sm` | 48 184 1200 860 280 32 26 px | |

- Old token names (`--bg`, `--fg-muted`, `--s1`, etc.) are kept so old pages work unchanged.
- Personal brand website palette: this rule is the only place it is maintained; values live in the dedicated template `20_shared/30_tools/components/ui/brand-personal.css` (palette A, light and dark sets). The user's personal brand websites reference that file after `tokens.css`, with no color values written in the project; color changes go only in that file, and afterward each site is opened once light and once dark per fe-05.
- When that file's values change, recheck fe-09: text ≥4.5:1; component borders use `--line-strong` ≥3:1; `--line` is only for dividers.

### fe-07
- Cards, tables, alert boxes, labels, badges have no border or background; tables keep only 1 line under the header.
- No extra scrollbars or drag handles.
- 3 ways to layer: whitespace (spacing tokens), weight (`--fw`, `--fw-medium`, `--fw-bold`), alignment.
- Banned: gradients, image decoration, image icons, hard-coded color values.

### fe-08
- Enforcement `fe-no-external`: regex scans `.html` and `.css`; any of these is a hit:
  - `<(script|link|iframe)[^>]*(src|href)\s*=\s*["'](https?:)?//`
  - `@import\s+(url\()?["']?(https?:)?//`
  - `url\(\s*["']?(https?:)?//`
- Ordinary `<a href>` external links do not count.
- Project-specified fonts: font files go in the project folder (e.g. `assets\fonts\`), written into the project's `spec.json`, loaded via `@font-face` with relative paths; include the license file. Embedded subsets are treated as generated files per delivery dl-05.
- When a third-party frontend package is required: copy its static files into the tool folder with the license (architecture ar-15), never via CDN.

### fe-09
- Dark mode: `prefers-color-scheme`. Pages not yet adapted to dark write `data-theme="light"` on `<html>`; forced dark writes `data-theme="dark"`.
- Current tokens, both light and dark sets: text on background ≥4.5:1, input borders ≥3:1.

### fe-10
- Motion is only short fade-ins and hover color changes, with times from `--dur-fast`, `--dur`.
- Under `prefers-reduced-motion: reduce`, `tokens.css` already sets both times to 0; pages that write no times of their own comply automatically.
- Loading indicators (spinners) don't count as motion: `components.css` currently spins once per 0.8 seconds, once per 3 seconds under reduced motion.
- Shadows are only `--shadow-pop` (overlays) and `--shadow-dialog` (dialogs); cards, tables, buttons use none.

### fe-11
- Skeleton: `.app` wraps `header.topbar` + `nav.sidenav` + `main`; the selected nav item uses `aria-current="page"`.
- Narrow screens: threshold per `components.css` breakpoint (currently 860px); the left column becomes a horizontally scrolling top row; tables are wrapped in a horizontally scrollable container. The dashboard also follows domains/dashboard db-04.
- Document pages (reports) use `--doc-max` width; list pages use `--content-max`.

### fe-12
- No `user-select: none`; in tables with clickable rows, selecting text does not trigger a click.
- Auto-refresh pauses while the user is selecting text (domains/dashboard db-14).
- Paths use `.path` (monospace, wrappable, selectable).

### fe-13
- Folders and files show actual names, not translated or prettified.
- Numeric columns: `font-variant-numeric: tabular-nums`, right-aligned.
- Values for program matching are kept apart from display text (formats).

### fe-14
- Column names are written once; cells hold only values.
- Buttons say "Refresh" (重新整理) or "Open original in new tab" (新分頁開原檔), not "Click here" (點這裡) or "Press this" (按此).

### fe-15
- Markup:
```html
<div class="state loading"><span class="spinner"></span><p>載入中</p></div>
<div class="state empty"><p class="title">沒有 card</p></div>
<div class="state empty"><p class="title">沒有符合篩選的項目</p></div>
<div class="state error">
  <p class="title">讀不到資料</p>
  <p>模組未就緒</p>
  <button type="button">重試</button>
  <p class="detail">503 /api/cards</p>
</div>
```
- Empty: state "there is no X". No filter results and no data are 2 different sentences.
- Error: first a human-readable reason, technical details in small `.detail` text below; include a retry button. Backend error reasons follow backend be-10.
- No blank pages.

### fe-16
- The first focusable element is `<a class="skip" href="#main">跳到內容</a>`.
- Focus ring: `:focus-visible` 2px `--focus-ring`, never removed.
- After navigation, focus moves to the content area.
- Keyboard operation must be walked through once for real, reviewed by AI.

### fe-17
- `<html lang="zh-Hant-TW">`.
- Semantic tags: `nav`, `main`, `header`, `th scope`, `aria-sort`, `aria-current`, `aria-pressed`.
- Interaction uses native elements: `<button>`, `<a>`, `<select>`, `<dialog>` + `showModal()`. After a dialog closes, focus returns to the element that opened it.
- Inline edit boxes in tables may use `aria-label`; column names must be visible.

### fe-18
- Selected items: accent + bold; navigation and search results may add a left border.
- State badges: dot + text, no border or background.
```html
<span class="badge" data-state="done">完成</span>
```
- `data-state` currently has 6 values: `todo`, `in_progress`, `blocked`, `done`, `failed`, `cancelled`. Display text is given separately.
- Dot shapes (current `components.css`): todo hollow, blocked square, failed diamond, cancelled dash; in_progress and done are both solid circles, told apart by color and text.
- Card status mapping: `todo`→`todo`, `doing`→`in_progress`, `blocked`→`blocked`, `done`→`done`; `review` awaits 1 value added to `components.css`; until then use `in_progress` with the text "awaiting review" (待審).
- Errors always come with text.

### fe-19
- Button and input heights use `--ctl-h` (32px), `--ctl-h-sm` (26px), both above the threshold.

### fe-20
- Use the shared `mic.js`: add `data-mic` to the input box, and a `<button class="mic" aria-pressed>` appears beside it automatically.
- Web Speech API, `zh-TW`, no external resources loaded; if the browser doesn't support it, no button is created.
- Only for input boxes giving AI instructions; not for search or filter boxes.
- Pages opened directly via `file://` ask for microphone permission every time; to use voice, open via a local service.

### fe-21
- Reason: the dashboard shows the user's Markdown, HTML, and file names on the page; building them into `innerHTML` is an XSS entry.
- To insert HTML fragments (e.g. content converted from Markdown): convert on the backend and strip scripts, or put it in a sandboxed `iframe`; endpoints returning content as-is add CSP sandbox (backend be-04).
- Attribute values must be escaped too; URLs accept only `http:`, `https:`, and relative paths.

### Optional program checks
- `fe-hardcoded-style` (fe-06, fe-07, fe-12): regex scans page-specific `.css` and `<style>` in `.html`; any of `:\s*#[0-9a-fA-F]{3,8}\b`, `\b(rgba?|hsla?)\(`, `gradient\(`, `user-select:\s*none` is a hit; `components\ui\` is not scanned.
- `fe-token-contrast` (fe-09): Python standard library reads `tokens.css`; for both light and dark sets, text tokens on background tokens ≥4.5:1, `--line-input` on background ≥3:1.
- `fe-labels` (fe-17): Python `html.parser` checks static HTML; `input`, `select`, `textarea` have a matching `label for` or `aria-label`; `button` has text or `aria-label`.
- fe-16 (full keyboard function) and fe-19 (touch targets) cannot be checked by programs; reviewed by AI.
