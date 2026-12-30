#!/usr/bin/env bash
set -e

wallpaper_dir="$HOME/Pictures/wallpapers"
state_dir="${XDG_STATE_HOME:-$HOME/.local/state}/hyprpaper"
saved_config="$state_dir/wallpaper.conf"

if [[ ${1:-} == --start ]]; then
    if [[ -s $saved_config ]]; then
        exec hyprpaper --config "$saved_config"
    fi
    exec hyprpaper
fi

mkdir -p -- "$state_dir"
exec 9< "$state_dir"
flock 9

config=$saved_config
[[ -s $config ]] || config="${XDG_CONFIG_HOME:-$HOME/.config}/hypr/hyprpaper.conf"
current=
if [[ -r $config ]]; then
    while IFS= read -r line; do
        if [[ $line == '    path = '* ]]; then
            current=${line#'    path = '}
            current=${current/#\$HOME/$HOME}
            break
        fi
    done < "$config"
fi

first=
next=
while IFS= read -r -d '' path; do
    first=${first:-$path}
    if [[ $path > $current ]]; then
        next=$path
        break
    fi
done < <(find "$wallpaper_dir" -type f \( -iname '*.jpg' -o -iname '*.jpeg' -o -iname '*.png' -o -iname '*.bmp' \) -print0 | sort -z)
next=${next:-$first}
if [[ -z $next ]]; then
    printf 'No wallpapers found in %s\n' "$wallpaper_dir" >&2
    exit 1
fi

monitors=$(hyprctl monitors)
while read -r kind monitor rest; do
    if [[ $kind == Monitor ]]; then
        hyprctl hyprpaper wallpaper "$monitor,$next,cover"
    fi
done <<< "$monitors"

printf 'wallpaper {\n    monitor = *\n    path = %s\n    fit_mode = cover\n}\n\nsplash = false\n' "$next" > "$saved_config.tmp"
mv -f -- "$saved_config.tmp" "$saved_config"
