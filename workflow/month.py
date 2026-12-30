"""Chạy trọn một tháng, từ hộp thư đến tiền trả xe ngoài. Đọc hàm run là thấy cả quy trình."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .ai import AI
from .step1_email import Email, write_email
from .step1_schedule import Schedule, check_flights, compare, read_routes, read_schedule
from .step2_booking import write_booking
from .step3_drivers import Roster, assign
from .step4_dispatch import write_dispatch
from .step5_quote import Quote, quote, write_quotes
from .step6_invoice import write_invoices
from .step7_settlement import Settlement, settle, write_settlement
from .tables import Driver, Prices, read_drivers, read_prices
from .tour import Tour, Trip

DATA = Path(__file__).resolve().parent.parent / "du-lieu"


@dataclass
class Month:
    """Mọi thứ của một tháng, để ghi file Excel, hiện lên web và trả lời câu hỏi."""

    mails: list[dict]
    prices: Prices
    fleet: dict[str, Driver]
    schedules: list[Schedule]  # theo thứ tự mail tới
    routes: list[dict]
    emails: list[Email]
    tours: list[Tour]
    trips: list[Trip]
    roster: Roster
    quotes: list[Quote]
    settlements: list[Settlement]


def run(ai: AI, data: Path = DATA) -> Month:
    prices, fleet = read_prices(data / "bang-km-va-don-gia.xlsx"), read_drivers(data / "tai-xe.xlsx")
    mails = json.loads((data / "hop-thu.json").read_text(encoding="utf-8"))

    # Bước 1. Đọc file lịch của từng mail. Công ty nào gửi hai lần thì so hai bản, rồi dùng bản sau
    schedules = [
        read_schedule(
            data / "file-lich-xe" / mail["file"], mail["cong_ty"], datetime.fromisoformat(mail["nhan_luc"]), ai
        )
        for mail in mails
    ]
    routes = read_routes(schedules, prices.routes, ai)
    latest, senders = {}, {}
    for mail, schedule in zip(mails, schedules, strict=True):
        check_flights(schedule)
        if schedule.company in latest:
            schedule.changes = compare(latest[schedule.company], schedule)
        latest[schedule.company], senders[schedule.company] = schedule, mail["nguoi_gui"]
    written = [write_email(schedule, senders[company], ai) for company, schedule in latest.items()]
    emails = [email for email in written if email]

    # Bước 2. Đoàn vào booking. Đoàn đã hủy ngay từ lần gửi đầu thì chưa từng có số, không chép vào
    listed = [tour for schedule in latest.values() for tour in schedule.tours]
    tours = [tour for tour in listed if tour.number or not tour.cancelled]
    trips = [trip for tour in tours if not tour.cancelled for trip in tour.trips]

    # Bước 3 đến 7. AI xếp tài xế, phần còn lại là code
    roster = assign(trips, fleet, ai)
    quotes = [quote(tour, prices) for tour in listed]
    settlements = settle(trips, roster.plan, fleet, prices)
    return Month(mails, prices, fleet, schedules, routes, emails, tours, trips, roster, quotes, settlements)


def write_files(month: Month, folder: Path) -> list[Path]:
    """Năm file Excel, cùng cách trình bày với các file đang làm tay."""
    plan = month.roster.plan
    return [
        write_booking(month.tours, plan, folder / "1-booking.xlsx"),
        write_dispatch(month.trips, plan, month.fleet, folder / "2-dieu-xe.xlsx"),
        write_quotes(month.quotes, folder / "3-bao-gia.xlsx"),
        write_invoices(month.quotes, plan, month.fleet, folder / "4-xuat-hoa-don.xlsx"),
        write_settlement(month.settlements, folder / "5-quyet-toan-xe-ngoai.xlsx"),
    ]
