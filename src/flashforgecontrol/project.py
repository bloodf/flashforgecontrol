"""Read configured project filament slots on the Orca UI thread."""

import re

_MAX_SLOTS = 256
_MAX_TEXT = 65536
_COLOR = re.compile(r"#[0-9a-fA-F]{6}\Z")
_FIELD = re.compile(r'(?:\s*"((?:[^"\\]|\\.)*)"\s*|([^;"]*));')
_ESCAPES = {'"': '"', "\\": "\\", "n": "\n", "r": "\r"}


def _list(value):
    if value is None:
        return []
    if not isinstance(value, str) or len(value) > _MAX_TEXT:
        raise ValueError("Invalid project setting")
    if not value:
        return []
    text = value + ";"
    result = []
    pos = 0
    while pos < len(text):
        match = _FIELD.match(text, pos)
        if not match:
            raise ValueError("Invalid project setting")
        quoted, plain = match.groups()
        if quoted is None:
            field = plain.strip()
        else:

            def unescape(m):
                c = m.group(1)
                if c not in _ESCAPES:
                    raise ValueError("Invalid project setting")
                return _ESCAPES[c]

            field = re.sub(r"\\(.)", unescape, quoted)
        if len(field) > 256 or any(ord(c) < 32 or ord(c) == 127 for c in field):
            raise ValueError("Invalid project setting")
        result.append(field)
        if len(result) > _MAX_SLOTS:
            raise ValueError("Invalid project setting")
        pos = match.end()
    return result


def read(host):
    """Read configured filament slots. Call only on the Orca UI thread."""
    try:
        bundle = host.preset_bundle()
        materials = _list(bundle.full_config_value("filament_type"))
        colors = _list(bundle.full_config_value("filament_colour"))
    except ValueError:
        return {"status": "invalid", "slots": []}
    except (AttributeError, TypeError, OSError, RuntimeError):
        return {"status": "unavailable", "slots": []}
    if not materials and not colors:
        return {"status": "unavailable", "slots": []}
    slots = []
    for i in range(max(len(materials), len(colors))):
        material = materials[i] if i < len(materials) else ""
        color = colors[i] if i < len(colors) else ""
        slots.append(
            {
                "slot": i + 1,
                "material": material,
                "color": color.upper() if _COLOR.fullmatch(color) else "",
            }
        )
    return {"status": "ok", "slots": slots}
