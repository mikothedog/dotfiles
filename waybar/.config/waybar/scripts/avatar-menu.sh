#!/bin/sh
# Only close the Rofi instance holding this menu's private PID file.
pidfile="${XDG_RUNTIME_DIR:?}/waybar-avatar.pid"
if [ -s "$pidfile" ] && pkill -L -F "$pidfile" -x rofi 2>/dev/null; then
    exit 0
fi

# Align the keyboard launcher with the right edge of the 36px bar.
scripts=$(dirname "$0")
choice=$(printf '%s\n' MikoCal MikoTask ZenAI 'Theme Switcher' |
    rofi -pid "$pidfile" -dmenu -no-custom -no-show-icons -theme-str '
        window { location: northeast; anchor: northeast; width: 156px;
                 x-offset: -10px; y-offset: 0px; }
        mainbox { children: [ listview ]; }
        listview { lines: 4; spacing: 0px; }
        element { children: [ element-text ]; padding: 7px 12px; }
        element-text { font: "JetBrains Mono 11px"; }
        element selected { text-color: @theme-accent; }
    ') || exit 0

case "$choice" in
    MikoCal) exec "$scripts/mikocal-toggle.sh" ;;
    MikoTask) exec "$scripts/mikotask-toggle.sh" ;;
    ZenAI) exec "${XDG_CONFIG_HOME:-$HOME/.config}/rofi/scripts/zen-ai.sh" ;;
    'Theme Switcher') exec python3 "$scripts/right-group.py" pick-theme ;;
esac
