"""Flashforge Control OrcaSlicer plugin."""

import base64
import json
import pkgutil
import secrets
import socket
import threading
import time
import uuid
from pathlib import Path

import orca

from . import core, moonraker, project, spools
from .agent import FlashforgeAgent

VERSION = "0.1.1"


def stored_origins():
    # Registration runs without plugin.storage(); resolve only Orca's extracted wheel layout.
    parts = Path(__file__).parts
    try:
        root = parts[: parts.index("__whl_extracted__")]
        top = len(root) - 1 - root[::-1].index("orca_plugins")
        rel = root[top + 1 :]
        if len(rel) == 1:
            rel = (Path(rel[0]).stem,)
        elif len(rel) != 3 or rel[0] != "_subscribed":
            return []
        folder = Path(*root[: top + 1], "plugin_data", *rel)
        return sorted({"http://" + p["host"] for p in core.load(folder)["printers"]})
    except (ValueError, OSError, TypeError, json.JSONDecodeError, RecursionError):
        return []


def ask_access(host, port):
    # Numeric resolution triggers Orca's audited permission prompt on the GUI thread.
    socket.getaddrinfo(
        host, port, socket.AF_INET, socket.SOCK_STREAM, 0, socket.AI_NUMERICHOST
    )


class FlashforgePage(orca.pages.PagesPluginCapabilityBase):
    def get_name(self):
        return "Flashforge Control"

    def get_icon(self):
        return str(Path(__file__).with_name("icon.png"))

    def get_default_config(self):
        return {}

    def get_ui(self):
        page = pkgutil.get_data(__package__, "index.html").decode("utf-8")
        try:
            language = (orca.host.app_info() or {}).get("language", "")
        except (AttributeError, OSError, RuntimeError, ValueError, TypeError):
            language = ""
        locale = (
            "pt-BR"
            if isinstance(language, str) and language.lower().startswith("pt")
            else "en"
        )
        return page.replace('lang="en"', 'lang="' + locale + '"', 1)

    def on_load(self):
        self.busy = threading.Lock()
        self.closed = threading.Event()
        self.revoked = threading.Event()
        self.confirmations = {}
        self.folder = None
        self.config = None
        self.stock = spools.Reader(VERSION)
        try:
            self.folder = orca.host.plugin.storage()
            self.config = core.load(self.folder)
            self.stock.publish(self.folder)
        except (AttributeError, OSError, RuntimeError, ValueError, TypeError):
            self.config = None

    def on_unload(self):
        self.closed.set()
        self.revoked.set()
        self.confirmations.clear()
        if self.stock:
            self.stock.close()
        self.stock = None

    def _publish_names(self):
        stock = self.stock
        if stock:
            stock.publish(self.folder)

    def public(self):
        return {
            "printers": [
                {
                    "id": p["id"],
                    "name": p["name"],
                    "commands": p.get("commands") is True,
                    **({"kind": "moonraker", "port": p["port"]} if p.get("kind") == "moonraker" else {}),
                }
                for p in self.config["printers"]
            ],
            "active": self.config["active"],
            "revision": self.config.get("revision"),
        }

    def selected(self, message):
        pid = message.get("printer")
        if not isinstance(pid, str) or pid != self.config["active"]:
            raise ValueError("Select active printer")
        return next(p.copy() for p in self.config["printers"] if p["id"] == pid)

    def reply(self, rid, **values):
        if not self.closed.is_set():
            self.post_message({"type": "reply", "id": rid, **values})

    def on_message(self, message):
        if (
            not isinstance(message, dict)
            or type(message.get("id")) is not int
            or not 0 < message["id"] < 2**53
        ):
            return
        rid, kind = message["id"], message.get("type")
        if self.closed.is_set():
            return
        if self.config is None and kind != "hello":
            self.reply(rid, error="storage")
            return
        if kind in ("select", "save", "remove", "commands", "dismiss"):
            self.revoked.set()
            self.confirmations.clear()
        if kind == "dismiss":
            self.reply(rid, result={})
            return
        if not self.busy.acquire(blocking=False):
            self.reply(rid, error="busy")
            return
        cancel = threading.Event()
        self.revoked = cancel
        if kind == "project":
            try:
                self.selected(message)
                result = project.read(getattr(orca, "host", None))
            except (ValueError, StopIteration):
                self.reply(rid, error="settings")
            else:
                self.reply(rid, result=result)
            finally:
                self.busy.release()
            return
        try:
            deadline = time.monotonic() + core.OPERATION_SECONDS
            if kind == "hello" and not self.folder:
                self.folder = orca.host.plugin.storage()
            if "retry" in message and type(message["retry"]) is not bool:
                raise ValueError("Invalid retry")
            if kind == "save":
                printer = self._saved_printer(message)
                ask_access(printer["host"], printer.get("port", 8898))
                message = {**message, "record": printer}
            elif kind in ("refresh", "files", "camera", "prepare_command"):
                printer = self.selected(message)
                if printer.get("kind") == "moonraker" and kind != "refresh":
                    raise ValueError("Read-only Moonraker connection")
                if message.get("retry") is True:
                    ask_access(printer["host"], 8080 if kind == "camera" else printer.get("port", 8898))
            worker = threading.Thread(
                target=self._run, args=(rid, message.copy(), cancel, deadline), daemon=True
            )
            worker.start()
        except PermissionError:
            self.busy.release()
            self.reply(rid, error="storage" if kind == "hello" else "permission")
        except (ValueError, TypeError, AttributeError, StopIteration):
            self.busy.release()
            self.reply(rid, error="storage" if kind == "hello" else "settings")
        except (OSError, RuntimeError):
            self.busy.release()
            self.reply(rid, error="storage" if kind == "hello" else "permission")

    def _run(self, rid, message, cancel, deadline):
        kind = message.get("type")
        try:
            result = self._handle(message, cancel, deadline)
            values = {"result": result}
        except core.Conflict as exc:
            self.confirmations.clear()
            self.config = exc.current
            self._publish_names()
            values = {"error": "conflict", "result": self.public()}
        except core.StorageError:
            self.confirmations.clear()
            values = {"error": "storage"}
        except moonraker.AccessDenied:
            values = {"error": "moonDenied"}
        except core.AuthenticationError:
            values = {"error": "auth"}
        except core.PrinterResponseError as exc:
            values = {
                "error": {
                    -2: "lanMode",
                    -1: "unsupported",
                    2: "printerBusy",
                    3: "fileMissing",
                }.get(exc.code, "connection")
            }
        except PermissionError:
            values = {
                "error": "storage"
                if kind in ("save", "select", "remove", "commands")
                else "permission"
            }
        except OSError:
            values = {
                "error": "storage"
                if kind in ("save", "select", "remove", "commands")
                else ("cameraError" if kind == "camera" else "connection")
            }
        except (ValueError, TypeError, KeyError, StopIteration):
            values = {
                "error": "commandError"
                if kind in ("prepare_command", "confirm_command")
                else (
                    "cameraError"
                    if kind == "camera"
                    else ("connection" if kind in ("refresh", "files") else "settings")
                )
            }
        except Exception:  # noqa: BLE001 - keep unexpected host failures out of the page.
            values = {"error": "connection"}
        finally:
            self.busy.release()
        if kind == "confirm_command" and values.get("error") == "connection":
            values = {"error": "commandError"}
        if not cancel.is_set():
            self.reply(rid, **values)

    def _saved_printer(self, message):
        kind = message.get("kind", "flashforge")
        if kind not in ("flashforge", "moonraker"):
            raise ValueError("Invalid connection type")
        if kind == "moonraker":
            old = self.selected(message) if "printer" in message else {}
            if old and old.get("kind", "flashforge") != kind:
                raise ValueError("Connection type cannot be changed")
            name, host, port = message.get("name"), message.get("host"), message.get("port")
            if not isinstance(name, str) or not isinstance(host, str) or type(port) is not int or not 1 <= port <= 65535:
                raise ValueError("Invalid Moonraker connection")
            return {"id": old.get("id") or uuid.uuid4().hex, "name": name.strip(),
                    "host": core.address(host.strip() or old.get("host", "")), "kind": kind, "port": port, "commands": False}
        fields = ("name", "host", "serial", "code")
        if not all(isinstance(message.get(k), str) for k in fields):
            raise ValueError("Invalid printer")
        old = self.selected(message) if "printer" in message else {}
        if old and old.get("kind", "flashforge") != kind:
            raise ValueError("Connection type cannot be changed")
        name, host, serial, code = (message[k].strip() for k in fields)
        host = core.address(host or old.get("host", ""))
        if old and host == old["host"]:
            serial = serial or old["serial"]
            if serial == old["serial"]:
                code = code or old["code"]
        if not serial or not code:
            raise ValueError("Re-enter credentials for the new printer")
        return {
            "id": old.get("id") or uuid.uuid4().hex,
            "name": name,
            "host": host,
            "serial": serial,
            "code": code,
            "commands": bool(
                old.get("commands")
                and (host, serial, code) == (old["host"], old["serial"], old["code"])
            ),
        }

    def _with_spools(self, printer, view):
        # Read-only: Spooler's stock on the plugin mesh, shown beside the station slots it names exactly.
        names = [spools.name_key(p["name"]) for p in self.config["printers"] if p["id"] != printer["id"]]
        result = spools.read(getattr(self, "stock", None), printer["name"], names, view)
        return {**view, "spools": spools.panel(result, printer)}

    def _handle(self, message, cancel, deadline):
        kind = message.get("type")
        if kind == "hello" or ("revision" in message and message["revision"] != self.config.get("revision")):
            self.confirmations.clear()
            try:
                current = core.load(self.folder)
            except (ValueError, OSError, TypeError, RecursionError) as exc:
                self.config = None
                raise core.StorageError from exc
            if kind != "hello":
                raise core.Conflict(current)
            self.config = current
            self._publish_names()
            return self.public()
        if kind in ("refresh", "files", "camera", "prepare_command", "confirm_command"):
            with core.locked(self.folder, self.config, deadline):
                printer = self.selected(message)
            if printer.get("kind") == "moonraker":
                if kind != "refresh":
                    raise ValueError("Read-only Moonraker connection")
                return core.redact(self._with_spools(printer, moonraker.read(printer, deadline=deadline)), (printer["host"],))
            if kind in ("refresh", "files"):
                result = (
                    core.files(printer, deadline=deadline)
                    if kind == "files"
                    else self._with_spools(printer, core.report(core.detail(printer, deadline=deadline)))
                )
                return core.redact(
                    result, (printer["serial"], printer["code"], printer["host"])
                )
            if kind == "camera":
                return {"jpeg": base64.b64encode(core.camera(printer, deadline=deadline)).decode("ascii")}
            if printer.get("commands") is not True:
                raise ValueError("Commands disabled")
            if kind == "prepare_command":
                self.confirmations.clear()
                started = time.monotonic()
                action = message.get("action")
                light = action in core.LIGHT_ACTIONS
                detail = core.detail(printer, deadline=deadline)
                if light:
                    identity = core.light_identity(detail, action)
                    preview = {"light": identity[0] == "open"}
                else:
                    identity = core.job_identity(detail, action)
                    preview = {
                        "state": identity[0],
                        "file": identity[1],
                        "duration": identity[4],
                        "progress": identity[5],
                    }
                if cancel.is_set() or self.closed.is_set():
                    raise ValueError("Revoked")
                token = secrets.token_urlsafe(24)
                self.confirmations[token] = {
                    "printer": printer,
                    "action": action,
                    "identity": identity,
                    "started": started,
                    "expires": time.monotonic() + 30,
                    "cancel": cancel,
                }
                result = core.redact(
                    {
                        "name": printer["name"],
                        "action": action,
                        **preview,
                        "expires": 30,
                    },
                    (printer["serial"], printer["code"], printer["host"]),
                )
                result["token"] = token
                return result
            token = message.get("token")
            receipt = (
                self.confirmations.pop(token, None) if isinstance(token, str) else None
            )
            if (
                not receipt
                or receipt["cancel"].is_set()
                or receipt["printer"] != printer
                or receipt["expires"] <= time.monotonic()
            ):
                raise ValueError("Confirmation expired")
            action = receipt["action"]
            deadline = min(deadline, receipt["expires"])
            # Serialize final reads and sends, leaving settings revocable during network I/O.
            with core.file_lock(self.folder, f"dispatch-{printer['id']}.lock", deadline):
                detail = core.detail(printer, deadline=deadline)
                if action in core.LIGHT_ACTIONS:
                    unchanged = core.light_identity(detail, action) == receipt["identity"]
                else:
                    unchanged = core.same_job(
                        receipt["identity"], core.job_identity(detail, action),
                        time.monotonic() - receipt["started"],
                    )
                with core.locked(self.folder, self.config, deadline):
                    if (
                        cancel.is_set()
                        or receipt["cancel"].is_set()
                        or self.closed.is_set()
                        or self.selected(message) != printer
                        or receipt["expires"] <= time.monotonic()
                        or not unchanged
                    ):
                        raise ValueError("Printer state changed")
                    core.control(printer, action, deadline=deadline)
            return {"sent": True}
        config = json.loads(json.dumps(self.config))
        if kind == "save":
            printer = message["record"]
            if "printer" in message:
                self.selected(message)
                index = next(
                    i
                    for i, item in enumerate(config["printers"])
                    if item["id"] == printer["id"]
                )
                config["printers"][index] = printer
            else:
                config["printers"].append(printer)
            config["active"] = printer["id"]
        elif kind in ("select", "remove", "commands"):
            pid = message.get("printer")
            printer = next((p for p in config["printers"] if p["id"] == pid), None)
            if not printer:
                raise ValueError("Select printer")
            if kind == "select":
                config["active"] = pid
            elif kind == "remove":
                config["printers"].remove(printer)
                if config["active"] == pid:
                    config["active"] = (
                        config["printers"][0]["id"] if config["printers"] else ""
                    )
            else:
                if pid != config["active"] or type(message.get("enabled")) is not bool:
                    raise ValueError("Invalid command settings")
                if printer.get("kind") == "moonraker":
                    raise ValueError("Read-only Moonraker connection")
                printer["commands"] = message["enabled"]
        else:
            raise ValueError("Unknown request")
        core.save(self.folder, config, self.config, deadline=deadline)
        self.config = config
        self._publish_names()
        return self.public()


@orca.plugin
class FlashforgeControl(orca.base):
    def register_capabilities(self):
        orca.request_permissions(threading=True, network=stored_origins())
        orca.register_capability(FlashforgePage)
        if FlashforgeAgent is not None:
            orca.register_capability(FlashforgeAgent)
