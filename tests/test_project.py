import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "project", Path(__file__).resolve().parents[1] / "src/flashforgecontrol/project.py"
)
project = importlib.util.module_from_spec(spec)
spec.loader.exec_module(project)


class Host:
    def __init__(self, values):
        self.values = values
        self.keys = []

    def preset_bundle(self):
        return self

    def full_config_value(self, key):
        self.keys.append(key)
        return self.values.get(key)


class Tests(unittest.TestCase):
    def test_serialized_slots_and_missing_values(self):
        host = Host(
            {"filament_type": '"PLA";"PET;G";""', "filament_colour": '"#aabbcc";"bad"'}
        )
        self.assertEqual(
            project.read(host),
            {
                "status": "ok",
                "slots": [
                    {"slot": 1, "material": "PLA", "color": "#AABBCC"},
                    {"slot": 2, "material": "PET;G", "color": ""},
                    {"slot": 3, "material": "", "color": ""},
                ],
            },
        )
        self.assertEqual(host.keys, ["filament_type", "filament_colour"])

    def test_invalid_and_unavailable(self):
        self.assertEqual(project.read(Host({}))["status"], "unavailable")
        self.assertEqual(project.read(object())["status"], "unavailable")
        for value in ['"PLA', '"PLA";"PET', '"bad\\q"', 17, ";" * 256]:
            with self.subTest(value=value):
                self.assertEqual(
                    project.read(Host({"filament_type": value})),
                    {"status": "invalid", "slots": []},
                )

    def test_escaped_and_empty_positions(self):
        host = Host(
            {"filament_type": 'PLA;;"PET\\"G"', "filament_colour": "#123456;;#ffffff"}
        )
        slots = project.read(host)["slots"]
        self.assertEqual([s["material"] for s in slots], ["PLA", "", 'PET"G'])
        self.assertEqual([s["color"] for s in slots], ["#123456", "", "#FFFFFF"])


if __name__ == "__main__":
    unittest.main()
