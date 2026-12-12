"""Tablet identity and stable host lock, independent of xigua."""

import json
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "device.json"
LOCK = ROOT / "private/device-session.lock"
EXCLUDED_SERIALS = frozenset({"ea5d37f8", "XIGUADBG001"})


def load_identity():
    identity = json.loads(CONFIG.read_text())
    if identity.get("device_key") != "unixnupad":
        raise RuntimeError("device.json must identify unixnupad")
    return identity


def validate_serial(serial, identity):
    excluded = EXCLUDED_SERIALS | set(identity.get("excluded_serials", []))
    if not isinstance(serial, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+", serial):
        raise RuntimeError("a local USB device serial is required")
    if serial in excluded:
        raise RuntimeError("refusing xigua's device identity in the tablet service")
    return serial


def bound_serial(transport):
    identity = load_identity()
    serial = identity.get(f"{transport}_serial")
    if not serial:
        raise RuntimeError(f"tablet {transport} serial has not been identified")
    return validate_serial(serial, identity)


def local_serial(transport="adb", executable="adb"):
    """The bound serial, or the single authorized ADB device when unbound."""
    identity = load_identity()
    serial = (identity.get(f"{transport}_serial") or "").strip()
    if serial:
        return validate_serial(serial, identity)
    import subprocess
    result = subprocess.run([executable, "devices"], check=True, capture_output=True, text=True)
    found = [row.split()[0] for row in result.stdout.splitlines()[1:] if row.strip()]
    if len(found) != 1:
        raise RuntimeError(f"connect exactly one ADB device, or bind {transport}_serial in device.json")
    return validate_serial(found[0], identity)


def accepted_models(identity=None):
    """Every model string this project will operate on (SAM/CN SKU names)."""
    identity = identity or load_identity()
    models = [identity.get("label", "")] + list(identity.get("accepted_models", []))
    return tuple(model for model in dict.fromkeys(models) if model)
