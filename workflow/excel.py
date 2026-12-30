"""Ghi file Excel giống các file ba đang dùng.

Dùng XlsxWriter vì nó ghi được cả công thức lẫn kết quả: ba bấm vào ô vẫn thấy phép tính,
mà mở bằng điện thoại vẫn thấy số.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

import xlsxwriter

GREY = "D9D9D9"


@dataclass(frozen=True)
class Formula:
    text: str  # "=J2*K2+L2"
    result: float  # số mà code đã tính cho ô này


class Book:
    def __init__(self, path: Path, title: str):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self.file = xlsxwriter.Workbook(path)
        # Ngày tạo cố định để chạy lại với cùng dữ liệu thì ra đúng cùng một file
        self.file.set_properties({"title": title, "comments": "Dữ liệu giả", "created": datetime(2030, 3, 1)})
        self.looks = {}

    def sheet(self, title: str, head: list[str], widths: list[int], fill: str = "9FC5E8") -> Sheet:
        sheet = Sheet(self, title[:31].replace("/", "-"))
        for column, width in enumerate(widths):
            sheet.page.set_column(column, column, width)
        sheet.write(head, fill=fill, bold=True)
        sheet.page.freeze_panes(1, 0)
        sheet.page.set_landscape()
        sheet.page.fit_to_pages(1, 0)  # in ra giấy thì vừa bề ngang
        return sheet

    def look(self, **look) -> xlsxwriter.format.Format:
        """Kiểu ô (màu, đậm, dạng số). Mỗi kiểu chỉ tạo một lần rồi dùng lại."""
        key = tuple(sorted(look.items()))
        if key not in self.looks:
            self.looks[key] = self.file.add_format(
                {"border": 1, "border_color": "#BFBFBF", "valign": "vcenter", **look}
            )
        return self.looks[key]

    def save(self) -> Path:
        self.file.close()
        return self.path


class Sheet:
    """Một sheet được ghi từ trên xuống. next_row là số dòng Excel sắp ghi, dùng để viết công thức."""

    def __init__(self, book: Book, title: str):
        self.book, self.page, self.next_row = book, book.file.add_worksheet(title), 1

    def write(self, values: list, *, fill="", bold=False, color="", formats: dict[int, str] | None = None) -> None:
        """Ghi một dòng. formats là dạng số theo cột, cột đầu là 0, ví dụ {9: "#,##0"}."""
        for column, value in enumerate(values):
            self._cell(self.next_row - 1, column, value, fill, bold, color, (formats or {}).get(column, ""))
        self.next_row += 1

    def skip(self, rows: int = 1) -> None:
        self.next_row += rows

    def merge(self, first_row: int, last_row: int, first_column: int, last_column: int, text: str) -> None:
        """Gộp ô, dùng cho ô tiền nhiều dòng của mỗi đoàn trong file xuất hóa đơn."""
        look = self.book.look(text_wrap=True)
        self.page.merge_range(first_row - 1, first_column, last_row - 1, last_column, text, look)

    def _cell(self, row: int, column: int, value, fill: str, bold: bool, color: str, number: str) -> None:
        look = {"bold": bold}
        if fill:
            look["bg_color"] = f"#{fill}"
        if color:
            look["font_color"] = f"#{color}"
        if isinstance(value, date):
            look["num_format"] = "dd/mm/yyyy"
            self.page.write_datetime(row, column, value, self.book.look(**look))
            return
        if number:
            look["num_format"] = number
        if isinstance(value, str) and "\n" in value:
            look["text_wrap"] = True
        if value is None or value == "":
            self.page.write_blank(row, column, None, self.book.look(**look))
        elif isinstance(value, Formula):
            self.page.write_formula(row, column, value.text, self.book.look(**look), value.result)
        elif isinstance(value, str):
            self.page.write_string(row, column, value, self.book.look(**look))
        else:
            self.page.write_number(row, column, value, self.book.look(**look))
