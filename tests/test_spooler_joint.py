"""Run tests/joint_spooler.py (the real Spooler beside Flashforge Control) in its own interpreter."""

import subprocess
import sys
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent


class SpoolerJointTests(unittest.TestCase):
    def test_real_spooler_producer_and_mesh(self):
        done = subprocess.run([sys.executable, "joint_spooler.py", "-v"], cwd=TESTS, capture_output=True,
                              text=True, timeout=120, check=False)
        output = done.stdout + done.stderr
        self.assertEqual(done.returncode, 0, output)
        self.assertIn("Spooler under test:", output)
        self.assertRegex(output, r"Ran [4-9] tests")
        self.assertIn("\nOK", output)
        self.assertNotIn("skipped", output)


if __name__ == "__main__":
    unittest.main()
