#!/usr/bin/env bash
set -eu

app=$(command -v mikocodex) || app="$HOME/dev/projects/rust/mikocodex/target/release/mikocodex"
[[ -x $app ]] || exit 0
exec 9>"${XDG_RUNTIME_DIR:?}/mikocodex-toggle.lock"
flock 9

# Only the drawer runs without arguments. Leave json and refresh jobs alone.
if ! pkill -u "$UID" -fx "$app"; then
    nohup "$app" 9>&- >/dev/null 2>&1 &
fi
