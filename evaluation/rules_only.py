"""Xếp tài xế chỉ bằng code, để có cái mà so với AI ở bước 3.

Đây là cách viết đơn giản nhất của các quy tắc trong prompts/quy-tac-xep-xe.md: lần lượt từng chuyến
theo giờ bắt đầu, lấy xe nhà còn nhận được, hết xe nhà thì gọi xe ngoài nhỏ nhất đủ chỗ.
Vì chỉ nhìn chuyến trước mặt nên nó không biết giữ xe nhà cho đơn 16 chỗ sắp tới (điều 6).
"""

from __future__ import annotations

from workflow.step3_drivers import NOBODY, obstacles, trips_of
from workflow.step4_dispatch import work_days
from workflow.tables import Driver
from workflow.tour import Trip


def assign_by_rules(trips: list[Trip], fleet: dict[str, Driver]) -> dict[str, str]:
    """{mã chuyến: tên tài xế}, cùng dạng với kết quả của AI."""
    plan = {}
    for trip in sorted(trips, key=lambda trip: trip.start):
        free = [driver for driver in fleet.values() if not obstacles(driver, trip, trips_of(driver.name, trips, plan))]
        own = [driver for driver in free if driver.own]
        if own:
            first_driver = plan.get(trip.tour.label) if trip.index else None  # người chạy phần đầu của đoàn quay lại
            best = min(own, key=lambda driver: _order(driver, trip, trips_of(driver.name, trips, plan), first_driver))
        else:
            best = min(free, key=lambda driver: driver.seats, default=None)
        plan[trip.id] = best.name if best else NOBODY
    return plan


def _order(driver: Driver, trip: Trip, done: list[Trip], first_driver: str | None) -> tuple:
    """Ai đứng trước thì được chọn: điều 7, rồi điều 8, rồi điều 9 trong quy tắc."""
    ended = [other.end.date() for other in done if other.end <= trip.start]
    just_finished = bool(ended) and (trip.start.date() - max(ended)).days <= 1
    return driver.name != first_driver, not just_finished, work_days(done)
