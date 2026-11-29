#!/usr/bin/env python3
"""Print the Waybar modules for dayline, ready to paste into ~/.config/waybar/config.jsonc.

  examples/config.py                          signal 9, clicking does nothing
  examples/config.py --click "foot dayline open"
"""
import argparse
import json

ap = argparse.ArgumentParser(description="Print the Waybar modules for dayline.")
ap.add_argument("--signal", type=int, default=9, help="the same number as in dayline.service (default 9)")
ap.add_argument("--click", help='what clicking the picture runs, such as "foot dayline open"')
args = ap.parse_args()

hours = [f"image#h{h:02d}" for h in range(24)]
print("// Add these to modules-center, with your clock on either side:")
print("  " + ",\n  ".join(", ".join(f'"{m}"' for m in hours[i:i + 6]) for i in range(0, 24, 6)))
print("\n// And add these settings. size is the picture's height: keep it at 30, or it won't be sharp.")
for h, module in enumerate(hours):
    conf = {"exec": f"cat $XDG_RUNTIME_DIR/dayline/{h:02d}.txt", "size": 30, "signal": args.signal}
    if args.click:
        conf["on-click"] = args.click
    print(f'"{module}": {json.dumps(conf)},')
