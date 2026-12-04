---
type: Skill
title: Xlsx
name: xlsx
description: 用 openpyxl 寫試算表，存檔後一律交本機 Excel 重算並掃錯值與無快取值，再交件。
when: 要產出或改 .xlsx（報表、估價、明細、試算），檔內有公式，或成品要給別人用 Excel、pandas 讀時。
status: draft
source: 守則改寫自 https://github.com/anthropics/skills skills/xlsx/SKILL.md，commit e4bb5d9，Apache-2.0；上游 recalc.py 不收，改用 office-com（內部卡）
---
# 試算表（openpyxl＋Excel 重算）

## 何時用
- 寫新的 .xlsx，或用 openpyxl 改既有的 .xlsx。
- 有公式、跨工作表引用、要匯出 PDF 的。

## 何時不用
- 只讀資料做分析：直接 pandas 讀，不寫檔。
- 沒有 Microsoft 365 的機器：重算步做不到，照實回報。

## 步驟
1. 寫：openpyxl 腳本產檔，照下方守則。腳本與成品放卡指定的夾。
2. 乾跑掃：`python 20_shared\30_tools\cli\office-com\office_com.py xlsx-recalc <檔.xlsx>`。剛存的檔 `no_cached_value` 會列出全部公式格，屬正常。
3. 重算：同指令加 `--apply`（要 PDF 加 `--pdf <檔.pdf>`）。Excel 整檔重存原檔；要留原樣先自己複製。
4. 看結果 JSON：`total_errors` 0、`no_cached_value` 空才算過；結束碼 0。有錯值照 `error_summary` 的格位修公式，回第 1 步。
5. 驗數：抽 2–3 個小計手算或用 `load_workbook(path, data_only=True)` 讀值比對；有 PDF 用 Read 開來看版面。

## 守則（寫公式時）
- 算得出的值寫公式（`=SUM(D2:D6)`），不寫死 Python 算好的數。
- 新函數加 `_xlfn.` 前綴（例 `_xlfn.XLOOKUP`、`_xlfn.IFS`），否則 Excel 顯示 `#NAME?`。
- 工作表名有空格或非英數，引用加單引號：`='Data Sheet'!D7`。
- 合併儲存格只寫左上格。
- 每個新公式格設 `number_format`（金額 `#,##0`、百分比 `0.0%`）。
- 假設、單價、稅率放獨立的格，公式引用該格，不把數字寫進公式。
- 驗算格寫成公式（`=IF(D18=B3,"相符","不符")`），配條件格式標紅；預算類表格另比「實際總計」與上限（卡 L#### 看圖測驗補）。

## 條件格式與圖表
- 範例：`examples\budget_example.py`（公式、`CellIsRule`、`FormulaRule`、`BarChart`；月預算表，卡 L####）。
- 條件格式與圖表經 `xlsx-recalc --apply` 重存後保留（卡 L#### 實測：1 張圖、4 條規則）。
- 圖表軸：設 `chart.x_axis.delete = False`、`chart.y_axis.delete = False`，否則 Excel 不顯示類別名稱與刻度。
- 圖表標題、圖例：設 `chart.title.overlay = False`、`chart.legend.overlay = False`，圖例放 `position = "b"`，否則格線穿過標題與圖例。
- 圖表 `y_axis.title` 可省：卡 L#### 第 2 輪設了它，看圖測驗報刻度字疊字；拿掉並改上一條後第 3 輪正常（兩者哪個是主因未拆開驗）。
- 驗版面：`--pdf` 匯出後用 `python 20_shared/30_tools/cli/pdf-kit/pdf_kit.py to-images <檔.pdf> <夾> --apply` 轉 PNG（pypdfium2；不用 PyMuPDF，AGPL-3.0），只裁圖表區用 Read 看。

## 已知陷阱
- openpyxl 存檔不寫快取值：Excel 開過才有值；pandas、`data_only=True` 讀剛存的檔全是 None。所以第 3 步不能省。
- 用 `load_workbook(path, data_only=True)` 開的活頁簿再 `save()`，公式全換成值（或 None），公式毀掉不可回復。data_only 只用來讀。
- `xlsx-recalc --apply` 會覆寫原檔，且 Excel 重存可能改掉 openpyxl 寫的少數格式細節。
- 外部連結：重算時不更新（`UpdateLinks=0`），引用外部檔的格保留舊值。

## 產出
- .xlsx（含快取值）、重算 JSON 結果、需要時 PDF。

## 常見錯誤
- 跳過重算就交件：對方用 pandas 或預覽看到空白。
- 看到 `no_cached_value` 就以為公式錯：先 `--apply` 再判斷。
