"""Chạy từ dòng lệnh.

python -m workflow                          chạy cả tháng bằng câu trả lời AI đã lưu, ghi file Excel vào ket-qua/
python -m workflow --hoi "Ai rảnh 22/3?"    hỏi số liệu trong tháng
python -m workflow --goi-ai                 câu nào chưa có thì hỏi AI thật, cần ANTHROPIC_API_KEY
"""

from __future__ import annotations

import argparse

from .ai import AI, ROOT
from .ask import ask
from .month import Month, run, write_files
from .text import money
from .tour import MAIN_PARTNER, Stop
from .web import write_page_data


def summary(month: Month) -> str:
    """Bảy dòng, mỗi bước một dòng."""
    new_columns = sum(schedule.read_by_ai for schedule in month.schedules)
    unsure = [route for route in month.routes if not route["chac_chan"]]
    changes = sum(len(schedule.changes) for schedule in month.schedules)
    asks = sum(len(email.asks) for email in month.emails)
    mistakes = sum(len(email.problems) for email in month.emails)
    running = [tour for tour in month.tours if not tour.cancelled]
    outside = [trip for trip in month.trips if (name := month.roster.plan.get(trip.id)) and not month.fleet[name].own]
    waiting = [trip for trip in month.trips if trip.id not in month.roster.plan]
    rounds = " → ".join(str(len(problems)) for problems in month.roster.rounds)
    main = [quote for quote in month.quotes if quote.tour.company == MAIN_PARTNER]
    owed = sum(settlement.to_pay for settlement in month.settlements)
    return "\n".join([
        f"1. Đọc lịch     {len(month.mails)} mail, {new_columns} file có cột lạ phải nhờ AI đọc, "
        f"{len(month.routes)} câu hành trình ({len(unsure)} câu AI chưa chắc)",
        f"                {changes} chỗ đổi trong bản gửi lại, {asks} chỗ cần hỏi, "
        f"AI soạn {len(month.emails)} email" + (f" ({mistakes} chỗ phải sửa trước khi gửi)" if mistakes else ""),
        f"2. Booking      {len(month.tours)} đoàn, {len(running)} đoàn chạy",
        f"3. Xếp tài xế   {len(month.trips)} chuyến, {len(outside)} chuyến thuê xe ngoài, {len(waiting)} chưa xếp. "
        f"Số lỗi code bắt được sau mỗi vòng AI: {rounds}",
        f"4. Điều xe      {len(set(month.roster.plan.values()))} tài xế có việc",
        f"5. Báo giá      {MAIN_PARTNER} {money(sum(quote.total for quote in main))}",
        f"6. Hóa đơn      {sum(1 for quote in main if not quote.tour.cancelled)} đoàn",
        f"7. Quyết toán   {len(month.settlements)} xe ngoài, còn trả {money(owed)}",
    ])  # fmt: skip


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m workflow", description="Điều hành xe một tháng cho Long Thịnh.")
    parser.add_argument("--hoi", metavar="CÂU", help="hỏi số liệu trong tháng")
    parser.add_argument("--goi-ai", action="store_true", help="hỏi AI thật khi chưa có câu trả lời đã lưu")
    options = parser.parse_args()
    ai = AI(live=options.goi_ai)
    try:
        month = run(ai)
        if options.hoi:
            answer = ask(options.hoi, month, ai)
            print(answer.text + (f"\n\nCâu truy vấn AI viết: {answer.sql}" if answer.sql else ""))
            return
        print(summary(month))
        for path in [*write_files(month, ROOT / "ket-qua"), write_page_data(month, ai, ROOT / "web" / "data.js")]:
            print(f"   đã ghi {path.parent.name}/{path.name}")
    except Stop as reason:
        raise SystemExit(str(reason)) from None


if __name__ == "__main__":
    main()
