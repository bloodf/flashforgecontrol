import importlib.util
import json
import queue
import subprocess
import sys
import tempfile
import threading
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

PACKAGE = Path(__file__).resolve().parents[1] / "src/flashforgecontrol"
FIRST = "1" * 32
SECOND = "2" * 32


class AgentInfo:
    def __init__(self, id, name, version, description):
        self.id = id
        self.name = name
        self.version = version
        self.description = description


class DetectResult:
    __slots__ = (
        "bind_state",
        "connect_type",
        "dev_id",
        "dev_name",
        "model_id",
        "version",
    )


class AgentTests(unittest.TestCase):
    def setUp(self):
        sockets = patch(
            "socket.socket",
            side_effect=AssertionError("Agent tests do not open sockets"),
        )
        sockets.start()
        self.addCleanup(sockets.stop)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.orca = types.ModuleType("orca")
        self.orca.host = types.SimpleNamespace(
            plugin=types.SimpleNamespace(storage=lambda: str(self.folder))
        )
        self.orca.printer_agent = types.SimpleNamespace(
            PrinterAgentBase=type("Base", (), {}),
            AgentInfo=AgentInfo,
            FilamentSyncMode=types.SimpleNamespace(Subscription=object()),
        )
        self.module = self.load_agent(self.orca)
        self.save_devices()
        network = patch.object(
            self.module.core, "detail", side_effect=ConnectionError("offline")
        )
        network.start()
        self.addCleanup(network.stop)
        self.agent = self.module.FlashforgeAgent()
        self.agent.on_load()
        self.view = self.module.core.report(
            {
                "status": "printing",
                "firmwareVersion": "2.0",
                "printFileName": "private-code.gcode",
                "printProgress": 0.25,
                "rightTemp": 195,
            }
        )

    def test_agent_alone_republishes_external_rename_and_removal(self):
        self.addCleanup(self.agent.on_unload)
        reader = self.module.spools.Reader
        registry = self.module.spools._mesh._registry()
        publisher = reader._publisher
        writer = """
import core, sys
folder, name = sys.argv[1:]
config = core.load(folder)
if name:
    config["printers"][0]["name"] = name
else:
    config.update(printers=[], active="")
core.save(folder, config)
"""
        for name, expected in [("Renamed", ["Renamed", "Desk"]), ("", [])]:
            old = self.module.core.load(self.folder)
            subprocess.run([sys.executable, "-B", "-c", writer, str(self.folder), name],
                           cwd=PACKAGE, check=True, timeout=5)
            self.assertEqual([d["name"] for d in self.agent._devices().values()], expected)
            self.assertEqual(registry.entries["flashforgecontrol"]["printers"], [{"name": n} for n in expected])
            self.agent._stock.publish(self.folder, old["revision"])
            self.assertIs(reader._publisher, publisher)
            self.assertEqual(reader._users, 1)
            publisher.beat()
            self.assertEqual(registry.entries["flashforgecontrol"]["printers"], [{"name": n} for n in expected])

    def test_device_nozzle_never_guesses_from_station_or_first_tool(self):
        device = {"host": "10.1.2.4"}
        def payload(view):
            return json.loads(self.module._status(device, view))["print"]

        single = self.module.core.report({"nozzleCnt": 1, "nozzleTemps": [], "rightTemp": 212, "platTemp": 99999})
        self.assertEqual(payload(single)["nozzle_temper"], 212)
        self.assertNotIn("bed_temper", payload(single))
        native = self.module.core.report({
            "model": "Creator 5", "nozzleCnt": 4, "nozzleTemps": [190, 210],
            "nozzleTargetTemps": [195, 220], "matlStationInfo": {"currentSlot": 1},
        })
        self.assertNotIn("nozzle_temper", payload(native))
        self.assertNotIn("nozzle_target_temper", payload(native))
        status = {
            "print_stats": {"state": "printing"},
            "extruder": {"temperature": 188, "target": 190},
            "extruder2": {"temperature": 215, "target": 220},
            "heater_bed": {"temperature": 50},
        }
        for head in (None, {}, {"extruder": "extruder3"}, {"extruder": "heater_bed"}):
            view = self.module.moonraker.report({**status, "toolhead": head})
            self.assertNotIn("nozzle_temper", payload(view))
            self.assertEqual(payload(view)["bed_temper"], 50)
        view = self.module.moonraker.report({**status, "toolhead": {"extruder": "extruder2"}})
        self.assertTrue(view["temperatures"][1]["active"])
        self.assertEqual(payload(view)["nozzle_temper"], 215)
        self.assertEqual(payload(view)["nozzle_target_temper"], 220)

    def test_moonraker_probe_and_sparse_device_status(self):
        device = {"kind": "moonraker", "host": "10.1.2.4", "port": 7125}
        view = self.module.moonraker.report({
            "print_stats": {"state": "printing", "filename": "10.1.2.4.gcode"},
            "AFC_stepper lane2": {"prep": True, "load": False},
            "zmod_color": {"color_limit": 5, "active_tool_id": 4, "slots": [
                {"ID": 1, "hasFilament": True, "Material": "PLA", "HEX": "FFFFFF"},
                {"ID": 2, "hasFilament": True, "Material": "ABS", "HEX": "123456"},
                {"ID": 5, "hasFilament": True, "Material": "PETG", "HEX": "FF0000"},
            ]},
        })
        with patch.object(self.module.moonraker, "read", return_value=view) as read:
            result = self.module._probe(device)
        read.assert_called_once_with(device)
        self.module.core.detail.assert_not_called()
        status = json.loads(self.module._status(device, result))["print"]
        self.assertEqual(status["gcode_file"], "[redacted].gcode")
        self.assertEqual(status["gcode_state"], "RUNNING")
        idle = json.loads(self.module._status(device, {**result, "status": "standby"}))
        self.assertEqual(idle["print"]["gcode_state"], "IDLE")
        self.assertEqual(status["ams"]["tray_exist_bits"], "11")
        units = status["ams"]["ams"]
        self.assertEqual(len(units), 2)
        self.assertEqual(units[0]["tray"][1]["tray_slot_placeholder"], "1")
        self.assertEqual(units[1]["tray"][0]["tray_type"], "PETG")
        self.assertFalse(status["support_send_to_sd"])

    def tearDown(self):
        self.finish_worker()

    def load_agent(self, host):
        package = types.ModuleType("_flashforgecontrol_isolated")
        package.__path__ = [str(PACKAGE)]
        package.VERSION = "1.2.3"
        snapshot = patch.dict(sys.modules, {package.__name__: package, "orca": host})
        snapshot.start()
        self.addCleanup(snapshot.stop)
        spec = importlib.util.spec_from_file_location(
            package.__name__ + ".agent", PACKAGE / "agent.py"
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def finish_worker(self):
        worker = self.agent._worker
        self.agent.on_unload()
        if worker is not None:
            worker.join(timeout=2)
            self.assertFalse(worker.is_alive())

    def connect(self, dev_id=FIRST, host="10.8.0.1", port=""):
        return self.agent.connect_printer(
            types.SimpleNamespace(
                dev_id=dev_id,
                host=host,
                port=port,
                use_ssl=False,
            )
        )

    @staticmethod
    def callbacks_only(scheduled):
        # The host queue as these tests drain it: only the emitted callbacks, not the agent's preset reads.
        return lambda fn: scheduled.put(fn) if fn.__name__ == "deliver" else None

    def job(self, dev_id=FIRST, address="10.8.0.1", project="verify_job"):
        return types.SimpleNamespace(
            dev_id=dev_id,
            dev_ip=address,
            connection_type="lan",
            project_name=project,
            filename="/missing/artifact.gcode.3mf",
        )

    def test_agent_requires_complete_embedded_capability(self):
        self.assertIsNone(self.load_agent(types.ModuleType("orca")).FlashforgeAgent)
        minimal = types.SimpleNamespace(
            printer_agent=types.SimpleNamespace(PrinterAgentBase=object)
        )
        self.assertIsNone(self.load_agent(minimal).FlashforgeAgent)
        self.assertEqual(self.agent.get_agent_info().id, "flashforgecontrol")
        self.assertEqual(self.agent.get_agent_info().version, "1.2.3")
        self.assertIs(
            self.agent.get_filament_sync_mode(),
            self.orca.printer_agent.FilamentSyncMode.Subscription,
        )

    def station_status(self, raw):
        device = self.agent._devices()[FIRST]
        with patch.object(self.module.core, "detail", return_value=raw) as fetch:
            view = self.module._probe(device)
            status = json.loads(self.module._status(device, view))["print"]
        fetch.assert_called_once_with(device)
        return status["ams"]

    def test_ifs_preserves_slots_and_clears_unreported_material(self):
        slot = {
            "slotId": 4,
            "materialName": "PETG",
            "materialColor": "#000000",
            "hasFilament": True,
        }
        station = {
            "slotCnt": 4,
            "slotInfos": [
                slot,
                dict(slot, slotId=2, hasFilament=False),
                dict(slot, slotId=1, materialName="PLA", materialColor="#12ef56"),
                dict(slot, slotId=3, hasFilament=None),
            ],
        }
        raw = {
            "status": "ready",
            "model": "AD5X",
            "hasMatlStation": 1,
            "matlStationInfo": station,
        }
        data = self.station_status(raw)
        self.assertEqual((data["ams_exist_bits"], data["tray_exist_bits"]), ("1", "9"))
        (unit,) = data["ams"]
        self.assertEqual((unit["id"], unit["display_name"]), ("0", "IFS"))
        a, b, c, d = unit["tray"]
        self.assertEqual([x["id"] for x in unit["tray"]], list("0123"))
        self.assertEqual(
            (a["tray_info_idx"], a["tray_color"], a["cols"]),
            ("OFDSrzZ8", "12EF56FF", ["12EF56FF"]),
        )
        self.assertEqual(
            (d["tray_info_idx"], d["tray_color"]), ("OFYPdQJh", "000000FF")
        )
        self.assertNotIn("tray_slot_placeholder", d)
        for tray in [b, c]:
            self.assertEqual(
                (tray["tray_slot_placeholder"], tray["tray_color"]), ("1", "00000000")
            )
        station["slotInfos"] = [dict(slot, hasFilament=False)]
        self.assertEqual(self.station_status(raw)["tray_exist_bits"], "0")
        station.clear()
        self.assertEqual(
            self.station_status(raw),
            {
                "ams": [],
                "ams_exist_bits": "0",
                "tray_exist_bits": "0",
                "calibrate_remain_flag": False,
            },
        )

    def test_ifs_ambiguous_data_never_selects_a_preset(self):
        item = {
            "slotId": 1,
            "materialName": "PLA",
            "materialColor": "#ff0000",
            "hasFilament": True,
        }
        station = {
            "slotCnt": 4,
            "slotInfos": [
                item,
                dict(item, materialName="PETG"),
                dict(item, slotId=2, materialColor="#1234"),
                dict(item, slotId=3, materialName="PLA+"),
                dict(item, slotId=4, materialName="TPU"),
            ],
        }
        raw = {"status": "ready", "model": "AD5X", "matlStationInfo": station}
        data = self.station_status(raw)
        self.assertEqual(data["tray_exist_bits"], "E")
        trays = data["ams"][0]["tray"]
        self.assertTrue(all(t["tray_info_idx"] == "" for t in trays))
        self.assertTrue(all(t["tray_slot_placeholder"] == "1" for t in trays))
        self.assertEqual(
            [t["tray_color"] for t in trays],
            ["00000000", "00000000", "FF0000FF", "FF0000FF"],
        )
        station["slotInfos"] = [dict(item, materialName="PLA" + " " * 32 + "CF")]
        tray = self.station_status(raw)["ams"][0]["tray"][0]
        self.assertEqual(tray["tray_info_idx"], "")
        station["slotInfos"] = [item]
        for fields in (
            {"slotCnt": 5},
            {"currentLoadSlot": 3},
            {"stateAction": 1},
            {"stateAction": False},
            {"stateStep": 2},
        ):
            with self.subTest(fields=fields):
                self.assertEqual(
                    self.station_status(
                        dict(raw, matlStationInfo=dict(station, **fields))
                    )["ams"],
                    [],
                )
        self.assertEqual(self.station_status(dict(raw, hasMatlStation=0))["ams"], [])
        self.assertEqual(
            self.station_status(dict(raw, model="Adventurer 5M"))["ams"], []
        )

    def test_creator_station_uses_physical_slots_even_during_tool_changes(self):
        data = json.loads(
            (PACKAGE.parents[1] / "tests/flashforge_detail.json").read_text()
        )
        for key in ("prepare", "completed", "toolhead1", "toolhead4"):
            with self.subTest(key=key):
                raw = data[key]["detail"]
                status = self.station_status(raw)
                self.assertEqual(status["tray_exist_bits"], "F")
                (unit,) = status["ams"]
                self.assertEqual(unit["display_name"], "Material station")
                self.assertEqual([tray["id"] for tray in unit["tray"]], list("0123"))
                for slot in raw["matlStationInfo"]["slotInfos"]:
                    tray = unit["tray"][slot["slotId"] - 1]
                    self.assertEqual(tray["tray_type"], slot["materialName"])
                    self.assertEqual(
                        tray["tray_color"], slot["materialColor"][1:].upper() + "FF"
                    )

    def test_saved_discovery_and_manual_bind(self):
        rows = []
        self.agent.set_on_ssdp_msg_fn(lambda raw: rows.append(json.loads(raw)))
        with patch.object(self.module, "_probe", return_value=self.view) as probe:
            self.assertTrue(self.agent.start_discovery(False, False))
            self.assertTrue(self.agent.start_discovery(True, False))
            self.assertEqual([row["dev_id"] for row in rows], [FIRST, SECOND])
            self.assertEqual(rows[0]["dev_ip"], "10.8.0.1:8898")
            self.assertTrue(all(row["connect_type"] == "lan" for row in rows))
            probe.assert_not_called()
            detect = DetectResult()
            self.assertEqual(self.agent.bind_detect("10.8.0.3", "secure", detect), -1)
            probe.assert_not_called()
            self.assertEqual(self.agent.bind_detect("10.8.0.1", "secure", detect), 0)
            self.assertEqual(
                (detect.dev_id, detect.connect_type, detect.bind_state),
                (FIRST, "lan", "free"),
            )
            probe.assert_called_once()

    def test_cloud_binding_and_certificate_checks_are_unsupported(self):
        devices = self.agent._devices()
        update = Mock()
        self.assertEqual(self.agent.check_cert(), -7020)
        self.assertEqual(self.agent.ping_bind("123456"), -7020)
        self.assertEqual(
            self.agent.bind("10.8.0.1", FIRST, "", "secure", "UTC", False, update),
            -7020,
        )
        self.assertEqual(self.agent.unbind(FIRST), -7020)
        update.assert_not_called()
        self.assertEqual(self.agent._devices(), devices)

    def test_preset_binding_and_unsupported_commands(self):
        fields = {
            "printer_agent": "flashforgecontrol",
            "print_host": "http://10.8.0.1:8898",
        }
        self.orca.host.preset_bundle = lambda: types.SimpleNamespace(
            current_printer_preset=lambda: types.SimpleNamespace(
                config_value=fields.get
            )
        )
        observed = []
        self.agent.set_on_ssdp_msg_fn(
            lambda raw: observed.append(json.loads(raw)["dev_id"])
        )
        self.assertTrue(self.agent.start_discovery(True, False))
        self.assertEqual(observed, [SECOND])
        with patch.object(self.module, "_probe", return_value=self.view):
            self.assertEqual(self.connect(FIRST, "10.8.0.2"), -1)
            self.assertEqual(self.connect(FIRST, "10.8.0.1", "8080"), -1)
            self.assertEqual(self.connect("10.8.0.1:8898", port="8898"), 0)
            self.assertEqual(self.agent.get_user_selected_machine(), "10.8.0.1:8898")
            self.assertEqual(
                self.agent.start_local_print(self.job(), None, None), -7020
            )
            self.assertEqual(
                self.agent.start_sdcard_print(self.job(), None, None), -7020
            )
            self.assertEqual(
                self.agent.send_message_to_printer(FIRST, "{}", 0, 0), -7010
            )

    def test_pushall_rereads_the_bound_preset_without_reconnecting(self):
        # Integration finding c5-agent-preset-switch: 0.4 to 0.6 with only a pushall kept the 0.4 presets.
        fields = {"printer_agent": "flashforgecontrol", "print_host": "http://10.8.0.1:8898",
                  "printer_model": "Flashforge AD5X", "nozzle_diameter": "0.4"}
        self.orca.host.preset_bundle = lambda: types.SimpleNamespace(
            current_printer_preset=lambda: types.SimpleNamespace(config_value=fields.get))
        pushall = '{"pushing":{"command":"pushall"}}'
        with patch.object(self.module, "_probe", return_value=self.view):
            self.assertEqual(self.connect(), 0)
            self.assertEqual(self.agent._preset, ("Flashforge AD5X", "0.4", None))
            fields["nozzle_diameter"] = "0.6"
            self.assertEqual(self.agent.send_message_to_printer(FIRST, pushall, 0, 0), 0)
            self.assertEqual(self.agent._preset, ("Flashforge AD5X", "0.6", None))
            self.assertEqual(self.module._spooler_label(self.agent._preset, {"model": "Flashforge-AD5X"}),
                             "flashforge ad5x 0.6")
            # A pushall for another device changes nothing; a preset no longer bound here gives the generic profile.
            fields["nozzle_diameter"] = "0.4"
            self.assertEqual(self.agent.send_message_to_printer(SECOND, pushall, 0, 0), -1)
            self.assertEqual(self.agent._preset, ("Flashforge AD5X", "0.6", None))
            for key, value in (("print_host", "http://10.8.0.2:8898"), ("printer_agent", "other")):
                with self.subTest(key=key):
                    bound = dict(fields)
                    fields[key] = value
                    self.assertEqual(self.agent.send_message_to_printer(FIRST, pushall, 0, 0), 0)
                    self.assertIsNone(self.agent._preset)
                    fields.update(bound)
            self.agent.send_message_to_printer(FIRST, pushall, 0, 0)
            self.assertEqual(self.agent._preset, ("Flashforge AD5X", "0.4", None))
            self.assertEqual(self.agent.disconnect_printer(), 0)
            self.assertEqual(self.agent.send_message_to_printer(FIRST, pushall, 0, 0), -1)
            self.assertIsNone(self.agent._preset)

    def test_late_queue_and_lan_reselection_cannot_report_old_printer(self):
        scheduled = queue.Queue()
        connection = []
        emitted = []
        self.agent.set_queue_on_main_fn(self.callbacks_only(scheduled))
        self.agent.set_on_local_connect_fn(lambda *args: connection.append(args))
        self.agent.set_on_local_message_fn(
            lambda dev_id, raw: emitted.append((dev_id, json.loads(raw)["print"]))
        )
        with patch.object(self.module, "_probe", return_value=self.view):
            self.assertEqual(self.connect(), 0)
            stale_connection = scheduled.get(timeout=2)
            stale_status = scheduled.get(timeout=2)
            self.assertEqual(self.agent.disconnect_printer(), 0)
            self.assertEqual(self.connect(SECOND, "10.8.0.2"), 0)
            stale_connection()
            stale_status()
            self.assertEqual(connection, [])
            self.assertEqual(emitted, [])
            scheduled.get(timeout=2)()
            scheduled.get(timeout=2)()
        self.assertEqual(connection, [(0, SECOND, "")])
        self.assertEqual(emitted[0][0], SECOND)
        status = emitted[0][1]
        self.assertEqual(status["gcode_state"], "RUNNING")
        self.assertEqual(status["mc_percent"], 25)
        self.assertEqual(status["nozzle_temper"], 195)
        self.assertFalse(status["sdcard"])
        self.assertFalse(status["support_send_to_sd"])
        self.assertEqual(status["home_flag"], 0)
        self.assertNotIn("private-code", status["gcode_file"])

    def test_queued_callbacks_are_dropped_when_saved_credential_changes(self):
        scheduled = queue.Queue()
        emitted = Mock()
        self.agent.set_queue_on_main_fn(self.callbacks_only(scheduled))
        self.agent.set_on_local_connect_fn(emitted)
        self.agent.set_on_local_message_fn(emitted)
        with patch.object(self.module, "_probe", return_value=self.view):
            self.assertEqual(self.connect(), 0)
            stale_connection = scheduled.get(timeout=2)
            stale_status = scheduled.get(timeout=2)
            self.save_devices(credential="replacement")
            stale_connection()
            stale_status()
        emitted.assert_not_called()

    def test_probe_in_flight_dropped_on_unload(self):
        entered = threading.Event()
        release = threading.Event()
        emitted = Mock()

        def probe(device):
            entered.set()
            self.assertTrue(release.wait(2))
            return self.view

        self.agent.set_on_local_connect_fn(emitted)
        self.agent.set_on_local_message_fn(emitted)
        with patch.object(self.module, "_probe", side_effect=probe):
            try:
                self.assertEqual(self.connect(), 0)
                self.assertTrue(entered.wait(2))
                self.agent.on_unload()
            finally:
                release.set()
                self.finish_worker()
        emitted.assert_not_called()
        self.assertEqual(self.connect(), -1)

    def test_spooler_preset_fills_a_tray_only_with_proof(self):
        mesh = self.module.spools._mesh
        raw = {"status": "ready", "model": "AD5X", "hasMatlStation": 1, "matlStationInfo": {
            "slotCnt": 4, "stateAction": 0, "stateStep": 0, "currentLoadSlot": 0, "slotInfos": [
                {"slotId": i, "hasFilament": True, "materialName": "PLA", "materialColor": "#F82D29"}
                for i in (1, 2, 3, 4)]}}
        view = self.module.core.report(raw)
        view["model"] = "Flashforge-AD5X"
        device = {"id": FIRST, "name": "Bench", "host": "10.8.0.1"}
        trays = lambda links: json.loads(self.module._status(device, view, links))["print"]["ams"]["ams"][0]["tray"]
        self.assertEqual([t["tray_info_idx"] for t in trays({2: "SPLRED"})], ["OFDSrzZ8", "SPLRED", "OFDSrzZ8", "OFDSrzZ8"])
        self.assertEqual({t["tray_info_idx"] for t in trays({})}, {"OFDSrzZ8"})

        label = self.module._spooler_label
        self.assertEqual(label(("Flashforge AD5X", "0.4"), view), "flashforge ad5x 0.4")
        self.assertIsNone(label(("Flashforge Creator 5", "0.4"), view))
        self.assertIsNone(label(None, view))
        self.assertEqual(label(("Flashforge AD5X", "0.4"), {"model": ""}), "flashforge ad5x 0.4")
        self.assertIsNone(label(("Snapmaker U1", "0.4"), {"model": ""}))

        data = self.folder / "OrcaSlicer"
        (data / "system").mkdir(parents=True)
        (data / "spooler").mkdir()
        storage = data / "orca_plugins" / "plugin_data" / "flashforgecontrol"
        storage.mkdir(parents=True)
        spooler = mesh.Mesh("spooler", "Spooler", "0.48.4")
        profiles = {"version": 1, "updated": int(spooler.started),
                    "filaments": {"3": {"Flashforge AD5X 0.4": "_local/spooler/Red"}},
                    "ids": {"_local/spooler/Red": "SPLRED"}}
        (data / "spooler" / "profiles.json").write_text(json.dumps(profiles), encoding="utf-8")
        self.agent._folder = storage
        self.module.core.save(storage, {"printers": [dict(device, serial="s", code="c")], "active": FIRST})
        self.addCleanup(spooler.leave)
        spooler.join(caps={"spool_source": {"v": 1, "source": "spoolman", "origin": "http://box:7912", "gen": 1,
                                            "ts": __import__("time").time(), "error": "", "rows": [
                                                {"id": 7, "filament_id": 3, "name": "Red", "material": "PLA",
                                                 "colour": "F82D29", "remaining": 5.0, "location": "Bench A2"}]}})
        generation = self.agent._generation
        self.assertIsNone(self.agent._links(device, view, generation))   # no bound preset: generic
        self.agent._preset = ("Flashforge AD5X", "0.4", None)
        self.assertEqual(self.agent._links(device, view, generation)[0],
                         {2: ("flashforge ad5x 0.4", "_local/spooler/Red", "SPLRED")})
        self.assertIsNone(self.agent._links(device, view, generation + 1))
        self.agent._preset = ("Flashforge AD5X", "0.6", None)
        self.assertIsNone(self.agent._links(device, view, generation))
        self.agent._preset = ("Flashforge AD5X", "0.4", None)
        # Integration finding c5-previous-session: a profiles.json from before this Spooler session is not proof.
        (data / "spooler" / "profiles.json").write_text(
            json.dumps({**profiles, "updated": int(spooler.started) - 3600}), encoding="utf-8")
        self.assertIsNone(self.agent._links(device, view, generation))
        (data / "spooler" / "profiles.json").write_text(json.dumps(profiles), encoding="utf-8")
        self.assertEqual(self.agent._links(device, view, generation)[0],
                         {2: ("flashforge ad5x 0.4", "_local/spooler/Red", "SPLRED")})
        self.agent.on_unload()
        self.assertIsNone(self.agent._links(device, view, self.agent._generation))
        self.assertNotIn("flashforgecontrol", sys.modules[mesh.REGISTRY].entries)

    def spooler_host(self):
        """Spooler v0.48.x on the mesh with presets for an AD5X 0.4 and 0.6 (labels with the nozzle), a spool at
        "Bench A2", a printer on slot 2, and OrcaSlicer's printer presets: two system presets and two user copies of
        the 0.4 one (one with the nozzle edited to 0.6). Returns (active preset holder, UI thread reads, view)."""
        mesh = self.module.spools._mesh
        data = self.folder / "OrcaSlicer"
        (data / "system").mkdir(parents=True)
        (data / "spooler").mkdir()
        storage = data / "orca_plugins" / "plugin_data" / "flashforgecontrol"
        storage.mkdir(parents=True)
        spooler = mesh.Mesh("spooler", "Spooler", "0.48.5")
        self.spooler = spooler
        self.profile_path = data / "spooler" / "profiles.json"
        profiles = {"version": 1, "updated": int(spooler.started),
                    "filaments": {"3": {"Flashforge AD5X 0.4": "_local/spooler/Red@AD5X 0.4",
                                        "Flashforge AD5X 0.6": "_local/spooler/Red@AD5X 0.6"}},
                    "ids": {"_local/spooler/Red@AD5X 0.4": "SPL0000000004",
                            "_local/spooler/Red@AD5X 0.6": "SPL0000000006"}}
        (data / "spooler" / "profiles.json").write_text(json.dumps(profiles), encoding="utf-8")
        self.agent._folder = storage
        records = [{"id": FIRST, "name": "Bench", "host": "10.8.0.1", "serial": "s", "code": "c"},
                   {"id": SECOND, "name": "Desk", "host": "10.8.0.2", "serial": "s", "code": "c"}]
        self.module.core.save(storage, {"printers": records, "active": FIRST})
        self.addCleanup(spooler.leave)
        spooler.join(caps={"spool_source": {"v": 1, "source": "spoolman", "origin": "http://box:7912", "gen": 1,
                                            "ts": __import__("time").time(), "error": "", "rows": [
                                                {"id": 7, "filament_id": 3, "name": "Red", "material": "PLA",
                                                 "colour": "F82D29", "remaining": 5.0, "location": "Bench A2"}]}})

        def preset(name, system, nozzle, inherits=""):
            fields = {"printer_agent": "flashforgecontrol", "print_host": "http://10.8.0.1:8898",
                      "printer_model": "Flashforge AD5X", "nozzle_diameter": nozzle, "inherits": inherits}
            return types.SimpleNamespace(name=name, is_system=system, config_value=fields.get)

        presets = {p.name: p for p in (
            preset("Flashforge AD5X 0.4 Nozzle", True, "0.4"),
            preset("Flashforge AD5X 0.6 Nozzle", True, "0.6"),
            preset("Bench AD5X", False, "0.4", "Flashforge AD5X 0.4 Nozzle"),
            preset("Bench AD5X edited", False, "0.6,0.6", "Flashforge AD5X 0.4 Nozzle"),
        )}
        active = [presets["Flashforge AD5X 0.4 Nozzle"]]
        reads = []

        def current():
            reads.append(threading.current_thread())
            return active[0]

        printers = types.SimpleNamespace(find_preset=presets.get)
        self.filaments = {}
        for nozzle in ("0.4", "0.6"):
            name = f"_local/spooler/Red@AD5X {nozzle}"
            values = {"compatible_printers": f"Flashforge AD5X {nozzle} Nozzle",
                      "filament_id": profiles["ids"][name]}
            self.filaments[name] = types.SimpleNamespace(name=name, is_compatible=True, config_value=values.get)

        def find(name):
            reads.append(threading.current_thread())
            return self.filaments.get(name)

        bundle = types.SimpleNamespace(current_printer_preset=current, printers=printers,
                                       filaments=types.SimpleNamespace(find_preset=find))
        self.orca.host.preset_bundle = lambda: bundle
        raw = {"status": "ready", "model": "AD5X", "hasMatlStation": 1, "matlStationInfo": {
            "slotCnt": 4, "stateAction": 0, "stateStep": 0, "currentLoadSlot": 0, "slotInfos": [
                {"slotId": i, "hasFilament": True, "materialName": "PLA", "materialColor": "#F82D29"}
                for i in (1, 2, 3, 4)]}}
        view = self.module.core.report(raw)
        view["model"] = "Flashforge-AD5X"
        return presets, active, reads, view

    def test_held_status_rechecks_the_edited_nozzle_and_root_before_delivery(self):
        presets, active, reads, view = self.spooler_host()
        scheduled = queue.Queue()
        self.agent.set_queue_on_main_fn(self.callbacks_only(scheduled))
        seen = []
        self.agent.set_on_local_message_fn(
            lambda dev_id, raw: seen.append(json.loads(raw)["print"]["ams"]["ams"][0]["tray"][1]["tray_info_idx"]))
        with patch.object(self.module, "_probe", return_value=view):
            self.assertEqual(self.connect(), 0)
            scheduled.get(timeout=2)()  # connection
            held = scheduled.get(timeout=2)
            self.agent._wake.set()
            held_again = scheduled.get(timeout=2)
            active[0] = presets["Bench AD5X edited"]  # still compatible by inheritance
            held()
            held_again()
            self.assertEqual(seen, ["OFDSrzZ8", "OFDSrzZ8"])
            active[0] = presets["Bench AD5X"]
            self.agent._wake.set()
            scheduled.get(timeout=2)()
            self.assertEqual(seen[-1], "SPL0000000004")
            self.agent._wake.set()
            held = scheduled.get(timeout=2)
            active[0] = presets["Flashforge AD5X 0.6 Nozzle"]
            held()
            self.assertNotEqual(seen[-1], "SPL0000000004")
        self.assertEqual(set(reads), {threading.main_thread()})

    def test_host_filament_collection_is_checked_per_slot_at_delivery(self):
        _, _, reads, view = self.spooler_host()
        scheduled = queue.Queue()
        self.agent.set_queue_on_main_fn(self.callbacks_only(scheduled))
        seen = []
        self.agent.set_on_local_message_fn(
            lambda dev_id, raw: seen.append(json.loads(raw)["print"]["ams"]["ams"][0]["tray"][1]["tray_info_idx"]))
        name = "_local/spooler/Red@AD5X 0.4"
        valid = self.filaments[name]
        with patch.object(self.module, "_probe", return_value=view):
            self.assertEqual(self.connect(), 0)
            scheduled.get(timeout=2)()  # connection
            for case, filament, expected in (
                ("missing", None, "OFDSrzZ8"),
                ("incompatible", types.SimpleNamespace(name=name, is_compatible=False, config_value=valid.config_value),
                 "OFDSrzZ8"),
                ("other root", types.SimpleNamespace(name=name, is_compatible=True, config_value={
                    "compatible_printers": "Flashforge AD5X 0.4 Nozzle HS"}.get), "OFDSrzZ8"),
                ("different id", types.SimpleNamespace(name=name, is_compatible=True, config_value={
                    "compatible_printers": "Flashforge AD5X 0.4 Nozzle", "filament_id": "SPL0000000006"}.get),
                 "OFDSrzZ8"),
                ("id not exposed", types.SimpleNamespace(name=name, is_compatible=True, config_value={
                    "compatible_printers": "Flashforge AD5X 0.4 Nozzle"}.get), "SPL0000000004"),
                ("quoted root", types.SimpleNamespace(name=name, is_compatible=True, config_value={
                    "compatible_printers": '"Flashforge AD5X 0.4 Nozzle"'}.get), "SPL0000000004"),
                ("restored", valid, "SPL0000000004"),
            ):
                with self.subTest(case=case):
                    held = scheduled.get(timeout=2)
                    self.filaments[name] = filament
                    held()
                    self.assertEqual(seen[-1], expected)
                self.agent._wake.set()
        self.assertEqual(set(reads), {threading.main_thread()})

    def test_missing_filament_does_not_break_other_slots(self):
        _, _, _, view = self.spooler_host()
        device = {"host": "10.8.0.1"}
        label = "flashforge ad5x 0.4"
        candidates = {1: (label, "_local/spooler/Missing", "SPLMISSING"),
                      2: (label, "_local/spooler/Red@AD5X 0.4", "SPL0000000004")}
        self.assertEqual(self.module._confirmed_ids(device, view, candidates), {2: "SPL0000000004"})
        del self.orca.host.preset_bundle().filaments
        self.assertEqual(self.module._confirmed_ids(device, view, candidates), {})

    def test_new_stock_before_the_per_spool_map_keeps_the_slot_generic(self):
        self.check_stock_before_map(swap_spools=False)

    def test_swapped_spools_of_one_filament_never_borrow_another_nozzles_preset(self):
        self.check_stock_before_map(swap_spools=True)

    def check_stock_before_map(self, *, swap_spools):
        _, _, reads, view = self.spooler_host()
        scheduled = queue.Queue()
        self.agent.set_queue_on_main_fn(self.callbacks_only(scheduled))
        seen = []
        self.agent.set_on_local_message_fn(
            lambda dev_id, raw: seen.append(json.loads(raw)["print"]["ams"]["ams"][0]["tray"][1]["tray_info_idx"]))
        cap = self.spooler.entry("spooler")["caps"]["spool_source"]
        profiles = json.loads(self.profile_path.read_text())
        first = cap["rows"][0]
        by_label = profiles["filaments"]["3"]
        profiles["spools"] = {"7": by_label}
        if swap_spools:
            second = dict(first, id=8, location="Shelf")
            cap["rows"].append(second)
            self.spooler.update(caps={"spool_source": cap})
            profiles["spools"] = {"7": {"Flashforge AD5X 0.4": by_label["Flashforge AD5X 0.4"]},
                                  "8": {"Flashforge AD5X 0.6": by_label["Flashforge AD5X 0.6"]}}
        self.profile_path.write_text(json.dumps(profiles))

        def next_status():
            self.agent._wake.set()
            return scheduled.get(timeout=2)

        with patch.object(self.module, "_probe", return_value=view):
            self.assertEqual(self.connect(), 0)
            scheduled.get(timeout=2)()  # connection
            scheduled.get(timeout=2)()
            self.assertEqual(seen, ["SPL0000000004"])
            held = next_status()
            if swap_spools:
                first["location"], second["location"] = second["location"], first["location"]
                current = second
            else:
                first["filament_id"] = 8  # same spool, slot, material and colour
                current = first
            self.spooler.update(caps={"spool_source": cap})
            held()
            next_status()()
            next_status()()
            self.assertEqual(seen[1:], ["OFDSrzZ8"] * 3)

            name = "_local/spooler/Other red"
            fresh = {"Flashforge AD5X 0.4": name}
            profiles["spools"] = {str(current["id"]): fresh}
            profiles["filaments"] = {str(current["filament_id"]): fresh}
            profiles["ids"] = {name: "SPL0000000008"}
            self.filaments[name] = types.SimpleNamespace(name=name, is_compatible=True, config_value={
                "compatible_printers": "Flashforge AD5X 0.4 Nozzle"}.get)
            self.profile_path.write_text(json.dumps(profiles))
            next_status()()
            self.assertEqual(seen[-1], "SPL0000000008")
        self.assertEqual(set(reads), {threading.main_thread()})

    def test_held_status_rechecks_spool_and_map_on_the_same_root(self):
        _, _, _, view = self.spooler_host()
        scheduled = queue.Queue()
        self.agent.set_queue_on_main_fn(self.callbacks_only(scheduled))
        seen = []

        def status(dev_id, raw):
            trays = json.loads(raw)["print"]["ams"]["ams"][0]["tray"]
            seen.append([tray["tray_info_idx"] for tray in trays[:2]])

        self.agent.set_on_local_message_fn(status)
        cap = self.spooler.entry("spooler")["caps"]["spool_source"]
        cap["rows"].append(dict(cap["rows"][0], id=9, filament_id=5, location="Bench A1"))
        self.spooler.update(caps={"spool_source": cap})
        profiles = json.loads(self.profile_path.read_text())
        name = "_local/spooler/Other red"
        profiles["filaments"]["5"] = profiles["filaments"]["3"]
        profiles["filaments"]["3"] = {"Flashforge AD5X 0.4": name}
        profiles["ids"][name] = "SPL0000000008"
        self.profile_path.write_text(json.dumps(profiles))
        self.filaments[name] = types.SimpleNamespace(name=name, is_compatible=True, config_value={
            "compatible_printers": "Flashforge AD5X 0.4 Nozzle"}.get)

        def next_status():
            self.agent._wake.set()
            return scheduled.get(timeout=2)

        with patch.object(self.module, "_probe", return_value=view):
            self.assertEqual(self.connect(), 0)
            scheduled.get(timeout=2)()  # connection
            held = scheduled.get(timeout=2)
            cap["rows"][0]["id"] = 8  # same filament, location, generation and timestamp
            self.spooler.update(caps={"spool_source": cap})
            held()
            with self.subTest(change="stock"):
                self.assertEqual(seen[-1], ["SPL0000000004", "OFDSrzZ8"])
            next_status()()
            self.assertEqual(seen[-1], ["SPL0000000004", "SPL0000000008"])

            held = next_status()
            profiles["ids"][name] = "SPL0000000018"  # unchanged name, size and updated second
            tmp = self.profile_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(profiles))
            tmp.replace(self.profile_path)
            with patch.object(self.module.spools, "open", create=True) as opened:
                held()
                opened.assert_not_called()
            with self.subTest(change="map"):
                self.assertEqual(seen[-1][1], "OFDSrzZ8")
            next_status()()
            self.assertEqual(seen[-1], ["SPL0000000004", "SPL0000000018"])

            held = next_status()
            self.spooler.leave()
            held()
            self.assertEqual(seen[-1], ["OFDSrzZ8", "OFDSrzZ8"])

    def test_nozzle_switch_without_connect_or_pushall_follows_through_the_ui_queue(self):
        # Device contract A1/A4 (2026-12-28): OrcaSlicer switches to another nozzle's preset on the same address
        # without connect_printer and without pushall. Slot 2 must follow, in both directions, from reads on the UI
        # thread only, and a user copy whose nozzle differs from the system preset it inherits stays generic.
        presets, active, reads, view = self.spooler_host()
        scheduled = queue.Queue()
        slot2 = []
        self.agent.set_queue_on_main_fn(scheduled.put)
        self.agent.set_on_local_message_fn(
            lambda dev_id, raw: slot2.append(json.loads(raw)["print"]["ams"]["ams"][0]["tray"][1]["tray_info_idx"]))

        def ui_until(expected):
            # This test thread is the UI thread: it runs what the agent queued, as CallAfter would.
            deadline = __import__("time").monotonic() + 8
            while not slot2 or slot2[-1] != expected:
                left = deadline - __import__("time").monotonic()
                if left <= 0:
                    self.fail(f"slot 2 never showed {expected}: {slot2[-5:]}")
                try:
                    scheduled.get(timeout=left)()
                except queue.Empty:
                    pass

        with patch.object(self.module, "_probe", return_value=view), \
                patch.object(self.agent, "send_message_to_printer", side_effect=AssertionError("no pushall")):
            self.assertEqual(self.connect(), 0)
            ui_until("SPL0000000004")
            for name, expected in (("Flashforge AD5X 0.6 Nozzle", "SPL0000000006"),
                                   ("Flashforge AD5X 0.4 Nozzle", "SPL0000000004"),
                                   ("Bench AD5X edited", "OFDSrzZ8"),
                                   ("Bench AD5X", "SPL0000000004"),
                                   ("Flashforge AD5X 0.6 Nozzle", "SPL0000000006")):
                with self.subTest(preset=name):
                    active[0] = presets[name]
                    ui_until(expected)
        self.assertTrue(reads)
        self.assertEqual({t is threading.main_thread() for t in reads}, {True})

    def test_preset_reads_never_pile_up_and_late_reads_are_dropped(self):
        presets, active, reads, view = self.spooler_host()
        scheduled = queue.Queue()
        self.agent.set_queue_on_main_fn(scheduled.put)
        with patch.object(self.module, "_probe", return_value=view):
            self.assertEqual(self.connect(), 0)
            held = []
            # The UI is busy: three worker cycles queue their status, and only one preset read.
            while sum(fn.__name__ == "deliver" for fn in held) < 6:
                held.append(scheduled.get(timeout=5))
                self.agent._wake.set()
            self.assertEqual([fn.__name__ for fn in held].count("read"), 1)
            late = next(fn for fn in held if fn.__name__ == "read")
            # A read queued for the previous connection never changes the new one's preset.
            self.assertEqual(self.agent.disconnect_printer(), 0)
            self.assertEqual(self.connect(), 0)
            self.assertEqual(self.agent._preset, ("Flashforge AD5X", "0.4", "Flashforge AD5X 0.4 Nozzle"))
            active[0] = presets["Flashforge AD5X 0.6 Nozzle"]
            before = len(reads)
            late()
            self.assertEqual(len(reads), before)
            self.assertEqual(self.agent._preset, ("Flashforge AD5X", "0.4", "Flashforge AD5X 0.4 Nozzle"))
            # The new connection asks again; after unload a read does nothing.
            fresh = scheduled.get(timeout=5)
            while fresh.__name__ != "read":
                fresh = scheduled.get(timeout=5)
            self.agent.on_unload()
            before = len(reads)
            fresh()
            self.assertEqual(len(reads), before)

    def test_without_a_host_queue_the_worker_never_reads_presets(self):
        presets, active, reads, view = self.spooler_host()
        slot2 = queue.Queue()
        self.agent.set_on_local_message_fn(
            lambda dev_id, raw: slot2.put(json.loads(raw)["print"]["ams"]["ams"][0]["tray"][1]["tray_info_idx"]))
        with patch.object(self.module, "_probe", return_value=view):
            self.assertEqual(self.connect(), 0)
            self.assertEqual(slot2.get(timeout=5), "OFDSrzZ8")
            active[0] = presets["Flashforge AD5X 0.6 Nozzle"]
            self.agent._wake.set()
            self.assertEqual(slot2.get(timeout=5), "OFDSrzZ8")
            self.filaments.clear()
            self.agent.send_message_to_printer(FIRST, '{"pushing":{"command":"pushall"}}', 0, 0)
            self.assertEqual(slot2.get(timeout=5), "OFDSrzZ8")
        self.assertEqual({t is threading.main_thread() for t in reads}, {True})

    def save_devices(self, credential="private-code"):
        from _flashforgecontrol_isolated import core

        records = [
            {
                "id": FIRST,
                "name": "Bench",
                "host": "10.8.0.1",
                "serial": "private-serial",
                "code": credential,
            },
            {
                "id": SECOND,
                "name": "Desk",
                "host": "10.8.0.2",
                "serial": "private-serial",
                "code": "private-code",
            },
        ]
        core.save(self.folder, {**core.load(self.folder), "printers": records, "active": FIRST})

    def test_probe_is_read_only_and_send_is_unavailable(self):
        response = {
            "status": "printing",
            "model": "AD5X",
            "printFileName": "private-serial-private-code.gcode",
            "firmwareVersion": "private-serial-private-code",
            "printProgress": 0.25,
            "rightTemp": 195,
        }
        with patch.object(self.module.core, "detail", return_value=response) as detail:
            self.assertEqual(self.connect(), 0)
            self.assertEqual(
                self.agent.start_send_gcode_to_sdcard(self.job(), None, None, None), 0
            )
            self.assertEqual(
                self.agent.start_send_gcode_to_sdcard(
                    self.job(project="part"), None, None, None
                ),
                -7020,
            )
            self.assertEqual(
                self.agent.start_send_gcode_to_sdcard(
                    self.job(address="10.8.0.2"), None, None, None
                ),
                -1,
            )
            self.assertGreaterEqual(detail.call_count, 1)
            device = detail.call_args.args[0]
            view = self.module._probe(device)
            self.assertEqual(view["model"], "Flashforge-AD5X")
            self.assertEqual(view["firmware"], "[redacted]-[redacted]")
            payload = json.loads(self.module._status(device, view))["print"]
            self.assertEqual(payload["gcode_file"], "[redacted]-[redacted].gcode")

    def test_orca_automatic_lan_commands_use_only_status(self):
        updates = queue.Queue()
        self.agent.set_on_local_message_fn(
            lambda dev_id, raw: updates.put(json.loads(raw))
        )
        with patch.object(self.module, "_probe", return_value=self.view):
            self.assertEqual(self.connect(), 0)
            self.assertIn("print", updates.get(timeout=2))
            self.assertEqual(
                self.agent.send_message_to_printer(
                    FIRST, '{"info":{"command":"get_version"}}', 0, 0
                ),
                0,
            )
            version = updates.get(timeout=2)["info"]
            self.assertEqual(version["module"], [{"name": "ota", "sw_ver": "2.0"}])
            self.assertEqual(
                self.agent.send_message_to_printer(
                    FIRST, '{"pushing":{"command":"pushall"}}', 0, 0
                ),
                0,
            )
            self.assertIn("print", updates.get(timeout=2))
            self.assertEqual(
                self.agent.send_message_to_printer(
                    FIRST, '{"print":{"command":"gcode_line","param":"G28"}}', 0, 0
                ),
                -7010,
            )
