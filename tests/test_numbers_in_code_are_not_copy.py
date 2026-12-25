"""Number-format rules judge text a reader sees, not style sheets, scripts, SVG paths or JSON data."""
from __future__ import annotations

import pathlib
import re
import sys
import time
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "shared" / "scripts"))

import validate_copy  # noqa: E402


class NumbersInCodeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.validator = validate_copy.Validator(validate_copy.Blocklists())

    def numbers(self, text: str, name: str):
        findings = self.validator.check_text(text, pathlib.Path(name))
        return [(f.rule, f.line, f.col, f.text) for f in findings if f.rule.startswith("NUM")]

    def test_machine_numbers_are_ignored(self) -> None:
        cases = {
            "a.css": ".a{color:rgb(255,255,255);width:33.33%}\n",
            "a.json": '{"size":[100,200,300],"ratio":12.5}\n',
            "a.xcstrings": '{"strings":{},"n":[100,200]}\n',
            "style.html": "<style>\n.a{width:33.33%;color:rgb(255,255,255)}\n</style>\n",
            "script.html": "<script>\nvar a=[100,200,300], w='12.5%';\n</script>\n",
            "attr.html": '<p style="width:12.5%" data-crop="135,545,768">Xin chào</p>\n',
            "svg.html": '<svg>\n<path\n d="M3 10h18 M2 2"/>\n<polyline points="75,127 81,132"/></svg>\n',
            "a.vue": "<template><p>Xin chào</p></template>\n<style>.a{width:33.33%}</style>\n",
            "link.html": '<a href="https://example.com" data-crop="135,545,768">Xem</a>\n',
            "url.css": '.a{background:url("https://example.com/a.png");/* căn giữa */width:33.33%;content:"hi"}\n',
            "url.json": '{"u":"https://example.com","n":[100,200],"v":"https://example.com"}\n',
        }
        for name, text in cases.items():
            with self.subTest(name=name):
                self.assertEqual(self.numbers(text, name), [])

    def test_visible_numbers_keep_their_rule_line_and_column(self) -> None:
        cases = {
            "a.html": ("<style>.a{width:1.5%}</style>\n<p class='b'>Giá 1,250,000 đồng</p>\n",
                       ("NUM001", 2, 18, "1,250,000")),
            "alt.html": ('<img width="1,200" alt="Tăng 12.5% trong kỳ">\n', ("NUM003", 1, 30, "12.5%")),
            "text.html": ('<svg><path d="M3 3"/><text x="1">120 m2</text></svg>\n', ("NUM004", 1, 38, "m2")),
            "a.json": ('{"n":[100,200],"t":"Giá 1,250,000 đồng"}\n', ("NUM001", 1, 25, "1,250,000")),
            "ld.html": ('<script type="application/ld+json">{"n":[100,200],"t":"Tăng 12.5%"}</script>\n',
                        ("NUM003", 1, 61, "12.5%")),
            "comment.html": ("<!-- nạp <script> ở cuối -->\n<p>Giá 1,250,000 đồng</p>\n<script>x()</script>\n",
                             ("NUM001", 2, 8, "1,250,000")),
            "src.vue": ('<script src="./a.js" />\n<template><p>Giá 1,250,000 đồng</p></template>\n',
                        ("NUM001", 2, 18, "1,250,000")),
            "fee.html": ("<script>\nfee = '1250000 vnd'\n</script>\n", ("NUM002", 2, 8, "1250000 vnd")),
            "joined.html": ("<script>\nfee = '1250000vnd'\n</script>\n", ("NUM002", 2, 8, "1250000vnd")),
            "price.vue": ("<script>\nconst fee = '1,250,000 ₫'\n</script>\n", ("NUM001", 2, 14, "1,250,000")),
            "value.html": ('<input value="1,250,000 VND">\n', ("NUM001", 1, 15, "1,250,000")),
            "a.css": ("/* Giá 1,250,000 đồng */ .a{width:1.5%}\n", ("NUM001", 1, 8, "1,250,000")),
            "a.md": ("Tăng 12.5% khi x < 5 và y > 3\n", ("NUM003", 1, 6, "12.5%")),
            "less.html": ("<p>Khi a < 5, tăng 12.5% trong kỳ</p>\n", ("NUM003", 1, 20, "12.5%")),
        }
        for name, (text, expected) in cases.items():
            with self.subTest(name=name):
                self.assertEqual(self.numbers(text, name), [expected])

    def test_web_address_in_quotes_does_not_hide_the_text_after_it(self) -> None:
        cases = {
            "msg.json": '{"msg":"Giá 1,250,000 đồng tại https://example.com"}\n',
            "pair.json": '{"url":"https://example.com","price":"Giá 1,250,000 đồng"}\n',
            "links.html": '<a href="https://a.vn" class="x">A</a>\n<p>Giá 1,250,000 đồng</p>\n'
                          '<a href="https://b.vn" class="y">B</a>\n',
        }
        for name, text in cases.items():
            with self.subTest(name=name):
                self.assertEqual([hit[0] for hit in self.numbers(text, name)], ["NUM001"])

    def test_less_than_sign_in_a_script_string_is_not_a_tag(self) -> None:
        text = '<script>\nconst s = "Nếu a<b thì tăng 12.5% khi c>d";\n</script>\n'
        self.assertEqual([hit[:2] for hit in self.numbers(text, "a.html")], [("NUM003", 2)])
        area = '<script>\nconst s = "Nếu a<b thì còn 120 m2 khi c>d";\n</script>\n'
        self.assertEqual([hit[:2] for hit in self.numbers(area, "a.html")], [("NUM004", 2)])
        markup = '<script>\nbox.innerHTML = `<p style="width:12.5%">Tăng nhanh</p>`;\n</script>\n'
        self.assertEqual(self.numbers(markup, "a.html"), [])

    def test_unclosed_comment_or_tag_stays_fast_and_keeps_line_count(self) -> None:
        for name, text in (("a.css", "/* \n" * 20000), ("a.html", "<a '\n" * 20000), ("b.html", "<script>\n" * 20000)):
            with self.subTest(name=name):
                lines, started = text.splitlines(), time.process_time()
                masked = validate_copy.mask_machine_numbers(lines, lines, pathlib.Path(name).suffix)
                self.assertLess(time.process_time() - started, 1.0)
                self.assertEqual([len(line) for line in masked], [len(line) for line in lines])

    def test_other_rules_still_read_scripts_and_attributes(self) -> None:
        text = '<p data-hint="làm ơn nhập mật khẩu">x</p>\n<script>\nt = "Làm ơn nhập mật khẩu"\n</script>\n'
        findings = self.validator.check_text(text, pathlib.Path("a.html"))
        self.assertEqual([f.line for f in findings if f.rule == "CAL001"], [1, 3])


class HookFileFilterTests(unittest.TestCase):
    """The hooks must cover the files a directory scan covers, not every text file in a repository."""

    def setUp(self) -> None:
        text = (ROOT / ".pre-commit-hooks.yaml").read_text(encoding="utf-8")
        self.blocks = {b.split("\n", 1)[0].strip(): b for b in text.split("- id:")[1:]}

    def file_pattern(self, hook: str) -> "re.Pattern[str]":
        match = re.search(r"^\s*files: (.+)$", self.blocks[hook], re.MULTILINE)
        self.assertIsNotNone(match, f"{hook} has no files: pattern")
        self.assertNotIn("types_or", self.blocks[hook])
        return re.compile(match.group(1).strip())

    def test_copy_files_match_and_source_code_does_not(self) -> None:
        import check_font_coverage

        for hook, extensions in (
            ("validate-copy", (*validate_copy.DEFAULT_EXTENSIONS, ".xcstrings")),
            ("check-font-coverage", check_font_coverage.DEFAULT_EXTENSIONS),
        ):
            pattern = self.file_pattern(hook)
            for ext in extensions:
                self.assertTrue(pattern.search(f"docs/copy{ext}"), f"{hook} skips {ext}")
            for name in ("sizes.py", "data.csv", "uv.lock", "run.sh", "Makefile", "notes.md.bak"):
                self.assertIsNone(pattern.search(name), f"{hook} still scans {name}")


if __name__ == "__main__":
    unittest.main()
