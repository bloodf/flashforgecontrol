import importlib.util
import io
import json
import os
import tempfile
import unittest
import urllib.error
from pathlib import Path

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
        self.assertIsNone(
            core.NoRedirect().redirect_request(
                None, None, 302, "", {}, "http://example.com"
            )
        )
        with self.assertRaises(ValueError):
            core.detail(
                {"host": "10.0.0.5", "serial": "x", "code": "y"},
                Fake(b" " * (core.MAX_RESPONSE + 1)),
            )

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
        self.assertTrue(core.same_job(first, after))
        self.assertFalse(core.same_job(first, after[:4] + (1, 0.01)))
        with self.assertRaises(ValueError):
            core.job_identity(
                {"model": "AD5X", "status": "printing", "printFileName": "x"}, "pause"
            )


if __name__ == "__main__":
    unittest.main()
