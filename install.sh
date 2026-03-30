#!/usr/bin/env bash

set -euo pipefail

repo_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
bin_dir_arg="${1:-}"

choose_bin_dir() {
    if [[ -n "$bin_dir_arg" ]]; then
        printf '%s\n' "$bin_dir_arg"
        return
    fi

    if [[ ":$PATH:" == *":$HOME/.local/bin:"* ]]; then
        printf '%s\n' "$HOME/.local/bin"
        return
    fi

    if [[ ":$PATH:" == *":$HOME/bin:"* ]]; then
        printf '%s\n' "$HOME/bin"
        return
    fi

    if [[ -d "$HOME/.local/bin" ]]; then
        printf '%s\n' "$HOME/.local/bin"
        return
    fi

    printf '%s\n' "$HOME/bin"
}

bin_dir="$(choose_bin_dir)"
venv_python="$repo_dir/.venv/bin/python3"
launcher="$repo_dir/jumpstart"
target="$bin_dir/jumpstart"

if ! command -v python3 >/dev/null 2>&1; then
    echo "python3 is required but was not found on PATH." >&2
    exit 1
fi

if [[ ! -x "$venv_python" ]]; then
    python3 -m venv "$repo_dir/.venv"
fi

"$venv_python" -m pip install -r "$repo_dir/requirements.txt"
"$venv_python" -m pip install --force-reinstall mloader

chmod +x "$launcher"
mkdir -p "$bin_dir"
ln -sfn "$launcher" "$target"

echo "Installed Jumpstart launcher at: $target"
echo "Run it from any directory with: jumpstart"

if [[ ":$PATH:" != *":$bin_dir:"* ]]; then
    echo "Note: $bin_dir is not currently on your PATH."
    echo "Add this to your shell config, then restart your shell:"
    echo "export PATH=\"$bin_dir:\$PATH\""
fi
