# Path to your Oh My Zsh installation.
export ZSH="$HOME/.oh-my-zsh"

# Name of the theme to load --- if set to "random", it will
# load a random theme each time Oh My Zsh is loaded, in which case,
# to know which specific one was loaded, run: echo $RANDOM_THEME
# See https://github.com/ohmyzsh/ohmyzsh/wiki/Themes
ZSH_THEME="eastwood"

# Update the autoupdater automatically, without asking.
zstyle ':omz:update' mode auto

# Autoupdate frequency
zstyle ':omz:update' frequency 7

# Uncomment the following line if pasting URLs and other text is messed up.
# DISABLE_MAGIC_FUNCTIONS="true"

# Uncomment the following line if you want to change the command execution time
# stamp shown in the history command output.
# You can set one of the optional three formats:
# "mm/dd/yyyy"|"dd.mm.yyyy"|"yyyy-mm-dd"
# or set a custom format using the strftime function format specifications,
# see 'man strftime' for details.
# HIST_STAMPS="mm/dd/yyyy"

# Which plugins would you like to load?
# Standard plugins can be found in $ZSH/plugins/
# Custom plugins may be added to $ZSH_CUSTOM/plugins/
# Example format: plugins=(rails git textmate ruby lighthouse)
# Add wisely, as too many plugins slow down shell startup.
plugins=(
    colored-man-pages
    dirhistory
    gh
    git-auto-fetch
    macos
    mongocli
    systemd
    command-not-found
    history
    brew
    z
)

typeset -U path fpath
[[ -d "$HOME/.docker/completions" ]] && fpath=("$HOME/.docker/completions" $fpath)

# Set up Homebrew before plugins such as gh check for their commands.
for brew_bin in "${HOMEBREW_PREFIX:-/opt/homebrew}/bin/brew" /usr/local/bin/brew; do
    if [[ -x "$brew_bin" ]]; then
        eval "$("$brew_bin" shellenv zsh)"
        break
    fi
done
unset brew_bin

if [[ -r "$ZSH/oh-my-zsh.sh" ]]; then
    source "$ZSH/oh-my-zsh.sh"
else
    autoload -Uz compinit
    compinit
fi

if [[ -n "$HOMEBREW_PREFIX" ]]; then
    export HOMEBREW_NO_ENV_HINTS=1
    export CPATH="$HOMEBREW_PREFIX/include${CPATH:+:$CPATH}"
    export LIBRARY_PATH="$HOMEBREW_PREFIX/lib${LIBRARY_PATH:+:$LIBRARY_PATH}"
    path=("$HOMEBREW_PREFIX/opt/trash/bin" "$HOMEBREW_PREFIX/opt/python3/libexec/bin" $path)

    # Keep the system compiler when only versioned LLVM formulae are installed.
    if [[ -d "$HOMEBREW_PREFIX/opt/llvm" ]]; then
        path=("$HOMEBREW_PREFIX/opt/llvm/bin" $path)
        export LIBRARY_PATH="$HOMEBREW_PREFIX/opt/llvm/lib:$LIBRARY_PATH"
        export INCLUDE_PATH="$HOMEBREW_PREFIX/opt/llvm/include${INCLUDE_PATH:+:$INCLUDE_PATH}"
        export LDFLAGS="-L$HOMEBREW_PREFIX/opt/llvm/lib ${LDFLAGS:-}"
        export CPPFLAGS="-I$HOMEBREW_PREFIX/opt/llvm/include ${CPPFLAGS:-}"
    fi
fi

# macOS path_helper moves the compiler wrappers from .zshenv behind /usr/bin.
if [[ -n "$HOMEBREW_PREFIX" && ":${PATH}:" == *":$HOMEBREW_PREFIX/opt/ccache/libexec:"* ]]; then
    path=("$HOMEBREW_PREFIX/opt/ccache/libexec" $path)
fi
path=("$HOME/.bin" $path "$HOME/.docker/bin")
[[ ! -r "$HOME/.zshrc.local" ]] || source "$HOME/.zshrc.local"
