---
type: Index
title: skills
status: draft
---
# skills

步驟型的做法。規章寫「怎麼做」，skill 寫「步驟」；兩者衝突以規章為準（設計第 1 節）。

- 每個 skill 1 夾，主檔 `SKILL.md`，一般 Markdown。範本與長表放同夾附檔。
- 不會自動載入：本夾不在 `.claude\skills`。啟動器組開場包時附上本表（名稱、何時用、路徑），AI 要用時自己讀那份 `SKILL.md`。夾外 session（例：夾外審核）直接讀檔照做。
- 檔頭：`type: Skill`、`title`、`name`、`description`（做什麼）、`when`（什麼時候用）、`status`、需要時 `source`（改自哪裡與授權）。
- 內文：何時用、何時不用、步驟（編號，每步寫指令或產出）、產出、常見錯誤。60 行內為度。
- 規定只引用規章份名（例 `domains/menu-page`），不複製條文。工具一律用 `20_shared\30_tools\cli\<工具>\`。
- 平台：步驟的路徑寫 `\`、指令多為 PowerShell，是 Windows 寫法（已驗）。Mac、Linux：路徑 `\` 換 `/`，`python` 換 `python3`，`.ps1` 步驟要先裝 pwsh 7；皆 unverified。各 skill 有「平台」行者以該行為準。
- 新增 skill：本表加 1 行；`10_rulebook/bundles.json` 的 skill 清單同步。

| 名稱 | 何時用 | 路徑 |
|---|---|---|
| new-project | 開新專案、新工具、新頁面；改到既有專案的目的與範圍 | `new-project\SKILL.md` |
| grill | 使用者在場、要逐題追問最沒把握或互相依賴的決定（選用） | `grill\SKILL.md` |
| page-check | 任何 HTML 交付前整頁截圖自看 | `page-check\SKILL.md` |
| prompt-first | UI 施工前先寫各區提示詞、產樣板 HTML 給使用者看畫面改，定稿才施工 | `prompt-first\SKILL.md` |
| council | 難回復的設計、大案的定範圍與定設計、使用者點名會診 | `council\SKILL.md` |
| close-card | 驗收並結案一張卡 | `close-card\SKILL.md` |
| handoff | 到交棒門檻、使用者叫交棒；接手者開場 | `handoff\SKILL.md` |
| away | 使用者要離開、回來時 | `away\SKILL.md` |
| records-clean | 交棒時、使用者回來總結後、封存前，整理使用者的原話 | `records-clean\SKILL.md` |
| archive-sessions | 關掉前任後、使用者回來總結後、一批卡結案時，封存舊 session | `archive-sessions\SKILL.md` |
| merge-inbox | `20_work\inbox.md` 滿 10 筆或規章改版時，併回規章 | `merge-inbox\SKILL.md` |
| import-role | 引進網路上現成的角色或 skill | `import-role\SKILL.md` |
| add-agent | 接 Claude Code 以外的 AI agent | `add-agent\SKILL.md` |
| cleanup | 使用者要全夾整理 | `cleanup\SKILL.md` |
| rename | 改夾名、檔名、術語，影響多檔引用 | `rename\SKILL.md` |
| backup | 使用者開口要備份 | `backup\SKILL.md` |
| review-folder | 夾外 session 的定期全夾審核 | `review-folder\SKILL.md` |
| xlsx | 用 openpyxl 產出或改有公式的 .xlsx；交件前一律 Excel 重算 | `xlsx\SKILL.md` |
| docx | 改既有 .docx 並留追蹤修訂；驗 .docx 結構與修訂 | `docx\SKILL.md` |
| patch-stage | 卡要改 `10_rulebook\`、`.claude\`、`20_shared\10_agents\`：worker 在副本改、出 patch，lead 核授權、套、送審 | `patch-stage\SKILL.md` |
| deliverable-methods | 要做簡報、試算表、流程圖，或評估生圖、影音、側欄分組能不能做時，先查做法、實測值與缺口 | `deliverable-methods\SKILL.md` |
| android-release | Android app 改版後出 APK 或裝機：ASCII 路徑建置、核版號與 SHA-256、問過才 adb 裝、退路 | `android-release\SKILL.md` |

## 附檔
- `new-project\`：`menu-template.html`（單頁菜單）、`chapter-index.html`（分章索引）、`example-menu.html`（填好的例子）、`decision-sheet.md`、`definition-template.md`、`project-skeleton.md`、`types.md`
- `council\templates.md`：各關派工提示
- `cleanup\pitfalls.md`：坑表
- `docx\third_party\`：anthropics/skills 的 validate.py、merge_runs.py、comment.py 原檔（Apache-2.0，來源見同夾 `README.md`）
- `deliverable-methods\examples\budget_flow.py`：標準庫手排座標的流程圖 SVG 範例
- `origins.md`：舊夾 skill 與舊規章細則的處置表
