---
type: Skill
title: Records Clean
name: records-clean
description: 整理使用者的原話：把 hook 存的原文交 light 級去語助詞、改錯字、轉台灣用語，存成每日檔與索引；別家 AI 從對話紀錄抽。
when: lead 在 3 個事件點做：交棒時｜使用者回來、總結送出之後｜封存之前。
status: draft
source: 設計第 10 節「紀錄」
---
# 整理原話

平台：Windows 已驗；Mac、Linux 照 `20_shared/30_tools/skills/README.md` 的「平台」換寫法，unverified。

## 何時用
- 上述 3 個事件點各 1 次。不是每則都做。
## 何時不用
- 平常每回合：原文已由 hook 存檔，不花額度。
- 打字的原話：直接存，不必整理（工具會標出）。

## 步驟
1. 彙整：`python 20_shared\30_tools\cli\records\records.py collect`（乾跑，看則數與日期）。0 則就結束；有就加 `--apply`，寫成 `20_shared\20_work\records\user\<日期>.pending.md`。
2. 整理提示是固定檔：`20_shared\30_tools\cli\records\clean-prompt.md`。
3. 派 light 級子代理，給 `clean-prompt.md` 與 pending 檔的路徑；它直接改 pending 檔，改完把檔頭改成 `status: cleaned`。整理規則（提示已帶，這裡列來核對）：
   - 語音的：去語助詞與重複、改正辨識錯字、轉台灣用語。
   - 保留使用者的用詞、先後、語氣強度；改口處留最後的說法並註明。
   - 不改成條列、不合併不同主題、不加他沒說的。每則 1 段。
4. 抽查：挑 2 則對原文看；有改寫成條列、漏句、加料的，退回 1 次。
5. 寫入：`python 20_shared\30_tools\cli\records\records.py finalize <YYYY-MM-DD> --apply`。轉成 `20_shared\20_work\records\user\<日期>.md`，重產索引 `user\index.md`（時刻｜主題｜影響哪張卡）。
6. 別家 AI（沒有 hook）：在它交棒或結案時 `python 20_shared\30_tools\cli\records\records.py collect --transcripts <對話紀錄夾> --agent <家名> --apply` 從它的對話紀錄抽原話，再走第 2–5 步。
7. commit：`docs:records-原話 <日期>`。`raw\` 不進 git。

## 產出
- `records\user\<日期>.md`（每則 1 段＋索引）。

## 常見錯誤
- 整理成條列：會失真。
- 合併 2 則不同主題的話。
- 用 strong 級以上整理：這件事 light 級夠。
- 抽查時改內容：只退回，不自己重寫。
