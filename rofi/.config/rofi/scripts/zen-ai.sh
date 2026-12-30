#!/usr/bin/env bash
set -e

if pgrep -x rofi > /dev/null 2>&1; then
  pkill rofi
  exit 0
fi

MODELS=$(zen-ai --list-models || true)

if [ -n "$MODELS" ]; then
  SELECTION=$(printf '%s\n' "$MODELS" | rofi -dmenu -p "Ask AI" -l 5)
else
  SELECTION=$(rofi -dmenu -p "Ask AI" -l 0)
fi

[ -z "$SELECTION" ] && exit 0

if printf '%s\n' "$MODELS" | grep -Fxq -- "$SELECTION" 2>/dev/null; then
  zen-ai --model "$SELECTION"
else
  zen-ai -- "$SELECTION"
fi
