"""dayline: today's weather on the bar.

  dayline home 10001 US       set home (a ZIP or postcode, or a name) and switch to it
  dayline place               show the current place
  dayline place "Paris" FR    switch to another place
  dayline place home          switch back
  dayline update              get the latest forecast (at most once a minute) and redraw
  dayline open                open linecast for the current place
  dayline shift -1|+1|0       move the picture a day back or ahead (the bar's arrows), or to today
  dayline run                 update and redraw in the background (for a service)

update, run, shift, home and place take --signal N: tell Waybar to reload afterwards (RTMIN+N).
"""
import sys

from . import app, places


def choose(found, query, country):
    if not found:
        sys.exit(f"No match for {query} in {country.upper()}.")
    if len(found) == 1:
        return found[0]
    for i, p in enumerate(found, 1):
        print(f"  {i}. {p['name']}")
    if not sys.stdin.isatty():
        sys.exit("More than one match: run this in a terminal to choose.")
    while True:
        try:
            answer = input(f"Which one (1-{len(found)}, Enter to cancel)? ").strip()
        except EOFError:
            answer = ""
        if not answer:
            sys.exit("Nothing changed.")
        if answer.isdecimal() and 1 <= int(answer) <= len(found):
            return found[int(answer) - 1]


def look_up(query, country):
    try:
        found = places.search(query, country)
    except ValueError as e:
        sys.exit(f"Couldn't look that up: {e}")
    except (OSError, KeyError, TypeError) as e:
        sys.exit(f"Couldn't look that up ({type(e).__name__}). Are you online?")
    return choose(found, query, country)


def finish(signal):
    error = app.refresh(asked=True, signal=signal)
    if error:
        print(f"Saved, but {error}. It'll try again.", file=sys.stderr)


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    signal = 0
    if "--signal" in args:
        i = args.index("--signal")
        if not args[i + 1:] or not args[i + 1].isdecimal() or not 1 <= int(args[i + 1]) <= 30:
            sys.exit("--signal needs a number from 1 to 30")
        signal = int(args[i + 1])
        del args[i:i + 2]
    cfg = places.load()
    if args == ["place"]:
        p = places.current()
        print("No place yet. Run: dayline home ZIP COUNTRY" if not p
              else p["name"] + (" (home)" if not cfg["away"] else ""))
    elif args == ["place", "home"]:
        if not cfg["home"]:
            sys.exit("Home isn't set. Run: dayline home ZIP COUNTRY")
        places.save({"home": cfg["home"], "away": None})
        print("Switched to home.")
        finish(signal)
    elif len(args) == 3 and args[0] in ("home", "place"):
        p = look_up(args[1], args[2])
        if args[0] == "home":
            places.save({"home": p, "away": None})
            print(f"Home is now {p['name']}.")
        else:
            places.save({"home": cfg["home"], "away": None if p == cfg["home"] else p})
            print(f"Switched to {p['name']}.")
        finish(signal)
    elif args == ["update"]:
        error = app.refresh(asked=True, signal=signal)
        if error:
            sys.exit(error)
    elif args == ["run"]:
        app.run(signal)
    elif len(args) == 2 and args[0] == "shift" and args[1] in ("-1", "+1", "1", "0"):
        app.shift(int(args[1]), signal=signal)
    elif args == ["open"]:
        app.open_weather()
    else:
        print(__doc__.strip())
        sys.exit(0 if args in ([], ["help"], ["--help"], ["-h"]) else 2)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
