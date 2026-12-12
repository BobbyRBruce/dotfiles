"""Refresh the package inventory without installing anything or dropping curated entries."""

import argparse
import difflib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from install import ROOT, BUNDLES

# Never copy executable Ruby, options or local paths out of a machine-generated dump.
PACKAGE = re.compile(r'^(brew|cask|vscode|tap) "([a-zA-Z0-9_.@+/\-]+)"')
STORE = re.compile(r'^mas "([^"\\#\r\n]+)", id: (\d+)$')
DESTINATIONS = {
    "brew": "dev",
    "cask": "apps",
    "mas": "app_store",
    "vscode": "vscode",
    "tap": "base",
}
# Historical receipts with no corresponding application on this Mac.
EXCLUDED = {"github", "launchcontrol", "tigervnc", "handbrake"}


def entry(line):
    match = PACKAGE.match(line)
    if match:
        kind, name = match.groups()
        return (kind, name.lower()), f'{kind} "{name}"'
    match = STORE.fullmatch(line)
    if match:
        return ("mas", match[2]), line
    return None


def inventory():
    env = dict(os.environ, HOMEBREW_NO_AUTO_UPDATE="1", HOMEBREW_NO_ANALYTICS="1")
    dump = subprocess.check_output(
        ["brew", "bundle", "dump", "--file=-"], text=True, env=env
    )
    lines = dump.splitlines()
    prefix = Path(
        subprocess.check_output(["brew", "--prefix"], text=True, env=env).strip()
    )
    python = (prefix / "opt/python").resolve().parent.name
    extensions = Path.home() / ".vscode/extensions/extensions.json"
    if not any(line.startswith("vscode ") for line in lines) and extensions.is_file():
        for item in json.loads(extensions.read_bytes()):
            name = item["identifier"]["id"].lower()
            if re.fullmatch(r"[a-z0-9-]+\.[a-z0-9._-]+", name):
                lines.append(f'vscode "{name}"')
    for line in lines:
        parsed = entry(line)
        if not parsed:
            continue
        key, clean = parsed
        if key[0] == "cask" and key[1] in EXCLUDED:
            continue
        if key == ("brew", python):
            yield ("brew", "python"), 'brew "python"'
        else:
            yield key, clean


def update(files, items):
    known = set()
    for text in files.values():
        for line in text.splitlines():
            # Keep historical App Store IDs commented out.
            parsed = entry(line.removeprefix("# "))
            if parsed:
                known.add(parsed[0])
    additions = {group: [] for group in files}
    for key, line in items:
        if key not in known:
            additions[DESTINATIONS[key[0]]].append(line)
            known.add(key)
    result = files.copy()
    for group, new in additions.items():
        taps = sorted(line for line in new if line.startswith("tap "))
        rest = sorted(set(new) - set(taps))
        if taps:
            result[group] = "\n".join(taps) + "\n" + result[group]
        if rest:
            result[group] += "\n".join(rest) + "\n"
    return result


def main():
    if sys.platform != "darwin":
        sys.exit("This setup requires macOS.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--write", action="store_true", help="apply additions after previewing the diff"
    )
    args = parser.parse_args()
    paths = {"base": "Brewfile", **BUNDLES}
    files = {group: (ROOT / name).read_text() for group, name in paths.items()}
    proposed = update(files, inventory())
    for group, filename in paths.items():
        if files[group] == proposed[group]:
            continue
        print(
            "".join(
                difflib.unified_diff(
                    files[group].splitlines(True),
                    proposed[group].splitlines(True),
                    filename,
                    filename,
                )
            )
        )
        if args.write:
            path = ROOT / filename
            if path.read_text() != files[group]:
                raise SystemExit(f"File changed while refreshing: {path}")
            path.write_text(proposed[group])
    if files == proposed:
        print("No additions found.")


if __name__ == "__main__":
    main()
