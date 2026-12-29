"""OrcaSlicer Device capability for saved LAN printers."""

import json
from pathlib import Path
from threading import Event, RLock, Thread
from urllib.parse import urlsplit

try:
    import orca
except ModuleNotFoundError as exc:
    if exc.name != "orca":
        raise
    orca = None

_api = getattr(orca, "printer_agent", None)


def _preset_endpoint(preset=None):
    try:
        if preset is None:
            preset = orca.host.preset_bundle().current_printer_preset()
        if preset.config_value("printer_agent") != AGENT_ID:
            return ""
        host = preset.config_value("print_host")
        if not host:
            return ""
        if "://" not in host:
            host = "http://" + host
        address = urlsplit(host)
        port = preset.config_value("printhost_port") or address.port
        if address.scheme == "http" and address.hostname:
            return f"{address.hostname}:{port}" if port else address.hostname
    except (AttributeError, RuntimeError, TypeError, ValueError):
        pass
    return ""


def _percent_fields(payload, view, fields):
    for dest, source, divisor in fields:
        value = view.get(source)
        if value is not None:
            payload[dest] = int(value / divisor)


from . import core, moonraker, spools

AGENT_ID = "flashforgecontrol"
_MODEL_IDS = {
    model.casefold(): "Flashforge-" + model.replace(" ", "-")
    for model in (
        "AD5X",
        "Adventurer 5M",
        "Adventurer 5M Pro",
        "Creator 5",
        "Creator 5 Pro",
    )
}
_PROBE_ERRORS = (core.AuthenticationError, OSError, RuntimeError, TypeError, ValueError)
_STATES = {
    "ready": "IDLE",
    "idle": "IDLE",
    "standby": "IDLE",
    "printing": "RUNNING",
    "paused": "PAUSE",
    "pause": "PAUSE",
    "heating": "PREPARE",
    "preparing": "PREPARE",
    "completed": "FINISH",
    "finished": "FINISH",
    "complete": "FINISH",
    "cancel": "FAILED",
    "cancelled": "FAILED",
    "canceled": "FAILED",
    "error": "FAILED",
}


# OrcaFilamentLibrary system presets. A display name alone is not a preset ID.
_GENERIC = {
    "PLA": "OFDSrzZ8",
    "PETG": "OFYPdQJh",
    "ABS": "OFY9muEs",
    "ASA": "OFLPAxz3",
    "PC": "OFLakOUI",
    "PA": "OFg8ndtj",
    "PLA-CF": "OFWbdGsC",
    "PA-CF": "OFQLcbps",
    "PETG-CF": "OFoYSJKi",
    "PCTG": "OFu1evlr",
    "PLA SILK": "OFesA6rF",
    "PLA MATTE": "OFmY0l6t",
    "PLA HIGH SPEED": "OFmpMwxS",
    "PETG HF": "OF7lOgYF",
}


def _tray(index, material="", color="", spooler_id=""):
    # spooler_id: the filament_id of the Spooler preset proven for this slot's spool (spools.tray_ids).
    preset = (spooler_id or _GENERIC.get(material, "")) if color else ""
    tray = {
        "id": str(index),
        "tag_uid": "0000000000000000",
        "tray_type": material.split(" ", 1)[0] if preset else "",
        "tray_info_idx": preset,
        "tray_color": color[1:].upper() + "FF" if color else "00000000",
    }
    if color:
        tray.update(cols=[tray["tray_color"]], ctype=1)
    if not preset:
        tray["tray_slot_placeholder"] = "1"
    return tray


def _ams(view, links=None):
    links = links or {}
    units, bits = [], 0
    if view.get("station_count"):
        count = view["station_count"]
        for unit in range((count + 3) // 4):
            trays = [_tray(i) for i in range(4)]
            for slot in view["slots"]:
                index = slot["id"] - 1
                if index // 4 == unit and slot.get("present") is True:
                    trays[index % 4] = _tray(index % 4, slot["material"].strip().upper(), slot["color"],
                                             links.get(slot["id"], ""))
                    bits |= 1 << index
            units.append({"id": str(unit), "info": "0002", "display_name": "Z-Mod", "tray": trays})
    elif view.get("station"):
        trays = [_tray(i) for i in range(4)]
        for slot in view["slots"]:
            if slot.get("present") is not True:
                continue
            index = slot["id"] - 1
            trays[index] = _tray(index, slot["material"].strip().upper(), slot["color"], links.get(slot["id"], ""))
            bits |= 1 << index
        units.append(
            {"id": "0", "info": "0002", "display_name": view["station"], "tray": trays}
        )
    return {
        "ams": units,
        "ams_exist_bits": f"{(1 << len(units)) - 1:X}",
        "tray_exist_bits": f"{bits:X}",
        "calibrate_remain_flag": False,
    }


def _probe(device):
    if device.get("kind") == "moonraker":
        return core.redact(moonraker.read(device), (device["host"],))
    raw = core.detail(device)
    if not isinstance(raw.get("status"), str) or not raw["status"].strip():
        raise ValueError("Missing printer status")
    view = core.report(raw)
    model = view["model"].casefold().removeprefix("flashforge ")
    view["model"] = _MODEL_IDS.get(model, "")
    view["firmware"] = core.redact(view["firmware"], (device["code"], device["serial"]))
    return view


def _root_printer(bundle, preset):
    """The system printer preset `preset` inherits from, or None when there is none or the host does not say.

    Adapted 2026-12-28 by bloodf from Spooler plugin/spooler/filament_profiles.py _root_printer at v0.48.5
    (https://github.com/bloodf/spooler), GPL-3.0-only, Copyright (C) 2026 Dan J Moore, Copyright (C) 2026 Heitor Ramon
    Ribeiro and Spooler contributors: the same walk up "inherits", so both sides name the same system preset."""
    seen = set()
    while preset is not None and getattr(preset, "is_system", None) is False and preset.name not in seen:
        seen.add(preset.name)
        parent = str(preset.config_value("inherits") or "").strip()
        preset = bundle.printers.find_preset(parent) if parent else None
    return preset if preset is not None and getattr(preset, "is_system", None) is True else None


def _bound_preset(bundle, device):
    """Return the bound printer's model and nozzle together with its system root."""
    preset = bundle.current_printer_preset()
    endpoint = _preset_endpoint(preset)
    if not endpoint or endpoint not in (device["host"], f"{device['host']}:{device.get('port', 8898)}"):
        return None, None
    nozzle = preset.config_value("nozzle_diameter")
    root = _root_printer(bundle, preset)
    # Orca accepts an inherited filament even if the copy's edited nozzle differs from its system preset.
    if root is not None and spools.first_nozzle(root.config_value("nozzle_diameter")) != spools.first_nozzle(nozzle):
        return None, None
    return (preset.config_value("printer_model"), nozzle), root


def _preset_model(device):
    try:
        preset, root = _bound_preset(orca.host.preset_bundle(), device)
        return (*preset, root.name if root else None) if preset else None
    except (AttributeError, RuntimeError, TypeError, ValueError):
        return None


def _spooler_label(preset, view):
    """Spooler's "<model> <nozzle>" label for the bound preset, only when its model is this device's."""
    if not preset or not isinstance(preset[0], str):
        return None
    model = spools.name_key(preset[0])
    if view.get("model"):
        if model != spools.name_key(view["model"].replace("-", " ")):
            return None
    elif model not in {spools.name_key(m.replace("-", " ")) for m in _MODEL_IDS.values()}:
        return None
    return spools.target(preset[0], preset[1])


def _confirmed_ids(device, view, candidates):
    """Recheck queued candidates on the UI thread, immediately before publishing the trays."""
    try:
        bundle = orca.host.preset_bundle()
        preset, root = _bound_preset(bundle, device)
        label = _spooler_label(preset, view)
        if not label or root is None or not root.name:
            return {}
        roots = (root.name, json.dumps(root.name, ensure_ascii=False))
        filaments = bundle.filaments
    except (AttributeError, RuntimeError, TypeError, ValueError):
        return {}

    links = {}
    for sid, (queued_label, name, fid) in candidates.items():
        if queued_label != label:
            continue
        try:
            filament = filaments.find_preset(name)
            if filament is None or filament.name != name or filament.is_compatible is not True:
                continue
            # Spooler publishes flat presets for one root. Orca may store filament_id outside the config.
            if filament.config_value("inherits") or filament.config_value("compatible_printers") not in roots:
                continue
            if filament.config_value("filament_id") in (None, fid):
                links[sid] = fid
        except (AttributeError, RuntimeError, TypeError, ValueError):
            continue
    return links


def _status(device, view, links=None):
    payload = {
        "command": "push_status",
        "ams": _ams(view, links),
        "msg": 0,
        "sequence_id": "0",
        "support_mqtt_alive": True,
        "sdcard": False,
        "home_flag": 0,
        "support_send_to_sd": False,
    }
    state = _STATES.get(view["status"].casefold())
    if state:
        payload["gcode_state"] = state
    filename = core.redact(view["file"], (device.get("code", ""), device.get("serial", ""), device["host"]))
    payload["subtask_name"] = payload["gcode_file"] = filename
    _percent_fields(
        payload,
        view,
        (
            ("mc_percent", "progress", 1),
            ("mc_remaining_time", "remaining", 60),
            ("layer_num", "layer", 1),
            ("total_layer_num", "layers", 1),
        ),
    )
    temperatures = {
        "Nozzle": "nozzle",
        "Right nozzle": "nozzle",
        "Bed": "bed",
        "Chamber": "chamber",
    }
    for row in view["temperatures"]:
        prefix = "nozzle" if row.get("active") else temperatures.get(row["label"])
        if prefix:
            if row["current"] is not None:
                payload[prefix + "_temper"] = row["current"]
            if row["target"] is not None:
                payload[prefix + "_target_temper"] = row["target"]
    return json.dumps({"print": payload})


if isinstance(getattr(_api, "PrinterAgentBase", None), type) and callable(
    getattr(_api, "AgentInfo", None)
):

    class FlashforgeAgent(_api.PrinterAgentBase):
        """Publish saved LAN devices and monitor the one selected in OrcaSlicer."""

        def __init__(self):
            super().__init__()
            self._lock = RLock()
            self._wake = Event()
            self._worker = None
            self._generation = 0
            self._target = None
            self._selected = ""
            self._firmware = ""
            self._folder = None
            self._closed = False
            self._callbacks = {}
            self._stock = None
            self._preset = None
            self._preset_asked = None   # generation of the preset read waiting on the UI thread

        def get_name(self):
            return "Flashforge Control LAN"

        def get_filament_sync_mode(self):
            return _api.FilamentSyncMode.Subscription

        def get_agent_info(self):
            from . import VERSION

            return _api.AgentInfo(
                AGENT_ID,
                self.get_name(),
                VERSION,
                "Flashforge Control device monitoring",
            )

        def on_load(self):
            from . import VERSION

            try:
                storage = orca.host.plugin.storage()
                self._folder = Path(storage) if storage else None
            except (AttributeError, OSError, RuntimeError, TypeError, ValueError):
                self._folder = None
            self._stock = spools.Reader(VERSION)
            self._stock.publish(self._folder)

        def on_unload(self):
            with self._lock:
                self._closed = True
                self._detach()
                self._callbacks.clear()
                if self._stock:
                    self._stock.close()
                self._stock = None

        def _devices(self):
            folder = self._folder
            if folder is None:
                return {}
            try:
                current = core.load(folder)
                stock = self._stock
                if stock is not None:
                    stock.publish(folder, current.get("revision"))
                return {device["id"]: device for device in current["printers"]}
            except _PROBE_ERRORS:
                return {}

        def _lookup(self, dev_id, devices):
            if dev_id in devices:
                return devices[dev_id]
            # The host creates an address-based device for a preset with a print host.
            matches = [
                device
                for device in devices.values()
                if (dev_id == device["host"] or dev_id == f"{device['host']}:{device.get('port', 8898)}")
            ]
            return matches[0] if len(matches) == 1 else None

        def _set_callback(self, name, fn):
            with self._lock:
                if not self._closed:
                    self._callbacks[name] = fn
            return 0

        def set_on_ssdp_msg_fn(self, fn):
            return self._set_callback("discovery", fn)

        def set_on_local_connect_fn(self, fn):
            return self._set_callback("connection", fn)

        def set_on_local_message_fn(self, fn):
            return self._set_callback("status", fn)

        def set_queue_on_main_fn(self, fn):
            return self._set_callback("queue", fn)

        def _unused_callback(self, fn):
            return 0

        set_on_message_fn = _unused_callback
        set_on_user_message_fn = _unused_callback
        set_on_printer_connected_fn = _unused_callback
        set_on_subscribe_failure_fn = _unused_callback
        set_server_callback = _unused_callback

        def _emit(self, generation, name, *args, trays=None):
            def deliver():
                with self._lock:
                    if self._closed or generation != self._generation:
                        return
                    if name == "status" or (name == "connection" and args[0] == 0):
                        device = self._target
                        devices = self._devices()
                        if device is None or not self._current(device, generation, devices):
                            return
                    fn = self._callbacks.get(name)
                    if fn is None:
                        return
                    if trays is not None and queue is not None:
                        view, pending = trays
                        names = [spools.name_key(d["name"]) for d in devices.values() if d["id"] != device["id"]]
                        candidates = spools.current_presets(self._stock, device["name"], names, view, pending)
                        links = _confirmed_ids(device, view, candidates) if candidates else {}
                        if links:
                            fn(args[0], _status(device, view, links))
                            return
                    fn(*args)

            with self._lock:
                queue = self._callbacks.get("queue")
            try:
                if queue is None:
                    deliver()
                else:
                    queue(deliver)
            except (RuntimeError, TypeError, ValueError):
                return

        def start_discovery(self, start, sending):
            if not start:
                return True
            preset_endpoint = _preset_endpoint()
            for device in self._devices().values():
                address = f"{device['host']}:{device.get('port', 8898)}"
                # Let Orca establish the preset's binding and its required access marker.
                if preset_endpoint in (address, device["host"]):
                    continue
                payload = json.dumps(
                    {
                        "dev_id": device["id"],
                        "dev_name": device["name"],
                        "dev_ip": address,
                        "dev_type": "",
                        "dev_signal": "0",
                        "connect_type": "lan",
                        "bind_state": "free",
                        "sec_link": "secure",
                        "ssdp_version": "v1",
                    }
                )
                with self._lock:
                    callback = self._callbacks.get("discovery")
                    if self._closed:
                        return False
                    if callback is not None:
                        callback(payload)
            return True

        def bind_detect(self, dev_ip, sec_link, detect):
            if self._closed:
                return -1
            matches = [
                device
                for device in self._devices().values()
                if dev_ip in (device["host"], f"{device['host']}:{device.get('port', 8898)}")
            ]
            if len(matches) != 1:
                return -1
            device = matches[0]
            try:
                view = _probe(device)
            except _PROBE_ERRORS:
                return -1
            if self._closed or self._devices().get(device["id"]) != device:
                return -1
            detect.dev_id = device["id"]
            detect.dev_name = device["name"]
            detect.model_id = view.get("model", "")
            detect.version = view.get("firmware", "")
            detect.connect_type = "lan"
            detect.bind_state = "free"
            return 0

        def get_user_selected_machine(self):
            with self._lock:
                return self._selected

        def set_user_selected_machine(self, dev_id):
            if dev_id and self._lookup(dev_id, self._devices()) is None:
                return -1
            with self._lock:
                if self._closed:
                    return -1
                if self._selected != dev_id:
                    self._detach()
                    self._selected = dev_id
            return 0

        def connect_printer(self, params):
            device = self._lookup(params.dev_id, self._devices())
            if (
                device is None
                or device["host"] != params.host
                or params.port not in ("", str(device.get("port", 8898)))
                or params.use_ssl
            ):
                return -1
            preset = _preset_model(device)
            with self._lock:
                if self._closed:
                    return -1
                if self._target == device and self._selected == params.dev_id:
                    self._preset = preset
                    return 0
                self._detach()
                self._selected = params.dev_id
                self._target = device
                self._preset = preset
                if self._worker is None:
                    worker = Thread(
                        target=self._poll, daemon=True, name=AGENT_ID + "-device"
                    )
                    self._worker = worker
                    try:
                        worker.start()
                    except (PermissionError, RuntimeError):
                        self._worker = None
                        self._detach()
                        return -1
            return 0

        def _detach(self):
            self._generation += 1
            self._target = None
            self._firmware = ""
            self._preset = None
            self._wake.set()

        def disconnect_printer(self):
            with self._lock:
                self._detach()
                self._selected = ""
            return 0

        def _poll(self):
            generation = -1
            while True:
                with self._lock:
                    self._wake.clear()
                    device = self._target
                    if device is None or self._closed:
                        self._worker = None
                        return
                    if generation != self._generation:
                        generation = self._generation
                        connected = None
                    dev_id = self._selected
                self._ask_preset(generation, device)
                if self._lookup(dev_id, self._devices()) != device:
                    self._emit(
                        generation, "connection", 2 if connected else 1, dev_id, ""
                    )
                    with self._lock:
                        if generation == self._generation:
                            self._target = None
                    continue
                try:
                    view = _probe(device)
                    if not self._current(device, generation):
                        continue
                    status = _status(device, view)
                    pending = self._links(device, view, generation) if self._callbacks.get("queue") else None
                except _PROBE_ERRORS:
                    if connected is not False:
                        self._emit(
                            generation, "connection", 2 if connected else 1, dev_id, ""
                        )
                    connected = False
                else:
                    if self._devices().get(device["id"]) != device:
                        continue
                    if "firmware" in view:
                        with self._lock:
                            if generation == self._generation:
                                self._firmware = view["firmware"]
                    if connected is not True:
                        self._emit(generation, "connection", 0, dev_id, "")
                    connected = True
                    self._emit(generation, "status", dev_id, status, trays=(view, pending) if pending else None)
                self._wake.wait(3)

        def _ask_preset(self, generation, device):
            # OrcaSlicer may switch to another nozzle's preset on the same address without connect_printer or pushall
            # (GUI_App::switch_printer_agent). Read the active preset again each cycle on the UI thread, through the
            # host's queue. One read at a time per connection: a slow UI never piles up reads. Without a queue the
            # preset is read only on connect_printer and pushall, as before (never from this worker thread).
            with self._lock:
                fn = self._callbacks.get("queue")
                if fn is None or self._closed or self._preset_asked == generation or generation != self._generation:
                    return
                self._preset_asked = generation

            def read():
                try:
                    with self._lock:
                        if self._closed or generation != self._generation:
                            return
                    preset = _preset_model(device)
                    with self._lock:
                        if not self._closed and generation == self._generation and preset != self._preset:
                            self._preset = preset
                            self._wake.set()
                finally:
                    with self._lock:
                        if self._preset_asked == generation:
                            self._preset_asked = None

            try:
                fn(read)
            except (RuntimeError, TypeError, ValueError):
                with self._lock:
                    if self._preset_asked == generation:
                        self._preset_asked = None

        def _links(self, device, view, generation):
            # Read-only: Spooler's stock and profiles.json; None keeps the generic profiles.
            with self._lock:
                reader, preset = self._stock, self._preset
                if generation != self._generation:
                    return None
            try:
                label = _spooler_label(preset, view)
                if reader is None or label is None:
                    return None
                names = [spools.name_key(d["name"]) for d in self._devices().values() if d["id"] != device["id"]]
                result = spools.read(reader, device["name"], names, view)
                profiles, revision = spools.profile_snapshot(self._folder, result.get("started"))
                candidates = spools.tray_presets(result, profiles, label, preset[2])
                return (candidates, result, revision) if candidates else None
            except Exception:  # noqa: BLE001 - optional profiles must never stop status updates
                return None

        def _job_target(self, params):
            if params.connection_type != "lan":
                return None
            with self._lock:
                device = self._target
                generation = self._generation
                if device is None or params.dev_id != self._selected:
                    return None
                if params.dev_ip not in (device["host"], f"{device['host']}:{device.get('port', 8898)}"):
                    return None
            if not self._current(device, generation):
                return None
            return device, generation

        def _current(self, device, generation, devices=None):
            with self._lock:
                return (
                    self._generation == generation
                    and self._target == device
                    and self._lookup(self._selected, devices if devices is not None else self._devices()) == device
                )

        def _unsupported(self, *args):
            return -7020

        check_cert = _unsupported
        ping_bind = _unsupported
        bind = _unsupported
        unbind = _unsupported
        start_print = _unsupported
        start_local_print = _unsupported
        start_local_print_with_record = _unsupported
        start_sdcard_print = _unsupported

        def send_message(self, dev_id, json_str, qos, flag):
            return -7010

        def send_message_to_printer(self, dev_id, json_str, qos, flag):
            # Orca automatically requests these on each successful LAN connection.
            if not isinstance(json_str, str) or len(json_str) > 4096:
                return -7010
            try:
                payload = json.loads(json_str)
            except (ValueError, RecursionError):
                return -7010
            if not isinstance(payload, dict) or len(payload) != 1:
                return -7010
            section, body = next(iter(payload.items()))
            if not isinstance(body, dict):
                return -7010
            command = section, body.get("command")
            if command not in (("pushing", "pushall"), ("info", "get_version")):
                return -7010
            with self._lock:
                if self._target is None or self._selected != dev_id:
                    return -1
                generation = self._generation
                firmware = self._firmware
                target = self._target
            if section == "pushing":
                # Orca sends pushall from its UI thread (connection result, keep-alive timer): read the active preset
                # again, so a nozzle change without a new connect_printer never keeps the previous nozzle's presets.
                # Adapted 2026-12-28 by bloodf from Creality Control crealitycontrol/agent.py at commit 5204c00
                # (https://github.com/bloodf/crealitycontrol), GPL-3.0-only, Heitor Ramon Ribeiro (bloodf).
                preset = _preset_model(target)
                with self._lock:
                    if generation == self._generation:
                        self._preset = preset
                        self._wake.set()
                return 0
            reply = {
                "command": "get_version",
                "module": [{"name": "ota", "sw_ver": firmware}] if firmware else [],
                "result": "success" if firmware else "fail",
            }
            self._emit(generation, "status", dev_id, json.dumps({"info": reply}))
            return 0

        def start_send_gcode_to_sdcard(self, params, update_fn, cancel_fn, wait_fn):
            target = self._job_target(params)
            if target is None:
                return -1
            device, generation = target
            if params.project_name == "verify_job":
                try:
                    _probe(device)
                except _PROBE_ERRORS:
                    return -1
                return 0 if self._current(device, generation) else -1
            return -7020

else:
    FlashforgeAgent = None
