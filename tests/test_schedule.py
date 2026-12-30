"""Kiểm bước 1 và 2: sáu file lịch trong du-lieu, rồi những file và câu trả lời AI cố tình làm sai."""

from datetime import date, datetime

import pytest
from openpyxl import Workbook
from openpyxl.styles import PatternFill

from workflow.ai import AI
from workflow.month import run
from workflow.step1_email import write_email
from workflow.step1_schedule import Issue, Schedule, compare, read_routes, read_schedule
from workflow.tour import Day, Stop, Tour


@pytest.fixture(scope="module")
def month():
    return run(AI())


def test_every_tour_is_read(month):
    assert [len(schedule.tours) for schedule in month.schedules] == [40, 3, 2, 2, 1, 42]
    assert (len(month.tours), len(month.trips)) == (49, 48)
    assert all(day.date.year == 2030 and day.date.month in (3, 4) for tour in month.tours for day in tour.days)


def test_only_unfamiliar_files_go_to_ai(month):
    assert [schedule.read_by_ai for schedule in month.schedules] == [False, True, True, True, True, False]


def test_what_to_ask(month):
    asks = {email.company: email.asks for email in month.emails}
    assert asks["OLIVIN TOURS"] == ["Đoàn Gia đình LINDHOLT: Ngày 10/03 đón sân bay nhưng chưa có chuyến bay."]
    assert [ask.split(":")[0].removeprefix("Đoàn ") for ask in asks["VELUNA TRAVEL"]] == [
        "Monsieur Gaspard TREVOUX",  # ba đoàn tô xám, không có chữ hủy
        "Madame Ysaline FONTBRUNE",
        "Madame Eulalie MORVANEC",
        "Señor Ciro PEÑARREDONDA",  # ngày ghi năm 2003
        "Familia ZUMALAVE",  # một đoàn gửi hai lần
    ]
    assert all(email.problems == [] for email in month.emails)


def test_changes_between_two_mails(month):
    assert not any(schedule.changes for schedule in month.schedules[:-1])  # chỉ VELUNA gửi lại, ở mail cuối
    changes = [(change.tour.split()[-1], change.what, change.old, change.new) for change in month.schedules[-1].changes]
    assert len(changes) == 13
    assert ("LAMOTHIERE", "Số khách", "5", "4") in changes
    assert [name for name, what, *_ in changes if what == "Hủy đoàn"] == ["FONTBRUNE", "MORVANEC"]
    assert len([name for name, what, *_ in changes if what == "Đoàn mới"]) == 2


class WrongEmail:
    """Đóng vai AI viết email thiếu một chỗ và tự thêm một con số."""

    def ask(self, task, name, data, schema):
        return {
            "tieu_de": "Lịch xe tháng 3",
            "noi_dung": "Đoàn AN hỏi lại số khách, trả lời trong 24 giờ.",
            "da_hoi": [1],
        }


def test_email_is_checked():
    tour = Tour("OLIVIN TOURS", "1", "AN", 2, 7, [Day(None, "")], 3)
    asks = [Issue("AN", "Thiếu số khách.", True), Issue("BÌNH", "Thiếu loại xe.", True), Issue("AN", "ghi nhớ", False)]
    email = write_email(Schedule("OLIVIN TOURS", "o.xlsx", None, [tour], asks), "Cẩm Nhung", WrongEmail())
    assert email.problems == ["Email chưa hỏi đủ về đoàn BÌNH.", "Email có số 24 không nằm trong file của công ty."]


# File gõ sai: mỗi bài dưới đây tự viết một file lịch nhỏ, cột đã quen nên không cần AI

HEAD = ["STT", "Ngày", "Tên đoàn", "Số khách", "Hành trình", "Xe", "Ghi chú"]


def day(month: int, number: int, year: int = 2030) -> datetime:
    return datetime(year, month, number)


def schedule_of(folder, *rows, grey=(), received=datetime(2030, 2, 26), head=HEAD, ai=None) -> Schedule:
    """rows là các dòng dưới tiêu đề, grey là số thứ tự (từ 1) của những dòng tô xám."""
    book = Workbook()
    for row in (head, *rows):
        book.active.append(row)
    for number in grey:
        for cell in book.active[number + 1]:
            cell.fill = PatternFill("solid", fgColor="BFBFBF")
    book.save(folder / "lich.xlsx")
    return read_schedule(folder / "lich.xlsx", "VELUNA TRAVEL", received, ai)


def asked(schedule: Schedule) -> list[tuple[str, str]]:
    return [(issue.tour, issue.text) for issue in schedule.issues if issue.ask]


def test_unreadable_date_keeps_the_rest_of_the_tour(tmp_path):
    schedule = schedule_of(
        tmp_path,
        [1, day(3, 1), "AN", 2, "City", 7],
        [2, "mai báo", "BÌNH", 4, "City", 7],  # không đọc được ngày đầu của đoàn BÌNH
        [None, day(3, 6), None, None, "Mỹ Tho", None],
    )
    assert [(tour.name, len(tour.days)) for tour in schedule.tours] == [("AN", 1), ("BÌNH", 1)]
    assert asked(schedule) == [("BÌNH", "Không đọc được ngày “mai báo”.")]


def test_half_cancelled_tours_are_asked(tmp_path):
    rows = [[1, day(3, 1), "AN", 2, "City", 7], [None, day(3, 2), "BÌNH", 2, "City", 7],
            [None, day(3, 3), "CHI", 2, "City", 7]]  # fmt: skip
    schedule = schedule_of(tmp_path, *rows, grey=(1, 3))
    # AN tô xám mà còn số, BÌNH mất số mà không tô xám: chưa rõ nên phải hỏi. CHI có đủ hai dấu hiệu
    assert [tour.cancelled for tour in schedule.tours] == [False, False, True]
    assert [tour for tour, text in asked(schedule) if "một dấu hiệu hủy" in text] == ["AN", "BÌNH"]


def test_wrong_years(tmp_path):
    rows = [["1", "30/12/30", "AN", 2, "City", 7], [None, "2/1/31", None, None, "Mỹ Tho", None],
            [2, day(12, 27, 2003), "BÌNH", 2, "City", 7], [3, day(12, 28), "CHI", 2, "City", 7]]  # fmt: skip
    schedule = schedule_of(tmp_path, *rows, received=datetime(2030, 11, 28))
    dates = [day.date for tour in schedule.tours for day in tour.days]
    # Đoàn AN chạy qua năm mới thì giữ nguyên, chỉ năm 2003 là gõ nhầm
    assert dates == [date(2030, 12, 30), date(2031, 1, 2), date(2030, 12, 27), date(2030, 12, 28)]
    assert [tour for tour, _ in asked(schedule)] == ["BÌNH"]


def test_same_block_twice_is_asked(tmp_path):
    block = [[1, day(3, 1), "AN", 2, "City", 7], [None, day(3, 2), None, None, "Mỹ Tho", None, "ăn chay"]]
    schedule = schedule_of(tmp_path, *block, *block)
    assert asked(schedule) == [("AN", "Dòng ngày 01/03 lại nằm sau dòng ngày 02/03.")]
    assert schedule.tours[0].note == "ăn chay"  # ghi chú ở dòng thứ hai vẫn được giữ, và chỉ giữ một lần


def test_one_family_in_two_cars(tmp_path):
    small, big = [1, day(3, 1), "AN", 4, "City", 7], [2, day(3, 1), "AN", 10, "City", 16]
    assert len(schedule_of(tmp_path, small, big).tours) == 2
    same = [3, *small[1:]]
    schedule = schedule_of(tmp_path, small, big, same)
    assert [tour.number for tour in schedule.tours] == ["1", "2"]
    assert asked(schedule) == [("AN", "Số 1 và số 3 giống hệt nhau từ tên đến ngày: chỉ nhận một.")]


def test_unclear_number_of_guests_is_asked(tmp_path):
    rows = [[1, day(3, 1), "AN", "2+1", "City", 7], [2, day(3, 1), "BÌNH", "3 khách", "City", 7],
            [3, day(3, 1), "CHI", day(3, 2), "City", 7]]  # fmt: skip
    schedule = schedule_of(tmp_path, *rows)
    # Đoàn CHI: gõ "3-2" thì Excel tự đổi thành ngày 3/2
    assert [tour for tour, text in asked(schedule) if "chưa rõ tổng cộng" in text] == ["AN", "CHI"]


def test_empty_file_stops(tmp_path):
    with pytest.raises(Stop, match="không đọc được đoàn nào"):
        schedule_of(tmp_path)


def test_cancelled_tour_keeps_its_number(tmp_path):
    running, cancelled = [7, day(3, 1), "AN", 2, "City", 7], [None, day(3, 1), "AN", 2, "City", 7]
    first, second = schedule_of(tmp_path, running), schedule_of(tmp_path, cancelled, grey=(1,))
    third, fourth = schedule_of(tmp_path, cancelled, grey=(1,)), schedule_of(tmp_path, running)
    assert [change.what for change in compare(first, second)] == ["Hủy đoàn"]
    assert compare(second, third) == []  # gửi lại y như cũ
    assert third.tours[0].number == "7"  # vẫn tìm lại được trong booking
    assert [change.what for change in compare(third, fourth)] == ["Chạy lại"]


# AI trả lời sai: phải dừng, hoặc phải báo cho người xem


class Says:
    """Đóng vai AI, câu nào cũng trả về đúng một câu cho sẵn."""

    def __init__(self, answer: dict):
        self.answer = answer

    def ask(self, task, name, data, schema):
        return self.answer


STRANGE = ["Ngày đi", "Khách", "Sĩ số", "Lịch trình", "Xe", "Dặn dò"]
RIGHT = {"A": "ngay", "B": "ten_doan", "C": "so_khach", "D": "hanh_trinh", "E": "loai_xe", "F": "ghi_chu"}


def columns(fields: dict[str, str], head: int = 1) -> Says:
    answer = [{"cot": letter, "truong": name, "chac_chan": True} for letter, name in fields.items()]
    return Says({"dong_tieu_de": head, "thang_dung_truoc_ngay": False, "cot": answer})


def test_good_columns(tmp_path):
    rows = [["01/03/2030", "AN", 2, "City", 7, "ăn chay"], ["02/03/2030", "BÌNH", 3, "City", 7, None]]
    schedule = schedule_of(tmp_path, *rows, head=STRANGE, ai=columns(RIGHT))
    assert [(tour.name, tour.pax, tour.note) for tour in schedule.tours] == [
        ("AN", 2, "Dặn dò: ăn chay"),
        ("BÌNH", 3, ""),
    ]


@pytest.mark.parametrize(
    ("ai", "why"),
    [
        (columns({**RIGHT, "C": "khong_dung"}), "không tìm ra cột số khách"),
        (columns({**RIGHT, "F": "so_khach"}), "hai cột vào cùng một trường"),
        (columns({letter: name for letter, name in RIGHT.items() if letter != "F"}), "bỏ sót cột"),
        (columns(RIGHT, head=2), "dòng đó đã là dữ liệu"),
    ],
)
def test_bad_columns_stop(tmp_path, ai, why):
    rows = [["01/03/2030", "AN", 2, "City", 7, "ăn chay"], ["02/03/2030", "BÌNH", 3, "City", 7, None]]
    with pytest.raises(Stop, match=f"{why}.*xóa câu 1-doc-cot/lich.xlsx"):
        schedule_of(tmp_path, *rows, head=STRANGE, ai=ai)


def route(number: int, codes: list[str], airport: str) -> dict:
    return {"so": number, "ma": codes, "san_bay": airport, "chac_chan": True}


def test_routes_are_checked():
    tour = Tour("VELUNA TRAVEL", "1", "AN", 2, 7, [Day(None, "City"), Day(None, "Đến Sài Gòn")], 3)
    schedules, codes = [Schedule("VELUNA TRAVEL", "v.xlsx", None, [tour])], {"SB": "Sân bay", "CITY": "City"}
    with pytest.raises(Stop, match="bỏ sót"):
        read_routes(schedules, codes, Says({"tuyen": [route(1, ["CITY"], "khong")]}))
    # Tuyến sân bay mà không nói đón hay tiễn thì AI có nói chắc cũng vẫn đưa cho người xem
    read = read_routes(schedules, codes, Says({"tuyen": [route(1, ["CITY"], "khong"), route(2, ["SB"], "khong")]}))
    assert [item["chac_chan"] for item in read] == [True, False]
