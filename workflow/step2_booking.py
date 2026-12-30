"""Bước 2. Ghi mọi đoàn vào bảng booking, mỗi tháng một sheet, mỗi đoàn một khối dòng.

Bảng luôn được dựng lại từ danh sách đoàn. Nhờ vậy đoàn mới tự nằm đúng chỗ theo ngày,
không phải dò từng dòng để chèn tay như trước.
"""

from __future__ import annotations

from pathlib import Path

from .excel import GREY, Book, Sheet
from .text import short_date
from .tour import MAIN_PARTNER, Tour, Trip

HEAD = ["", "TÊN CTY", "CODE TOUR", "PAX", "XE", "DATE", "LỘ TRÌNH TOUR", "KÝ HIỆU XE", "KHÁCH SẠN", "HƯỚNG DẪN"]
WIDTHS = [4, 23, 35, 6, 7, 13, 66, 18, 33, 28]
COLORS = {MAIN_PARTNER: "CFE2F3", "OLIVIN TOURS": "FCE5CD", "KITE & RIVER": "D0E0E3", "BA CÂY CHÈO TRAVEL": "D9D2E9"}


def in_order(tours: list[Tour]) -> list[Tour]:
    """Thứ tự trong bảng: ngày bắt đầu, công ty lớn trước, xe lớn trước."""
    return sorted(tours, key=lambda t: (t.start, t.company != MAIN_PARTNER, -t.seats))


def blocks(tours: list[Tour]) -> list[tuple[Tour, Trip | None]]:
    """Mỗi đoàn một khối. Đoàn quay lại sau khi nghỉ xe có thêm khối TIẾP TOUR ở ngày quay lại."""
    again = [(trip.days[0].date, tour, trip) for tour in tours if not tour.cancelled for trip in tour.trips[1:]]
    first = [(tour.start, tour, None) for tour in in_order(tours)]
    return [(tour, trip) for _, tour, trip in sorted(first + again, key=lambda b: (b[0], b[2] is None))]


def write_booking(tours: list[Tour], drivers: dict[str, str], path: Path) -> Path:
    """drivers là {mã chuyến: tên tài xế}, lấy từ bước 3."""
    book = Book(path, "Bảng booking")
    for month in sorted({tour.start.month for tour in tours}):
        sheet = book.sheet(f"Tháng {month}", HEAD, WIDTHS, "DDEBF7")
        for tour, trip in blocks([t for t in tours if t.start.month == month]):
            _write_block(sheet, tour, trip, drivers)
            sheet.skip(2)
    return book.save()


def _write_block(sheet: Sheet, tour: Tour, again: Trip | None, drivers: dict[str, str]) -> None:
    """Một khối: dòng ghi chú màu đỏ (nếu có), rồi mỗi ngày một dòng."""
    note = tour.note
    if tour.cancelled:
        note = "HỦY"
    elif again:
        first = tour.trips[0]
        note = f"TIẾP TOUR {drivers.get(first.id, '')} {short_date(first.days[0].date)}"
    if note:
        sheet.write(["", "", "", "", "", "", note], color="FF0000", bold=True)
    head = ["", tour.company, f"{tour.label} - {tour.name}"]
    if tour.company == MAIN_PARTNER:
        head = ["", tour.label, tour.name]
    trip = again or tour.trips[0]
    driver = "" if tour.cancelled else drivers.get(trip.id, "XE CHƯA")
    for i, day in enumerate((again or tour).days):
        route = " ".join(filter(None, (day.route, day.flight, day.pickup and f"(đón {day.pickup})")))
        if i == 0:
            values = [*head, tour.pax, f"{tour.seats}s", day.date, route, driver, day.hotel, day.guide]
        else:
            values = ["", "", "", "", "", day.date, route, "", day.hotel, day.guide]
        first_line = COLORS.get(tour.company, "F4CCCC") if i == 0 else ""
        sheet.write(values, fill=GREY if tour.cancelled else first_line)
