"""Statische Tests fuer die sicherere Frontend-Ausgabe."""
import os
import shutil
import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class FrontendTests(unittest.TestCase):
    def test_detail_escapes_dynamic_values(self):
        text = (ROOT / "app/static/js/detail.js").read_text()
        self.assertIn("trustedHtml ? v : esc(v)", text)
        self.assertIn('configValue("primary_lang", "ger")', text)
        self.assertIn('configValue("fsk_enabled", true)', text)

    def test_sync_label_shows_spinner_but_keeps_text_safe(self):
        text = (ROOT / "app/static/js/common.js").read_text()
        self.assertIn("var SPINNER = '<span class=\"spin\"", text)
        self.assertIn('if (showSpinner) { label.innerHTML = SPINNER; }', text)
        self.assertIn('label.appendChild(document.createTextNode(txt));', text)
        self.assertIn('setLabel(phaseText(s), true);', text)
        self.assertIn('setLabel(T("sync.starting"), true);', text)

    def test_javascript_syntax_is_valid(self):
        for relative in ("app/static/js/detail.js", "app/static/js/common.js"):
            path = ROOT / relative
            self.assertTrue(path.exists())
            node = os.environ.get("NODE_BINARY", "node")
            if not shutil.which(node):
                self.skipTest("Node ist in dieser Testumgebung nicht installiert")
            result = subprocess.run([node, "--check", str(path)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
