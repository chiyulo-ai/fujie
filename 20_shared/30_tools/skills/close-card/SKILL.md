---
type: Skill
title: Close Card
name: close-card
description: 驗收並結案一張卡：核證據、派沒看過過程的 reviewer、改狀態、清 scratch、commit。
when: worker 回報 done、blocked、failed，子代理交回成果，或 lead 自己做完一張卡要結案時。
status: draft
source: 改寫上一輪 close-card skill；併入舊夾 40_config\skills\pm-close 的 reviewer 提示
---
# 驗收與結案

平台：Windows 已驗；Mac、Linux 照 `20_shared/30_tools/skills/README.md` 的「平台」換寫法，unverified。

## 何時用
- 卡要從 doing 或 review 改成 done、failed，或 blocked 要處置時。
## 何時不用
- 還沒做完的工作；使用者自己的事項。

## 步驟
1. 看回報：首行 `HH:mm <卡號> <done｜blocked｜failed>：<一句>`，接著證據，最後沒做的與原因。格式不合或沒證據：退回 1 次，不替它補。
   - blocked：lead 能代決且可回復的，代決並記進卡的 Decisions；要使用者定的，進卡的 Open 與給使用者的待決定。
   - failed：記原因，判斷重開、改範圍或取消。
2. 核證據（lead 親自做）：對照卡的 Done when 逐條找證據，且至少親自看 1 項實物。
   - 提交：`git show --stat <hash>`，改的檔都在卡的 Scope 內。
   - 測試：照回報的指令重跑；不能重跑的寫原因。
   - 產物：開檔或開頁看過；HTML 要有 `page-check` 的紀錄。
   - 範圍外的改動：退回，或記下報使用者。
3. 機械檢查：`python 20_shared\30_tools\cli\check\check.py`，本卡新增的 FAIL 要 0。
4. 獨立審查：開 1 個沒看過過程的唯讀子代理（standard 級；要判斷設計時 strong 級）。只給卡路徑、產物路徑、提交範圍，不給作者的結論與 lead 的看法。機械式的小卡（搬檔、改路徑、只動文字）可省，卡上寫明。提示照抄：
   ```
   你是審查者，只讀，不改檔、不執行會寫入的指令。
   讀卡 <路徑> 的 Done when，檢查產物 <路徑> 與提交 <hash 或範圍>。
   首行：HH:mm 審查 <合格｜不合格>｜不合格 <N> 項｜疑問 <N> 項
   逐條對 Done when：合格／不合格／無法判斷，不合格附 檔:行 與缺什麼。
   另查：範圍外的改動、留下的臨時檔、沒處理的待定、規定矛盾，各附 檔:行。
   證據不足判不合格。刻意的設計不算缺陷。不寫摘要、讚美、潤飾建議。20 行內。
   ```
   回覆沒有 `檔:行` 或超過 20 行：退回 1 次。
5. 判定：
   - 不合格屬實：寫進卡的 Log（哪一條、缺什麼），傳回原 worker。修正最多 2 輪；超過改 failed 或 blocked，報使用者。
   - 審查判錯：卡上記理由，照合格處理。
6. 結案：
   - `python 20_shared\30_tools\cli\card\card.py accept <卡號> --verdict "<審查結果 1 行>" --apply`：卡要是 review、`20_shared\20_work\cards\reviews\<卡號>.md` 要有結論；不審（wf-11）加 `--no-review "<理由>"`；`--force` 只給 status 不是 review 的表外轉換。呼叫者是該卡 owner 或 worker、reviewer 會被擋（擋自收），請派工者執行。`set`、`do` 不可到 done。收不了：`card.py set <卡號> --status blocked --apply`，Next 寫原因。Result 段寫證據與審查結果 1 行。
   - 關掉這張卡開的 session：只關卡上記的（`20_shared\10_agents\claude-code\README.md`）。
   - 清 scratch：`python 20_shared\30_tools\cli\safe-delete\safe_delete.py 20_shared\20_work\scratch\<卡號> --reason "<卡號> 結案" --apply`。只清自己放的。
   - 同類錯誤出現第 2 次：在 `20_shared\20_work\inbox.md` 加 1 行教訓（之後由 `merge-inbox` 併回）。
   - 新冒出的事：開新卡或記進 lead 卡的 Next。
7. commit：`git commit -m "<類型>:<範圍>-<做了什麼>" -- <本卡的路徑>...`，類型 feat、fix、docs、chore、refactor。提交後 `git show --stat HEAD` 只含本卡的檔。遇 `index.lock` 等 5 秒重試，不刪鎖。不 push、不跳過提交前檢查。
8. 對使用者：下一則回覆寫 1 行（事情本身＋證據），不寫卡號。

## 常見錯誤
- 只信回報不看實物。
- 把作者的結論交給 reviewer：審查會照著作者的前提走。
- 清到別人放的 scratch。
