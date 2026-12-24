"""Gọi DeepSeek thật để kiểm tra khóa và chất lượng phân loại (HTA-62, DEC-15).

Truy vết: HTA-62 → DEC-15 → SDS 5.1, 5.2, 9.1 → T-INT-01.

Chỉ dùng khi muốn thử với khóa của chính mình; CI và bộ test không gọi script này. Script chỉ đọc
khóa từ biến môi trường, không mở tệp .env (AGENTS.md mục 7), và không in khóa ra màn hình.

Cách chạy, giống nhau trên Windows (PowerShell), macOS và Linux: điền DEEPSEEK_API_KEY vào .env,
đứng ở thư mục repo rồi chạy lệnh dưới. Docker tự chuyển biến trong .env vào container, và ảnh Odoo đã
cài sẵn thư viện openai:

    docker compose run --rm --no-deps -v "${PWD}/tools:/mnt/tools" odoo python3 /mnt/tools/thu_deepseek_that.py

Script gửi 30 câu mẫu của T-INT-01, 10 câu ranh giới giữa công cụ và quy chế, một câu hỏi có gọi
công cụ, và thử embedding nếu có OPENAI_API_KEY.
"""
from __future__ import annotations

import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO_MODULE = Path(__file__).resolve().parent.parent / "hr_timeoff_assistant"
MODULE = REPO_MODULE if REPO_MODULE.is_dir() else Path("/mnt/extra-addons/hr_timeoff_assistant")
sys.path.insert(0, str(MODULE))

from services.adapters.llm_factory import create_llm_client  # noqa: E402
from services.application.intent_router import IntentRouter  # noqa: E402
from services.ports.llm import LlmError  # noqa: E402

QUESTION = "Tôi còn bao nhiêu ngày phép năm?"
TOOL = {
    "name": "get_leave_balance",
    "description": "Lấy số ngày phép còn lại của chính người hỏi.",
    "parameters": {"type": "object", "properties": {"leave_type_name": {"type": "string"}},
                   "required": [], "additionalProperties": False},
}
SAMPLE_FILES = {
    "T-INT-01": "intent_samples.jsonl",
    "ranh giới công cụ và quy chế": "intent_samples_tools.jsonl",
}
MIN_ACCURACY = 0.9  # ngưỡng của T-INT-01, áp cho từng bộ câu


def check(key: str, embed_key: str) -> bool:
    client = create_llm_client("deepseek", api_key=key, embed_api_key=embed_key or None)
    print(f"Mô hình: {client.model}")

    # Gọi thử một câu trước: khóa sai thì dừng ngay, không gửi tiếp 30 câu.
    client.classify(QUESTION)
    classified = all([classify_file(client, name, file) for name, file in SAMPLE_FILES.items()])

    system = "Bạn là trợ lý nghỉ phép. Muốn biết số dư phép thì phải gọi công cụ, không tự đoán."
    history = [{"role": "user", "content": QUESTION}]
    first = client.generate(system, history, [TOOL])
    call = first["tool_call"]
    print(f"2. Gọi công cụ: {call}; token vào {first['token_in']}, ra {first['token_out']}")
    if not call:
        return False
    history += [{"role": "assistant", "content": first["text"], "tool_call": call},
                {"role": "tool", "name": call["name"], "call_id": call["call_id"], "content": '{"so_ngay_con_lai": 9}'}]
    answer = client.generate(system, history, [TOOL])
    print(f"3. Trả lời từ kết quả công cụ: {answer['text']!r}; "
          f"token vào {answer['token_in']}, ra {answer['token_out']}")

    if embed_key:
        vectors = client.embed(["Nghỉ phép năm", "Nghỉ cưới được mấy ngày"])
        print(f"4. Embedding (OpenAI): {len(vectors)} vector, mỗi vector {len(vectors[0])} chiều")
    else:
        print("4. Embedding: bỏ qua, chưa có OPENAI_API_KEY")
    return classified and "9" in answer["text"]


def classify_file(client, name: str, file: str) -> bool:
    lines = (MODULE / "services/tests/data" / file).read_text(encoding="utf-8").splitlines()
    samples = [json.loads(line) for line in lines if line.strip()]
    router = IntentRouter(client)
    with ThreadPoolExecutor(5) as pool:
        results = list(pool.map(lambda sample: router.classify(sample["question"]), samples))
    wrong = [(s, r) for s, r in zip(samples, results) if r.intent != s["label"]]
    delays = sorted(r.latency_ms for r in results)
    correct = len(samples) - len(wrong)
    print(f"1. Phân loại, {name}: đúng {correct}/{len(samples)}; thường {delays[len(delays) // 2]} ms, "
          f"chậm nhất {delays[-1]} ms")
    for sample, result in wrong:
        print(f"   sai: {sample['question']} (đúng là {sample['label']}, AI chọn {result.intent})")
    return correct / len(samples) >= MIN_ACCURACY


def main() -> int:
    key = os.environ.get("DEEPSEEK_API_KEY", "").strip()
    if not key:
        print("Chưa có biến môi trường DEEPSEEK_API_KEY. Xem hướng dẫn ở đầu tệp này.")
        return 1
    try:
        passed = check(key, os.environ.get("OPENAI_API_KEY", "").strip())
    except LlmError as exc:
        # Câu lỗi đã được lọc, không chứa khóa (services/adapters/openai_llm.py, translate_openai_error).
        print(f"CHƯA ĐẠT: {exc.code} — {exc}")
        return 1
    print("ĐẠT" if passed else "CHƯA ĐẠT")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
