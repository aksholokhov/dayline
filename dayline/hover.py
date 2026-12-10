"""The text shown when hovering over an hour, as one line of Pango markup."""
import html

CONDITIONS = {
    0: "Clear", 1: "Mostly clear", 2: "Partly cloudy", 3: "Cloudy", 45: "Fog", 48: "Freezing fog",
    51: "Light drizzle", 53: "Drizzle", 55: "Heavy drizzle", 56: "Light freezing drizzle", 57: "Freezing drizzle",
    61: "Light rain", 63: "Rain", 65: "Heavy rain", 66: "Light freezing rain", 67: "Freezing rain",
    71: "Light snow", 73: "Snow", 75: "Heavy snow", 77: "Snow grains", 80: "Light showers", 81: "Showers",
    82: "Violent showers", 85: "Snow showers", 86: "Heavy snow showers", 95: "Thunderstorm",
    96: "Thunderstorm, hail", 99: "Thunderstorm, heavy hail"}
COMPASS = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")
BREAK = "&#10;"                  # Waybar reads the hover text from a single line


def clock(hour):
    return f"{hour % 12 or 12} {'AM' if hour < 12 else 'PM'}"


def age(minutes):
    return f"{minutes} min" if minutes < 120 else f"{minutes // 60} h" if minutes < 2880 else f"{minutes // 1440} days"


def falling(x):
    """What might fall, for the chance line."""
    code, temp = x.get("weather_code"), x.get("temperature_2m")
    if code in (71, 73, 75, 77, 85, 86):
        return "snow"
    if code in (56, 57, 66, 67):
        return "freezing rain"
    if code is not None and code >= 51:
        return "rain"
    return "rain or snow" if temp is not None and temp <= 36 else "rain"


def text(place, hour, x, stale=None, weekday=None):
    """x: one of Day.hours. stale: the forecast's age in minutes, if it's old. weekday: for an hour
    that isn't today ("Thu")."""
    e = html.escape
    lines = [f"<b>{e(place)} · {weekday + ' ' if weekday else ''}{clock(hour)}</b>"]
    temp, code = x.get("temperature_2m"), x.get("weather_code")
    top = [f"{round(temp)}°F"] if temp is not None else []
    if code is not None:
        top.append(CONDITIONS.get(code, "Unknown conditions"))
    lines.append(" · ".join(top) or "No data for this hour")
    if x.get("relative_humidity_2m") is not None:
        lines.append(f"Humidity {round(x['relative_humidity_2m'])}%")
    wind, way, gusts = (x.get(k) for k in ("wind_speed_10m", "wind_direction_10m", "wind_gusts_10m"))
    if wind is not None:
        calm = round(wind) == 0
        line = "Wind calm" if calm else f"Wind {round(wind)} mph"
        if way is not None and not calm:
            line += " " + COMPASS[round(way / 45) % 8]
        if gusts is not None and gusts >= wind + 10:
            line += f", gusts {round(gusts)}"
        lines.append(line)
    chance = x.get("precipitation_probability")
    if chance:
        lines.append(f"Chance of {falling(x)} {round(chance)}%")
    if stale is not None:
        lines.append(f"⚠ Forecast is {age(stale)} old")
    return BREAK.join(lines)


def missing(place):
    return BREAK.join([f"<b>{html.escape(place)}</b>", "No forecast for now yet"])
