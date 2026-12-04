---
type: Skill
title: Rename
name: rename
description: 套改名表：先改引用、記大小與雜湊、git mv、搬後比對、出錯回復。
when: 要改夾名、檔名、術語或識別字，且影響 2 個檔以上時。
status: draft
source: 改自舊夾 11_policies\details\rename.md
---
# 改名

平台：Windows 已驗；Mac、Linux 照 `20_shared/30_tools/skills/README.md` 的「平台」換寫法，unverified。

## 何時用
- 夾名、檔名、術語、設定鍵的改名，牽涉多檔引用。
## 何時不用
- 單檔改名且沒有任何引用：直接 `git mv`。
- 凍結路徑、`90_archive`、`20_shared\40_identity`：不動；凍結路徑要改走 `cleanup` 的最後 1 波。

## 步驟
1. 先提交現狀：`git status --short` 乾淨才開始；要改的檔有未提交改動就先 commit。
2. 寫改名表：`20_shared\20_work\scratch\<卡號>\rename\map.tsv`，UTF-8，表頭 `old	new	kind	frozen`（kind：path、term、id、ui）。新詞先查 `10_rulebook\glossary.md`（`data/naming`）。
3. 乾跑找引用：`git grep -n -F "<old>"` 每列跑 1 次，結果存 `refs.txt`。term、id、ui 依上下文判，誤中的列另記不改。
4. 記搬前狀態：每個要搬的檔記大小與 SHA256 → `before.tsv`：
   ```
   Get-ChildItem -Recurse -File <夾> | % { "{0}`t{1}`t{2}" -f $_.FullName,$_.Length,(Get-FileHash $_.FullName -Algorithm SHA256).Hash }
   ```
5. 改引用：詞依長度由長到短掃 1 次，不重複替換；ASCII 詞加字界。frozen 列不動。
6. 搬檔：`git mv "<old>" "<new>"`，由深到淺；只改大小寫的經暫名 2 步（`a`→`a.tmp`→`A`）。每步記一行進 `move.log`。
7. 搬後比對：重算 `after.tsv`，對 `before.tsv` 比檔數、大小、雜湊；不符立即停，照第 9 步回復。
8. 驗：`python 20_shared\30_tools\cli\check\check.py` 斷連結 0；跑受影響工具的測試；`git grep -F "<old>"` 只剩改名表允許的出處註記。
9. 回復：
   - 未提交：照 `move.log` 由下往上 `git mv` 搬回，再 `git restore -- <檔>` 還原內文。
   - 已提交：`git revert <hash>`。
10. commit：`refactor:<範圍>-改名 <old>→<new>`，訊息附改名表路徑。

## 產出
- `scratch\<卡號>\rename\`：`map.tsv`、`refs.txt`、`before.tsv`、`after.tsv`、`move.log`。

## 常見錯誤
- 先搬後改引用：中途壞掉時引用與檔案兩邊都不對。
- 短詞先替換，把長詞切壞（例：先換 `card` 再換 `card.py`）。
- Windows 只改大小寫一步搬：git 看不到改動。
- 改了啟動器、hook 引用的路徑而沒先改它們：session 開不起來。
