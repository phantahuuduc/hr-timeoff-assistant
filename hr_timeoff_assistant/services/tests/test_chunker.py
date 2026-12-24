"""T-RAG-03: tách quy chế thành đoạn (HTA-15, REQ-RAG-01). Python thuần."""

import unittest
from dataclasses import dataclass

from ..domain.chunker import OVERLAP_TOKENS, TARGET_TOKENS, estimate_tokens, normalize, split


@dataclass
class B:
    kind: str
    text: str


def H(text):
    return B("heading", text)


def P(text):
    return B("paragraph", text)


def T(*rows):
    return B("table", "\n".join(rows))


def sentences(count, start=1):
    return " ".join(f"Khoản {i} quy định người lao động được nghỉ {i} ngày làm việc hưởng nguyên lương."
                    for i in range(start, start + count))


class TestSections(unittest.TestCase):
    def test_title_leads_every_chunk_and_sections_never_mix(self):
        chunks = split([H("Điều 5. Nghỉ việc riêng"), P(sentences(40)), H("Điều 6. Nghỉ ốm"), P("Cần giấy bệnh viện.")])
        self.assertGreater(len(chunks), 2)
        self.assertEqual([c.index for c in chunks], list(range(len(chunks))))
        for chunk in chunks:
            self.assertTrue(chunk.index_text.startswith(chunk.section_title + "\n"))
        self.assertEqual({c.section_title for c in chunks[:-1]}, {"Điều 5. Nghỉ việc riêng"})
        self.assertEqual((chunks[-1].section_title, chunks[-1].content), ("Điều 6. Nghỉ ốm", "Cần giấy bệnh viện."))

    def test_clause_typed_as_plain_text_is_a_section(self):
        # Quy chế gõ "Điều 5." bằng chữ đậm, không dùng kiểu Heading của Word.
        chunks = split([P("Chương II"), P("Điều 5: Nghỉ cưới"), P("Được nghỉ 03 ngày."),
                        P("Điều 6. " + sentences(12)), P("Theo Điều 5 của quy chế này thì phải nộp đơn.")])
        self.assertEqual([c.section_title for c in chunks[:2]], ["Điều 5: Nghỉ cưới", "Điều 6"])
        self.assertIn("Theo Điều 5", chunks[-1].content)  # chỉ nhắc tới điều khoản thì không mở mục mới
        self.assertEqual(chunks[-1].section_title, "Điều 6")

    def test_one_line_clause_is_kept_but_bare_chapter_is_not(self):
        chunks = split([H("Chương III"), H("Điều 9. Quy chế có hiệu lực từ 01/01/2027"), H("Điều 10. Điều khoản khác"),
                        P("Không có.")])
        self.assertEqual([c.content for c in chunks], ["Điều 9. Quy chế có hiệu lực từ 01/01/2027", "Không có."])
        self.assertEqual(chunks[0].index_text, chunks[0].content)  # không lặp tiêu đề hai lần

    def test_very_long_heading_keeps_its_full_text(self):
        text = "Điều 7. " + sentences(6)
        chunks = split([H(text), P("Chi tiết.")])
        self.assertIn(text, chunks[0].content)
        self.assertTrue(chunks[0].section_title.endswith("…"))
        self.assertLessEqual(chunks[0].token_count, TARGET_TOKENS)

    def test_text_before_any_heading_and_empty_input(self):
        self.assertEqual([(c.section_title, c.content) for c in split([P("Căn cứ Bộ luật Lao động.")])],
                         [("", "Căn cứ Bộ luật Lao động.")])
        self.assertEqual(split([P("  \u00a0 "), H("")]), [])


class TestSize(unittest.TestCase):
    def assert_sizes(self, chunks):
        for chunk in chunks:
            self.assertLessEqual(chunk.token_count, TARGET_TOKENS, chunk.index)

    def test_long_section_fills_400_tokens_and_overlaps_60(self):
        chunks = split([H("Điều 5. Nghỉ việc riêng"), *[P(sentences(3, i)) for i in range(1, 60, 3)]])
        self.assert_sizes(chunks)
        self.assertGreater(min(c.token_count for c in chunks[:-1]), TARGET_TOKENS * 0.75)
        self.assertEqual(chunks[0].overlap, 0)
        for before, after in zip(chunks, chunks[1:]):
            repeated = after.content[:after.overlap]
            self.assertTrue(before.content.endswith(repeated))  # chồng lấn nguyên văn
            self.assertLessEqual(estimate_tokens(repeated), OVERLAP_TOKENS)
            self.assertGreaterEqual(estimate_tokens(repeated), OVERLAP_TOKENS // 2)
            self.assertTrue(repeated.startswith("Khoản"))  # bắt đầu ở đầu câu

    def test_short_section_is_not_cut(self):
        self.assertEqual(len(split([H("Điều 1. Phạm vi"), P(sentences(5)), P(sentences(3))])), 1)

    def test_nothing_is_lost(self):
        blocks = [H("Điều 5. Nghỉ việc riêng"), P(sentences(30)), P("x" * 3000), P(sentences(9, 31))]
        chunks = split(blocks)
        self.assert_sizes(chunks)
        joined = "".join("".join(c.content[c.overlap:].split()) for c in chunks)
        self.assertEqual(joined, "".join("".join(b.text.split()) for b in blocks[1:]))

    def test_long_table_repeats_its_header_instead_of_overlapping(self):
        rows = [f"Trường hợp số {i} theo thỏa ước lao động tập thể | {i} ngày" for i in range(1, 61)]
        chunks = split([H("Điều 8. Bảng ngày nghỉ"), P("Số ngày nghỉ như sau:"), T("Trường hợp | Số ngày", *rows)])
        self.assert_sizes(chunks)
        self.assertGreater(len(chunks), 2)
        for chunk in chunks:
            self.assertIn("Trường hợp | Số ngày", chunk.content)
        self.assertEqual([c.overlap for c in chunks[1:]], [0] * (len(chunks) - 1))
        listed = [line for c in chunks for line in c.content.split("\n") if line.startswith("Trường hợp số")]
        self.assertEqual(listed, rows)  # đủ dòng, đúng thứ tự, không dòng nào bị cắt đôi


class TestNormalize(unittest.TestCase):
    def test_spaces_and_vietnamese_marks(self):
        self.assertEqual(normalize("  Nghỉ \t phép\u00a0năm \n\n  12   ngày "), "Nghỉ phép năm\n12 ngày")
        self.assertEqual(normalize("nghi\u0309 phe\u0301p"), "nghỉ phép")  # dấu rời thành dấu dựng sẵn


if __name__ == "__main__":
    unittest.main()
