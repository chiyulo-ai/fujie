---
type: Skill
title: Docx
name: docx
description: 改既有 Word 檔並留追蹤修訂：Word 自動化逐筆替換、作者改成指定名，再用上游 validate.py 驗。
when: 要在別人給的 .docx 上改字並讓對方看到修訂（合約改稿、審閱回覆），或要驗一份 .docx 的結構與修訂是否完整時。
status: draft
source: 改寫自 https://github.com/anthropics/skills skills/docx/SKILL.md，commit e4bb5d9，Apache-2.0；保留的上游腳本見 third_party\README.md（內部卡）
---
# 改 Word 留追蹤修訂

## 何時用
- 改既有 .docx 的字句，要留 `w:ins`／`w:del` 修訂給對方看。
- 驗一份 .docx：XSD 結構、漏標的修改。

## 何時不用
- 從零建新文件：用 python-docx 或 Word 範本；本 skill 不含建檔。
- 沒有 Microsoft 365 的機器：改走第 6 步的 XML 備援。

## 步驟
1. 列修改：寫 `edits.json`（UTF-8）`[["舊字串","新字串"], ...]`；刪除給 `""`。舊字串要在原檔逐字存在、在同一段內。
2. 乾跑：`python 20_shared\30_tools\cli\office-com\office_com.py docx-track <原檔> <輸出> --edits <edits.json> --author <名>`。
3. 執行：同指令加 `--apply`。結束碼 2 且 `miss` 有值＝那幾筆找不到，修 `edits.json` 重跑。
4. 檢查：`python 20_shared\30_tools\cli\office-com\office_com.py docx-check <輸出> --pdf <輸出.pdf>`；修訂筆數（每筆替換＝1 ins＋1 del）、作者只剩指定名；用 Read 開 PDF 看版面。
5. 驗證：`cd 20_shared\30_tools\skills\docx\third_party\scripts\office` 後 `python validate.py <輸出> --original <原檔> --author <名>`，要 `All validations PASSED!`。
6. 備援（Word 做不到時，例：要加註解、跨段替換）：`third_party\scripts\merge_runs.py` 合併碎 run，手改 `word/document.xml` 包 `w:ins`／`w:del`，加註解用 `comment.py --author <名>`，再跑第 5 步。

## 已知陷阱
- `--author` 必填：Word 的修訂作者取自 Office 登入帳號，改 `UserName` 無效；不改寫就帶出使用者真名。工具事後改寫檔內作者與 `lastModifiedBy`，不改 Word 選項。
- 自己寫 Word COM 時，`Find.Execute` 的具名參數 Word 無聲略過：回傳 True 但沒換。一律用位置參數（照 `office_com.py` 的 `docx_track`）。
- 每筆只換第 1 處；同字串要換多處就列多筆。
- 原檔已有的修訂作者保留不改，只改這次新增的；原檔作者若就是使用者真名，成品仍會有，交件前看 `docx-check` 的 `authors`。
- `comment.py` 預設作者是 `Claude`，一律帶 `--author`。

## 產出
- 輸出 .docx（原檔不動）、PDF、validate 結果。

## 常見錯誤
- 直接覆寫原檔：工具拒絕輸出與原檔同路徑。
- 只看結束碼 0 就交：要對過修訂筆數與 PDF。
