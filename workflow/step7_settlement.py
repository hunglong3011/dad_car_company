"""Bước 7. Quyết toán xe ngoài: cuối tháng còn trả mỗi xe bao nhiêu.

Tiền thuê là km nhân đơn giá, trừ phần đã ứng. Km tra cùng một bảng với báo giá ở bước 5.
Giá thuê xe ngoài trong du-lieu/tai-xe.xlsx là số tự đặt cho bản demo, vì bộ dữ liệu giả không có phần này.
Tiền tài xế thu hộ công ty cũng phải trừ ra, nhưng ghi chú là chữ tự do và có khi là euro,
nên code chỉ chép sang cột GHI CHÚ, còn trừ bao nhiêu thì ba quyết định.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .excel import Book, Formula
from .step3_drivers import trips_of
from .tables import Driver, Prices
from .text import days_text, km_text
from .tour import Stop, Trip

HEAD = ["NGÀY", "ĐOÀN", "TUYẾN", "KM", "ĐƠN GIÁ", "THÀNH TIỀN", "GHI CHÚ"]
WIDTHS = [17, 44, 54, 8, 11, 14, 44]
MONEY = {4: "#,##0", 5: "#,##0"}  # dạng số của cột đơn giá và cột thành tiền


@dataclass
class Row:
    """Một chuyến của xe ngoài."""

    trip: Trip
    routes: str  # tên từng tuyến kèm km, mỗi tuyến một dòng, để chủ xe dò lại được
    km: int
    money: int


@dataclass
class Settlement:
    """Tiền của một xe ngoài trong tháng."""

    driver: Driver
    rows: list[Row]

    @property
    def km(self) -> int:
        return sum(row.km for row in self.rows)

    @property
    def hire(self) -> int:
        return sum(row.money for row in self.rows)

    @property
    def advance(self) -> int:
        return self.driver.advance

    @property
    def to_pay(self) -> int:
        """Số âm nghĩa là đã ứng nhiều hơn tiền chạy."""
        return self.hire - self.advance


def settle(trips: list[Trip], plan: dict[str, str], fleet: dict[str, Driver], prices: Prices) -> list[Settlement]:
    """Chỉ tính xe ngoài có chạy trong tháng. Xe nhà không trả theo km."""
    settlements = []
    for driver in fleet.values():
        mine = trips_of(driver.name, trips, plan)
        if driver.own or not mine:
            continue
        if not driver.hire_price:  # để giá 0 thì file vẫn ra bình thường, không ai biết là trả thiếu
            raise Stop(f"{driver.name}: chưa có giá thuê trong bảng tài xế.")
        settlements.append(Settlement(driver, [_row(trip, driver, prices) for trip in mine]))
    return settlements


def _row(trip: Trip, driver: Driver, prices: Prices) -> Row:
    codes = [code for day in trip.days for code in day.codes]  # ngày xe nghỉ không có mã nên không có km
    routes = "\n".join(f"{prices.routes[code]} {km_text(prices.km[code])}km" for code in codes)
    km = sum(prices.km[code] for code in codes)
    return Row(trip, routes, km, km * driver.hire_price)


def write_settlement(settlements: list[Settlement], path: Path) -> Path:
    """Mỗi xe ngoài một sheet. Tiền là công thức, ba sửa km, đơn giá hay tiền ứng thì số còn trả tự đổi theo."""
    book = Book(path, "Quyết toán xe ngoài")
    for item in settlements:
        sheet = book.sheet(item.driver.name, HEAD, WIDTHS)
        for row in item.rows:
            trip, line = row.trip, sheet.next_row
            dates = days_text(trip.days[0].date, trip.days[-1].date)
            money = Formula(f"=D{line}*E{line}", row.money)
            values = [dates, f"{trip.id} - {trip.tour.name}", row.routes, row.km, item.driver.hire_price, money]
            sheet.write([*values, trip.tour.note], formats=MONEY)
        last = sheet.next_row - 1  # dòng của chuyến cuối, ngay dưới là ba dòng tổng
        km, hire = Formula(f"=SUM(D2:D{last})", item.km), Formula(f"=SUM(F2:F{last})", item.hire)
        to_pay = Formula(f"=F{last + 1}-F{last + 2}", item.to_pay)
        sheet.write(["TỔNG", "", "", km, "", hire, ""], bold=True, formats=MONEY)
        sheet.write(["ĐÃ ỨNG", "", "", "", "", item.advance, ""], formats=MONEY)
        sheet.write(["CÒN TRẢ", "", "", "", "", to_pay, ""], bold=True, formats=MONEY)
    return book.save()
