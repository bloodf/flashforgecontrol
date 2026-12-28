"""Exercise the bundled offline page with a simulated Orca host."""

import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CHROME = (
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    if sys.platform == "darwin"
    else "/usr/bin/google-chrome"
)
CHROME = Path(os.environ.get("CHROME_PATH", DEFAULT_CHROME))


@unittest.skipUnless(
    CHROME.exists() and shutil.which("node"), "Chrome or Node unavailable"
)
class PageTests(unittest.TestCase):
    def test_offline_dashboard(self):
        done = subprocess.run(
            ["node", "test-page.mjs"],
            cwd=ROOT / "ui",
            capture_output=True,
            text=True,
            timeout=45,
            check=False,
        )
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("Offline Chrome passed", done.stdout)


    def test_moonraker_dashboard(self):
        done = subprocess.run(
            ["node", "test-moonraker-page.mjs"], cwd=ROOT / "ui",
            capture_output=True, text=True, timeout=45, check=False,
        )
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("Moonraker page passed", done.stdout)

    def test_spooler_stock_on_a_narrow_window(self):
        done = subprocess.run(
            ["node", "test-spool-page.mjs"], cwd=ROOT / "ui",
            capture_output=True, text=True, timeout=45, check=False,
        )
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("Spool page passed", done.stdout)


if __name__ == "__main__":
    unittest.main()
