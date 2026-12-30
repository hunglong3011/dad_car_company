"""Kiểm bước 4 và 7: sheet và tin nhắn cho tài xế, tiền trả xe ngoài."""

from datetime import date

import pytest
from openpyxl import load_workbook

from workflow.step4_dispatch import message, work_days, write_dispatch
from workflow.step7_settlement import settle, write_settlement
from workflow.tables import Driver, Prices
from workflow.tour import MAIN_PARTNER, Day, Stop, Tour

LAP = Driver("LẬP", 16, True, "00X-10011", days_off=[date(2030, 3, 20), date(2030, 3, 21)])
NHAM = Driver("NHÂM 7C", 7, False, "00Y-20011", hire_price=7200, advance=1_500_000)
FLEET = {"LẬP": LAP, "NHÂM 7C": NHAM}
PRICES = Prices({"SB": "SÂN BAY", "BT-CT": "BEN TRE - CAN THO"}, {"SB": 30, "BT-CT": 210}, {}, {}, 0, 0, {})


def tour(number: str, first: int, note: str = "") -> Tour:
    """Ba ngày: đón ở sân bay, đi Cần Thơ, tiễn ra sân bay."""
    days = [
        Day(date(2030, 3, first), "Sài Gòn - Đến", "XX318 - 09h55", "HẺM NHỎ", "N/A", codes=["SB"], airport="don"),
        Day(date(2030, 3, first + 1), "Sài Gòn - Bến Tre - Cần Thơ", "", "BẾN ĐÒ", "Ngân Hà", codes=["BT-CT"]),
        Day(date(2030, 3, first + 2), "Sài Gòn - Bay về", "20h50 - XX761", codes=["SB"], airport="tien"),
    ]
    return Tour(MAIN_PARTNER, number, f"Đoàn {number}", 2, 7, days, 3, note)


def test_message():
    text = message(LAP, tour("1", 5, note="Khách ăn chay").trips)
    assert text.split("\n") == [
        "Chào LẬP, lịch chạy tháng 3 có 1 chuyến:",
        "",
        "VELUNA 1/3, Đoàn 1, 2 khách, 05/03 đến 07/03",
        "Lưu ý: Khách ăn chay",
        "05/03: Sài Gòn - Đến, đón chuyến XX318 lúc 09h55",
        "06/03: Sài Gòn - Bến Tre - Cần Thơ, đón tại HẺM NHỎ, hướng dẫn Ngân Hà",  # khách sạn của đêm trước
        "07/03: Sài Gòn - Bay về, tiễn chuyến XX761 lúc 20h50, đón tại BẾN ĐÒ",
        "",
        "Có gì chưa rõ thì gọi lại nhé.",
    ]


def test_sheets(tmp_path):
    first, second, third = tour("1", 5), tour("2", 7), tour("3", 12)
    trips = [*second.trips, *first.trips, *third.trips]
    path = write_dispatch(trips, {"VELUNA 1/3": "LẬP", "VELUNA 2/3": "LẬP"}, FLEET, tmp_path / "dieu-xe.xlsx")
    book = load_workbook(path)
    assert book.sheetnames == [
        "CHƯA XẾP",
        "LẬP",
    ]  # đoàn chưa ai chạy đứng đầu file, người không có chuyến thì không có sheet
    rows = [[cell.value for cell in row] for row in book["LẬP"].iter_rows(min_row=2)]
    assert [row[0] for row in rows if row[0]] == ["VELUNA 1/3", "VELUNA 2/3", "Tháng 3 làm 5 ngày"]
    assert rows[2][5] == "Sài Gòn - Bay về XX761 lúc 20h50 + Đón Đoàn 2"  # ngày 7 có hai việc
    assert rows[-1][5] == "LẬP XIN NGHỈ 20/03 đến 21/03"
    assert work_days([*first.trips, *second.trips]) == 5  # ngày 7 chỉ tính một


def test_settlement(tmp_path):
    trips = [*tour("1", 5).trips, *tour("2", 12).trips]
    plan = {"VELUNA 1/3": "LẬP", "VELUNA 2/3": "NHÂM 7C"}
    (result,) = settle(trips, plan, FLEET, PRICES)  # xe nhà không có trong quyết toán
    # 30 + 210 + 30 = 270 km x 7.200 = 1.944.000, trừ 1.500.000 đã ứng
    assert (result.km, result.hire, result.to_pay) == (270, 1_944_000, 444_000)
    sheet = load_workbook(write_settlement([result], tmp_path / "quyet-toan.xlsx"), data_only=True)["NHÂM 7C"]
    assert [row[5] for row in sheet.values][1:] == [1_944_000, 1_944_000, 1_500_000, 444_000]


def test_no_hire_price_stops():
    fleet = {"BÍNH 7C": Driver("BÍNH 7C", 7, False, "")}
    with pytest.raises(Stop, match="chưa có giá thuê"):
        settle(tour("1", 5).trips, {"VELUNA 1/3": "BÍNH 7C"}, fleet, PRICES)
