"""Build the OrcaSlicer install archive from the compiled offline Vue page."""

import ast
import base64
import csv
import hashlib
import io
import tomllib
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = "flashforgecontrol"
SRC = ROOT / "src" / PACKAGE


def build():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    version = project["version"]
    if (
        project["name"] != PACKAGE
        or f'VERSION = "{version}"' not in (SRC / "__init__.py").read_text()
    ):
        raise SystemExit("Plugin version does not match pyproject.toml.")
    page_path = SRC / "index.html"
    if not page_path.is_file():
        raise SystemExit("Build the Vue page first with npm run build in ui/.")
    page = page_path.read_bytes()
    if len(page) > 1_400_000:
        raise SystemExit("Offline page exceeds the WebView message budget.")
    info = f"{PACKAGE}-{version}.dist-info"
    files = {
        f"{PACKAGE}/{path.name}": path.read_bytes() for path in sorted(SRC.glob("*.py"))
    }
    for name, data in files.items():
        ast.parse(data, filename=name)
    files[f"{PACKAGE}/index.html"] = page
    files[f"{PACKAGE}/icon.png"] = (SRC / "icon.png").read_bytes()
    files[f"{info}/METADATA"] = (
        f"Metadata-Version: 2.4\nName: {PACKAGE}\nVersion: {version}\n"
        f"Summary: {project['description']}\nLicense-Expression: {project['license']}\n"
        f"Author: {project['authors'][0]['name']}\n"
        f"Project-URL: Source, https://github.com/bloodf/{PACKAGE}\n"
        f"Requires-Python: {project['requires-python']}\n"
        "License-File: LICENSE\nLicense-File: NOTICE.md\n"
    ).encode()
    files[f"{info}/WHEEL"] = (
        b"Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n"
    )
    files[f"{info}/top_level.txt"] = PACKAGE.encode() + b"\n"
    for name in ("LICENSE", "NOTICE.md"):
        files[f"{info}/licenses/{name}"] = (ROOT / name).read_bytes()
    vendor = ROOT / "ui" / "node_modules" / "@orca-plugins" / "ui-foundation"
    # mesh.py is the foundation's python/slim/mesh.py, copied unchanged from the pinned ui/package.json tag.
    if (SRC / "mesh.py").read_bytes() != (vendor / "python" / "slim" / "mesh.py").read_bytes():
        raise SystemExit("src/flashforgecontrol/mesh.py differs from Orca UI Foundation's python/slim/mesh.py.")
    for path in sorted((ROOT / "licenses").glob("*.txt")):
        files[f"{info}/licenses/{path.name}"] = path.read_bytes()
    files[f"{info}/licenses/Orca-UI-Foundation.txt"] = (vendor / "LICENSE").read_bytes()
    notices = sorted((vendor / "licenses").glob("*.txt"))
    if len(notices) < 12:
        raise SystemExit("Incomplete UI notices. Run npm ci --ignore-scripts in ui/.")
    for path in notices:
        files[f"{info}/licenses/{path.name}"] = path.read_bytes()

    manifest = io.StringIO()
    writer = csv.writer(manifest, lineterminator="\n")
    for name, data in sorted(files.items()):
        digest = (
            base64.urlsafe_b64encode(hashlib.sha256(data).digest()).decode().rstrip("=")
        )
        writer.writerow((name, "sha256=" + digest, len(data)))
    record = f"{info}/RECORD"
    writer.writerow((record, "", ""))
    files[record] = manifest.getvalue().encode()

    dest = ROOT / "dist"
    dest.mkdir(exist_ok=True)
    artifact = dest / f"{PACKAGE}_any.whl"
    with ZipFile(artifact, "w", ZIP_DEFLATED) as archive:
        for name, data in sorted(files.items()):
            entry = ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            entry.external_attr = 0o644 << 16
            archive.writestr(entry, data, ZIP_DEFLATED, compresslevel=9)
    (dest / "SHA256SUMS").write_text(
        f"{hashlib.sha256(artifact.read_bytes()).hexdigest()}  {artifact.name}\n"
    )
    return artifact


if __name__ == "__main__":
    print(build())
