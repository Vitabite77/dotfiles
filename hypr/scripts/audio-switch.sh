#!/bin/bash

SINKS=$(wpctl status | awk '/^Audio/,/^Video/' | awk '/Sinks:/,/Sources:/' | \
  grep -E '[0-9]+\.' | \
  sed 's/.*[^0-9]\([0-9]\+\)\. /\1: /' | \
  sed 's/ \[vol:.*$//')

CHOSEN=$(echo "$SINKS" | rofi -dmenu -p "Audio output" -theme "/home/vitabite/.config/rofi/theme.rasi")
[ -z "$CHOSEN" ] && exit

ID=$(echo "$CHOSEN" | cut -d: -f1 | tr -d ' ')
wpctl set-default "$ID"
notify-send "Audio" "Switched to: $(echo "$CHOSEN" | cut -d: -f2)"
