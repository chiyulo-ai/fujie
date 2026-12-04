---
type: Readme
title: 參考資料庫
description: 80_library 放什麼、怎麼加 1 筆、哪些進 git
status: draft
---
# 參考資料庫（80_library）

## 放什麼
- `external\<代號>\source.md`：來源卡。1 份外部來源 1 個夾。
- `external\<代號>\original\`：開放授權的原檔（規格、白皮書、別人做好的角色連同 LICENSE）。不改、不加註、不轉檔覆蓋。
- `external\<代號>\private\`：不能進 git 的原檔（`personal-copy`、`paid`）。只存本機，雜湊記在來源卡。
- `notes\`：自己寫的長文。規章 Reference 太長時拆到這裡，原處留連結。
- `index.md`：來源清單。由 `library.py index --apply` 產生，不手改。
- 參考資料不注入任何角色。規章 Reference、卡的 Scope 點名時才讀。
- 只有 1 個專案用的來源放該專案的 `reference\external\<代號>\`，格式相同；2 個以上專案用到就搬來這裡。

## 來源卡
- Markdown 加 YAML 檔頭。檔頭欄位借用 OKF（`external\okf\`）：`type: Source`、`status`、`verified`、`sources`、`stale_after`。
- 代號＝夾名：小寫英數與連字號，`<發行者或系列>-<文件>`，不含版本（改版時連結不斷）。
- 必填：`type`、`title`、`description`、`kind`、`publisher`、`resource`、`retrieved`、`license`、`access`、`status`、`stale_after`、`verified`。
- 有就填：`version`、`published`、`files`、`generated`、`sources`、`tags`、`superseded_by`。
- `description`：是什麼、什麼時候讀。
- `kind`：`spec`｜`standard`｜`whitepaper`｜`paper`｜`book`｜`article`｜`doc`｜`tool`｜`skill`｜`role`｜`dataset`。
- `files`：每筆 `{path, sha256, bytes, git}`；`path` 從來源卡所在夾算。
- `status`：`draft` 還沒核對｜`stable` 現行｜`deprecated` 停用（配 `superseded_by`）。
- `stale_after`：下次檢查更新的日期。預設 spec、tool、doc 6 個月；standard 12 個月；文章、論文、白皮書、書填 `null`。
- `verified`：誰、哪天核對過網址、版本、雜湊。`null`＝未查證，索引的狀態欄會寫「未查證」。
- `by` 的寫法：AI 寫 `<工具>/<等級>`（例 `claude-code/strong`），使用者寫 `human:owner`。
- 內文：`## 用在哪`（設計或規章哪裡用到），有原檔時加 `## 原檔`、`## 章節對照`。

## 取用方式與 git
| `access` | 是什麼 | 原檔放哪 | 進 git |
|---|---|---|---|
| `open` | 開放授權（Apache-2.0、MIT、BSD、CC-BY）、標準組織公開文件 | `original\` | 是（保留 LICENSE、NOTICE） |
| `personal-copy` | 公開但未標授權的 PDF、白皮書、網頁列印檔 | `private\` | 否；只記雜湊與取得方式 |
| `paid` | 付費內容（ISO 標準、付費報告、電子書） | `private\` | 否；`license` 寫條款摘要，先確認能不能交給 AI 讀 |
| `link-only` | 只記網址，不存原檔 | 無 | 來源卡進 git |

- `private\` 由本夾 `.gitignore` 排除。
- 20 MB 以上的開放原檔也放 `private\`、`git: false`，靠雜湊核對。
- 無授權、GPL、AGPL 的程式碼與 skill 不複製進來，改 `link-only`。

## 加 1 筆
1. 乾跑看骨架：`python 20_shared\30_tools\cli\library\library.py add <代號> --file <原檔> --access open --kind spec --title "<名稱>" --resource <官方網址> --license <SPDX>`
2. 沒問題加 `--apply`：建 `external\<代號>\source.md`，原檔複製進 `original\`（`open`）或 `private\`（其他）。只記網址時不給 `--file`，`--access link-only`。
3. 補完來源卡的 TODO 欄與 `## 用在哪`；核對過網址與雜湊再填 `verified`、`status: stable`。
4. `library.py index --apply` 重產 `index.md`，再跑 `library.py check`。

## 換版與停用
- 新版原檔放進 `original\`（同名時用版本子夾，例 `original\v0.3\SPEC.md`），更新 `version`、`files`、`retrieved`。
- 舊版留到沒有規章引用，再進垃圾夾。
- 整份停用：`status: deprecated`＋`superseded_by`。

## 從規章指過來
- 寫在規章 Reference 層的條號底下：`[OKF §5](../80_library/external/okf/source.md)（SPEC.md §5）`。Core 不放連結。
- 定位用章號與頁碼文字，不依賴 `#fragment`。
- `index.md` 的「哪幾條規章引用」由程式從這些連結算出。

## 檢查
- `library.py check`：缺必填欄、雜湊或大小不符、`git: true` 的原檔不存在 → FAIL；過了 `stale_after`、`git: false` 的檔不在本機或沒列入 `.gitignore`、原檔沒登記、規章連結斷掉、`index.md` 不是最新 → WARN。
- 工具說明：`20_shared\30_tools\cli\library\README.md`。
