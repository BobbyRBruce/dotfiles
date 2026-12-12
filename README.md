# Set up my Mac

This is my Mac mini setup from December 2026. It targets Apple silicon. The
shell files also look for Homebrew under /usr/local on Intel Macs. Package
versions follow Homebrew, the App Store and the extension marketplace.

## Start on a new Mac

1. Run `xcode-select --install` if the Command Line Tools are missing. Finish
   that installation first. It supplies Git and /usr/bin/python3.
2. Put the extracted folder or checkout in a permanent location such as
   `~/dotfiles`. Some files link back to it. There is no need to initialize
   submodules on macOS.
3. Sign in to the App Store if you want the App Store apps. Review the
   commands below and run them as your normal user.

```sh
cd ~/dotfiles
./install --dry-run --all
./install --all
```

For just the base setup, run `./install`. It bootstraps Homebrew with its
official installer if needed, sets up the files below, clones Oh My Zsh if
missing, and runs `brew bundle install --no-upgrade`. Expect some installers
to request an administrator password. Open a new Terminal window afterwards.

| Option | What it does |
| --- | --- |
| `--dry-run` | Print the plan without downloads or writes. Combine with any mode. |
| `--files-only` | Set up base configuration offline. Skip Homebrew, Oh My Zsh and optional steps. |
| `--app-store` | Install the apps in `macos/Brewfile.mas`, including Xcode and Office. Check disk space and purchase history first. |
| `--vscode` | Install VS Code and the 52 extensions from the saved profile, and seed the user settings. The source Mac still had the profile after the app was removed. |
| `--python` | Put document, search and transcription packages in `~/.venvs/dotfiles` using Python 3.14. Activate with `source ~/.venvs/dotfiles/bin/activate`. |
| `--defaults` | Write the keyboard, mouse, date, Dock and Finder preferences in `macos/preferences.sh`. Review before running. This overwrites those preferences. Log out and back in afterwards. |
| `--all` | Include the four optional groups above. |

The options for software and preferences can be combined. A repeat run keeps
existing files, even broken symlinks. It skips symlinked parent directories
and leaves an existing ~/.gnupg alone. Review any Keep or Skip lines. If a
file conflicts, compare the files and move the old one aside yourself before
rerunning. A package failure may leave a partially installed system. Fix the
reported problem and repeat the same command. To retry only one software
group, run e.g. `brew bundle install --no-upgrade --file=macos/Brewfile.mas`.

## What comes across

- The shell startup files, Vim settings, global Git ignore file and helpers in
  `~/.bin` are symlinks. Editing them also changes the checkout. Use
  `~/.zshrc.local` for machine-specific settings.
- Git, GitHub CLI, SSH, Docker Buildx, GnuPG and optional VS Code settings
  start as private copies. Review the Git identity, SSH aliases and signing
  fingerprint before using them on another account. The Git config retains
  `clean.requireForce = false`, so `git clean` can delete untracked files
  without `-f`. Set overrides in `~/.gitconfig.local`.
- The Mac installer does not use the legacy Dotbot configuration, OpenClaw
  workspace, GitHub host file, global pip override or Homebrew tap trust
  bypass. No login commands, remote sync jobs or background services run
  during setup.

## Finish by hand

- Restore SSH and GPG private keys via a separate secure transfer. The Git
  config requires signed commits. Check `gpg --list-secret-keys` before the
  first commit. Run `gh auth login` and verify with `gh auth status`.
  For an existing GnuPG directory, compare the files in `macos/` and set
  pinentry-program to the actual path printed by
  `echo "$(brew --prefix)/bin/pinentry-mac"` if needed.
- In Terminal settings, import `macos/Bobby.terminal` under Profiles and
  make it the default for the 18 pt SF Mono setup. Arrange Dock icons manually.
- Open Docker Desktop and sign in to apps as needed. Restore licenses, privacy
  permissions, synced data, personal automations and any credentials separately.
  The local phone bridge, Loupe Keychain helpers, agent data, histories,
  browser profiles, model files and workspaces are outside this setup.
- Install CHIRP, Channels, the WCH USB serial driver and GPG Keychain
  separately if needed. Three older iWork IDs are commented in the App Store
  list. GitHub Desktop, LaunchControl and TigerVNC had Homebrew receipts but
  no app in /Applications, so they are omitted.

## Check and refresh

```sh
/usr/bin/python3 -B macos/test_install.py -v
brew bundle check --no-upgrade --file=Brewfile
brew bundle dump --file=- | diff -u Brewfile -
mas list
code --list-extensions
```

The tests use temporary home directories and stand-ins for installs and
preference writes. Review any inventory diff manually. The dump mixes package
groups, omits manually installed apps and can contain obsolete receipts.
Keep account data, host-specific settings and tokens out of the checkout.
On older installs where ~/.config/gh points into this repo, be especially
careful about changes to gh/hosts.yml before committing anything.
