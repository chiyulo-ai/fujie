---
type: README
title: bundle
status: draft
---
# bundle

組開場包：依角色、卡、worker 型，把 Charter、規章的 Brief 或 Core、文風、角色檔、設定摘要、skill 清單、notes、卡組成 1 個文字檔，並報各段計數與開場 API token 估值（計數：CJK 1 字 1 計；英文詞、數字、路徑 1 個 1 計；其餘符號 1 個 1 計）。任何一家 AI 都用同一支。

## 用法
`python bundle.py <minimal|baseline|worker|reviewer|sub-lead|lead> [--card <路徑>] [--type <worker 型>] [--session <名>] [--out <檔>] [--agent claude-code] [--check] [--force]`
- 預設寫到 `20_shared\20_work\usage\bundles\<session 名>.md`。`--check` 只量不寫。
- 結束碼：0 已寫檔｜1 拒絕且未動檔（超過上限、角色不明、對照表壞）｜2 寫檔失敗。
- 超過上限：`[bundle] FAIL 超過上限`，並列各段計數；不寫檔。`--force` 仍寫（除錯用），印 WARN，結束碼 0。
- 超過總上限：`[bundle] WARN 開場約 N API token，超過 limit_total M`；照常寫檔，結束碼 0。
- OK 行：`計入=<counted>／<limit> 全檔=<total> 約=<估值>／<limit_total> API token`；對照表沒有 `token` 段就不印 `約=`。

## 內容從哪來
| 段 | 來源 | 算進上限 |
|---|---|---|
| Charter | `10_rulebook\charter.md` 的段（組合指定 v1、v4、v6） | 是 |
| 文風 | `bundles.json` 的 `style` 3 行 | 是 |
| 角色 | `10_rulebook\60_roles\functional\<型>.md` 或 `60_roles\<角色>.md` | 否 |
| 規章 Core | 組合的 `core` ∪ 角色檔頭 `rules` ∪ 專案 `definition.md` 檔頭 `rules` ∪ 卡的 `rules`、`rules_ref`；重複的只給 1 次 | 是 |
| 規章 Reference | 只有卡的 `rules_ref` 點名的份 | 否 |
| 規章 partial | 組合的 `partial`：只給列出的條號與同條號的 Reference 小節 | 是 |
| 規章 Brief | 組合的 `brief`，扣掉已給 Core 的 | 是 |
| 設定摘要 | `cli\settings\settings.py summary <組合>`，10 行內 | 否 |
| Skill | `20_shared\30_tools\skills\*\SKILL.md` 檔頭的 `name`、`description` 第 1 句、路徑；lead 與 sub-lead 全表，worker 只列卡檔頭 `skills` 點名的 | 否 |
| 可用 worker 型與常用指令 | 組合 `commands: true`（lead、sub-lead）；worker 型由程式從 `role_files` 第 1 個夾列出，指令取 `bundles.json` 頂層 `commands.lines`；超過 `commands.max_chars` 只警告 | 否 |
| Notes | `20_shared\10_agents\<agent>\notes.md` | 否 |
| 卡 | 卡的全文，放最後；組合有 `card_sections` 時只附那幾段（reviewer：Goal、Done when、Scope、Result） | 否 |

- 對照表：`10_rulebook\bundles.json`。改組合、上限、條號清單都改那個檔，不改程式。
- 組合由角色檔頭的 `bundle` 決定（例：型 `reviewer` → 組合 `reviewer`）；沒有角色檔就用角色名。
- 來源檔不存在：列 `WARN`、略過那一段，不當掉。
- notes 不存在且沒裝 Claude Code 層（`check.py` 的 `agent_layer_installed`，看 check 設定 `agent_layer_dir`）：列 `SKIP`、不算警告；裝了層卻缺 notes 仍 `WARN`。
- `minimal` 只有 100 字版 Charter，沒有標題與文風段。
- 精簡用的可選鍵（卡 L####；組合沒寫就照原樣全給）：`role_rules: "brief"`、`type_core`、`role_sections`、`strip_provenance`、`partial[].ref`／`ref_lines`／`ref_match`、`on_demand`、`notes_sections`、`review_carry_own`／`review_carry_fields`／`review_carry_lines`、`skills: "names"`、`card_tail`、`card_drop_done`。說明在 `bundles.json` 的 `fields`。
- 開場沒給的內容，觸發點寫在組合的 `on_demand`，組成「用到才讀」段。
- 上限有 2 種，數值只在 `bundles.json`：`limit` 用 COUNT_TOKEN 計數量「算進上限」的段，超過 FAIL；`limit_total` 用 API token（模型實收）量全檔開場，超過 WARN。
- API token 估值＝`token.overhead`＋`token.per_count`×全檔計數；overhead 是每個 session 首輪固定的系統提示與工具定義。

## API token 倍數重量
- 方法：每個 session 取 transcript 首輪 API 輸入 token（input＋cache_creation＋cache_read），對 `20_shared\20_work\usage\bundles\<session>.md` 的計數做最小平方回歸；截距＝overhead，斜率＝per_count。
- 2026-12-02 實量（卡 L####）：772 個 session，per_count 1.495、overhead 17577、R2 0.972；script 與結果在 `<內部草稿>`。
- 換 model 或 Claude Code 大改版後重量 1 次，改 `bundles.json` 的 `token`。

## 回復
- 程式：`git revert <提交>`；對照表的 `limit_total`、`token` 拿掉即回到只查 `limit`。

## 給別的程式用
`build(root, role, card=None, wtype=None, session=None, agent='claude-code', table=None)` 回傳 `ok`、`text`、`combo`、`limit`、`counted`、`total`、`tokens`（沒有 `token` 段時 None）、`limit_total`、`rows`、`warnings`、`errors`。啟動器與 `subagent_context.py` 用這個。

## 測試
`python -m pytest 20_shared\30_tools\cli\bundle\tests -q -p no:cacheprovider`
