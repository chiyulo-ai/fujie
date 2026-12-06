---
type: Readme
title: safe-delete
status: draft
---
# safe-delete

刪檔、刪夾的唯一工具：搬進 `20_shared\90_trash\<YYYYMMDD>\<原相對路徑>`，可回復。規定：`data/lifecycle` lc-01；guard `no-direct-delete`。

## 用法
- `python safe_delete.py <路徑>... --reason <一句> [--apply]`
- `python safe_delete.py --list-file <清單檔> --reason <一句> [--apply]`（UTF-8，可帶 BOM；1 行 1 路徑；空行與 `#` 開頭略過）
- `python safe_delete.py clear --older-than <天> [--apply]`：清掉早於 N 天的日期夾。只給使用者用（清垃圾由使用者做）。
- 預設乾跑，`--apply` 才搬或清。`--reason` 必填。
- 搬的 `--apply` 跑完在最後 1 行前多印 `OK 垃圾夾 20_shared/90_trash/ 共 <n> GiB`；量不到只印 WARN，不影響結束碼。
- 輸出 `[safe-delete] OK｜WARN｜FAIL｜STOP …`。結束碼：0 全成｜1 有拒或敗、參數錯｜2 中途失敗（log 寫不進、搬後比對不符）。

## 拒
- 根目錄本身、根外路徑、不存在、含 `*` `?` `..`、頂層夾本身。
  - 例外：頂層的快取夾（`.pytest_cache`、`__pycache__`、`.mypy_cache`、`.ruff_cache`），不在設定 `common.layout.root_allowlist`（`10_rulebook\50_settings\common\layout.json`），且 `git check-ignore` 判為忽略，才放行。設定讀不到就拒。
- `.git`、`90_archive`、`20_shared\40_identity`、`20_shared\90_trash`、根的 `README.md`、`.gitignore`、`.gitattributes`。
- 路徑上任一層是 junction 或 symlink。
- `10_rulebook`：只准已提交且沒有改動、沒有未追蹤檔的（git 就是退路）；`10_rulebook` 本身不准。

## 怎麼搬
- 搬前後比對檔數、大小、SHA-256；不符回 STOP、結束碼 2。
- `20_shared\90_trash\delete.log` 每筆記「搬中」再記「已搬」或「敗」：時刻、相對路徑、目的、檔數、大小、原因。清垃圾記「清除」。
- 同日同路徑撞名：時戳 `_HHMMSSfff` 插在副檔名前。
- git 追蹤中的檔，印提交時要跑的 `git add -A -- ":(literal)<路徑>"`。
- 根目錄從本檔位置往上找同時有 `10_rulebook` 與 `20_shared` 的夾。
- 舊版 `Remove-SafeItem.ps1` 與測試已進 `90_trash\yyyyMMdd\`。

## 測試
`python -m pytest 20_shared\30_tools\cli\safe-delete -q -p no:cacheprovider`
