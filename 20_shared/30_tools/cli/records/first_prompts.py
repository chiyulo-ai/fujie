"""用途：啟動器首句範本（zh、en）的唯一定義處；launch.py 送出、records.py 比對都讀這裡（卡 L####）。
用法：import 或 importlib 載入；ZH、EN 各為 {鍵: 範本}，範本內 {card}、{out} 由呼叫端填入。
結束碼：無（模組，不單獨執行）。
"""
import re

LEAD_NEW = ("python 20_shared/30_tools/cli/card/card.py new --kind lead --title <{t}> --name lead --apply")

ZH = {
    "start": "照開場包裡卡 {card} 的 State 的 Next 做；要最新內容再讀卡。",
    "resume": "由看門或啟動器重開（閒置過久或行程中斷）。先讀卡 {card}，照 State 的 Next 接著做。",
    "review": "審這張卡：{card}。只看 Done when、Scope 與實物；不讀 Log 與 worker 的過程；把結果寫到審查結果檔 {out}。",
    "no_lead": "找不到 lead 卡。先建卡：" + LEAD_NEW.format(t="一句") + "，再照卡的 State 做。",
    "no_card": "沒有指定卡。等指示。",
}
EN = {
    "start": "Per card {card} in the opening bundle, do the State's Next; re-read the card for the latest.",
    "resume": ("Restarted by watchdog or launcher (idle too long or process interrupted). "
               "Read card {card} first, then continue with the State's Next."),
    "review": ("Review this card: {card}. Look only at Done when, Scope and the artifacts; do not read Log "
               "or the worker's process; write the result to the review result file {out}."),
    "no_lead": "No lead card found. Create one first: " + LEAD_NEW.format(t="one line") + ", then follow the card's State.",
    "no_card": "No card given. Wait for instructions.",
}
# Older launcher wording still present in saved records.
LEGACY_ZH = (
    "先讀卡 {card}，照 State 的 Next 做。",
    "行程中斷過，由看門或啟動器重開。先讀卡 {card}，照 State 的 Next 接著做。",
)
CARD_PAT = r"\S+?\.md"


def to_regex(template: str) -> re.Pattern:
    """Whole-text pattern: {card}/{out} match a .md path, everything else literal; '/' also matches '\\'
    (F149 L####: templates now print '/', prompts recorded earlier used '\\')."""
    parts = re.split(r"(\{card\}|\{out\})", template)
    return re.compile("".join(CARD_PAT if p in ("{card}", "{out}") else re.escape(p).replace("/", r"[/\\]")
                              for p in parts))


def all_regexes() -> tuple:
    return tuple(to_regex(t) for t in (*ZH.values(), *EN.values(), *LEGACY_ZH))
