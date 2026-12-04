---
type: Readme
title: safe-delete tests
status: draft
---
# tests

safe_delete.py 的測試，在 pytest 的 tmp_path 建假根（含 git），不碰真垃圾夾。`python -m pytest 20_shared\30_tools\cli\safe-delete -q -p no:cacheprovider`；run-tests 自動收。
