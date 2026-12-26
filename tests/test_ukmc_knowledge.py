#!/usr/bin/env python3
"""Tests that knowledge/ conforms to UKMC.v1 and passes verify_ukmc (and knowledge_builder when available)."""

from __future__ import annotations

import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
KNOWLEDGE_ROOT = REPO_ROOT / "knowledge"
VERIFY_UKMC = REPO_ROOT / "tools" / "verify_ukmc.py"
ANCHOR_QUOTE_RE = re.compile(r'<!--\s*ease:source\s[^>]*?quote="([^"]+)"')
SIBLING_KB_SRC = REPO_ROOT.parent / "design-os-knowledge-builder" / "src"


class UKMCKnowledgeBaseTests(unittest.TestCase):
    def test_portable_ukmc_verifier_and_stopping_gate(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(VERIFY_UKMC), "--root", str(KNOWLEDGE_ROOT), "--run-id", "vn-design-os-261026"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        # The latest independent review (review.json) passed, so the portable verifier
        # reaches STOP_SUFFICIENT with every structural check holding.
        self.assertEqual(proc.returncode, 0, f"verify_ukmc.py:\n{proc.stdout}\n{proc.stderr}")
        output = proc.stdout + proc.stderr
        failures = [line for line in output.splitlines() if line.startswith("FAIL:")]
        self.assertEqual(failures, [])
        self.assertIn("files: 18", proc.stdout)
        self.assertIn("verified_claims: 65/65", proc.stdout)
        self.assertIn("independent_sources: 28", proc.stdout)
        self.assertIn("failures: 0", proc.stdout)
        self.assertIn("Decision: STOP_SUFFICIENT", proc.stdout)

        # Same minimum as the knowledge builder: a shorter quote is too thin to check a claim against.
        quotes = [
            (path.name, quote)
            for path in sorted(KNOWLEDGE_ROOT.glob("*.md"))
            for quote in ANCHOR_QUOTE_RE.findall(path.read_text(encoding="utf-8"))
        ]
        self.assertIn(f"anchors: {len(quotes)} ", proc.stdout)
        self.assertEqual([item for item in quotes if len(item[1].split()) < 6 or len(item[1]) < 30], [])

    def test_sibling_knowledge_builder_if_installed(self) -> None:
        if not SIBLING_KB_SRC.is_dir():
            return
        env = dict(os.environ, PYTHONPATH=str(SIBLING_KB_SRC))
        # This older run has no capture records for its 28 sources, and its review record
        # predates the builder's current format. The builder counts neither, so its
        # stricter gate stays DEEPEN (exit 2).
        gate = ["gate", "--root", str(KNOWLEDGE_ROOT), "--run-id", "vn-design-os-261026"]
        for args, returncode, expected in (
            (["verify", str(KNOWLEDGE_ROOT), "--claims"], 0, ("failures: 0",)),
            (gate, 2, ("Hard Gates Passed: False", "Decision: DEEPEN", "unattested sources: 28")),
        ):
            proc = subprocess.run(
                [sys.executable, "-m", "knowledge_builder.cli", *args],
                cwd=str(REPO_ROOT),
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, returncode, f"{args} failed:\n{proc.stdout}\n{proc.stderr}")
            for text in expected:
                self.assertIn(text, proc.stdout)


if __name__ == "__main__":
    unittest.main()
