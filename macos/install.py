"""Set up a Mac with just the Python included in the Command Line Tools."""

import argparse
import json
import os
from pathlib import Path
import platform
import shlex
import shutil
import subprocess
import sys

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
    ".zshenv": "zshenv",
    ".zshrc": "zshrc",
}


def arguments():
    parser = argparse.ArgumentParser(prog="./install", description=__doc__)
    parser.add_argument(
        "--dry-run", action="store_true", help="preview without writes or downloads"
    )
    parser.add_argument(
        "--files-only",
        action="store_true",
        help="offline, skip software and preferences",
    )
    parser.add_argument(
        "--app-store", action="store_true", help="include App Store purchases and Xcode"
    )
    parser.add_argument(
        "--vscode", action="store_true", help="include VS Code, extensions and settings"
    )
    parser.add_argument(
        "--python", action="store_true", help="include document and transcription venv"
    )
    parser.add_argument(
        "--defaults", action="store_true", help="write selected macOS preferences"
    )
    parser.add_argument(
        "--all", action="store_true", help="include every optional step above"
    )
    args = parser.parse_args()
    if args.all:
        args.app_store = args.vscode = args.python = args.defaults = True
    if args.files_only and (
        args.app_store or args.vscode or args.python or args.defaults
    ):
        parser.error("--files-only can only be combined with --dry-run")
    return args


def available(dest):
    # A previous Dotbot install may link whole directories back into Git.
    for parent in dest.relative_to(HOME).parents:
        directory = HOME / parent
        if directory == HOME:
            continue
        if directory.is_symlink() or (directory.exists() and not directory.is_dir()):
            print(f"Skip {dest} (check parent {directory})")
            return False
    if dest.is_symlink() or dest.exists():
        print(f"Keep {dest}")
        return False
    return True


def install_files(prefix, args):
    def seed(relative, contents):
        dest = HOME / relative
        if available(dest):
            print(f"Create {dest}")
            if not args.dry_run:
                dest.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                with dest.open("x") as stream:
                    stream.write(contents)

    for relative, filename in LINKS.items():
        source = ROOT / filename
        if not source.is_file():
            raise FileNotFoundError(source)
        dest = HOME / relative
        if available(dest):
            print(f"Link {dest} -> {source}")
            if not args.dry_run:
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.symlink_to(source)

    # Applications may rewrite these files. Keep local changes out of Git.
    seed(".config/gh/config.yml", (ROOT / "gh/config.yml").read_text())
    seed(".ssh/config", (ROOT / "ssh-config").read_text())
    git = (
        (ROOT / "gitconfig")
        .read_text()
        .replace("/opt/homebrew/bin/gh", f"{prefix}/bin/gh")
    )
    seed(".gitconfig", git + "\n[include]\n    path = ~/.gitconfig.local\n")
    docker = {"cliPluginsExtraDirs": [f"{prefix}/lib/docker/cli-plugins"]}
    seed(".docker/config.json", json.dumps(docker, indent=2) + "\n")

    # Do not switch an existing keyring to keyboxd or change its agent.
    gnupg = HOME / ".gnupg"
    if available(gnupg):
        for name in ("common.conf", "dirmngr.conf", "gpg.conf", "gpg-agent.conf"):
            config = (ROOT / "macos" / name).read_text()
            seed(f".gnupg/{name}", config.replace("@BREW_PREFIX@", str(prefix)))

    if args.vscode:
        seed(
            "Library/Application Support/Code/User/settings.json",
            (ROOT / "macos/settings.json").read_text(),
        )


def main():
    args = arguments()
    if platform.system() != "Darwin" or os.geteuid() == 0:
        sys.exit("Run this as your normal macOS user.")
    os.chdir(ROOT)

    def run(*command):
        print("+", shlex.join(map(str, command)), flush=True)
        if not args.dry_run:
            subprocess.run(command, check=True)

    default = Path("/opt/homebrew" if platform.machine() == "arm64" else "/usr/local")
    brew = shutil.which("brew")
    if not brew:
        candidates = [
            default / "bin/brew",
            Path("/opt/homebrew/bin/brew"),
            Path("/usr/local/bin/brew"),
        ]
        brew = next((f for f in candidates if f.is_file()), candidates[0])
    prefix = Path(brew).parent.parent
    if not args.files_only and not Path(brew).is_file():
        run("/bin/bash", "brew-install.sh")
    if not args.files_only and not args.dry_run:
        prefix = Path(subprocess.check_output([brew, "--prefix"], text=True).strip())
    os.environ["PATH"] = f"{prefix}/bin:{prefix}/sbin:" + os.environ["PATH"]

    # Restrict newly created configuration files without changing package modes.
    old_mask = os.umask(0o077)
    try:
        install_files(prefix, args)
    finally:
        os.umask(old_mask)
    if args.files_only:
        return

    omz = HOME / ".oh-my-zsh"
    if available(omz):
        run("git", "clone", "--depth=1", "https://github.com/ohmyzsh/ohmyzsh.git", omz)

    def bundle(file):
        run(brew, "bundle", "install", "--no-upgrade", f"--file={file}")

    bundle("Brewfile")
    if args.defaults:
        run("/bin/bash", "macos/preferences.sh")

    # Let each optional bundle run even if an app is no longer available.
    failed = []
    for enabled, filename in [
        (args.app_store, "macos/Brewfile.mas"),
        (args.vscode, "macos/Brewfile.vscode"),
    ]:
        if enabled:
            try:
                bundle(filename)
            except subprocess.CalledProcessError:
                failed.append(filename)
    if args.python:
        venv = HOME / ".venvs/dotfiles"
        if available(venv):
            run(prefix / "bin/python3.14", "-m", "venv", venv)
        elif (
            venv.parent.is_symlink()
            or venv.is_symlink()
            or not (venv / "pyvenv.cfg").is_file()
        ):
            sys.exit(f"Expected a virtual environment at {venv}")
        run(venv / "bin/python", "-m", "pip", "install", "-r", "macos/requirements.txt")
    if failed:
        sys.exit("Review the errors above and retry: " + ", ".join(failed))
    print("Open a new shell. See README.md for authentication and signing.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
