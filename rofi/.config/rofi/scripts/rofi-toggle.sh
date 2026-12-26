#!/bin/bash

# Check if Rofi is running
if pgrep -f "rofi -show" > /dev/null; then
    pkill -f "rofi -show"
else
    mode_file=${XDG_STATE_HOME:-"$HOME/.local/state"}/theme/current/mode
    if [[ -r $mode_file && $(<"$mode_file") == light ]]; then
        rofi -show drun -theme miko-light
    else
        rofi -show drun
    fi
fi

