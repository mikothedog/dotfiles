#!/usr/bin/env bash
set -eu

app=$(command -v mikoai) || app="$HOME/.local/bin/mikoai"
[[ -x $app ]] || exit 0

# Match the desktop launch only, leaving CLI requests alone.
if ! pkill -u "$UID" -fx "$app"; then
    setsid "$app" </dev/null >/dev/null 2>&1 &
fi
