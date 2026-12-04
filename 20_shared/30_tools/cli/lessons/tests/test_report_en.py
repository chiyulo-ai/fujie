# Purpose: lessons/report.py NO_ACTION accepts Chinese and English dispositions (card L####).
# Usage: python -m pytest 20_shared/30_tools/cli/lessons -q -p no:cacheprovider
# Exit: pytest exit codes
import importlib.util
import pathlib

import pytest

TOOL = pathlib.Path(__file__).resolve().parents[1] / 'report.py'
spec = importlib.util.spec_from_file_location('lessons_report_en', TOOL)
R = importlib.util.module_from_spec(spec)
spec.loader.exec_module(R)


@pytest.mark.parametrize('fix,no_action', [
    ('已處理：co-08', True), ('handled: co-08', True), ('不處理', True), ('wontfix', True),
    ('程式：擋下時印建議', False), ('code: print a hint', False),
])
def test_no_action_zh_en(fix, no_action):
    assert fix.startswith(R.NO_ACTION) is no_action
