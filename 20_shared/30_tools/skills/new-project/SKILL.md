---
type: Skill
title: New Project
name: new-project
description: 開新專案：判大小與類型、選做法、談到定案，產出 definition.md、card.md，需要時 spec.json。
when: 使用者說「我想做…」「開個新專案」「幫我規劃…」「繼續某專案的菜單」，或既有專案要改到目的與範圍時；專案做完要結案時。
status: draft
source: 改自舊夾 fake-it（判類型、出口、決定單、版頁）與上一輪 new-project；做法表見設計第 14 節
---
# 開新專案

## 何時用
- 新專案、新工具、新頁面；既有專案改到目的或範圍；專案結案（第 15 步）。
## 何時不用
- 已定案專案內的中型改動：寫 `changes\<名>.md` 改動提案，做完併回定義。
- 半天內、不必看畫面的小事：照第 2 步「小事」直接回文字。

## 步驟
1. 原話照存：`<專案>\docs\menu\00_idea.md`（日期時刻；帳密改成 `<帳密，略>`）。先查同類舊東西：`30_workspace\30_projects\`、`90_archive\README.md`；有就列出問要不要沿用。
2. 判大小，附 1 句理由，使用者可改：
   | 大小 | 判準 | 做法 |
   |---|---|---|
   | 小事 | 半天內；決定 ≤3；不看畫面 | 回「這樣做：…」或 1–3 題附建議；回覆就做 |
   | 一般 | 有畫面或多輸出；幾天內；決定 4–10 | 文字釐清 → 單頁菜單 `menu-template.html` |
   | 大案 | 多組成；用很久；規則數十條 | 文字釐清 → 分章菜單 `chapter-index.html`＋每章 1 頁 |
   | 有子專案 | 能拆成各自驗收的 | 先定母專案定義與子專案清單；每個子專案再照大小走 |
3. 判類型，決定出口（`types.md`）：程式、出遊、研究、採購、文件、其他。有畫面的，再判 `checklist.md` 的適用欄：畫面、App、閱讀、夜用、內容（第 5b 步對照用）。
4. 建專案夾：照 `project-skeleton.md`，位置 `30_workspace\30_projects\<分類>\<英文小寫名>\`；新分類先問使用者。
5. 文字釐清：一次列 3–6 題、編號、附建議。必問：解決什麼、給誰、在哪用、不做什麼、願意花多少時間與額度。
5a. 功能腦爆（一般、大案；小事不跑）：用不同等級的子代理各給不同問法發散，寫 `<專案>\docs\menu\brainstorm\ideas.md`。
   - 題目寫成 1 行通用描述，例「手機上的小說閱讀器」。不放原話、專案名、路徑、人名、個資。
5b. 收斂：由專案的 worker 讀 `ideas.md` 全文，分成 3 堆，寫 `<專案>\docs\menu\brainstorm\converge.md`：
   - 採用：符合第 5 步的目的與範圍，寫成 R 草案、填建議值。
   - 備選：可能有用但不確定，1 行 1 條。
   - 否決：每條附 1 句理由（不符目的、範圍外、和已定的衝突）。只有否決的才拿掉；同義的併成 1 條，不算否決。
   - 對照 `checklist.md` 適用的條目：沒落在採用或備選的，補進採用或寫明否決理由。
6. 菜單（一般、大案）：複製範本到 `<專案>\docs\menu\menu.html`（分章：`index.html`、`c1-definition.html`…）。規定照 `domains/menu-page`、`engineering/frontend`。開新一輪前把上一輪另存 `r<N>.html`。
   - 規則草案下加「細節」節：第 5b 步的採用寫成 R，填好建議值。不算 Q，不佔題數；分章時放規則章。使用者回「細節全部照建議」或點名刪改。
   - 「細節」節下附備選清單與否決清單（含理由），預設收合；使用者點名就升為 R 或撈回。
   - 小事、沒有菜單的：不跑腦爆；`checklist.md` 適用的條目在文字回覆列成 1 行 1 條，附建議。
7. 交頁前跑 `page-check` skill。用 `Start-Process "<完整路徑>"` 開到螢幕；回覆 1–3 行：哪一輪、先看哪裡、最沒把握的題。
8. 回覆存 `docs\menu\answers.md`（`## 第 N 輪 HH:mm`），原話不改寫。下一輪只改點名處。最沒把握的 1–2 題，使用者說要才改用 `grill` skill。
9. 大案、花錢、不可逆的事：定案前出決定單 `decision-sheet.md`（花費、最壞情況、不做的代價），使用者回「開工｜不做｜要改｜再查」。
10. 使用者明說「定案」後寫：
    - `definition.md`：照 `definition-template.md` 8 段；菜單的 R 原樣進 Rules（含細節 R），Done 每條可檢查。App 的必測項每條細節 R 加 1 項。
    - `card.md`：專案卡，格式照 `20_shared\20_work\build\contract.md` 第 7 節，`kind: project`；取號 `python 20_shared\30_tools\cli\card\card.py new --kind project --title "<一句>" --project <專案夾> --apply`。
    - `spec.json`：只在有程式要查的項目時建。
    - `README.md`：是什麼、怎麼跑、夾內有什麼。
11. 拆任務卡：`card.py new --kind task --title "<一句>" --apply`；每張的 Done when 引用 D、R、S 編號；每條 D 至少 1 張卡覆蓋。
12. 定案前要試的技術點：限時試驗程式放 `<專案>\probe\`，定案後用 safe-delete 刪。
13. commit：`docs:<專案>-定案`。
14. 回寫檢查表：專案做完、或寫 `changes\<名>.md` 提案時，使用者事後才補的小功能，每項在 `checklist.md` 加 1 行並附來源；同義的併進舊條。
15. 結案（`workflow.md` wf-21 結案列）：Done 每條過、使用者核後做 3 項，逐項驗：
    - `definition.md` 檔頭改 `status: done`。驗：`Select-String -Path <專案>\definition.md -Pattern '^status: done'` 有 1 筆。
    - 專案卡改 done（指令照 `20_shared\30_tools\cli\card\README.md`）。驗：`python 20_shared\30_tools\cli\card\card.py show <卡號>` 印 `status: done`。
    - `README.md` 補 1 行現況：日期、最後版本、產出位置。驗：該行在檔內。
    - 封存照 lc-15；對外分享照 dl-15、dl-17、dl-18。

## 產出
- `docs\menu\`（原話、各輪菜單、回覆、`brainstorm\` 腦爆與收斂）、`definition.md`、`card.md`、`README.md`；有才建 `spec.json`、`docs\decision-sheet.md`。

## 和卡 L#### 版本的差別（卡 L####，2026-11-24）
- 主要來源：內部卡 是第 5 步逐條過 `checklist.md`；現在是第 5a 步腦爆上千條，第 5b 步收斂。
- `checklist.md`：從主要來源改成收斂時的對照，防腦爆漏掉已知的細節。回寫（第 14 步）照舊。
- 菜單「細節」節：R 來自收斂的採用堆；多附備選與否決（含理由），使用者可撈回。
- 小事：照舊不做菜單，也不跑腦爆，只列 `checklist.md` 適用的條目。

## 常見錯誤
- 定案前寫產品程式；邊看畫面邊改。
- 小事也做菜單；大案塞成 1 頁（問題 >10 題要分章）。
- 改寫使用者回饋；改了沒點名的項目。
- 只寫使用者講到的功能，沒跑腦爆：細節等用了才一項一項補。
- 收斂時自己刪掉看起來怪的想法：沒寫否決理由就不能拿掉。
- 腦爆題目帶專案名、原話或路徑：工具會擋；改成通用描述，不拆題硬送。
- 代核、使用者不審時跳過細節：照建議全收，寫進 Rules。
- 只有程式類出口：出遊、採購的付款與下單由使用者做，AI 只出行動清單。
- 開 5 個專家 session 腦爆：功能發想用第 5a 步的工具；要多方意見的決策改走 `council` skill。
