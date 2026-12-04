---
type: Source
title: Open Knowledge Format
description: 知識檔格式規格：一個資料夾的 Markdown 檔各帶 YAML 檔頭，type 是唯一必填欄。改規章或參考資料庫的檔頭欄位（sources、verified、status、stale_after）時讀
kind: spec
publisher: open-knowledge-format（Google Cloud 發起）
version: "0.3"
published: 2026-11-19
resource: https://github.com/open-knowledge-format/open-knowledge-format
retrieved: 2026-11-22
license: Apache-2.0
access: open
files:
  - {path: original/v0.2/SPEC.md, sha256: 26aa5da029278939f914e578107242d9607d4f2dc5fe153272b82f9ed1030101, bytes: 37748, git: true}
  - {path: original/v0.2/LICENSE.md, sha256: 8c6db340475136df3c1201d458fa5755698eace76e510471ecc9d857d6083dac, bytes: 11359, git: true}
  - {path: original/v0.3/SPEC.md, sha256: a1fcc51be23fce5c1e4e198f0a71af6046a5286503959caa4009311f74fac3f1, bytes: 53835, git: true}
  - {path: original/v0.3/LICENSE.md, sha256: 8c6db340475136df3c1201d458fa5755698eace76e510471ecc9d857d6083dac, bytes: 11359, git: true}
status: stable
stale_after: 2027-05-22
generated: {by: claude-code/strong, at: 2026-11-22}
verified:
  - {by: claude-code/strong, at: 2026-11-22, note: v0.3 SPEC.md 開頭寫 Version 0.3；sha256 與大小由 library.py 算出}
sources:
  - {id: repo, resource: https://github.com/open-knowledge-format/open-knowledge-format, title: 規格 repo（v0.3 起的組織）}
  - {id: v03, resource: https://cloud.google.com/blog/products/data-analytics/introducing-okf-v0-3, title: Google Cloud 部落格 v0.3, last_modified: 2026-11-19}
  - {id: v02, resource: https://cloud.google.com/blog/products/data-analytics/okf-v0-2-adds-trust-signals, title: Google Cloud 部落格 v0.2, last_modified: 2026-07-25}
  - {id: v01, resource: https://cloud.google.com/blog/products/data-analytics/how-the-open-knowledge-format-can-improve-data-sharing, title: Google Cloud 部落格 v0.1, last_modified: 2026-06-13}
tags: [format, knowledge]
---
# Open Knowledge Format

## 原檔
| 檔 | 版本 | 從哪來 | 取得日 |
|---|---|---|---|
| `original/v0.3/SPEC.md` | 0.3 | `https://github.com/open-knowledge-format/open-knowledge-format/raw/main/SPEC.md`；SPEC.md 最後 commit `527e81aff55992be21507e97004286789126f88c`（2026-11-18） | 2026-11-22 |
| `original/v0.3/LICENSE.md` | — | 同 repo `LICENSE.md`（Apache-2.0；與 v0.2 的 LICENSE.md 位元相同） | 2026-11-22 |
| `original/v0.2/SPEC.md` | 0.2 | 舊 repo `https://github.com/GoogleCloudPlatform/open-knowledge-format`，commit `0b87c52c6ef999286c745e19998fdfcd03d5dbee`（2026-08-21）；2026-11-07 下載，從舊夾 `20_shared\30_tools\40_reference\OKF_v0.2\` 照原樣複製 | 2026-11-07 |
| `original/v0.2/LICENSE.md` | — | 同上 | 2026-11-07 |

- 原檔不改、不加註。v0.2 留到沒有規章引用為止，之後進垃圾夾。
- 兩版同名（`SPEC.md`），用版本子夾分開，保留原檔名。

## 章節對照（v0.3）
| 章 | 管什麼 |
|---|---|
| §3 | bundle 結構、保留檔 `index.md`、`log.md` |
| §4 | concept 檔與檔頭欄位 |
| §5 | provenance、trust、lifecycle：`sources`、`generated`、`verified`、`status`、`stale_after` |
| §6 | 連結與路徑解析（v0.3 改為從檔案所在夾算） |
| §7 | 行動者格式 `<producer>/<version>`、`human:` |
| §8–9 | index 檔、log 檔 |
| §10 | Attested Computation（資料管線用，規章用不到） |
| §11–12 | conformance、版本規則 |
| §13 | v0.2 到 v0.3 的改變 |

## 用在哪
- 設計 final2 §15 OKF：參考資料庫與規章只借用檔頭欄位，不依賴它的工具。
- 本資料庫每張 `source.md` 的檔頭：`type`、`status`、`verified`、`sources`、`stale_after` 照 §4–5 的語意。
- 不全採的理由與評估：設計查證檔 `designs/v2/okf-reference.md` 第 5 節。
