---
type: Tool
title: settings
status: draft
---
# settings

查詢與檢查設定子表 `10_rulebook/50_settings/**/*.json`；重產總表 `index.md` 的筆數；印角色摘要給啟動器放進開場包。Python 3 標準庫，Windows 與 Linux 都能跑。根目錄從本檔往上找同時有 `10_rulebook` 與 `20_shared` 的夾；`--root` 可指定。

## 指令
| 指令 | 做什麼 |
|---|---|
| `get <id>` | 印單筆（JSON） |
| `value <id>` | 只印值：字串原樣，其餘印 JSON。給別的程式用 |
| `table <子表>` | 列 1 張；收 `common.quota` 或 `common/quota` |
| `find <關鍵字>` | 搜 id、name、note（不分大小寫） |
| `summary <角色>` | 印該角色用得到的值，10 行內。角色：lead、sub-lead、worker、reviewer |
| `check` | 全部檢查，見下 |
| `index [--apply]` | 重產 `index.md` 標記 `<!-- index:begin -->` 與 `<!-- index:end -->` 之間的表；預設乾跑 |

輸出 `[settings] OK｜WARN｜FAIL｜STOP｜SKIP …`（查詢指令直接印資料）。結束碼：0 OK 或 WARN｜1 FAIL（check 有錯、查無）｜2 STOP（參數錯、找不到根）。

## 給程式用
```python
import sys
sys.path.insert(0, str(root / "20_shared" / "30_tools" / "cli" / "settings"))
from settings import load_value, load_entry
load_value("common.quota.five_hour_checkpoint")            # 90
load_value("common.session.handoff_point")["lead"]      # lead 的交棒門檻（int）
load_value("x.y.z", default=None)                       # 查無時回 default；不給 default 就丟 SettingsError
```
- hook 與工具一律這樣讀，不在程式裡留第 2 份數字。
- `load_value` 每次讀全部子表（約 30 個小檔），不快取；hook 是短行程，不必快取。

## 子表格式
```json
{"table": "common.quota", "title": "管什麼", "reviewed": "未審",
 "entries": [{"id": "common.quota.five_hour_checkpoint", "name": "…", "kind": "value", "value": 90,
              "status": "planned", "implements": "", "where": [{"at": "<檔或位置>", "verify": "<怎麼核對>"}],
              "source": "維護者 2026-11-21", "note": "", "roles": ["lead"]}]}
```
| 欄 | 規則 |
|---|---|
| `table` | id 字首；每筆 `id` 都以 `<table>.` 開頭。子表 id 不重複 |
| `title`、`reviewed` | 進總表的「管什麼」「上次審核日」；`reviewed` 預設「未審」 |
| `id` | `common.<區>.<名>`、`claude-code.<區>.<名>`、`machines.<台>.<名>`、`tools.<工具>.<名>`（跨工具登記表 `tools.ports`、`tools.external` 在子表 `tools`）、`legacy.<區>.<名>`；全部不重複。區、名、工具名用 snake_case（nm-09；`claude-code` 是 vendor 名，照舊） |
| JSON 鍵 | snake_case（角色 `sub-lead` 當鍵寫 `sub_lead`，`summary` 自動對）。照抄 vendor 設定檔的鍵與環境變數名保留原樣 |
| `kind` | `value`、`list`、`map`、`trigger`、`unset`（刻意不設，`value` 用 null） |
| `status` | `legacy`、`planned`、`applied`、`declined`、`retired`；`legacy` 只放 `legacy/` |
| `implements` | 指向別筆的 id（通常是 `common`），可空；指不到就 FAIL |
| `where` | 陣列；每項有 `at`、`verify` |
| `source` | 使用者哪天說的，或「lead 定」、舊檔出處；必填 |
| `roles` | 選填；`summary` 依這欄挑。每個角色最多 10 筆 |
| legacy 專用 | `category`（conflict、missing、extra）、`disposition`（採用、不採用、改值）、`adopted_as`（正式 id 或清單；指不到就 FAIL） |

- `agents/_template/` 等以 `_` 開頭的夾不讀。
- 上限（每張 40 筆、摘要 10 行、總表 60 行、角色清單）本身登記在 `tools.settings.*`。

## check 判 FAIL 的
JSON 讀不了｜缺 `table`、`title`、`entries`｜id 重複｜id 不以子表字首開頭｜必填欄缺或空｜`kind`、`status` 不在清單｜`implements`、`adopted_as` 指不到｜`where` 格式錯｜子表超過 40 筆｜角色摘要超過 10 筆｜legacy 子表缺 `disposition` 或 status 不是 legacy｜正式子表放了 legacy｜`index.md` 缺、超過 60 行、或筆數過期｜settings-ref：`10_rulebook/<卷夾>/*.md` 反引號裡的 `common.`、`claude-code.`、`machines.`、`tools.` id 在設定表查不到（卷夾清單在 `tools.settings.rule_volumes`；`<台>` 這類佔位段配任一段；檔名如 `machines.md` 不算）。
WARN：`kind` 是 `unset` 但 `value` 不是 null。
SKIP：settings-ref 引用的廠商層（如 `claude-code.`）沒裝（`10_rulebook/50_settings/agents/<廠商>/` 不存在），每個廠商 1 行彙總引用數；不影響摘要行與結束碼。

## 測試
`python -m pytest 20_shared/30_tools/cli/settings/tests -q`（fixture 自建在 `tmp_path`，不碰真子表）。真子表用 `settings.py check` 驗。
