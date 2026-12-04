---
type: Notice
title: 外部來源與授權
status: stable
---
# NOTICE

本專案的規章與 skill 參考或改寫了下列外部來源。登記檔在 `10_rulebook/80_library/external/<名>/source.md`。
本 repo 不附這些來源的原檔（`access: link-only` 只存連結；原檔除下節所列外一律不帶）；用時照網址讀現行版，授權以原處為準。

| 來源 | 作者／發布者 | 網址 | 授權 | 取用 |
|---|---|---|---|---|
| AGENTS.md | Agentic AI Foundation（Linux Foundation） | https://agents.md/ | unknown（網站未見授權條款） | link-only |
| alchaincyf/nuwa-skill（女媧） | alchaincyf | https://github.com/alchaincyf/nuwa-skill | MIT | link-only |
| Effective harnesses for long-running agents | Anthropic | https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents | unknown（部落格文章，未標授權） | link-only |
| anthropics/skills | Anthropic | https://github.com/anthropics/skills | 逐個 skill 看（多數 Apache-2.0） | link-only |
| ast-grep | ast-grep | https://github.com/ast-grep/ast-grep | MIT | link-only |
| axe-core | Deque Systems | https://github.com/dequelabs/axe-core | MPL-2.0 | link-only |
| check-jsonschema | python-jsonschema | https://github.com/python-jsonschema/check-jsonschema | Apache-2.0 | link-only |
| Claude Code agent teams 文件 | Anthropic | https://code.claude.com/docs/en/agent-teams | 官方文件；未標開放授權 | link-only |
| Claude Code best practices | Anthropic | https://code.claude.com/docs/en/best-practices | 官方文件；未標開放授權 | link-only |
| Claude Code /goal 文件 | Anthropic | https://code.claude.com/docs/en/goal | 官方文件；未標開放授權 | link-only |
| Claude Code hooks 文件 | Anthropic | https://code.claude.com/docs/en/hooks | 官方文件；未標開放授權 | link-only |
| Claude Code memory 文件 | Anthropic | https://code.claude.com/docs/en/memory | 官方文件；未標開放授權 | link-only |
| Claude Code statusline 文件 | Anthropic | https://code.claude.com/docs/en/statusline | 官方文件；未標開放授權 | link-only |
| Claude Code subagents 文件 | Anthropic | https://code.claude.com/docs/en/sub-agents | 官方文件；未標開放授權 | link-only |
| claude-code-templates：session-handoff | davila7 | https://github.com/davila7/claude-code-templates | MIT | link-only |
| gitleaks | gitleaks | https://github.com/gitleaks/gitleaks | MIT | link-only |
| Writing a good CLAUDE.md | HumanLayer | https://www.humanlayer.dev/blog/writing-a-good-claude-md | unknown（部落格文章，未標授權） | link-only |
| Advanced context engineering for coding agents | HumanLayer | https://www.humanlayer.com/blog/advanced-context-engineering | unknown（部落格文章，未標授權） | link-only |
| mattpocock/skills（grill-me、grilling） | Matt Pocock | https://github.com/mattpocock/skills | MIT | link-only |
| msitarzewski/agency-agents | msitarzewski | https://github.com/msitarzewski/agency-agents | MIT | link-only |
| obra/superpowers | Jesse Vincent（obra） | https://github.com/obra/superpowers | MIT | link-only |
| Open Knowledge Format | open-knowledge-format（Google Cloud 發起） | https://github.com/open-knowledge-format/open-knowledge-format | Apache-2.0 | open |
| Harness engineering（OpenAI） | OpenAI（Ryan Lopopolo） | https://openai.com/index/harness-engineering/ | unknown（文章，未標授權） | link-only |
| pa11y | pa11y | https://github.com/pa11y/pa11y | LGPL-3.0 | link-only |
| pre-commit | pre-commit | https://github.com/pre-commit/pre-commit | MIT | link-only |
| Python-Markdown | Python-Markdown | https://github.com/Python-Markdown/markdown | BSD-3-Clause | link-only |
| Ruler | intellectronica | https://github.com/intellectronica/ruler | MIT | link-only |
| rulesync | dyoshikawa | https://github.com/dyoshikawa/rulesync | MIT | link-only |
| Send2Trash | arsenetar | https://github.com/arsenetar/send2trash | BSD-3-Clause | link-only |
| stylelint | stylelint | https://github.com/stylelint/stylelint | MIT | link-only |
| wshobson/agents | wshobson | https://github.com/wshobson/agents | MIT | link-only |

## 第三方原檔與改寫（Apache-2.0）

本 repo 整體為 MIT；下列部分另依 Apache License 2.0。

| 位置 | 上游 | 授權 | 關係 |
|---|---|---|---|
| `20_shared/30_tools/skills/docx/third_party/` | https://github.com/anthropics/skills `skills/docx/` @e4bb5d9 | Apache-2.0（夾內 `LICENSE.txt` 全文） | 上游原檔照用，未修改 |
| `10_rulebook/80_library/external/okf/original/` | https://github.com/open-knowledge-format/open-knowledge-format（v0.3，SPEC.md @527e81a）、https://github.com/GoogleCloudPlatform/open-knowledge-format（v0.2 @0b87c52） | Apache-2.0（夾內 `LICENSE.md` 全文） | 上游原檔照用，未修改 |
| `20_shared/30_tools/skills/docx/SKILL.md` | https://github.com/anthropics/skills `skills/docx/` @e4bb5d9 | Apache-2.0 | 改寫（中文重寫，流程與工具不同） |
| `20_shared/30_tools/skills/xlsx/SKILL.md` | https://github.com/anthropics/skills `skills/xlsx/` @e4bb5d9 | Apache-2.0 | 改寫（中文重寫，流程與工具不同） |

`docx/third_party/` 內的 XSD 為 ECMA-376／ISO/IEC 29500、Microsoft Open Specifications、W3C（`xml.xsd`）的 schema，`mce/mc.xsd` 為 docx4j 修改版（檔頭自述）；著作權屬原發布者，Apache-2.0 不及於 XSD 本身。

## 商標與隸屬

本專案為獨立作品，與 Anthropic、OpenAI、Google 無隸屬，未獲其背書；Claude、Claude Code 為 Anthropic 的商標，其他產品名屬各自的權利人。
