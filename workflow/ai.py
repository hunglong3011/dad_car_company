"""Nơi duy nhất trong dự án nói chuyện với AI.

Mỗi câu hỏi gồm: đề bài trong prompts/, dữ liệu của câu đó, và khuôn JSON mà câu trả lời phải theo.
Câu trả lời được lưu vào ai-tra-loi/<model>.json, nên cùng một câu hỏi thì không phải hỏi (và trả tiền) lần hai.
Bản demo chỉ đọc lại các câu đã lưu. Thêm --goi-ai và có API key thì câu nào chưa có sẽ được hỏi thật.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .tour import Stop

ROOT = Path(__file__).resolve().parent.parent
PROMPTS = ROOT / "prompts"
ANSWERS = ROOT / "ai-tra-loi"

# Model dùng cho từng việc: model rẻ nhất đạt yêu cầu khi chấm (xem docs/danh-gia-ai.md)
MODELS = {
    "1-doc-cot": "claude-haiku-5-5",
    "2-doc-tuyen": "claude-haiku-5-5",
    "3-viet-email": "claude-haiku-5-5",
    "4-xep-tai-xe": "claude-sonnet-5-6",
    "5-hoi-dap": "claude-haiku-5-5",
}


class BadAnswer(Stop):
    """AI trả lời đúng khuôn mà không dùng được, ví dụ bỏ sót một câu hành trình."""

    def __init__(self, question: str, why: str):
        # Câu trả lời đã được lưu, chưa xóa đi thì lần sau vẫn đọc lại đúng câu hỏng này
        super().__init__(f"{why} Muốn AI trả lời lại thì xóa câu {question} trong ai-tra-loi/.")


class AI:
    def __init__(self, live: bool = False, models: dict[str, str] | None = None):
        self.live, self.models = live, models or MODELS

    def ask(self, task: str, name: str, data: str, schema: dict) -> dict:
        """task là tên đề bài trong prompts/, name để tìm lại câu trả lời, data là dữ liệu gửi kèm."""
        model, system = self.models[task], (PROMPTS / f"{task}.md").read_text(encoding="utf-8")
        if task == "4-xep-tai-xe":
            system = system.replace("{{quy_tac}}", (PROMPTS / "quy-tac-xep-xe.md").read_text(encoding="utf-8"))
        # Đổi đề bài hay dữ liệu thì mã này đổi theo, câu trả lời cũ không còn được dùng
        code = hashlib.sha256(f"{system}\n{data}\n{json.dumps(schema, sort_keys=True)}".encode()).hexdigest()[:12]
        saved = self._saved(model)
        found = saved.get(f"{task}/{name}")
        if found and found["ma_cau_hoi"] == code:
            return found["tra_loi"]
        if not self.live:
            raise Stop(f"{model} chưa trả lời câu {task}/{name}. Chạy với --goi-ai để hỏi.")
        answer = self._call(model, system, data, schema)
        saved[f"{task}/{name}"] = {"ma_cau_hoi": code, "tra_loi": answer}
        self._path(model).write_text(json.dumps(saved, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        return answer

    def saved_names(self, task: str) -> list[str]:
        """Tên các câu đã có câu trả lời lưu sẵn. Trang demo dùng để biết hỏi được những câu nào."""
        names = [name.split("/", 1) for name in self._saved(self.models[task])]
        return [name for kind, name in names if kind == task]

    def _path(self, model: str) -> Path:
        return ANSWERS / f"{model}.json"

    def _saved(self, model: str) -> dict:
        path = self._path(model)
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}

    def _call(self, model: str, system: str, data: str, schema: dict) -> dict:
        import anthropic  # chỉ cần khi gọi thật

        with anthropic.Anthropic().messages.stream(
            model=model,
            max_tokens=32000,
            system=system,
            messages=[{"role": "user", "content": data}],
            output_config={"effort": "medium", "format": {"type": "json_schema", "schema": schema}},
        ) as stream:
            response = stream.get_final_message()
        if response.stop_reason != "end_turn":  # bị từ chối hoặc bị cắt giữa chừng thì không phải câu trả lời
            raise RuntimeError(f"AI dừng vì {response.stop_reason}")
        return json.loads(next(block.text for block in response.content if block.type == "text"))


def closed(properties: dict) -> dict:
    """Khuôn JSON chỉ nhận đúng những trường này."""
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}
