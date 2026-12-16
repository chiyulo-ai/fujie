---
type: Readme
title: check
status: draft
---
# check

1 支檢查指令，任何 AI 與使用者都能跑。每項檢查是 `check.py` 裡 1 個具名函式，登記名＝函式名（`_` 換 `-`），全部登記在 `10_rulebook/enforcement.json`。

## 用法
- `python check.py`：全部跑。`--only a,b`：只跑幾項。`--list`：列全部項目與一句判定方式。
- `--strict`：WARN 也算 FAIL。`--json`：輸出 JSON。`--all-details`（`--all`）：細項全列（預設每項 30 行；只跑 1 項時全列；`stale-paths` 例外，最多 5 行加總數）。`--verbose`（`-v`）：OK、SKIP 的項與 WARN 的細項也印。
- `--precommit`：只跑提交前的子集（`config.json` 的 `precommit_checks`）。內容與大小讀暫存區（`git cat-file --batch` 取 `:<路徑>`），不讀工作樹；不給檔＝查暫存區有增改的檔（`git diff --staged --diff-filter=ACMRTUXB`）。沒追蹤的檔照舊讀磁碟；沒有 `.git` 時全讀磁碟。`card-schema` 把暫存區的卡寫到 `config.json` 的 `staged_tmp_dir` 下的暫存夾再跑 `card.py lint`，跑完刪掉。`root-allowlist` 只看暫存區要提交的頂層項，根目錄沒追蹤的檔不擋提交，全量跑照舊列。
- `--projects`：工程類檢查連 `30_workspace/30_projects` 一起掃（預設只掃 `20_shared/30_tools`、`20_shared/10_agents`）。
- `--commit-msg <檔>`：只查提交訊息（commit-msg 階段）。
- `--sync-registry [--apply]`：掃規章的〔guard: 名〕〔check: 名〕，把條號回填登記表的 `rules`；列出「標了但沒登記」與「登記了但沒有條文引用」。預設乾跑。
- `--save-baseline`：全量跑完把各項 WARN 細項數寫進 `warn-baseline.json`（`config.json` 的 `warn_baseline`）。全量跑（不給 `--only`、`--precommit`、檔）時自動多 1 項 `warn-ratchet`：有任一項 WARN 數比基準多列 WARN（只降不升，AB12）；沒有基準檔 SKIP。修好或確認後再 `--save-baseline`。
- `--secrets <檔或夾或->...`：送外部前（web 類子代理的提示、要貼出去的檔）用 gitleaks 掃（`gitleaks dir`／`gitleaks stdin`，`--redact`，設定 `.gitleaks.toml`），不自寫掃描（PR15）。只做這件；查到印 WARN 與 RuleID、File、Line，結束碼 1；沒裝 gitleaks 或路徑不在結束碼 1、印 STOP（沒掃，不要送）；gitleaks 執行錯結束碼 2。例：`python check.py --secrets <要送出的檔>`。
- 輸出：預設只印 WARN、FAIL 的項，每項 1 行 `[check] WARN｜FAIL <名>：<摘要>`；FAIL 的摘要結尾附 `；改法：<1 行>`（每項 1 句，定義在 check.py 的 `FIX_HINTS`；`--strict` 升成的 FAIL 也附，`--json` 的 summary 同），底下縮排列細項，WARN 只印這 1 行；最後 1 行總結 `[check] <OK｜WARN｜FAIL> 共 N 項：…`。`--verbose` 連 OK、SKIP 的項與 WARN 細項也印；`--only` 也印 WARN 細項。`--json` 不受影響。結束碼：0 沒有 FAIL｜1 有 FAIL，或參數錯、找不到根（未動檔）｜2 中途失敗。
- 執行紀錄（W1044 R1）：每次跑完檢查 append 1 行 JSON 到 `20_shared/20_work/usage/check_runs.jsonl`（`config.json` 的 `run_log`；已在 `.gitignore`），欄位 `ts`、`mode`（full｜partial｜precommit｜commit-msg）、`checks`（各項狀態）、`counts`、`files`（觸發檔，最多 50 個；全夾為 null）、`files_total`。`--list`、`--secrets`、`--sync-registry` 不記；寫不進只在 stderr 印 WARN，結束碼不變。停記：刪 `config.json` 的 `run_log`。

## 清單與設定
- 清單與門檻在 `config.json`。`*_setting` 欄指向設定 id（例：`common.layout.root_allowlist`、`common.git.max_file_mb`、`common.git.untracked_patterns`、`common.schedule.registered`），由 `cli/settings/settings.py` 的 `load_value` 讀；設定有值就用設定。單檔大小上限只讀設定。
- `allow-old-path.txt`：`stale-paths` 的例外（1 行 1 項，`/**` 表示整夾）。
- 檔案清單取 `git ls-files --cached --others --exclude-standard`（git 會收的檔），不走訪 1 百萬個專案檔；沒有 git 時改走訪全夾。
- 不讀內容：`40_identity`、`.env`、`*.secrets`、`.credentials.json`、`.claude.json`、`*.jsonl`。

## 檢查項
跑 `python check.py --list` 看全部與判定方式。分組：
- 資料：`root-allowlist`、`autoload-files`（guard）、`filename-chars`、`text-encoding`、`md-frontmatter`（status 值域依 type，照 formats fm-04）、`git-forbidden-files`（guard）、`stale-paths`、`md-body`、`path-sep`。
- `md-body`（fm-16）、`path-sep`（pl-16）只 WARN：`--strict` 也不升 FAIL（`strict_keep_warn`），不進 `warn-ratchet`（`warn_ratchet_skip`），不在 `--precommit`。只看相對 HEAD 有改動與未追蹤的 `.md`（給檔時看給的檔；沒有 git 看全部），範圍同 `md-frontmatter`；`path-sep` 不看卡與審查（`config.json` 的 `path_sep`）。例：`python check.py --only md-body,path-sep`。
- 規章：`rule-format`、`rule-xref`、`settings-ref`、`settings-planned-used`（status planned 但 where.at 的程式已寫到該 id，列 WARN）、`origins`、`verified-stale`（只列）、`enforcement-registry`（摘要「登記 N 筆」；登記列加 `marker_exempt` 寫理由的，沒有條文引用不列 WARN，`--sync-registry` 也不改它的 `rules`）、`registry-consistency`（`10_rulebook/denylist.json` 各項 `rules` 要是條號，且與 `10_rulebook/enforcement.json` 同名登記一致；enforcement.json 是唯一來源，不一致 FAIL；denylist.json 不存在 SKIP）、`no-model-names`、`banned-words`（只報 WARN，一次列完全部命中）。
- 沒有 Claude Code 層（config.json `agent_layer_dir` 的夾不存在，例如移除了該層）：`launch-settings`、`denylist` 報 SKIP；`enforcement-registry` 略過登記在該層的路徑，摘要附略過數；`no-model-names` 讀不到型號清單報 OK（清單在該層）；`settings-ref` 中 settings.py 的 WARN 全是「廠商層未裝，略過」時報 OK，摘要附筆數。有該層時照常檢查。
- 角色與卡：`role-file`、`role-registry`、`card-schema`（呼叫 `cli/card/card.py lint`；卡的路徑每批不超過 `LINT_ARGV_MAX` 字，分批呼叫，避開 Windows 命令列上限）、`report-format`（首行不合 FAIL；首行 done 時證據行、`cards/reviews/` 的「過」行沒有反引號內容、路徑、檔名、指令或 commit hash 列 WARN，附「改成」1 行；沒有證據行的舊格式看整段 Result；Result 非空行超過設定 `common.reply.report_max_lines`（讀不到用 config.json `report_evidence.max_lines` 6）列 WARN「長的寫檔，Result 只寫路徑」）、`must-list`（kind lead 的卡：Log 中 `YYYY-MM-DD HH:mm 使用者 HH:mm` 的行，日期不早於設定 `common.must.start_date`（讀不到用 config.json `must_list.start_date`）的，要含 `M<n>` 或 `〔無交辦〕`；`## Must` 段 1 行 1 項 `- M<n>｜HH:mm｜要什麼｜done_when｜target｜狀態｜證據`，格式、狀態、M 號重複不合 FAIL；done 的項證據要命中 `report_evidence.patterns` 或是存在的路徑；有 target（數字＋單位）的 done 項，證據裡同單位的數字要 ≥ target × 設定 `common.must.target_ratio`（讀不到或不在 0–1 用 0.9），`a/b 單位` 只算 a；`<!-- -->` 註解不算；不在提交前子集）、`test-deletions`（status review 的卡：歸屬同 `scope-write` 的提交，在 `tests/` 下刪掉斷言行、測試函式行或整個測試檔列 WARN，由 reviewer 判是否改測試配合結果；斷言樣式在 config.json `test_deletions.assert_line`）、`scope-write`（status review 的卡：提交訊息含卡號或改到該卡檔、扣掉 lead 與 project 卡後只對到這 1 張的提交，取到最近 1 次把卡改成 review 的提交為止，改到的檔不在 Scope「可寫」行的反引號路徑內列 WARN；`<本卡號>` 等佔位符代成卡號；`cards/` 下不判；沒有「可寫」行不判；不在提交前子集；設定在 config.json `scope_write`）、`card-moves`（wf-02 閘門擋不到的卡狀態轉換，列 WARN：(a) Log「收件（X）」的 X 等於卡 owner，或 Log 有「退回 <卡號>」的 lead 卡 owner 等於卡 owner；(b) 卡 Log「派工（<lead 卡號> …）」與 Log 有「收 <卡號>」的 lead 卡號不交集；(c) `git log -G^status:` 的 status 差異，轉換表載自 `cli/card/card.py` 的 `SET_MOVES`、`FLOW_MOVES`、`FREE_KINDS`；1 次提交可含多步 set，故只報表內走不到的：→done 次數多於 Log 的收件行數，或離開 done 而 Log 沒有對應的強制轉換；(a)(b) 只看設定 `card_moves.since` 之後的 Log 行，(c) 只看之後的提交，比對整份 Log；退回的呼叫者 Log 沒記，以 lead 卡現在的 owner 代；不在提交前子集；設定在 config.json `card_moves`）、`evidence`（反引號路徑帶 `:12`、`:3-8` 行號後綴的，去掉後綴再判存在）、`handoff`、`decisions-append`（暫存區對 HEAD，卡的 Decisions 舊行不見了列 WARN；`card.py trim` 同次搬進 `cards/history/_<卡檔名>` 的不算；不在提交前子集）、`reply-shape`（只統計）、`scratch-stale`（`scratch/<卡號>/` 的卡 done 或 closed 超過設定 `common.card.scratch_stale_days` 天，或找不到卡，列 WARN；日期夾只列不判；不刪，清由 lead 用 safe-delete）、`recheck-due`（未結案的卡裡「YYYY-MM-DD 回查」到今天或更早列 WARN；Decisions、Log 不掃；PR9）、`review-required`（wf-11：status review 或 done 的 task 卡，歸屬同 `scope-write` 的提交改到設定 `common.review.required_paths` 的 `paths`（扣 `except`），而審查結果檔不在或是空的：done 列 FAIL、review 列 WARN；判定借 `cli/card/card.py` 的 `review_problem`；讀不到設定列 SKIP；不在提交前子集）。
- 提交紀錄：`readme-drift`（最近 20 個提交、`--precommit` 時看暫存區；同一提交改了 `cli/<工具>/` 的 `.py`、`.mjs`、`.js`、`.ps1`（`tests/` 除外），同夾 `README.md` 沒改，列 WARN；之後的提交改過該 README 就不列；夾內沒有 README 不判；`config.json` 的 `readme_drift.ignore_commits`（`{短 hash: 理由}`，理由空白或 hash 不滿 7 字不算）列的提交不判；BE5）。
- 啟動與機器：`launch-settings`、`schedule`（Windows 上 `AI-` 開頭的排程對設定；筆電最多 1 個）、`machine-rules`。
- 工程（regex 掃檔，列 WARN）：`ar-dep-direction`、`co-header`、`co-no-abs-path`、`co-bat-ascii`、`te-no-real-path`、`fe-no-external`、`fe-no-innerhtml`（html、js、mjs 的 innerHTML、outerHTML 賦值、insertAdjacentHTML、document.write；`innerHTML = ''` 清空不算；tests 不掃）、`be-loopback-only`（只看 bind、listen、serve、run、*Server 類呼叫與 host=、--host）、`dl-pinned-deps`、`dl-commit-msg`。例外清單：`co-no-abs-path` 讀 config.json `co_abs_path_allow`，`te-no-real-path` 讀 `te_real_path_allow`（整檔略過，理由寫在同名 `_note`）。
- 呼叫別的工具（檔不存在報 SKIP）：`denylist`（denylist.py check）、`bundles`（bundle.py <6 種組合> --check）、`bundle-triggers`（config.json `bundle_triggers.groups` 的組合（預設 lead、sub-lead）：每份規章不是開場就給（core、partial、brief、type_core），就是 on_demand 寫到該檔或該卷資料夾，否則列 WARN；不呼叫 bundle.py）、`source-card`（library.py check）、`library-index`（library.py index 乾跑，會更新就 FAIL）、`settings-ref` 也跑 settings.py check。

## 提交前
安裝路徑只有 1 條：pre-commit 框架，照根目錄 `.pre-commit-config.yaml`：gitleaks 掃暫存區（`.gitleaks.toml`）、`check.py --precommit --strict`、`check.py --commit-msg`。
- 安裝（根目錄，1 次）：`pre-commit install --hook-type pre-commit --hook-type commit-msg`。驗：`.git/hooks/pre-commit`、`.git/hooks/commit-msg` 存在；提交時印 3 行 `Passed`。
- 手動全查：`pre-commit run --all-files`。
- 替代（多 session 同時提交時才用）：`git config core.hooksPath 20_shared/30_tools/cli/check/git-hooks`，git 直接跑 `git-hooks/pre-commit`、`commit-msg` 兩支腳本，內容同上。理由：框架提交前把未暫存的改動收成 patch 並 `git checkout -- .`，別的 session 這段時間讀到 HEAD 內容。腳本版只印 gitleaks 的 3 行 `INF` 與 check 的 WARN、FAIL 行；gitleaks 擋下時不再跑 check。退回框架：`git config --unset core.hooksPath`（設著時框架拒裝）。
- 測試：`tests/test_git_hooks.py` 兩條都在暫存 repo 實跑。
- 沒擋的：純 `git commit`（不帶路徑）跑 hook 時不鎖 `index.lock`，別的 session 這時 `git add` 的檔會一起進這筆提交。

## 測試
`python -m pytest 20_shared/30_tools/cli/check -q -p no:cacheprovider`
