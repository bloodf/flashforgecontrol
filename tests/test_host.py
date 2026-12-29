import importlib
import json
import socket
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest.mock import ANY, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


class PageBase:
    def post_message(self, message):
        self.messages.append(message)


orca = types.ModuleType("orca")
orca.pages = types.SimpleNamespace(PagesPluginCapabilityBase=PageBase)
orca.base = object
orca.plugin = lambda cls: cls
orca.register_capability = lambda cls: None
orca.request_permissions = lambda **kwargs: None
sys.modules["orca"] = orca
plugin = importlib.import_module("flashforgecontrol")


class HostTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        orca.host = types.SimpleNamespace(
            plugin=types.SimpleNamespace(storage=lambda: self.temp.name),
            app_info=lambda: {"language": "pt"},
        )
        self.page = plugin.FlashforgePage()
        self.page.messages = []
        self.page.on_load()
        self.addCleanup(self.page.on_unload)
        self.access = patch.object(plugin, "ask_access")
        self.ask = self.access.start()
        self.addCleanup(self.access.stop)
        self.send(
            id=1,
            type="save",
            name="Bench",
            host="10.1.2.3",
            serial="SERIAL",
            code="SECRET",
        )
        self.pid = self.page.config["active"]
        self.job = {
            "status": "printing",
            "printFileName": "part.gcode",
            "model": "Creator 5 Pro",
            "printDuration": 20,
            "printProgress": 0.1,
        }

    def send(self, page=None, **msg):
        page = page or self.page
        page.on_message(msg)
        deadline = time.monotonic() + 2
        while (
            not any(m["id"] == msg["id"] for m in page.messages)
            and time.monotonic() < deadline
        ):
            time.sleep(0.001)
        return next((m for m in page.messages if m["id"] == msg["id"]), None)

    def second_page(self):
        page = plugin.FlashforgePage()
        page.messages = []
        page.on_load()
        self.addCleanup(page.on_unload)
        return page

    def test_stale_windows_reconcile_removal_and_publish_names_only(self):
        from flashforgecontrol import mesh

        registry = sys.modules[mesh.REGISTRY]
        other = self.second_page()
        revision = other.config["revision"]
        self.send(id=2, type="save", printer=self.pid, name="Lab", host="", serial="", code="")
        self.assertEqual(registry.entries["flashforgecontrol"]["printers"], [{"name": "Lab"}])
        conflict = self.send(other, id=3, type="select", printer=self.pid)
        self.assertEqual(conflict["error"], "conflict")
        self.assertEqual(conflict["result"], self.page.public())
        self.assertNotIn("SECRET", json.dumps(conflict))
        self.assertEqual(self.send(other, id=4, type="remove", printer=self.pid, revision=revision)["error"], "conflict")
        self.send(id=5, type="remove", printer=self.pid)
        self.assertEqual(self.send(other, id=6, type="commands", printer=self.pid, enabled=True)["error"], "conflict")
        self.assertEqual(plugin.core.load(self.temp.name)["printers"], [])
        self.page.on_unload()
        self.assertEqual(registry.entries["flashforgecontrol"]["printers"], [])
        other.on_unload()
        self.assertNotIn("flashforgecontrol", registry.entries)

    def test_two_confirmations_serialize_final_read_and_cancel(self):
        self.send(id=2, type="commands", printer=self.pid, enabled=True)
        pages = [self.page, self.second_page()]
        live = dict(self.job, jobID=7)
        with patch.object(plugin.core, "detail", return_value=live):
            tokens = [self.send(page, id=3, type="prepare_command", action="cancel",
                                printer=self.pid)["result"]["token"] for page in pages]
        self.assertNotEqual(*tokens)
        barrier = threading.Barrier(2, timeout=.3)
        reads, sent = [], []

        def detail(*args, **kwargs):
            snapshot = live.copy()
            reads.append(snapshot["jobID"])
            try:
                barrier.wait()
            except threading.BrokenBarrierError:
                pass  # With serialized reads the first window must proceed alone.
            return snapshot

        def control(printer, action, **kwargs):
            sent.append((action, live["jobID"]))
            live["jobID"] = 8

        with patch.object(plugin.core, "detail", side_effect=detail), patch.object(plugin.core, "control", side_effect=control):
            for page, token in zip(pages, tokens):
                page.on_message({"id": 4, "type": "confirm_command", "printer": self.pid, "token": token})
            for page in pages:
                self.assertTrue(page.busy.acquire(timeout=2))
                page.busy.release()
        self.assertEqual(reads, [7, 8])
        self.assertEqual(sent, [("cancel", 7)])
        self.assertCountEqual([page.messages[-1].get("error") for page in pages], [None, "commandError"])

    def test_camera_run_is_opaque_and_stable_only_for_same_id(self):
        def run(value):
            with patch.object(plugin.core, "detail", return_value=dict(self.job, jobID=value)):
                return self.send(id=len(self.page.messages) + 1, type="refresh", printer=self.pid)["result"]["run"]

        self.assertEqual(run(7), run(7))
        self.assertNotEqual(run(7), run(8))
        self.assertNotEqual(run(7), run("7"))
        self.assertRegex(run("SECRET-10.1.2.3"), r"^[0-9a-f]{64}$")
        self.assertIsNone(run(None))
        self.assertEqual(run(False), "")

    def test_external_removal_before_prepare(self):
        self.send(id=2, type="commands", printer=self.pid, enabled=True)
        self.send(self.second_page(), id=3, type="remove", printer=self.pid)
        with patch.object(plugin.core, "detail") as detail:
            self.assertEqual(self.send(id=4, type="prepare_command", printer=self.pid, action="pause")["error"], "conflict")
            detail.assert_not_called()

    def test_external_revocation_before_and_during_final_read(self):
        for index, during in enumerate((False, True)):
            rid = 10 * (index + 1)
            self.send(id=rid, type="commands", printer=self.pid, enabled=True)
            other = self.second_page()
            def revoke(*args, other=other, **kwargs):
                self.send(other, id=1, type="commands", printer=self.pid, enabled=False)
                return self.job

            with patch.object(plugin.core, "detail", return_value=self.job) as detail, patch.object(plugin.core, "control") as control:
                token = self.send(id=rid+1, type="prepare_command", printer=self.pid, action="pause")["result"]["token"]
                if during:
                    detail.side_effect = revoke
                else:
                    revoke()
                result = self.send(id=rid+2, type="confirm_command", printer=self.pid, token=token)
                self.assertEqual(result["error"], "conflict")
                self.assertFalse(result["result"]["printers"][0]["commands"])
                self.assertEqual(detail.call_count, 2 if during else 1)
                control.assert_not_called()

    def test_reprint_during_preparation_never_dispatches(self):
        self.send(id=2, type="commands", printer=self.pid, enabled=True)
        jobs = [dict(self.job, printDuration=2, printProgress=.01), dict(self.job, printDuration=4, printProgress=.02)]
        with patch.object(plugin.core, "detail", side_effect=jobs), patch.object(plugin.core, "control") as control:
            token = self.send(id=3, type="prepare_command", printer=self.pid, action="pause")["result"]["token"]
            self.page.confirmations[token]["started"] -= 4
            self.assertEqual(self.send(id=4, type="confirm_command", printer=self.pid, token=token)["error"], "commandError")
            control.assert_not_called()

    def test_trickling_response_releases_worker_before_page_timeout(self):
        client, server = socket.socketpair()
        def trickle():
            with server:
                try:
                    server.recv(4096)
                    server.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 1000\r\n\r\n")
                    for _ in range(1000):
                        server.sendall(b" ")
                        time.sleep(.01)
                except OSError:
                    pass

        thread = threading.Thread(target=trickle, daemon=True)
        thread.start()
        with patch.object(plugin.core, "OPERATION_SECONDS", .25), patch.object(
            plugin.core.http.client.HTTPConnection, "connect", lambda conn: setattr(conn, "sock", client)
        ):
            started = time.monotonic()
            result = self.send(id=2, type="refresh", printer=self.pid)
            self.assertEqual(result["error"], "connection")
            self.assertTrue(.2 <= time.monotonic() - started < 1.5)
        self.assertFalse(self.page.busy.locked())
        self.assertIn("result", self.send(id=3, type="hello"))
        thread.join(1)
        self.assertFalse(thread.is_alive())

    def test_edit_only_reuses_credentials_on_same_endpoint(self):
        self.send(id=2, type="commands", printer=self.pid, enabled=True)
        fields = {
            "type": "save",
            "printer": self.pid,
            "name": "Lab",
            "host": "",
            "serial": "",
            "code": "",
            "record": {"host": "10.0.2.1", "name": "Other"},
        }
        result = self.send(id=3, **fields)["result"]
        self.assertEqual(
            result["printers"], [{"id": self.pid, "name": "Lab", "commands": True}]
        )
        printer = self.page.selected({"printer": self.pid})
        self.assertEqual(
            (printer["host"], printer["serial"], printer["code"]),
            ("10.1.2.3", "SERIAL", "SECRET"),
        )
        for rid, change in enumerate(
            (
                {"host": "10.1.2.4"},
                {"host": "10.1.2.4", "serial": "OTHER"},
                {"host": "10.1.2.4", "code": "NEWCODE"},
                {"serial": "OTHER"},
                {"printer": "stale"},
            ),
            4,
        ):
            self.assertEqual(
                self.send(id=rid, **{**fields, **change})["error"], "settings"
            )
        self.assertEqual(self.page.selected({"printer": self.pid}), printer)
        new = self.send(
            id=9, **{**fields, "host": "10.1.2.4", "serial": "OTHER", "code": "NEWCODE"}
        )
        self.assertFalse(new["result"]["printers"][0]["commands"])
        self.assertEqual(self.ask.call_args.args, ("10.1.2.4", 8898))
        self.assertEqual(self.page.selected({"printer": self.pid})["serial"], "OTHER")
        for private in ("SECRET", "SERIAL", "NEWCODE", "OTHER", "10.1.2.3", "10.1.2.4"):
            self.assertNotIn(private, str(self.page.messages))

    def test_files_redaction_and_printer_response_codes(self):
        args = {"printer": self.pid, "type": "files", "retry": True}
        with patch.object(
            plugin.core,
            "files",
            return_value=[{"name": "SERIAL-10.1.2.3-SECRET.gcode"}],
        ) as files:
            result = self.send(id=2, **args)["result"]
            self.assertEqual(
                result, [{"name": "[redacted]-[redacted]-[redacted].gcode"}]
            )
            self.assertEqual(self.ask.call_args.args, ("10.1.2.3", 8898))
            self.assertEqual(
                self.send(id=3, **{**args, "printer": "other"})["error"], "settings"
            )
            files.assert_called_once()
        for rid, (code, error) in enumerate(
            (
                (-1, "unsupported"),
                (-2, "lanMode"),
                (2, "printerBusy"),
                (3, "fileMissing"),
            ),
            4,
        ):
            with patch.object(
                plugin.core, "files", side_effect=plugin.core.PrinterResponseError(code)
            ):
                self.assertEqual(self.send(id=rid, **args)["error"], error)

    def test_project_read_on_gui_thread_only_for_current_printer(self):
        with (
            patch.object(plugin.threading, "Thread", side_effect=AssertionError),
            patch.object(plugin.project, "read", return_value={"slots": []}) as read,
        ):
            self.assertEqual(
                self.send(id=2, type="project", printer=self.pid)["result"],
                {"slots": []},
            )
            self.assertEqual(
                self.send(id=3, type="project", printer="other")["error"], "settings"
            )
            read.assert_called_once()
            self.assertFalse(self.page.busy.locked())

    def test_saved_printer_settings_are_private(self):
        public = self.send(id=2, type="hello")["result"]
        self.assertEqual(
            public["printers"], [{"id": self.pid, "name": "Bench", "commands": False}]
        )
        for private in ("SECRET", "SERIAL", "10.1.2.3"):
            self.assertNotIn(private, json.dumps(self.page.messages))

    def test_uncertain_command_result_is_never_retried(self):
        self.send(id=2, type="commands", printer=self.pid, enabled=True)
        with (
            patch.object(plugin.core, "detail", return_value=self.job),
            patch.object(plugin.core, "control", side_effect=TimeoutError()) as control,
        ):
            token = self.send(
                id=3, type="prepare_command", printer=self.pid, action="pause"
            )["result"]["token"]
            for rid in (4, 5):
                self.assertEqual(
                    self.send(
                        id=rid, type="confirm_command", printer=self.pid, token=token
                    )["error"],
                    "commandError",
                )
            control.assert_called_once()

    def test_light_confirmation_is_one_shot_and_bound_to_current_printer_state(self):
        detail = {"model": "Creator 5 Pro", "lightStatus": "close"}
        prepare = {"type": "prepare_command", "printer": self.pid, "action": "light_on"}
        confirm = {"type": "confirm_command", "printer": self.pid}
        with (
            patch.object(plugin.core, "detail", return_value=detail) as read,
            patch.object(plugin.core, "control") as control,
        ):
            self.assertEqual(self.send(id=2, **prepare)["error"], "commandError")
            read.assert_not_called()
            self.send(id=3, type="commands", printer=self.pid, enabled=True)
            for i, change in enumerate((
                {"lightStatus": "open"}, {"lightStatus": None},
                {"model": "AD5X"}, {"pid": 41},
            )):
                read.return_value = detail
                ticket = self.send(id=4+i*2, **prepare)["result"]
                self.assertIs(ticket["light"], False)
                self.assertNotIn("file", ticket)
                read.return_value = {**detail, **change}
                reply = self.send(id=5+i*2, token=ticket["token"], **confirm)
                self.assertEqual(reply["error"], "commandError")
            read.return_value = {**detail, "model": "Other"}
            self.assertEqual(self.send(id=12, **prepare)["error"], "commandError")
            control.assert_not_called()
            read.return_value = detail
            token = self.send(id=13, **prepare)["result"]["token"]
            self.assertTrue(self.send(id=14, token=token, **confirm)["result"]["sent"])
            self.assertEqual(self.send(id=15, token=token, **confirm)["error"], "commandError")
            control.assert_called_once_with(self.page.config["printers"][0], "light_on", deadline=ANY)

    def test_confirmation_replay_and_changed_job(self):
        self.send(id=2, type="commands", printer=self.pid, enabled=True)
        with (
            patch.object(plugin.core, "detail", return_value=self.job),
            patch.object(plugin.core, "control") as control,
        ):
            result = self.send(
                id=3, type="prepare_command", printer=self.pid, action="pause"
            )["result"]
            self.assertNotIn("SECRET", str(result))
            self.send(
                id=4, type="confirm_command", printer=self.pid, token=result["token"]
            )
            control.assert_called_once()
            self.assertEqual(
                self.send(
                    id=5,
                    type="confirm_command",
                    printer=self.pid,
                    token=result["token"],
                )["error"],
                "commandError",
            )
            token = self.send(
                id=6, type="prepare_command", printer=self.pid, action="cancel"
            )["result"]["token"]
            self.job["printFileName"] = "another.gcode"
            self.assertEqual(
                self.send(id=7, type="confirm_command", printer=self.pid, token=token)[
                    "error"
                ],
                "commandError",
            )
            self.assertEqual(control.call_count, 1)

    def test_permission_retry_dismiss_and_locale(self):
        self.assertEqual(self.ask.call_args.args, ("10.1.2.3", 8898))
        self.assertIn('lang="pt-BR"', self.page.get_ui())
        self.send(id=2, type="commands", printer=self.pid, enabled=True)
        with (
            patch.object(plugin.core, "detail", return_value=self.job),
            patch.object(plugin.core, "control") as control,
        ):
            token = self.send(
                id=3,
                type="prepare_command",
                printer=self.pid,
                action="pause",
                retry=True,
            )["result"]["token"]
            self.send(id=4, type="dismiss")
            self.assertEqual(
                self.send(id=5, type="confirm_command", printer=self.pid, token=token)[
                    "error"
                ],
                "commandError",
            )
            control.assert_not_called()
        self.ask.side_effect = PermissionError()
        self.assertEqual(
            self.send(id=6, type="refresh", printer=self.pid, retry=True)["error"],
            "permission",
        )

    def test_busy_revokes_pending_and_unload_suppresses_reply(self):
        self.send(id=2, type="commands", printer=self.pid, enabled=True)
        entered, release = threading.Event(), threading.Event()

        def detail(_, **kwargs):
            entered.set()
            release.wait(2)
            return self.job

        with patch.object(plugin.core, "detail", side_effect=detail):
            self.page.on_message(
                {
                    "id": 3,
                    "type": "prepare_command",
                    "printer": self.pid,
                    "action": "pause",
                }
            )
            self.assertTrue(entered.wait(1))
            self.assertEqual(
                self.send(id=4, type="select", printer=self.pid)["error"], "busy"
            )
            self.page.on_unload()
            release.set()
            deadline = time.monotonic() + 2
            while self.page.busy.locked() and time.monotonic() < deadline:
                time.sleep(0.001)
            self.assertFalse(self.page.confirmations)
            self.assertFalse(any(m["id"] == 3 for m in self.page.messages))

    def test_revocation_during_final_read_blocks_command(self):
        self.send(id=2, type="commands", printer=self.pid, enabled=True)
        entered, release = threading.Event(), threading.Event()
        with (
            patch.object(plugin.core, "detail", return_value=self.job) as detail,
            patch.object(plugin.core, "control") as control,
        ):
            token = self.send(
                id=3, type="prepare_command", printer=self.pid, action="pause"
            )["result"]["token"]

            def wait_detail(_, **kwargs):
                entered.set()
                release.wait(2)
                return self.job

            detail.side_effect = wait_detail
            self.page.on_message(
                {
                    "id": 4,
                    "type": "confirm_command",
                    "printer": self.pid,
                    "token": token,
                }
            )
            self.assertTrue(entered.wait(1))
            self.send(id=5, type="dismiss")
            release.set()
            deadline = time.monotonic() + 2
            while self.page.busy.locked() and time.monotonic() < deadline:
                time.sleep(0.001)
            control.assert_not_called()

    def test_network_errors_are_distinct(self):
        with patch.object(plugin.core, "detail", side_effect=PermissionError()):
            self.assertEqual(
                self.send(id=2, type="refresh", printer=self.pid)["error"], "permission"
            )
        with patch.object(
            plugin.core, "detail", side_effect=plugin.core.AuthenticationError()
        ):
            self.assertEqual(
                self.send(id=3, type="refresh", printer=self.pid)["error"], "auth"
            )

    def test_storage_invalid_preserved_and_duplicates_rejected(self):
        path = Path(self.temp.name) / "printers.json"
        before = path.read_bytes()
        self.assertEqual(
            self.send(
                id=2, type="save", name="Other", host="10.1.2.3", serial="x", code="y"
            )["error"],
            "settings",
        )
        self.assertEqual(path.read_bytes(), before)
        path.write_text("{broken")
        page = self.second_page()
        self.assertEqual(self.send(page, id=3, type="hello")["error"], "storage")
        self.assertEqual(self.send(id=4, type="remove", printer=self.pid)["error"], "storage")
        self.assertEqual(path.read_text(), "{broken")
        path.write_bytes(before)
        self.assertEqual(self.send(page, id=5, type="hello")["result"], self.page.public())

    def test_explicit_readonly_profile(self):
        response = self.send(id=101, type='save', name='Moon', host='10.1.2.4', kind='moonraker', port=7125)
        pid = response['result']['active']
        self.ask.assert_called_with('10.1.2.4', 7125)
        self.assertEqual(self.page.selected({'printer': pid})['kind'], 'moonraker')
        self.assertEqual(self.send(id=102, type='commands', printer=pid, enabled=True)['error'], 'settings')
        with patch.object(plugin.moonraker, 'read', return_value={'status': 'printing', 'file': '10.1.2.4.gcode'}) as read:
            result = self.send(id=103, type='refresh', printer=pid, retry=True)['result']
            self.assertEqual(result['file'], '[redacted].gcode')
            read.assert_called_once()
        for rid, kind in enumerate(('files', 'camera', 'prepare_command', 'confirm_command'), 104):
            self.assertIn('error', self.send(id=rid, type=kind, printer=pid, retry=True))
        self.assertEqual(self.send(id=109, type='save', printer=pid, name='Changed', host='', serial='x', code='y')['error'], 'settings')
        with patch.object(plugin.moonraker, "read", side_effect=plugin.moonraker.AccessDenied):
            self.assertEqual(self.send(id=110, type="refresh", printer=pid)["error"], "moonDenied")
        self.send(id=111, type="save", printer=pid, kind="moonraker", name="Changed",
                  host="", port=7126, serial="unused", code="unused")
        self.ask.assert_called_with("10.1.2.4", 7126)
        self.assertEqual(self.page.selected({"printer": pid}), {
            "id": pid, "kind": "moonraker", "name": "Changed", "host": "10.1.2.4",
            "port": 7126, "commands": False,
        })

    def test_refresh_shows_spooler_stock_read_only_and_reloads_cleanly(self):
        from flashforgecontrol import mesh

        station = {"model": "AD5X", "status": "ready", "hasMatlStation": 1, "matlStationInfo": {
            "slotCnt": 4, "stateAction": 0, "stateStep": 0, "currentLoadSlot": 0, "slotInfos": [
                {"slotId": i, "hasFilament": True, "materialName": "PLA", "materialColor": "#F82D29"}
                for i in (1, 2, 3, 4)]}}
        rows = [{"id": 7, "filament_id": 3, "name": "Matte Red", "material": "PLA", "colour": "F82D29",
                 "colours": [], "remaining": 640.0, "location": "bench a2"},
                {"id": 8, "filament_id": 4, "name": "Shelf", "material": "PLA", "colour": "F82D29",
                 "colours": [], "remaining": 10.0, "location": "Shelf"}]
        spooler = mesh.Mesh("spooler", "Spooler", "0.48.4")
        self.addCleanup(spooler.leave)

        def refresh(rid):
            with patch.object(plugin.core, "detail", return_value=station):
                return self.send(id=rid, type="refresh", printer=self.pid)["result"]["spools"]

        self.assertEqual(refresh(20), {"state": "absent", "plugin": "flashforgecontrol",
                                       "family": "flashforge-lan", "port": 8898, "slots": []})
        source = {"v": 1, "source": "spoolman", "origin": "http://spoolman.invalid:7912", "gen": 1,
                  "ts": time.time(), "rows": rows, "error": ""}
        spooler.join(caps={"spool_source": source})
        shown = refresh(21)
        self.assertEqual(shown["slots"], [{"slot": 2, "spool": {"id": 7, "name": "Matte Red", "remaining": 640.0}}])
        self.assertNotIn("spoolman.invalid", json.dumps(shown))
        self.assertNotIn("Shelf", json.dumps(shown))
        spooler.update(caps={"spool_source": {**source, "ts": time.time(), "rows": rows[1:]}})
        self.assertEqual(refresh(22)["slots"], [])
        spooler.update(caps={"spool_source": {**source, "ts": time.time() - 200}})
        self.assertEqual(refresh(23)["state"], "stale")
        self.page.on_unload()
        self.assertIsNone(self.page.stock)
        self.page.on_load()
        spooler.update(caps={"spool_source": {**source, "ts": time.time()}})
        self.assertEqual(refresh(24)["slots"][0]["spool"]["id"], 7)
        registry = sys.modules[mesh.REGISTRY]
        self.assertEqual(sorted(registry.entries), ["flashforgecontrol", "spooler"])
        self.assertEqual(registry.inbox.get("spooler", []), [])

if __name__ == "__main__":
    unittest.main()
