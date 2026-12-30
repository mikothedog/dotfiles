#!/usr/bin/env bash
set -eu

app=$(command -v sentinel) || app="$HOME/dev/projects/rust/sentinel/target/release/sentinel"
[[ -x $app ]] || exit 0

if ! pkill -u "$UID" -x sentinel; then
    setsid "$app" </dev/null >/dev/null 2>&1 &
fi
