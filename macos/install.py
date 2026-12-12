"""Set up a Mac using the Python supplied with Command Line Tools."""

import argparse
import json
import os
from pathlib import Path
import platform
import shlex
import shutil
import subprocess
import sys

import preferences

ROOT = Path(__file__).resolve().parents[1]
HOME = Path.home()
LINKS = {
    ".bash_logout": "bash_logout",
    ".bash_profile": "bash_profile",
    ".bashrc": "bashrc",
    ".bin/docker-run": "docker-run",
    ".bin/gh-repo-sync": "gh-repo-sync",
    ".bin/git-upstream-sync": "git-upstream-sync",
    ".gitignore": "gitignore",
    ".vimrc": "vimrc",
    ".zprofile": "zprofile",
    ".zshenv": "zshenv",
    ".zshrc": "zshrc",
}
BUNDLES = {
    "dev": "macos/Brewfile.dev",
    "apps": "macos/Brewfile.apps",
    "media": "macos/Brewfile.media",
    "app_store": "macos/Brewfile.mas",
    "vscode": "macos/Brewfile.vscode",
}


def arguments():
    parser = argparse.ArgumentParser(prog="./install", description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--dry-run", action="store_true", help="preview without installing"
    )
    mode.add_argument(
        "--check", action="store_true", help="report drift and return 1 if incomplete"
    )
    parser.add_argument(
        "--restore", type=Path, metavar="BACKUP", help="restore preferences only"
    )
    parser.add_argument(
        "--files-only", action="store_true", help="offline configuration only"
    )
    parser.add_argument(
        "--dev", action="store_true", help="developer tools and libraries"
    )
    parser.add_argument(
        "--apps", action="store_true", help="desktop apps and system packages"
    )
    parser.add_argument(
        "--media", action="store_true", help="media and transcription tools"
    )
    parser.add_argument(
        "--app-store", action="store_true", help="App Store purchases and Xcode"
    )
    parser.add_argument(
        "--vscode", action="store_true", help="VS Code, extensions and settings"
    )
    parser.add_argument(
        "--python", action="store_true", help="document and transcription venv"
    )
    parser.add_argument(
        "--defaults", action="store_true", help="back up and set macOS preferences"
    )
    parser.add_argument(
        "--all", action="store_true", help="include every optional group"
    )
    args = parser.parse_args()
    groups = [*BUNDLES, "python", "defaults"]
    if args.all:
        for group in groups:
            setattr(args, group, True)
    if (args.files_only or args.restore) and any(getattr(args, g) for g in groups):
        parser.error(
            "--files-only and --restore cannot be combined with install groups"
        )
    if args.restore and (args.check or args.files_only):
        parser.error("--restore only accepts --dry-run")
    return args


def blocked_parent(dest):
    for part in dest.relative_to(HOME).parents:
        parent = HOME / part
        if parent != HOME and (
            parent.is_symlink() or (parent.exists() and not parent.is_dir())
        ):
            return parent
    return None


def files(prefix, args):
    seeds = {
        ".config/gh/config.yml": (ROOT / "gh/config.yml").read_text(),
        ".ssh/config": (ROOT / "ssh-config").read_text(),
        ".gitconfig": (ROOT / "gitconfig")
        .read_text()
        .replace("/opt/homebrew/bin/gh", f"{prefix}/bin/gh")
        + "\n[include]\n    path = ~/.gitconfig.local\n",
        ".docker/config.json": json.dumps(
            {"cliPluginsExtraDirs": [f"{prefix}/lib/docker/cli-plugins"]}, indent=2
        )
        + "\n",
    }
    if args.vscode:
        seeds["Library/Application Support/Code/User/settings.json"] = (
            ROOT / "macos/settings.json"
        ).read_text()
    # Never switch a preexisting keyring to keyboxd during installation.
    gnupg = HOME / ".gnupg"
    if args.check or not (gnupg.exists() or gnupg.is_symlink()):
        for name in ("common.conf", "dirmngr.conf", "gpg.conf", "gpg-agent.conf"):
            contents = (ROOT / "macos" / name).read_text()
            seeds[f".gnupg/{name}"] = contents.replace("@BREW_PREFIX@", str(prefix))

    differences = []
    for relative in [*LINKS, *seeds]:
        dest = HOME / relative
        source = ROOT / LINKS[relative] if relative in LINKS else None
        if source and not source.is_file():
            raise FileNotFoundError(source)
        parent = blocked_parent(dest)
        if parent:
            differences.append(f"Blocked by {parent}: {dest}")
        elif dest.is_symlink() or dest.exists():
            if source:
                if (
                    not dest.is_symlink()
                    or not dest.is_file()
                    or not dest.samefile(source)
                ):
                    differences.append(f"Different or broken link: {dest}")
            elif (
                dest.is_symlink()
                and relative in (".gitconfig", ".ssh/config")
                and dest.is_file()
                and dest.samefile(
                    ROOT
                    / {".gitconfig": "gitconfig", ".ssh/config": "ssh-config"}[relative]
                )
            ):
                print(
                    f"Legacy link into checkout: {dest}. Local edits also change tracked files."
                )
            elif dest.is_symlink() or not dest.is_file():
                differences.append(f"Expected a private file: {dest}")
            elif args.check:
                if relative == ".docker/config.json":
                    # Ignore sign-in and context data added by Docker Desktop.
                    dirs = json.loads(dest.read_bytes()).get("cliPluginsExtraDirs", [])
                    if f"{prefix}/lib/docker/cli-plugins" not in dirs:
                        differences.append(f"Buildx plugin path missing: {dest}")
                elif dest.read_bytes().strip() != seeds[relative].encode().strip():
                    differences.append(f"Local copy differs: {dest}")
        elif args.check:
            differences.append(f"Missing: {dest}")
        else:
            print(f"Link {dest} -> {source}" if source else f"Create {dest}")
            if not args.dry_run:
                dest.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                if source:
                    dest.symlink_to(source)
                else:
                    with dest.open("x") as stream:
                        stream.write(seeds[relative])
    for line in differences:
        print(line if args.check else "Preserving existing configuration. " + line)
    if differences and args.check:
        raise ValueError(f"{len(differences)} configuration differences")


def locate_brew():
    native = Path("/opt/homebrew" if platform.machine() == "arm64" else "/usr/local")
    candidates = [
        native / "bin/brew",
        Path("/opt/homebrew/bin/brew"),
        Path("/usr/local/bin/brew"),
    ]
    return Path(
        shutil.which("brew")
        or next((p for p in candidates if p.is_file()), candidates[0])
    )


def python_env(prefix, args, run):
    venv = HOME / ".venvs/dotfiles"
    if blocked_parent(venv) or venv.is_symlink():
        raise ValueError(f"Refusing linked environment: {venv}")
    python = venv / "bin/python"
    if args.check:
        if not python.is_file() or not (venv / "pyvenv.cfg").is_file():
            raise ValueError(f"Missing environment: {venv}")
        version = subprocess.check_output([python, "-B", "--version"], text=True)
        if not version.startswith("Python 3.14."):
            raise ValueError(f"Expected Python 3.14, found {version.strip()}")
        packages = json.loads(
            subprocess.check_output(
                [
                    python,
                    "-B",
                    "-m",
                    "pip",
                    "--disable-pip-version-check",
                    "list",
                    "--format=json",
                ]
            )
        )
        installed = {pkg["name"].lower().replace("_", "-") for pkg in packages}
        missing = []
        for line in (ROOT / "macos/requirements.txt").read_text().splitlines():
            name, _, marker = line.partition(";")
            if (
                not name
                or name.startswith("#")
                or (marker and platform.machine() != "arm64")
            ):
                continue
            if name.strip().lower() not in installed:
                missing.append(name.strip())
        if missing:
            raise ValueError("Missing Python packages: " + ", ".join(missing))
        run(python, "-B", "-m", "pip", "check")
    else:
        if not venv.exists():
            interpreter = prefix / "bin/python3.14"
            if not interpreter.is_file():
                run(prefix / "bin/brew", "install", "python@3.14")
            run(interpreter, "-m", "venv", venv)
        elif not (venv / "pyvenv.cfg").is_file() or not python.is_file():
            raise ValueError(f"Expected a virtual environment at {venv}")
        run(python, "-m", "pip", "install", "-r", "macos/requirements.txt")


def main():
    args = arguments()
    if platform.system() != "Darwin" or os.geteuid() == 0:
        sys.exit("Run this as your normal macOS user.")
    if args.restore:
        preferences.restore(args.restore.expanduser(), args.dry_run)
        return
    os.chdir(ROOT)
    if args.check:
        os.environ.update(
            HOMEBREW_NO_AUTO_UPDATE="1",
            HOMEBREW_NO_ANALYTICS="1",
            PIP_DISABLE_PIP_VERSION_CHECK="1",
        )
    failures = []

    def attempt(name, action, *params):
        try:
            action(*params)
        except (OSError, subprocess.CalledProcessError, ValueError) as error:
            print(f"{name}: {error}", file=sys.stderr)
            failures.append(name)

    def run(*command):
        print("+", shlex.join(map(str, command)), flush=True)
        if not args.dry_run:
            subprocess.run(command, check=True)

    brew = locate_brew()
    if not brew.is_file() and not (args.files_only or args.check):
        attempt("Homebrew bootstrap", run, "/bin/bash", "brew-install.sh")
    prefix = brew.parent.parent
    os.environ["PATH"] = f"{prefix}/bin:{prefix}/sbin:" + os.environ["PATH"]

    old_mask = os.umask(0o077)
    try:
        attempt("files", files, prefix, args)
    finally:
        os.umask(old_mask)

    if not args.files_only:
        omz = HOME / ".oh-my-zsh"
        if not (omz / "oh-my-zsh.sh").is_file():
            if args.check or omz.exists() or omz.is_symlink():
                print(f"Missing or incomplete Oh My Zsh: {omz}")
                failures.append("Oh My Zsh")
            else:
                attempt(
                    "Oh My Zsh",
                    run,
                    "git",
                    "clone",
                    "--depth=1",
                    "https://github.com/ohmyzsh/ohmyzsh.git",
                    omz,
                )
        if not brew.is_file() and not args.dry_run:
            print("Homebrew missing. Cannot process package groups.")
            failures.append("Homebrew")
        else:
            action = "check" if args.check else "install"
            for group, filename in {"base": "Brewfile", **BUNDLES}.items():
                if group == "base" or getattr(args, group):
                    attempt(
                        group,
                        run,
                        brew,
                        "bundle",
                        action,
                        "--no-upgrade",
                        "--verbose",
                        f"--file={filename}",
                    )
        if args.python:
            attempt("python", python_env, prefix, args, run)
        if args.apps:
            for app in json.loads((ROOT / "macos/manual-apps.json").read_text()):
                if not (Path("/Applications") / app).exists():
                    print(f"Manual application missing: {app}")
                    if args.check:
                        failures.append(app)
        if args.defaults:

            def settings():
                print(
                    "Preferences: Finder, Dock, Terminal, shortcuts and global settings"
                )
                if preferences.configure(args.check, args.dry_run) and args.check:
                    raise ValueError("Preference differences found")

            attempt("preferences", settings)

    if failures:
        sys.exit("Incomplete groups: " + ", ".join(failures))
    if args.check:
        print("Selected checks passed.")
    elif not args.dry_run:
        print("See README.md for authentication and signing.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
