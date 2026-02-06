from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from hashsentry.core import build_scan_result, build_snapshot


class CoreTests(unittest.TestCase):
    def test_scan_detects_added_removed_modified(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.txt").write_text("alpha", encoding="utf-8")
            (root / "b.txt").write_text("bravo", encoding="utf-8")

            baseline = build_snapshot(root)

            (root / "a.txt").write_text("alpha-updated", encoding="utf-8")
            (root / "b.txt").unlink()
            (root / "c.txt").write_text("charlie", encoding="utf-8")

            result = build_scan_result(root, baseline)
            summary = result["summary"]

            self.assertEqual(summary["added"], 1)
            self.assertEqual(summary["removed"], 1)
            self.assertEqual(summary["modified"], 1)

    def test_scan_can_exclude_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.txt").write_text("alpha", encoding="utf-8")

            baseline = build_snapshot(root)

            generated = root / "generated.json"
            generated.write_text("ignore me", encoding="utf-8")

            result = build_scan_result(root, baseline, exclude_paths={generated})
            summary = result["summary"]

            self.assertEqual(summary["added"], 0)
            self.assertEqual(summary["removed"], 0)
            self.assertEqual(summary["modified"], 0)


if __name__ == "__main__":
    unittest.main()
