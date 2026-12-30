"""Bước 6. Lập bảng để xuất hóa đơn cho công ty lớn nhất.

Mỗi ngày một dòng như lịch xe, thêm số km sau hành trình. Bên phải mỗi đoàn là một ô ghi từng khoản tiền và xe.
Gõ tay ô này thì dễ cộng thiếu cao tốc hay ghi nhầm biển số. Ở đây tiền lấy thẳng từ báo giá của bước 5,
biển số lấy từ bảng tài xế, nên không ai phải gõ lại.
"""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

from .excel import Book, Sheet
from .step5_quote import FUEL_COLOR, SCHEDULE_HEAD, SCHEDULE_WIDTHS, Quote, row_fill, schedule_cells
from .tables import Driver
from .text import km_text, money
from .tour import MAIN_PARTNER

# File làm tay ghi ô tiền đè lên cột hướng dẫn của lịch và gộp ba cột J, K, L cho đủ chỗ
HEAD = [*SCHEDULE_HEAD, "Hướng dẫn", "", ""]
WIDTHS = [*SCHEDULE_WIDTHS, 18, 14, 14]
FIRST_COLOR = "FFF2CC"
LINE_HEIGHT = 15  # chiều cao một dòng chữ trong Excel


def invoice_text(quote: Quote, plan: dict[str, str], fleet: dict[str, Driver]) -> str:
    """Chữ trong ô tiền: từng khoản một dòng, rồi mỗi xe một dòng kèm ngày ghi sổ."""
    km = quote.km + quote.fuel_km
    lines = [
        f"Xe {quote.tour.seats}s: {km_text(km)}km x {money(quote.price)} = {money(km * quote.price)}",
        f"Suối = {money(quote.water)}",
    ]
    if quote.toll:
        lines.append(f"Cao tốc = {money(quote.toll)}")
    lines.append(f"Tổng cộng = {money(quote.total)}")
    booked = quote.tour.end + timedelta(days=1)  # ba ghi sổ sau ngày cuối của đoàn một ngày
    # Đoàn nghỉ xe giữa chừng có hai chuyến. Một người chạy cả hai thì dict.fromkeys chỉ giữ tên một lần
    for name in dict.fromkeys(plan.get(trip.id, "") for trip in quote.tour.trips):
        lines.append(f"XE {name} : {fleet[name].plate} {booked.day}/{booked.month}" if name else "XE CHƯA XẾP")
    return "\n".join(lines)


def write_invoices(quotes: list[Quote], plan: dict[str, str], fleet: dict[str, Driver], path: Path) -> Path:
    """plan là {mã chuyến: tên tài xế} từ bước 3, fleet là {tên tài xế: thông tin xe} từ bảng tài xế."""
    book = Book(path, "Bảng xuất hóa đơn")
    sheet = book.sheet(MAIN_PARTNER, HEAD, WIDTHS)
    for quote in quotes:
        if quote.tour.company != MAIN_PARTNER:
            continue
        first = sheet.next_row
        _write_rows(sheet, quote)
        if not quote.tour.cancelled:
            _write_money(sheet, first, len(quote.tour.days), invoice_text(quote, plan, fleet))
    return book.save()


def _write_rows(sheet: Sheet, quote: Quote) -> None:
    """Các dòng của một đoàn, chưa có ô tiền."""
    tour = quote.tour
    for line in quote.lines:
        if line.day is None:
            sheet.write(schedule_cells(tour, line, line.text, ""), color=FUEL_COLOR)
            continue
        route = f"{line.text} {km_text(line.km)}km" if line.km else line.text
        cells = schedule_cells(tour, line, route, f"Car {tour.seats}s")
        if tour.cancelled:
            cells += ["", "", ""]  # đoàn hủy không có ô tiền, chỗ đó tô xám luôn
        sheet.write(cells, fill=row_fill(tour, line, FIRST_COLOR))


def _write_money(sheet: Sheet, first: int, days: int, text: str) -> None:
    """Gộp ô J:L của các ngày trong đoàn rồi ghi tiền. first là số dòng Excel của ngày đầu."""
    last = first + days - 1
    sheet.merge(first, last, 9, 11, text)
    # Excel không tự nới dòng cho ô gộp, nên đoàn ít ngày phải nới để không mất mấy dòng chữ cuối
    needed = LINE_HEIGHT * (text.count("\n") + 1) / days
    for row in range(first, last + 1):
        sheet.page.set_row(row - 1, max(needed, LINE_HEIGHT))
