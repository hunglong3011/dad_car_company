"""So file code ghi ra với bộ file làm tay của cùng tháng đó.

Bộ file làm tay (dữ liệu giả) có cài sẵn 11 lỗi dễ gặp khi gõ và chép. Quy trình chạy đúng thì hai bên
chỉ được khác nhau ở những chỗ đó. Chỉ so các đoàn VELUNA, vì các công ty khác đã đổi sang mẫu file riêng.
"""

import json
import re
from datetime import date, datetime

import pytest
from openpyxl import load_workbook

from workflow.ai import AI
from workflow.month import DATA, run, write_files
from workflow.tour import MAIN_PARTNER

HAND_MADE = DATA / "file-lam-tay"
KEY = json.loads((HAND_MADE / "dap-an.json").read_text(encoding="utf-8"))  # {mã đoàn: km, tiền, tài xế đúng ra phải có}


@pytest.fixture(scope="module")
def month():
    return run(AI())


@pytest.fixture(scope="module")
def files(month, tmp_path_factory):
    """Năm file Excel, nhưng tài xế lấy theo file làm tay: hai người có thể xếp xe khác nhau mà đều đúng."""
    for label, tour in KEY.items():
        for i, driver in enumerate(tour["tai_xe"]):
            month.roster.plan[label + (" (tiếp)" if i else "")] = driver
    return {path.name: path for path in write_files(month, tmp_path_factory.mktemp("ket-qua"))}


def test_every_tour_costs_what_the_key_says(month):
    for quote in month.quotes:
        if quote.tour.company == MAIN_PARTNER and quote.tour.number:
            facts = (quote.km, round(quote.fuel_km, 2), quote.water, quote.toll, round(quote.total))
            tour = KEY[quote.tour.label]
            assert facts == (tour["km"], tour["km_nhien_lieu"], tour["nuoc_suoi"], tour["cao_toc"], tour["tien"])
    assert sum(tour["tien"] for tour in KEY.values()) == 177_211_955


def value(cell):
    found = cell.value
    if isinstance(found, datetime):
        return found.date()
    return " ".join(found.split()) if isinstance(found, str) else found


def booking_blocks(path) -> dict[tuple[str, int], list]:
    """{(nhãn đoàn, khối thứ mấy): các dòng}. Đoàn quay lại sau khi nghỉ xe có hai khối cùng nhãn."""
    blocks = {}
    for sheet in load_workbook(path).worksheets:
        current = None
        for row in sheet.iter_rows(min_row=2, max_col=10):
            label = value(row[1])
            if value(row[5]) is None:  # dòng không có ngày là dòng ghi chú hoặc dòng trống giữa hai khối
                current = None
            elif current is None:
                times = sum(1 for known, _ in blocks if known == label)
                current = blocks.setdefault((label, times), []) if label.startswith("VELUNA") else []
            if current is not None:
                current.append(row)
    return blocks


def test_booking(files):
    hand, code = booking_blocks(HAND_MADE / "booking.xlsx"), booking_blocks(files["1-booking.xlsx"])
    assert hand.keys() == code.keys() and len(hand) == 42
    different = {}
    for label, rows in hand.items():
        for hand_row, code_row in zip(rows, code[label], strict=True):
            for column in (2, 3, 4, 5, 7, 8, 9):  # tên đoàn, số khách, xe, ngày, tài xế, khách sạn, hướng dẫn
                if value(hand_row[column]) != value(code_row[column]):
                    different[hand_row[column].coordinate] = (value(hand_row[column]), value(code_row[column]))
    assert different == {
        "C74": ("Frau Gudrun OSTERKEMP", "Frau Gudrun OSTERKAMP"),  # gõ sai tên khách
        "F85": (date(2030, 3, 11), date(2030, 3, 12)),  # gõ hai dòng cùng một ngày
        "D173": (5, 4),  # công ty báo bớt một khách mà quên sửa
        "H193": ("LẬP", "DOANH"),  # ghi LẬP trong khi LẬP đang chạy đoàn khác
    }


def test_quote(files):
    hand = load_workbook(HAND_MADE / "bao-gia.xlsx", data_only=True).active
    code = load_workbook(files["3-bao-gia.xlsx"], data_only=True)[MAIN_PARTNER]
    different = {
        f"{column}{row}": (value(hand[f"{column}{row}"]), value(code[f"{column}{row}"]))
        for row in range(2, 197)
        for column in "BDEIJL"  # ngày, tên đoàn, số khách, xe, km, tiền nước và cao tốc
        if (value(hand[f"{column}{row}"]) or None) != value(code[f"{column}{row}"])
    }
    assert different == {
        "I40": ("Car 7s", "7s"),  # chữ lạ làm công thức không tìm ra đơn giá, cả dòng thành 0 đồng
        "J92": (30, None),  # đoàn đã hủy mà vẫn tính km và tiền nước
        "J93": (210, None),
        "J94": (185, None),
        "J95": (30, None),
        "L95": (72000, None),
        "J162": (21, 210),  # gõ thiếu một số
    }
    assert hand["M207"].value == 176_727_410  # công thức tổng bỏ sót mấy dòng cuối
    assert round(code["M197"].value) == 177_211_955


def test_invoice(files):
    hand = load_workbook(HAND_MADE / "xuat-hoa-don.xlsx").active
    code = load_workbook(files["4-xuat-hoa-don.xlsx"]).active
    different = {}
    for row in range(2, 197):
        texts = [(value(sheet[f"J{row}"]) or "").removeprefix("HỦY") for sheet in (hand, code)]
        numbers = [re.findall(r"\d+", re.sub("[.,]", "", text)) for text in texts]  # file tay viết lẫn 1.000 và 1,000
        if numbers[0] != numbers[1] and texts[1]:
            different[f"J{row}"] = [sorted(set(a) - set(b)) for a, b in (numbers, reversed(numbers))]
    assert different == {
        "J2": [["7200"], ["72000"]],  # thiếu một số 0 ở tiền nước
        "J13": [[], ["10055"]],  # đoàn quay lại có hai tài xế, file tay chỉ ghi một. Không phải lỗi cài sẵn
        "J24": [["5067230"], ["5377230"]],  # quên cộng cao tốc
        "J82": [["10011"], ["10055"]],  # ghi biển số xe của người khác
    }
