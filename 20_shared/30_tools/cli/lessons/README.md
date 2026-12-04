---
type: Readme
title: lessons
status: draft
---
# lessons

教訓統計：讀分類後的教訓表 `classified.tsv`，依 key 計次數、再犯、角色，產出 `report.md`（結論前 20 項、全表、lead 卡教訓）。規定：`general/governance` gv-11 定期統計。來源：卡 L#### 的 `20_shared/20_work/scratch/research-202611/lessons/report.py`，卡 L#### 搬來；卡 L#### 把寫死的資料與固定文字移到 meta JSON，程式只留邏輯。

## 用法
- `python 20_shared/30_tools/cli/lessons/report.py <classified.tsv> <out report.md> --meta <meta.json>`
- 例：`python 20_shared/30_tools/cli/lessons/report.py 20_shared/20_work/scratch/research-202611/lessons/notes/classified.tsv <內部草稿> --meta <內部草稿>`

## 參數
- `<classified.tsv>`：UTF-8，Tab 分欄，無表頭；欄位 key、出處、角色、再犯、carry、原歸類、問題、建議。carry 欄非空的列不計次。
- `<out report.md>`：輸出檔，整檔覆寫，UTF-8、LF。
- `--meta <meta.json>`（必填）：UTF-8 JSON。必填欄 `title`（報告標題）、`keys`（`{key: {lesson, handled, suggestion}}`）；選填 `intro`（開頭說明行）、`extra`（`{key: [附加依據]}`）、`decide`（要先決定的）、`lead_extra`（`[[教訓, 依據, 已處理否, 建議歸類]]`）、`unread`（沒讀到的）。
- L#### 那份 meta 在 `<內部草稿>`（由舊程式抽出，`dump_meta.py`）。
- 報告的「產生」指令與「輸入」統計（列數、carry 略過數、類數、附加依據數）由本次輸入算；meta 的 `intro` 原文照印。

## 輸出與結束碼
- 成功印 `[report] OK keys=<類數> top=<結論項數> -> <輸出路徑>`，結束碼 0。
- key 不在 meta、輸入或 meta 讀不到、meta 缺必填欄：印 `[report] FAIL <原因>`，結束碼 1，不寫輸出檔。

## 怎麼回復
- 只寫 `<out report.md>` 1 個檔；回復＝用 git 或 safe-delete 處理該輸出檔。

## 測試
`python -m pytest 20_shared/30_tools/cli/lessons -q -p no:cacheprovider`
