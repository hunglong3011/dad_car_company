"""Hai bảng ba đang giữ: km theo tuyến kèm đơn giá, và danh sách tài xế."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

from openpyxl import load_workbook

from .text import clean, first_number, read_date


@dataclass
class Prices:
    routes: dict[str, str]  # mã tuyến: tên tuyến
    km: dict[str, int]  # mã tuyến: số km
    main: dict[int, int]  # đồng/km của công ty lớn nhất, theo số chỗ
    others: dict[int, int]  # đồng/km của các công ty khác, theo số chỗ
    fuel: float  # hỗ trợ nhiên liệu, phần trăm số km, chỉ xe 16 của công ty lớn nhất
    water: int  # nước suối, đồng/khách/ngày xe chạy, chỉ công ty lớn nhất
    toll: dict[int, int]  # cao tốc Mũi Né, đồng/lượt, theo số chỗ, chỉ công ty lớn nhất


@dataclass
class Driver:
    name: str
    seats: int
    own: bool  # xe nhà, hay xe thuê ngoài
    plate: str
    days_off: list[date] = field(default_factory=list)
    hire_price: int = 0  # đồng/km trả cho xe ngoài
    advance: int = 0  # tiền xe ngoài đã ứng trước


def read_prices(path: Path) -> Prices:
    book = load_workbook(path)
    km_rows = book["KM THEO TUYẾN"].iter_rows(min_row=4, values_only=True)
    routes = {row[8]: (clean(row[0]), row[2]) for row in km_rows if row[8]}
    head, main, others, fuel, water, toll = book["ĐƠN GIÁ"].iter_rows(min_row=1, max_row=6, values_only=True)
    seats = {i: first_number(head[i]) for i in range(1, 6)}

    def by_seats(row: tuple) -> dict[int, int]:
        return {seats[i]: row[i] for i in seats if row[i]}

    return Prices(
        routes={code: name for code, (name, _) in routes.items()},
        km={code: km for code, (_, km) in routes.items()},
        main=by_seats(main),
        others=by_seats(others),
        fuel=first_number(fuel[2]) / 100,
        water=water[1],
        toll=by_seats(toll),
    )


def read_drivers(path: Path) -> dict[str, Driver]:
    drivers = {}
    rows = load_workbook(path).active.iter_rows(min_row=2, values_only=True)
    for name, seats, kind, plate, off, price, advance in rows:
        # Nghỉ nhiều ngày thì ghi "22/03/2030 - 24/03/2030", nghỉ một ngày thì ô có thể là ngày thật của Excel
        parts = off.split(" - ") if isinstance(off, str) else [off]
        days = [read_date(part, False, 0) for part in parts if part]
        off_days = [days[0] + timedelta(i) for i in range((days[-1] - days[0]).days + 1)] if days else []
        drivers[name] = Driver(name, seats, kind == "Xe nhà", plate, off_days, price or 0, advance or 0)
    return drivers
