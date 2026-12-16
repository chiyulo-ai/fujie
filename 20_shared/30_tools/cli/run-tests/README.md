---
type: Readme
title: run-tests
status: draft
---
# run-tests

全夾測試的單一入口：找出測試，依序跑，每組印 1 行與總結。

## 用法
- `python run_tests.py`：跑 `20_shared`、`10_rulebook` 底下的測試。
- `--projects`：連 `30_workspace` 底下的專案測試一起跑。
- `--filter <路徑子字串>`、`--timeout <秒>`（預設照 `config.json`，300）、`--jobs <組數>`（同時跑幾組，預設 1 逐組序列；各組暫存夾分開，輸出仍照組序）、`--list`（只列不跑）、`--json`。
- 環境變數 `RUN_TESTS_FULL_OUTPUT=1`：不過的組印完整輸出（預設只印失敗行與最後 3 行）；CI 用。
- 輸出 `[run-tests] OK｜FAIL｜SKIP <組>（種類，秒數）`，最後 1 行總計。找不到 `node`、`pwsh`（Linux、macOS 常見）的組印 `SKIP <組>：找不到 <直譯器>，未裝直譯器`，不算不過。結束碼：0 全過｜1 有不過｜2 參數錯或找不到根。

## 找法
- 只收名為 `tests` 的夾裡的檔（另加 `config.json` 的 `extra_test_dirs`）。
- 本機才有的測試夾與排除寫在同夾 `config.local.json`（可無；不進 git）：`extra_test_dirs` 接在後面，`exclude` 合併。
- `test_*.py`、`*_test.py`：同一夾 1 組，用 pytest 跑。`*.test.mjs`、`*.test.js`：1 檔 1 組，`node --test`。還留著的 `*.test.ps1`：1 檔 1 組，`pwsh -File`（param 有 `-Tmp` 等就傳暫存夾）。
- 跳過：`node_modules`、`90_archive`、`20_shared\90_trash`、scratch、`40_identity` 等（`config.json`）；junction 不進去。
- 檔頭前 3 行有 `DO-NOT-RUN` 的不跑；`config.json` 的 `exclude` 列的不跑並寫原因。
- 每組的 `TEMP`、`TMP`、`RUN_TESTS_TMP` 指到系統暫存夾的 `ai-run-tests\r<id>\<序號>`（放根外：測試自建假根時往上找不到真根），跑完整夾清掉。逾時停整個子行程樹。
- 舊版 `run-tests.ps1` 與測試已進 `90_trash\yyyyMMdd\`。

## 測試
`python -m pytest 20_shared\30_tools\cli\run-tests -q -p no:cacheprovider`
