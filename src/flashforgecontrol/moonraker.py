"""Read-only Moonraker status for explicitly configured local printers."""

import json
import math
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from . import core


class AccessDenied(core.AuthenticationError):
    """The Moonraker endpoint does not allow unauthenticated reads."""


def _get(printer, path, opener, deadline):
    host = core.address(printer["host"])
    port = printer["port"]
    req = urllib.request.Request(
        f"http://{host}:{port}{path}",
        headers={"Accept": "application/json"},
        method="GET",
    )
    try:
        with core.response_for(req, opener, deadline) as response:
            raw = response.read(core.MAX_RESPONSE + 1)
        if len(raw) > core.MAX_RESPONSE:
            raise ValueError("Response too large")
        result = json.loads(raw)["result"]
        if not isinstance(result, dict):
            raise TypeError("Invalid response")
        return result
    except urllib.error.HTTPError as exc:
        exc.close()
        if exc.code in (401, 403):
            raise AccessDenied("Moonraker denied access") from None
        raise ConnectionError("Moonraker request failed") from None
    except urllib.error.URLError as exc:
        if isinstance(getattr(exc, "reason", None), PermissionError):
            raise PermissionError("Access denied") from None
        raise ConnectionError("Moonraker unavailable") from None
    except (
        KeyError,
        TypeError,
        json.JSONDecodeError,
        UnicodeDecodeError,
        RecursionError,
    ):
        raise ValueError("Invalid Moonraker response") from None


def read(printer, opener=None, *, deadline=None):
    if deadline is None:
        deadline = time.monotonic() + core.OPERATION_SECONDS
    names = _get(printer, "/printer/objects/list", opener, deadline).get("objects")
    if (
        not isinstance(names, list)
        or len(names) > 4096
        or not all(isinstance(n, str) and len(n) <= 128 for n in names)
    ):
        raise ValueError("Invalid object list")
    names = set(names)
    wanted = {
        "print_stats",
        "virtual_sdcard",
        "webhooks",
        "heater_bed",
        "extruder",
        "toolhead",
        "zmod_color",
    }
    objects = sorted(
        n
        for n in names
        if n in wanted
        or re.fullmatch(r"extruder[1-3]", n)
        or re.fullmatch(r"AFC_(?:stepper|lane) lane(?:[1-9]|1[0-6])", n)
    )
    if "print_stats" not in objects:
        raise ValueError("Missing print status")
    path = "/printer/objects/query?" + "&".join(
        "toolhead=extruder" if n == "toolhead" else urllib.parse.quote(n, safe="")
        for n in objects
    )
    status = _get(printer, path, opener, deadline).get("status")
    if not isinstance(status, dict) or not isinstance(status.get("print_stats"), dict):
        raise TypeError("Invalid status")
    # A lane advertised but absent from the query is not evidence of a loaded spool.
    for name in objects:
        if name.startswith(("AFC_", "extruder", "toolhead")):
            status.setdefault(name, None)
    return report(status)


def _slot(status, color, sid, item):
    lanes = [
        status[key]
        for key in (f"AFC_stepper lane{sid}", f"AFC_lane lane{sid}")
        if key in status
    ]
    lane = lanes[0] if lanes and isinstance(lanes[0], dict) else {}
    present = item.get("hasFilament")
    if type(present) is not bool:
        present = None
    material = lane.get("material") or item.get("Material")
    material = (
        material.strip()
        if isinstance(material, str) and len(material) <= 32 and material.isprintable()
        else ""
    )
    if material == "?":
        material = ""
    if present and (
        not material
        or any(
            not isinstance(s, dict)
            or s.get("prep") is not True
            or s.get("load") is not True
            for s in lanes
        )
    ):
        present = None
    value = lane.get("color") or item.get("HEX")
    hex_color = value.removeprefix("#") if isinstance(value, str) else ""
    hex_color = (
        "#" + hex_color.upper() if re.fullmatch(r"[0-9a-fA-F]{6}", hex_color) else ""
    )
    active = color.get("active_tool_id")
    return {
        "id": sid,
        "material": material if present else "",
        "color": hex_color if present else "",
        "present": present,
        "active": present is True and type(active) is int and active == sid - 1,
    }


def report(status):
    def number(v, maximum=1e9):
        return (
            v
            if type(v) in (int, float) and 0 <= v <= maximum and math.isfinite(v)
            else None
        )

    stats = status["print_stats"]
    webhooks = status.get("webhooks")
    if isinstance(webhooks, dict) and webhooks.get("state") not in (None, "ready"):
        raise ValueError("Klipper is not ready")
    state = stats.get("state")
    if (
        not isinstance(state, str)
        or not state.strip()
        or len(state) > 40
        or not state.isprintable()
    ):
        raise ValueError("Missing status")
    filename = stats.get("filename")
    filename = (
        filename.replace("\\", "/").split("/")[-1][:255]
        if isinstance(filename, str) and filename.isprintable()
        else ""
    )
    info = stats.get("info") if isinstance(stats.get("info"), dict) else {}
    sd = (
        status.get("virtual_sdcard")
        if isinstance(status.get("virtual_sdcard"), dict)
        else {}
    )
    progress = number(sd.get("progress"), 1)
    temps = []
    head = status.get("toolhead")
    active = head.get("extruder") if isinstance(head, dict) else None
    single = "toolhead" not in status and not any(
        f"extruder{i}" in status for i in range(1, 4)
    )
    for name, label in [
        ("extruder", "Nozzle" if single else "Tool 0"),
        *[(f"extruder{i}", f"Tool {i}") for i in range(1, 4)],
        ("heater_bed", "Bed"),
    ]:
        obj = status.get(name)
        if isinstance(obj, dict):
            current, target = (
                core.temperature(obj.get("temperature"), label),
                core.temperature(obj.get("target"), label),
            )
            if current is not None or target is not None:
                temps.append({"label": label, "current": current, "target": target})
                if name.startswith("extruder") and name == active:
                    temps[-1]["active"] = True
    slots = []
    color = status.get("zmod_color")
    if isinstance(color, dict):
        count, items = color.get("color_limit"), color.get("slots")
        if (
            type(count) is int
            and 1 <= count <= 16
            and isinstance(items, list)
            and len(items) <= count
        ):
            by_id = {}
            for item in items:
                if (
                    not isinstance(item, dict)
                    or type(item.get("ID")) is not int
                    or not 1 <= item["ID"] <= count
                    or item["ID"] in by_id
                ):
                    by_id = None
                    break
                by_id[item["ID"]] = item
            if by_id is not None:
                for sid in range(1, count + 1):
                    slots.append(_slot(status, color, sid, by_id.get(sid, {})))
    return {
        "model": "",
        "firmware": "",
        "status": state,
        "file": filename,
        "progress": round(progress * 100) if progress is not None else None,
        "layer": number(info.get("current_layer")),
        "layers": number(info.get("total_layer")),
        "remaining": None,
        "elapsed": number(stats.get("print_duration")),
        "nozzle_model": "",
        "disk_remaining": None,
        "error": "",
        "slots": slots,
        "temperatures": temps,
        "nozzles": None,
        "station_count": len(slots),
    }
