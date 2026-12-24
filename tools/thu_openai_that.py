"""Gọi OpenAI thật một lần để kiểm tra khóa và cấu hình (HTA-62, DEC-02).

Truy vết: HTA-62 → DEC-02 → SDS 5.1, 9.1.

Chỉ dùng khi muốn thử với khóa của chính mình; CI và bộ test không gọi script này.
Script chỉ đọc khóa từ biến môi trường OPENAI_API_KEY, không mở tệp .env (AGENTS.md mục 7),
và không in khóa ra màn hình. Ba lời gọi tốn rất ít token (một câu phân loại, một câu trả lời
ngắn, hai đoạn embedding).

Windows (PowerShell, ở thư mục repo, sau khi đã chạy tools\\run_tests.cmd --setup):
    .venv\\Scripts\\python -m pip install openai==3.66.0
    $env:OPENAI_API_KEY = "<khóa của bạn>"
    .venv\\Scripts\\python tools\\thu_openai_that.py

macOS, Linux:
    .venv/bin/python -m pip install openai==3.66.0
    OPENAI_API_KEY=<khóa của bạn> .venv/bin/python tools/thu_openai_that.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "hr_timeoff_assistant"))

from services.adapters.llm_factory import create_llm_client  # noqa: E402
from services.ports.llm import LlmError  # noqa: E402

TOOL = {
    "name": "get_leave_balance",
    "description": "Lấy số ngày phép còn lại của chính người hỏi.",
    "parameters": {"type": "object", "properties": {"leave_type_name": {"type": "string"}},
                   "required": [], "additionalProperties": False},
}


def main() -> int:
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not key:
        print("Chưa có biến môi trường OPENAI_API_KEY. Xem hướng dẫn ở đầu tệp này.")
        return 1
    try:
        client = create_llm_client("openai", api_key=key)
        print(f"Mô hình: {client.models}")

        intent = client.classify("Tôi còn bao nhiêu ngày phép năm?")
        tokens_in, tokens_out = client.last_classify_usage or (0, 0)
        # Số token ra (gồm cả token suy luận) dùng để chốt hạn mức phân loại (PR #36).
        print(f"1. Phân loại ý định: {intent}; token vào {tokens_in}, ra {tokens_out}")

        reply = client.generate(
            "Bạn là trợ lý nghỉ phép. Muốn biết số dư phép thì phải gọi công cụ, không tự đoán.",
            [{"role": "user", "content": "Tôi còn bao nhiêu ngày phép năm?"}], [TOOL])
        what = f"gọi công cụ {reply['tool_call']}" if reply["tool_call"] else f"trả lời {reply['text']!r}"
        print(f"2. Sinh câu trả lời: {what}; token vào {reply['token_in']}, ra {reply['token_out']}")

        vectors = client.embed(["Nghỉ phép năm", "Nghỉ cưới được mấy ngày"])
        print(f"3. Embedding: {len(vectors)} vector, mỗi vector {len(vectors[0])} chiều")
    except LlmError as exc:
        # Câu lỗi đã được lọc, không chứa khóa (services/adapters/openai_llm.py, translate_openai_error).
        print(f"CHƯA ĐẠT: {exc.code} — {exc}")
        return 1
    print("ĐẠT: gọi OpenAI thật thành công qua OpenAIClient.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
