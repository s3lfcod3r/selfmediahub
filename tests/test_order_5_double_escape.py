"""Punkt 5: detail.js escaped Werte in metaItem/epDetailRow nur einmal."""
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class DoubleEscapeTests(unittest.TestCase):
    def test_no_double_escape_at_meta_call_sites(self):
        text = (ROOT / "app/static/js/detail.js").read_text()
        calls = re.findall(r"metaItem\([^;]+?;", text, re.S)
        self.assertTrue(calls)
        for call in calls:
            self.assertNotRegex(call, r"esc\((?:i|e)\.(?:library_name|resolution|video_codec|hdr|status|fsk_suggested)")
            self.assertNotIn("esc(langList(", call)
            self.assertNotIn("esc(i.genres.join", call)


if __name__ == "__main__":
    unittest.main()
