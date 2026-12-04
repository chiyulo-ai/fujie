"""卡 L####：啟動器首句範本 zh/en 與舊版都能被 records 認出；多字不算。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import first_prompts as FP  # noqa: E402
import records as R  # noqa: E402

CARD = "20_shared\\20_work\\cards\\L0001_x.md"
OUT = "20_shared\\20_work\\cards\\reviews\\L0001.md"


def fill(t):
    return t.format(card=CARD, out=OUT)


def is_launch(t):
    return any(r.fullmatch(t) for r in R.LAUNCH_RES)


def test_zh_current_all():
    for t in FP.ZH.values():
        assert is_launch(fill(t)), t


def test_en_all():
    for t in FP.EN.values():
        assert is_launch(fill(t)), t


def test_legacy_zh():
    for t in FP.LEGACY_ZH:
        assert is_launch(fill(t)), t


def test_extra_words_kept():
    assert not is_launch(fill(FP.ZH["start"]) + " 另外改 X")
    assert not is_launch("請 " + fill(FP.EN["start"]))


def test_same_keys():
    assert FP.ZH.keys() == FP.EN.keys()
