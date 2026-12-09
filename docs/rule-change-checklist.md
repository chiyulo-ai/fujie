---
type: Guide
title: 改規章自檢清單 Rule change checklist
status: draft
---
# 改規章自檢清單 Rule change checklist
改 `10_rulebook/` 前後照做。流程規定在 [`10_rulebook/README.md`](../10_rulebook/README.md)「Changing the rulebook」，本檔只列自檢項與摘要範本。
Run this before and after changing `10_rulebook/`. The process itself is in [`10_rulebook/README.md`](../10_rulebook/README.md).

## 改前 Before
- [ ] 使用者同意了這次改動（au-06）；改 Charter 是紅線，要單次同意（au-04）。
- [ ] 先搜過現有規章，沒有已涵蓋的條；能改現有條就不新增。
- [ ] 確定放哪卷哪份；值放 [`10_rulebook/50_settings/`](../10_rulebook/50_settings/)，規章只寫設定 ID（gv-04）。
- [ ] 新名詞先查 [`10_rulebook/glossary.md`](../10_rulebook/glossary.md)，1 物 1 名（nm-12、nm-13）。
- [ ] 新條用新條號；舊條號不重用（gv-05、gv-06）。
- [ ] 教訓與長期決定先進合併清單 [`20_shared/20_work/inbox.md`](../20_shared/20_work/inbox.md)，一次合回（gv-11）。

## 改後 After
- [ ] 來源寫進 `10_rulebook/origins/<卷>.md`（gv-07）。
- [ ] 帶〔guard〕〔check〕尾註的條，[`10_rulebook/enforcement.json`](../10_rulebook/enforcement.json) 同步登記（gv-10）。
- [ ] 長度在設定 `common.rules.size_limits` 內。
- [ ] 改了標題或條號：跑 `python 20_shared/30_tools/cli/bundle/bundle.py <角色>` 看開場包沒有 WARN。
- [ ] 跑 `python 20_shared/30_tools/cli/check/check.py`，結果不比改前差。
- [ ] 改過的檔回到未審（gv-19）。

## 變更摘要範本 Change summary template
PR 說明或卡的 Result 貼這段：
```
規章變更摘要
- 改了哪些條：<條號>（新增｜修改｜刪除）
- 檔：<路徑>
- 為什麼：<1 行；來源或事件>
- 使用者同意：<時間、方式>
- 影響：<哪些角色的開場包、哪些工具或設定>
- 檢查：check.py <改前結果> → <改後結果>；bundle.py <角色> <有無 WARN>
- 沒做：<項與原因>
```
