"""Forecast cache, the files Waybar reads, and the background loop."""
import contextlib
import datetime as dt
import fcntl
import json
import os
import subprocess
import sys
import time
from zoneinfo import ZoneInfo

from . import art, hover, places, png, weather

EVERY = 15 * 60                  # seconds between forecasts
AT_LEAST = 60                    # even when asked again
STALE = 60 * 60                  # warn when it's older than this
OLD_RULER = art.rgb("#ea6962")   # the ruler turns red then
SLICES, SLICE_W = 24, art.OUT_W // 24
PAST = 3                         # hours of the past on the left; "now" is always the fourth slice
DAY = 24 * 3600                  # the arrows step exactly this far
BACK_AFTER = 120                 # seconds after the last step, the picture returns to today


def runtime():
    root = os.environ.get("XDG_RUNTIME_DIR")
    if not root:
        raise RuntimeError("XDG_RUNTIME_DIR isn't set")
    return os.path.join(root, "dayline")


def cache_path(place):
    return os.path.join(places.base("XDG_CACHE_HOME", "~/.cache"), f"{place['lat']:.2f}_{place['lon']:.2f}.json")


def read_cache(place):
    """{"fetched": seconds, "tried": seconds, "fails": n, "data": response or None}"""
    try:
        with open(cache_path(place)) as f:
            c = json.load(f)
        return {"fetched": c["fetched"], "tried": c["tried"], "fails": c["fails"], "data": c["data"]}
    except (OSError, ValueError, KeyError, TypeError):
        return {"fetched": 0, "tried": 0, "fails": 0, "data": None}


def local_now(place, now):
    return dt.datetime.fromtimestamp(now, ZoneInfo(place["timezone"]))


@contextlib.contextmanager
def lock():
    """One update or redraw at a time (the background loop and commands can overlap)."""
    path = os.path.join(places.private_dir(runtime()), "lock")
    with open(path, "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def due(cache, now, asked):
    """Every 15 minutes; after a failure, wait 1, 2, 4, 8, then 15 minutes. When asked, at most once
    a minute. A clock that went backwards doesn't block updates."""
    since = now - cache["tried"]
    if since < 0:
        return True
    if asked:
        return since >= AT_LEAST
    if cache["fails"]:
        return since >= min(EVERY, AT_LEAST * 2 ** min(cache["fails"] - 1, 4))
    return since >= EVERY


def update(place, now=None, asked=False):
    """Fetch if it's time. Returns an error message, or None. A failure keeps the last forecast."""
    now = time.time() if now is None else now
    cache = read_cache(place)
    if not due(cache, now, asked):
        return None
    error = None
    cache["tried"] = now
    try:
        cache.update(data=weather.fetch_raw(place["lat"], place["lon"]), fetched=now, fails=0)
    except (OSError, ValueError, KeyError, IndexError, TypeError) as e:
        cache["fails"] += 1
        error = f"couldn't get the forecast ({type(e).__name__})"    # not the URL: it has the coordinates
    places.write(cache_path(place), json.dumps(cache))
    return error


def window_start(place, now, days=0):
    """The start of the picture: the start of the current hour, PAST hours ago (seconds since 1970),
    moved `days` whole days. From the local clock, so places half an hour off UTC start on their
    own hours."""
    here = local_now(place, now)
    return here.replace(minute=0, second=0, microsecond=0).timestamp() - PAST * 3600 + days * DAY


def offset_path():
    return os.path.join(runtime(), "offset")


def offset(now):
    """Days the picture is moved by the arrows: 0 unless one was clicked in the last BACK_AFTER
    seconds, so a glance at the bar later never shows another day by mistake."""
    try:
        with open(offset_path()) as f:
            days, at = json.load(f)
        if 0 <= now - at < BACK_AFTER and isinstance(days, int):
            return days
    except (OSError, ValueError, TypeError):
        pass
    return 0


def reachable(place, now, days):
    """Can the picture show `days` days away, with an arrow's hour on both sides?"""
    data = read_cache(place)["data"]
    try:
        return bool(data) and weather.covers(data, window_start(place, now, days) - 3600, 26)
    except (KeyError, TypeError, ValueError):
        return False


def current(place, now, days=0):
    """(Day or None, age of the forecast in minutes if it's old, else None): the 24 hours from
    PAST hours ago, moved `days` days."""
    cache = read_cache(place)
    if not cache["data"]:
        return None, None
    try:
        day = weather.window(cache["data"], window_start(place, now, days), 3 if days == 0 else None)
    except (ValueError, KeyError, IndexError, TypeError):
        return None, None
    old = max(0, now - cache["fetched"])
    return day, int(old // 60) if old > STALE else None


def neighbour(place, now, days, side):
    """The window one hour before or after the picture, for an arrow; None past the forecast."""
    data = read_cache(place)["data"]
    start = window_start(place, now, days) + (-3600 if side == "prev" else 3600)
    try:
        if data and weather.covers(data, start + (0 if side == "prev" else 23 * 3600), 1):
            return weather.window(data, start, None)
    except (ValueError, KeyError, IndexError, TypeError):
        pass
    return None


def shift(step, now=None, signal=0):
    """Move the picture a day back (-1) or ahead (+1), from today to as far as the forecast goes, or
    back to today (0). Never before today, so clicking back always ends at today. Each step restarts
    the BACK_AFTER countdown."""
    now = time.time() if now is None else now
    with lock():
        place = places.current()
        days = 0 if step == 0 or not place else max(0, offset(now) + step)
        if days and not reachable(place, now, days):
            days = offset(now)                      # the end of the forecast: stay
        if days:
            places.write(offset_path(), json.dumps([days, now]) + "\n")
        elif os.path.exists(offset_path()):
            os.unlink(offset_path())
        draw(place, now)
    signal_bar(signal)
    return days


def draw(place=None, now=None):
    """Write 24 slices (NN.png), the text for each (NN.txt: the image's path, then the hover text)
    and the time zone for the clock."""
    now = time.time() if now is None else now
    place = place or places.current()
    out = places.private_dir(runtime())
    days = offset(now) if place else 0
    if place:
        here = local_now(place, now)
        name = places.label(place)
        day, stale = current(place, now, days)
        if days and not day:                         # the forecast moved on under the arrows: today
            days = 0
            day, stale = current(place, now)
    else:
        here = dt.datetime.fromtimestamp(now).astimezone()
        name, day, stale = "Set a place: dayline home ZIP COUNTRY", None, None
    at = PAST + here.minute / 60 if days == 0 else None    # the ruler: always in the fourth slice
    clock0 = (here.hour - PAST) % 24
    if day:
        rows = art.render(day, at, OLD_RULER if stale is not None else art.CREAM)
    else:
        rows = art.blank(PAST + here.minute / 60, clock0)
    files = {}
    for i in range(SLICES):
        path = os.path.join(out, f"{i:02d}.png")
        files[path] = png.encode([row[i * SLICE_W:(i + 1) * SLICE_W] for row in rows])
        if day:
            other = day.dates[i] != day.date               # yesterday's or tomorrow's hours name the day
            weekday = dt.date.fromisoformat(day.dates[i]).strftime("%a") if other else None
            tip = hover.text(name, (day.clock0 + i) % 24, day.hours[i], stale, weekday)
        else:
            tip = hover.missing(name)
        files[path[:-3] + "txt"] = f"{path}\n{tip}\n"
    for side in ("prev", "next"):
        path = os.path.join(out, f"{side}.png")
        near = neighbour(place, now, days, side) if place else None
        files[path] = png.encode(art.arrow(near, side) if near else art.blank_arrow(side))
        files[path[:-3] + "txt"] = f"{path}\n{arrow_text(place, now, days, side)}\n"
    for path, data in files.items():
        places.write(path, data)
    tz = os.path.join(out, "timezone")
    if place:
        places.write(tz, place["timezone"] + "\n")
    elif os.path.exists(tz):
        os.unlink(tz)


def arrow_text(place, now, days, side):
    """Hover text for an arrow: which day a click shows, or why it can't."""
    step = -1 if side == "prev" else 1
    if place and step < 0 and days == 0:
        return "Today"
    if not place or not reachable(place, now, days + step):
        return "No forecast further " + ("back" if step < 0 else "ahead")
    then = local_now(place, now + (days + step) * DAY)
    which = "today" if days + step == 0 else then.strftime("%A %-d %b")
    back = "&#10;Right-click: today" if days and days + step else ""
    return f"{'Back' if step < 0 else 'Ahead'} 24 h: {which}{back}"


def signal_bar(number):
    """Ask Waybar to reload the slices. Only used once its config listens for this signal."""
    if number:
        subprocess.run(["pkill", f"-RTMIN+{number}", "-x", "waybar"], check=False)


def refresh(asked=False, signal=0):
    with lock():
        place = places.current()
        error = update(place, asked=asked) if place else None
        draw(place)
    signal_bar(signal)
    return error


def run(signal=0):
    """Redraw at the start of every minute and fetch when it's time."""
    last = None
    while True:
        try:
            error = refresh(signal=signal)
        except Exception as e:                       # keep the ruler moving whatever happens
            error = f"unexpected error ({type(e).__name__})"
        if error != last:
            print(error or "working again", file=sys.stderr, flush=True)
            last = error
        time.sleep(60 - time.time() % 60 + .05)


def open_weather():
    """Open linecast for the current place. Never without one: it would guess from the IP address."""
    place = places.current()
    if not place:
        sys.exit("Set your home first: dayline home ZIP COUNTRY (for example: dayline home 10001 US)")
    env = dict(os.environ, WEATHER_LOCATION=f"{place['lat']:.2f},{place['lon']:.2f}",
               LINECAST_UNITS="imperial", LINECAST_WIND_UNITS="mph")
    env.pop("WEATHER_UNITS", None)                   # it would override LINECAST_UNITS
    try:
        os.execvpe("linecast", ["linecast", "weather"], env)
    except FileNotFoundError:
        sys.exit("linecast isn't installed")
