"""Ô hỏi đáp. Ba hỏi bằng lời, AI viết câu truy vấn, code chạy câu đó rồi điền kết quả.

AI chỉ biết tên bảng, tên cột, tên công ty và tài xế, không thấy số liệu và không tự viết con số nào.
Nhờ vậy số trong câu trả lời luôn là số code tính ra ở bảy bước trước.
"""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass
from datetime import date

from .ai import AI, closed
from .month import Month
from .step3_drivers import trips_of
from .step4_dispatch import work_days
from .text import numbers_in

# {bảng: (mỗi dòng là gì, {cột: ý nghĩa})}. Đây là tất cả những gì AI được biết về dữ liệu
TABLES = {
    "doan": (
        "một đoàn khách",
        {
            "ma": "mã đoàn, ví dụ 'VELUNA 10/3'",
            "ten": "tên đoàn",
            "cong_ty": "công ty gửi đoàn",
            "so_khach": "số khách",
            "loai_xe": "số chỗ của xe khách đặt",
            "tu_ngay": "ngày đầu, dạng '2030-03-12'",
            "den_ngay": "ngày cuối",
            "da_huy": "1 nếu đoàn đã hủy, 0 nếu chạy",
            "so_km": "số km xe chạy",
            "tien": "tiền báo giá cho công ty, đồng",
            "ghi_chu": "ghi chú của công ty gửi kèm",
        },
    ),
    "ngay": (
        "một ngày của một đoàn, không có đoàn đã hủy",
        {
            "ma_doan": "mã đoàn, nối với doan.ma",
            "ngay": "dạng '2030-03-12'",
            "hanh_trinh": "hành trình trong ngày, chữ của công ty",
            "so_km": "số km xe chạy hôm đó, 0 nếu khách không dùng xe",
            "tai_xe": "tài xế của đoàn hôm đó, kể cả ngày khách không dùng xe",
            "chuyen_bay": "chuyến bay đón hoặc tiễn",
            "khach_san": "khách sạn đêm đó",
        },
    ),
    "tai_xe": (
        "một tài xế",
        {
            "ten": "tên tài xế",
            "xe_nha": "1 là xe nhà, 0 là xe thuê ngoài",
            "so_cho": "số chỗ của xe",
            "ngay_lam": "số ngày làm trong tháng",
            "nghi_tu": "ngày đầu xin nghỉ, trống nếu không nghỉ",
            "nghi_den": "ngày cuối xin nghỉ",
            "tien_thue": "tiền thuê cả tháng, đồng, chỉ có ở xe ngoài",
            "da_ung": "tiền đã ứng, đồng",
            "con_tra": "tiền còn phải trả, đồng",
        },
    ),
}


@dataclass
class Answer:
    question: str
    text: str
    sql: str  # trống nếu dữ liệu không trả lời được


def ask(question: str, month: Month, ai: AI) -> Answer:
    schema = closed({
        "tra_loi_duoc": {"type": "boolean"},
        "sql": {"type": "string"},
        "cau_tra_loi": {"type": "string"},
    })  # fmt: skip
    data = f"{_describe(month)}\n\nCâu hỏi: {question}"
    answer = ai.ask("5-hoi-dap", question, data, schema)
    text, sql = answer["cau_tra_loi"], answer["sql"]
    # Con số không có trong câu hỏi hay phần mô tả dữ liệu là số AI tự viết ra
    if numbers_in(text) - numbers_in(data) or answer["tra_loi_duoc"] != ("{ket_qua}" in text):
        return Answer(question, "AI tự viết kết quả thay vì để code điền, nên không dùng câu trả lời này.", sql)
    if not answer["tra_loi_duoc"]:
        return Answer(question, text, "")
    try:
        rows = select(sql, month)
    except sqlite3.Error:  # AI viết sai tên cột chẳng hạn. Thà nói không tra được còn hơn trả một con số lạ
        return Answer(question, "AI viết câu truy vấn không chạy được, thử hỏi lại cách khác.", sql)
    return Answer(question, text.replace("{ket_qua}", _shown(rows)), sql)


def _describe(month: Month) -> str:
    first = month.tours[0]
    lines = [
        f"Dữ liệu là lịch xe tháng {first.month}/{first.start.year}.",
        "Vài đoàn trong lịch chạy sang đầu tháng sau, vẫn tính vào lịch tháng này.\n",
    ]
    for name, (row, columns) in TABLES.items():
        lines.append(f"Bảng {name}, mỗi dòng là {row}:")
        lines += [f"- {column}: {meaning}" for column, meaning in columns.items()]
    companies = dict.fromkeys(schedule.company for schedule in month.schedules)
    lines += ["", f"Công ty: {', '.join(companies)}", f"Tài xế: {', '.join(month.fleet)}"]
    return "\n".join(lines)


def select(sql: str, month: Month) -> list[tuple]:
    """Chạy câu của AI trên một bản sao trong bộ nhớ, và chỉ cho đọc."""
    if not sql.lstrip().upper().startswith(("SELECT", "WITH")):
        raise sqlite3.OperationalError("chỉ nhận câu đọc dữ liệu")
    if '"' in sql:  # tên cột gõ sai mà nằm trong ngoặc kép thì SQLite không báo lỗi, chỉ lặng lẽ tính sai
        raise sqlite3.OperationalError("không nhận tên trong ngoặc kép")
    base = sqlite3.connect(":memory:")
    for name, rows in _rows(month).items():
        columns = TABLES[name][1]
        base.execute(f"CREATE TABLE {name} ({', '.join(columns)})")
        base.executemany(f"INSERT INTO {name} VALUES ({', '.join('?' * len(columns))})", rows)
    base.execute("PRAGMA query_only = ON")
    return base.execute(sql).fetchall()


def _rows(month: Month) -> dict[str, list[tuple]]:
    """Dữ liệu của ba bảng, đúng thứ tự cột trong TABLES."""
    plan, quotes = month.roster.plan, {id(quote.tour): quote for quote in month.quotes}
    tours, days, drivers = [], [], []
    for tour in month.tours:
        quote = quotes[id(tour)]
        facts = (tour.label, tour.name, tour.company, tour.pax, tour.seats, str(tour.start), str(tour.end))
        tours.append((*facts, int(tour.cancelled), quote.km, round(quote.total), tour.note))
    for trip in month.trips:
        for day in trip.days:
            km = sum(month.prices.km[code] for code in day.codes)
            facts = (trip.tour.label, str(day.date), day.route, km, plan.get(trip.id, ""))
            days.append((*facts, day.flight, day.hotel))
    hired = {settlement.driver.name: settlement for settlement in month.settlements}
    for driver in month.fleet.values():
        mine, off = trips_of(driver.name, month.trips, plan), driver.days_off
        leave = (str(off[0]), str(off[-1])) if off else ("", "")
        money = hired.get(driver.name)
        owed = (money.hire, money.advance, money.to_pay) if money else (0, driver.advance, -driver.advance)
        drivers.append((driver.name, int(driver.own), driver.seats, work_days(mine), *leave, *owed))
    return {"doan": tours, "ngay": days, "tai_xe": drivers}


def _shown(rows: list[tuple]) -> str:
    """Kết quả thành chữ. Một dòng thì viết liền vào câu, nhiều dòng thì mỗi dòng một gạch đầu dòng."""
    if not rows or rows == [(None,)]:
        return "không có"
    lines = [", ".join(_cell(value) for value in row) for row in rows]
    return lines[0] if len(lines) == 1 else "\n" + "\n".join(f"- {line}" for line in lines)


def _cell(value) -> str:
    if isinstance(value, str) and re.fullmatch(r"\d{4}-\d\d-\d\d", value):
        return f"{date.fromisoformat(value):%d/%m}"
    if isinstance(value, int):
        return f"{value:,}".replace(",", ".")
    if isinstance(value, float):
        return f"{value:.1f}".replace(".", ",")
    return str(value if value is not None else "")
