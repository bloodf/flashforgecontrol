"""Private Flashforge LAN transport and settings."""

import hmac
import http.client
import ipaddress
import json
import math
import os
import re
import socket
import tempfile
import threading
import time
import urllib.error
import urllib.request
import uuid
from contextlib import contextmanager
from pathlib import Path

MAX_RESPONSE = 1024 * 1024


def address(value):
    try:
        ip = ipaddress.ip_address(value)
    except ValueError:
        raise ValueError("Enter a private IPv4 address") from None
    if ip.version != 4 or not (
        ip in ipaddress.ip_network("10.0.0.0/8")
        or ip in ipaddress.ip_network("172.16.0.0/12")
        or ip in ipaddress.ip_network("192.168.0.0/16")
    ):
        raise ValueError("Enter a private IPv4 address")
    return str(ip)


class AuthenticationError(Exception):
    pass


class PrinterResponseError(ValueError):
    """A printer rejected a request for a reason other than credentials."""

    def __init__(self, code):
        self.code = code
        super().__init__("Printer rejected request")


OPERATION_SECONDS = 10


def remaining(deadline):
    seconds = deadline - time.monotonic()
    if seconds <= 0:
        raise TimeoutError("Operation expired")
    return seconds


def _interrupt(sock):
    try:
        sock.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass


@contextmanager
def response_for(req, opener, deadline, idle=5):
    # One absolute budget also covers headers and slow, continuously arriving bodies.
    timeout = min(idle, remaining(deadline))
    if opener is not None:
        with opener.open(req, timeout=timeout) as response:
            yield response
        remaining(deadline)
        return
    connection = http.client.HTTPConnection(req.host, timeout=timeout)
    try:
        connection.connect()
        timer = threading.Timer(remaining(deadline), _interrupt, (connection.sock,))
        timer.daemon = True
        timer.start()
        try:
            remaining(deadline)
            connection.request(req.get_method(), req.selector, req.data, dict(req.header_items()))
            with connection.getresponse() as response:
                if response.status != 200:
                    raise urllib.error.HTTPError(req.full_url, response.status, "Rejected", response.headers, None)
                yield response
                remaining(deadline)
        finally:
            timer.cancel()
    except http.client.HTTPException as exc:
        raise ConnectionError("Incomplete response") from exc
    finally:
        connection.close()


def request(printer, path, payload=None, opener=None, *, deadline=None):
    if deadline is None:
        deadline = time.monotonic() + OPERATION_SECONDS
    host = address(printer["host"])
    data = {"serialNumber": printer["serial"], "checkCode": printer["code"]}
    if payload is not None:
        data["payload"] = payload
    body = json.dumps(data).encode()
    req = urllib.request.Request(
        "http://" + host + ":8898/" + path,
        data=body,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with response_for(req, opener, deadline) as response:
            raw = response.read(MAX_RESPONSE + 1)
        if len(raw) > MAX_RESPONSE:
            raise ValueError("Response too large")
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise TypeError("Invalid response")
        code = data.get("code")
        if type(code) not in (int, str) or str(code) not in (
            "0",
            "1",
            "-1",
            "-2",
            "2",
            "3",
        ):
            raise ValueError("Invalid response code")
        if str(code) == "1":
            raise AuthenticationError("Printer rejected credentials")
        if str(code) != "0":
            raise PrinterResponseError(int(code))
        return data
    except urllib.error.HTTPError as exc:
        exc.close()
        if exc.code in (401, 403):
            raise AuthenticationError("Printer rejected credentials") from None
        raise ConnectionError("Printer request failed") from None
    except PermissionError:
        raise
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        if isinstance(getattr(exc, "reason", None), PermissionError):
            raise PermissionError("Access denied") from None
        raise ConnectionError("Printer unreachable") from None
    except (json.JSONDecodeError, UnicodeDecodeError, RecursionError):
        raise ValueError("Invalid response") from None


def detail(printer, opener=None, *, deadline=None):
    data = request(printer, "detail", opener=opener, deadline=deadline)
    if not isinstance(data.get("detail"), dict):
        raise TypeError("Invalid response")
    return data["detail"]


MAX_FILES = 512


def files(printer, opener=None, *, deadline=None):
    """List stored print files, with optional AD5X metadata and no file operations."""
    data = request(printer, "gcodeList", opener=opener, deadline=deadline)
    names = data.get("gcodeList")
    details = data.get("gcodeListDetail", [])
    if names is None and "gcodeListDetail" in data and isinstance(details, list):
        names = [
            item.get("gcodeFileName") if isinstance(item, dict) else None
            for item in details
        ]
    if not isinstance(names, list) or len(names) > MAX_FILES:
        raise ValueError("Invalid file list")
    if not isinstance(details, list) or len(details) > MAX_FILES:
        raise ValueError("Invalid file metadata")
    seen = set()
    result = []
    for name in names:
        if (
            not isinstance(name, str)
            or not name
            or len(name) > 255
            or name in (".", "..")
            or "/" in name
            or "\\" in name
            or any(ord(c) < 32 or ord(c) == 127 for c in name)
            or name in seen
        ):
            raise ValueError("Invalid filename")
        seen.add(name)
        result.append(
            {
                "name": name,
                "printing_time": None,
                "filament_weight": None,
                "tool_count": None,
                "uses_station": None,
            }
        )
    index = {entry["name"]: entry for entry in result}
    metadata_seen = set()
    for item in details:
        if not isinstance(item, dict) or not isinstance(item.get("gcodeFileName"), str):
            raise TypeError("Invalid file metadata")
        name = item["gcodeFileName"]
        if name not in index or name in metadata_seen:
            raise ValueError("Invalid file metadata")
        metadata_seen.add(name)
        entry = index[name]
        for source, target, maximum in (
            ("printingTime", "printing_time", 315360000),
            ("totalFilamentWeight", "filament_weight", 1000000),
            ("gcodeToolCnt", "tool_count", 16),
        ):
            value = item.get(source)
            if value is None:
                continue
            if (
                type(value) not in (int, float)
                or not math.isfinite(value)
                or value < 0
                or value > maximum
                or (source == "gcodeToolCnt" and (type(value) is not int))
            ):
                raise ValueError("Invalid file metadata")
            entry[target] = value
        station = item.get("useMatlStation")
        if station is not None and type(station) is not bool:
            raise ValueError("Invalid file metadata")
        entry["uses_station"] = station
    return result


LIGHT_ACTIONS = {"light_on": "open", "light_off": "close"}
SUPPORTED_MODELS = {
    "adventurer 5m",
    "adventurer 5m pro",
    "ad5x",
    "creator 5",
    "creator 5 pro",
}


def light_identity(detail, action):
    model = detail.get("model")
    state = detail.get("lightStatus")
    pid = detail.get("pid")
    if (
        not isinstance(model, str)
        or model.strip().lower() not in SUPPORTED_MODELS
        or (pid is not None and (type(pid) is not int or pid < 0))
        or state not in ("open", "close")
        or state == LIGHT_ACTIONS[action]
    ):
        raise ValueError("Unavailable or changed chamber light")
    return state, model.strip().lower(), pid


def control(printer, action, opener=None, *, deadline=None):
    if action in LIGHT_ACTIONS:
        request(
            printer,
            "control",
            {"cmd": "lightControl_cmd", "args": {"status": LIGHT_ACTIONS[action]}},
            opener, deadline=deadline,
        )
        return
    if action not in ("pause", "continue", "cancel"):
        raise ValueError("Invalid action")
    request(
        printer,
        "control",
        {"cmd": "jobCtl_cmd", "args": {"jobID": "", "action": action}},
        opener, deadline=deadline,
    )


def job_identity(detail, action):
    if any(
        not isinstance(detail.get(k), str) for k in ("status", "printFileName", "model")
    ):
        raise ValueError("Invalid job telemetry")
    state = detail["status"].strip().lower()
    file = detail["printFileName"].strip()
    model = detail["model"].strip().lower()
    pid = detail.get("pid")
    if pid is not None and (type(pid) is not int or pid < 0):
        raise ValueError("Invalid printer model")
    if model not in SUPPORTED_MODELS and pid not in (35, 36, 38, 40, 41):
        raise ValueError("Unsupported printer model")
    allowed = {
        "pause": ("printing",),
        "continue": ("paused",),
        "cancel": ("printing", "paused"),
    }
    if action not in allowed or state not in allowed[action] or not file:
        raise ValueError("No matching active job")
    try:
        if any(
            type(detail[k]) not in (int, float)
            for k in ("printDuration", "printProgress")
        ):
            raise ValueError()
        duration = float(detail["printDuration"])
        progress = float(detail["printProgress"])
    except (KeyError, TypeError, ValueError, OverflowError):
        raise ValueError("Missing job telemetry") from None
    if (
        not math.isfinite(duration)
        or not math.isfinite(progress)
        or duration < 0
        or not 0 <= progress <= 1
    ):
        raise ValueError("Invalid job telemetry")
    return (state, file, model, pid, duration, progress, _job_id(detail))


_RUN_KEY = os.urandom(32)


def _job_id(detail):
    run = detail.get("jobID")
    if run is None or run in ("", "0") or (type(run) is int and run == 0):
        run = None
    elif not ((type(run) is int and run > 0) or
              (isinstance(run, str) and run.strip() == run and run.isprintable() and len(run) <= 128)):
        raise ValueError("Invalid job ID")
    return run


def same_job(before, after, interval):
    if (before[:4] != after[:4] or after[4] < before[4] or after[5] < before[5]
            or not math.isfinite(interval) or interval < 0):
        return False
    if before[6] is not None or after[6] is not None:
        return before[6] == after[6]
    # Elapsed seconds may stop while paused. Allow one tick of rounding, never a possible restart.
    return interval + 1 < after[4] <= before[4] + interval + 1


def camera(printer, opener=None, clock=time.monotonic, *, deadline=None):
    """Read one bounded JPEG from the documented same-host MJPEG stream, without credentials."""
    host = address(printer["host"])
    req = urllib.request.Request(
        "http://" + host + ":8080/?action=stream",
        headers={"Accept": "multipart/x-mixed-replace, image/jpeg"},
    )
    deadline = min(deadline, clock() + 5) if deadline is not None else clock() + 5
    try:
        with response_for(req, opener, deadline, idle=2) as response:
            data = bytearray()
            start = -1
            while len(data) <= MAX_RESPONSE and clock() < deadline:
                part = response.read1(min(4096, MAX_RESPONSE + 1 - len(data)))
                if not part:
                    break
                data.extend(part)
                if start < 0:
                    start = data.find(b"\xff\xd8")
                if start >= 0:
                    end = data.find(b"\xff\xd9", start + 2)
                    if end >= 0 and end + 2 <= MAX_RESPONSE and clock() < deadline:
                        return bytes(data[start : end + 2])
        raise ValueError("No complete camera frame")
    except PermissionError:
        raise
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        if isinstance(getattr(exc, "reason", None), PermissionError):
            raise PermissionError("Access denied") from None
        raise ConnectionError("Camera unavailable") from None


def _station_name(raw, slots):
    station = raw.get("matlStationInfo")
    if not isinstance(station, dict) or not isinstance(station.get("slotInfos"), list):
        return ""
    present = raw.get("hasMatlStation", 1)
    if type(present) is not int or present != 1:
        return ""
    model = str(raw.get("model", "")).casefold().removeprefix("flashforge ")
    if model == "ad5x":
        name, actions = "IFS", (0,)
    elif model in ("creator 5", "creator 5 pro"):
        # Creator 5 Pro reports 4 and 5 during normal printing and completion.
        name, actions = "Material station", (0, 4, 5)
    else:
        return ""
    for field, allowed in (
        ("stateAction", actions),
        ("currentLoadSlot", (0,)),
        ("stateStep", (0,)),
    ):
        value = station.get(field, 0)
        if type(value) is not int or value not in allowed:
            return ""
    ids = {slot["id"] for slot in slots}
    count = station.get("slotCnt")
    if count is None:
        return name if ids == {1, 2, 3, 4} else ""
    return name if type(count) is int and count == 4 and ids <= {1, 2, 3, 4} else ""


# Adapted 2026-12-28 by bloodf from _station_stage_text in copersdann/flashforge-ifs-orca at commit
# 28ff3c02659e0c79a8c4f4374df231e8faf9e13f, plugin/flashforge_ifs.py lines 214-224, MIT License,
# Copyright (c) 2026 copersdann (full text in licenses/flashforge-ifs-orca-LICENSE.txt and in the wheel).
# Changes: structured codes instead of text, and labels only for the AD5X values documented in
# Parallel-7/flashforge-api-docs@7e3bc8b endpoints_ad5x_1.2.1.yaml (stateAction 0 idle, 1 load, 2 unload,
# 3 cancel). The Creator 5 reference documents no meanings, and Creator 5 Pro reports 4 and 5 during normal
# printing, so those codes stay unlabeled. A missing or invalid code is None, shown as unknown.
_AD5X_ACTIONS = {0: "idle", 1: "load", 2: "unload", 3: "cancel"}


def _station_stage(raw, name):
    """Raw station operation codes, a documented label and whether station data is withheld."""
    station = raw.get("matlStationInfo")
    if not isinstance(station, dict) or not isinstance(station.get("slotInfos"), list):
        return None

    def code(key):
        value = station.get(key)
        return value if type(value) is int and 0 <= value <= 9999 else None

    action = code("stateAction")
    model = str(raw.get("model", "")).casefold().removeprefix("flashforge ")
    present = raw.get("hasMatlStation", 1)
    return {
        "action": action,
        "step": code("stateStep"),
        "slot": code("currentLoadSlot") or None,
        "label": _AD5X_ACTIONS.get(action, "") if model == "ad5x" else "",
        "held": not name and type(present) is int and present == 1,
    }


def temperature(value, label):
    maximum = {"Bed": 200, "Chamber": 150}.get(label, 500)
    return value if type(value) in (int, float) and 0 <= value <= maximum else None


def report(d):
    def text(key, limit=120):
        return str(d.get(key) or "")[:limit]

    def num(value):
        try:
            if type(value) not in (int, float):
                return None
            n = float(value)
            return n if math.isfinite(n) and n >= 0 else None
        except (ValueError, TypeError, OverflowError):
            return None

    state = text("status", 40)
    progress = num(d.get("printProgress"))
    progress = round(progress * 100) if progress is not None and progress <= 1 else None
    if state.lower() in ("completed", "finished", "complete"):
        progress = 100
    station = (
        d.get("matlStationInfo") if isinstance(d.get("matlStationInfo"), dict) else {}
    )
    slots = []
    infos = station.get("slotInfos")
    # Duplicate IDs conflict: omit all observations for that ID instead of
    # picking a winner. Do not turn a malformed station list into a fallback.
    if isinstance(infos, list):
        by_id = {}
        for item in infos:
            if not isinstance(item, dict):
                continue
            sid = item.get("slotId")
            if type(sid) is not int or not 1 <= sid <= 16:
                continue
            if sid in by_id:
                by_id[sid] = None
            else:
                by_id[sid] = item
        current = station.get("currentSlot")
        current = current if type(current) is int and 1 <= current <= 16 else None
        for sid, item in sorted(by_id.items()):
            if item is None:
                continue
            present = item.get("hasFilament")
            if present is not None and type(present) is not bool:
                continue
            empty = present is False
            material = item.get("materialName")
            if (
                empty
                or not isinstance(material, str)
                or len(material) > 32
                or not material.isprintable()
            ):
                material = ""
            color = item.get("materialColor")
            if (
                empty
                or not isinstance(color, str)
                or not re.fullmatch(r"#[0-9a-fA-F]{6}", color)
            ):
                color = ""
            slots.append(
                {
                    "id": sid,
                    "material": material,
                    "color": color,
                    "active": not empty and sid == current,
                    "present": present,
                }
            )
    else:
        # Legacy fields have no documented tool-to-slot mapping. Only use a
        # single unambiguous value for a single-nozzle (or unspecified) device.
        count = d.get("nozzleCnt")
        if count is None or (type(count) is int and count == 1):
            right, left = d.get("rightFilamentType"), d.get("leftFilamentType")
            candidates = [v for v in (right, left) if isinstance(v, str) and v]
            if (
                candidates
                and all(v == candidates[0] for v in candidates)
                and ";" not in candidates[0]
            ):
                slots = [
                    {
                        "id": 1,
                        "material": candidates[0][:32],
                        "color": "",
                        "active": False,
                    }
                ]
    # Only fields independently named in public API references are exposed.
    temps = []
    currents, targets = d.get("nozzleTemps"), d.get("nozzleTargetTemps")
    currents = currents if isinstance(currents, list) else []
    targets = targets if isinstance(targets, list) else []
    count = max(len(currents), len(targets))
    single = type(d.get("nozzleCnt")) is int and d["nozzleCnt"] == 1
    if single:
        # Ignore unused array positions on single-tool firmware.
        count = 1
    for i in range(min(4, count)):
        c = temperature(currents[i], "Nozzle") if i < len(currents) else None
        t = temperature(targets[i], "Nozzle") if i < len(targets) else None
        if single:
            if c is None:
                c = temperature(d.get("rightTemp"), "Nozzle")
            if t is None:
                t = temperature(d.get("rightTargetTemp"), "Nozzle")
        if c is not None or t is not None:
            temps.append({"label": "Nozzle" if single else f"Tool {i}", "current": c, "target": t})
    fields = [
        ("Bed", "platTemp", "platTargetTemp"),
        ("Chamber", "chamberTemp", "chamberTargetTemp"),
    ]
    if not count and d.get("nozzleCnt") is None:
        fields += [
            ("Nozzle", "rightTemp", "rightTargetTemp"),
            ("Left nozzle", "leftTemp", "leftTargetTemp"),
        ]
    for label, current, target in fields:
        c, t = temperature(d.get(current), label), temperature(d.get(target), label)
        if c is not None or t is not None:
            temps.append({"label": label, "current": c, "target": t})

    def switch(key):
        value = d.get(key)
        return value == "open" if value in ("open", "close") else None

    light = switch("lightStatus")
    station_name = _station_name(d, slots)
    try:
        run = _job_id(d)
        run_key = None if run is None else hmac.digest(_RUN_KEY, json.dumps(run).encode(), "sha256").hex()
    except ValueError:
        run_key = ""  # Malformed ID: keep telemetry but disable snapshots.
    return {
        "run": run_key,
        "model": text("model"),
        "light": light,
        "can_light": light is not None
        and text("model").strip().lower() in SUPPORTED_MODELS,
        "door_open": switch("doorStatus"),
        "speed": num(d.get("currentPrintSpeed")),
        "firmware": text("firmwareVersion"),
        "status": state,
        "file": text("printFileName", 255).replace("\\", "/").split("/")[-1],
        "progress": progress,
        "layer": num(d.get("printLayer")),
        "layers": num(d.get("targetPrintLayer")),
        "remaining": num(d.get("estimatedTime")),
        "elapsed": num(d.get("printDuration")),
        "nozzle_model": text("nozzleModel", 80),
        "disk_remaining": num(d.get("remainingDiskSpace")),
        "error": text("errorCode", 64),
        "slots": slots,
        "station": station_name,
        "station_stage": _station_stage(d, station_name),
        "temperatures": temps,
        "nozzles": num(d.get("nozzleCnt")),
    }


MAX_PRINTERS = 24
MAX_CONFIG_BYTES = 64 * 1024


def validate(data):
    if (
        not isinstance(data, dict)
        or ("revision" in data and (not isinstance(data["revision"], str)
                                    or not re.fullmatch(r"[0-9a-f]{32}", data["revision"])))
        or not isinstance(data.get("printers"), list)
        or len(data["printers"]) > MAX_PRINTERS
        or not isinstance(data.get("active"), str)
    ):
        raise ValueError("Invalid saved settings")
    ids, hosts, names = set(), set(), set()
    for p in data["printers"]:
        if (
            not isinstance(p, dict)
            or not isinstance(p.get("id"), str)
            or not re.fullmatch(r"[0-9a-f]{32}", p["id"])
        ):
            raise ValueError("Invalid printer")
        kind = p.get("kind", "flashforge")
        if kind not in ("flashforge", "moonraker"):
            raise ValueError("Invalid connection type")
        if kind == "moonraker" and (
            type(p.get("port")) is not int
            or not 1 <= p["port"] <= 65535
            or p.get("commands", False) is not False
        ):
            raise ValueError("Invalid Moonraker connection")
        fields = (
            (("name", 80),)
            if kind == "moonraker"
            else (("name", 80), ("serial", 128), ("code", 128))
        )
        for key, limit in fields:
            if (
                not isinstance(p.get(key), str)
                or not p[key].strip()
                or len(p[key]) > limit
            ):
                raise ValueError("Invalid printer")
        if (
            not isinstance(p.get("host"), str)
            or address(p["host"]) != p["host"]
            or type(p.get("commands", False)) is not bool
        ):
            raise ValueError("Invalid printer")
        if p["id"] in ids or p["host"] in hosts or p["name"].casefold() in names:
            raise ValueError("Duplicate printer")
        ids.add(p["id"])
        hosts.add(p["host"])
        names.add(p["name"].casefold())
    if data["active"] not in ids and (ids or data["active"] != ""):
        raise ValueError("Invalid active printer")
    return data


def load(folder):
    if not folder or not Path(folder).is_dir():
        raise OSError("Storage unavailable")
    try:
        with (Path(folder) / "printers.json").open("rb") as f:
            raw = f.read(MAX_CONFIG_BYTES + 1)
        if len(raw) > MAX_CONFIG_BYTES:
            raise ValueError("Settings too large")
        return validate(json.loads(raw))
    except FileNotFoundError:
        return {"printers": [], "active": ""}


class Conflict(Exception):
    def __init__(self, current):
        self.current = current
        super().__init__("Settings changed")


class StorageError(Exception):
    pass


@contextmanager
def file_lock(folder, name, deadline):
    try:
        if not folder:
            raise OSError("Storage unavailable")
        handle = (Path(folder) / name).open("a+b")
    except OSError as exc:
        raise StorageError from exc
    with handle:
        try:
            while True:
                remaining(deadline)
                try:
                    if os.name == "nt":
                        import msvcrt
                        handle.seek(0)
                        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                    else:
                        import fcntl
                        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except (BlockingIOError, PermissionError):
                    time.sleep(min(0.025, remaining(deadline)))
        except OSError as exc:
            raise StorageError from exc
        yield


@contextmanager
def locked(folder, expected, deadline):
    # Lock a stable sibling: replacing printers.json changes its inode.
    with file_lock(folder, "printers.lock", deadline):
        try:
            current = load(folder)
        except (OSError, ValueError, RecursionError) as exc:
            raise StorageError from exc
        if expected is not None and current != expected:
            raise Conflict(current)
        yield current


def save(folder, data, expected=None, *, deadline=None):
    validate(data)
    if deadline is None:
        deadline = time.monotonic() + OPERATION_SECONDS
    with locked(folder, expected, deadline) as current:
        if data.get("revision") != current.get("revision"):
            raise Conflict(current)
        updated = {**data, "revision": uuid.uuid4().hex}
        _replace(folder, updated)
        data["revision"] = updated["revision"]


def _replace(folder, data):
    if not folder or not Path(folder).is_dir():
        raise OSError("Storage unavailable")
    body = json.dumps(data, ensure_ascii=False).encode()
    if len(body) > MAX_CONFIG_BYTES:
        raise ValueError("Settings too large")
    path = Path(folder)
    fd, temp = tempfile.mkstemp(prefix=".printers-", dir=path)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(body)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, path / "printers.json")
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def redact(value, secrets):
    if isinstance(value, str):
        for secret in secrets:
            if secret:
                value = value.replace(secret, "[redacted]")
        return value
    if isinstance(value, list):
        return [redact(v, secrets) for v in value]
    if isinstance(value, dict):
        return {k: redact(v, secrets) for k, v in value.items()}
    return value
