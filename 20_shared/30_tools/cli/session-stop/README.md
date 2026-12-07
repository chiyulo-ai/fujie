---
type: README
title: session-stop
status: draft
---
# session-stop

依 session 名找 Claude Code 行程並結束。只准 5 種：同一張卡的前任｜自己開的接手者｜lead 關啟動器開的 worker、reviewer｜總 lead 關 sub-lead｜總 lead 關已交棒的舊 lead。其餘拒絕。

## 用法
`python session_stop.py --name <要關的 session> --card <卡號或路徑> --as <自己的 session 名> [--apply]`
- `--as` 沒給：`--card` 是有 owner 的 lead 卡時取它的 owner，印 `OK --as 沒給，取 lead 卡 owner：<名>`；其餘卡 STOP、回 1。
- 預設乾跑：印會關哪個 pid、子行程數、外層殼。`--apply` 才關。
- 准許條件（讀卡）：
  - `owner`＝呼叫者，且 `previous`＝對象（接手者關前任；舊的 reclaim 之後關新的）
  - `owner`＝呼叫者，且 Log 有「放行關前任：<對象>」（`handoff.py release` 之後）
  - `previous`＝呼叫者、`owner`＝對象，且 Log 有「交棒：<呼叫者> → <對象>」（舊的關自己開的接手者）
  - lead 關 worker、reviewer，3 項全成立：`--card` 是 lead 卡（`kind: lead`）且 `owner`＝呼叫者；有啟動紀錄 `20_shared/20_work/usage/launch/<對象>.json` 且 `role` 是 `worker` 或 `reviewer`，紀錄有 `session` 欄位時須等於對象名；對象不是任何 lead 卡的 `owner` 或 `previous`
- 一律拒：關自己（對象＝呼叫者，或對象是呼叫者行程的祖先）、名字對到 0 個或 2 個以上行程、名字帶萬用字元或空白。
- lead 條件下拒：呼叫者不是該 lead 卡的 `owner`（worker、reviewer 不能關別人）、沒有啟動紀錄、`role` 是 `lead`、`sub-lead`、`assistant` 或空、名字帶路徑字元。
- 拒絕時印 `STOP 拒：<原因>`。
- 找法：行程名或命令列是 claude，命令列帶 `-n <名>` 或 `--name <名>`。Windows 讀 `Win32_Process`（經 pwsh），Linux 讀 `/proc`，沒有 `/proc` 的 macOS 改用 `ps -axo`（unverified：未在 Mac 實機跑過）。
- 關法：父行程是命令列含 `launch` 的殼（pwsh、cmd、bash）時連殼一起關，終端機窗跟著關；Windows `taskkill /T /F`，Linux、macOS 先 SIGTERM 再 SIGKILL（含子行程）。關完重查，仍在＝結束碼 2。
- 關成功後在卡的 Log 加「已關 session <名>（pid …，由 <呼叫者>）」；對象是 `previous` 就清空。
- `--card` 是 lead 卡（`kind: lead`）時，關成功或行程已不在而 SKIP（帶 `--apply`）後，同步清該卡 State：Running 拿掉第 2 欄是對象名的項（`<卡號> <名>`，以「；」分）；Waiting 在「｜until:」前以「、」分項，拿掉含對象名（整個詞）的項，全拿光就清空含 until（a2-F19）。批次、`card.py accept` 呼叫也照做。乾跑不寫。回復：從 git 還原卡的 State 行。
- 權限過、而目標行程已不在：一律印 `SKIP <名> 的行程已不在或不是 Claude 行程（<卡 <卡檔> 已 done｜權限理由>）；Claude 不用關，非 Claude agent 請手動關`（只認 Claude Code 行程），結束碼 0；帶 `--apply` 時照上條清 lead 卡 State。權限不過照拒（結束碼 1）。這句只在 `gone_message()` 定義；`card.py accept` 找不到 worker 行程時印同一句（前加 `不關 session：`、不帶括號理由）。
- 結束碼：0 成（含乾跑、上一條的 SKIP）｜1 拒（權限不過、對到多個行程、是呼叫者自己）｜2 停後仍在。
- lead 關自己派的 worker、reviewer：`--card` 給 lead 卡（例 `L0001`），不是 worker 的卡；`--as` 給 lead 自己的 session 名。
- 總 lead 關 sub-lead：`python session_stop.py --name sub-<線名>-<任次> --card <總 lead 卡> --as <lead 名> [--apply]`；要 `--card` 是總 lead 卡（短名不是 `lead-` 開頭）且 owner＝呼叫者、對象名 `sub-` 開頭（新式 `sub-<線名>-<任次>`、舊式 `sub-lead-<範圍>` 都是）、啟動紀錄 `role: sub-lead` 且 `card` 指向 sub-lead 卡（短名 `lead-` 開頭）、對象不是總 lead 卡的 owner 或 previous；sub-lead 卡 Running 列的 session 還有行程時 `FAIL`、結束碼 1、不關，列出名字。
- 總 lead 關已交棒的舊 lead：`python session_stop.py --name lead<N> ----as <lead 名> [--apply]`；要 `--card` 是總 lead 卡且 owner＝呼叫者、啟動紀錄 `role: lead` 且 `card` 指向同一張卡、對象不是任何總 lead 卡的 owner 或 previous（現任與待命中的前任走 `handoff.py release`）、對象不在卡的 Running、對象啟動紀錄的 `started_epoch` 早於呼叫者的。行程已不在時印 `SKIP`、結束碼 0、不動卡。

## 批次
`python session_stop.py --name <a> --name <b> … --card <lead 卡> --as <自己> [--apply]`
`python session_stop.py --all-closed-cards --card <lead 卡> --as <自己> [--apply]`
- `--name` 可重複；重複的名字只算 1 次。`--all-closed-cards`：`usage/launch/*.json` 中 `role` 是 worker、reviewer，紀錄的卡 `status: done`，行程還在的全部。兩者擇一。

`python session_stop.py --stale-predecessors [--apply]`
- 不用 `--card`、`--as`：掃全部卡，`previous` 非空、Log 最後一行 `交棒：<previous> → <owner>` 已滿設定 `common.session.standby_minutes` 的 max（讀不到 55）分的，各以該卡 owner 為呼叫者關前任；權限同「同一張卡的前任」。關後清 `previous`、卡 Log 寫 `已關 session`。行程已不在印 SKIP。沒有符合的印 `OK 沒有待命超過 N 分的前任`。與 `--name`、`--all-closed-cards` 擇一。
- 由誰跑：lead 或看門程式定時呼叫；裝了 Claude Code 層時 worker 跑會被 hook session-open 擋。
- 行程表開頭掃 1 次；每個對象照上面的准許條件各自判，逐個印結果，最後 1 行 `共 N 個：已關 x、拒 y、停後仍在 z`。
- 卡的 Log 只加 1 行「已關 session a、b（N 個，由 <呼叫者>）」；乾跑不寫。
- 結束碼取最差的：有任何停後仍在＝2，否則有任何拒＝1，全成＝0。
- 回復：關掉的用 `launch.py <角色> --card <卡> --resume <session id>` 接回。

## 和舊版不同
- 舊 `Stop-Session.ps1`（已進垃圾夾）認 `AGENTS.md` 找根、可 `-All` 一次關全部。新版每個名字都要過准許條件；批次只收結案卡的 worker、reviewer。
- 不按視窗標題關窗（教訓：標題過時會關錯）。
- 不做封存：見 `cli\archive\README.md`。

## 測試
`python -m pytest 20_shared/30_tools/cli/session-stop/tests -q -p no:cacheprovider`（假行程表，不關真行程）
