"""Simulated Moonraker transport and Z-Mod status contracts."""

import importlib.util
import io
import json
import sys
import types
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1] / "src" / "flashforgecontrol"
pkg = types.ModuleType("_moon_tests")
pkg.__path__ = [str(ROOT)]
sys.modules[pkg.__name__] = pkg
spec = importlib.util.spec_from_file_location(
    "_moon_tests.moonraker", ROOT / "moonraker.py"
)
moon = importlib.util.module_from_spec(spec)
spec.loader.exec_module(moon)


class Response(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


class Fake:
    def __init__(self, objects, status):
        self.calls, self.objects, self.status = [], objects, status

    def open(self, request, timeout):
        self.calls.append(request)
        result = (
            {"objects": self.objects}
            if len(self.calls) == 1
            else {"status": self.status}
        )
        return Response(json.dumps({"result": result}).encode())


class MoonrakerTests(unittest.TestCase):
    def test_queries_share_one_absolute_deadline(self):
        fake = Fake(["print_stats"], {"print_stats": {}})
        clock, timeouts = [0], []
        def slow(request, timeout):
            timeouts.append(timeout)
            clock[0] += 4
            return fake.open(request, timeout)

        with patch.object(moon.time, "monotonic", lambda: clock[0]), self.assertRaises(TimeoutError):
            moon.read({"host": "10.0.0.1", "port": 7125}, Mock(open=slow), deadline=6)
        self.assertEqual(timeouts, [5, 2])

    def test_read_only_queries_and_positions(self):
        status = {
            "print_stats": {
                "state": "printing",
                "filename": "jobs/part.gcode",
                "print_duration": 12,
                "info": {"current_layer": 3, "total_layer": 10},
            },
            "virtual_sdcard": {"progress": 0.2},
            "extruder": {"temperature": 200, "target": 210},
            "heater_bed": {"temperature": 50, "target": 60},
            "zmod_color": {
                "color_limit": 5,
                "active_tool_id": 3,
                "slots": [
                    {"ID": 1, "hasFilament": True, "Material": "PLA", "HEX": "AAFF00"},
                    {"ID": 4, "hasFilament": False},
                ],
            },
        }
        fake = Fake([*status, "gcode_macro DANGEROUS", "toolhead"], status)
        view = moon.read({"host": "10.0.0.1", "port": 7125}, fake)
        self.assertEqual([r.method for r in fake.calls], ["GET", "GET"])
        self.assertNotIn("DANGEROUS", fake.calls[1].full_url)
        self.assertIn("toolhead=extruder", fake.calls[1].full_url)
        self.assertEqual(view["file"], "part.gcode")
        self.assertEqual(view["progress"], 20)
        self.assertEqual([s["id"] for s in view["slots"]], [1, 2, 3, 4, 5])
        self.assertEqual(view["slots"][0]["color"], "#AAFF00")
        self.assertIsNone(view["slots"][1]["present"])
        self.assertFalse(view["slots"][3]["active"])
        self.assertEqual(view["temperatures"][0]["target"], 210)
        self.assertNotIn("active", view["temperatures"][0])

    def test_missing_extruder_response_does_not_make_first_tool_active(self):
        status = {"print_stats": {"state": "standby"}, "extruder": {"temperature": 210}}
        fake = Fake([*status, "extruder2"], status)
        view = moon.read({"host": "10.0.0.1", "port": 7125}, fake)
        self.assertEqual(
            view["temperatures"], [{"label": "Tool 0", "current": 210, "target": None}]
        )

    def test_afc_requires_consistent_physical_lane_sensors(self):
        base = {"ID": 1, "hasFilament": True, "Material": "PLA", "HEX": "00ABCD"}
        status = {
            "print_stats": {"state": "standby"},
            "zmod_color": {"color_limit": 1, "slots": [base], "active_tool_id": 0},
        }
        valid = {"prep": True, "load": True, "material": "ABS", "color": "#00cc00"}
        for key in ("AFC_stepper lane1", "AFC_lane lane1"):
            for lane in (
                None,
                {},
                {"prep": True},
                {**valid, "prep": 1},
                {**valid, "load": False},
            ):
                with self.subTest(key=key, lane=lane):
                    fake = Fake(
                        [*status, key],
                        {**status, key: lane} if lane is not None else dict(status),
                    )
                    slot = moon.read({"host": "10.0.0.1", "port": 7125}, fake)["slots"][
                        0
                    ]
                    self.assertEqual(
                        slot,
                        {
                            "id": 1,
                            "material": "",
                            "color": "",
                            "present": None,
                            "active": False,
                        },
                    )
                    self.assertIn(key.replace(" ", "%20"), fake.calls[1].full_url)
            slot = moon.report({**status, key: valid})["slots"][0]
            self.assertEqual(
                slot,
                {
                    "id": 1,
                    "material": "ABS",
                    "color": "#00CC00",
                    "present": True,
                    "active": True,
                },
            )
        base["Material"] = "?"
        self.assertIsNone(moon.report(status)["slots"][0]["present"])
        base["hasFilament"] = False
        self.assertIs(moon.report({**status, key: valid})["slots"][0]["present"], False)

    def test_unusable_fields_and_endpoint_denial(self):
        report = moon.report(
            {
                "print_stats": {"state": "standby", "print_duration": 10**400},
                "zmod_color": {
                    "color_limit": 1,
                    "slots": [
                        {
                            "ID": 1,
                            "Material": "PLA",
                            "hasFilament": True,
                            "HEX": "##FFFFFF",
                        }
                    ],
                },
            }
        )
        self.assertIsNone(report["elapsed"])
        self.assertEqual(report["slots"][0]["color"], "")
        with self.assertRaises(ValueError):
            moon.report({"print_stats": {"state": "printing\n"}})
        opener = Mock()
        for code in (401, 403):
            opener.open.side_effect = urllib.error.HTTPError(
                "http://example.test", code, "", {}, None
            )
            with self.assertRaises(moon.AccessDenied):
                moon.read({"host": "10.0.0.1", "port": 7125}, opener)

    def test_untrusted_or_absent_slot_contract_does_not_invent_slots(self):
        for color in (
            {"color_limit": 17, "slots": []},
            {"color_limit": 2, "slots": [{"ID": 1}, {"ID": 1}]},
            {},
            None,
        ):
            view = moon.report(
                {"print_stats": {"state": "standby"}, "zmod_color": color}
            )
            self.assertEqual(view["slots"], [])
        with self.assertRaises(ValueError):
            moon.report(
                {
                    "print_stats": {"state": "printing"},
                    "webhooks": {"state": "shutdown"},
                }
            )

    def test_missing_object_or_invalid_response_fails(self):
        with self.assertRaises(ValueError):
            moon.read({"host": "10.0.0.1", "port": 7125}, Fake([], {}))
        with self.assertRaises(TypeError):
            moon.read({"host": "10.0.0.1", "port": 7125}, Fake(["print_stats"], {}))
