# fujie 的 Claude Code 層

[fujie](../README.md) 包內的選配層：hooks、啟動器、看門、Claude Code 設定表、專案設定範本。
這是作者個人的 Claude Code 設定，只支援 Windows；移植自理，起點見[已知限制](#已知限制)。不用 Claude Code 可以不理它，其他部分單獨就能跑。

## 內容
| 路徑 | 用途 |
|---|---|
| [`20_shared/10_agents/claude-code/launch/`](../20_shared/10_agents/claude-code/launch/) | 啟動器：依角色組開場包、帶入角色設定檔、開 `claude` session |
| [`20_shared/10_agents/claude-code/hooks/`](../20_shared/10_agents/claude-code/hooks/) | hooks：紅線與付費守門、收工閘門、每回合狀態列、寫卡提醒等 |
| [`20_shared/10_agents/claude-code/notes.md`](../20_shared/10_agents/claude-code/notes.md) | 只有 Claude Code 才會犯的錯，注入開場包 |
| [`10_rulebook/50_settings/agents/claude-code/`](../10_rulebook/50_settings/agents/claude-code/) | Claude Code 設定表（hooks、limits、permissions、launch、features、models、handoff） |
| [`20_shared/30_tools/cli/watch/`](../20_shared/30_tools/cli/watch/) | 看門：session 停住就經啟動器重開（讀 hooks 的 `common.py`） |
| [`.claude/settings.example.json`](../.claude/settings.example.json) | 專案設定範本（選配） |

各夾的 `README.md` 寫用法、參數、結束碼。

## 安裝與啟用
clone、前置軟體、驗證照 [`INSTALL.md`](INSTALL.md)。需要 Windows、PowerShell 7、Claude Code CLI。

專案設定是選配，跑下面這行啟用。`.claude/settings.json` 已存在時會報 `FileExistsError` 停下、不動原檔，改成自己對照範本合併：
```
python -c "d=open('.claude/settings.example.json','rb').read(); open('.claude/settings.json','xb').write(d)"
```
啟用後，在本資料夾開的 Claude Code 會套用：deny 清單、關自動記憶、內建 skill、claude.ai connectors 與 workflows、對話紀錄保留 36500 天等；完整內容看範本檔。複製出的檔是未追蹤檔，不想提交就留著。

- 試跑啟動器（只印指令，不開視窗）：`python 20_shared/10_agents/claude-code/launch/launch.py lead --dry-run`
- 開 lead：雙擊 [`20_shared\10_agents\claude-code\launch\lead.bat`](../20_shared/10_agents/claude-code/launch/lead.bat)。失敗時視窗會 `pause` 等按鍵，好讓你看錯誤；從腳本或別的 shell 呼叫時改用 `python 20_shared\10_agents\claude-code\launch\launch.py lead`，不會停住。

## 測試
本層的測試包在 `python 20_shared/30_tools/cli/run-tests/run_tests.py` 裡，在根目錄跑。

## 已知限制
- 只支援 Windows（PowerShell 7、`.bat`）。macOS、Linux 只用其他部分，照 [`PORTING.md`](../PORTING.md) 與 [「用別家 AI」](REFERENCE.md#用別家-ai-other-vendors)（`REFERENCE.md`）自己接啟動器。
- `launch/launch.sh` 只是轉呼叫 `launch.py` 的 1 行殼，留給自己移植的人當起點（工具邏輯都寫在 Python，`.ps1`、`.sh` 只當啟動殼）；沒在 macOS、Linux 測過，不算支援。
- 不經啟動器直接開 `claude`：啟用了專案設定（見上）就有它的 deny（第 1 層）與 PreToolUse 的 `pay_guard.py`（第 2 層，只擋不注入）；沒有收工閘門、寫卡提醒與其他注入文字的 hooks（只掛在啟動器帶入的角色設定檔，pl-07 不准放專案設定）。此時角色名空白：只套 denylist 中 scope 含 all 或 roles、且 guard 沒限定角色的項。經啟動器開的 session 兩處都掛 pay_guard，同一個工具呼叫（`tool_use_id`）只第 1 個實例檢查，子代理額度只記 1 次。
- 角色設定檔（`launch/settings/*.settings.json`）只擋付費網域的 WebFetch，其餘網域可讀；規章權限表的 Rule of Two 欄只記錄不擋。點名公司區或個人區的卡，不要同時要它讀外部網頁。
- 開 lead（[`INSTALL.md`](INSTALL.md) 第 5 步之後）沒有自動驗證（會開真 session、花額度）。乾跑指令由 `launch/tests/test_step5_dryrun.py` 驗：本機 HEAD 乾淨 clone，啟用與未啟用專案設定各跑 1 次；claude 換成假檔，不連網。第 1 次仍先跑乾跑看印出的指令。

## 移除
搬走或刪掉這幾處：[`20_shared/10_agents/claude-code/`](../20_shared/10_agents/claude-code/)、[`10_rulebook/50_settings/agents/claude-code/`](../10_rulebook/50_settings/agents/claude-code/)、[`20_shared/30_tools/cli/watch/`](../20_shared/30_tools/cli/watch/)、[`.claude/settings.example.json`](../.claude/settings.example.json)（啟用過的話加 `.claude/settings.json`）。之後在根目錄跑 `python 20_shared/30_tools/cli/settings/settings.py index --apply`。

## 變更與授權
併入前的變更見 [`changelog-claude-code.md`](changelog-claude-code.md)，之後的見 [`CHANGELOG.md`](../CHANGELOG.md)。MIT，見 [`LICENSE`](../LICENSE)；商標與隸屬說明見 [`NOTICE.md`](../NOTICE.md)。

本專案為獨立作品，與 Anthropic 無隸屬，未獲其背書；Claude、Claude Code 為 Anthropic 的商標。fujie is an independent project, not affiliated with or endorsed by Anthropic.
