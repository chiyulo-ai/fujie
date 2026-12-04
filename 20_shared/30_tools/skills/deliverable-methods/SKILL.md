---
type: Skill
title: Deliverable methods
name: deliverable-methods
description: 簡報、試算表、流程圖 3 種產出的驗證過做法、實測值、已知問題與缺口的總表；生圖、影音、側欄分組只研究、未施工。
when: 要把夾內資料做成簡報、試算表、流程圖，或評估生圖、影音、側欄分組能不能做時，先查本表選做法。
status: draft
source: 內部卡（方案表）、內部卡（實做與看圖測驗）、內部卡（研究）；彙整內部卡；修正內部卡
---
# 產出做法總表

## 何時用
- 要產出簡報、試算表、流程圖，先查本表的做法與已知問題；簡報、試算表的步驟以各自 skill 為準。
- 有人問生圖、影音、側欄分組能不能做：查「只研究、未施工」段，照結論回答，不重查。
## 何時不用
- 改既有 .docx：`docx\SKILL.md`。
- 要安裝套件、註冊服務、呼叫付費 API 的做法：本表不涵蓋，開卡由使用者決定（`general/authority`）。

## 共通
- 本機現成：openpyxl、python-pptx、pypdfium2（不用 PyMuPDF，AGPL-3.0）、pywin32、Excel、PowerPoint、Edge、node、ffmpeg 8.1.1。沒有 Mermaid、Graphviz、Marp（卡 L####，2026-11-30）。
- 品質驗法：產 PNG，交 `page-check\SKILL.md` 的測驗者；卡 L#### 用 3 題：內容對不對、看不看得懂、有沒有破版。每輪新開子代理，最多改 2 輪。
- 額度：5h 讀數取 `20_shared\20_work\usage\quota.json`（整帳號共用，單項點數是估算）。最貴的是自己 Read 整張 PNG（每張 2.7 萬–10.8 萬字）：裁圖或交子代理看。

## 簡報（#24）
- 何時用：10 頁內，標題、條列、表格為主。
- 做法：照 `pptx\SKILL.md`。JSON spec → `build_deck.py` → .pptx、PDF（PowerPoint COM）、每頁 PNG。
- 驗法：`python -m pytest -p no:cacheprovider 20_shared/30_tools/skills/pptx/tests -q`（4 passed）；`python 20_shared\30_tools\skills\pptx\build_deck.py 20_shared\30_tools\skills\pptx\examples\payslip.json <新夾> --pdf`：8 行 `[build_deck] OK`、結束碼 0。
- 實測：8 頁；看圖測驗 2 輪可用；5h 約 2 點。
- 已知問題：表格欄寬平分，長字折行（第 1 輪 1 字掉到下一行）；條列 5 條內，下半頁留白。
- 缺口：圖片、圖表、動畫、品牌版型；只有 3 種頁型。

## 試算表（#21）
- 何時用：.xlsx 含公式、條件格式、圖表。
- 做法：照 `xlsx\SKILL.md`（含「條件格式與圖表」段）。範例 `xlsx\examples\budget_example.py`。
- 驗法：`python 20_shared\30_tools\skills\xlsx\examples\budget_example.py <out.xlsx>`，再 `python 20_shared\30_tools\cli\office-com\office_com.py xlsx-recalc <out.xlsx> --apply --pdf <out.pdf>`：`total_errors` 0、`no_cached_value` 空。
- 實測：26 個公式、5 條條件格式、1 張直條圖；驗數 B6 9,700、B7 15,300、F12 1,200、D18 30,000；看圖測驗 3 輪可用；5h 約 2.5 點。
- 已知問題：圖表軸要 `delete = False`、標題與圖例 `overlay = False`，否則沒刻度、格線穿字；`y_axis.title` 疑造成疊字（主因未拆開驗）。
- 缺口：無已知缺口。

## 流程圖（#15）
- 何時用：1 張 10 個節點上下的步驟圖，可接受手排座標。
- 做法：
  1. 複製 `examples\budget_flow.py`，改 `NODES`（標籤、種類 start｜step｜decision｜end、中心座標）與連線表。只用 Python 標準庫。
  2. 產 SVG：`python <腳本> <out.svg>`。
  3. 截 PNG：`pwsh -NoProfile -File 20_shared\30_tools\cli\page-shot\Save-PageShot.ps1 -Page <out.svg 絕對路徑> -Out <png 絕對路徑> -Width <svg width> -Height <svg height>`。不帶寬高會截成 1280×900 視窗，圖不完整。
  4. PNG 交看圖測驗。
- 驗法：`python -c "import xml.etree.ElementTree as E,sys;E.parse(sys.argv[1])" <out.svg>` 結束碼 0；page-shot 結束碼 0。輸出夾不存在時腳本先建夾。
- 實測：11 個節點、2 個判斷；看圖測驗 2 輪可用；5h 約 1.5 點。
- 已知問題：座標手排，每張圖都要重排；第 1 輪驗算框漏「固定支出」，內容要對照原文。
- 缺口：沒有通用版面。
- 待研究、未施工：
  - Mermaid、Graphviz：自動排版，不必手排座標。本機沒裝；套件名、授權、大小未查證。
  - 現在用手排 SVG（`examples\budget_flow.py`），只用標準庫，不必安裝。
  - 何時值得研究：節點多到手排要重排 2 次以上、流程圖變成常態產出，或要從資料自動產圖。到時開 researcher 卡，裝不裝由使用者決定。

## 只研究、未施工
依據卡 L#### 的調查（查證日 2026-11-30）；要點已抄在下列各條，不必另讀。
- 生圖（#28）：圖表、示意圖用 SVG、HTML 加 page-shot 可做（同流程圖做法）。插畫：使用者手動用外部生圖服務生成後放進夾內。本機 FLUX.1-schnell＋ComfyUI 要安裝、註冊，VRAM 與本機 GPU 未查證。
- 影音（#33）：HTML/CSS 動畫加 ffmpeg 合成、Windows 內建 zh-TW 語音（Hanhan；Yating、Zhiwei 只在 OneCore）可做，未試跑。更自然的中文 TTS 要裝 sherpa-onnx（Apache-2.0，中文模型未查到）或 Piper（GPL-3.0，只有 zh_CN）。Playwright 錄影、OneCore 呼叫法未查證。
- 側欄分組（#26）：專案類別夾、儀表板資料表排序篩選、`card.py list --status --owner --kind` 可做。自訂區段要卡檔頭加欄並改 card.py、check、儀表板（改卡格式屬 au-06，要使用者同意）。
- 驗法（前提還在不在）：`Get-Command ffmpeg`；`Add-Type -AssemblyName System.Speech; (New-Object System.Speech.Synthesis.SpeechSynthesizer).GetInstalledVoices().VoiceInfo.Name`；`python 20_shared\30_tools\cli\card\card.py list --help`。

## 常見錯誤
- 先寫做法再查本機：先跑「共通」的工具清單，沒有的不裝，停在該項待使用者。
- 自己 Read 整張 PNG 判品質：交子代理，或只裁要看的區。
- 把「只研究」段當成已驗證：該段沒有實例，施工前另開卡。
