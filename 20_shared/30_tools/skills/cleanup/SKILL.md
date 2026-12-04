---
type: Skill
title: Cleanup
name: cleanup
description: 全夾整理：唯讀盤點、定目標、分區分波做、搬動後逐項比對、驗收、回顧。
when: 使用者說「全夾整理」「全站整理」，或夾外審核（review-folder）提出整理提案且使用者同意時。
status: draft
source: 改自舊夾 11_policies\details\cleanup.md 與 40_config\skills\site-cleanup\SKILL.md（R1 紀錄）；坑表在 pitfalls.md
---
# 全夾整理

平台：Windows 已驗；Mac、Linux 照 `20_shared/30_tools/skills/README.md` 的「平台」換寫法，unverified。

## 何時用
- 使用者開口要整理整個夾，或同意夾外審核的整理提案。
## 何時不用
- 單一專案內的整理：照該專案的卡做。
- 只改名：用 `rename` skill。只刪幾個檔：直接用 safe-delete。

## 步驟
1. 授權問 1 次（使用者在場時）：範圍、要不要動規章、session 上限、額度預算。記進 lead 卡的 Decisions。範圍預設扣除 `90_archive`、`30_workspace\10_company`、`20_shared\40_identity`；個人區只改名、封存。
2. 盤點（唯讀，子代理 ≤4，standard 級）：檔數、字數、卡數、版本化檔名、專案數、斷連結。量法寫成腳本存 `20_shared\20_work\scratch\<卡號>\cleanup\measure.py`，結果存 `baseline.md`，之後複量用同一支。
3. 跑現況檢查：`python 20_shared\30_tools\cli\check\check.py`，命中數記進 `baseline.md`。
4. 定目標：只寫對基準的比例（例：自寫 .md ≤0.5B），寫進卡的 Done when。中途最多改 1 次，只加嚴。
5. 列凍結路徑：設定檔、hook、啟動器引用的路徑與頂層夾 → `frozen-paths.txt`。凍結路徑排在最後 1 波，使用者在場、其他 session 都停後才動。
6. 分區派卡（`card.py new --kind task --title "<一句>" --apply`），每區 1 張、可寫路徑不重疊：
   - 規章與方法（只有這區改規章、術語表）｜工具｜減量與封存｜介面文字。
7. 分波：工具先支援新結構，規章才換正式；改名照 `rename` skill。大改在副本做，驗過才換。
8. 搬動後每批比對：來源與目的的檔數、總大小、每檔 SHA256；不符立即停。
9. 刪除一律 `python 20_shared\30_tools\cli\safe-delete\safe_delete.py <路徑> --reason "<一句>" --apply`；批次刪的「不刪清單」寫死在卡上。
10. 搬的一方同批改引用；改完跑 `check.py`，斷連結 0。
11. 驗收：複量第 2 步的數字對照目標；`check.py` FAIL 0；回歸測試全過；1 位沒參與的 reviewer 審（`close-card` skill）。
12. 回顧：做法、決策、耗用的 session 數、問題 → 新坑寫進 `pitfalls.md`；可通用的教訓寫進 `20_shared\20_work\inbox.md`。

## 產出
- `scratch\<卡號>\cleanup\`：`baseline.md`、`measure.py`、`frozen-paths.txt`、複量結果。
- 各區任務卡、垃圾夾紀錄、回顧。

## 常見錯誤
- 先搬夾後改 `.gitignore`：機密可能進 git。
- 改名前沒封存已關的 session：路徑搬走後 resume 失效。
- 「舊詞 0」沒先定義：只比對改名表的全詞、只算現行說明檔。
- 夜間動凍結路徑：權限分類器會擋，留到使用者在場。
- 更多：`pitfalls.md`。
