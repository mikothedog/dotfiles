#!/usr/bin/env bash
if pgrep -x mikocal >/dev/null 2>&1; then
    pkill -x mikocal
else
    nohup "$HOME/dev/projects/rust/mikocal/target/release/mikocal" >/dev/null 2>&1 &
fi
