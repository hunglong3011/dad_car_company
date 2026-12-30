"""Bước 5. Tính km và lập báo giá tháng.

AI chỉ cho biết mỗi ngày xe chạy tuyến nào. Km và tiền tính hết ở đây, tra từ bảng km và đơn giá của ba.
Số lẻ như 13,05 km được giữ nguyên đến cuối, chỉ làm tròn lúc hiện ra, nên cộng cả tháng vẫn khớp từng đồng.
Ô tiền trong Excel vẫn là công thức như file làm tay, để ba bấm vào là thấy phép tính.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .excel import GREY, Book, Formula, Sheet
from .tables import Prices
from .text import km_text
from .tour import MAIN_PARTNER, Day, Stop, Tour

MUI_NE = "MN"  # tuyến duy nhất có phí cao tốc
FUEL_SEATS = 16  # loại xe được hỗ trợ nhiên liệu

# Chín cột đầu giống lịch công ty gửi, bảng xuất hóa đơn ở bước 6 cũng dùng
SCHEDULE_HEAD = ["STT", "Ngày", "Miền", "Tên đoàn", "Số khách", "Hành trình", "Trans", "Khách sạn", "XE"]
SCHEDULE_WIDTHS = [6, 13, 11, 33, 9, 58, 41, 30, 9]
HEAD = [*SCHEDULE_HEAD, "KM", "ĐƠN GIÁ", "CAO TỐC", "TOTAL"]
WIDTHS = [*SCHEDULE_WIDTHS, 9, 11, 11, 14]
OTHERS_HEAD = ["Công ty", "Mã tour", "Tên đoàn", "Số khách", "Ngày", "Hành trình", "XE", "KM", "ĐƠN GIÁ", "TOTAL"]
OTHERS_WIDTHS = [23, 12, 24, 9, 13, 50, 7, 9, 11, 14]

HEAD_COLOR, FIRST_COLOR, FUEL_COLOR = "F9CB9C", "D9EAD3", "0000FF"
MONEY = "#,##0"
RED_MONEY = "[Red]#,##0"  # dạng số này của Excel tự tô đỏ đúng một ô


@dataclass
class Line:
    """Một dòng của báo giá."""

    day: Day | None  # None là dòng hỗ trợ nhiên liệu
    text: str
    km: float
    price: int  # đồng/km
    water: int = 0
    toll: int = 0

    @property
    def total(self) -> float:
        return self.km * self.price + self.water + self.toll


@dataclass
class Quote:
    """Báo giá của một đoàn."""

    tour: Tour
    lines: list[Line]

    @property
    def km(self) -> float:
        """Km xe chạy, chưa cộng km hỗ trợ nhiên liệu."""
        return sum(line.km for line in self.lines if line.day)

    @property
    def fuel_km(self) -> float:
        return sum(line.km for line in self.lines if not line.day)

    @property
    def price(self) -> int:
        return self.lines[0].price

    @property
    def water(self) -> int:
        return sum(line.water for line in self.lines)

    @property
    def toll(self) -> int:
        return sum(line.toll for line in self.lines)

    @property
    def total(self) -> float:
        return sum(line.total for line in self.lines)


# Tính tiền


def quote(tour: Tour, prices: Prices) -> Quote:
    """Mỗi ngày một dòng. Đoàn hủy vẫn đủ dòng như lịch, nhưng 0 km và không có tiền."""
    table = prices.main if tour.company == MAIN_PARTNER else prices.others
    price = table.get(tour.seats, 0)
    if tour.cancelled:
        return Quote(tour, [Line(day, day.route, 0, price) for day in tour.days])
    if not price:  # công thức trong file làm tay gặp loại xe lạ thì lấy đơn giá 0, mất tiền mà không báo
        raise Stop(f"{tour.label}: bảng đơn giá không có xe {tour.seats} chỗ, cần xem lại loại xe.")
    result = Quote(tour, [])
    for day in tour.days:
        km = sum(prices.km[code] for code in day.codes)  # một ngày có hai việc thì cộng km lại
        result.lines.append(Line(day, day.route, km, price))
    if tour.company == MAIN_PARTNER:
        _add_extras(result, prices)
    return result


def _add_extras(result: Quote, prices: Prices) -> None:
    """Ba khoản chỉ tính cho công ty lớn nhất: cao tốc, nước suối và hỗ trợ nhiên liệu."""
    tour = result.tour
    for line in result.lines:
        line.toll = sum(prices.toll[tour.seats] for code in line.day.codes if code == MUI_NE)
    # Tiền nước cả đoàn ghi ở ngày cuối. Ngày khách tự đi thì không có xe nên không có nước
    car_days = sum(1 for day in tour.days if day.codes)
    result.lines[-1].water = prices.water * tour.pax * car_days
    if tour.seats == FUEL_SEATS:
        km = prices.fuel * result.km
        text = f"Công ty hỗ trợ nhiên liệu {prices.fuel:.0%} x {km_text(result.km)}km = {km_text(km)}km"
        result.lines.append(Line(None, text, km, result.price))


# Ghi file Excel


def write_quotes(quotes: list[Quote], path: Path) -> Path:
    """Công ty lớn nhất một sheet theo mẫu cũ, các công ty khác chung một sheet."""
    book = Book(path, "Báo giá tháng")
    main = [q for q in quotes if q.tour.company == MAIN_PARTNER]
    others = [q for q in quotes if q.tour.company != MAIN_PARTNER]
    if main:
        _write_main(book, main)
    if others:
        _write_others(book, others)
    return book.save()


def _write_main(book: Book, quotes: list[Quote]) -> None:
    sheet = book.sheet(MAIN_PARTNER, HEAD, WIDTHS, HEAD_COLOR)
    prices = {q.tour.seats: q.price for q in quotes}
    for q in quotes:
        for line in q.lines:
            row = sheet.next_row
            cells = schedule_cells(q.tour, line, line.text, f"{q.tour.seats}s")
            price = Formula(_price_formula(row, prices), line.price)
            extra = line.water + line.toll
            total = Formula(f"=J{row}*K{row}+L{row}", line.total)
            sheet.write(
                [*cells, line.km or "", price, extra or "", total],  # số 0 thì để trống như file làm tay
                fill=row_fill(q.tour, line, FIRST_COLOR),
                color="" if line.day else FUEL_COLOR,
                formats={10: MONEY, 11: RED_MONEY if line.toll else MONEY, 12: MONEY},
            )
    month = Formula(f"=SUM(M2:M{sheet.next_row - 1})", sum(q.total for q in quotes))
    sheet.write([""] * 11 + ["TỔNG", month], bold=True, formats={12: MONEY})


def _price_formula(row: int, prices: dict[int, int]) -> str:
    """Công thức chọn đơn giá theo loại xe ở cột I, như file làm tay: xe 7 thì 8400, xe 16 thì 10300."""
    cases = [f'LEFT(I{row}, {len(str(seats))})="{seats}", {price}' for seats, price in sorted(prices.items())]
    return f"=_xlfn.IFS({', '.join(cases)}, TRUE, 0)"


def _write_others(book: Book, quotes: list[Quote]) -> None:
    """Mỗi công ty một nhóm dòng, cuối nhóm có TỔNG để báo riêng cho công ty đó."""
    sheet = book.sheet("CÔNG TY KHÁC", OTHERS_HEAD, OTHERS_WIDTHS, HEAD_COLOR)
    for company in dict.fromkeys(q.tour.company for q in quotes):  # mỗi tên một lần, theo thứ tự gặp
        own = [q for q in quotes if q.tour.company == company]
        first = sheet.next_row
        for q in own:
            for line in q.lines:
                _write_other_line(sheet, q.tour, line)
        total = Formula(f"=SUM(J{first}:J{sheet.next_row - 1})", sum(q.total for q in own))
        sheet.write([company] + [""] * 7 + ["TỔNG", total], bold=True, formats={9: MONEY})
        sheet.skip()


def _write_other_line(sheet: Sheet, tour: Tour, line: Line) -> None:
    row = sheet.next_row
    cells = [tour.company, tour.number, tour.name, tour.pax, line.day.date, line.text, f"{tour.seats}s"]
    total = Formula(f"=H{row}*I{row}", line.total)
    fill = row_fill(tour, line, FIRST_COLOR)
    sheet.write([*cells, line.km or "", line.price, total], fill=fill, formats={8: MONEY, 9: MONEY})


# Dùng chung với bảng xuất hóa đơn ở bước 6


def schedule_cells(tour: Tour, line: Line, route: str, car: str) -> list:
    """Chín cột đầu của một dòng. Dòng hỗ trợ nhiên liệu không phải một ngày nên chỉ có chữ và loại xe."""
    if line.day is None:
        return ["", "", "", "", "", route, "", "", car]
    number = int(tour.number) if tour.number.isdigit() else tour.number  # đoàn phát sinh mang số "1+", phải để chữ
    first = number if line.day is tour.days[0] else ""  # lịch của công ty chỉ ghi số thứ tự ở ngày đầu
    return [first, line.day.date, "Miền Nam", tour.name, tour.pax, route, line.day.flight, line.day.hotel, car]


def row_fill(tour: Tour, line: Line, first_color: str) -> str:
    """Đoàn hủy màu xám. Dòng đầu của đoàn có màu để dễ thấy chỗ bắt đầu đoàn mới."""
    if tour.cancelled:
        return GREY
    return first_color if line.day is tour.days[0] else ""
