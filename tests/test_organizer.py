"""Unit tests for planning and applying organization operations."""

import os
import tempfile
import unittest
from pathlib import Path

from src.ai_file_organizer import apply_plan, category_for, clean_name, plan_files


class OrganizerTests(unittest.TestCase):
    def test_category_for_known_and_unknown_types(self):
        self.assertEqual(category_for(Path("photo.JPG")), "Images")
        self.assertEqual(category_for(Path("mystery.xyz")), "Other")

    def test_clean_name_keeps_extension_and_removes_path(self):
        self.assertEqual(clean_name('"../Quarterly Report.pdf"', ".pdf"), "Quarterly Report.pdf")
        with self.assertRaises(ValueError):
            clean_name("../", ".txt")

    def test_plan_is_top_level_and_date_bucketed(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "photo.jpg").write_text("image")
            nested = root / "already" / "nested.txt"
            nested.parent.mkdir()
            nested.write_text("skip")
            planned = plan_files(root)
            self.assertEqual(len(planned), 1)
            self.assertEqual(planned[0].destination.parent.parent.name, "Images")
            self.assertRegex(planned[0].destination.parent.name, r"^\d{4}-\d{2}$")

    def test_apply_moves_without_overwriting_existing_file(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "report.txt"
            source.write_text("source")
            destination = root / "Documents" / "report.txt"
            destination.parent.mkdir()
            destination.write_text("existing")
            planned = plan_files(root, "type")
            moved, errors = apply_plan(planned)
            self.assertEqual((moved, errors), (1, []))
            self.assertTrue((destination.parent / "report (1).txt").exists())
            self.assertEqual(destination.read_text(), "existing")


if __name__ == "__main__":
    unittest.main()
