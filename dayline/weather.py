"""Open-Meteo: fetch yesterday, today and tomorrow, and turn 24 hours of them into a Day."""
import datetime as dt
import json
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from zoneinfo import ZoneInfo

URL = "https://api.open-meteo.com/v1/forecast"
PAST_DAYS, FORECAST_DAYS = 1, 8    # the window reaches 4 h back; the arrows step through the week ahead
HOURLY = ("temperature_2m", "relative_humidity_2m", "weather_code", "cloud_cover", "is_day",
          "precipitation_probability", "precipitation", "wind_speed_10m", "wind_gusts_10m",
          "wind_direction_10m")

# WMO weather codes -> the kinds of art
KINDS = {0: "clear", 1: "clear", 2: "partly", 3: "cloudy", 45: "fog", 48: "fog",
         51: "drizzle", 53: "drizzle", 55: "drizzle", 61: "drizzle", 80: "drizzle",
         63: "rain", 81: "rain", 65: "downpour", 82: "downpour",
         56: "freezing", 57: "freezing", 66: "freezing", 67: "freezing",
         71: "snow", 73: "snow", 77: "snow", 85: "snow", 75: "blizzard", 86: "blizzard",
         95: "storm", 96: "storm", 99: "storm"}

ALWAYS_DAY, ALWAYS_NIGHT = "day", "night"


@dataclass
class Day:
    """24 hours of weather. Either one calendar day (parse) or a window that starts at any hour
    (window). Times are hours since the first hour, so a window's are too."""
    date: str                      # YYYY-MM-DD, in the place's own time zone (a window: the date "now" is on)
    kinds: list                    # 24 kinds of weather, one per hour
    temps: list                    # 24 temperatures (°F); None where the forecast has a gap
    sunrise: float = 6.0           # hours since the start
    sunset: float = 18.0
    polar: str = ""                # ALWAYS_DAY or ALWAYS_NIGHT when the sun doesn't rise or set
    hours: list = field(default_factory=list)   # 24 dicts of raw hourly values, for the hover text
    timezone: str = "UTC"
    light: list = None             # a window: every (sunrise, sunset) that touches it; else from the 3 above
    clock0: int = 0                # the clock hour of the first hour
    origin: int = None             # a window: its first hour, counted from 1970, for the random seeds
    dates: list = field(default_factory=list)   # a window: the date of each hour
    missing: list = field(default_factory=list)  # a window: hours the forecast doesn't cover

    def lit(self):
        """[(sunrise, sunset)] in hours since the start. A day of midnight sun reaches far past both
        ends (+-999); a polar night has none."""
        if self.light is not None:
            return self.light
        if self.polar:
            return [(-999, 999)] if self.polar == ALWAYS_DAY else []
        return [(self.sunrise, self.sunset)]


def kind_of(code, cloud):
    """An unknown or missing code falls back to the cloud cover."""
    if code in KINDS:
        return KINDS[code]
    if cloud is None:
        return "partly"
    return "clear" if cloud < 25 else "partly" if cloud < 70 else "cloudy"


def _clock(stamp, date):
    """'YYYY-MM-DDTHH:MM' -> hours since `date`'s midnight (over 24 for the next day)."""
    day, _, hm = stamp.partition("T")
    h, m = hm.split(":")[:2]
    return int(h) + int(m) / 60 + (24 if day > date else -24 if day < date else 0)


def parse(data, date=None):
    """One day of an Open-Meteo response (the first by default) -> Day.
    Uses clock hours, so days with a clock change still have 24."""
    h, daily = data["hourly"], data["daily"]
    date = date or daily["time"][0]
    if date not in daily["time"]:
        raise ValueError("the forecast doesn't cover " + date)
    n = daily["time"].index(date)
    by_hour = {}
    for i, stamp in enumerate(h["time"]):
        if stamp.startswith(date):
            # When clocks go back, an hour appears twice: keep the first
            by_hour.setdefault(int(stamp[11:13]), {k: h[k][i] for k in HOURLY if k in h})
    if not by_hour:
        raise ValueError("no hours for " + date)
    # When clocks go forward, an hour is missing: use the nearest one
    hours = [by_hour[min(by_hour, key=lambda k: (abs(k - want), k))] for want in range(24)]
    day = Day(date=date, hours=hours, timezone=data.get("timezone", "UTC"),
              kinds=[kind_of(x.get("weather_code"), x.get("cloud_cover")) for x in hours],
              temps=[x.get("temperature_2m") for x in hours])
    lit = [x.get("is_day") for x in hours]
    rise, sset = daily["sunrise"][n], daily["sunset"][n]
    if rise and sset:
        day.sunrise, day.sunset = _clock(rise, date), _clock(sset, date)
    if all(lit):
        day.polar = ALWAYS_DAY
    elif not any(lit) and (not rise or not sset or day.sunset - day.sunrise < 0.02):
        day.polar = ALWAYS_NIGHT
    return day


def covers(data, start, hours):
    """True if the forecast has every one of `hours` real hours from `start` (seconds since 1970)."""
    tz = ZoneInfo(data.get("timezone") or "UTC")
    have = {stamp[:13] for stamp in data["hourly"]["time"]}
    return all(dt.datetime.fromtimestamp(start + 3600 * i, tz).strftime("%Y-%m-%dT%H") in have
               for i in range(hours))


def window(data, start, need=3):
    """24 hours from `start` (seconds since 1970, on an hour) -> Day. Counts real hours, so on a
    clock change an hour is repeated or skipped. Hours the forecast doesn't cover are listed in
    Day.missing and drawn blank; hour `need` (by default the fourth: now) must be covered."""
    h, daily = data["hourly"], data["daily"]
    tz = ZoneInfo(data.get("timezone") or "UTC")
    by_stamp = {}
    for i, stamp in enumerate(h["time"]):
        by_stamp.setdefault(stamp[:13], {k: h[k][i] for k in HOURLY if k in h})
    hours, dates, missing = [], [], []
    for i in range(24):
        local = dt.datetime.fromtimestamp(start + 3600 * i, tz)
        x = by_stamp.get(local.strftime("%Y-%m-%dT%H"))
        hours.append(x or {})
        dates.append(local.date().isoformat())
        if x is None:
            missing.append(i)
    if need is not None and need in missing:
        raise ValueError("the forecast doesn't cover now")
    known = [x for x in hours if x]
    kinds = []
    for i, x in enumerate(hours):              # a missing hour borrows the nearest one's kind (drawn blank)
        if not x:
            x = min((y for y in range(24) if y not in missing), key=lambda y: (abs(y - i), y))
            x = hours[x]
        kinds.append(kind_of(x.get("weather_code"), x.get("cloud_cover")))
    first = dt.datetime.fromtimestamp(start, tz)
    light = []
    for n, date in enumerate(daily["time"]):
        midnight = dt.datetime.fromisoformat(date).replace(tzinfo=tz).timestamp()
        span = [x.get("is_day") for stamp, x in by_stamp.items() if stamp.startswith(date)]
        rise, sset = daily["sunrise"][n], daily["sunset"][n]
        def at(stamp):
            return (dt.datetime.fromisoformat(stamp).replace(tzinfo=tz).timestamp() - start) / 3600
        if span and all(span):                 # midnight sun: runs off the ends of the forecast
            a = -999 if n == 0 else (midnight - start) / 3600
            b = 999 if n == len(daily["time"]) - 1 else at(daily["time"][n + 1] + "T00:00")
            light.append((a, b))
        elif rise and sset and at(sset) - at(rise) >= 0.02:
            light.append((at(rise), at(sset)))
    merged = []
    for a, b in sorted(light):
        if merged and a <= merged[-1][1] + 0.01:
            merged[-1] = (merged[-1][0], max(b, merged[-1][1]))
        else:
            merged.append((a, b))
    if not known:
        raise ValueError("no hours in the window")
    return Day(date=dates[3], kinds=kinds, temps=[x.get("temperature_2m") for x in hours], hours=hours,
               timezone=data.get("timezone", "UTC"), light=merged, clock0=first.hour,
               origin=int(start // 3600), dates=dates, missing=missing)


def url_for(lat, lon):
    """Coordinates are rounded to 2 decimals (under a mile) before they're sent."""
    return URL + "?" + urllib.parse.urlencode({
        "latitude": f"{lat:.2f}", "longitude": f"{lon:.2f}", "hourly": ",".join(HOURLY),
        "daily": "sunrise,sunset", "temperature_unit": "fahrenheit", "wind_speed_unit": "mph",
        "precipitation_unit": "inch", "timezone": "auto", "past_days": PAST_DAYS, "forecast_days": FORECAST_DAYS},
        safe=",")


def get_json(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": "dayline"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def fetch_raw(lat, lon):
    """Yesterday and a week ahead: the window reaches 3 hours back (4 with its arrow) and 20 ahead,
    the arrows step it a day at a time through the week, and there's still a picture for days offline."""
    data = get_json(url_for(lat, lon))
    parse(data)                    # don't let a broken response replace a good forecast
    return data


def fetch(lat, lon):
    return parse(fetch_raw(lat, lon))
