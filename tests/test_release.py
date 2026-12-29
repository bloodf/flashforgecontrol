"""Exercise release checks on a synthetic archive without loading plugin code."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

CHECK = Path(__file__).resolve().parents[1] / "scripts/check_release.py"


class ReleaseTests(unittest.TestCase):
    def test_release_inputs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "pyproject.toml").write_text(
                '[project]\nname="demo"\nversion="1.2.3"'
            )
            (root / "ui").mkdir()
            ui = {"name": "demo-ui", "version": "1.2.3"}
            (root / "ui/package.json").write_text(json.dumps(ui))
            lock = root / "ui/package-lock.json"
            lock.write_text(json.dumps({**ui, "packages": {"": ui}}))
            (root / "dist").mkdir()
            with ZipFile(root / "dist/demo_any.whl", "w") as wheel:
                wheel.writestr("demo/__init__.py", 'VERSION = "1.2.3"')
                wheel.writestr(
                    "demo-1.2.3.dist-info/METADATA", "Name: demo\nVersion: 1.2.3"
                )

            def check(tag):
                return subprocess.run(
                    [sys.executable, CHECK, tag],
                    cwd=root,
                    check=False,
                    text=True,
                    capture_output=True,
                )

            log = root / "CHANGELOG.md"
            log.write_text("# Changes\n## [1.2.3] - 2026-12-28\nPreview\n## Older\nOld")
            result = check("v1.2.3")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, "Preview")
            for tag in ("v1.2.4", "1.2.3", "v1.2.3-rc1"):
                self.assertNotEqual(check(tag).returncode, 0)
            log.write_text("# Changes\n## [1.2.3] - 2026-12-28\n")
            self.assertIn("changelog", check("v1.2.3").stderr)
            lock.write_text(
                json.dumps({**ui, "packages": {"": {**ui, "version": "1.2.4"}}})
            )
            self.assertIn("UI manifest", check("v1.2.3").stderr)
