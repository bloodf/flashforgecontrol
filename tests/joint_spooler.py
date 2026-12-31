"""Flashforge Control and the real Spooler (github.com/bloodf/spooler) in one Python process, as in OrcaSlicer.

Run by tests/test_spooler_joint.py in a child interpreter: Spooler's own test loader replaces the `orca` module,
the network guard and HOME for the whole process. SPOOLER_SRC names a Spooler source tree (plugin/spooler/ and
tests/plugin_loader.py), pinned in CI to the release in .github/workflows/ci.yml; without it, ../spooler. Spooler's
producer (get_spools, publish_stock, publish_profiles) and its mesh run unchanged against a fake Spoolman on
127.0.0.1 with synthetic spools. Flashforge Control must read stock without a Spoolman request, mailbox message
or file of its own. Only the saved printer names are announced while loaded.
"""

import http.server
import importlib
import json
import os
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SPOOLER = Path(os.environ.get("SPOOLER_SRC") or ROOT.parent / "spooler").resolve()
if not (SPOOLER / "plugin" / "spooler" / "__init__.py").is_file() or not (SPOOLER / "tests" / "plugin_loader.py").is_file():
    raise RuntimeError(f"Spooler source not found at {SPOOLER}: set SPOOLER_SRC to a Spooler checkout or archive")
sys.path.insert(0, str(SPOOLER / "tests"))
from plugin_loader import join_mesh, load

sp, orca = load()
orca.request_permissions = lambda **values: None
sys.path.insert(0, str(ROOT / "src"))
flashforgecontrol = importlib.import_module("flashforgecontrol")
from flashforgecontrol import agent, core, mesh, spools

DETAIL = {"model": "AD5X", "status": "ready", "hasMatlStation": 1, "matlStationInfo": {
    "slotCnt": 4, "stateAction": 0, "stateStep": 0, "currentLoadSlot": 0, "currentSlot": 0, "slotInfos": [
        {"slotId": 1, "hasFilament": True, "materialName": "PETG", "materialColor": "#4CAAF8"},
        {"slotId": 2, "hasFilament": True, "materialName": "PLA", "materialColor": "#F82D29"},
        {"slotId": 3, "hasFilament": False, "materialName": "PLA", "materialColor": "#FFFFFF"},
        {"slotId": 4, "hasFilament": True, "materialName": "PLA", "materialColor": "#2E54DD"}]}}


def spoolman_spool(sid, fid, name, material, colour, location, remaining=640.0):
    return {"id": sid, "archived": False, "remaining_weight": remaining, "initial_weight": 1000.0,
            "location": location, "last_used": None, "extra": {},
            "filament": {"id": fid, "name": name, "material": material, "color_hex": colour, "density": 1.24,
                         "diameter": 1.75, "weight": 1000.0, "vendor": {"name": "Generic"}}}


class FakeSpoolman:
    """GET /api/v1/spool from a list; every request recorded, anything but GET refused."""

    def __init__(self, spools):
        self.spools, self.requests = spools, []
        outer = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                outer.requests.append((self.command, self.path))
                body = json.dumps(outer.spools).encode() if self.path.split("?")[0] == "/api/v1/spool" else b"{}"
                self.send_response(200 if self.path.startswith("/api/v1/spool") else 404)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def refuse(self):
                outer.requests.append((self.command, self.path))
                self.send_response(405)
                self.send_header("Content-Length", "0")
                self.end_headers()

            do_POST = do_PUT = do_PATCH = do_DELETE = refuse

            def log_message(self, *args):
                pass

        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


class JointTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data = Path(temp.name).resolve() / "OrcaSlicer"
        (self.data / "system").mkdir(parents=True)
        self.storage = self.data / "orca_plugins" / "plugin_data" / "flashforgecontrol"
        self.storage.mkdir(parents=True)
        self.spoolman = FakeSpoolman([
            spoolman_spool(7, 31, "Matte Red", "PLA", "F82D29", "  bench a2 "),
            spoolman_spool(8, 32, "Ocean", "PETG", "4CAAF8", "Bench A1"),
            spoolman_spool(9, 33, "White", "PLA", "FFFFFF", "Bench A3"),
            spoolman_spool(10, 34, "Blue", "PETG", "2E54DD", "Bench A4"),
            spoolman_spool(11, 35, "Spare", "PLA", "F82D29", "Shelf 2"),
        ])
        self.addCleanup(self.spoolman.close)
        self.settings = {"spool_source": "spoolman", "spoolman_url": self.spoolman.url, "low_stock_grams": 0}
        for patch in (mock.patch.object(sp, "_orca_data_dir", lambda: self.data),
                      mock.patch.object(sp, "get_settings", lambda: self.settings),
                      mock.patch.object(sp, "low_stock_crossed", return_value=[])):
            patch.start()
            self.addCleanup(patch.stop)
        self.leave = join_mesh(sp, self.data, session="first")
        self.addCleanup(lambda: self.leave())
        self.view = core.report(DETAIL)
        self.reader = spools.Reader(flashforgecontrol.VERSION)

    def spooler_reads(self):
        result = sp.get_spools(self.spoolman.url)
        self.assertTrue(result["ok"], result)

    def ours(self, reader=None):
        return spools.read(reader or self.reader, "Bench", ["desk"], self.view)

    def assert_read_only(self):
        self.assertEqual({method for method, _ in self.spoolman.requests}, {"GET"})
        registry = sys.modules[mesh.REGISTRY]
        self.assertNotIn("flashforgecontrol", registry.entries)
        self.assertEqual(registry.inbox.get("spooler", []), [])
        self.assertEqual([p for p in self.data.rglob("*") if "flashforgecontrol" in p.name], [self.storage])
        self.assertEqual(list(self.storage.iterdir()), [])

    def test_a2_comes_from_spoolers_real_read_without_a_second_spoolman_read(self):
        self.assertEqual(self.ours()["state"], "waiting")
        self.spooler_reads()
        reads = len(self.spoolman.requests)
        result = self.ours()
        self.assertEqual(result["state"], "ok")
        self.assertEqual(result["key"], f"first:{sp.current_origin()[1]}")
        self.assertEqual(result["slots"][2]["spool"], {"id": 7, "name": "Matte Red", "material": "PLA",
                                                       "colour": "#F82D29", "remaining": 640.0, "filament_id": 31})
        self.assertEqual(result["slots"][1]["spool"]["id"], 8)
        self.assertEqual(result["slots"][3], {"reason": "empty"})
        self.assertEqual(result["slots"][4]["reason"], "material")
        page = spools.panel(result, {"kind": "flashforge"})
        self.assertNotIn(self.spoolman.url, json.dumps(page))
        self.assertNotIn("Spare", json.dumps(page))
        for _ in range(5):
            self.ours()
        self.assertEqual(len(self.spoolman.requests), reads)
        self.assert_read_only()

    def test_stock_updates_removals_duplicates_and_age_are_reflected(self):
        self.spooler_reads()
        self.spoolman.spools[0]["remaining_weight"] = 512.5
        self.spooler_reads()
        self.assertEqual(self.ours()["slots"][2]["spool"]["remaining"], 512.5)
        self.spoolman.spools[4]["location"] = "BENCH A2"
        self.spooler_reads()
        self.assertEqual(self.ours()["slots"][2], {"reason": "duplicate"})
        del self.spoolman.spools[4]
        self.spoolman.spools[0]["location"] = "Shelf 1"
        self.spooler_reads()
        self.assertNotIn(2, self.ours()["slots"])
        late = spools.read(self.reader, "Bench", [], self.view, clock=lambda: time.time() + spools.STALE + 1)
        self.assertEqual((late["state"], late["slots"]), ("stale", {}))
        self.settings["spool_source"] = "bambu"
        sp.publish_source(sp.current_origin(), [], 0)
        self.assertNotEqual(self.ours()["state"], "ok")
        self.assert_read_only()

    def test_profiles_from_spoolers_real_writer_or_the_generic_fallback(self):
        self.spooler_reads()
        result = self.ours()
        name = "Generic PLA Matte Red @Flashforge AD5X 0.4"
        files = {name + ".json": {"filament_id": "SPLMATTERED"}}
        sp.publish_profiles({(31, "Flashforge AD5X 0.4 Nozzle"): name},
                            [{"target": "Flashforge AD5X 0.4 Nozzle", "label": "Flashforge AD5X 0.4"}], files)
        self.assertEqual(result["started"], sys.modules[mesh.REGISTRY].entries["spooler"]["started"])
        profiles = spools.read_profiles(self.storage, result["started"])
        self.assertIsNotNone(profiles)
        label = spools.target("Flashforge AD5X", "0.4")
        links = spools.tray_ids(result, profiles, label)
        self.assertEqual(links, {2: "SPLMATTERED"})
        view = {**self.view, "model": "Flashforge-AD5X"}
        trays = json.loads(agent._status({"host": "192.0.2.1"}, view, links))["print"]["ams"]["ams"][0]["tray"]
        self.assertEqual([t["tray_info_idx"] for t in trays], ["OFYPdQJh", "SPLMATTERED", "", "OFDSrzZ8"])
        sp._bridge["profiles"] = None
        sp.publish_profiles({(31, "Flashforge AD5X 0.4 Nozzle"): name},
                            [{"target": "Flashforge AD5X 0.4 Nozzle", "label": "Flashforge AD5X"}], files)
        self.assertEqual(spools.tray_ids(result, spools.read_profiles(self.storage, result["started"]), label), {})
        generic = json.loads(agent._status({"host": "192.0.2.1"}, view, {}))["print"]["ams"]["ams"][0]["tray"]
        self.assertEqual(generic[1]["tray_info_idx"], "OFDSrzZ8")
        self.assert_read_only()

    def publish_per_spool(self, printers, loaded):
        fp = sp.filament_profiles
        names = fp.spool_profile_names(self.spoolman.spools, printers, loaded)
        files = {name + ".json": fp.flat_preset({"inherits": "Generic PLA"}, {}, key)
                 for key, name in names.items()}
        sp.publish_profiles(names, printers, files)
        return spools.read_profiles(self.storage, self.ours()["started"])

    def test_per_spool_ids_follow_the_filament_across_separate_stock_and_map_writes(self):
        root = "Flashforge AD5X 0.4 Nozzle"
        label = "Flashforge AD5X 0.4"
        printers = [{"target": root, "label": label}]
        fp = sp.filament_profiles
        self.spoolman.spools.append(spoolman_spool(6, 31, "Matte Red", "PLA", "F82D29", "Shelf 1"))

        self.spooler_reads()
        profiles = self.publish_per_spool(printers, {})
        self.assertEqual(profiles["filaments"]["31"][label], profiles["spools"]["6"][label])
        self.assertNotEqual(profiles["spools"]["7"][label], profiles["spools"]["6"][label])
        target = spools.target("Flashforge AD5X", "0.4")
        self.assertEqual(spools.tray_ids(self.ours(), profiles, target, root)[2], fp.spooler_filament_id((31, root, 7)))
        self.assertNotIn(2, spools.tray_ids(self.ours(), profiles, target, root + " HS"))
        self.assertNotIn(2, spools.tray_ids(self.ours(), profiles, target))

        # The new filament already has a different spool in the old map.
        self.spoolman.spools[0]["filament"] = self.spoolman.spools[4]["filament"]
        self.spooler_reads()
        self.assertEqual(self.ours()["slots"][2]["spool"]["filament_id"], 35)
        self.assertNotIn(2, spools.tray_ids(self.ours(), profiles, target, root))
        fresh = self.publish_per_spool(printers, {})
        self.assertEqual(spools.tray_ids(self.ours(), fresh, target, root)[2], fp.spooler_filament_id((35, root, 7)))
        self.assert_read_only()

    def test_same_filament_swap_respects_each_spools_nozzle(self):
        first = self.spoolman.spools[0]
        second = spoolman_spool(6, 31, "Matte Red", "PLA", "F82D29", "Shelf 1")
        self.spoolman.spools.append(second)
        printers = [{"target": f"Flashforge AD5X {n} Nozzle", "label": f"Flashforge AD5X {n}"} for n in ("0.4", "0.6")]
        small, large = (p["target"] for p in printers)
        label = spools.target("Flashforge AD5X", "0.4")
        fid = sp.filament_profiles.spooler_filament_id
        self.spooler_reads()
        profiles = self.publish_per_spool(printers, {"7": {small}, "6": {large}})
        self.assertEqual(spools.tray_ids(self.ours(), profiles, label, small)[2], fid((31, small, 7)))

        first["location"], second["location"] = second["location"], first["location"]
        self.spooler_reads()
        stock = self.ours()
        self.assertEqual(stock["slots"][2]["spool"]["id"], 6)
        self.assertNotIn(2, spools.tray_ids(stock, profiles, label, small))
        self.assertEqual(spools.tray_ids(stock, profiles, spools.target("Flashforge AD5X", "0.6"), large)[2],
                         fid((31, large, 6)))
        fresh = self.publish_per_spool(printers, {"7": {large}, "6": {small}})
        self.assertEqual(spools.tray_ids(stock, fresh, label, small)[2], fid((31, small, 6)))
        self.assert_read_only()

    def test_profiles_written_before_this_spooler_session_are_not_proof(self):
        # Spooler's real writer, with its clock an hour before this session started: a previous session's file.
        name = "Generic PLA Matte Red @Flashforge AD5X 0.4"
        files = {name + ".json": {"filament_id": "SPLMATTERED"}}
        presets = ({(31, "Flashforge AD5X 0.4 Nozzle"): name},
                   [{"target": "Flashforge AD5X 0.4 Nozzle", "label": "Flashforge AD5X 0.4"}], files)
        self.spooler_reads()
        result = self.ours()
        label = spools.target("Flashforge AD5X", "0.4")
        started = sys.modules[mesh.REGISTRY].entries["spooler"]["started"]
        with mock.patch("time.time", return_value=started - 3600):
            sp.publish_profiles(*presets)
        self.assertLess(json.loads((self.data / "spooler" / "profiles.json").read_text())["updated"], int(started))
        self.assertIsNone(spools.read_profiles(self.storage, result["started"]))
        self.assertEqual(spools.tray_ids(result, spools.read_profiles(self.storage, result["started"]), label), {})
        # Spooler rewrites the file once this session builds its presets (a fresh load starts with no cached doc).
        sp._bridge["profiles"] = None
        sp.publish_profiles(*presets)
        self.assertEqual(spools.tray_ids(result, spools.read_profiles(self.storage, result["started"]), label),
                         {2: "SPLMATTERED"})
        # A new Spooler session makes the same file a previous session's file until Spooler writes it again.
        self.leave()
        self.leave = join_mesh(sp, self.data, session="second")
        sp._peer["mesh"].started += 3600   # the next publish carries it, as a session started an hour later would
        self.spooler_reads()
        second = self.ours()
        self.assertEqual(second["started"], sp._peer["mesh"].started)
        self.assertIsNone(spools.read_profiles(self.storage, second["started"]))
        self.assert_read_only()

    def test_nozzle_labels_agree_with_spoolers_own_printer_scan(self):
        # Device contract A1/A4 (2026-12-28): Spooler's real target_printers labels presets by the system preset a copy
        # inherits. Flashforge's preset reading must name the same nozzle, and a copy with an edited nozzle none.
        def preset(name, system, nozzle, inherits="", host=""):
            fields = {"printer_agent": "flashforgecontrol" if host else "", "print_host": host, "host_type": "",
                      "printer_model": "Flashforge AD5X", "nozzle_diameter": nozzle, "inherits": inherits}
            return types.SimpleNamespace(name=name, is_system=system, is_visible=True, config_value=fields.get,
                                         is_user=lambda: not system)

        host = "http://192.0.2.1:8898"
        listed = [preset("Flashforge AD5X 0.4 Nozzle", True, "0.4"), preset("Flashforge AD5X 0.6 Nozzle", True, "0.6"),
                  preset("Bench AD5X", False, "0.4", "Flashforge AD5X 0.4 Nozzle", host),
                  preset("Bench AD5X 0.6", False, "0.6", "Flashforge AD5X 0.6 Nozzle", host),
                  preset("Bench AD5X edited", False, "0.6,0.6", "Flashforge AD5X 0.4 Nozzle", host)]
        by_name = {p.name: p for p in listed}
        active = [by_name["Bench AD5X"]]
        printers = types.SimpleNamespace(size=lambda: len(listed), preset=listed.__getitem__,
                                         find_preset=by_name.get, selected_preset=lambda: active[0])
        bundle = types.SimpleNamespace(printers=printers, current_printer_preset=lambda: active[0])
        targets = sp.filament_profiles.target_printers(bundle)
        self.assertEqual({t["target"]: t["label"] for t in targets},
                         {"Flashforge AD5X 0.4 Nozzle": "Flashforge AD5X 0.4",
                          "Flashforge AD5X 0.6 Nozzle": "Flashforge AD5X 0.6"})
        self.assertEqual(sp.filament_profiles._root_printer(printers, by_name["Bench AD5X edited"]),
                         "Flashforge AD5X 0.4 Nozzle")
        names = {(31, "Flashforge AD5X 0.4 Nozzle"): "Matte Red @Flashforge AD5X 0.4",
                 (31, "Flashforge AD5X 0.6 Nozzle"): "Matte Red @Flashforge AD5X 0.6"}
        files = {"Matte Red @Flashforge AD5X 0.4.json": {"filament_id": "SPLRED04"},
                 "Matte Red @Flashforge AD5X 0.6.json": {"filament_id": "SPLRED06"}}
        sp.publish_profiles(names, targets, files)
        self.spooler_reads()
        result = self.ours()
        profiles = spools.read_profiles(self.storage, result["started"])
        view = {**self.view, "model": "Flashforge-AD5X"}
        device = {"id": "1" * 32, "host": "192.0.2.1"}
        with mock.patch.object(orca, "host", types.SimpleNamespace(preset_bundle=lambda: bundle), create=True):
            for name, expected in (("Bench AD5X", {2: "SPLRED04"}), ("Bench AD5X 0.6", {2: "SPLRED06"}),
                                   ("Bench AD5X edited", {}), ("Bench AD5X", {2: "SPLRED04"})):
                with self.subTest(preset=name):
                    active[0] = by_name[name]
                    label = agent._spooler_label(agent._preset_model(device), view)
                    self.assertEqual(spools.tray_ids(result, profiles, label), expected)
        self.assert_read_only()

    def test_spooler_and_flashforge_reloads_leave_nothing_behind(self):
        self.spooler_reads()
        first = self.ours()
        self.leave()
        self.assertEqual(self.ours()["state"], "absent")
        self.leave = join_mesh(sp, self.data, session="second")
        self.assertEqual(self.ours()["state"], "waiting")
        self.spooler_reads()
        second = self.ours()
        self.assertEqual(second["slots"], first["slots"])
        self.assertNotEqual(second["key"], first["key"])

        orca.host = types.SimpleNamespace(plugin=types.SimpleNamespace(storage=lambda: str(self.storage)),
                                          app_info=lambda: {"language": "en"})
        page = flashforgecontrol.FlashforgePage()
        printer = {"id": "1" * 32, "name": "Bench", "host": "192.0.2.1", "serial": "s", "code": "c"}
        for _ in range(2):
            with mock.patch.object(core, "load", return_value={"printers": [printer], "active": printer["id"]}):
                page.on_load()
            peer = sp._peer["mesh"].peer("flashforgecontrol", legacy=False)
            self.assertEqual(peer.printers, [{"name": "Bench"}])
            shown = page._with_spools(printer, self.view)["spools"]
            self.assertEqual(shown["slots"][1], {"slot": 2, "spool": {"id": 7, "name": "Matte Red", "remaining": 640.0}})
            page.on_unload()
            self.assertIsNone(sp._peer["mesh"].peer("flashforgecontrol", legacy=False))
            self.assertEqual(page._with_spools(printer, self.view)["spools"]["state"], "absent")
        self.assert_read_only()


if __name__ == "__main__":
    print(f"Spooler under test: {sp.PLUGIN_VERSION} ({SPOOLER})")
    unittest.main()
