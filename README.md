# Set up my Mac

This repository supports macOS only.

The base install sets up my shells, Vim, Git, GnuPG, GitHub CLI, SSH, Docker
CLI settings, command-line helpers, Oh My Zsh and 17 Homebrew formulae. The
other groups are optional. These are my December 2026 Mac mini settings.
Package versions follow their respective package managers.

## New Mac

1. Install Apple's Command Line Tools with `xcode-select --install` if needed.
   Finish installation before continuing. This provides Git, Python and Swift.
2. Extract the Mac archive or clone the repo into a permanent directory such
   as `~/dotfiles`. The shell files link back to it. Run the installer
   as your normal user.
3. Sign in to the App Store first if using `--app-store` or `--all`.

```sh
cd ~/dotfiles
./install --dry-run --all
./install --all
./install --check --all
```

For a development machine without desktop applications or preference changes,
run `./install --dev`. Run `./install` for the base alone. The installer
bootstraps Homebrew when missing, then runs each selected Brewfile with
`--no-upgrade`. Some installers request an administrator password.

| Option | Included with the base |
| --- | --- |
| `--dev` | Compilers, libraries, development tools and versioned Python installations |
| `--apps` | Desktop apps, Docker Desktop, BasicTeX and system packages |
| `--media` | Video, audio and local transcription tools |
| `--app-store` | App Store purchases including Office and Xcode. Check available disk space first. |
| `--vscode` | VS Code, extensions and a private copy of the saved editor settings |
| `--python` | A Python 3.14 environment for documents, search and transcription. Activate with `source ~/.venvs/dotfiles/bin/activate`. |
| `--defaults` | Apply the Mac preferences described below, after a backup |
| `--all` | All seven groups above |

Combine groups as needed. `--files-only` is a separate offline mode that
skips software and preferences. Use `--dry-run` to preview any mode or
`--check` to audit it without installing anything. A failed group leaves
independent groups free to run. The final summary names incomplete groups
and returns a nonzero exit status. Fix the reported issue and rerun the
same command. For a single package group you can also run, for example,
`brew bundle install --no-upgrade --file=macos/Brewfile.media`.

## Mac preferences and rollback

Review `macos/preferences.json`, `macos/dock.json` and `macos/Basic.terminal`
before applying `--defaults` or `--all`. The installer sets the following.

- Keyboard repeat, mouse, text input, clock, symbolic shortcuts and the
  bottom-right hot corner. Unrelated shortcut entries are kept.
- Finder views, desktop icons, sidebar visibility, widths and expanded
  sections. Personal folder bookmarks stay on the original machine.
- Dock appearance and the **ordered list of pinned apps**. This replaces
  current app pins, skipping unavailable apps. The folder side stays intact.
  Reapply after installing missing apps.
- The Bobby Terminal profile with 18 pt SF Mono as both the default and
  startup profile. Other named profiles are retained.

The preference step saves previous values of changed keys in a private plist
under `~/.local/state/dotfiles/preferences/` before writing. It prints the
exact path and verifies the writes. Backups can contain local bookmarks and
Terminal settings. Keep them private. To undo a change, use the printed file.

```sh
./install --dry-run --restore /path/to/backup.plist
./install --restore /path/to/backup.plist
```

Restore makes another backup first and removes keys that were previously
absent. It restores entire changed keys, including the Terminal profile
dictionary, shortcut dictionary and Dock app list if changed. Later edits to
those keys will revert too. It does not uninstall software or change files.
Log out and back in for all changes to take effect.

## Files and sign-in

- Shell startup files, Vim settings, the global Git ignore file and helpers
  under `~/.local/bin` are links (Vim uses `~/.vim/.vimrc`). Editing them also changes the checkout.
  Zsh loads Homebrew and helper paths for login shells including `zsh -lc`.
  Put personal interactive overrides in `~/.zshrc.local`. On older setups,
  move the three existing repo-owned helper links from `~/.bin` only if the
  matching destinations are free; leave unrelated helpers and conflicts alone.
  Open a fresh shell to pick up the PATH change.
- New installs make private copies of Git, GitHub CLI, SSH, Docker, GnuPG and
  optional VS Code configuration. Existing files, broken links, symlinked
  parent directories and existing GnuPG directories are preserved. Compare
  reported differences before moving aside any file you want to replace.
  Older Git and SSH links to this repo are recognized and reported.
- Git requires signed commits. Review the identity and key fingerprint,
  restore private keys separately, then run `gpg --list-secret-keys`,
  `gh auth login` and `gh auth status`. New Git copies read overrides from
  `~/.gitconfig.local`. In each clone with a reviewed ignore-revisions file,
  run `git config --local blame.ignoreRevsFile .git-blame-ignore-revs`.
- Keep GitHub CLI's hosts file outside Git. If `~/.config/gh` still links
  to an older checkout, copy its contents into a private directory before
  updating the checkout or removing the link. Preserve
  sign-in state and verify the copy. Remove any old pip link that points to
  the retired global override. No private keys or account state are installed.
- Check `macos/manual-apps.json` for the applications and hardware driver
  to install separately. Sign in to apps and restore licenses, privacy
  permissions, synced data, model files, personal automation and workspaces
  separately. Open Docker Desktop before running containers.

## Maintenance

```sh
./install --check
./install --check --dev --apps --media --app-store
/usr/bin/python3 -B macos/refresh.py
/usr/bin/python3 -B macos/refresh.py --write
/usr/bin/python3 -B macos/test_install.py -v
```

Checks compare the selected files, links, package lists and optional settings.
Mac mini baseline: `./install --check --dev --apps --media --app-store --defaults`.
Its Terminal uses Basic; Bobby.terminal remains an optional profile. VS Code
and the dedicated Python environment are opt-in recipes, not installed on the
reference Mac mini. The full check expects both.
It does not validate credentials or licenses.

The refresh script previews new Homebrew, App Store and extension entries.
It falls back to the saved VS Code inventory if the editor is absent.
`--write` adds entries to the corresponding Brewfiles, keeping existing
groups, options, conditions and commented legacy App Store IDs. New formulae
go to dev and new casks to apps. Review the diff, move entries between groups
and remove obsolete items manually. It never prunes a list based on a
partially installed Mac.

The test suite uses temporary homes, fake installers and a simulated
preference store for writes.
