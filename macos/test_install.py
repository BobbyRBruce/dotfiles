"""Offline smoke tests. Only run the installer with a temporary HOME."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import plistlib

import preferences
import refresh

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

    def install(self, *args, check=True):
        return subprocess.run(
            [ROOT / "install", *args],
            cwd=self.home,
            env=self.env,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=check,
        )

    def test_rejects_other_platforms_before_setup(self):
        uname = self.base / "uname"
        uname.write_text("#!/bin/sh\necho OtherOS\n")
        uname.chmod(0o755)
        self.env["PATH"] = str(self.base) + ":" + self.env["PATH"]
        result = self.install("--files-only", check=False)
        self.assertEqual(result.returncode, 1)
        self.assertIn("requires macOS", result.stderr)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_preview(self):
        plan = self.install("--all", "--dry-run").stdout
        self.assertIn("Brewfile.vscode", plan)
        self.assertIn("Brewfile.mas", plan)
        self.assertIn("Preferences", plan)
        self.assertIn("requirements.txt", plan)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_repeat(self):
        self.install("--files-only")
        self.assertTrue((self.home / ".zshrc").samefile(ROOT / "zshrc"))
        self.assertFalse((self.home / ".bin").exists())
        self.assertTrue((self.home / ".local/bin/docker-run").samefile(ROOT / "docker-run"))
        self.assertTrue((self.home / ".vim/.vimrc").samefile(ROOT / "vimrc"))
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
        (self.home / ".vim").mkdir()
        (self.home / ".vim/.vimrc").symlink_to("missing")
        (self.home / ".gnupg").mkdir()
        self.install("--files-only")
        self.assertFalse((self.base / "gh").exists())
        self.assertEqual((self.home / ".zshrc").read_text(), "my config")
        self.assertEqual(os.readlink(self.home / ".vim/.vimrc"), "missing")
        self.assertEqual(list((self.home / ".gnupg").iterdir()), [])

    def fake_tools(self):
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
        return tools

    def test_groups_with_fake_tools(self):
        tools = self.fake_tools()
        self.install(
            "--dev", "--apps", "--media", "--app-store", "--vscode", "--python"
        )
        log = (self.home / "log").read_text()
        self.assertEqual(log.count("brew bundle install --no-upgrade"), 6)
        self.assertIn("git clone --depth=1", log)
        self.assertNotIn("defaults write", log)
        self.assertIn("python3.14 -m venv", log)
        self.assertIn(
            str(tools / "pinentry-mac"),
            (self.home / ".gnupg/gpg-agent.conf").read_text(),
        )
        self.assertIn(str(tools / "gh"), (self.home / ".gitconfig").read_text())
        settings = self.home / "Library/Application Support/Code/User/settings.json"
        self.assertEqual(json.loads(settings.read_text())["editor.rulers"], [79])

    def test_check(self):
        missing = self.install("--check", "--files-only", check=False)
        self.assertEqual(missing.returncode, 1)
        self.assertIn("Missing:", missing.stdout)
        self.assertEqual(list(self.home.iterdir()), [])
        self.install("--files-only")
        self.install("--check", "--files-only")
        (self.home / ".vim/.vimrc").unlink()
        (self.home / ".vim/.vimrc").symlink_to("missing")
        (self.home / ".gitconfig").write_text("local\n")
        diff = self.install("--check", "--files-only", check=False)
        self.assertEqual(diff.returncode, 1)
        self.assertIn("broken link", diff.stdout)
        self.assertIn("Local copy differs", diff.stdout)
        self.assertEqual((self.home / ".gitconfig").read_text(), "local\n")

    def test_base_failure_does_not_skip_independent_groups(self):
        tools = self.fake_tools()
        brew = tools / "brew"
        brew.write_text(
            brew.read_text().replace(
                'case "$1"',
                'if [ "$*" != "${*%--file=Brewfile}" ]; then exit 1; fi\ncase "$1"',
            )
        )
        result = self.install("--media", "--dev", check=False)
        self.assertEqual(result.returncode, 1)
        self.assertIn("Incomplete groups: base", result.stderr)
        self.assertIn("--file=macos/Brewfile.media", (self.home / "log").read_text())

    def test_shell_and_git(self):
        self.install("--files-only")

        repo = self.home / "repo"
        repo.mkdir()

        def cmd(*args):
            return subprocess.check_output(args, env=self.env, cwd=repo, text=True)

        self.assertEqual(
            cmd("/bin/zsh", "-lc", "command -v gh-repo-sync").strip(),
            str(self.home / ".local/bin/gh-repo-sync"),
        )
        cmd("/usr/bin/git", "init", "-q")
        (repo / "file").write_text("line\n")
        cmd("/usr/bin/git", "add", "file")
        cmd("/usr/bin/git", "-c", "commit.gpgsign=false", "commit", "-qm", "test")
        self.assertIn("line", cmd("/usr/bin/git", "blame", "file"))
        self.assertIn("example.pyc", cmd("/usr/bin/git", "check-ignore", "example.pyc"))

    def test_preferences(self):
        # Changing HOME does not sandbox CFPreferences. Never write live domains.
        current = {"com.apple.finder": {"ShowSidebar": False, "Unmanaged": 1}}
        target = {"com.apple.finder": {"ShowSidebar": True, "SidebarWidth": 160}}

        def exchange(action, request):
            if action == "write":
                for key, update in request.items():
                    current[key].update(update["set"])
                    for name in update["remove"]:
                        current[key].pop(name, None)
                return {}
            return {
                domain: {
                    k: current[domain][k] for k in spec["keys"] if k in current[domain]
                }
                for domain, spec in request.items()
            }

        with patch.object(preferences, "exchange", side_effect=exchange), patch.object(
            Path, "home", return_value=self.home
        ):
            preferences.apply(*preferences.patch(current, target))
            backup = next(self.home.rglob("*.plist"))
            self.assertEqual(backup.stat().st_mode & 0o777, 0o600)
            self.assertEqual(
                plistlib.loads(backup.read_bytes())["com.apple.finder"]["remove"],
                ["SidebarWidth"],
            )
            preferences.restore(backup, True)
            self.assertTrue(current["com.apple.finder"]["ShowSidebar"])
            preferences.restore(backup, False)
            self.assertEqual(
                current["com.apple.finder"], {"ShowSidebar": False, "Unmanaged": 1}
            )

    def test_refresh(self):
        files = {group: "" for group in ["base", *refresh.BUNDLES]}
        files["dev"] = 'brew "lld@22", link: true\n'
        files["app_store"] = '# mas "Older", id: 123\n'
        lines = [
            'brew "lld@22"',
            'mas "Older", id: 123',
            'vscode "example.extension"',
            'cask "app"',
        ]
        proposed = refresh.update(files, [refresh.entry(line) for line in lines])
        self.assertEqual(proposed["dev"], files["dev"])
        self.assertEqual(proposed["app_store"], files["app_store"])
        self.assertIn('vscode "example.extension"', proposed["vscode"])
        self.assertIn('cask "app"', proposed["apps"])
        self.assertEqual(
            refresh.update(proposed, [refresh.entry(line) for line in lines]), proposed
        )


if __name__ == "__main__":
    unittest.main()
