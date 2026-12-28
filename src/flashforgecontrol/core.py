"""Private Flashforge LAN transport and settings."""

import ipaddress
import json
import math
import os
import re
import tempfile
import time
import urllib.error
import urllib.request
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


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request(printer, path, payload=None, opener=None):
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
    opener = opener or urllib.request.build_opener(
        urllib.request.ProxyHandler({}), NoRedirect()
    )
    try:
        with opener.open(req, timeout=5) as response:
            raw = response.read(MAX_RESPONSE + 1)
        if len(raw) > MAX_RESPONSE:
            raise ValueError("Response too large")
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise TypeError("Invalid response")
        if type(data.get("code")) not in (int, str) or data["code"] not in (0, "0"):
            raise AuthenticationError("Printer rejected credentials")
        return data
    except urllib.error.HTTPError as exc:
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


def detail(printer, opener=None):
    data = request(printer, "detail", opener=opener)
    if not isinstance(data.get("detail"), dict):
        raise TypeError("Invalid response")
    return data["detail"]


def control(printer, action, opener=None):
    if action not in ("pause", "continue", "cancel"):
        raise ValueError("Invalid action")
    request(
        printer,
        "control",
        {"cmd": "jobCtl_cmd", "args": {"jobID": "", "action": action}},
        opener,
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
    supported = {
        "adventurer 5m",
        "adventurer 5m pro",
        "ad5x",
        "creator 5",
        "creator 5 pro",
    }
    if pid is not None and (type(pid) is not int or pid < 0):
        raise ValueError("Invalid printer model")
    if model not in supported and pid not in (35, 36, 38, 40, 41):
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
    return (state, file, model, pid, duration, progress)


def same_job(before, after):
    return before[:4] == after[:4] and after[4] >= before[4] and after[5] >= before[5]


def camera(printer, opener=None, clock=time.monotonic):
    """Read one bounded JPEG from the documented same-host MJPEG stream, without credentials."""
    host = address(printer["host"])
    req = urllib.request.Request(
        "http://" + host + ":8080/?action=stream",
        headers={"Accept": "multipart/x-mixed-replace, image/jpeg"},
    )
    opener = opener or urllib.request.build_opener(
        urllib.request.ProxyHandler({}), NoRedirect()
    )
    deadline = clock() + 5
    try:
        with opener.open(req, timeout=2) as response:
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
    if isinstance(infos, list):
        for item in infos[:16]:
            if not isinstance(item, dict):
                continue
            sid = num(item.get("slotId"))
            if sid is None or sid != int(sid) or not 1 <= sid <= 16:
                continue
            color = str(item.get("materialColor") or "")
            if not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
                color = ""
            slots.append(
                {
                    "id": int(sid),
                    "material": str(item.get("materialName") or "")[:32]
                    if item.get("hasFilament") is not False
                    else "",
                    "color": color,
                    "active": sid == station.get("currentSlot"),
                }
            )
    if not slots:
        material = text("rightFilamentType", 32) or text("leftFilamentType", 32)
        if material:
            slots = [
                {
                    "id": 1,
                    "material": material.split(";")[0],
                    "color": "",
                    "active": False,
                }
            ]
    # Only fields independently named in public API references are exposed.
    temps = []
    currents, targets = d.get("nozzleTemps"), d.get("nozzleTargetTemps")
    if isinstance(currents, list):
        for i, value in enumerate(currents[:4]):
            c = num(value)
            target = (
                num(targets[i])
                if isinstance(targets, list) and i < len(targets)
                else None
            )
            if c is not None or target is not None:
                temps.append({"label": f"Tool {i}", "current": c, "target": target})
    fields = [
        ("Bed", "platTemp", "platTargetTemp"),
        ("Chamber", "chamberTemp", "chamberTargetTemp"),
    ]
    if not temps:
        fields += [
            ("Nozzle", "rightTemp", "rightTargetTemp"),
            ("Left nozzle", "leftTemp", "leftTargetTemp"),
        ]
    for label, current, target in fields:
        c, t = num(d.get(current)), num(d.get(target))
        if c is not None or t is not None:
            temps.append({"label": label, "current": c, "target": t})
    return {
        "model": text("model"),
        "firmware": text("firmwareVersion"),
        "status": state,
        "file": text("printFileName", 255).replace("\\", "/").split("/")[-1],
        "progress": progress,
        "layer": num(d.get("printLayer")),
        "layers": num(d.get("targetPrintLayer")),
        "remaining": num(d.get("estimatedTime")),
        "error": text("errorCode", 64),
        "slots": slots,
        "temperatures": temps,
        "nozzles": num(d.get("nozzleCnt")),
    }


MAX_PRINTERS = 24
MAX_CONFIG_BYTES = 64 * 1024


def validate(data):
    if (
        not isinstance(data, dict)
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
        for key, limit in (("name", 80), ("serial", 128), ("code", 128)):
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


def save(folder, data):
    validate(data)
    if not folder or not Path(folder).is_dir():
        raise OSError("Storage unavailable")
    path = Path(folder)
    fd, temp = tempfile.mkstemp(prefix=".printers-", dir=path)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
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
