"""Bước 3. Xếp tài xế: AI chọn người, code kiểm lại.

AI nhận quy tắc viết bằng chữ (prompts/quy-tac-xep-xe.md), danh sách xe và danh sách chuyến,
rồi chọn mỗi chuyến đúng một người, kèm một câu lý do để ba duyệt.
Code không chọn thay AI, chỉ kiểm năm điều đầu trong quy tắc: chuyến nào cũng có người chạy, xe đủ chỗ,
không ai trùng giờ, không ai chạy ngày xin nghỉ, không thuê ngoài khi có xe nhà trống suốt chuyến.
Sai chỗ nào thì gửi đúng chỗ đó cho AI sửa. Sau 3 vòng mà còn sai thì để trống chuyến đó cho ba xếp.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from .ai import AI, closed
from .tables import Driver
from .text import days_text
from .tour import Trip

NOBODY = "CHƯA CÓ XE"  # AI ghi vậy khi không xe nào nhận được
ROUNDS = 3
REST = timedelta(hours=2)  # khoảng nghỉ ít nhất giữa hai chuyến của một người


@dataclass
class Problem:
    trip: str
    text: str


@dataclass
class Roster:
    plan: dict[str, str] = field(default_factory=dict)  # {mã chuyến: tên tài xế}
    reasons: dict[str, str] = field(default_factory=dict)  # {mã chuyến: lý do AI viết}
    rounds: list[list[Problem]] = field(default_factory=list)  # sau mỗi vòng AI trả lời, code thấy sai những gì


def assign(trips: list[Trip], fleet: dict[str, Driver], ai: AI) -> Roster:
    schema = closed({"xep": {"type": "array", "items": closed({
        "chuyen": {"type": "string", "enum": [trip.id for trip in trips]},
        "tai_xe": {"type": "string", "enum": [*fleet, NOBODY]},
        "ly_do": {"type": "string"},
    })}})  # fmt: skip
    roster, question = Roster(), describe(trips, fleet)
    for number in range(1, ROUNDS + 1):
        data = question + (_mistakes(roster) if roster.rounds else "")
        for item in ai.ask("4-xep-tai-xe", f"vong-{number}", data, schema)["xep"]:
            roster.plan[item["chuyen"]], roster.reasons[item["chuyen"]] = item["tai_xe"], item["ly_do"]
        roster.rounds.append(check(roster.plan, trips, fleet))
        if not roster.rounds[-1]:
            break
    # Chuyến vẫn còn sai, hoặc không xe nào nhận được, thì để trống. Các bước sau sẽ ghi là chưa xếp
    wrong = {problem.trip for problem in roster.rounds[-1]}
    roster.plan = {trip: name for trip, name in roster.plan.items() if trip not in wrong and name != NOBODY}
    return roster


def describe(trips: list[Trip], fleet: dict[str, Driver]) -> str:
    """Những gì AI cần biết để xếp: ai có xe gì, chuyến nào bận từ lúc nào đến lúc nào."""
    lines = ["Tài xế:"]
    for driver in fleet.values():
        off = f", nghỉ {days_text(driver.days_off[0], driver.days_off[-1])}" if driver.days_off else ""
        lines.append(f"- {driver.name}: {'xe nhà' if driver.own else 'xe ngoài'}, {driver.seats} chỗ{off}")
    lines.append("\nChuyến, xếp theo giờ bắt đầu:")
    for trip in sorted(trips, key=lambda trip: trip.start):
        again = f", là đoàn {trip.tour.label} quay lại" if trip.index else ""
        hours = f"{trip.start:%d/%m %Hh%M} đến {trip.end:%d/%m %Hh%M}"
        lines.append(f"- {trip.id}: khách đặt xe {trip.tour.seats} chỗ, {hours}{again}")
    return "\n".join(lines)


def _mistakes(roster: Roster) -> str:
    """Phần thêm vào câu hỏi từ vòng hai: bảng đang có và chỗ sai."""
    plan = "\n".join(f"- {trip}: {driver}" for trip, driver in roster.plan.items())
    wrong = "\n".join(f"- {problem.trip}: {problem.text}" for problem in roster.rounds[-1])
    return f"\n\nBảng xếp hiện tại:\n{plan}\n\nPhần mềm kiểm thấy sai:\n{wrong}"


# Kiểm


def trips_of(name: str, trips: list[Trip], plan: dict[str, str]) -> list[Trip]:
    """Các chuyến của một tài xế, chuyến nào chạy trước đứng trước."""
    return sorted((trip for trip in trips if plan.get(trip.id) == name), key=lambda trip: trip.start)


def check(plan: dict[str, str], trips: list[Trip], fleet: dict[str, Driver]) -> list[Problem]:
    """Kiểm năm điều đầu trong quy tắc. Danh sách trống nghĩa là bảng xếp dùng được."""
    problems = []
    for trip in trips:
        name = plan.get(trip.id, "")
        driver = fleet.get(name)
        if driver:
            mine = trips_of(name, trips, plan)
            earlier = mine[: mine.index(trip)]  # hai chuyến trùng giờ thì chỉ báo ở chuyến sau
            problems += [Problem(trip.id, text) for text in obstacles(driver, trip, earlier)]
        elif name != NOBODY:
            problems.append(Problem(trip.id, "chưa có tài xế"))
            continue
        if driver and driver.own:
            continue
        # Thuê ngoài thì không được còn xe nhà nào trống. AI nói không ai nhận được thì xe ngoài cũng phải hết
        others = [other for other in fleet.values() if other.own or not driver]
        free = [o.name for o in others if not obstacles(o, trip, trips_of(o.name, trips, plan))]
        if free:
            text = f"đang để {name}, trong khi {', '.join(free)} còn trống suốt chuyến này"
            problems.append(Problem(trip.id, text))
    return problems


def obstacles(driver: Driver, trip: Trip, others: list[Trip]) -> list[str]:
    """Vì sao tài xế này không nhận được chuyến này. others là các chuyến khác của người đó."""
    found = []
    if driver.seats < trip.tour.seats:
        found.append(f"khách đặt xe {trip.tour.seats} chỗ, xe của {driver.name} chỉ có {driver.seats} chỗ")
    off = [day.date for day in trip.days if day.date in driver.days_off]
    if off:
        found.append(f"{driver.name} xin nghỉ {days_text(off[0], off[-1])}")
    for other in others:
        if trip.start - other.end < REST and other.start - trip.end < REST:
            hours = f"{_hour(other.start)} đến {_hour(other.end)}"
            found.append(f"{driver.name} chạy {other.id} từ {hours}, chuyến này bắt đầu {_hour(trip.start)}")
    return found


def _hour(moment: datetime) -> str:
    return f"{moment:%d/%m %Hh%M}"
