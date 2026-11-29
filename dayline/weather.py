"""Open-Meteo: fetch one place's whole calendar day and turn it into a Day."""
import json
import urllib.parse
import urllib.request
from dataclasses import dataclass, field

URL = "https://api.open-meteo.com/v1/forecast"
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
    date: str                      # YYYY-MM-DD, in the place's own time zone
    kinds: list                    # 24 kinds of weather, one per clock hour
    temps: list                    # 24 temperatures (°F); None where the forecast has a gap
    sunrise: float = 6.0           # hours since midnight
    sunset: float = 18.0
    polar: str = ""                # ALWAYS_DAY or ALWAYS_NIGHT when the sun doesn't rise or set
    hours: list = field(default_factory=list)   # 24 dicts of raw hourly values, for the hover text
    timezone: str = "UTC"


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


def url_for(lat, lon):
    """Coordinates are rounded to 2 decimals (under a mile) before they're sent."""
    return URL + "?" + urllib.parse.urlencode({
        "latitude": f"{lat:.2f}", "longitude": f"{lon:.2f}", "hourly": ",".join(HOURLY),
        "daily": "sunrise,sunset", "temperature_unit": "fahrenheit", "wind_speed_unit": "mph",
        "precipitation_unit": "inch", "timezone": "auto", "forecast_days": 2}, safe=",")


def get_json(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": "dayline"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def fetch_raw(lat, lon):
    """Today and tomorrow, so there's still a picture after midnight when offline."""
    data = get_json(url_for(lat, lon))
    parse(data)                    # don't let a broken response replace a good forecast
    return data


def fetch(lat, lon):
    return parse(fetch_raw(lat, lon))
