"""Mojibake detection: every Vietnamese letter is caught, correct uppercase text is not."""
from __future__ import annotations

import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "shared" / "scripts"))

import check_font_coverage  # noqa: E402
import validate_copy  # noqa: E402

LETTERS = [ch for ch in check_font_coverage.REQUIRED_SAMPLE if ch != "₫"]


def garble(text: str, encoding: str) -> str:
    """UTF-8 bytes read back as ``encoding``; undefined CP1252 bytes stay control characters."""
    out = []
    for byte in text.encode("utf-8"):
        try:
            out.append(bytes([byte]).decode(encoding))
        except UnicodeDecodeError:
            out.append(chr(byte))
    return "".join(out)


class MojibakeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.validator = validate_copy.Validator(validate_copy.Blocklists())

    def hits(self, text: str):
        return [f.text for f in self.validator.check_text(text) if f.rule == "ENC001"]

    def test_correct_uppercase_vietnamese_is_not_mojibake(self) -> None:
        for text in (
            "CỘNG HOÀ XÃ HỘI CHỦ NGHĨA VIỆT NAM",
            "ĐÃ THÔNG BÁO BỘ CÔNG THƯƠNG",
            "NHẬP MÃ GIẢM GIÁ",
            "ĐÃ\u00a0LÊN trang thật",
            "Nhập MÃ“GIẢM GIÁ” ở đây",
            "Bấm “NHẬP MÃ” rồi chọn ‘XÃ’",
            "SÃO PAULO, São Tomé",
            "«con cá» và «cây cá» khác nhau",
        ):
            with self.subTest(text=text):
                self.assertEqual(self.hits(text), [])

    def test_every_vietnamese_letter_is_caught_after_a_lowercase_letter(self) -> None:
        for encoding in ("cp1252", "latin-1"):
            missed = [ch for ch in LETTERS if not self.hits("v" + garble(ch, encoding) + "n")]
            # Read as Latin-1, “ễ” ends in U+0085, which str.splitlines treats as a line break.
            self.assertEqual(missed, ["ễ"] if encoding == "latin-1" else [], encoding)

    def test_words_made_only_of_grave_vowels_are_caught(self) -> None:
        for encoding in ("cp1252", "latin-1"):
            for text in ("nhà", "về nhà", "và này", "giờ"):
                with self.subTest(text=text, encoding=encoding):
                    self.assertTrue(self.hits(garble(text, encoding)))

    def test_words_in_capitals_and_words_starting_with_i_are_caught(self) -> None:
        for text in ("NHÂN DÂN", "HÓA SINH", "LÕI PIN", "KHÔNG", "PHÒNG", "ít tin", "Ông"):
            with self.subTest(text=text):
                self.assertTrue(self.hits(garble(text, "cp1252")))

    def test_non_breaking_space_lost_in_copy_paste_is_still_caught(self) -> None:
        self.assertTrue(self.hits("vÃ  nhÃ  hÃ ng"))


if __name__ == "__main__":
    unittest.main()
