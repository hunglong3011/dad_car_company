"""Bước 4. Báo lịch cho tài xế: mỗi người một sheet trong bảng điều xe và một tin nhắn để ba dán gửi.

Bảng booking xếp theo đoàn, còn tài xế cần thấy riêng việc của mình từ đầu đến cuối tháng.
Chép tay từ booking sang thì dễ gặp cảnh đổi tài xế mà chỉ sửa một bên.
Ở đây sheet và tin nhắn cùng viết ra từ kết quả xếp xe ở bước 3, nên đổi tài xế thì cả hai đổi theo.
"""

from __future__ import annotations

import re
from pathlib import Path

from .excel import Book, Sheet
from .step2_booking import COLORS
from .step3_drivers import trips_of
from .tables import Driver
from .text import days_text, plain, short_date
from .tour import MAIN_PARTNER, Day, Trip

HEAD = ["TÊN CTY", "CODE TOUR", "PAX", "XE", "DATE", "LỘ TRÌNH TOUR", "KÝ HIỆU XE", "HƯỚNG DẪN / NƠI ĐÓN"]
WIDTHS = [23, 35, 6, 7, 13, 68, 14, 30]
RED = "FF0000"
NO_GUIDE = ("n/a", "no guide")  # các công ty ghi vậy khi ngày đó không có hướng dẫn
AIRPORT_JOB = {"don": "đón ", "tien": "tiễn ", "": ""}
FLIGHT_NUMBER = r"\b[A-Z]{2} ?\d{2,4}\b"  # số hiệu chuyến bay: hai chữ cái rồi hai đến bốn số


# Bảng điều xe


def write_dispatch(trips: list[Trip], plan: dict[str, str], fleet: dict[str, Driver], path: Path) -> Path:
    """Mỗi tài xế có chuyến là một sheet. trips là các chuyến sẽ chạy, không có đoàn đã hủy."""
    book = Book(path, "Bảng điều xe")
    # Tên lạ trong plan cũng tính là chưa xếp, để chuyến nào cũng nằm trên đúng một sheet, không bị rơi mất
    waiting = [trip for trip in trips if plan.get(trip.id) not in fleet]
    if waiting:  # đứng đầu file để ba mở ra là thấy ngay
        sheet = book.sheet("CHƯA XẾP", HEAD, WIDTHS)
        for trip in sorted(waiting, key=lambda trip: trip.start):
            _write_trip(sheet, trip, plan.get(trip.id, ""))
    for driver in fleet.values():
        mine = trips_of(driver.name, trips, plan)
        if mine:
            sheet = book.sheet(driver.name, HEAD, WIDTHS)
            for trip, later in zip(mine, [*mine[1:], None], strict=True):  # later là chuyến kế tiếp của người này
                _write_trip(sheet, trip, driver.name, later)
            _write_last_line(sheet, driver, mine)
    return book.save()


def _write_trip(sheet: Sheet, trip: Trip, driver: str, later: Trip | None = None) -> None:
    """Một chuyến: dòng ghi chú chữ đỏ (nếu có), rồi mỗi ngày một dòng.

    Cột cuối giữ cách ghi của ba: dòng đầu là hướng dẫn, các dòng sau là khách sạn đón khách sáng hôm đó.
    """
    tour, color = trip.tour, COLORS.get(trip.tour.company, "F4CCCC")
    if tour.note:  # tô cùng màu với dòng đầu của chuyến để không ai tưởng là ghi chú của chuyến phía trên
        sheet.write(["", "", "", "", "", tour.note, "", ""], fill=color, color=RED, bold=True)
    for i, day in enumerate(trip.days):
        route = " ".join(filter(None, (day.route, flight_text(day), day.pickup and f"(đón {day.pickup})")))
        if day is trip.days[-1] and later and later.start.date() == day.date:
            route += f" + Đón {later.tour.name}"  # một ngày hai việc, xong đoàn này chưa được về
        if i == 0:
            company = trip.id if tour.company == MAIN_PARTNER else tour.company
            values = [company, tour.name, tour.pax, f"{tour.seats}s", day.date, route, driver, guide_of(day)]
        else:
            values = ["", "", "", "", day.date, route, "", pickup_hotel(trip, i)]
        sheet.write(values, fill=color if i == 0 else "")


def work_days(trips: list[Trip]) -> int:
    """Số ngày làm trong tháng của lịch xe, một ngày hai việc chỉ tính một.

    Ngày khách nghỉ biển vẫn tính là ngày làm, vì tài xế ở lại chờ chứ không nhận đoàn khác được.
    """
    return len({day.date for trip in trips for day in trip.days if day.date.month == trip.tour.month})


def _write_last_line(sheet: Sheet, driver: Driver, trips: list[Trip]) -> None:
    """Dòng cuối: số ngày làm trong tháng. Ai xin nghỉ thì có thêm ngày nghỉ và cả dòng chữ đỏ."""
    off = driver.days_off
    leave = f"{driver.name} XIN NGHỈ {days_text(off[0], off[-1])}" if off else ""
    sheet.skip()
    values = [f"Tháng {trips[0].tour.month} làm {work_days(trips)} ngày", "", "", "", "", leave, "", ""]
    sheet.write(values, color=RED if leave else "", bold=True)


# Tin nhắn


def message(driver: Driver, trips: list[Trip]) -> str:
    """Tin nhắn cho một tài xế, chỉ có chữ để dán vào đâu cũng đọc được. trips lấy từ trips_of."""
    parts = [f"Chào {driver.name}, lịch chạy tháng {trips[0].tour.month} có {len(trips)} chuyến:"]
    for trip in trips:
        tour = trip.tour
        lines = [f"{trip.id}, {tour.name}, {tour.pax} khách, {days_text(trip.days[0].date, trip.days[-1].date)}"]
        if tour.note:
            lines.append(f"Lưu ý: {tour.note}")
        lines += [_day_line(trip, i) for i in range(len(trip.days))]
        parts.append("\n".join(lines))
    parts.append("Có gì chưa rõ thì gọi lại nhé.")
    return "\n\n".join(parts)


def _day_line(trip: Trip, i: int) -> str:
    """Một ngày: "09/03: Sài Gòn - Bay về, tiễn chuyến XX761 lúc 20h50, đón tại GẠCH CŨ HOTEL SAIGON".

    Giờ bay hay nơi đón mà công ty chưa báo thì ghi thẳng là chưa có, để ba thấy mà hỏi trước khi gửi.
    """
    day, hotel = trip.days[i], pickup_hotel(trip, i)
    parts = [day.route.replace("✈", "bay")]
    if day.flight:
        parts.append(f"{AIRPORT_JOB[day.airport]}chuyến {flight_text(day)}")
    if day.airport and day.flight_time is None:
        parts.append("chưa có giờ bay")
    if day.pickup:
        parts.append(f"đón {day.pickup}")
    if day.codes and day.airport != "don":  # ngày xe nghỉ và ngày đón ở sân bay thì không ghé khách sạn
        if hotel:
            parts.append(f"đón tại {hotel}")
        elif not day.pickup:
            parts.append("chưa có nơi đón")
    if guide_of(day):
        parts.append(f"hướng dẫn {guide_of(day)}")
    return f"{short_date(day.date)}: {', '.join(parts)}"


# Cách ghi chung cho cả sheet lẫn tin nhắn


def pickup_hotel(trip: Trip, i: int) -> str:
    """Sáng ngày thứ i đón khách ở khách sạn của đêm trước. Ngày đầu của chuyến thì chưa có."""
    return trip.days[i - 1].hotel if i else ""


def guide_of(day: Day) -> str:
    return "" if plain(day.guide) in NO_GUIDE else day.guide


def flight_text(day: Day) -> str:
    """Ghi gọn như ba: "ZZ1421 R 07MAR 4 HUISGN HK2 1005 1135" của khách đến thành "ZZ1421 lúc 11h35"."""
    numbers = re.findall(FLIGHT_NUMBER, day.flight)
    if len(numbers) != 1 or not day.airport or day.flight_time is None:
        return day.flight  # chưa chắc thì giữ nguyên chữ của công ty
    return f"{numbers[0].replace(' ', '')} lúc {day.flight_time:%Hh%M}"
