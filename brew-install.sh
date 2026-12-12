#!/bin/bash
# Copyright (c) 2024 Bobby R. Bruce
# SPDX-License-Identifier: MIT
set -eu

if [[ $(uname -s) != Darwin ]]; then
    echo "This setup requires macOS." >&2
    exit 1
fi

if command -v brew >/dev/null || [[ -x /opt/homebrew/bin/brew || -x /usr/local/bin/brew ]]; then
    exit 0
fi

installer=$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)
/bin/bash -c "$installer"
