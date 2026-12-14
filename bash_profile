for brew_bin in "${HOMEBREW_PREFIX:-/opt/homebrew}/bin/brew" /usr/local/bin/brew; do
    if [ -x "$brew_bin" ]; then
        eval "$("$brew_bin" shellenv bash)"
        break
    fi
done
unset brew_bin

export PATH="$PATH:$HOME/.docker/bin"

if [ -t 0 ]; then
    GPG_TTY=$(tty)
    export GPG_TTY
fi

# Add the ~/.local/bin to the path.
export "PATH=$HOME/.local/bin:$PATH"

# Docker buildx.
export BUILDX_NO_DEFAULT_ATTESTATIONS=1
