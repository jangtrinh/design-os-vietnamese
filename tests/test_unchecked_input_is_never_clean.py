"""A checker must not answer "clean" for something it did not read.

Covers missing paths, bytes that are not UTF-8 (file, stdin, --output), a font file handed
to the font checker, and two catalogs that cannot be compared.
"""
from __future__ import annotations

import json
import os
import pathlib
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "shared" / "scripts"
NOT_UTF8 = "Chào anh, ký hợp đồng.".encode("utf-16")


def write_font(path: pathlib.Path, *ranges) -> pathlib.Path:
    """Smallest TrueType file with a format 4 cmap that covers ``ranges``."""
    segments = [*sorted(ranges), (0xFFFF, 0xFFFF)]
    count = len(segments)
    ends = b"".join(struct.pack(">H", end) for _start, end in segments)
    starts = b"".join(struct.pack(">H", start) for start, _end in segments)
    deltas = b"".join(struct.pack(">H", (1 - start) & 0xFFFF) for start, _end in segments)
    subtable = (
        struct.pack(">HHHHHHH", 4, 16 + 8 * count, 0, count * 2, 0, 0, 0)
        + ends + b"\0\0" + starts + deltas + b"\0\0" * count
    )
    cmap = struct.pack(">HHHHI", 0, 1, 3, 1, 12) + subtable
    header = struct.pack(">IHHHH", 0x00010000, 1, 16, 0, 0)
    path.write_bytes(header + struct.pack(">4sIII", b"cmap", 0, 28, len(cmap)) + cmap)
    return path


class CliTestCase(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = pathlib.Path(tmp.name)
        self.good = self.dir / "good.md"
        self.good.write_text("Xin chào các em.\n", encoding="utf-8")
        self.legacy = self.dir / "legacy.md"
        self.legacy.write_bytes(NOT_UTF8)

    def run_cli(self, script: str, *args, stdin: bytes = b"", env=None):
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS / script), *map(str, args)],
            input=stdin, capture_output=True, env={**os.environ, **(env or {})},
        )
        out, err = proc.stdout.decode("utf-8"), proc.stderr.decode("utf-8")
        self.assertNotIn("Traceback", err)
        return proc.returncode, out, err


class ValidateCopyUncheckedInputTests(CliTestCase):
    def test_missing_path_next_to_a_good_file_exits_2(self) -> None:
        code, out, err = self.run_cli("validate_copy.py", self.good, self.dir / "typo.md")
        self.assertEqual(code, 2, out + err)
        self.assertIn("typo.md", err)
        self.assertNotIn("clean", out.splitlines())

    def test_missing_path_keeps_json_shape_and_findings(self) -> None:
        bad = self.dir / "bad.md"
        bad.write_text("Hạn chót: 12/25/2026.\n", encoding="utf-8")
        code, out, err = self.run_cli("validate_copy.py", "--json", bad, self.dir / "typo.md")
        self.assertEqual(code, 2, out + err)
        payload = json.loads(out)
        self.assertEqual(sorted(payload), ["errors", "files_checked", "findings", "warnings"])
        self.assertEqual([f["rule"] for f in payload["findings"]], ["DATE001"])
        self.assertIn("typo.md", err)

    def test_stdin_that_is_not_utf8_is_an_error_in_every_locale(self) -> None:
        for locale in ("C", "en_US.UTF-8"):
            with self.subTest(locale=locale):
                code, out, _err = self.run_cli(
                    "validate_copy.py", "--json", "-", stdin=NOT_UTF8, env={"LC_ALL": locale}
                )
                self.assertEqual(code, 1, out)
                self.assertEqual([f["rule"] for f in json.loads(out)["findings"]], ["IO001"])

    def test_utf8_stdin_still_reads_clean(self) -> None:
        code, out, _err = self.run_cli("validate_copy.py", "-", stdin="Xin chào các em.\n".encode())
        self.assertEqual(code, 0, out)
        self.assertIn("clean", out.splitlines())

    def test_output_from_an_unreadable_file_reports_and_writes_nothing(self) -> None:
        target = self.dir / "out.md"
        for args in ([self.legacy], ["-"]):
            with self.subTest(args=args):
                code, out, _err = self.run_cli(
                    "validate_copy.py", *args, "--fix", "--output", target, stdin=NOT_UTF8
                )
                self.assertEqual(code, 1, out)
                self.assertIn("IO001", out)
                self.assertIn("UTF-8", out)
                self.assertFalse(target.exists())


class FontCoverageUncheckedInputTests(CliTestCase):
    SCRIPT = "check_font_coverage.py"

    def test_missing_path_next_to_a_good_file_exits_2(self) -> None:
        code, out, err = self.run_cli(self.SCRIPT, self.good, self.dir / "typo.md")
        self.assertEqual(code, 2, out + err)
        self.assertIn("typo.md", err)
        self.assertNotIn("clean", out)

    def test_unreadable_copy_exits_2_and_is_not_counted(self) -> None:
        code, out, err = self.run_cli(self.SCRIPT, "--json", self.good, self.legacy)
        self.assertEqual(code, 2, out + err)
        self.assertEqual(json.loads(out)["files"], 1)
        self.assertIn("legacy.md", err)

    def test_font_without_vietnamese_fails_when_passed_as_documented(self) -> None:
        font = write_font(self.dir / "LatinOnly.ttf", (0x20, 0x7E))
        for args in ([font], ["--font-file", font]):
            with self.subTest(args=args):
                code, out, err = self.run_cli(self.SCRIPT, *args)
                self.assertEqual(code, 1, out + err)
                self.assertIn("ế", out)
                self.assertNotIn("clean", out)

    def test_font_with_every_required_character_is_clean(self) -> None:
        font = write_font(self.dir / "Full.ttf", (0x20, 0x1B0), (0x1EA0, 0x1EF9), (0x20AB, 0x20AB))
        code, out, err = self.run_cli(self.SCRIPT, font)
        self.assertEqual(code, 0, out + err)
        self.assertIn("clean — all 135", out)

    def test_missing_font_next_to_a_readable_one_still_reports_the_readable_one(self) -> None:
        font = write_font(self.dir / "LatinOnly.ttf", (0x20, 0x7E))
        code, out, err = self.run_cli(self.SCRIPT, font, self.dir / "typo.ttf")
        self.assertEqual(code, 2, out + err)
        self.assertIn("LatinOnly.ttf: missing", out)
        self.assertIn("typo.ttf", err)

    def test_each_font_gets_its_own_json_result(self) -> None:
        full = write_font(self.dir / "Full.ttf", (0x20, 0x1B0), (0x1EA0, 0x1EF9), (0x20AB, 0x20AB))
        latin = write_font(self.dir / "LatinOnly.ttf", (0x20, 0x7E))
        code, out, err = self.run_cli(self.SCRIPT, "--json", full, latin)
        self.assertEqual(code, 1, out + err)
        counts = [entry["uncovered_count"] for entry in json.loads(out)["fonts"]]
        self.assertEqual(counts, [0, 135])

    def test_stylesheet_alone_is_checked_for_the_required_characters(self) -> None:
        css = self.dir / "tokens.css"
        css.write_text("@font-face { unicode-range: U+0000-00FF; }\n", encoding="utf-8")
        code, out, err = self.run_cli(self.SCRIPT, "--from-css", css)
        self.assertEqual(code, 1, out + err)
        self.assertIn("ế", out)

    def test_compressed_web_font_is_refused_with_the_next_step(self) -> None:
        font = self.dir / "Inter.woff2"
        font.write_bytes(b"wOF2" + b"\0" * 64)
        for args in ([font], ["--font-file", font]):
            with self.subTest(args=args):
                code, out, err = self.run_cli(self.SCRIPT, *args)
                self.assertEqual(code, 2, out + err)
                self.assertIn(".ttf", err)
                self.assertIn("--from-css", err)

    def test_damaged_font_is_an_error(self) -> None:
        font = write_font(self.dir / "Damaged.ttf", (0x20, 0x7E))
        data = bytearray(font.read_bytes())
        data[46:48] = struct.pack(">H", 5)  # segment table length must be even
        font.write_bytes(data)
        code, out, err = self.run_cli(self.SCRIPT, font)
        self.assertEqual(code, 2, out + err)
        self.assertNotIn("clean", out)
        self.assertIn("Damaged.ttf", err)

    def test_font_mixed_with_copy_asks_for_the_font_flag(self) -> None:
        font = write_font(self.dir / "LatinOnly.ttf", (0x20, 0x7E))
        code, out, err = self.run_cli(self.SCRIPT, self.good, font)
        self.assertEqual(code, 2, out + err)
        self.assertIn("--font-file", err)


class CatalogPairTests(CliTestCase):
    def test_second_string_catalog_is_read(self) -> None:
        def catalog(name: str, **localizations: str) -> pathlib.Path:
            path = self.dir / name
            entry = {lang: {"stringUnit": {"value": value}} for lang, value in localizations.items()}
            path.write_text(json.dumps(
                {"sourceLanguage": "en", "strings": {"greet": {"localizations": entry}}}
            ), encoding="utf-8")
            return path

        source = catalog("en.xcstrings", en="Hi %@")
        code, out, err = self.run_cli("check_i18n_parity.py", source, catalog("vi.xcstrings", vi="Chào %@"))
        self.assertEqual(code, 0, out + err)
        code, out, err = self.run_cli("check_i18n_parity.py", source, catalog("bad.xcstrings", vi="Chào"))
        self.assertEqual(code, 1, out + err)
        self.assertIn("I18N003", out)
        broken = self.dir / "broken.xcstrings"
        broken.write_text("not json", encoding="utf-8")
        both = catalog("both.xcstrings", en="Hi %@", vi="Chào %@")
        code, out, err = self.run_cli("check_i18n_parity.py", both, broken)
        self.assertEqual(code, 2, out + err)

    def test_json_against_string_catalog_is_refused(self) -> None:
        source = self.dir / "en.json"
        source.write_text('{"a": "Save"}', encoding="utf-8")
        target = self.dir / "vi.xcstrings"
        target.write_text('{"sourceLanguage": "en", "strings": {"Save": {}}}', encoding="utf-8")
        for pair in ((source, target), (target, source)):
            with self.subTest(pair=[p.name for p in pair]):
                code, out, err = self.run_cli("check_i18n_parity.py", *pair)
                self.assertEqual(code, 2, out + err)
                self.assertIn(".xcstrings", err)


if __name__ == "__main__":
    unittest.main()
