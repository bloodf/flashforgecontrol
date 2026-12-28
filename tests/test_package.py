"""Check the installed archive with a simulated OrcaSlicer host."""

import base64
import csv
import hashlib
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
ARTIFACT = ROOT / "dist/flashforgecontrol_any.whl"


class PackageTest(unittest.TestCase):
    def test_installed_page_and_notices(self):
        subprocess.run([sys.executable, "scripts/build.py"], cwd=ROOT, check=True)
        first = ARTIFACT.read_bytes()
        subprocess.run([sys.executable, "scripts/build.py"], cwd=ROOT, check=True)
        self.assertEqual(first, ARTIFACT.read_bytes())
        self.assertEqual(
            (ROOT / "dist/SHA256SUMS").read_text(),
            f"{hashlib.sha256(first).hexdigest()}  {ARTIFACT.name}\n",
        )

        with tempfile.TemporaryDirectory() as directory, ZipFile(ARTIFACT) as wheel:
            (record,) = [
                name for name in wheel.namelist() if name.endswith(".dist-info/RECORD")
            ]
            rows = list(csv.reader(io.StringIO(wheel.read(record).decode())))
            self.assertCountEqual([row[0] for row in rows], wheel.namelist())
            for name, digest, size in rows:
                if name == record:
                    self.assertEqual((digest, size), ("", ""))
                    continue
                raw = wheel.read(name)
                self.assertEqual(len(raw), int(size))
                hash_text = (
                    base64.urlsafe_b64encode(hashlib.sha256(raw).digest())
                    .decode()
                    .rstrip("=")
                )
                self.assertEqual(digest, "sha256=" + hash_text)
            info = record.rsplit("/", 1)[0]
            for filename in ("LICENSE", "NOTICE.md"):
                self.assertEqual(
                    wheel.read(f"{info}/licenses/{filename}"),
                    (ROOT / filename).read_bytes(),
                )
            for vendor in ("Orca-UI-Foundation", "Manrope", "Vue", "RekaUI"):
                self.assertTrue(wheel.read(f"{info}/licenses/{vendor}.txt"))
            ifs = wheel.read(f"{info}/licenses/flashforge-ifs-orca-LICENSE.txt").decode()
            self.assertIn("Copyright (c) 2026 copersdann", ifs)
            self.assertIn("THE SOFTWARE IS PROVIDED \"AS IS\"", ifs)
            self.assertIn(b"Copyright (c) 2026 bloodf", wheel.read("flashforgecontrol/spools.py"))
            self.assertIn(b"copersdann", wheel.read("flashforgecontrol/core.py"))
            self.assertEqual(
                wheel.read("flashforgecontrol/mesh.py"),
                (ROOT / "ui/node_modules/@orca-plugins/ui-foundation/python/slim/mesh.py").read_bytes(),
            )
            self.assertIn(
                b"https://github.com/bloodf/flashforgecontrol",
                wheel.read(f"{info}/METADATA"),
            )
            wheel.extractall(directory)
            for host in ("legacy", "device"):
                subprocess.run(
                    [sys.executable, "-c", SMOKE_TEST, host], cwd=directory, check=True
                )


SMOKE_TEST = """
import sys
from pathlib import Path
from types import SimpleNamespace
pages, permissions = [], []
sys.modules['orca'] = SimpleNamespace(
    plugin=lambda cls: cls,
    pages=SimpleNamespace(PagesPluginCapabilityBase=object),
    base=object,
    host=SimpleNamespace(app_info=lambda: {'language': 'pt_BR'}, plugin=SimpleNamespace(storage=lambda: str(Path.cwd()))),
    register_capability=pages.append,
    request_permissions=lambda **values: permissions.append(values),
)
if sys.argv[1] == 'device':
    sys.modules['orca'].printer_agent = SimpleNamespace(PrinterAgentBase=object, AgentInfo=SimpleNamespace)
from flashforgecontrol import FlashforgeControl
FlashforgeControl().register_capabilities()
assert permissions == [{'threading': True, 'network': []}]
if sys.argv[1] == 'device':
    assert [c.__name__ for c in pages] == ['FlashforgePage', 'FlashforgeAgent']
    assert pages[1]().get_name() == 'Flashforge Control LAN'
else:
    assert len(pages) == 1
page = pages[0]()
assert page.get_name() == 'Flashforge Control'
assert Path(page.get_icon()).read_bytes()[16:24] == (40).to_bytes(4, 'big') * 2
page.post_message = lambda message: None
page.on_load()
html = page.get_ui()
assert 'lang="pt-BR"' in html and 'id="app"' in html and '<script' in html
assert '<script src=' not in html and len(html.encode()) <= 1_400_000
page.on_unload()
"""
