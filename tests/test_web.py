"""Kiểm dữ liệu của trang demo: phải đúng với kết quả đang chạy ra, và khớp với các file Excel."""

import json
from pathlib import Path

import pytest

from workflow.ai import AI
from workflow.month import run
from workflow.web import write_page_data

WEB = Path(__file__).resolve().parent.parent / "web"


@pytest.fixture(scope="module")
def page():
    text = (WEB / "data.js").read_text(encoding="utf-8")
    return json.loads(text.removeprefix("const THANG = ").rstrip(";\n"))


def test_page_data_is_current(tmp_path):
    """Sửa code hay dữ liệu mà quên chạy lại python -m workflow thì trang demo sẽ hiện số cũ."""
    fresh = write_page_data(run(AI()), AI(), tmp_path / "data.js")
    assert fresh.read_text(encoding="utf-8") == (WEB / "data.js").read_text(encoding="utf-8")


def test_page_shows_the_same_totals(page):
    main = [quote for quote in page["bao_gia"] if quote["cong_ty"] == "VELUNA TRAVEL"]
    assert sum(quote["tien"] for quote in main) == 177_211_955
    assert all(sum(line["tien"] for line in quote["dong"]) == quote["tien"] for quote in page["bao_gia"])
    assert sum(item["con_tra"] for item in page["quyet_toan"]) == 10_318_500
    assert len(page["chuyen"]) == 48 and all(trip["tai_xe"] and trip["ly_do"] for trip in page["chuyen"])
