---
type: Readme
title: check tests
status: draft
---
# tests

- `test_check.py`：check.py 每項檢查，在 pytest 的 tmp_path 建假根。
- `test_precommit.py`：根目錄 `.pre-commit-config.yaml` 的 hook 清單；gitleaks 擋暫存區的假金鑰、放行 `tests/fixtures/`（沒裝 gitleaks 就略過）。
- `test_staged.py`：`--precommit` 讀暫存區（`git cat-file :<路徑>`）不讀工作樹；暫存區與工作樹內容不同的檔、只在暫存區的檔、帳密夾不讀、card-schema 的暫存副本與清理、沒有 git 時讀磁碟。
- `test_git_hooks.py`：`git-hooks/pre-commit`、`commit-msg` 在暫存 repo 以 `core.hooksPath` 實跑：乾淨提交過且未暫存改動不動、假金鑰擋下、只在工作樹的假金鑰不擋、暫存區 BOM 擋下、訊息格式擋下（沒裝 gitleaks 或 sh 就略過）。
- `test_decisions_append.py`：`decisions-append` 在暫存 repo 實跑：加行 OK、改行與刪行 WARN、trim 搬進歷史檔 OK、歷史檔早有的行再刪仍 WARN、只改工作樹不查、新卡 OK、沒有提交 SKIP。
- `test_card_moves.py`：`card-moves` 在暫存 repo 實跑（複製 `cli\card\card.py` 取轉換表）：(a) owner 自收、owner 是退回的 lead；(b) sub-lead 收別人派的卡；(c) review→done 沒收件、done→doing 沒強制轉換；1 次提交 todo→review、有強制轉換的不報；since 前的 Log 不判；config 值逐項比對；沒有 card.py SKIP。
- `test_md_style.py`：`md-body`、`path-sep` 在假根實跑：標題跳級、第 2 個 `#`、`*`／`+` 清單、碼塊內不算、卡模板從 `##` 起、範圍外不看；`\` 路徑、卡不看；給檔只看給的檔；有 git 只看改動檔；不進 warn 基準、`--strict` 仍 WARN；config 值逐項比對。
- 跑：`python -m pytest 20_shared\30_tools\cli\check -q -p no:cacheprovider`；run-tests 自動收。
