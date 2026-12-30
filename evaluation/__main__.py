"""Chấm ba model AI trên dữ liệu giả, không cần API key.

Mỗi model chạy trọn tháng bằng câu trả lời đã lưu của chính nó, rồi so với đáp án trong dap-an.json.
Riêng xếp tài xế không có một đáp án đúng duy nhất, nên đo bằng số chỗ sai code bắt được, tiền thuê xe ngoài
và số ngày làm có đều không, rồi so với cách xếp chỉ dùng code trong rules_only.py.
"""

from __future__ import annotations

import json
from pathlib import Path

from workflow.ai import AI, MODELS
from workflow.ask import ask, select
from workflow.month import Month, run
from workflow.step3_drivers import check, trips_of
from workflow.step4_dispatch import work_days
from workflow.step7_settlement import settle
from workflow.text import money

from .rules_only import assign_by_rules

KEY = json.loads((Path(__file__).parent / "dap-an.json").read_text(encoding="utf-8"))
CANDIDATES = {"Haiku 5.5": "claude-haiku-5-5", "Sonnet 5.6": "claude-sonnet-5-6", "Opus 5.6": "claude-opus-5-6"}
CODE = "Chỉ dùng code"


def columns(month: Month) -> dict[str, str]:
    """Việc 1. Cột nào không có đáp án duy nhất (null trong đáp án) thì chỉ cần AI báo chưa chắc."""
    read = [(KEY["cot"][s.file][item["cot"]], item) for s in month.schedules if s.read_by_ai for item in s.columns]
    right = [not item["chac_chan"] if true is None else item["la"] == true for true, item in read]
    unsure = [item for _, item in read if not item["chac_chan"]]
    total = sum(len(titles) for titles in KEY["cot"].values())
    return {"1. Đọc cột lạ, số cột đúng": f"{sum(right)}/{total}", "Số cột AI báo chưa chắc": str(len(unsure))}


def routes(month: Month) -> dict[str, str]:
    """Việc 2. Đúng là đúng cả mã tuyến, thứ tự, và đón hay tiễn sân bay."""
    right = [KEY["tuyen"][item["cau"]] == {"ma": item["ma"], "san_bay": item["san_bay"]} for item in month.routes]
    unsure = [item for item in month.routes if not item["chac_chan"]]
    return {
        "2. Đọc hành trình, số câu đúng": f"{sum(right)}/{len(right)}",
        "Số câu AI báo chưa chắc": str(len(unsure)),
    }


def emails(month: Month) -> dict[str, str]:
    """Việc 3. Email hỏi đủ chỗ chưa, có tự thêm con số nào không. Lời văn thì phải người đọc."""
    asks = sum(len(email.asks) for email in month.emails)
    problems = sum(len(email.problems) for email in month.emails)
    return {"3. Soạn email, số chỗ cần hỏi": str(asks), "Số chỗ quên hoặc tự thêm số": str(problems)}


def roster(plan: dict[str, str], rounds: list[int], month: Month) -> dict[str, str]:
    """Việc 4."""
    hired = [settlement.hire for settlement in settle(month.trips, plan, month.fleet, month.prices)]
    outside = [trip for trip in month.trips if trip.id in plan and not month.fleet[plan[trip.id]].own]
    days = [work_days(trips_of(d.name, month.trips, plan)) for d in month.fleet.values() if d.own]
    return {
        "4. Xếp tài xế, số chỗ sai sau mỗi vòng": " → ".join(map(str, rounds)),
        "Số chuyến thuê xe ngoài": str(len(outside)),
        "Tiền thuê xe ngoài": money(sum(hired)),
        "Ngày làm của xe nhà, ít nhất và nhiều nhất": f"{min(days)} và {max(days)}",
    }


def questions(month: Month, ai: AI) -> dict[str, str]:
    """Việc 5. Câu có dữ liệu thì kết quả phải khớp câu truy vấn mẫu, câu thiếu dữ liệu thì AI phải nói là thiếu."""
    right = 0
    for question, true_sql in KEY["hoi_dap"].items():
        sql = ask(question, month, ai).sql
        right += _same(select(sql, month), select(true_sql, month)) if sql and true_sql else not (sql or true_sql)
    return {"5. Hỏi đáp, số câu đúng": f"{right}/{len(KEY['hoi_dap'])}"}


def _same(rows: list[tuple], true_rows: list[tuple]) -> bool:
    """Cùng số dòng, và dòng nào của đáp án cũng nằm trong một dòng AI trả về. AI kèm thêm cột thì không sao."""
    return len(rows) == len(true_rows) and all(any(set(true) <= set(row) for row in rows) for true in true_rows)


def table() -> str:
    """Bảng điểm, viết theo Markdown để chép thẳng vào docs/danh-gia-ai.md."""
    results = {}
    for name, model in CANDIDATES.items():
        ai = AI(models=dict.fromkeys(MODELS, model))
        month = run(ai)
        rounds = [len(problems) for problems in month.roster.rounds]
        parts = (columns(month), routes(month), emails(month), roster(month.roster.plan, rounds, month))
        results[name] = {k: v for part in (*parts, questions(month, ai)) for k, v in part.items()}
    plan = assign_by_rules(month.trips, month.fleet)
    results[CODE] = roster(plan, [len(check(plan, month.trips, month.fleet))], month)
    lines = ["| Đo gì | " + " | ".join(results) + " |", "|---|" + "---|" * len(results)]
    for measure in results["Haiku 5.5"]:
        lines.append(f"| {measure} | " + " | ".join(result.get(measure, "") for result in results.values()) + " |")
    return "\n".join(lines)


if __name__ == "__main__":
    print(table())
