"""Bước 1. Đọc file lịch xe các công ty gửi qua mail.

AI làm hai việc đọc: cột lạ là cột gì, và câu hành trình là tuyến nào trong bảng km.
Code làm phần còn lại: chép dữ liệu, sửa ngày, bỏ đoàn trùng, so hai lần gửi, và ghi ra chỗ cần hỏi lại.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from itertools import pairwise
from pathlib import Path

from openpyxl import load_workbook

from .ai import AI, BadAnswer, closed
from .text import clean, first_number, plain, read_date, short_date
from .tour import Day, Stop, Tour

# Những thông tin mà quy trình cần. AI chỉ được chọn trong danh sách này.
FIELDS = {
    "so_thu_tu": "số thứ tự của đoàn trong file",
    "ma_doan": "mã tour do công ty đặt",
    "ngay": "ngày chạy xe",
    "ten_doan": "tên đoàn hoặc tên khách",
    "so_khach": "số khách",
    "loai_xe": "loại xe theo số chỗ",
    "hanh_trinh": "hành trình trong ngày",
    "chuyen_bay": "chuyến bay",
    "gio_bay": "giờ bay, khi nằm ở cột riêng",
    "gio_don": "giờ xe đón khách",
    "noi_don": "nơi xe đón khách",
    "khach_san": "khách sạn đêm đó",
    "huong_dan": "hướng dẫn viên",
    "ghi_chu": "điều cần nhớ khi chạy xe hoặc tính tiền",
    "khong_dung": "quy trình không cần",
}
NEEDED = {"ngay", "ten_doan", "so_khach", "loai_xe", "hanh_trinh"}
MANY = {"ghi_chu", "khong_dung"}  # chỉ hai trường này được dùng cho nhiều cột

# Tên cột đã quen (viết không dấu). File nào có đủ các cột này thì không phải hỏi AI.
FAMILIAR = {
    "stt": "so_thu_tu", "ngay": "ngay", "mien": "khong_dung", "ten doan": "ten_doan", "so khach": "so_khach",
    "hanh trinh": "hanh_trinh", "trans": "chuyen_bay", "khach san": "khach_san", "xe": "loai_xe",
    "huong dan": "huong_dan", "ghi chu": "ghi_chu",
}  # fmt: skip


@dataclass
class Issue:
    """Một chỗ lạ trong file."""

    tour: str
    text: str
    ask: bool  # có phải hỏi lại công ty không


@dataclass
class Schedule:
    """Một file lịch sau khi đọc."""

    company: str
    file: str
    received: datetime
    tours: list[Tour] = field(default_factory=list)
    issues: list[Issue] = field(default_factory=list)
    columns: list[dict] = field(default_factory=list)  # cột nào là gì, để hiện cho người xem
    read_by_ai: bool = False
    changes: list[Change] = field(default_factory=list)  # khác gì so với bản công ty gửi lần trước

    def ask(self, tour: str, text: str) -> None:
        """Ghi lại một chỗ phải hỏi công ty."""
        self.issues.append(Issue(tour, text, True))

    def note(self, tour: str, text: str) -> None:
        """Ghi lại một chỗ lạ mà không cần hỏi, chỉ báo để ba biết."""
        self.issues.append(Issue(tour, text, False))


def read_schedule(path: Path, company: str, received: datetime, ai: AI) -> Schedule:
    sheet = load_workbook(path, data_only=True).active  # ô công thức thì lấy kết quả
    schedule = Schedule(company, path.name, received)
    familiar = _familiar(sheet)
    schedule.read_by_ai = familiar is None
    head, fields, month_first, unsure = familiar or _ask_columns(sheet, path.name, ai)
    for i, name in fields.items():
        title = clean(sheet.cell(head, i).value)
        schedule.columns.append({"cot": title, "la": name, "chac_chan": i not in unsure})
        if i in unsure:
            schedule.note("", f"AI chưa chắc cột “{title}” có phải là {FIELDS[name]} không.")
    _read_rows(schedule, sheet, head, fields, month_first)
    if not schedule.tours:
        raise Stop(f"{path.name}: không đọc được đoàn nào, cần người mở file xem lại.")
    _fix_years(schedule)
    _check_order(schedule)
    _drop_twins(schedule)
    _set_month(schedule)
    return schedule


# Cột nào là gì


def _familiar(sheet) -> tuple[int, dict[int, str], bool, set[int]] | None:
    """Dòng tiêu đề, {cột: trường}, tháng có đứng trước ngày không, các cột chưa chắc. None nếu có cột lạ."""
    fields = {i: FAMILIAR.get(plain(cell.value)) for i, cell in enumerate(sheet[1], 1) if cell.value}
    if None in fields.values() or NEEDED - set(fields.values()):
        return None
    return 1, fields, False, set()


def _ask_columns(sheet, name: str, ai: AI) -> tuple[int, dict[int, str], bool, set[int]]:
    """Gửi AI tám dòng đầu của file. AI chỉ trả về bản đồ cột, code mới là người chép dữ liệu."""
    lines = []
    for row in sheet.iter_rows(min_row=1, max_row=8):
        cells = [f"{c.column_letter}: {_shown(c.value)}" for c in row if c.value is not None]
        lines.append(f"Dòng {row[0].row} | " + " | ".join(cells))
    letters = [c.column_letter for c in sheet[1]]
    schema = closed({
        "dong_tieu_de": {"type": "integer"},
        "thang_dung_truoc_ngay": {"type": "boolean"},
        "cot": {"type": "array", "items": closed({
            "cot": {"type": "string", "enum": letters},
            "truong": {"type": "string", "enum": list(FIELDS)},
            "chac_chan": {"type": "boolean"},
        })},
    })  # fmt: skip
    fields_text = "\n".join(f"- {key}: {meaning}" for key, meaning in FIELDS.items())
    answer = ai.ask("1-doc-cot", name, f"Các trường:\n{fields_text}\n\nFile {name}:\n" + "\n".join(lines), schema)
    head, month_first = answer["dong_tieu_de"], answer["thang_dung_truoc_ngay"]
    read = [(letters.index(item["cot"]) + 1, item["truong"]) for item in answer["cot"]]
    unsure = {letters.index(item["cot"]) + 1 for item in answer["cot"] if not item["chac_chan"]}
    wrong = _wrong_columns(sheet, head, month_first, read)
    if wrong:
        raise BadAnswer(f"1-doc-cot/{name}", f"{name}: {wrong}.")
    return head, dict(read), month_first, unsure


def _wrong_columns(sheet, head: int, month_first: bool, read: list[tuple[int, str]]) -> str:
    """Nhầm cột thì cả file chép sai mà nhìn vào khó thấy, nên phải dừng. Trả về chữ trống nếu dùng được."""
    single = [name for _, name in read if name not in MANY]
    missing = sorted(NEEDED - set(single))
    if missing:
        return f"AI không tìm ra cột {', '.join(FIELDS[name] for name in missing)}"
    if len(single) > len(set(single)):
        return "AI xếp hai cột vào cùng một trường"
    if any(name == "ngay" and read_date(sheet.cell(head, i).value, month_first, 2000) for i, name in read):
        return f"AI lấy dòng {head} làm dòng tiêu đề, nhưng dòng đó đã là dữ liệu"
    if sorted(i for i, _ in read) != [cell.column for cell in sheet[head] if cell.value is not None]:
        return "AI bỏ sót cột, hoặc nhầm dòng tiêu đề"
    return ""


def _shown(value) -> str:
    return f"{value:%d/%m/%Y} (ô kiểu ngày)" if isinstance(value, datetime) else clean(value)


# Từ dòng Excel thành đoàn


def _read_rows(schedule: Schedule, sheet, head: int, fields: dict[int, str], month_first: bool) -> None:
    """Dòng có số hoặc tên khác dòng trên là một đoàn mới, không thì là ngày tiếp theo của đoàn đang đọc."""
    titles = {i: clean(sheet.cell(head, i).value) for i in fields}
    date_column = next(i for i, name in fields.items() if name == "ngay")
    numbered = {"so_thu_tu", "ma_doan"} & set(fields.values())
    typed = Counter()  # số ngày gõ dạng chữ của từng đoàn
    for cells in sheet.iter_rows(min_row=head + 1):
        row = _read_cells(cells, fields, titles)
        if not any(row.values()):
            continue
        number, name = clean(row.get("ma_doan") or row.get("so_thu_tu")), clean(row["ten_doan"])
        last = schedule.tours[-1] if schedule.tours else None
        if last is None or (number and number != last.number) or (name and name != last.name):
            last = _new_tour(schedule, number, name, row)
            # Công ty báo hủy bằng cách tô xám cả đoàn và xóa số thứ tự, không ghi chữ nào
            grey = _grey(cells[date_column - 1])
            last.cancelled = grey and not number
            if numbered and grey == bool(number):
                schedule.ask(name, "Đoàn chỉ có một dấu hiệu hủy, tô xám hoặc mất số thứ tự: còn chạy hay đã hủy?")
        elif row.get("ghi_chu") and row["ghi_chu"] not in last.note:
            last.note = f"{last.note}. {row['ghi_chu']}" if last.note else row["ghi_chu"]
        day = read_date(row["ngay"], month_first, schedule.received.year)
        if day is None:
            schedule.ask(last.name, f"Không đọc được ngày “{clean(row['ngay'])}”.")
            continue
        typed[last.name] += isinstance(row["ngay"], str)
        flight = " - ".join(filter(None, (clean(row.get("chuyen_bay")), clean(row.get("gio_bay")))))
        pickup = " tại ".join(filter(None, (clean(row.get("gio_don")), clean(row.get("noi_don")))))
        guide = clean(row.get("huong_dan"))
        last.days.append(Day(day, clean(row["hanh_trinh"]), flight, clean(row.get("khach_san")), guide, pickup))
    schedule.tours = [tour for tour in schedule.tours if tour.days]
    if 0 in typed.values():  # cả file gõ chữ thì đó là kiểu của công ty, chỉ vài đoàn gõ chữ mới là chỗ lạ
        for tour, count in typed.items():
            if count:
                schedule.note(tour, f"{count} ngày gõ dạng chữ, đã đổi thành ngày thật.")
    for tour in schedule.tours:
        if tour.cancelled:
            schedule.ask(tour.name, "Đoàn tô xám và không có số thứ tự: hiểu là đã hủy.")


def _read_cells(cells: tuple, fields: dict[int, str], titles: dict[int, str]) -> dict:
    """Một dòng Excel thành {trường: giá trị}. Các cột ghi chú gộp làm một."""
    row = {name: None for name in fields.values()}
    notes = []
    for i, name in fields.items():
        value = cells[i - 1].value
        if name != "ghi_chu":
            row[name] = value if value is not None else row[name]
        elif value:  # giữ cả tên cột, vì "16h" đứng một mình thì không rõ nghĩa
            notes.append(clean(value) if plain(titles[i]) == "ghi chu" else f"{titles[i]}: {clean(value)}")
    if notes:
        row["ghi_chu"] = ". ".join(notes)
    return row


def _new_tour(schedule: Schedule, number: str, name: str, row: dict) -> Tour:
    pax, seats = first_number(row["so_khach"]), first_number(row["loai_xe"])
    tour = Tour(schedule.company, number, name, pax or 0, seats or 0, [], 0, clean(row.get("ghi_chu")))
    schedule.tours.append(tour)
    if not pax or not seats:
        schedule.ask(name, "Thiếu số khách hoặc loại xe.")
    elif not re.fullmatch(r"\d+( ?(khach|pax|nguoi))?", plain(row["so_khach"])):  # "2+1", "35 bé + các cô"
        schedule.ask(name, f"Số khách ghi “{clean(row['so_khach'])}”, chưa rõ tổng cộng mấy người.")
    return tour


def _grey(cell) -> bool:
    color = cell.fill.fgColor.rgb if cell.fill.fill_type else ""
    return isinstance(color, str) and color[2:4] == color[4:6] == color[6:8] and color[2:4] not in ("FF", "00", "")


# Kiểm và sửa


def _fix_years(schedule: Schedule) -> None:
    """27/03/2003 trong lịch nhận đầu năm 2030 là gõ nhầm năm. Đoàn chạy từ tháng 12 qua tháng 1 thì không phải."""
    year = Counter(day.date.year for tour in schedule.tours for day in tour.days).most_common(1)[0][0]
    for tour in schedule.tours:
        for day in tour.days:
            if day.date.year != year and abs(day.date - schedule.received.date()) > timedelta(days=180):
                wrong, day.date = day.date, day.date.replace(year=year)
                text = f"Ngày ghi {wrong:%d/%m/%Y}, các ngày khác đều là {year}: hiểu là {day.date:%d/%m/%Y}."
                schedule.ask(tour.name, text)


def _check_order(schedule: Schedule) -> None:
    """Trong một đoàn, ngày sau phải đứng sau ngày trước. Không thì là gõ nhầm ngày, hoặc dán cả khối hai lần."""
    for tour in schedule.tours:
        for before, after in pairwise(day.date for day in tour.days):
            if after <= before:
                schedule.ask(tour.name, f"Dòng ngày {short_date(after)} lại nằm sau dòng ngày {short_date(before)}.")


def _drop_twins(schedule: Schedule) -> None:
    """Một đoàn gửi hai lần trong cùng file. Cùng tên mà khác xe thì vẫn là hai đoàn, vì nhà đông có thể đi hai xe."""
    kept = {}
    for tour in list(schedule.tours):
        facts = (tour.name, tour.pax, tour.seats, tuple((day.date, day.route) for day in tour.days))
        if facts in kept:
            schedule.tours.remove(tour)
            text = f"Số {kept[facts].number} và số {tour.number} giống hệt nhau từ tên đến ngày: chỉ nhận một."
            schedule.ask(tour.name, text)
        kept.setdefault(facts, tour)


def _set_month(schedule: Schedule) -> None:
    month = Counter(tour.start.month for tour in schedule.tours).most_common(1)[0][0]
    for tour in schedule.tours:
        tour.month = month


# Câu hành trình là tuyến nào


def read_routes(schedules: list[Schedule], routes: dict[str, str], ai: AI) -> list[dict]:
    """AI đọc mỗi câu hành trình một lần và chọn mã trong bảng km. Trả về cả danh sách để người duyệt."""
    days = [day for schedule in schedules for tour in schedule.tours for day in tour.days]
    texts = sorted({day.route for day in days})
    schema = closed({"tuyen": {"type": "array", "items": closed({
        "so": {"type": "integer"},
        "ma": {"type": "array", "items": {"type": "string", "enum": list(routes)}},
        "san_bay": {"type": "string", "enum": ["don", "tien", "khong"]},
        "chac_chan": {"type": "boolean"},
    })}})  # fmt: skip
    table = "\n".join(f"- {code}: {name}" for code, name in routes.items())
    asked = "\n".join(f"{i}. {text}" for i, text in enumerate(texts, 1))
    answer = ai.ask("2-doc-tuyen", "thang", f"Bảng tuyến:\n{table}\n\nCác câu hành trình:\n{asked}", schema)
    if sorted(item["so"] for item in answer["tuyen"]) != list(range(1, len(texts) + 1)):
        raise BadAnswer("2-doc-tuyen/thang", "AI bỏ sót hoặc trả lời hai lần cho một câu hành trình.")
    read = {texts[item["so"] - 1]: item for item in answer["tuyen"]}
    for item in read.values():  # có tuyến sân bay mà không đón không tiễn, hay ngược lại, thì phải để người xem
        if any(code.startswith("SB") for code in item["ma"]) != (item["san_bay"] != "khong"):
            item["chac_chan"] = False
    for day in days:
        day.codes, day.airport = read[day.route]["ma"], read[day.route]["san_bay"].replace("khong", "")
    counts = Counter(day.route for day in days)
    return [{"cau": text, "so_lan": counts[text], **read[text]} for text in texts]


def check_flights(schedule: Schedule) -> None:
    """Ngày đón hay tiễn sân bay mà không có giờ bay thì không xếp xe chính xác được: phải hỏi."""
    for tour in schedule.tours:
        for day in tour.days:
            if day.airport and day.flight_time is None and not tour.cancelled:
                job = "đón" if day.airport == "don" else "tiễn"
                schedule.ask(tour.name, f"Ngày {short_date(day.date)} {job} sân bay nhưng chưa có chuyến bay.")


# Công ty gửi lại file


@dataclass
class Change:
    tour: str
    what: str
    old: str
    new: str


def compare(old: Schedule, new: Schedule) -> list[Change]:
    """Lần gửi sau khác lần gửi trước ở đâu. Đoàn được nhận ra bằng tên và ngày bắt đầu."""
    changes = []
    before = {(tour.name, tour.start): tour for tour in old.tours}
    for tour in new.tours:
        past = before.pop((tour.name, tour.start), None)
        if past is None:
            days = f"{short_date(tour.start)} đến {short_date(tour.end)}"
            changes.append(Change(tour.name, "Đoàn mới", "", f"{tour.pax} khách, xe {tour.seats}, {days}"))
            continue
        if tour.cancelled:
            tour.number = past.number  # giữ số cũ để tìm lại được trong booking
            if not past.cancelled:
                changes.append(Change(tour.name, "Hủy đoàn", f"số {past.number}", "tô xám, không còn số"))
            continue
        if past.cancelled:
            changes.append(Change(tour.name, "Chạy lại", "đã hủy", f"số {tour.number}"))
        for what, a, b in (("Số khách", past.pax, tour.pax), ("Loại xe", f"{past.seats} chỗ", f"{tour.seats} chỗ"),
                           ("Ghi chú", past.note, tour.note)):  # fmt: skip
            if a != b:
                changes.append(Change(tour.name, what, str(a), str(b)))
        past_days = {day.date: day for day in past.days}
        for day in tour.days:
            old_day = past_days.pop(day.date, None)
            if old_day is None:
                changes.append(Change(tour.name, "Thêm ngày", "", f"{short_date(day.date)}: {day.route}"))
                continue
            for what, a, b in (("Chuyến bay", old_day.flight, day.flight), ("Hành trình", old_day.route, day.route),
                               ("Khách sạn", old_day.hotel, day.hotel), ("Hướng dẫn", old_day.guide, day.guide),
                               ("Giờ và nơi đón", old_day.pickup, day.pickup)):  # fmt: skip
                if a != b:
                    changes.append(Change(tour.name, f"{what} ngày {short_date(day.date)}", a, b))
        for day in past_days.values():
            changes.append(Change(tour.name, "Bớt ngày", f"{short_date(day.date)}: {day.route}", ""))
    for tour in before.values():
        changes.append(Change(tour.name, "Không còn trong file", f"số {tour.number}", ""))
    return changes
