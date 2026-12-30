#!/usr/bin/env bash
set -eu

config=${XDG_CONFIG_HOME:-"$HOME/.config"}
menu=${1:?Usage: compact-menu.sh MENU.tsv}
name=${menu##*/}
pidfile="${XDG_RUNTIME_DIR:?}/compact-menu-${name%.tsv}.pid"

# Toggle only the Rofi instance holding this menu's PID file.
if [[ -s $pidfile ]] && pkill -L -F "$pidfile" -x rofi 2>/dev/null; then
    exit 0
fi

# Keep the displayed rows and their actions together, even if the file changes.
labels=()
actions=()
while IFS= read -r row || [[ -n $row ]]; do
    [[ -z $row || $row == '#'* ]] && continue
    label=${row%%$'\t'*}
    action=${row#*$'\t'}
    if [[ -z $label || $row != *$'\t'* || -z $action || $action == $'\t'* ]]; then
        printf 'Invalid menu row in %s: %s\n' "$menu" "$row" >&2
        exit 1
    fi
    labels+=("$label")
    actions+=("$action")
done < "$menu"
(( ${#labels[@]} )) || exit 0

index=$(printf '%s\n' "${labels[@]}" |
    rofi -pid "$pidfile" -dmenu -i -no-case-smart -no-custom -no-show-icons -format i \
        -hover-select -me-select-entry '' -me-accept-entry MousePrimary \
        -theme "$config/rofi/themes/compact-menu.rasi" \
        -theme-str "listview { lines: ${#labels[@]}; }") || exit 0

# Arguments are literal tab-separated fields, never shell expressions.
[[ $index =~ ^[0-9]+$ ]] && (( index < ${#actions[@]} )) || exit 1
IFS=$'\t' read -r -a argv <<< "${actions[index]}"
if [[ ${argv[0]} == */* && ${argv[0]} != /* ]]; then
    argv[0]="$config/${argv[0]}"
fi
exec -- "${argv[@]}"
