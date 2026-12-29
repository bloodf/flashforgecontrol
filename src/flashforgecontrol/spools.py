"""Read-only Spooler stock beside Flashforge station slots.

Spooler (https://github.com/bloodf/spooler) publishes its Spoolman stock in memory as the "spool_source" capability of
the plugin mesh that OrcaSlicer plugins share in one Python process. This module reads that capability through
mesh.peer("spooler").cap("spool_source", 1). The page and agent share one local publication of saved printer
names. No addresses, credentials, mailbox requests or legacy presence files are published.

A spool belongs to a physical station slot only when its Spoolman location is exactly "<printer name> A<n>" (spaces
and letter case normalized, n = 1 to 16, the printer's own slot number). Anything uncertain leaves the slot without a
spool: see associate() and docs/spooler.md.

Modified 2026-12-28 by bloodf for Flashforge Control. Adapted from:
- Kobra Control, src/kobracontrol/peers.py and spooler_bridge.py at commit 3dfc5e9
  (https://github.com/bloodf/kobracontrol), GPL-3.0-only, Heitor Ramon Ribeiro (bloodf) and contributors:
  reading Spooler's stock and the printer labels of Spooler's profiles.json (profile_lookup, _label_lookup).
- U1 Control, src/u1control/peers.py at commit 1321e12 (https://github.com/bloodf/u1control), GPL-3.0-only,
  Heitor Ramon Ribeiro (bloodf) and contributors: the checks of the "spool_source" capability (parse_source,
  _stock_answer) and the 120 s stale rule.
- Spooler, plugin/spooler/peers.py at v0.48.4 (https://github.com/bloodf/spooler), GPL-3.0-only, Copyright (C) 2026
  Dan J Moore, Copyright (C) 2026 Heitor Ramon Ribeiro and Spooler contributors: the capability and profiles.json
  formats, read here unchanged.
- Spooler, plugin/spooler/filament_profiles.py at v0.48.5 (https://github.com/bloodf/spooler), GPL-3.0-only,
  Copyright (C) 2026 Dan J Moore, Copyright (C) 2026 Heitor Ramon Ribeiro and Spooler contributors:
  spooler_filament_id, adapted to verify a spool's filament when several spools share it.
- Creality Control, crealitycontrol/spools.py at commit 5204c00 (https://github.com/bloodf/crealitycontrol),
  GPL-3.0-only, Heitor Ramon Ribeiro (bloodf): read_profiles accepting profiles.json only when written during the
  running Spooler session (its "updated" against the "started" of Spooler's mesh entry), added 2026-12-28.
- Orca UI Foundation v6.1.1, python/slim/filmatch.py (https://github.com/bloodf/orca-ui-foundation), MIT,
  Copyright (c) 2026 bloodf: norm_colour, to_lab, ciede2000, delta_e and material_key, below.
Changes: a stricter, read-only association (exact "<name> A<n>" location, one spool per slot, material and colour
checks against the printer's report, stale and changed stock refused), and only unambiguous printer labels.
"""

import hashlib
import json
import math
import os
import re
import stat
import threading
import time
import urllib.parse
from collections import Counter

from . import core
from . import mesh as _mesh

MESH_ID = "flashforgecontrol"
SPOOLER = "spooler"
CAPABILITY = "spool_source"
FIRST_SOURCE = (0, 39, 17)   # the first Spooler release publishing "spool_source"
STALE = 120.0          # seconds: older stock is not used
FUTURE_SLACK = 5.0     # seconds: a stock time further ahead is not trusted
ROWS_MAX = 2000        # Spooler's own limit (STOCK_ROWS)
TEXT_MAX = 120
PEER_PRINTERS_MAX = 64
PROFILES_FILE = "profiles.json"
PROFILES_MAX = 2 * 1024 * 1024
FAMILIES = {"flashforge": "flashforge-lan", "moonraker": "flashforge-moonraker"}
LOCAL_PORT = 8898
_LOCATION = re.compile(r"(.+) a([1-9]|1[0-6])")
_FILAMENT_ID = re.compile(r"[A-Za-z0-9_.-]{1,64}")


def family(printer):
    return FAMILIES[printer.get("kind", "flashforge")]


def port(printer):
    return printer["port"] if printer.get("kind") == "moonraker" else LOCAL_PORT


def name_key(text):
    """A printer or location name compared without case or repeated spaces; "" for anything else."""
    return " ".join(text.split()).casefold() if isinstance(text, str) else ""


def _num(value):
    return value if type(value) in (int, float) and math.isfinite(value) else None


# --- Copied from Orca UI Foundation v6.1.1 python/slim/filmatch.py (lines 17-89 and 140-141) ---------------------
# MIT License
#
# Copyright (c) 2026 bloodf
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

DELTA_E_UNKNOWN = 1000.0
DELTA_E_NEAR = 15.0


def norm_colour(value):
    m = re.fullmatch(r"#?([0-9a-fA-F]{6})([0-9a-fA-F]{2})?", str(value or "").strip())
    return "#" + m.group(1).upper() if m else None


def to_lab(value):
    hex_ = norm_colour(value)
    if not hex_:
        return None

    def linear(c):
        c /= 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (linear(int(hex_[i:i + 2], 16)) for i in (1, 3, 5))
    x = (0.4124564 * r + 0.3575761 * g + 0.1804375 * b) / 0.95047
    y = 0.2126729 * r + 0.7151522 * g + 0.0721750 * b
    z = (0.0193339 * r + 0.1191920 * g + 0.9503041 * b) / 1.08883

    def f(t):
        return t ** (1 / 3) if t > 216 / 24389 else (24389 / 27 * t + 16) / 116
    fx, fy, fz = f(x), f(y), f(z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def ciede2000(lab1, lab2):
    L1, a1, b1 = lab1
    L2, a2, b2 = lab2
    if not all(map(math.isfinite, (L1, a1, b1, L2, a2, b2))):
        return DELTA_E_UNKNOWN
    c_bar = (math.hypot(a1, b1) + math.hypot(a2, b2)) / 2
    g = 0.5 * (1 - math.sqrt(c_bar ** 7 / (c_bar ** 7 + 25 ** 7)))
    a1p, a2p = a1 * (1 + g), a2 * (1 + g)
    c1p, c2p = math.hypot(a1p, b1), math.hypot(a2p, b2)
    h1p = math.degrees(math.atan2(b1, a1p)) % 360 if c1p else 0.0
    h2p = math.degrees(math.atan2(b2, a2p)) % 360 if c2p else 0.0
    dl, dc = L2 - L1, c2p - c1p
    dh = 0.0
    if c1p * c2p:
        dh = h2p - h1p
        if dh > 180:
            dh -= 360
        elif dh < -180:
            dh += 360
    dH = 2 * math.sqrt(c1p * c2p) * math.sin(math.radians(dh) / 2)
    l_bar, cp_bar = (L1 + L2) / 2, (c1p + c2p) / 2
    if not c1p * c2p:
        h_bar = h1p + h2p
    elif abs(h1p - h2p) <= 180:
        h_bar = (h1p + h2p) / 2
    else:
        h_bar = (h1p + h2p + 360) / 2 if h1p + h2p < 360 else (h1p + h2p - 360) / 2
    t = (1 - 0.17 * math.cos(math.radians(h_bar - 30)) + 0.24 * math.cos(math.radians(2 * h_bar))
         + 0.32 * math.cos(math.radians(3 * h_bar + 6)) - 0.20 * math.cos(math.radians(4 * h_bar - 63)))
    sl = 1 + 0.015 * (l_bar - 50) ** 2 / math.sqrt(20 + (l_bar - 50) ** 2)
    sc = 1 + 0.045 * cp_bar
    sh = 1 + 0.015 * cp_bar * t
    rt = -2 * math.sqrt(cp_bar ** 7 / (cp_bar ** 7 + 25 ** 7)) * math.sin(math.radians(60 * math.exp(-((h_bar - 275) / 25) ** 2)))
    return math.sqrt((dl / sl) ** 2 + (dc / sc) ** 2 + (dH / sh) ** 2 + rt * (dc / sc) * (dH / sh))


def delta_e(a, b):
    la, lb = to_lab(a), to_lab(b)
    if la is None or lb is None:
        return DELTA_E_UNKNOWN
    return ciede2000(la, lb)


def material_key(material):
    return re.sub(r"[^A-Z0-9+]", "", str(material or "").upper())

# --- End of the code copied from Orca UI Foundation ----------------------------------------------------------------


class Reader:
    """Read stock independently. Share one name announcement while the page or agent is loaded."""

    _lock = threading.Lock()
    _publisher = None
    _revision = None
    _users = 0

    def __init__(self, version):
        self._mesh = _mesh.Mesh(MESH_ID, "Flashforge Control", version)
        self._joined = self._closed = False

    def publish(self, folder, observed=None):
        with self._lock:
            if self._closed:
                return
            try:
                if self._joined and observed is not None and observed == Reader._revision:
                    return
                # An agent observation may predate another reader's publication.
                current = core.load(folder)
                printers = [{"name": p["name"]} for p in current["printers"]]
                if Reader._publisher is None:
                    self._mesh.join(printers=printers)
                    try:
                        self._mesh.start()
                    except RuntimeError:
                        self._mesh.leave()
                        raise
                    Reader._publisher = self._mesh
                else:
                    Reader._publisher.update(printers=printers)
                Reader._revision = current.get("revision")
                if not self._joined:
                    Reader._users += 1
                    self._joined = True
            except Exception:  # noqa: BLE001 - optional mesh must not break settings or telemetry
                return

    def close(self):
        with self._lock:
            self._closed = True
            if not self._joined:
                return
            self._joined = False
            Reader._users -= 1
            if not Reader._users:
                handle, Reader._publisher = Reader._publisher, None
                if handle is not None:
                    handle.leave()

    def snapshot(self):
        """{"state": "running", "cap", "session", "started", "others"} while Spooler runs here with the capability;
        else {"state": "absent" | "stale" | "update" | "error"}. "started": when this Spooler session began (None
        when its mesh entry doesn't say). "others": normalized names of the printers other companions publish."""
        try:
            peer = self._mesh.peer(SPOOLER, legacy=False)
            if peer is None:
                return {"state": "absent"}
            if not peer.running:
                return {"state": "stale" if peer.state == "stale" else "update"}
            cap = peer.cap(CAPABILITY, 1)
            if cap is None:
                # Spooler 0.39.17+ publishes the capability with its first Spoolman read; older ones never do.
                version = tuple(int(n) for n in re.findall(r"\d+", str(peer.version))[:3])
                known = peer.cap_state(CAPABILITY, 1) != "newer" and version >= FIRST_SOURCE
                return {"state": "waiting" if known else "update"}
            others = set()
            for companion in self._mesh.peers():
                for item in companion.printers[:PEER_PRINTERS_MAX]:
                    if isinstance(item, dict):
                        others.update(name_key(item.get(k)) for k in ("name", "link_name"))
            others.discard("")
            entry = self._mesh.entry(SPOOLER) or {}
            started = _num(entry.get("started")) if entry.get("session") == peer.session else None
            return {"state": "running", "cap": cap, "session": peer.session, "started": started, "others": others}
        except Exception:  # noqa: BLE001 - another plugin's data must never break this one
            return {"state": "error"}


def _origin_ok(value):
    """A Spoolman address as Spooler publishes it: http(s), a host, no user name or password."""
    if not isinstance(value, str) or not value or len(value) > 2048:
        return False
    try:
        parts = urllib.parse.urlsplit(value)
        parts.port  # noqa: B018 - raises for an invalid port
    except ValueError:
        return False
    return parts.scheme in ("http", "https") and bool(parts.hostname) and "@" not in parts.netloc


def stock(snap, now):
    """(state, key, rows with an id, ids listed twice) from a snapshot; state "ok" when the rows can be used."""
    if snap.get("state") != "running":
        return snap.get("state") or "error", "", [], set()
    cap, session = snap["cap"], snap.get("session")
    gen = cap.get("gen")
    if type(gen) is not int or not isinstance(session, str) or not session:
        return "invalid", "", [], set()
    if cap.get("source") != "spoolman":
        return "not_spoolman", "", [], set()
    if not _origin_ok(cap.get("origin")):
        return "invalid_origin", "", [], set()
    if cap.get("error"):
        return "error", "", [], set()
    ts = _num(cap.get("ts"))
    if not ts:
        return "waiting", "", [], set()
    if now - ts > STALE or ts - now > FUTURE_SLACK:
        return "stale", "", [], set()
    rows = cap.get("rows")
    if not isinstance(rows, list) or len(rows) > ROWS_MAX:
        return "invalid", "", [], set()
    valid, seen, twice = [], set(), set()
    for row in rows:
        sid = row.get("id") if isinstance(row, dict) else None
        if type(sid) is not int or sid <= 0:
            continue
        if sid in seen:
            twice.add(sid)
        seen.add(sid)
        valid.append(row)
    return "ok", f"{session}:{gen}", valid, twice


def _spool(row):
    """The fields shown for a spool, or None when one is missing or unusable."""
    name, material, colours = row.get("name"), row.get("material"), row.get("colours")
    remaining, fid = _num(row.get("remaining")), row.get("filament_id")
    colour = norm_colour(row.get("colour")) if isinstance(row.get("colour"), str) else None
    if (not isinstance(name, str) or not name.strip() or not isinstance(material, str) or not material.strip()
            or not colour or remaining is None or remaining < 0
            or (colours is not None and (not isinstance(colours, list) or len(colours) > 1))
            or (fid is not None and (type(fid) is not int or fid <= 0))):
        return None
    return {"id": row["id"], "name": " ".join(name.split())[:TEXT_MAX], "material": material.strip()[:32],
            "colour": colour, "remaining": round(remaining, 1), "filament_id": fid}


def _check(claim, slot, stable, twice):
    """{"spool": ...} for the one spool located at a slot, else {"reason": why not}."""
    if len(claim) != 1 or claim[0]["id"] in twice:
        return {"reason": "duplicate"}
    if not stable:
        return {"reason": "station"}
    if slot is None:
        return {"reason": "no_slot"}
    if slot.get("present") is not True:
        return {"reason": "empty"}
    spool = _spool(claim[0])
    if spool is None or not material_key(slot.get("material")) or not norm_colour(slot.get("color")):
        return {"reason": "incomplete"}
    if material_key(slot["material"]) != material_key(spool["material"]):
        return {"reason": "material"}
    if delta_e(slot["color"], spool["colour"]) > DELTA_E_NEAR:
        return {"reason": "colour"}
    return {"spool": spool}


def associate(card, names, view, snap, now):
    """{"state", "key", "slots": {slot id: {"spool"} | {"reason"}}} for the printer named `card`.

    names: normalized names of every other destination (this plugin's other printers; the companions' printers come
    with the snapshot). A spool is shown only from fresh Spoolman stock, at a location naming exactly this printer
    and one reported slot, when the station is stable, the slot is loaded and its material and colour agree."""
    state, key, rows, twice = stock(snap, now)
    out = {"state": state, "key": key, "slots": {}}
    if state != "ok":
        return out
    name = name_key(card)
    taken = set(names) | set(snap.get("others") or ())
    if not name or name in taken:
        return {**out, "state": "name_conflict", "key": ""}
    slots = {s["id"]: s for s in view.get("slots") or () if isinstance(s, dict) and type(s.get("id")) is int}
    # A Moonraker view (it always has "station_count") reports no station operation to wait for: without valid slot
    # data a claim gets "no_slot", never "station" (readings held).
    stable = bool(view.get("station")) or "station_count" in view
    claims, ambiguous = {}, set()
    for row in rows:
        location = name_key(row.get("location"))
        match = _LOCATION.fullmatch(location)
        if match and match.group(1) == name:
            sid = int(match.group(2))
            claims.setdefault(sid, []).append(row)
            if location in taken:   # also another destination's own name, e.g. a printer called "<name> A2"
                ambiguous.add(sid)
    out["slots"] = {sid: {"reason": "ambiguous"} if sid in ambiguous else _check(claim, slots.get(sid), stable, twice)
                    for sid, claim in sorted(claims.items())}
    return out


def read(reader, card, names, view, clock=time.time):
    """associate() on the stock Spooler publishes now; "changed" when it moved during the read. Never raises."""
    if reader is None:
        return {"state": "absent", "key": "", "slots": {}}
    try:
        first = reader.snapshot()
        result = associate(card, names, view, first, clock())
        if result["state"] == "ok":
            second = reader.snapshot()
            mark = lambda s: (s.get("session"), (s.get("cap") or {}).get("gen"), (s.get("cap") or {}).get("ts"))
            if second.get("state") != "running" or mark(first) != mark(second):
                return {"state": "changed", "key": "", "slots": {}}
            result["started"] = first.get("started")
        return result
    except Exception:  # noqa: BLE001 - never let odd stock data break the printer view
        return {"state": "error", "key": "", "slots": {}}


def panel(result, printer):
    """What the dashboard shows: the state, the destination and per slot the spool number, name and grams left."""
    slots = []
    for sid, item in sorted(result["slots"].items()):
        if "spool" in item:
            spool = item["spool"]
            slots.append({"slot": sid, "spool": {"id": spool["id"], "name": spool["name"], "remaining": spool["remaining"]}})
        else:
            slots.append({"slot": sid, "reason": item["reason"]})
    return {"state": result["state"], "plugin": MESH_ID, "family": family(printer), "port": port(printer),
            "slots": slots}


# --- Spooler's profiles.json, for the Device tab's tray_info_idx -----------------------------------------------------

def _stamp(info):
    return info.st_dev, info.st_ino, info.st_mode, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def profile_snapshot(storage, started):
    """Spooler's <OrcaSlicer data folder>/spooler/profiles.json version 1 when written during the running Spooler
    session, plus the identity of the file read. Nothing else there is read.

    started: the session start from Spooler's mesh entry (time.time()). Spooler writes "updated" as
    int(time.time()), so the comparison is in whole seconds: a file written in the second the session started
    counts. An older file is a previous session's and may name presets that no longer exist; Spooler writes the file
    again once this session builds its presets. Without either time, the caller keeps its generic profiles."""
    root = _mesh.data_root(str(storage)) if storage else ""
    started = _num(started)
    if not root or started is None:
        return None, None
    path = os.path.join(root, SPOOLER, PROFILES_FILE)
    try:
        info = os.lstat(path)
        if not stat.S_ISREG(info.st_mode) or info.st_size > PROFILES_MAX:
            return None, None
        stamp = _stamp(info)
        with open(path, encoding="utf-8") as f:
            data = json.loads(f.read(PROFILES_MAX + 1))
        if _stamp(os.lstat(path)) != stamp:
            return None, None
    except (OSError, ValueError, RecursionError):
        return None, None
    if (not isinstance(data, dict) or type(data.get("version")) is not int or data["version"] != 1
            or not isinstance(data.get("filaments"), dict) or not isinstance(data.get("ids"), dict)):
        return None, None
    updated = _num(data.get("updated"))
    if updated is None or updated < int(started):
        return None, None
    return data, (path, stamp)


def read_profiles(storage, started):
    return profile_snapshot(storage, started)[0]


def current_presets(reader, card, names, view, pending):
    """Recheck each queued slot in memory. Only stat the map here, never open or parse it on the UI thread."""
    candidates, previous, (path, stamp) = pending
    try:
        snap = reader.snapshot()
        current = associate(card, names, view, snap, time.time())
        if (current["key"] != previous["key"] or snap.get("started") != previous["started"]
                or _stamp(os.lstat(path)) != stamp):
            return {}
        valid = {}
        for sid, candidate in candidates.items():
            before = previous["slots"][sid]["spool"]
            now = current["slots"].get(sid, {}).get("spool")
            if now and (now["id"], now["filament_id"]) == (before["id"], before["filament_id"]):
                valid[sid] = candidate
        return valid
    except Exception:  # noqa: BLE001 - losing the optional map or stock must not interrupt printer status
        return {}


def first_nozzle(value):
    """The first diameter of a preset's nozzle_diameter ("0.4,0.4" or "0.4;0.4"), "" for none."""
    return re.split(r"[,;]", str(value or ""))[0].strip()


def target(model, nozzle):
    """Spooler's printer label for this printer preset: "<model> <nozzle>" (normalized), or None."""
    nozzle = first_nozzle(nozzle)
    model = name_key(model)
    return name_key(model + " " + nozzle) if model and nozzle else None


def _preset(entry, label):
    """The one preset an entry of profiles.json names for `label`; None when none does, "" when several do."""
    if not isinstance(entry, dict):
        return None
    found = {v for k, v in entry.items() if isinstance(v, str) and v and name_key(k) == label}
    return found.pop() if len(found) == 1 else ("" if found else None)


def _spool_id_matches(fid, spool, root):
    """Spooler v0.48.5 derives a standalone preset ID from the exact filament, system printer and spool."""
    if not root:
        return False
    key = f"{spool['filament_id']}|{root}|{spool['id']}"
    return fid == "SPL" + hashlib.sha256(key.encode("utf-8")).hexdigest()[:10].upper()


def tray_presets(result, profiles, label, root=None):
    """{slot id: (label, preset name, filament_id)} for the current stock and exact model/nozzle label."""
    if result.get("state") != "ok" or not profiles or not label:
        return {}
    spools = profiles.get("spools", {})
    if not isinstance(spools, dict):
        return {}
    by_spool = {key: _preset(entry, label) for key, entry in spools.items()}
    by_filament = {key: _preset(entry, label) for key, entry in profiles["filaments"].items()}
    spool_names = Counter(by_spool.values())
    filament_names = Counter(by_filament.values())
    out = {}
    for sid, item in result["slots"].items():
        spool = item.get("spool")
        if not spool or spool["filament_id"] is None:
            continue
        filament = by_filament.get(str(spool["filament_id"]))
        if not filament or filament_names[filament] != 1:
            continue
        preset = by_spool.get(str(spool["id"]))
        if preset is None:
            if spool_names[filament]:  # a different spool's preset is not a shared filament preset
                continue
            preset = filament
        elif not preset or spool_names[preset] != 1:
            continue
        fid = profiles["ids"].get(preset)
        if not isinstance(fid, str) or not _FILAMENT_ID.fullmatch(fid):
            continue
        # Stock can arrive before profiles.json. Only the lowest spool appears in both tables.
        if preset != filament and (filament_names[preset] or not _spool_id_matches(fid, spool, root)):
            continue
        out[sid] = (label, preset, fid)
    return out


def tray_ids(result, profiles, label, root=None):
    """Profile IDs from Spooler's map alone, without a host collection."""
    return {sid: fid for sid, (_, _, fid) in tray_presets(result, profiles, label, root).items()}
