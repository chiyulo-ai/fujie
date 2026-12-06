"""Purpose: build a monthly budget workbook with formulas, conditional formatting and a bar chart via openpyxl.
Usage: python 20_shared/30_tools/skills/xlsx/examples/budget_example.py <out.xlsx>   then run office-com xlsx-recalc --apply per skill xlsx.
Exit codes: 0 ok; 2 failed.
"""
import argparse
import os
import sys

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

FONT = "Microsoft JhengHei"
MONEY = "#,##0"
# category, nature, content, budget, actual  (illustrative numbers; housing/bills split is assumed, sum 9,700)
ROWS = [
    ("居住", "固定", "房租、管理費", 7500, 7500),
    ("帳單與保險", "固定", "電信、水電、保險、訂閱", 2200, 2350),
    ("餐飲", "變動", "三餐、飲料、外送", 9000, 10200),
    ("交通", "變動", "大眾運輸、油錢", 1800, 1650),
    ("購物娛樂", "變動", "衣物、日用品、休閒", 3000, 2400),
    ("醫療與其他", "變動", "看診、雜支", 1500, 1500),
]


def build(path):
    wb = Workbook()
    ws = wb.active
    ws.title = "月預算"
    thin = Side(style="thin", color="BFBFBF")
    box = Border(left=thin, right=thin, top=thin, bottom=thin)
    head_fill = PatternFill("solid", fgColor="1D4ED8")
    input_fill = PatternFill("solid", fgColor="FFF7D6")

    ws["A1"] = "月預算與月底檢查（示意數字）"
    ws["A1"].font = Font(name=FONT, size=14, bold=True)

    ws["A3"], ws["B3"] = "當月實領", 30000
    ws["A4"], ws["B4"] = "先存（儲蓄）", 5000
    ws["A5"], ws["B5"] = "儲蓄比例", "=B4/B3"
    ws["A6"], ws["B6"] = "固定支出小計", "=SUMIF(B10:B15,\"固定\",D10:D15)"
    ws["A7"], ws["B7"] = "變動支出額度", "=B3-B4-B6"
    ws["C7"], ws["D7"] = "每天可花（30 天）", "=ROUND(B7/30,0)"
    ws["C3"] = "黃底格可改，其餘為公式"
    for c in ("B3", "B4"):
        ws[c].fill = input_fill

    header = ["類別", "性質", "內容", "預算", "實際", "差額（實際−預算）", "狀態"]
    for i, h in enumerate(header, 1):
        cell = ws.cell(row=9, column=i, value=h)
        cell.font = Font(name=FONT, bold=True, color="FFFFFF")
        cell.fill = head_fill
        cell.alignment = Alignment(horizontal="center")
    for r, (cat, nat, content, bud, act) in enumerate(ROWS, 10):
        ws.cell(row=r, column=1, value=cat)
        ws.cell(row=r, column=2, value=nat)
        ws.cell(row=r, column=3, value=content)
        ws.cell(row=r, column=4, value=bud).fill = input_fill
        ws.cell(row=r, column=5, value=act).fill = input_fill
        ws.cell(row=r, column=6, value=f"=E{r}-D{r}")
        ws.cell(row=r, column=7, value=f'=IF(F{r}>0,"超支",IF(F{r}<0,"有剩","剛好"))')
    ws["A16"] = "支出合計"
    ws["D16"], ws["E16"], ws["F16"] = "=SUM(D10:D15)", "=SUM(E10:E15)", "=E16-D16"
    ws["A17"] = "儲蓄"
    ws["D17"], ws["E17"] = "=B4", "=B4"
    ws["A18"] = "總計"
    ws["D18"], ws["E18"] = "=D16+D17", "=E16+E17"
    ws["A19"] = "驗算：預算總計＝實領"
    ws["D19"] = '=IF(D18=B3,"相符","不符")'
    ws["A20"] = "驗算：變動預算＝變動額度"
    ws["D20"] = '=IF(SUMIF(B10:B15,"變動",D10:D15)=B7,"相符","不符")'
    ws["A21"] = "月底：實際總計與實領比"
    ws["E21"] = '=IF(E18>B3,"超出實領 "&TEXT(E18-B3,"#,##0")&" 元","未超出")'

    for row in ws.iter_rows(min_row=3, max_row=21, max_col=7):
        for cell in row:
            if cell.font.name != FONT:
                cell.font = Font(name=FONT, bold=cell.font.bold or cell.row in (16, 18), color=cell.font.color)
            if cell.row >= 9 and cell.row <= 18:
                cell.border = box
            if cell.column in (2, 4, 5, 6) and cell.row != 9:
                cell.number_format = MONEY
    ws["B5"].number_format = "0.0%"
    ws["D7"].number_format = MONEY

    red = PatternFill("solid", fgColor="FCA5A5")
    green = PatternFill("solid", fgColor="BBF7D0")
    ws.conditional_formatting.add("F10:F15", CellIsRule(operator="greaterThan", formula=["0"], fill=red))
    ws.conditional_formatting.add("F10:F15", CellIsRule(operator="lessThan", formula=["0"], fill=green))
    ws.conditional_formatting.add("G10:G15", FormulaRule(formula=['G10="超支"'], fill=red, font=Font(bold=True, color="991B1B")))
    ws.conditional_formatting.add("D19:D20", FormulaRule(formula=['D19="不符"'], fill=red))
    ws.conditional_formatting.add("E21", FormulaRule(formula=["$E$18>$B$3"], fill=red, font=Font(bold=True, color="991B1B")))

    chart = BarChart()
    chart.type = "col"
    chart.title = "各類預算與實際"
    chart.y_axis.numFmt = MONEY
    # openpyxl leaves overlay unset; Excel then draws title/legend on top of the plot area
    chart.title.overlay = False
    chart.legend.position = "b"
    chart.legend.overlay = False
    # openpyxl 3.1 writes <c:delete val="1"/> for axes by default; Excel then hides labels and ticks
    chart.x_axis.delete = False
    chart.y_axis.delete = False
    chart.add_data(Reference(ws, min_col=4, max_col=5, min_row=9, max_row=15), titles_from_data=True)
    chart.set_categories(Reference(ws, min_col=1, min_row=10, max_row=15))
    chart.height, chart.width = 8, 16
    ws.add_chart(chart, "A23")

    for col, w in zip("ABCDEFG", (26, 12, 28, 12, 22, 22, 10)):
        ws.column_dimensions[col].width = w
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 1
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    wb.save(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    out = os.path.abspath(ap.parse_args().out)
    print(f"[budget_example] OK 輸出 {out}")
    try:
        build(out)
    except Exception as e:  # noqa: BLE001
        print(f"[budget_example] FAIL {e}")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
