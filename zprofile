# macOS runs path_helper before this file, including for zsh -lc.
typeset -U path fpath
for brew_bin in "${HOMEBREW_PREFIX:-/opt/homebrew}/bin/brew" /usr/local/bin/brew; do
    if [[ -x "$brew_bin" ]]; then
        eval "$("$brew_bin" shellenv zsh)"
        break
    fi
done
unset brew_bin
path=("$HOME/.local/bin" $path "$HOME/.docker/bin")
if [[ -n "$HOMEBREW_PREFIX" && -d "$HOMEBREW_PREFIX/opt/ccache/libexec" ]]; then
    path=("$HOMEBREW_PREFIX/opt/ccache/libexec" $path)
fi
