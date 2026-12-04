---
type: Source
title: anthropics/skills
description: Anthropic 官方 skill 範例與 Agent Skills 格式。repo 沒有統一授權，多數 Apache-2.0，文件類 skill（docx、xlsx、pptx、pdf）自 2026-11-06 起也是 Apache-2.0（2026-11-25 查證），逐個看 LICENSE.txt。寫 skill 格式或收外來 skill 時讀
kind: skill
publisher: Anthropic
resource: https://github.com/anthropics/skills
retrieved: 2026-11-21
license: 逐個 skill 看（多數 Apache-2.0）
access: link-only
status: stable
stale_after: 2027-05-21
generated: {by: claude-code/strong, at: 2026-11-22}
verified:
  - {by: claude-code/strong, at: 2026-11-21, note: 網址與授權照設計查證檔 designs/v2/roles.md 第 3 節（2026-11-21）；設計查證檔 designs/v2/reuse.md（2026-11-21） 2.12 節}
sources:
  - {id: check, resource: https://github.com/anthropics/skills, title: 設計查證檔 designs/v2/roles.md 第 3 節（2026-11-21）；設計查證檔 designs/v2/reuse.md（2026-11-21） 2.12 節}
tags: [skill, role]
---
# anthropics/skills

## 用在哪
- 設計 final2 §9：現成角色的來源（格式標準）

## 取用
- link-only：不存原檔，用時照網址讀現行版。
- 例外：`skills/docx` 的 `validate.py` 系列、`merge_runs.py`、`comment.py` 原檔複製到 `20_shared/30_tools/skills/docx/third_party/`（commit e4bb5d960d87126ff3b3a8af1a104b7db67560ba，2026-11-25，卡 L####），來源與取捨見該夾 `README.md`。xlsx 只改寫守則，不存原檔。
