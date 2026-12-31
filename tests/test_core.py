import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "core", ROOT / "src/flashforgecontrol/core.py"
)
core = importlib.util.module_from_spec(spec)
spec.loader.exec_module(core)


class Response(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


class Fake:
    def __init__(self, response):
        self.response = response
        self.request = None

    def open(self, request, timeout):
        self.request = request
        if isinstance(self.response, Exception):
            raise self.response
        return Response(self.response)


class Tests(unittest.TestCase):
    def test_light_contract_and_optional_telemetry(self):
        printer = {"host": "10.0.0.5", "serial": "serial", "code": "secret"}
        for action, target in (("light_on", "open"), ("light_off", "close")):
            fake = Fake(b'{"code":0}')
            core.control(printer, action, fake)
            self.assertEqual(fake.request.full_url, "http://10.0.0.5:8898/control")
            self.assertEqual(
                json.loads(fake.request.data)["payload"],
                {"cmd": "lightControl_cmd", "args": {"status": target}},
            )
        info = {
            "model": "Creator 5 Pro",
            "lightStatus": "close",
            "doorStatus": "open",
            "currentPrintSpeed": 0,
        }
        view = core.report(info)
        self.assertTrue(view["can_light"])
        self.assertIs(view["light"], False)
        self.assertIs(view["door_open"], True)
        self.assertEqual(view["speed"], 0)
        for bad in (True, 1, "off", [], None):
            view = core.report({**info, "lightStatus": bad, "doorStatus": bad})
            self.assertFalse(view["can_light"])
            self.assertIsNone(view["light"])
            self.assertIsNone(view["door_open"])
        self.assertFalse(core.report({**info, "model": "unknown"})["can_light"])
        self.assertIsNone(core.report({"currentPrintSpeed": False})["speed"])

    def test_report_only_confirms_a_stable_physical_station(self):
        detail = json.loads((ROOT / "tests/flashforge_detail.json").read_text())["prepare"]["detail"]
        self.assertEqual(core.report(detail)["station"], "Material station")
        self.assertFalse(core.report(dict(detail, hasMatlStation=0))["station"])
        station = dict(detail["matlStationInfo"], stateStep=1)
        self.assertFalse(core.report(dict(detail, matlStationInfo=station))["station"])
        self.assertFalse(core.report({"rightFilamentType": "PLA"})["station"])

    def test_detail_contract_and_auth(self):
        fixture = json.loads((ROOT / "tests/flashforge_detail.json").read_text())[
            "prepare"
        ]
        fake = Fake(json.dumps(fixture).encode())
        result = core.detail(
            {"host": "10.0.0.5", "serial": "serial", "code": "secret"}, fake
        )
        self.assertEqual(fake.request.full_url, "http://10.0.0.5:8898/detail")
        self.assertEqual(
            json.loads(fake.request.data),
            {"serialNumber": "serial", "checkCode": "secret"},
        )
        self.assertEqual(core.report(result)["slots"][0]["material"], "PETG")
        fake = Fake(b'{"code":1,"message":"secret"}')
        with self.assertRaises(core.AuthenticationError) as e:
            core.detail(
                {"host": "10.0.0.5", "serial": "serial", "code": "secret"}, fake
            )
        self.assertNotIn("secret", str(e.exception))

    def test_denied_permission_and_malformed_telemetry(self):
        for call in (core.camera, core.detail):
            with self.assertRaises(PermissionError):
                call(
                    {"host": "10.0.0.5", "serial": "x", "code": "y"},
                    Fake(urllib.error.URLError(PermissionError())),
                )
        self.assertIsNone(core.report({"printProgress": 1.5})["progress"])

    def test_file_lists_and_protocol_codes(self):
        printer = {"host": "10.0.0.5", "serial": "x", "code": "secret"}

        def fake(value):
            return Fake(json.dumps(value).encode())

        simple = fake({"code": 0, "gcodeList": ["part.gcode"]})
        self.assertEqual(core.files(printer, simple)[0]["name"], "part.gcode")
        self.assertEqual(simple.request.full_url, "http://10.0.0.5:8898/gcodeList")
        self.assertEqual(
            json.loads(simple.request.data),
            {"serialNumber": "x", "checkCode": "secret"},
        )
        row = {
            "gcodeFileName": "part.3mf",
            "printingTime": 420,
            "totalFilamentWeight": 12.5,
            "gcodeToolCnt": 2,
            "useMatlStation": True,
        }
        expected = {
            "name": "part.3mf",
            "printing_time": 420,
            "filament_weight": 12.5,
            "tool_count": 2,
            "uses_station": True,
        }
        for response in (
            {"code": 0, "gcodeListDetail": [row]},
            {"code": 0, "gcodeList": ["part.3mf"], "gcodeListDetail": [row]},
        ):
            self.assertEqual(core.files(printer, fake(response)), [expected])
        for names in (["../secret"], ["same", "same"], ["a"] * (core.MAX_FILES + 1)):
            with self.assertRaises(ValueError):
                core.files(printer, fake({"code": 0, "gcodeList": names}))
        for bad in (
            {"code": 0},
            {"code": 0, "gcodeListDetail": [{**row, "printingTime": True}]},
            {"code": 0, "gcodeList": [], "gcodeListDetail": [row]},
        ):
            with self.assertRaises(ValueError):
                core.files(printer, fake(bad))
        for code in (-2, -1, 2, 3):
            with self.assertRaises(core.PrinterResponseError) as error:
                core.files(printer, fake({"code": code, "message": "secret"}))
            self.assertEqual(error.exception.code, code)
            self.assertNotIn("secret", str(error.exception))
        with self.assertRaises(core.AuthenticationError):
            core.files(printer, fake({"code": 1}))

    def test_report_additional_diagnostics(self):
        result = core.report(
            {"printDuration": 90, "nozzleModel": "0.4", "remainingDiskSpace": 2.5}
        )
        self.assertEqual(
            (result["elapsed"], result["nozzle_model"], result["disk_remaining"]),
            (90, "0.4", 2.5),
        )
        self.assertIsNone(core.report({"printDuration": True})["elapsed"])

    def test_control_payload_matches_firmware(self):
        printer = {"host": "10.0.0.5", "serial": "x", "code": "y"}
        for action in ("pause", "continue", "cancel"):
            fake = Fake(b'{"code":0}')
            core.control(printer, action, fake)
            self.assertEqual(fake.request.full_url, "http://10.0.0.5:8898/control")
            self.assertEqual(
                json.loads(fake.request.data)["payload"],
                {"cmd": "jobCtl_cmd", "args": {"jobID": "", "action": action}},
            )
        with self.assertRaises(ValueError):
            core.control(printer, "start", fake)

    def test_reject_targets_redirects_and_bounds(self):
        for host in (
            "127.0.0.1",
            "8.8.8.8",
            "localhost",
            "http://10.0.0.5",
            "169.254.1.2",
            "::1",
        ):
            with self.subTest(host=host), self.assertRaises(ValueError):
                core.address(host)
        with patch.object(core.http.client, "HTTPConnection") as connection:
            response = connection.return_value.getresponse.return_value.__enter__.return_value
            response.status = 302
            response.headers = {"Location": "http://example.com"}
            with self.assertRaises(ConnectionError):
                core.detail({"host": "10.0.0.5", "serial": "x", "code": "y"})
            connection.return_value.request.assert_called_once()
        with self.assertRaises(ValueError):
            core.detail(
                {"host": "10.0.0.5", "serial": "x", "code": "y"},
                Fake(b" " * (core.MAX_RESPONSE + 1)),
            )

    def test_two_processes_cannot_commit_the_same_revision(self):
        child = """
import core, sys, time
folder = sys.argv[1]
data = core.load(folder)
input()
try:
    core.save(folder, data, deadline=time.monotonic() + .15)
except core.StorageError:
    print("locked", flush=True)
else:
    sys.exit("concurrent write was not blocked")
input()
try:
    core.save(folder, data)
except core.Conflict:
    print("conflict")
"""
        with tempfile.TemporaryDirectory() as folder:
            data = core.load(folder)
            with subprocess.Popen(
                [sys.executable, "-B", "-c", child, folder],
                cwd=ROOT / "src/flashforgecontrol", stdout=subprocess.PIPE, stdin=subprocess.PIPE, text=True,
            ) as process:
                # The child tries to save only once the parent holds the lock.
                with core.locked(folder, None, time.monotonic() + 1):
                    process.stdin.write("\n")
                    process.stdin.flush()
                    self.assertEqual(process.stdout.readline().strip(), "locked")
                core.save(folder, data)
                output = process.communicate("\n", timeout=12)[0].strip()
                self.assertEqual(process.returncode, 0)
                self.assertEqual(output, "conflict")
                self.assertEqual(core.load(folder), data)

    def test_short_paused_and_repeated_jobs(self):
        job = {"model": "AD5X", "status": "printing", "printFileName": "x", "printDuration": 2, "printProgress": .01}
        def identity(**fields):
            return core.job_identity({**job, **fields}, "cancel")

        self.assertFalse(core.same_job(identity(), identity(printDuration=4, printProgress=.02), 4))
        self.assertFalse(core.same_job(identity(), identity(), 1))
        paused = identity(status="paused", printDuration=20)
        self.assertTrue(core.same_job(paused, paused, 5))
        self.assertFalse(core.same_job(paused, paused, 19))
        self.assertTrue(core.same_job(identity(jobID=7), identity(jobID=7), 5))
        for changed in (8, None, 0, ""):
            self.assertFalse(core.same_job(identity(jobID=7), identity(jobID=changed), .1))
        with self.assertRaises(ValueError):
            identity(jobID=True)

    def test_temperature_limits_and_sparse_arrays(self):
        def temps(**data):
            return core.report(data)["temperatures"]

        self.assertEqual(temps(rightTemp=99999, platTemp=201, chamberTemp=151, platTargetTemp=True), [])
        for array in ([], [99999], [None], [None, None]):
            self.assertEqual(temps(nozzleCnt=1, nozzleTemps=array, rightTemp=212, nozzleTargetTemps=[225]),
                             [{"label": "Nozzle", "current": 212, "target": 225}])
        self.assertEqual(temps(nozzleCnt=1, nozzleTemps=[210], rightTemp=212, rightTargetTemp=240),
                         [{"label": "Nozzle", "current": 210, "target": 240}])
        self.assertEqual(temps(nozzleCnt=2, nozzleTemps=[], rightTemp=212), [])
        self.assertEqual(temps(nozzleCnt=2, nozzleTemps=[None, 205], nozzleTargetTemps=[210], rightTemp=212),
                         [{"label": "Tool 0", "current": None, "target": 210},
                          {"label": "Tool 1", "current": 205, "target": None}])

    def test_persistence_private_and_report(self):
        with tempfile.TemporaryDirectory() as folder:
            data = {
                "printers": [
                    {
                        "id": "a" * 32,
                        "name": "Bench",
                        "host": "10.0.0.5",
                        "serial": "serial",
                        "code": "secret",
                    }
                ],
                "active": "a" * 32,
            }
            core.save(folder, data)
            self.assertEqual(core.load(folder), data)
            self.assertEqual(
                os.stat(Path(folder) / "printers.json").st_mode & 0o777, 0o600
            )
        fixture = json.loads((ROOT / "tests/flashforge_detail.json").read_text())
        self.assertEqual(core.report(fixture["completed"]["detail"])["progress"], 100)
        self.assertEqual(
            core.redact({"file": "secret.3mf"}, ("secret",)), {"file": "[redacted].3mf"}
        )

    def test_camera_is_one_bounded_frame_without_credentials(self):
        printer = {"host": "10.0.0.5", "serial": "serial", "code": "secret"}
        fake = Fake(
            b"--boundary\r\nContent-Type: image/jpeg\r\n\r\n\xff\xd8abc\xff\xd9\r\n--boundary"
        )
        self.assertEqual(core.camera(printer, fake), b"\xff\xd8abc\xff\xd9")
        self.assertEqual(fake.request.full_url, "http://10.0.0.5:8080/?action=stream")
        self.assertIsNone(fake.request.data)
        self.assertNotIn("secret", str(fake.request.headers))
        with self.assertRaises(ValueError):
            core.camera(printer, Fake(b"x" * (core.MAX_RESPONSE + 1)))
        fake = Fake(
            urllib.error.HTTPError("http://10.0.0.5:8080/", 302, "redirect", {}, None)
        )
        with self.assertRaises(ConnectionError):
            core.camera(printer, fake)

    def test_station_empty_conflicts_and_active_boolean(self):
        data = {
            "matlStationInfo": {
                "currentSlot": 2,
                "slotInfos": [
                    {
                        "slotId": 1,
                        "hasFilament": True,
                        "materialName": "PLA",
                        "materialColor": "#ABCDEF",
                    },
                    {
                        "slotId": 2,
                        "hasFilament": False,
                        "materialName": "stale",
                        "materialColor": "#123456",
                    },
                    {"slotId": 3, "hasFilament": True, "materialName": "PETG"},
                    {"slotId": 3, "hasFilament": True, "materialName": "ABS"},
                    {"slotId": 4, "hasFilament": "false", "materialName": "PLA"},
                ],
            }
        }
        slots = core.report(data)["slots"]
        self.assertEqual(
            slots,
            [
                {
                    "id": 1,
                    "material": "PLA",
                    "color": "#ABCDEF",
                    "active": False,
                    "present": True,
                },
                {
                    "id": 2,
                    "material": "",
                    "color": "",
                    "active": False,
                    "present": False,
                },
            ],
        )
        data["matlStationInfo"]["currentSlot"] = True
        self.assertFalse(any(slot["active"] for slot in core.report(data)["slots"]))
        data["matlStationInfo"]["currentSlot"] = 1
        self.assertTrue(core.report(data)["slots"][0]["active"])

    def test_legacy_filaments_are_not_guessed(self):
        self.assertEqual(
            core.report({"nozzleCnt": 4, "rightFilamentType": "PLA;PETG;ABS;PLA"})[
                "slots"
            ],
            [],
        )
        self.assertEqual(
            core.report({"nozzleCnt": 1, "rightFilamentType": "PLA;PETG"})["slots"], []
        )
        self.assertEqual(
            core.report(
                {"nozzleCnt": 1, "rightFilamentType": "PLA", "leftFilamentType": "PETG"}
            )["slots"],
            [],
        )
        self.assertEqual(
            core.report({"nozzleCnt": 1, "rightFilamentType": "PLA"})["slots"][0][
                "material"
            ],
            "PLA",
        )
        self.assertEqual(
            core.report(
                {"matlStationInfo": {"slotInfos": []}, "rightFilamentType": "PLA"}
            )["slots"],
            [],
        )

    def test_nozzle_arrays_keep_each_tool_and_targets(self):
        detail = {
            "nozzleCnt": 4,
            "nozzleTemps": [200, -100, 205],
            "nozzleTargetTemps": [210, 215, 220, 225],
            "rightTemp": 190,
        }
        temps = core.report(detail)["temperatures"]
        self.assertEqual(
            temps,
            [
                {"label": "Tool 0", "current": 200.0, "target": 210.0},
                {"label": "Tool 1", "current": None, "target": 215.0},
                {"label": "Tool 2", "current": 205.0, "target": 220.0},
                {"label": "Tool 3", "current": None, "target": 225.0},
            ],
        )
        self.assertEqual(
            core.report({"nozzleCnt": 4, "rightTemp": 190})["temperatures"], []
        )
        self.assertEqual(
            core.report({"nozzleCnt": 1, "rightTemp": 190})["temperatures"][0]["label"],
            "Nozzle",
        )

    def test_temperatures_and_monotonic_job_telemetry(self):
        result = core.report(
            {"nozzleTemps": [200, 201], "nozzleTargetTemps": [210, 210], "platTemp": 60}
        )
        self.assertEqual([t["current"] for t in result["temperatures"]], [200, 201, 60])
        first = core.job_identity(
            {
                "model": "AD5X",
                "status": "printing",
                "printFileName": "x",
                "printDuration": 20,
                "printProgress": 0.2,
            },
            "pause",
        )
        after = core.job_identity(
            {
                "model": "AD5X",
                "status": "printing",
                "printFileName": "x",
                "printDuration": 21,
                "printProgress": 0.21,
            },
            "pause",
        )
        self.assertTrue(core.same_job(first, after, 1))
        self.assertFalse(core.same_job(first, after[:4] + (1, 0.01, None), 1))
        with self.assertRaises(ValueError):
            core.job_identity(
                {"model": "AD5X", "status": "printing", "printFileName": "x"}, "pause"
            )


if __name__ == "__main__":
    unittest.main()
