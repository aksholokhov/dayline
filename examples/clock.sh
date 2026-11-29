#!/bin/sh
# clock.sh [FORMAT]: the date or time in dayline's current place, for a Waybar custom module, such as
#   "custom/time": { "exec": "~/.config/waybar/clock.sh +%H:%M", "interval": 10, "signal": 9 }
# It only reads the time zone, so it keeps working if dayline stops.
tz=$(cat "${XDG_RUNTIME_DIR:-/nonexistent}/dayline/timezone" 2>/dev/null)
# date would silently treat an unknown zone as UTC
if [ -n "$tz" ] && [ -f "/usr/share/zoneinfo/$tz" ]; then export TZ="$tz"; fi
exec date "${1:-+%a %d %b  %H:%M}"
