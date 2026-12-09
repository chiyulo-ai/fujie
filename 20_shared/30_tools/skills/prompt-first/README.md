---
type: Index
title: prompt-first 產生器
status: draft
---
# prompt-first

用途：`prompt_board.py` 由提示詞 md 產「提示詞先決」樣板 HTML。步驟見同夾 `SKILL.md`。

## 用法
```
python 20_shared/30_tools/skills/prompt-first/prompt_board.py --md <提示詞.md> [--md ...] [--layout <版面.html>] --out <樣板.html> [--force] [--apply]
```

## 參數
- `--md`：提示詞 md，可多個。各區標題 `## [E1] 區名`；標記為字母＋數字（可再接 1 個小寫字母）。
- `--layout`：目標頁 HTML。元素加 `data-pf="E2"`（多區空格分）或 `id="E2"` 就在該處顯示小條；沒放的區進右上「全域」清單。省略則用空白頁。
- `--out`：產出檔。已存在要加 `--force`；不可與版面檔同一檔。
- `--apply`：真的寫檔；不加只乾跑，印區段與分配。
- 版面檔裡前次產生器插入的 `pf-style`、`pf-script` 會先移除再插，可拿樣板當版面重跑。

## 輸出
每行 `[prompt-board] OK｜WARN｜FAIL｜SKIP 訊息`。

## 結束碼
- 0：成功（乾跑或已寫）。
- 1：拒絕，未寫檔（找不到檔、md 沒有區段、產出檔已存在未加 `--force`、產出檔等於版面檔）。
- 2：中途失敗。

## 測試
```
python -m pytest -p no:cacheprovider 20_shared/30_tools/skills/prompt-first/tests -q
```

## 退回
工具只寫 `--out` 指定的 1 個檔；刪掉該檔即復原（用 `20_shared/30_tools/cli/safe-delete/safe_delete.py`）。移除本 skill：整夾移走，並撤回 `20_shared/30_tools/skills/README.md` 的 1 行。
