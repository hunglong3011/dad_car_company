"""Kiểm tiền của báo giá và bảng xuất hóa đơn bằng các đoàn nhỏ, tính tay lại được."""

from datetime import date

import pytest
from openpyxl import load_workbook

from workflow.excel import GREY
from workflow.step5_quote import Quote, quote, write_quotes
from workflow.step6_invoice import invoice_text, write_invoices
from workflow.tables import Driver, Prices
from workflow.tour import MAIN_PARTNER, Day, Stop, Tour

PRICES = Prices(
    routes={},
    km={"SB": 30, "BT-CT": 210, "CT-SG": 185, "CT-RG": 135, "MN": 220},
    main={7: 8400, 16: 10300},
    others={7: 8900, 16: 11200},
    fuel=0.03,
    water=9000,
    toll={7: 120000, 16: 155000},
)
HOACH = Driver("HOẠCH", 16, True, "00X-10033")
DOANH = Driver("DOANH", 16, True, "00X-10055")
FLEET = {"HOẠCH": HOACH, "DOANH": DOANH}

# {ngày trong tháng 3: các mã tuyến}. Ngày không có mã là ngày khách không dùng xe
MUI_NE = {4: ["MN"], 5: [], 6: ["MN"], 7: ["SB"]}
MEKONG = {10: ["SB"], 11: ["BT-CT"], 12: ["CT-SG", "SB"]}
WITH_PAUSE = {2: ["SB"], 3: ["BT-CT"], 4: ["CT-RG"], 8: ["SB"], 9: ["SB"]}


def priced(days: dict[int, list[str]], seats: int, pax: int, company=MAIN_PARTNER, cancelled=False) -> Quote:
    rows = [Day(date(2030, 3, day), f"Hành trình ngày {day}", codes=codes) for day, codes in days.items()]
    return quote(Tour(company, "5", "Đoàn thử", pax, seats, rows, 3, cancelled=cancelled), PRICES)


# Báo giá


def test_16_seats_to_mui_ne():
    result = priced(MUI_NE, seats=16, pax=3)
    assert [line.km for line in result.lines[:4]] == [220, 0, 220, 30]
    assert result.lines[4].text == "Công ty hỗ trợ nhiên liệu 3% x 470km = 14,1km"
    assert [line.toll for line in result.lines] == [155000, 0, 155000, 0, 0]  # đúng hai ngày chạy Mũi Né
    assert [line.water for line in result.lines] == [0, 0, 0, 81000, 0]  # 9.000 x 3 khách x 3 ngày có xe
    # 470 + 14,1 = 484,1 km x 10.300 = 4.986.230, cộng nước 81.000, cộng cao tốc 310.000
    assert round(result.total) == 5_377_230


def test_7_seats():
    result = priced(MEKONG, seats=7, pax=2)
    assert [line.km for line in result.lines] == [30, 210, 215]  # ngày cuối có hai việc, và không có dòng nhiên liệu
    # 455 km x 8.400 = 3.822.000, cộng nước 9.000 x 2 khách x 3 ngày = 54.000
    assert result.total == 3_876_000


def test_odd_km_is_not_rounded():
    result = priced(WITH_PAUSE, seats=16, pax=5)
    # 435 + 13,05 = 448,05 km x 10.300 = 4.614.915, cộng nước 225.000. Làm tròn 13,05 thành 13,1 là lệch 515 đồng
    assert round(result.total) == 4_839_915


def test_free_day_costs_nothing():
    without = {day: codes for day, codes in MUI_NE.items() if codes}
    assert priced(MUI_NE, seats=16, pax=3).lines[1].total == 0
    assert priced(MUI_NE, seats=16, pax=3).total == priced(without, seats=16, pax=3).total


def test_cancelled_tour():
    result = priced(MUI_NE, seats=16, pax=3, cancelled=True)
    assert len(result.lines) == 4  # vẫn đủ bốn ngày, không có dòng nhiên liệu
    assert all(line.km == 0 and line.total == 0 for line in result.lines)


def test_other_company_pays_only_km():
    result = priced(MUI_NE, seats=16, pax=3, company="OLIVIN TOURS")
    assert (result.water, result.toll, result.fuel_km) == (0, 0, 0)
    assert result.total == 470 * 11200


def test_unknown_vehicle_stops_instead_of_costing_nothing():
    with pytest.raises(Stop, match="29 chỗ"):
        priced(MEKONG, seats=29, pax=20)


def test_quote_file(tmp_path):
    quotes = [
        priced(MUI_NE, seats=16, pax=3),  # dòng 2 đến 6
        priced(MEKONG, seats=7, pax=2, cancelled=True),  # dòng 7 đến 9
        priced(MEKONG, seats=7, pax=2),  # dòng 10 đến 12
        priced(MEKONG, seats=7, pax=2, company="OLIVIN TOURS"),
        priced(MEKONG, seats=16, pax=6, company="KITE & RIVER"),
    ]
    path = write_quotes(quotes, tmp_path / "bao-gia.xlsx")
    formulas, results = load_workbook(path), load_workbook(path, data_only=True)

    sheet, shown = formulas[MAIN_PARTNER], results[MAIN_PARTNER]
    assert sheet["K2"].value == '=_xlfn.IFS(LEFT(I2, 1)="7", 8400, LEFT(I2, 2)="16", 10300, TRUE, 0)'
    assert (sheet["M2"].value, sheet["M13"].value) == ("=J2*K2+L2", "=SUM(M2:M12)")
    assert [sheet[cell].number_format for cell in ("L2", "L5")] == ["[Red]#,##0", "#,##0"]  # cao tốc đỏ, nước thì không
    assert sheet["A7"].fill.fgColor.rgb == f"FF{GREY}"
    for row in range(2, 13):  # số ghi sẵn trong ô phải đúng bằng số Excel sẽ tính ra
        km, price, extra, total = (shown.cell(row, column).value or 0 for column in (10, 11, 12, 13))
        assert total == pytest.approx(km * price + extra, abs=0.01)
    assert round(shown["M13"].value) == 5_377_230 + 3_876_000

    others = results["CÔNG TY KHÁC"]
    totals = [(row[0], row[9]) for row in others.values if row[8] == "TỔNG"]
    assert totals == [("OLIVIN TOURS", 455 * 8900), ("KITE & RIVER", 455 * 11200)]


# Bảng xuất hóa đơn


def test_invoice_text():
    assert invoice_text(priced(MUI_NE, seats=16, pax=3), {"VELUNA 5/3": "DOANH"}, FLEET).split("\n") == [
        "Xe 16s: 484,1km x 10.300 đ = 4.986.230 đ",
        "Suối = 81.000 đ",
        "Cao tốc = 310.000 đ",
        "Tổng cộng = 5.377.230 đ",
        "XE DOANH : 00X-10055 8/3",
    ]


def money_cell(tmp_path, plan: dict[str, str]) -> str:
    """Ô tiền của đoàn nghỉ xe giữa chừng, tức là đoàn có hai chuyến."""
    path = write_invoices([priced(WITH_PAUSE, seats=16, pax=5)], plan, FLEET, tmp_path / "hoa-don.xlsx")
    return load_workbook(path).active["J2"].value


def test_invoice_names_every_driver(tmp_path):
    first, second = "VELUNA 5/3", "VELUNA 5/3 (tiếp)"
    two = money_cell(tmp_path, {first: "HOẠCH", second: "DOANH"})
    assert two.endswith("\nXE HOẠCH : 00X-10033 10/3\nXE DOANH : 00X-10055 10/3")
    assert money_cell(tmp_path, {first: "DOANH", second: "DOANH"}).count("XE DOANH") == 1
    assert money_cell(tmp_path, {first: "HOẠCH"}).endswith("\nXE HOẠCH : 00X-10033 10/3\nXE CHƯA XẾP")


def test_invoice_file(tmp_path):
    quotes = [
        priced(MUI_NE, seats=16, pax=3),  # dòng 2 đến 6
        priced(MEKONG, seats=7, pax=2, cancelled=True),  # dòng 7 đến 9
        priced(MEKONG, seats=7, pax=2, company="OLIVIN TOURS"),  # không vào bảng này
        priced({15: ["SB"]}, seats=7, pax=1),  # dòng 10
    ]
    sheet = load_workbook(write_invoices(quotes, {"VELUNA 5/3": "DOANH"}, FLEET, tmp_path / "hoa-don.xlsx")).active
    assert sheet.max_row == 10
    assert {str(cells) for cells in sheet.merged_cells.ranges} == {"J2:L5", "J10:L10"}
    assert [sheet[f"F{row}"].value for row in (2, 3, 7)] == [
        "Hành trình ngày 4 220km",
        "Hành trình ngày 5",
        "Hành trình ngày 10",  # đoàn hủy không ghi km
    ]
    assert (sheet["I2"].value, sheet["J7"].value, sheet["J7"].fill.fgColor.rgb) == ("Car 16s", None, f"FF{GREY}")
    assert sheet.row_dimensions[10].height >= 4 * 15  # đoàn một ngày vẫn đủ chỗ cho bốn dòng chữ
