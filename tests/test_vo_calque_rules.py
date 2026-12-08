#!/usr/bin/env python3
"""Tech/AI/VO English-to-Vietnamese calque rules (CAL001) in shared/references/banned-phrases.md
and skills/vietnamese-tech-writing/references/glossary.md, plus must-stay-clean equivalents.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
TECH_REF_DIR = REPO_ROOT / "skills" / "vietnamese-tech-writing" / "references"
sys.path.insert(0, str(REPO_ROOT / "shared" / "scripts"))

import validate_copy  # noqa: E402


BANNED_ERROR_PHRASES = (
    "kiểm kiểu",
    "cổng máy",
    "biên dịch gu",
    "ngân hàng mô hình",
    "nướng thẳng vào đỉnh",
    "bệnh diễn kịch",
    "ngăn kéo bầu trời",
    "tác tử ai",
    "kho vết",
)

BANNED_WARN_PHRASES = (
    "tô màu đỉnh",
    "bóng tiếp xúc",
    "lệnh vẽ",
    "đường tắt giả",
    "bệnh khen nịnh",
    "thói khen nịnh",
    "tách đôi bộ não",
    "mớ mì rối",
    "bánh xe hai tầng",
    "khung nổi",
    "trần ngân sách",
    "khám phá thật rẻ",
    "hợp đồng một trang",
    "đẻ tài sản",
    "từ không khí",
    "tạt ngay gáo nước lạnh",
    "quả ngọt của quy trình",
    "kho vector",
    "khung lập trình agent",
    "cổng dừng",
    "lát cắt dọc",
)

TECH_GLOSSARY_CALQUES = (
    "kiểm kiểu",
    "cổng máy",
    "lệnh vẽ",
    "tô màu đỉnh",
    "bóng tiếp xúc",
    "ngân hàng mô hình",
    "mớ mì rối",
    "khung nổi",
    "ngăn kéo bầu trời",
    "tác tử ai",
    "kho vết",
    "kho vector",
    "khung lập trình agent",
    "cổng dừng",
    "lát cắt dọc",
)


class VoCalqueRulesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.default_validator = validate_copy.Validator(validate_copy.Blocklists())
        cls.tech_validator = validate_copy.Validator(validate_copy.Blocklists(TECH_REF_DIR))

    def _findings(self, validator: validate_copy.Validator, text: str):
        return validator.check_text(text + "\n")

    def test_cal001_vo_calques_flag_with_default_blocklists(self) -> None:
        expected = {
            **{p: validate_copy.ERROR for p in BANNED_ERROR_PHRASES},
            **{p: validate_copy.WARN for p in BANNED_WARN_PHRASES},
        }
        self.assertEqual(len(expected), 30)
        for phrase, severity in expected.items():
            with self.subTest(phrase=phrase):
                found = self._findings(self.default_validator, f"Ghi chú: {phrase} ở đây.")
                self.assertEqual([f.rule for f in found], ["CAL001"], phrase)
                self.assertEqual(found[0].severity, severity, phrase)

    def test_cal001_vo_calques_flag_with_tech_writing_glossary(self) -> None:
        # Multi-word rows in skills/vietnamese-tech-writing/references/glossary.md omit a
        # Severity column, so validate_copy resolves them as ERROR even when banned-phrases.md
        # marks the shared row as warn.
        glossary_set = set(TECH_GLOSSARY_CALQUES)
        error_set = set(BANNED_ERROR_PHRASES) | glossary_set
        warn_set = set(BANNED_WARN_PHRASES) - glossary_set

        for phrase in error_set:
            with self.subTest(phrase=phrase, expected="error"):
                found = self._findings(self.tech_validator, f"Ghi chú: {phrase} ở đây.")
                self.assertEqual([f.rule for f in found], ["CAL001"], phrase)
                self.assertEqual(found[0].severity, validate_copy.ERROR, phrase)

        for phrase in warn_set:
            with self.subTest(phrase=phrase, expected="warning"):
                found = self._findings(self.tech_validator, f"Ghi chú: {phrase} ở đây.")
                self.assertEqual([f.rule for f in found], ["CAL001"], phrase)
                self.assertEqual(found[0].severity, validate_copy.WARN, phrase)

    def test_clean_vietnamese_engineering_equivalents_stay_clean(self) -> None:
        clean_cases = (
            "Chạy typecheck trước khi merge.",
            "Cài đặt gate tự động trong CI.",
            "Giảm số draw call xuống dưới 100.",
            "Dùng vertex color để giảm số material.",
            "Thêm contact shadow dưới chân bàn.",
            "Viết một spec một trang trước khi làm.",
            "Mở menu thời tiết để đổi giờ nắng.",
            "Đừng làm giả cho có chỉ để qua bước review.",
            "Tránh dùng AI hay chiều ý khi cần phản biện.",
            "Hãy viết thành rule thiết kế rõ ràng.",
            "Nên tách lõi logic khỏi lớp hiển thị.",
            "Dùng AI agent để tra cứu tài liệu.",
            "Lưu dấu vết trong trace store.",
            "Tạo vector store riêng cho từng dự án.",
            "Chọn agent framework gọn nhẹ.",
            "Đặt gate chặn trước khi phát hành.",
            "Xây một luồng đầu-cuối để thử nghiệm.",
        )
        for text in clean_cases:
            for name, validator in (("default", self.default_validator), ("tech", self.tech_validator)):
                with self.subTest(validator=name, text=text):
                    self.assertEqual(self._findings(validator, text), [], text)

    def test_blocked_calques_are_not_substrings_of_alternatives(self) -> None:
        banned_text = (REPO_ROOT / "shared" / "references" / "banned-phrases.md").read_text(encoding="utf-8")
        _, banned_rows = validate_copy._table_with_header(banned_text, "<!-- machine-readable: calques -->")
        target_set = set(BANNED_ERROR_PHRASES) | set(BANNED_WARN_PHRASES)
        seen_banned = set()
        for row in banned_rows:
            bad = validate_copy._unwrap(row[0]).lower()
            good = validate_copy._unwrap(row[1]).lower()
            if bad in target_set:
                seen_banned.add(bad)
                self.assertNotIn(bad, good, f"{bad!r} must not appear in {good!r}")
        self.assertEqual(seen_banned, target_set)

        glossary_text = (TECH_REF_DIR / "glossary.md").read_text(encoding="utf-8")
        _, glossary_rows = validate_copy._table_with_header(glossary_text, "<!-- machine-readable: glossary -->")
        glossary_set = set(TECH_GLOSSARY_CALQUES)
        seen_glossary = set()
        for row in glossary_rows:
            bad = validate_copy._unwrap(row[1]).lower()
            good = row[2].lower()
            if bad in glossary_set:
                seen_glossary.add(bad)
                self.assertNotIn(bad, good, f"{bad!r} must not appear in {good!r}")
        self.assertEqual(seen_glossary, glossary_set)


if __name__ == "__main__":
    unittest.main()
