"""Spooler stock beside station slots: read-only, exact locations, and every uncertain case left unassigned."""

import importlib
import json
import os
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1] / "src/flashforgecontrol"
package = types.ModuleType("_flashforgecontrol_spools")
package.__path__ = [str(PACKAGE)]
package.VERSION = "0.1.0"
sys.modules[package.__name__] = package
spools = importlib.import_module(package.__name__ + ".spools")
mesh = importlib.import_module(package.__name__ + ".mesh")
core = importlib.import_module(package.__name__ + ".core")
moonraker = importlib.import_module(package.__name__ + ".moonraker")

NOW = 1_800_000_000.0


def row(sid=7, location="Bench A2", **over):
    return {"id": sid, "filament_id": 30 + sid, "name": "Matte Red", "vendor": "Generic", "material": "PLA",
            "colour": "F82D29", "colours": [], "remaining": 640.4, "initial": 1000.0, "location": location,
            "low": False, "use_first": False, "u1_bound": False, **over}


def cap(rows=None, **over):
    return {"v": 1, "source": "spoolman", "origin": "http://spoolman.invalid:7912", "gen": 3,
            "count": 1, "ts": NOW - 10, "low_stock_grams": 0, "rows": [row()] if rows is None else rows,
            "error": "", **over}


def snap(**over):
    return {"state": "running", "cap": cap(**over), "session": "s1", "others": set()}


def station(**slot2):
    slots = [{"id": i, "material": "PLA", "color": "#F82D29", "active": False, "present": True} for i in (1, 2, 3, 4)]
    slots[1].update(slot2)
    return {"station": "IFS", "slots": slots}


class AssociateTests(unittest.TestCase):
    def result(self, view=None, names=(), **over):
        return spools.associate("Bench", list(names), view or station(), snap(**over), NOW)

    def test_a2_shows_number_name_and_grams(self):
        result = self.result()
        self.assertEqual(result["state"], "ok")
        self.assertEqual(result["key"], "s1:3")
        self.assertEqual(result["slots"][2]["spool"]["id"], 7)
        self.assertEqual(spools.panel(result, {"kind": "flashforge"}), {
            "state": "ok", "plugin": "flashforgecontrol", "family": "flashforge-lan", "port": 8898,
            "slots": [{"slot": 2, "spool": {"id": 7, "name": "Matte Red", "remaining": 640.4}}]})

    def test_location_spaces_and_case_are_normalized_but_numbers_are_not_renumbered(self):
        for location, slot in (("  bench   a2 ", 2), ("BENCH A16", 16), ("Bench A1", 1)):
            with self.subTest(location=location):
                view = {"station_count": 16, "slots": [
                    {"id": i, "material": "PLA", "color": "#F82D29", "present": True} for i in range(1, 17)]}
                self.assertEqual(list(self.result(view, rows=[row(location=location)])["slots"]), [slot])
        for location in ("Bench A0", "Bench A17", "Bench A02", "Bench T2", "Bench S2", "Bench2 A2", "Bench A2 x",
                         "Bench-A2", "Other A2", "", None, 5):
            with self.subTest(location=location):
                self.assertEqual(self.result(rows=[row(location=location)])["slots"], {})

    def test_every_uncertain_case_names_a_reason_and_no_spool(self):
        cases = {
            "station": ({"station": "", "slots": station()["slots"]}, [row()]),
            "no_slot": ({"station": "IFS", "slots": station()["slots"][:1]}, [row()]),
            "empty": (station(present=False), [row()]),
            "empty unknown": (station(present=None), [row()]),
            "material": (station(material="PETG"), [row()]),
            "colour": (station(color="#2E54DD"), [row()]),
            "incomplete slot": (station(material=""), [row()]),
            "incomplete colour": (station(color=""), [row()]),
            "incomplete grams": (station(), [row(remaining=None)]),
            "incomplete name": (station(), [row(name=" ")]),
            "incomplete multicolour": (station(), [row(colours=["F82D29", "FFFFFF"])]),
            "incomplete colours": (station(), [row(colours=5)]),
            "incomplete filament": (station(), [row(filament_id="30")]),
            "duplicate location": (station(), [row(7), row(8)]),
            "duplicate id": (station(), [row(7), row(7, location="Shelf")]),
        }
        for name, (view, rows) in cases.items():
            with self.subTest(name):
                slot = self.result(view, rows=rows)["slots"][2]
                self.assertNotIn("spool", slot)
                self.assertEqual(slot["reason"], name.split()[0])

    def test_invalid_z_mod_slot_data_is_not_called_a_station_operation(self):
        # Integration finding zmod-invalid-limit-reason: color_limit 17 gave "station" (readings held) to every claim.
        for color in ({"color_limit": 17, "slots": []}, {"color_limit": 2, "slots": [{"ID": 1}, {"ID": 1}]}, None):
            with self.subTest(color=color):
                status = {"print_stats": {"state": "standby"}, **({"zmod_color": color} if color else {})}
                view = moonraker.report(status)
                self.assertEqual((view["station_count"], view["slots"]), (0, []))
                result = self.result(view, rows=[row(sid, location=f"Bench A{sid}") for sid in (1, 9)])
                self.assertEqual(result["slots"], {1: {"reason": "no_slot"}, 9: {"reason": "no_slot"}})
        held = self.result({"station": "", "slots": station()["slots"]})
        self.assertEqual(held["slots"], {2: {"reason": "station"}})

    def test_close_colour_is_accepted_but_never_used_to_choose(self):
        self.assertIn("spool", self.result(station(color="#F52F2C"))["slots"][2])
        unlocated = self.result(rows=[row(location="")])
        self.assertEqual(unlocated["slots"], {})

    def test_stock_states_assign_nothing(self):
        for state, over in {
            "stale": {"ts": NOW - 121}, "stale future": {"ts": NOW + 6}, "waiting": {"ts": 0},
            "not_spoolman": {"source": "bambu"}, "invalid_origin": {"origin": "http://user:pw@box:7912"},
            "invalid_origin ftp": {"origin": "ftp://box"}, "invalid_origin port": {"origin": "http://box:99999"},
            "error": {"error": "refused"}, "invalid": {"gen": "3"}, "invalid rows": {"rows": {"7": row()}},
        }.items():
            with self.subTest(state):
                result = self.result(**over)
                self.assertEqual((result["state"], result["slots"]), (state.split()[0], {}))
        self.assertEqual(self.result(ts=NOW - 119)["state"], "ok")

    def test_names_that_another_destination_uses_assign_nothing(self):
        self.assertEqual(self.result(names=["bench"])["state"], "name_conflict")
        other = {**snap(), "others": {"bench"}}
        self.assertEqual(spools.associate("Bench", [], station(), other, NOW)["state"], "name_conflict")
        self.assertEqual(spools.associate("  ", [], station(), snap(), NOW)["state"], "name_conflict")
        ambiguous = self.result(names=["bench a2"])
        self.assertEqual(ambiguous["slots"], {2: {"reason": "ambiguous"}})

    def test_reader_states_and_changed_stock(self):
        class Reader:
            def __init__(self, *snaps):
                self.snaps = list(snaps)

            def snapshot(self):
                return self.snaps.pop(0) if len(self.snaps) > 1 else self.snaps[0]

        clock = lambda: NOW
        self.assertEqual(spools.read(None, "Bench", [], station())["state"], "absent")
        self.assertEqual(spools.read(Reader({**snap(), "started": NOW - 60}), "Bench", [], station(), clock)["started"],
                         NOW - 60)
        self.assertEqual(spools.read(Reader(snap()), "Bench", [], station(), clock)["slots"][2]["spool"]["id"], 7)
        for second in ({**snap(), "session": "s2"}, snap(gen=4), snap(ts=NOW - 5), {"state": "absent"}):
            with self.subTest(second=second):
                result = spools.read(Reader(snap(), second), "Bench", [], station(), clock)
                self.assertEqual((result["state"], result["slots"]), ("changed", {}))
        broken = types.SimpleNamespace(snapshot=lambda: 1 / 0)
        self.assertEqual(spools.read(broken, "Bench", [], station(), clock)["state"], "error")


class MeshReaderTests(unittest.TestCase):
    def setUp(self):
        self.spooler = mesh.Mesh("spooler", "Spooler", "0.48.4")
        self.addCleanup(self.spooler.leave)
        self.reader = spools.Reader("0.1.0")

    def test_reads_only_and_never_joins(self):
        self.assertEqual(self.reader.snapshot(), {"state": "absent"})
        self.spooler.join(caps={"stock": {"v": 1}})
        self.assertEqual(self.reader.snapshot(), {"state": "waiting"})
        self.spooler.version = "0.39.16"
        self.spooler.update(caps={"stock": {"v": 1}})
        self.assertEqual(self.reader.snapshot(), {"state": "update"})
        self.spooler.update(caps={"spool_source": {**cap(), "v": 2}})
        self.assertEqual(self.reader.snapshot(), {"state": "update"})
        self.spooler.update(caps={"spool_source": cap()})
        companion = mesh.Mesh("u1control", "U1 Control", "1")
        self.addCleanup(companion.leave)
        companion.join(printers=[{"name": "Workshop  U1", "link_name": "Bench"}, "odd"])
        found = self.reader.snapshot()
        self.assertEqual((found["state"], found["session"], found["others"]),
                         ("running", self.spooler.session, {"workshop u1", "bench"}))
        self.assertEqual(found["started"], self.spooler.started)
        registry = sys.modules[mesh.REGISTRY]
        self.assertNotIn("flashforgecontrol", registry.entries)
        self.assertEqual(registry.inbox.get("spooler", []), [])

    def test_a_stopped_or_stale_spooler_is_not_running(self):
        self.spooler.join(caps={"spool_source": cap()})
        self.spooler.clock = lambda: time.time() - 120
        self.spooler.touch()
        self.assertEqual(self.reader.snapshot(), {"state": "stale"})
        self.spooler.leave()
        self.assertEqual(self.reader.snapshot(), {"state": "absent"})


class ProfilesTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data = Path(temp.name) / "OrcaSlicer"
        (self.data / "system").mkdir(parents=True)
        (self.data / "spooler").mkdir()
        self.storage = self.data / "orca_plugins" / "plugin_data" / "flashforgecontrol"
        self.storage.mkdir(parents=True)
        self.result = spools.associate("Bench", [], station(), snap(), NOW)
        self.label = spools.target("Flashforge AD5X", "0.4,0.4")

    def write(self, doc, started=1):
        (self.data / "spooler" / "profiles.json").write_text(json.dumps(doc), encoding="utf-8")
        return spools.read_profiles(self.storage, started)

    def doc(self, **over):
        return {"version": 1, "updated": 1, "filaments": {"37": {"Flashforge AD5X 0.4": "_local/spooler/Red PLA"}},
                "ids": {"_local/spooler/Red PLA": "SPLRED", "_local/spooler/Red PLA #7": "SPLRED7"}, **over}

    def test_spool_preset_then_filament_preset_for_the_exact_label(self):
        self.assertEqual(self.label, "flashforge ad5x 0.4")
        self.assertEqual(spools.tray_ids(self.result, self.write(self.doc()), self.label), {2: "SPLRED"})
        entry = {"flashforge  AD5X 0.4": "_local/spooler/Red PLA #7"}
        spooled = self.doc(spools={"7": entry}, filaments={"37": entry})
        self.assertEqual(spools.tray_ids(self.result, self.write(spooled), self.label), {2: "SPLRED7"})
        other_printer = self.doc(spools={"7": {"Snapmaker U1": "_local/spooler/Red PLA #7"}})
        self.assertEqual(spools.tray_ids(self.result, self.write(other_printer), self.label), {2: "SPLRED"})

    def test_legacy_spool_map_must_link_the_current_filament(self):
        entry = {"Flashforge AD5X 0.4": "_local/spooler/Red PLA #7"}
        for doc in (self.doc(spools={"7": entry}, filaments={}),
                    self.doc(spools={"7": entry}, filaments={"38": entry}),
                    self.doc(spools={"7": entry}, filaments={"37": entry, "38": entry}),
                    self.doc(spools={"7": entry}),  # the current filament names a different spool
                    self.doc(spools={"9": entry}, filaments={"37": entry})):  # only another spool has a preset
            with self.subTest(doc=doc):
                self.assertEqual(spools.tray_ids(self.result, self.write(doc), self.label), {})
        no_filament = spools.associate("Bench", [], station(), snap(rows=[row(filament_id=None)]), NOW)
        self.assertEqual(spools.tray_ids(no_filament, self.doc(spools={"7": entry}), self.label), {})

    def test_without_proof_the_generic_profile_stays(self):
        for doc in (
            self.doc(filaments={"37": {"Flashforge AD5X": "_local/spooler/Red PLA"}}),        # no nozzle
            self.doc(filaments={"37": {"Flashforge AD5X 0.6": "_local/spooler/Red PLA"}}),    # other nozzle
            self.doc(filaments={"37": {"Flashforge AD5X 0.4": "_local/spooler/Red PLA",
                                       "flashforge ad5x  0.4": "_local/spooler/Red PLA #7"}}),  # ambiguous
            self.doc(spools={"7": {"Flashforge AD5X 0.4": "a", "flashforge ad5x 0.4": "b"}}),  # ambiguous spool
            self.doc(ids={"_local/spooler/Red PLA": "bad id!"}),
            self.doc(ids={}),
        ):
            with self.subTest(doc=doc):
                self.assertEqual(spools.tray_ids(self.result, self.write(doc), self.label), {})
        for doc in (self.doc(version=2), self.doc(version=True), self.doc(ids=[]), [1]):
            with self.subTest(doc=doc):
                self.assertIsNone(self.write(doc))
        self.assertEqual(spools.tray_ids(self.result, None, self.label), {})
        self.assertEqual(spools.tray_ids(self.result, self.doc(), None), {})
        stale = spools.associate("Bench", [], station(), snap(ts=NOW - 500), NOW)
        self.assertEqual(spools.tray_ids(stale, self.doc(), self.label), {})
        self.assertIsNone(spools.target("Flashforge AD5X", ""))

    def test_only_a_file_written_in_the_running_spooler_session_counts(self):
        # Integration finding c5-previous-session. Spooler writes "updated" as int(time.time()) and its mesh entry's
        # "started" as time.time(), so a file written in the second the session started still counts.
        started = 1_800_000_000.7
        self.assertIsNotNone(self.write(self.doc(updated=1_800_000_000), started))
        self.assertIsNotNone(self.write(self.doc(updated=1_800_000_900.5), started))
        for doc in (self.doc(updated=1_799_999_999), self.doc(updated=1_800_000_000 - 3600),
                    self.doc(updated="1800000001"), self.doc(updated=True), self.doc(updated=None),
                    self.doc(updated=float("nan")), {k: v for k, v in self.doc().items() if k != "updated"}):
            with self.subTest(doc=doc.get("updated", "missing")):
                self.assertIsNone(self.write(doc, started))
        for unknown in (None, True, "1800000000", float("inf")):
            with self.subTest(started=unknown):
                self.assertIsNone(self.write(self.doc(updated=1_800_000_001), unknown))

    def test_only_a_regular_bounded_file_in_spoolers_folder_is_read(self):
        self.assertIsNone(spools.read_profiles(self.storage, 1))
        self.assertIsNone(spools.read_profiles(None, 1))
        self.assertIsNone(spools.read_profiles(Path(tempfile.gettempdir()), 1))
        (self.data / "spooler" / "profiles.json").write_text("{not json", encoding="utf-8")
        self.assertIsNone(spools.read_profiles(self.storage, 1))
        (self.data / "spooler" / "profiles.json").write_bytes(b" " * (spools.PROFILES_MAX + 1))
        self.assertIsNone(spools.read_profiles(self.storage, 1))
        if hasattr(os, "symlink"):
            target = self.data / "elsewhere.json"
            target.write_text(json.dumps(self.doc()), encoding="utf-8")
            (self.data / "spooler" / "profiles.json").unlink()
            os.symlink(target, self.data / "spooler" / "profiles.json")
            self.assertIsNone(spools.read_profiles(self.storage, 1))


class StationStageTests(unittest.TestCase):
    def detail(self, model, **station):
        info = {"slotCnt": 4, "currentSlot": 0, "slotInfos": [
            {"slotId": i, "hasFilament": True, "materialName": "PLA", "materialColor": "#FFFFFF"} for i in (1, 2, 3, 4)],
            **station}
        return core.report({"model": model, "status": "ready", "hasMatlStation": 1, "matlStationInfo": info})

    def test_documented_ad5x_operation_explains_why_slots_are_held(self):
        view = self.detail("AD5X", stateAction=1, stateStep=2, currentLoadSlot=3)
        self.assertEqual(view["station"], "")
        self.assertEqual(view["station_stage"], {"action": 1, "step": 2, "slot": 3, "label": "load", "held": True})
        idle = self.detail("AD5X", stateAction=0, stateStep=0, currentLoadSlot=0)
        self.assertEqual((idle["station"], idle["station_stage"]["label"], idle["station_stage"]["held"]),
                         ("IFS", "idle", False))

    def test_creator_codes_stay_unlabeled_and_unknown_values_are_unknown(self):
        printing = self.detail("Creator 5 Pro", stateAction=4, stateStep=0, currentLoadSlot=0)
        self.assertEqual(printing["station"], "Material station")
        self.assertEqual(printing["station_stage"], {"action": 4, "step": 0, "slot": None, "label": "", "held": False})
        odd = self.detail("AD5X", stateAction="1", stateStep=-1, currentLoadSlot=True)
        self.assertEqual(odd["station_stage"], {"action": None, "step": None, "slot": None, "label": "", "held": True})
        unknown = self.detail("AD5X", stateAction=9)
        self.assertEqual((unknown["station_stage"]["label"], unknown["station_stage"]["held"]), ("", True))
        self.assertIsNone(core.report({"model": "AD5X"})["station_stage"])


if __name__ == "__main__":
    unittest.main()
