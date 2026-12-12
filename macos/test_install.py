"""Offline smoke tests. Only run the installer with a temporary HOME."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(sys.platform == "darwin", "macOS only")
class InstallTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.home = self.base / "new user"
        self.home.mkdir()
        self.env = {"HOME": str(self.home), "PATH": "/usr/bin:/bin:/usr/sbin:/sbin"}

    def install(self, *args):
        return subprocess.run(
            [ROOT / "install", *args],
            cwd=self.home,
            env=self.env,
            text=True,
            stdout=subprocess.PIPE,
            check=True,
        )

    def test_preview(self):
        plan = self.install("--all", "--dry-run").stdout
        self.assertIn("Brewfile.vscode", plan)
        self.assertIn("Brewfile.mas", plan)
        self.assertIn("preferences.sh", plan)
        self.assertIn("requirements.txt", plan)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_repeat(self):
        self.install("--files-only")
        self.assertTrue((self.home / ".zshrc").samefile(ROOT / "zshrc"))
        self.assertFalse((self.home / ".config/gh").is_symlink())
        self.assertFalse((self.home / ".config/gh/hosts.yml").exists())
        self.assertFalse((self.home / ".config/pip/pip.conf").exists())
        self.assertEqual((self.home / ".ssh/config").stat().st_mode & 0o777, 0o600)
        self.assertEqual((self.home / ".gnupg").stat().st_mode & 0o777, 0o700)
        self.assertNotIn(
            "@BREW_PREFIX@", (self.home / ".gnupg/gpg-agent.conf").read_text()
        )
        (self.home / ".gitconfig").write_text("[user]\n    name = Local\n")
        rerun = self.install("--files-only").stdout
        self.assertNotIn("Link ", rerun)
        self.assertNotIn("Create ", rerun)
        self.assertIn("Local", (self.home / ".gitconfig").read_text())

    def test_conflicts(self):
        (self.home / ".config").symlink_to(self.base)
        (self.home / ".zshrc").write_text("my config")
        (self.home / ".vimrc").symlink_to("missing")
        (self.home / ".gnupg").mkdir()
        self.install("--files-only")
        self.assertFalse((self.base / "gh").exists())
        self.assertEqual((self.home / ".zshrc").read_text(), "my config")
        self.assertEqual(os.readlink(self.home / ".vimrc"), "missing")
        self.assertEqual(list((self.home / ".gnupg").iterdir()), [])

    def test_all_with_fake_tools(self):
        tools = self.base / "tools/bin"
        tools.mkdir(parents=True)
        self.env["PATH"] = str(tools) + ":" + self.env["PATH"]
        for name in ("brew", "git", "defaults", "python3.14"):
            tool = tools / name
            tool.write_text("""#!/bin/sh
echo "${0##*/} $*" >> "$HOME/log"
case "$1" in
    --prefix) dirname "$(dirname "$0")" ;;
    -m) mkdir -p "$3/bin"; ln -s /usr/bin/true "$3/bin/python" ;;
esac
""")
            tool.chmod(0o755)
        self.install("--all")
        log = (self.home / "log").read_text()
        self.assertEqual(log.count("brew bundle install --no-upgrade"), 3)
        self.assertIn("git clone --depth=1", log)
        self.assertIn("defaults write com.apple.dock", log)
        self.assertIn("python3.14 -m venv", log)
        self.assertIn(
            str(tools / "pinentry-mac"),
            (self.home / ".gnupg/gpg-agent.conf").read_text(),
        )
        self.assertIn(str(tools / "gh"), (self.home / ".gitconfig").read_text())
        settings = self.home / "Library/Application Support/Code/User/settings.json"
        self.assertEqual(json.loads(settings.read_text())["editor.rulers"], [79])


if __name__ == "__main__":
    unittest.main()
