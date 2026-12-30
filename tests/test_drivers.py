"""Kiểm bước 3: code có bắt đủ năm điều không, và có gửi đúng chỗ sai lại cho AI không."""

from datetime import date

from workflow.step3_drivers import NOBODY, assign, check
from workflow.tables import Driver
from workflow.tour import MAIN_PARTNER, Day, Tour, Trip

LAP = Driver("LẬP", 16, True, "")
DOANH = Driver("DOANH", 16, True, "", days_off=[date(2030, 3, 22), date(2030, 3, 23)])
NHAM = Driver("NHÂM 7C", 7, False, "")
FLEET = {driver.name: driver for driver in (LAP, DOANH, NHAM)}


def trip(number: str, seats: int, first: int, last: int, pickup: str = "") -> Trip:
    """Chuyến chạy từ ngày first đến ngày last của tháng 3, mỗi ngày 7h đến 18h trừ khi có giờ đón riêng."""
    days = [Day(date(2030, 3, day), "Sài Gòn - City", codes=["CITY"]) for day in range(first, last + 1)]
    days[0].pickup = pickup
    return Tour(MAIN_PARTNER, number, f"Đoàn {number}", 2, seats, days, 3).trips[0]


def problems(plan: dict[str, str], *trips: Trip) -> dict[str, str]:
    return {problem.trip: problem.text for problem in check(plan, list(trips), FLEET)}


def test_good_plan():
    trips = [trip("1", 16, 1, 3), trip("2", 7, 1, 3), trip("3", 7, 2, 3)]
    # Hai xe nhà đều bận nên đoàn 3 thuê ngoài là đúng
    assert problems({"VELUNA 1/3": "LẬP", "VELUNA 2/3": "DOANH", "VELUNA 3/3": "NHÂM 7C"}, *trips) == {}


def test_missing_driver():
    assert problems({}, trip("1", 7, 1, 1)) == {"VELUNA 1/3": "chưa có tài xế"}


def test_car_too_small():
    text = "khách đặt xe 16 chỗ, xe của NHÂM 7C chỉ có 7 chỗ"
    busy = [trip("1", 16, 1, 1), trip("2", 16, 1, 1)]
    plan = {"VELUNA 1/3": "LẬP", "VELUNA 2/3": "DOANH", "VELUNA 3/3": "NHÂM 7C"}
    assert problems(plan, *busy, trip("3", 16, 1, 1)) == {"VELUNA 3/3": text}


def test_two_hours_between_trips():
    plan = {"VELUNA 1/3": "LẬP", "VELUNA 2/3": "LẬP"}
    first = trip("1", 7, 1, 2)  # xong lúc 18h ngày 2
    assert problems(plan, first, trip("2", 7, 2, 3, pickup="20h")) == {}
    text = "LẬP chạy VELUNA 1/3 từ 01/03 07h00 đến 02/03 18h00, chuyến này bắt đầu 02/03 19h30"
    assert problems(plan, first, trip("2", 7, 2, 3, pickup="19h30")) == {"VELUNA 2/3": text}


def test_day_off():
    text = "DOANH xin nghỉ 22/03 đến 23/03"
    assert problems({"VELUNA 1/3": "DOANH"}, trip("1", 7, 20, 25)) == {"VELUNA 1/3": text}


def test_own_vehicle_first():
    text = "đang để NHÂM 7C, trong khi LẬP, DOANH còn trống suốt chuyến này"
    assert problems({"VELUNA 1/3": "NHÂM 7C"}, trip("1", 7, 1, 2)) == {"VELUNA 1/3": text}
    # DOANH xin nghỉ đúng hôm đó thì chỉ còn LẬP
    assert "trong khi LẬP còn trống" in problems({"VELUNA 1/3": "NHÂM 7C"}, trip("1", 7, 22, 22))["VELUNA 1/3"]


def test_nobody_means_nobody():
    plan = {"VELUNA 1/3": "LẬP", "VELUNA 2/3": "DOANH", "VELUNA 3/3": NOBODY}
    busy = [trip("1", 16, 1, 1), trip("2", 16, 1, 1)]
    assert problems(plan, *busy, trip("3", 16, 1, 1)) == {}  # đúng là không còn xe 16 chỗ nào
    assert "NHÂM 7C còn trống" in problems(plan, *busy, trip("3", 7, 1, 1))["VELUNA 3/3"]


class Scripted:
    """Đóng vai AI, trả lời theo kịch bản và nhớ lại câu đã bị hỏi."""

    def __init__(self, *answers: dict[str, str]):
        self.answers, self.asked = list(answers), []

    def ask(self, task, name, data, schema):
        self.asked.append((name, data))
        plan = self.answers.pop(0)
        return {"xep": [{"chuyen": trip, "tai_xe": driver, "ly_do": f"vì {driver}"} for trip, driver in plan.items()]}


def test_ai_gets_its_mistakes_back():
    trips = [trip("1", 16, 1, 3), trip("2", 7, 2, 4)]
    ai = Scripted({"VELUNA 1/3": "LẬP", "VELUNA 2/3": "LẬP"}, {"VELUNA 2/3": "DOANH"})
    roster = assign(trips, FLEET, ai)
    assert roster.plan == {"VELUNA 1/3": "LẬP", "VELUNA 2/3": "DOANH"}
    assert roster.reasons["VELUNA 2/3"] == "vì DOANH"  # lý do cũng đổi theo người mới
    assert [len(found) for found in roster.rounds] == [1, 0]
    name, data = ai.asked[1]
    assert name == "vong-2"
    assert "Phần mềm kiểm thấy sai:\n- VELUNA 2/3: LẬP chạy VELUNA 1/3" in data


def test_left_empty_after_three_rounds():
    wrong = {"VELUNA 1/3": "DOANH"}  # đang xin nghỉ
    roster = assign([trip("1", 7, 22, 22)], FLEET, Scripted(wrong, wrong, wrong))
    assert len(roster.rounds) == 3
    assert roster.plan == {}  # để trống cho ba xếp, không giữ một người biết chắc là sai
