---
type: Readme
title: office-com
status: draft
---
# office-com

用本機 Microsoft 365（Excel、Word）以 COM 無視窗跑：試算表重算、Word 檢查、Word 追蹤修訂。取代上游 anthropics/skills 的 `recalc.py`、`soffice.py`，不裝 LibreOffice。只限 Windows 有 Office 的機器。來源：卡 L####、L####。skill：`20_shared\30_tools\skills\xlsx\SKILL.md`、`20_shared\30_tools\skills\docx\SKILL.md`。

## 用法
- `python 20_shared\30_tools\cli\office-com\office_com.py xlsx-recalc <檔.xlsx> [--apply] [--pdf <檔.pdf>]`
  - 乾跑：只掃公式，印 JSON（`total_formulas`、`total_errors`、`error_summary`、`no_cached_value`）。
  - `--apply`：Excel 開檔 → CalculateFull → 存回原檔，再掃一次。Excel 會整檔重存。
- `python 20_shared\30_tools\cli\office-com\office_com.py docx-check <檔.docx> [--pdf <檔.pdf>]`
  - 唯讀開檔，印修訂筆數、作者、頁數；`--pdf` 匯出 PDF 供看版面。
- `python 20_shared\30_tools\cli\office-com\office_com.py docx-track <原檔.docx> <輸出.docx> --edits <edits.json> --author <名|""> [--apply]`
  - `edits.json`：UTF-8，`[["舊字串", "新字串"], ...]` 或 `[{"old": "...", "new": "..."}]`；新字串給 `""` 即刪除。每筆只換第 1 處，大小寫相符。
  - 複製原檔到輸出 → Word 開追蹤修訂逐筆 Find/Replace → 存檔 → 把這次新增的 `w:author`、`w15:author`（原檔沒有的作者值）與 `cp:lastModifiedBy` 改成 `--author`，刪 `w15:presenceInfo`；原檔已有的作者保留。
  - `--author` 必填，沒給就停：Word 的修訂作者取自 Office 登入帳號（不是 `UserName`），不改寫就帶出真名。不改使用者的 Word 選項。
  - 作者可空白：`--author ""`（只有空白字元也算空白），修訂作者與 `cp:lastModifiedBy` 寫成空字串。

## 參數
- `--apply`：會改檔的子命令（`xlsx-recalc`、`docx-track`）沒帶就乾跑。
- `--pdf`：輸出 PDF 路徑。
- `--edits`、`--author`：只給 `docx-track`。
- 相對路徑以目前目錄轉絕對路徑並印出。

## 輸出與結束碼
- 每行 `[office-com] OK｜FAIL｜SKIP 訊息`，結果另印 1 行 JSON。
- 0 成功（含乾跑）；1 參數錯或缺 `--author`（未動檔）、公式有錯值或無快取值；2 COM 失敗、有修改字串找不到（輸出檔已寫，內容不完整）。

## 行程
- 每次 `DispatchEx` 開私有的 Excel、Word；記開始前的 PID，結束只等或關自己開的，不碰使用者已開的視窗。

## 怎麼回復
- `xlsx-recalc --apply` 覆寫原檔：先自己複製一份再跑。
- `docx-track` 不動原檔，只寫輸出檔；刪輸出檔即回復。

## 已知限制
- 作者改寫照 Word 慣用的前綴（`w:`、`w15:`、`cp:`）比對字串；別的程式產生、前綴不同的檔不保證改到。
- Find 跨 run 可找到；跨段落、表格儲存格的字串找不到。

## 測試
`python -m pytest -p no:cacheprovider 20_shared/30_tools/cli/office-com/tests -q --tb=line`
- 10 條：缺 `--author` 拒、空白作者乾跑可過（`""`、`"  "` 2 條）、乾跑不寫檔、作者改寫（純 zip）、空白作者改寫（純 zip）、保留原檔作者、xlsx 重算後快取值齊、docx 6 筆修訂作者全為指定名且檔內沒有登入者姓名、docx 空白作者 6 筆修訂。
- 開 Office 的 3 條不標 `DO-NOT-RUN`：只讀寫 pytest 的暫存夾、只關自己開的行程，不改真實狀態（te-05）；沒有 Office COM 的機器自動 skip。
