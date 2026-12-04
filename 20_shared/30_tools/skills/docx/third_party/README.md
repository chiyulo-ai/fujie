---
type: Readme
title: docx third_party（anthropics/skills）
status: draft
---
# docx third_party

- 來源：https://github.com/anthropics/skills 的 `skills/docx/`，commit `e4bb5d960d87126ff3b3a8af1a104b7db67560ba`（2026-11-16），取得日 2026-11-25（卡 L#### sparse clone）。
- 授權：Apache-2.0，見同夾 `LICENSE.txt`。上游根目錄 `THIRD_PARTY_NOTICES.md` 列的是 imageio、FFmpeg、Pillow、字型，收的檔沒用到，不放。
- 改了什麼：檔案內容一律沒改（ro-13）。只挑檔，相對路徑照上游 `skills/docx/` 保留。
- 留：`scripts/office/validate.py`、`scripts/office/validators/`、`scripts/office/helpers/`、`scripts/office/schemas/`（validate 依賴；`validators/__init__.py` 會載入 pptx 驗證，所以 `helpers/pptx_*.py` 一起留）、`scripts/merge_runs.py`、`scripts/comment.py`、`scripts/templates/`（comment.py 依賴）、`scripts/__init__.py`。
- 沒留：`SKILL.md`（改寫成 `..\SKILL.md`）、`scripts/accept_changes.py` 與 `scripts/office/soffice.py`（要 LibreOffice；soffice.py 會在 temp 編譯並預載原生碼）、xlsx 的 `recalc.py`（改用 `20_shared\30_tools\cli\office-com\`）、docx-js 建檔段。
- 執行前提：Python 3、`lxml`、`defusedxml`；不連網（XSD 內的 http 位址 lxml 預設不抓）。
- 不自動跟上游更新；升級另開卡（ar-14）。

## 用法（要在 `scripts\office\` 或 `scripts\` 下跑，上游以相對匯入）
- 驗證：`cd 20_shared\30_tools\skills\docx\third_party\scripts\office` 後 `python validate.py <檔.docx> --original <原檔.docx> --author <名>`
- 合併 run：`cd 20_shared\30_tools\skills\docx\third_party\scripts` 後 `python merge_runs.py <解壓夾或 .docx> [-o <輸出>]`
- 加註解：`cd 20_shared\30_tools\skills\docx\third_party\scripts` 後 `python comment.py --help`
