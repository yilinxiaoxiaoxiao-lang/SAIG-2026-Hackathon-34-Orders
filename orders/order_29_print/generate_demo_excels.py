"""Rebuild both demo sheets with the same headers as the order parser."""
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from table_io import STANDARD_HEADERS, parse_table_file

SHEETS = {
    "A_SAIG峰会开幕式物料清单": [
        ("主视觉 A3 活动海报", 297, 420, "200g 哑粉纸", "四色印刷"),
        ("主入口签到展板", 600, 900, "5mm 雪弗板", "UV 直喷"),
        ("嘉宾手举打卡牌", 360, 240, "5mm KT板", "覆哑膜"),
        ("VIP 参会名片", 90, 54, "350g 细纹纸", "圆角裁切"),
        ("桌面指引立卡", 100, 150, "300g 白卡纸", "配桌面底座"),
    ],
    "B_蜂鸟咖啡文创快闪物料清单": [
        ("快闪主题海报", 297, 420, "200g 哑粉纸", "单面四色"),
        ("特调饮品菜单卡", 148, 210, "300g 白卡纸", "双面覆膜"),
        ("限量联名明信片", 148, 100, "300g 棉纸", "背面可书写"),
        ("品牌邀请函", 180, 120, "250g 珠光纸", "局部烫金"),
        ("集章打卡折页", 297, 140, "180g 双胶纸", "三折压痕"),
    ],
}


def build():
    folder = Path(__file__).parent / "demo_excels"
    folder.mkdir(exist_ok=True)
    for title, items in SHEETS.items():
        book = Workbook()
        sheet = book.active
        sheet.title = title[2:]
        sheet.sheet_view.showGridLines = False
        sheet.freeze_panes = "C2"
        sheet.auto_filter.ref = "A1:I6"
        sheet.append([*STANDARD_HEADERS[:5], "DPI", *STANDARD_HEADERS[5:]])
        for i, (name, w, h, material, note) in enumerate(items, 1):
            sheet.append([f"{title[0]}-{i:02}", name, w, h, 3, 300, material, note, ""])
        accent, tint = ("10556B", "EAF6FA") if title[0] == "A" else ("79452B", "FFF3E7")
        sheet.sheet_properties.tabColor = accent
        for i, width in enumerate([16, 29, 13, 13, 14, 11, 21, 21, 26], 1):
            sheet.column_dimensions[get_column_letter(i)].width = width
        for i, row in enumerate(sheet.rows, 1):
            sheet.row_dimensions[i].height = 32 if i == 1 else 27
            for cell in row:
                cell.fill = PatternFill("solid", fgColor=accent if i == 1 else tint if i % 2 == 0 else "FFFFFF")
                cell.font = Font(name="微软雅黑", size=11, bold=i == 1, color="FFFFFF" if i == 1 else "194579")
                cell.alignment = Alignment(horizontal="center", vertical="center")
        path = folder / f"演示物料表_{title}.xlsx"
        book.save(path)
        rows = parse_table_file(path.name, path.read_bytes())
        assert len(rows) == 5 and all(r["target_dpi"] == 300 for r in rows)
        print(path.name, len(rows))


if __name__ == "__main__":
    build()
