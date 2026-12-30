"""Kiểu dữ liệu dùng chung cho mọi bước.

Tour  một đoàn khách của một công ty
Day   một ngày của đoàn, đúng bằng một dòng trong file Excel
Trip  phần chạy liền ngày của đoàn. Đoàn nghỉ xe giữa chừng thì có hai chuyến, mỗi chuyến một tài xế
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

from .text import read_flight_time, read_time

MAIN_PARTNER = "VELUNA TRAVEL"  # công ty lớn nhất: có đơn giá riêng, đoàn đánh số theo tháng


class Stop(Exception):
    """Không đi tiếp được nếu chưa có người xem. Lời báo nói rõ vướng ở đâu, phải làm gì."""


@dataclass
class Day:
    date: date
    route: str  # chữ hành trình, giữ nguyên như công ty ghi
    flight: str = ""
    hotel: str = ""
    guide: str = ""
    pickup: str = ""  # giờ và nơi đón, nếu công ty ghi riêng
    codes: list[str] = field(default_factory=list)  # mã tuyến, AI đọc từ route
    airport: str = ""  # "don" (đón sân bay), "tien" (tiễn) hoặc trống, AI đọc từ route

    @property
    def flight_time(self) -> time | None:
        return read_flight_time(self.flight, landing=self.airport == "don")


@dataclass
class Tour:
    company: str
    number: str  # số thứ tự trong lịch ("10", "1+") hoặc mã riêng ("OLV-3015")
    name: str
    pax: int
    seats: int  # loại xe khách đặt: 7, 16, 29, 35, 45 chỗ
    days: list[Day]
    month: int  # tháng của file lịch
    note: str = ""
    cancelled: bool = False

    @property
    def label(self) -> str:
        """Tên gọi ngắn của đoàn trong mọi file: "VELUNA 10/3" hoặc "OLV-3015"."""
        if self.company == MAIN_PARTNER:
            return f"{self.company.split()[0]} {self.number or '?'}/{self.month}"
        return self.number or self.name

    @property
    def start(self) -> date:
        return self.days[0].date

    @property
    def end(self) -> date:
        return self.days[-1].date

    @property
    def trips(self) -> list[Trip]:
        """Cắt đoàn ở chỗ nghỉ xe từ một ngày trở lên."""
        parts = [[self.days[0]]]
        for day in self.days[1:]:
            if day.date - parts[-1][-1].date > timedelta(days=1):
                parts.append([])
            parts[-1].append(day)
        return [Trip(self, days, i) for i, days in enumerate(parts)]


@dataclass
class Trip:
    tour: Tour
    days: list[Day]
    index: int  # 0 là chuyến đầu, 1 là chuyến quay lại sau khi nghỉ xe

    @property
    def id(self) -> str:
        return self.tour.label + (" (tiếp)" if self.index else "")

    @property
    def start(self) -> datetime:
        """Lúc tài xế bắt đầu bận: giờ khách đáp, 3 tiếng trước giờ khách bay, giờ hẹn đón, hoặc 7h."""
        day = self.days[0]
        if day.airport == "don" or day.codes == ["SB"]:
            if day.flight_time is None:  # chưa biết giờ bay thì coi như bận từ đầu ngày
                return datetime.combine(day.date, time(0))
            early = timedelta(hours=3 if day.airport == "tien" else 0)
            return datetime.combine(day.date, day.flight_time) - early
        return datetime.combine(day.date, read_time(day.pickup) or time(7))

    @property
    def end(self) -> datetime:
        """Lúc tài xế rảnh lại: 1 tiếng trước giờ khách bay, 2 tiếng sau khi đón khách, hoặc 18h."""
        day = self.days[-1]
        if day.airport and day.flight_time is None:
            return datetime.combine(day.date, time(23, 59))
        if day.airport == "tien":
            return datetime.combine(day.date, day.flight_time) - timedelta(hours=1)
        if day.airport == "don" and day.codes == ["SB"]:
            return datetime.combine(day.date, day.flight_time) + timedelta(hours=2)
        return datetime.combine(day.date, time(18))
