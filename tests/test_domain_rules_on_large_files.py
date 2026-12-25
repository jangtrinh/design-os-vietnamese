"""Domain rules ask "does this document mention X" once per document, not once per line."""
from __future__ import annotations

import pathlib
import sys
import time
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "shared" / "scripts"))

import validate_copy  # noqa: E402


class LargeFileTests(unittest.TestCase):
    def setUp(self) -> None:
        dirs = sorted((ROOT / "skills").glob("*/scripts"))
        validate_copy.load_domain_rules_multi(dirs)
        self.addCleanup(validate_copy.load_domain_rules)
        self.validator = validate_copy.Validator(validate_copy.Blocklists())

    def test_document_lookup_is_remembered_per_document(self) -> None:
        calls = []

        class Pattern:
            def search(self, text):
                calls.append(text)
                return None

        def context(text):
            return validate_copy.Context(pathlib.Path("a.md"), [], [], text, None, None, True)

        pattern, first, second = Pattern(), context("một"), context("hai")
        self.assertFalse(first.mentions(pattern))
        self.assertFalse(first.mentions(pattern))
        self.assertFalse(second.mentions(pattern))
        self.assertEqual(calls, ["một", "hai"])

    def test_time_grows_with_size_not_with_its_square(self) -> None:
        line = "Khách chọn món, xem ảnh và đọc mô tả trước khi quyết định đặt bàn cho cả nhóm.\n"

        def seconds(lines: int) -> float:
            started = time.process_time()
            self.validator.check_text(line * lines, pathlib.Path("a.html"))
            return time.process_time() - started

        seconds(50)
        small, large = seconds(300), seconds(2400)
        # 8x the lines: about 8x when linear, about 64x when every line rescans the document.
        self.assertLess(large, small * 24, f"{small:.2f}s -> {large:.2f}s")

    def test_document_wide_context_still_reaches_every_line(self) -> None:
        filler = "Nội dung khác.\n" * 40
        cases = {
            "LEG001": "Hợp đồng dịch vụ.\n" + filler + "Phạt vi phạm: 12%.\n",
            "EDU011": "Lớp mầm non.\n" + filler + "Bé được điểm 9.\n",
        }
        for rule, text in cases.items():
            with self.subTest(rule=rule):
                found = [f.line for f in self.validator.check_text(text) if f.rule == rule]
                self.assertEqual(found, [42])
        civil = "Hợp đồng dân sự.\n" + filler + "Phạt vi phạm: 12%.\n"
        self.assertNotIn("LEG001", [f.rule for f in self.validator.check_text(civil)])


if __name__ == "__main__":
    unittest.main()
