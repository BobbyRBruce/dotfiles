# Copyright (c) 2024 Bobby R. Bruce
# SPDX-License-Identifier: MIT

export HOMEBREW_NO_ENV_HINTS=1
export VISUAL=vim
export EDITOR=vim

# Avoid setting GPG_TTY to the text "not a tty" in noninteractive shells.
if [[ -t 0 ]]; then
    export GPG_TTY=$(tty)
fi

# Omit default attestations from multi-platform buildx manifests.
export BUILDX_NO_DEFAULT_ATTESTATIONS=1

typeset -U path
for dotfiles_prefix in "${HOMEBREW_PREFIX:-/opt/homebrew}" /usr/local; do
    if [[ -d "$dotfiles_prefix/opt/ccache/libexec" ]]; then
        path=("$dotfiles_prefix/opt/ccache/libexec" $path)
        break
    fi
done
unset dotfiles_prefix
