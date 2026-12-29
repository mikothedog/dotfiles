#!/bin/sh
config=${XDG_CONFIG_HOME:-"$HOME/.config"}
exec "$config/rofi/scripts/compact-menu.sh" "$config/waybar/menus/avatar.tsv"
