"""Check a built release without importing the plugin. Print its Orca Cloud notes."""

import json
import re
import sys
import tomllib
from email.parser import BytesParser
from pathlib import Path
from zipfile import ZipFile


def release_notes(tag):
    project = tomllib.loads(Path("pyproject.toml").read_text())["project"]
    name, version = project["name"], project["version"]
    if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", tag) or tag != f"v{version}":
        raise SystemExit("Expected a numeric vX.Y.Z tag matching pyproject.toml.")

    ui = json.loads(Path("ui/package.json").read_text())
    lock = json.loads(Path("ui/package-lock.json").read_text())
    for manifest in (ui, lock, lock["packages"][""]):
        if manifest["name"] != f"{name}-ui" or manifest["version"] != version:
            raise SystemExit("UI manifest does not match pyproject.toml.")

    with ZipFile(f"dist/{name}_any.whl") as wheel:
        metadata = wheel.read(f"{name}-{version}.dist-info/METADATA")
        headers = BytesParser().parsebytes(metadata, headersonly=True)
        if headers["Name"] != name or headers["Version"] != version:
            raise SystemExit("Wheel metadata does not match pyproject.toml.")
        source = wheel.read(f"{name}/__init__.py").decode()
        if f'VERSION = "{version}"' not in source.splitlines():
            raise SystemExit("Packaged plugin version does not match pyproject.toml.")

    sections = Path("CHANGELOG.md").read_text().split("\n## ")
    notes = [
        section.partition("\n")[2].strip()
        for section in sections[1:]
        if section.startswith(f"[{version}] - ")
    ]
    if len(notes) != 1 or not 1 <= len(notes[0]) <= 4000:
        raise SystemExit("Expected one changelog section of 1 to 4000 characters.")
    return notes[0]


if __name__ == "__main__":
    print(release_notes(sys.argv[1]), end="")
