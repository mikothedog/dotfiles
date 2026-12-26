#!/usr/bin/env bash
app=$(command -v mikocal) || app="$HOME/dev/projects/rust/mikocal/target/release/mikocal"
[[ -x $app ]] || exit 0
if pgrep -x mikocal >/dev/null 2>&1; then
    pkill -x mikocal
else
    nohup "$app" >/dev/null 2>&1 &
fi
