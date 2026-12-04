---
type: Readme
title: pdf-kit
status: draft
---
# pdf-kit

PDF 判型（文字型或掃描型）、取字、合併、分割、列與填表單、頁轉圖。只用 pypdf（BSD-3-Clause）、pypdfium2（BSD-3-Clause、Apache-2.0）、Pillow（MIT-CMU）；不用 pymupdf（AGPL-3.0）、pdf2image（要 poppler）。掃描型的字由 AI 讀 `to-images` 出的圖辨識。來源：卡 L####、L####。skill：`20_shared\30_tools\skills\pdf\SKILL.md`。

## 用法
- `python 20_shared\30_tools\cli\pdf-kit\pdf_kit.py info <檔.pdf>`：頁數、`kind`（text｜scanned｜mixed｜empty）、每頁抽字數與有無圖、表單欄位數、是否加密。
- `... text <檔.pdf> [--out <檔.txt>] [--apply]`：抽文字層，每頁加 `=== page N ===`；沒給 `--out` 印到畫面。沒有文字層的頁印 WARN。
- `... merge <輸出.pdf> <檔1.pdf> <檔2.pdf> ... [--apply]`：照順序合併，寫完讀回核總頁數。
- `... split <檔.pdf> <輸出夾> --ranges 1-3,4,5-9 [--apply]`：每段 1 檔，檔名 `<原檔名>_p1-3.pdf`，寫完逐檔核頁數。
- `... form-list <檔.pdf>`：列欄位 `name`、`type`（/Tx、/Btn、/Ch）、`value`、`page`、`states`（checkbox）、`options`（選單）。
- `... form-fill <檔.pdf> <輸出.pdf> --values <values.json> [--apply]`：`values.json` 是 UTF-8 的 `{"欄位名": "值"}`；設 `NeedAppearances`；寫完讀回比對。
- `... to-images <檔.pdf> <輸出夾> [--pages 1-5] [--dpi 150] [--max-px 1600] [--tiles 1] [--apply]`：每頁 `p001.png`；`--tiles N` 切成上下 N 段（各重疊 5%），檔名 `p001_1.png`。

## 參數
- `--apply`：會寫檔的子命令（text 帶 `--out` 時、merge、split、form-fill、to-images）沒帶就乾跑，印計畫 JSON。
- `--ranges`、`--pages`：1 起算，逗號分隔，`a-b` 為含頭尾的範圍。
- 相對路徑以目前目錄轉絕對路徑並印出。

## 輸出與結束碼
- 每行 `[pdf-kit] OK｜WARN｜FAIL 訊息`，結果另印 1 行 JSON。
- 0 成功（含乾跑）；1 拒絕且未寫檔（參數錯、檔案不存在、頁碼超出、欄位名不存在、值不在可選值、輸出等於輸入）；2 中途失敗（讀寫錯、頁數或讀回不符）。

## 測試
- `python -m pytest -p no:cacheprovider 20_shared/30_tools/cli/pdf-kit/tests -q --tb=line`
- fixture 由 `tests\fixtures.py` 在暫存夾自建（文字型、可填表單、1 頁繁中掃描型）；`python 20_shared\30_tools\cli\pdf-kit\tests\fixtures.py <夾>` 可另存一份並寫 `scan_truth.txt`。掃描 fixture 依序找中文字型：Windows `msjh.ttc`、`mingliu.ttc`、`kaiu.ttf`；macOS PingFang、STHeiti；Linux Noto Sans CJK、wqy-zenhei（清單在 `tests/fixtures.py` 的 `CJK_FONTS_POSIX`）；都沒有時只跳過用到掃描檔的測試（macOS、Linux unverified：未實機跑過）。

## 怎麼回復
- 不改輸入檔；輸出等於輸入時拒絕。刪輸出檔或輸出夾即回復。
- 輸出檔已存在時直接覆寫：要留舊檔先自己複製。

## 已知限制
- 不可填的表單（沒有 AcroForm 欄位）不處理。
- 填中文值靠閱讀器依 `NeedAppearances` 重繪外觀；pypdf 不產中文外觀。
- 加密檔只回報 `encrypted`，不解密。
