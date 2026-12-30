"""Đọc chữ, ngày, giờ, số theo nhiều kiểu gõ tay khác nhau."""

from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime, time


def plain(text) -> str:
    """Bỏ dấu, chữ thường, gộp khoảng trắng, để so hai cách gõ: "Số  Khách" thành "so khach"."""
    text = unicodedata.normalize("NFKD", str(text or "").replace("đ", "d").replace("Đ", "D"))
    return " ".join("".join(c for c in text if not unicodedata.combining(c)).lower().split())


def clean(value) -> str:
    return "" if value is None else " ".join(str(value).split())


def read_date(value, month_first: bool, year: int) -> date | None:
    """Ngày thật của Excel, hoặc chữ "13/03/2030", "13/3/30", "8/3" (thiếu năm), "03/18/2030" (tháng đứng trước)."""
    if isinstance(value, datetime):
        return value.date()
    parts = [int(n) for n in re.findall(r"\d+", str(value or ""))]
    if len(parts) == 2:
        parts.append(year)
    if len(parts) != 3:
        return None
    day, month = (parts[1], parts[0]) if month_first else (parts[0], parts[1])
    year = parts[2] if parts[2] > 99 else 2000 + parts[2]
    try:
        return date(year, month, day)
    except ValueError:
        return None


def read_time(text: str) -> time | None:
    """Giờ đầu tiên trong chữ: "21h50", "13:20", "6h"."""
    found = re.search(r"\b([01]?\d|2[0-3])\s*(?:h|:)\s*([0-5]\d)?(?!\d)", text)
    return time(int(found[1]), int(found[2] or 0)) if found else None


def read_flight_time(text: str, landing: bool) -> time | None:
    """Giờ của chuyến bay. Mã đặt chỗ có hai giờ "1005 1135": đón khách cần giờ đáp, tiễn khách cần giờ bay."""
    booking = re.search(r"\bHK\d+\s+(\d\d)(\d\d)\s+(\d\d)(\d\d)\b", text)
    if booking:
        hour, minute = booking.group(3, 4) if landing else booking.group(1, 2)
        return time(int(hour), int(minute))
    return read_time(text)


def first_number(value) -> int | None:
    found = re.search(r"\d+", str(value or ""))
    return int(found[0]) if found else None


def numbers_in(text: str) -> set[str]:
    """Các con số có trong chữ, để dò xem AI có tự thêm số nào không."""
    return set(re.findall(r"\d+", text))


def short_date(day: date) -> str:
    return f"{day:%d/%m}"


def days_text(first: date, last: date) -> str:
    """Từ ngày nào đến ngày nào: "22/03 đến 24/03". Chỉ một ngày thì "30/03"."""
    return short_date(first) if first == last else f"{short_date(first)} đến {short_date(last)}"


def money(amount: float) -> str:
    return f"{round(amount):,}".replace(",", ".") + " đ"


def km_text(km: float) -> str:
    """556.2 thành "556,2", 540 thành "540"."""
    return f"{km:.2f}".rstrip("0").rstrip(".").replace(".", ",")
