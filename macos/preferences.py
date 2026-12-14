"""Manage a small set of macOS preferences, preserving native plist types."""

import json
import os
from pathlib import Path
import plistlib
import subprocess
import tempfile
from datetime import datetime

HERE = Path(__file__).resolve().parent
DOCK = "com.apple.dock"
TERMINAL = "com.apple.Terminal"
SHORTCUTS = "com.apple.symbolichotkeys"


def exchange(action, request):
    output = subprocess.check_output(
        ["/usr/bin/swift", HERE / "Preferences.swift", action],
        input=plistlib.dumps(request, fmt=plistlib.FMT_BINARY),
    )
    return plistlib.loads(output)


def template():
    data = json.loads((HERE / "preferences.json").read_text())
    data[DOCK]["persistent-apps"] = []
    profile = plistlib.loads((HERE / "Basic.terminal").read_bytes())
    name = profile["name"]
    data[TERMINAL] = {
        "Window Settings": {name: profile},
        "Default Window Settings": name,
        "Startup Window Settings": name,
    }
    return data


def read(spec):
    return exchange(
        "read", {domain: {"keys": list(keys)} for domain, keys in spec.items()}
    )


def dock_tiles(current):
    existing = {
        tile.get("tile-data", {}).get("bundle-identifier"): tile for tile in current
    }
    result = []
    for app in json.loads((HERE / "dock.json").read_text()):
        path = Path(app["path"])
        if not path.is_dir():
            print(f"Dock: skipping missing {path.name}")
            continue
        # Reuse local bookmarks when possible. Never transfer source-Mac bookmarks.
        tile = existing.get(app["id"])
        if not tile:
            tile = {
                "tile-type": "file-tile",
                "tile-data": {
                    "file-data": {
                        "_CFURLString": path.as_uri() + "/",
                        "_CFURLStringType": 15,
                    },
                    "file-label": app["name"],
                    "file-type": 41,
                    "bundle-identifier": app["id"],
                },
            }
        result.append(tile)
    if not result:
        raise ValueError("No Dock apps found, refusing to clear the Dock")
    return result


def patch(current, desired):
    # A missing value must be removed on rollback, not set to an empty string.
    forward, reverse = {}, {}
    for domain, fields in desired.items():
        changed = {k: v for k, v in fields.items() if current[domain].get(k) != v}
        if changed:
            forward[domain] = {"set": changed, "remove": []}
            reverse[domain] = {
                "set": {k: current[domain][k] for k in changed if k in current[domain]},
                "remove": [k for k in changed if k not in current[domain]],
            }
    return forward, reverse


def apply(changes, undo):
    folder = Path.home() / ".local/state/dotfiles/preferences"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="wb",
        dir=folder,
        prefix=datetime.now().strftime("%Y%m%d-%H%M%S-"),
        suffix=".plist",
        delete=False,
    ) as file:
        plistlib.dump(undo, file, fmt=plistlib.FMT_BINARY)
        file.flush()
        os.fsync(file.fileno())
    print(f"Preference backup: {file.name}", flush=True)
    exchange("write", changes)
    actual = read({d: list(v["set"]) + v["remove"] for d, v in changes.items()})
    for domain, update in changes.items():
        if actual[domain] != update["set"]:
            raise ValueError(f"Could not verify {domain}, see backup above")
    print("Log out and back in for all changes to take effect.")


def restore(path, dry_run):
    saved = plistlib.loads(path.read_bytes())
    allowed = template()
    for domain, update in saved.items():
        fields = set(update["set"]) | set(update["remove"])
        if not fields or not fields <= allowed.get(domain, {}).keys():
            raise ValueError(f"Unrecognized backup fields for {domain}")
        print("Restore", domain, ", ".join(sorted(fields)))
    if dry_run:
        return
    current = read({d: list(v["set"]) + v["remove"] for d, v in saved.items()})
    undo = {}
    for domain, update in saved.items():
        keys = set(update["set"]) | set(update["remove"])
        undo[domain] = {
            "set": {k: current[domain][k] for k in keys if k in current[domain]},
            "remove": sorted(keys - current[domain].keys()),
        }
    apply(saved, undo)


def configure(check=False, dry_run=False):
    desired = template()
    current = read(desired)
    for domain, field in [
        (TERMINAL, "Window Settings"),
        (SHORTCUTS, "AppleSymbolicHotKeys"),
    ]:
        desired[domain][field] = {
            **current[domain].get(field, {}),
            **desired[domain][field],
        }
    desired[DOCK]["persistent-apps"] = dock_tiles(
        current[DOCK].get("persistent-apps", [])
    )
    changes, undo = patch(current, desired)
    for domain, update in changes.items():
        print("Preferences differ:", domain, ", ".join(update["set"]))
    if changes and not (check or dry_run):
        apply(changes, undo)
    return bool(changes)
