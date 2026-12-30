"""Bước 1, phần hỏi lại. AI soạn email hỏi công ty những chỗ chưa rõ trong file lịch.

Code đã dò ra các chỗ lạ khi đọc file, AI chỉ viết thành lời cho lịch sự và dễ hiểu.
Email luôn để ba đọc rồi tự gửi. Code dò trước hai lỗi AI dễ mắc khi viết: hỏi sót một chỗ, và tự thêm con số.
"""

from __future__ import annotations

from dataclasses import dataclass

from .ai import AI, closed
from .step1_schedule import Schedule
from .text import numbers_in


@dataclass
class Email:
    company: str
    to: str
    subject: str
    body: str
    asks: list[str]  # các chỗ cần hỏi, đúng thứ tự đã đưa cho AI
    problems: list[str]  # chỗ code thấy chưa ổn, ba cần sửa trước khi gửi


def write_email(schedule: Schedule, to: str, ai: AI) -> Email | None:
    """Không có gì phải hỏi thì không có email."""
    issues = [issue for issue in schedule.issues if issue.ask]
    if not issues:
        return None
    asks = [f"Đoàn {issue.tour}: {issue.text}" for issue in issues]
    data = (
        f"Người nhận: {to}\nCông ty: {schedule.company}\nLịch xe tháng {schedule.tours[0].month}\n\nChỗ cần hỏi:\n"
        + "\n".join(f"{i}. {ask}" for i, ask in enumerate(asks, 1))
    )
    schema = closed({
        "tieu_de": {"type": "string"},
        "noi_dung": {"type": "string"},
        "da_hoi": {"type": "array", "items": {"type": "integer"}},
    })  # fmt: skip
    answer = ai.ask("3-viet-email", schedule.file, data, schema)
    subject, body = answer["tieu_de"], answer["noi_dung"]
    problems = []
    for i, issue in enumerate(issues, 1):  # hỏi đủ là có tên đoàn và mọi ngày, mọi số của chỗ cần hỏi
        if i not in answer["da_hoi"] or issue.tour not in body or numbers_in(issue.text) - numbers_in(body):
            problems.append(f"Email chưa hỏi đủ về đoàn {issue.tour}.")
    for number in sorted(numbers_in(f"{subject} {body}") - numbers_in(data)):
        problems.append(f"Email có số {number} không nằm trong file của công ty.")
    return Email(schedule.company, to, subject, body, asks, problems)
