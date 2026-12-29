"""Punkt 3: Der Bibliotheksname in modal-sub wird genau einmal esc()."""
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class ModalSubTests(unittest.TestCase):
    def test_library_name_is_escaped_in_modal_header(self):
        text = (ROOT / "app/static/js/detail.js").read_text()
        match = re.search(
            r'<div class="modal-sub">(?P<html>.*?)</div>',
            text,
            re.S,
        )
        self.assertIsNotNone(match)
        header = match.group("html")
        print(f"ANZEIGE: modal-sub={header}")
        self.assertIn('i.library_name ? " &middot; " + esc(i.library_name) : ""', header)
        self.assertNotIn('i.library_name ? " &middot; " + i.library_name', header)


if __name__ == "__main__":
    unittest.main()
