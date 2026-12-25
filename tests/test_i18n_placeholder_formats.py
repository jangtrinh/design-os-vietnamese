"""Placeholder parity for printf formats with flags, width and length modifiers."""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "shared" / "scripts" / "check_i18n_parity.py"


class PlaceholderFormatTests(unittest.TestCase):
    def rules(self, source: str, target: str):
        with tempfile.TemporaryDirectory() as tmp:
            en, vi = pathlib.Path(tmp) / "en.json", pathlib.Path(tmp) / "vi.json"
            en.write_text(json.dumps({"k": source}), encoding="utf-8")
            vi.write_text(json.dumps({"k": target}, ensure_ascii=False), encoding="utf-8")
            proc = subprocess.run([sys.executable, str(SCRIPT), str(en), str(vi), "--json"],
                                  capture_output=True, text=True, encoding="utf-8")
        self.assertNotIn("Traceback", proc.stderr)
        found = [f["rule"] for f in json.loads(proc.stdout)["findings"]]
        self.assertEqual(proc.returncode, 1 if found else 0)
        return found

    def test_dropped_placeholder_is_reported(self) -> None:
        for token in ("%lld", "%ld", "%llu", "%02d", "%5.2f", "%.1lf", "%+d", "%-10s", "%-.2f", "%,d", "%1$lld", "%@", "%d", "%s"):
            with self.subTest(token=token):
                self.assertEqual(self.rules(f"You have {token} items", "Bạn có mục"), ["I18N003"])

    def test_kept_placeholder_is_clean(self) -> None:
        for token in ("%lld", "%02d", "%5.2f", "%1$lld", "%@"):
            with self.subTest(token=token):
                self.assertEqual(self.rules(f"You have {token} items", f"Bạn có {token} mục"), [])

    def test_changed_type_is_reported(self) -> None:
        self.assertEqual(self.rules("%lld items", "%@ mục"), ["I18N003"])
        self.assertEqual(self.rules("%lld items", "%5.2f mục"), ["I18N003"])

    def test_numbered_arguments_match_unnumbered_ones(self) -> None:
        self.assertEqual(self.rules("%@ has %lld items", "%1$@ có %2$lld mục"), [])
        self.assertEqual(self.rules("%lld items in %@", "%2$@ có %1$lld mục"), [])

    def test_numbered_arguments_with_swapped_types_are_reported(self) -> None:
        self.assertEqual(self.rules("%@ has %lld items", "%2$@ có %1$lld mục"), ["I18N003"])
        self.assertEqual(self.rules("%1$lld of %2$5.2f", "%2$lld trên %1$5.2f"), ["I18N003"])

    def test_unnumbered_arguments_must_keep_count_and_order(self) -> None:
        self.assertEqual(self.rules("%s sent %s", "%s đã gửi"), ["I18N003"])
        self.assertEqual(self.rules("%@ has %lld items", "%lld mục của %@"), ["I18N003"])

    def test_literal_braces_do_not_restart_the_count(self) -> None:
        self.assertEqual(self.rules("Key {%s} = %d", "Khóa %1$s = %2$d"), [])
        self.assertEqual(self.rules("Key {%s} = %d", "Khóa {%d} = %s"), ["I18N003"])

    def test_plural_branches_may_differ_in_number(self) -> None:
        source = "{count, plural, one {%d item} other {%d items}}"
        for target in ("{count, plural, other {%d mục}}", "{count, plural, other {%1$d mục}}"):
            with self.subTest(target=target):
                self.assertEqual(self.rules(source, target), [])
        self.assertEqual(self.rules(source, "{count, plural, other {mục}}"), ["I18N003"])

    def test_arguments_inside_plural_branches_keep_their_position(self) -> None:
        numbered = "{count, plural, one {%1$@ has %2$d item} other {%1$@ has %2$d items}}"
        self.assertEqual(self.rules(numbered, "{count, plural, other {%1$@ có %2$d mục}}"), [])
        self.assertEqual(self.rules(numbered, "{count, plural, other {%2$@ có %1$d mục}}"), ["I18N003"])
        plain = "{count, plural, one {%s sent %d item} other {%s sent %d items}}"
        self.assertEqual(self.rules(plain, "{count, plural, other {%2$d mục do %1$s gửi}}"), [])
        self.assertEqual(self.rules(plain, "{count, plural, other {%d mục do %s gửi}}"), ["I18N003"])

    def test_percent_sign_in_prose_is_not_a_placeholder(self) -> None:
        self.assertEqual(self.rules("Save 50% today", "Giảm 50% hôm nay"), [])
        self.assertEqual(self.rules("50% discount, 100% fresh", "Giảm 50%, tươi 100%"), [])
        self.assertEqual(self.rules("100%% done", "Xong 100%%"), [])
        self.assertEqual(self.rules("The top 1%'s income", "Thu nhập của nhóm 1%"), [])
        self.assertEqual(self.rules("50%%discount for %d days", "Giảm 50%% trong %d ngày"), [])


if __name__ == "__main__":
    unittest.main()
