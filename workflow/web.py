"""Gói kết quả một tháng vào web/data.js cho trang demo.

Trang demo chỉ hiện lại những gì bảy bước đã làm ra. Nó không tính thêm và không gọi AI.
"""

from __future__ import annotations

import json
from pathlib import Path

from .ai import AI, MODELS
from .ask import ask
from .month import Month
from .step1_email import Email
from .step1_schedule import FIELDS, Schedule
from .step2_booking import in_order
from .step3_drivers import trips_of
from .step4_dispatch import message, work_days
from .step5_quote import Quote
from .step6_invoice import invoice_text
from .tables import Driver
from .text import days_text
from .tour import MAIN_PARTNER, Tour


def write_page_data(month: Month, ai: AI, path: Path) -> Path:
    answers = [ask(question, month, ai) for question in ai.saved_names("5-hoi-dap")]
    data = {
        "model": MODELS,
        "mail": [_mail(mail, schedule, month) for mail, schedule in zip(month.mails, month.schedules, strict=True)],
        "tuyen": [_route(route, month) for route in month.routes],
        "doan": [_tour(tour, month) for tour in in_order(month.tours)],
        "chuyen": [
            {
                "ma": trip.id, "ten": trip.tour.name, "khach": trip.tour.pax, "xe": trip.tour.seats,
                "tu": f"{trip.start:%Y-%m-%dT%H:%M}", "den": f"{trip.end:%Y-%m-%dT%H:%M}",
                "tai_xe": month.roster.plan.get(trip.id, ""), "ly_do": month.roster.reasons.get(trip.id, ""),
            }
            for trip in month.trips
        ],
        "loi_moi_vong": [len(problems) for problems in month.roster.rounds],
        "tai_xe": [_driver(driver, month) for driver in month.fleet.values()],
        "bao_gia": [_quote(quote, month) for quote in month.quotes],
        "quyet_toan": [
            {
                "ten": item.driver.name, "so_chuyen": len(item.rows), "km": item.km, "gia": item.driver.hire_price,
                "thue": item.hire, "ung": item.advance, "con_tra": item.to_pay,
            }
            for item in month.settlements
        ],
        "hoi_dap": [{"hoi": answer.question, "dap": answer.text, "sql": answer.sql} for answer in answers],
    }  # fmt: skip
    path.write_text(f"const THANG = {json.dumps(data, ensure_ascii=False, indent=1)};\n", encoding="utf-8")
    return path


def _mail(mail: dict, schedule: Schedule, month: Month) -> dict:
    latest = [other for other in month.schedules if other.company == schedule.company][-1]
    email = next((email for email in month.emails if email.company == schedule.company), None)
    return {
        **mail,
        "so_doan": len(schedule.tours),
        "nho_ai": schedule.read_by_ai,
        "cot": [{**column, "la": FIELDS[column["la"]]} for column in schedule.columns],
        "cho_la": [{"doan": issue.tour, "chu": issue.text, "hoi": issue.ask} for issue in schedule.issues],
        "thay_doi": [vars(change) for change in schedule.changes],
        # Công ty đã gửi bản mới thì chỉ hỏi lại theo bản mới
        "email": _email(email) if email and schedule is latest else None,
    }


def _email(email: Email) -> dict:
    return {"tieu_de": email.subject, "noi_dung": email.body, "so_cho": len(email.asks), "can_sua": email.problems}


def _route(route: dict, month: Month) -> dict:
    return {
        "cau": route["cau"],
        "tuyen": [month.prices.routes[code] for code in route["ma"]],
        "km": sum(month.prices.km[code] for code in route["ma"]),
        "chac_chan": route["chac_chan"],
    }


def _tour(tour: Tour, month: Month) -> dict:
    drivers = dict.fromkeys(month.roster.plan.get(trip.id, "chưa xếp") for trip in tour.trips)
    return {
        "ma": tour.label, "ten": tour.name, "cong_ty": tour.company, "khach": tour.pax, "xe": tour.seats,
        "ngay": days_text(tour.start, tour.end), "huy": tour.cancelled,
        "tai_xe": "" if tour.cancelled else ", ".join(drivers),
    }  # fmt: skip


def _driver(driver: Driver, month: Month) -> dict:
    trips = trips_of(driver.name, month.trips, month.roster.plan)
    return {
        "ten": driver.name, "cho": driver.seats, "nha": driver.own, "ngay_lam": work_days(trips),
        "nghi": [str(day) for day in driver.days_off], "tin_nhan": message(driver, trips) if trips else "",
    }  # fmt: skip


def _quote(quote: Quote, month: Month) -> dict:
    tour, main = quote.tour, quote.tour.company == MAIN_PARTNER
    return {
        "ma": tour.label, "ten": tour.name, "cong_ty": tour.company, "huy": tour.cancelled,
        "km": quote.km, "tien": round(quote.total),
        "dong": [
            {"ngay": f"{line.day.date:%d/%m}" if line.day else "", "chu": line.text, "km": line.km, "gia": line.price,
             "nuoc": line.water, "cao_toc": line.toll, "tien": round(line.total)}
            for line in quote.lines
        ],
        # Chỉ công ty lớn nhất cần bảng xuất hóa đơn
        "hoa_don": invoice_text(quote, month.roster.plan, month.fleet) if main and not tour.cancelled else "",
    }  # fmt: skip
