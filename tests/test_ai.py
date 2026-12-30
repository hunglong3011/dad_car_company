"""Kiểm phần nói chuyện với AI: câu trả lời đã lưu, ô hỏi đáp, và bảng điểm trong docs."""

import json
import sqlite3
from pathlib import Path

import pytest

from evaluation.__main__ import KEY, table
from workflow import ai as ai_module
from workflow.ai import AI, MODELS, closed
from workflow.ask import ask, select
from workflow.month import run
from workflow.tour import Stop

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def month():
    return run(AI())


class Called(AI):
    """AI "gọi thật" mà không ra mạng: đếm số lần hỏi và trả về một câu cố định."""

    calls = 0

    def _call(self, model, system, data, schema):
        self.calls += 1
        return {"tra_loi_duoc": False, "sql": "", "cau_tra_loi": f"Câu trả lời số {self.calls}"}


def test_answers_are_saved_and_reused(tmp_path, monkeypatch):
    monkeypatch.setattr(ai_module, "ANSWERS", tmp_path)
    live, schema = Called(live=True), closed({"cau_tra_loi": {"type": "string"}})
    first = live.ask("5-hoi-dap", "câu thử", "dữ liệu A", schema)
    assert live.ask("5-hoi-dap", "câu thử", "dữ liệu A", schema) == first
    assert live.calls == 1  # lần hai đọc lại, không hỏi thêm
    assert AI().ask("5-hoi-dap", "câu thử", "dữ liệu A", schema) == first  # không có key vẫn đọc được
    with pytest.raises(Stop):  # dữ liệu đổi thì câu trả lời cũ không được dùng nữa
        AI().ask("5-hoi-dap", "câu thử", "dữ liệu B", schema)


class Watched(AI):
    """AI thường, có ghi lại những câu đã hỏi."""

    def ask(self, task, name, data, schema):
        self.used = {*getattr(self, "used", ()), f"{task}/{name}"}
        return super().ask(task, name, data, schema)


@pytest.mark.parametrize("path", sorted((ROOT / "ai-tra-loi").glob("*.json")), ids=lambda path: path.stem)
def test_saved_answers_match_current_questions(path):
    """Câu nào trong ai-tra-loi cũng phải khớp đề bài và dữ liệu đang có, không thừa câu nào."""
    ai = Watched(models=dict.fromkeys(MODELS, path.stem))
    result = run(ai)
    for question in KEY["hoi_dap"]:
        ask(question, result, ai)
    assert ai.used == set(json.loads(path.read_text(encoding="utf-8")))


def test_question_box(month):
    total = ask("Tổng báo giá của Veluna là bao nhiêu?", month, AI())
    assert "177.211.955" in total.text  # con số do code điền, khớp file báo giá
    missing = ask("Tháng 2 chạy được bao nhiêu km?", month, AI())
    assert missing.sql == "" and "{ket_qua}" not in missing.text


def test_question_box_only_reads(month):
    for sql in ("DELETE FROM doan", "ATTACH DATABASE 'x.db' AS x", "WITH a AS (SELECT 1) DELETE FROM doan"):
        with pytest.raises(sqlite3.OperationalError):
            select(sql, month)


@pytest.mark.parametrize(
    ("sql", "text", "shown"),
    [
        ("SELECT cot_la FROM doan", "Kết quả: {ket_qua}", "AI viết câu truy vấn không chạy được"),
        ('SELECT SUM("cot_la") FROM doan', "Kết quả: {ket_qua}", "AI viết câu truy vấn không chạy được"),
        ("SELECT COUNT(*) FROM doan", "Tháng này có 47 đoàn.", "AI tự viết kết quả"),  # đúng số cũng không nhận
        ("SELECT COUNT(*) FROM doan", "Có {ket_qua} đoàn, hơn tháng trước 5 đoàn.", "AI tự viết kết quả"),
    ],
)
def test_bad_answers_give_no_number(month, sql, text, shown):
    class Bad:
        def ask(self, *question):
            return {"tra_loi_duoc": True, "sql": sql, "cau_tra_loi": text}

    assert ask("câu thử", month, Bad()).text.startswith(shown)


def test_scores_in_docs_are_current():
    assert table() in (ROOT / "docs" / "danh-gia-ai.md").read_text(encoding="utf-8")
