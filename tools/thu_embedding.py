"""Kiểm tra embedding chạy đúng trên máy của bạn, không cần khóa nào (HTA-15, DEC-18).

Truy vết: HTA-15 → DEC-18 → SDS 5.3.1, 5.3.2 → T-RAG-04.

Cách chạy, giống nhau trên Windows (PowerShell), macOS và Linux, đứng ở thư mục repo:

    docker compose up -d --build
    docker compose run --rm --no-deps -v "${PWD}/tools:/mnt/tools" odoo python3 /mnt/tools/thu_embedding.py

Lần đầu script chờ dịch vụ ``embedding`` tải xong mô hình (khoảng 490 MB). Sau đó script đọc quy chế mẫu
``tools/eval/fixtures/quy_che_mau.docx`` bằng đúng mã của module, rồi thử 50 câu hỏi vàng và 20 câu phải từ chối:
điều khoản đúng có nằm trong 5 đoạn đầu không, ngưỡng tương đồng giữ và chặn được bao nhiêu câu.

Script không gọi DeepSeek, không đụng tới cơ sở dữ liệu Odoo hay ChromaDB.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_MODULE = HERE.parent / "hr_timeoff_assistant"
MODULE = REPO_MODULE if REPO_MODULE.is_dir() else Path("/mnt/extra-addons/hr_timeoff_assistant")
sys.path.insert(0, str(MODULE))

from services.adapters.docx_ingestion import extract_docx_blocks  # noqa: E402
from services.adapters.local_embedding import DEFAULT_URL, MODEL, LocalEmbedder  # noqa: E402
from services.application.embedding_service import EmbeddingService  # noqa: E402
from services.domain.chunker import split  # noqa: E402
from services.ports.embedding import EmbeddingUnavailable  # noqa: E402
from services.ports.llm import LlmError  # noqa: E402

TOP_K = 5  # REQ-RAG-03
WAIT_SECONDS = 600
# Thấp hơn kết quả đo khi chốt DEC-18 một chút, để máy khác không báo hỏng vì sai số nhỏ.
MIN_FOUND = 48
MIN_KEPT = 47


def wait_until_ready(service: EmbeddingService) -> None:
    deadline = time.monotonic() + WAIT_SECONDS
    told = False
    while True:
        try:
            service.embed_query("thử")
            return
        except EmbeddingUnavailable:
            if time.monotonic() > deadline:
                raise
            if not told:
                print("Đang chờ dịch vụ embedding. Lần đầu phải tải mô hình, mất vài phút tùy mạng…", flush=True)
                told = True
            time.sleep(5)


def article(text: str) -> str:
    """``Điều 5.1`` hay ``Điều 5. Nghỉ việc riêng`` đều thành ``5``."""
    found = re.match(r"Điều\s+(\d+)", text)
    return found.group(1) if found else ""


def questions(name: str) -> list[dict]:
    lines = (HERE / "eval/datasets" / name).read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def dot(a: list[float], b: list[float]) -> float:
    """Dịch vụ trả vector dài đúng 1, nên tích vô hướng chính là độ tương đồng cosine của ChromaDB."""
    return sum(x * y for x, y in zip(a, b, strict=True))


def check(service: EmbeddingService) -> bool:
    chunks = split(extract_docx_blocks((HERE / "eval/fixtures/quy_che_mau.docx").read_bytes()))
    started = time.perf_counter()
    vectors = service.embed([chunk.index_text for chunk in chunks])
    print(f"1. Quy chế mẫu: {len(chunks)} đoạn, vector {len(vectors[0])} chiều, "
          f"{time.perf_counter() - started:.1f} giây")

    def ranked(question: str) -> list[tuple[float, str]]:
        query = service.embed_query(question)
        scores = [(dot(query, vector), article(chunk.section_title))
                  for vector, chunk in zip(vectors, chunks, strict=True)]
        return sorted(scores, reverse=True)[:TOP_K]

    first = found = kept = 0
    missed, delays = [], []
    golden = questions("golden_questions.jsonl")
    for item in golden:
        started = time.perf_counter()
        hits = ranked(item["question"])
        delays.append((time.perf_counter() - started) * 1000)
        right = [score for score, number in hits if number == article(item["expected_source"])]
        first += hits[0][1] == article(item["expected_source"])
        found += bool(right)
        kept += bool(right) and right[0] >= service.min_score
        if not right:
            missed.append(item["id"])
    print(f"2. Tìm đúng điều khoản: đứng đầu {first}/{len(golden)}, trong {TOP_K} đoạn đầu {found}/{len(golden)}"
          + (f" (thiếu {', '.join(missed)})" if missed else ""))
    print(f"3. Một câu hỏi: thường {sorted(delays)[len(delays) // 2]:.0f} ms, chậm nhất {max(delays):.0f} ms")

    refusal = questions("refusal_questions.jsonl")
    blocked = sum(ranked(item["question"])[0][0] < service.min_score for item in refusal)
    print(f"4. Ngưỡng {service.min_score}: giữ {kept}/{len(golden)} câu có đáp án, "
          f"chặn {blocked}/{len(refusal)} câu ngoài quy chế; câu lọt qua do bước trả lời từ chối (REQ-RAG-04)")
    return found >= MIN_FOUND and kept >= MIN_KEPT


def main() -> int:
    url = os.environ.get("EMBED_URL") or DEFAULT_URL
    print(f"Mô hình: {MODEL}")
    service = EmbeddingService(LocalEmbedder(url))
    try:
        wait_until_ready(service)
        passed = check(service)
    except LlmError as exc:
        print(f"CHƯA ĐẠT: {exc}\nCách xử lý: docs/testing/Huong_Dan_Test_Ca_Nhom.md mục 3.1")
        return 1
    print("ĐẠT" if passed else "CHƯA ĐẠT")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
